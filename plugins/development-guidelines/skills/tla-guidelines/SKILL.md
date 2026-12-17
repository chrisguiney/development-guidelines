---
name: tla-guidelines
description: TLA+ and TLC rules for modelling real code, Go services in particular - the model-first loop for greenfield, refactoring and defects, catching up unmodelled code with a coverage matrix and fidelity levels, concurrency and lifecycle, deadlock and liveness, TLC performance and sound state-space reductions, safe runs, verification discipline, telling a model bug from a code bug, and trace export and corpus replay. Use before writing, extending, optimising or reviewing any .tla spec or .cfg file, together with core-guidelines.
---

# TLA+ guidelines

TLA+ applications of `core-guidelines`, plus rules that exist only for specifications. The spec-writing rules have Do and Don't examples in [references/examples.md](references/examples.md); the workflow rules (coverage, triage, reductions, corpus) have their detail and worked tables in their own reference files, linked from each section. Read the section that matches the work in hand. Examples model Go; the same shapes apply to any language with threads and channels.

The sections cover:

- the model-first workflow, for new designs, refactors and defects: reshape, fails, passes, mutation, before any code or test;
- traceability: pinned commits, per-action line references, the DRIFT log;
- coverage and fidelity: inventory of unmodelled code, the coverage matrix, five fidelity levels, row audits;
- concurrency, not just state: goroutines, channels (capacity, blocking, close, `select` with `default`), mutexes, wait groups, handles and `Close`, timers and context cancellation;
- formulas: named predicates and sub-formulas, one action per branch, and a full frame on every action;
- deadlock and liveness checked without masks, with deliberate fairness, and bounded queues;
- composition through refinement and interface specs;
- TLC performance: workers, small configs, symmetry soundness, split safety and liveness configs, atomicity, construct-don't-filter, justified views;
- reductions: order, canonical form, symmetry, `VIEW` and atomicity that cut states, when each is sound, and how to prove nothing was lost;
- running TLC safely: heap caps, bounded concurrent runs, separate temp directories;
- verification discipline: every Bug config fails on its named property, every invariant has a mutation, no vacuous passes, verdicts unchanged after optimisation;
- a violation, or a suspicious pass: model bug, code bug or design gap;
- trace export and corpus replay: an action variable under `VIEW`, projected corpora, settled steps, determinism, replay verdicts and rulings.

A model earns its keep by finding the interleaving a human would not. Everything below serves that: model what can actually interleave, check it without hiding results, keep it fast enough to run, and keep it honest about which code it describes.

## Model-first workflow ([examples](references/examples.md#model-first))

Model first is the default for stateful code: a new design, a refactor and a defect all start in the spec. The loop that keeps model and code in step, the gate a model passes before code starts, and who updates what are in core [model-driven development](../core-guidelines/references/model-driven.md); this section is its TLA+ form.

- **Every design change takes four steps in the spec before any code or test is touched:**
    1. **reshape**: the new design goes in behind a constant, and the old shape stays selectable as a control;
    2. **fails**: a `*Bug.cfg` shows the property the change is for failing, on the old shape or on the code as it is;
    3. **passes**: the target config passes, deadlock check on, with a probe showing each new action is reached;
    4. **mutation**: each new guard, removed, fails the property that names it.
- A suspected defect in stateful code (interleaving, ordering, lifecycle, locks, exclusion, a state machine) is reproduced in the model before any test or fix is written: a `<Name>Bug` config that models the code as it is and fails, and a `<Name>Fixed` config that models the proposed fix and passes.
- A refactor that changes no behaviour still reshapes the model first: the new shape passes, every Bug config keeps its verdict, and the reachable states are shown equal ([reductions](references/reductions.md#measuring)). A design flaw found here costs a spec edit, not a code revert.
- Pure code, a computation with no state over time, is not modelled: it goes straight to a failing test (core [Model first](../core-guidelines/SKILL.md#model-first)).
- Then a test in the real code that fails for the same reason, then the code. The model tells you what the test must reproduce.
- Stress loops and reruns confirm what the model found; they never replace it. A flake that does not reproduce in isolation is a cue to model, not to rerun.
- Every review change goes back into the model, behaviour changes and findings alike: a finding becomes a new Bug config that fails on it, so the model never trails the code. A change that cannot affect the model gets one line in the spec's README saying why.
- Model the test harness too when the defect is in a test: what the test waits for, and what that wait actually guarantees. "The gate is free" can mean started *or* rolled back.
- A config ending in `Bug` is one of three kinds, and its header says which: the code as it is, a mutation, or a reachability probe. Each carries a `\* EXPECT: <Property>` line that the runner enforces.
- Keep one as-is config with every switch at the code's present value. Configs that each isolate one defect with the other fixes on never show what the code does today.

## Traceability ([examples](references/examples.md#traceability))

- A spec names the code commit it models and, for every action, the file and line it stands for.
- Every difference between model and code is an entry in the DRIFT log ([format](references/coverage.md#the-drift-log)): what the code does, what the model does, why, and which config shows it. An entry is a **model-only choice** (deliberate, argued, permanent) or **drift** (open until one side changes); the log says which.
- Keep the code's `README.md` state and sequence diagrams consistent with the model: diagram states and transitions use the model's names for states and actions, or the name map is in the diagram.
- Re-check a model against the code it claims to model whenever that code moves; a model of an older commit hides the goroutines added since.
- Don't model names; model behaviour. An action named for a code method proves nothing: the guard, the state change, the refusal and each port outcome must match the code, read side by side.

## Coverage and fidelity ([details](references/coverage.md))

"Has a model" is not "is covered". Coverage is tracked per code input and effect, in a matrix a script checks.

- **Catching up code that started without a model:** inventory its inputs, effects, locks (by acquisition, and every release between two steps of one decision), goroutines, channels and lifecycle before writing a spec ([inventory](references/coverage.md#inventory)).
- **Model by risk, in this order:** a lock released between the steps of one decision; `Close` and shutdown; fault accounting that decides recovery; handle lifecycle; wakes; then the rest. Pure arithmetic goes to property tests, not the model ([priority](references/coverage.md#priority)).
- **One matrix row per code input, return or effect**, naming the spec action and its line span, the configs that exercise it, its fidelity, and who verified it against which code and model revisions ([matrix](references/coverage.md#the-coverage-matrix)).
- **Fidelity is one of five:** exact, renamed, abstracted, drifted, unmodelled. Abstracted counts only when it meets a stated bar; drifted never counts as covered ([fidelity](references/coverage.md#fidelity)).
- A row is **covered** when its action is modelled and read, fires in a passing config, has a Bug or mutation config with teeth, and is replay-checked where a corpus exists.
- A row asserted from a spec's README or header, its action body unread, is flagged **unverified** and counted apart. It is a mapping claim nobody has checked.
- Audit a row by reading the action body against the code at the pinned revision: guard, state change, refusal, port outcomes, and what can step in between ([audit](references/coverage.md#auditing-a-row)).
- The summary is generated from the rows, never typed. A mechanical check diffs the code's input and effect types against the rows and fails on a type with no row, a row naming a type that is gone, or a stale summary; a missing code checkout reports skipped, not passed ([check](references/coverage.md#the-mechanical-check)).
- Code the matrix has no row for is still classified, function by function: modelled (an invariant names it), checked against reference vectors, a documented caller contract, or a gap. Report the gaps.
- Re-audit the affected rows when either side changes: the code revision moves past a commit touching a modelled file, or a cited action is edited.

## Concurrency, not just state ([examples](references/examples.md#goroutines))

- Each goroutine (`go` statement, worker pool member, timer callback) is its own process, interleaving with the others. One action that does what several goroutines do hides every bug between them.
- A channel is a sequence with its real capacity and a `closed` flag ([examples](references/examples.md#channels)):
    - send is enabled only when the channel is not full; an unbuffered channel is a rendezvous;
    - receive is enabled only when it is non-empty or closed; a receive on a closed, empty channel yields the zero value;
    - send on a closed channel and close of a closed channel are panics: model them as reachable error states and check an invariant that they never happen.
- `select` is a nondeterministic choice among its enabled cases. A `default` branch is enabled exactly when no other case is; model it, because that is where signals are dropped ([examples](references/examples.md#select-default)).
- A channel closed and replaced to wake waiters ("broadcast") is a generation counter; a waiter that read the old generation and the closer are separate steps, so lost wakeups are reachable ([examples](references/examples.md#broadcast)).
- A mutex is an explicit holder. Split the critical section into steps only where something inside it can block (a channel send, a wait, a call that takes another lock); keep it one step otherwise ([examples](references/examples.md#locks)).
- A wait group is a counter with `Add`, `Done` and `Wait` enabled at zero. Joins matter: model goroutine exit, and check that nothing outlives the owner that should have joined it ([examples](references/examples.md#wait-groups)).
- Model handles as counted obligations, and `Close` as one process with three steps, refuse, then cancel and wait, then return, as the core [Close](../core-guidelines/SKILL.md#close) rule defines it ([examples](references/examples.md#handles)). Refusing is `Close`'s first step, never an action of its own that a caller can take. The return step is enabled only at zero outstanding handles, and the property `NoHandleAfterClose` checks it. The context ending is a nondeterministic escalation step that changes how hard `Close` cancels, never whether it waits. Give the property a mutation that lets `Close` return with one outstanding and check it is caught.
- Timers and timeouts fire nondeterministically once armed; don't model wall-clock time unless an ordering of deadlines is the bug ([examples](references/examples.md#timers)).
- Context cancellation is a flag every blocked step can observe; a step that cannot observe it is a step that can block forever. Observing it does not end a handle at once: a holder that sees the flag may still finish its in-flight step, then ends, so `Close` waits on the holders' `End`, not on the flag ([examples](references/examples.md#cancellation)).
- Bound every queue as the code bounds it. An unbounded model queue hides the deadlock where a lock is held across a send to a full queue ([examples](references/examples.md#bounded-queues)).
- Use one shared module for the language's primitives (channel, mutex, wait group, once, timer) so every spec names them the same way and specs can be composed.

## Formulas and predicates ([examples](references/examples.md#formulas))

A long formula hides its mistakes in its clauses. Decompose it until each named part can be read and checked on its own, and say what each part means in words a reader can follow.

### Types

- **Every formula has an `@type` tag: `predicate`, `fact`, `init`, `step` or `temporal`.** A `predicate` is a condition that is true or false and primes nothing. A `fact` is a value that describes something and primes nothing. An `init` constrains the initial state and primes nothing. A `step` relates the current state to the next and primes at least one variable. A formula that calls a step is a step, unless it is temporal. A `temporal` formula speaks about whole behaviours, with `[]`, `<>`, `~>`, `WF` or `SF`: `Spec`, the fairness conditions, and the liveness and action properties.
- **A predicate, fact or init contains no primed variable, and a step contains one.** A temporal formula may contain either, because it can hold an action such as `[Next]_vars`. A mechanical check verifies this, so the tag can be trusted.
- **The name follows the type.** A predicate starts with `Is`. A fact is a noun phrase. A step is a verb.

### Structure

- **Name the guard.** An action opens with the condition under which the step may run. That is a state predicate: it reads the state and primes nothing.
- **Name each fact about an input** that the action uses more than once, as a predicate of that input.
- **Name each value built from parts** (a record, a list, a bookkeeping value) as an operator. It takes the old value as a parameter and never primes a variable.
- **Keep the action to its shape**: the guard, the primed assignments and the frame. The right side of a primed assignment is one operator call or one field.
- **A step sets its variables itself.** Each primed assignment takes its value from a fact or a predicate, so every primed variable is visible in the step that sets it. A step never calls another step to set variables.
- **A choice among values is a `CASE` in a fact.** The step reads the fact, and the step itself is one flat conjunction.
- **The `\E` over a set of outcomes or entries stays in the step.** It is the choice the model explores.
- **A step may dispatch to another step by name only when it sets no variables itself,** as `Next` and `CommandSteps` do.
- **Every action that primes a variable states its frame.** An `UNCHANGED` names each variable the step does not set. A variable missing from both sides is free to change on that step. A long frame is defined once, as a `vars`-style tuple, and checked to name every variable.
- **A formula that combines values does not also build them** ([examples](references/examples.md#arguments)). Each argument of a call, and each field of a record or an `EXCEPT`, is a name, a field, a constant or a call whose own arguments are as simple. A record, an `EXCEPT`, a conditional, a quantifier or a conjunction in that place becomes its own named fact or predicate.
    - The one thing built in place is a single set or sequence step on `@`, such as `@ \cup {NewEntry(c)}` or `Append(@, NewEntry(c))`.
    - A flag that records something seen is `@ \/ IsSomethingSeen(c)`, and the condition itself is the named predicate.
- **A record is made in one place, by its constructor, named `New` and what it is** ([examples](references/examples.md#constructors)): `NewUnverifiedBlock(c, block)`. No other formula writes that record's fields out. A step that changes a record uses `EXCEPT`.
    - **The constructor takes what the record is made from,** not one parameter for each field, and works the fields out. The limit of three parameters holds. If it cannot be met, the record is a parameter bag, or it holds two things that need a constructor each.
    - **Its header documents every field** with a `@field` line: what the value means and, where the code has it, which field it stands for.
    - **The first value of a state variable is a constructor without parameters,** such as `NewMachine`. Like `Init`, it lists every field, however many there are.
- **A `LET` binds at most three values, and each is a name, a field or a simple call.** It saves writing a call twice. It is not a place to work something out: a record, an `EXCEPT` or a conditional there becomes its own definition, which a reader can find and a check can use.
- **The limits are ceilings, not targets.** A formula of 12 lines can still be too dense. If a reader has to hold an earlier line in mind to understand a later one, split it.
- **No numbered versions of a value** ([examples](references/examples.md#versions)). A `LET` that builds `m1`, then `m2` from `m1`, then `m3` from `m2`, is a program: the reader has to run it to learn what changed. Write the result once, as one `EXCEPT` with a line for each field that changes, and name the value of each field.
- **A condition the code tests in two places is one named predicate,** not two copies that can drift apart.
- **Stop where a name adds nothing.** A two-clause formula reads well inline.
- **A formula is at most 12 lines long** ([examples](references/examples.md#size)). Comments and blank lines do not count. It also has at most three conditionals. Split a formula that goes over, even when the change that takes it over adds one line.
- **A formula has at most three parameters,** and each is something the design has a word for: a connection, an event, a batch ([examples](references/examples.md#parameters)).
    - **Don't pack parameters into a record or a tuple to get under the limit.** A record is natural when the code has that structure, or when a reader can say what it is without listing its fields. `[machine |-> m, effects |-> e, history |-> h]` is a parcel, not a thing.
    - **Don't pass what the formula only hands back.** A formula that takes the history and returns it unchanged beside its own result is doing the caller's job. The step assigns the history itself.
    - **Don't pass state.** A formula reads a variable directly, unless it is called with a later value of it.
    - **A formula that needs more does more than one thing.** Split it by what it works out, usually one formula for each primed variable.
- **The one exception to the 12 lines is a conjunction of primed assignments.** A step that sets many variables lists them all, however long the list is, and `Init` does the same for the first state.
- **Keep the primed assignments near the top of the call stack.** A reader who starts at `Next` must reach them in one or two definitions. This matters more than the line limit: never move a primed assignment down into a helper to make a step shorter. Shorten the values on the right side instead.
- **One step, one list of primed assignments.** A reader should see the whole state change in one expression ([examples](references/examples.md#cases)).
    - **Cases that set the same variables are one step.** The step lists the primed assignments once, and a named value picks the case with a `CASE`, one line per case. A new case is a new line there and a new named value, never another `IF` inside an existing value.
    - **Cases that set different variables are separate steps,** each with its own guard, its own full list and its own `UNCHANGED`. One list would need an `IF` that keeps a variable as it was.
    - **Cases that need their own fairness are separate steps** too, because fairness is stated for an action.
- **Splitting must remove what a reader has to hold in mind, not move it.** A step takes the input it acts on, and named definitions work out the rest. Ten values bound at the top and passed down to each case are the same formula with more headers.

### Layout

- **Records are multi-line.** A record with more than one field puts one field on each line.
- **No conditional inside a record.** A field value is a name, a field access or an operator call. A conditional moves into its own formula, and the record uses that formula.
- **Conditionals are multi-line.** `THEN` and `ELSE` each start a line, and each `CASE` arm gets its own line. A conditional stays on one line only when it fits on one line.
- **No nested conditionals.** A conditional inside another becomes sub-formulas, each one condition or one choice.

### Names

- **Spell names out.** No abbreviations, except those the code already uses. `GhostAfter`, not `GhAfter`; `NewMachine`, not `M0`.
- **Predicates that are true or false start with `Is`.** `IsStaleAnswer(f)`, not `Stale(f)`.
- **Actions are verbs.** `ExecuteFeedback(p)` acts on the machine.
- **Values are noun phrases, stated as facts.** `ViolatedGuardName(f, o)`, `FirstWaitingPeer(q)`.
- **A constructor starts with `New`.** `NewFeedback(f, o)` makes a feedback record.
- **A record that describes one step ends in `Record`,** named for what it describes: `NewFeedbackRecord`, `NewCommandRecord`.
- **A value derived from a variable's previous value is prefixed `Successor`.** `SuccessorGhost(g, f)` is the ghost after `f`; `SuccessorQueue(s, j, effects)` is the queue after the step. A value that does not read the previous value takes no `Successor` prefix.
- **A one-letter parameter is allowed only where its natural name is a state variable.** A parameter that stands for the machine is `s`, not `m`, because a parameter named `m` would hide the state variable `m`. The `@param` line says that `s` is the machine. Record fields may share the letter, since TLA+ keeps them apart from variables.
- **A name is true at the point where it is used.** A block that is sent to be verified is an `UnverifiedBlock`, not a `VerifiedBlock`.
- **Name for meaning, in the code's vocabulary.** `ExecuteFeedback`, not `Feed`, because the code calls the input feedback.
- **The module header defines its terms once.** Words such as run, queue, feedback, outcome, guard, ghost, stale, batch and successor get one definition each, and every comment uses them in that sense.

### Comments

Each formula has a header comment: prose, then tags, laid out like a javadoc block.

- **Tags come in one fixed order: `@type`, `@literal`, `@param`, `@field`, `@local`, `@reads`, `@next`, `@uses`, `@used-by`.** The `@type` tag is always the first tag. A blank comment line goes above it, so the tags stand apart from the prose. Each kind of tag is one group, and a blank comment line separates groups.

- **The prose says what the formula means to the design**: why its clauses exist, what the step does, and what breaks without them. It does not restate the clauses.
- **`@literal` reads the formula aloud, as one person would to another.** It is a bulleted list that follows the formula's structure. Each `/\` conjunct is a bullet at its level, and an `\E` or `\/` opens a nested list of its branches. Spell out the quantifiers and connectives: "there exists one `o` in `FeedOuts(f)` such that", "and".
- **Each parameter has its own `@param` line** saying what it is and how the formula uses it.
- **Each value read from state or from another formula has its own line:** `@reads` for state, `@uses` for operators.
- **Each `@local` binding and each `@next` primed variable has its own line.** For a `\E` binding, say what each field of the element means and what the choice covers.
- **`@used-by` says where the formula is called.**
- **Tags are grouped, with a blank comment line between groups.** Within a group, the descriptions line up in one column.
- **Sub-expressions get no inline comments.** Their meaning belongs in the header.
- **Every annotation goes on its own comment line.** `@type`, every other tag, and tool annotations such as Apalache's `@type:` never share a line with code, with prose, or with another tag. A tag's description may wrap onto continuation lines, but the next tag starts a new line.
- **A boxed comment closes in one column.** In a `(*** ... ***)` box, every line's closing `*)` lines up with the end of the top and bottom rules. Pad each line with spaces up to that column, and never let one line close early or run past it. When a line is too long for the box, wrap it, and keep the frame the same width.

Decomposing changes no verdict and, when it is a pure rename-and-split, no state count. If either moves, a clause changed too, and the change needs its own explanation ([verdicts](references/examples.md#verdicts)).

## Deadlock and liveness ([examples](references/examples.md#deadlock))

- Keep TLC's deadlock check on. A `Next` with an unconditional stuttering disjunct, or `CHECK_DEADLOCK FALSE`, hides every blocked caller.
- When a config must turn the deadlock check off (a modelled terminal state, or deadlocks known and reported elsewhere), the cfg says why, and a liveness property ("every call eventually returns") covers what the deadlock check would have.
- Liveness needs fairness: weak fairness on each process that must make progress, strong fairness only where an action is enabled intermittently. A liveness property without fairness fails for a trivial stuttering reason. Choose per action and say why in the spec ([examples](references/examples.md#fairness)).
- Safety (invariants, action properties) and liveness (temporal properties) live in separate configs ([examples](references/examples.md#split-configs)).

## Composition ([examples](references/examples.md#refinement))

- Compose through interfaces, not by pasting specs together. Write a small abstract spec of what a component promises (its states, messages, agency, done and error), and check with TLC that the detailed spec refines it.
- Compose the abstract specs; keep detail in the component's own spec, checked once.
- Components that will be composed use the same names for the same objects (the send queue, the done channel, the registration), from the shared module.

## Performance ([examples](references/examples.md#performance))

State count dominates run time: shrinking the state space usually buys 10x, speeding up each state 5-10%.

- Run safety configs with `-workers auto`; the command line defaults to one worker. Liveness checking is single-threaded regardless.
- Keep a small-constants config for iteration; run the large one only once the small one passes. Most bugs appear at the smallest sizes that allow them.
- Use symmetry sets for interchangeable model values (peers, connections, workers): about n! fewer states. Only on safety configs, and only when sound ([examples](references/examples.md#symmetry)):
    - the elements are model values, not numbers or strings;
    - no `CHOOSE` over the set or anything derived from it;
    - nothing orders or compares the elements, and no element is named in `Init` or `Next`;
    - the config checks no liveness property (TLC's liveness checking is unsound under symmetry).
- Choose atomicity deliberately: fine-grained steps only where goroutines interleave on shared state; coarse elsewhere. Too coarse hides bugs; too fine explodes the state space. Two code steps fold into one action only if no other process can step between them in the code (one lock held throughout); never across a lock release.
- Remove processes that only load initial state; enumerate the initial states instead.
- Model the order the code has, no more and no less. Nondeterminism the code does not have (a free pick where the code is first-in-first-out or sorted) adds states and traces no code can follow; an order the code does not guarantee hides every bug of the other orders. A deterministic choice (`CHOOSE`) replaces a nondeterministic one only where the code is deterministic there or the choice cannot change a checked outcome ([reductions](references/reductions.md)).
- Use bags, not sequences, when order does not matter.
- A ghost or history variable multiplies the state count by every value it takes. Keep it a flag rather than a counter, keep only what a property reads, and drop it per config with a `VIEW` where that config's properties do not read it.
- One feature per config: a config's subject is one switch, with the steps it does not read made atomic. Combining features multiplies their state spaces and blurs which one a verdict is about. Set a state budget per config (one for iteration, one for the full run), and put new behaviour in a side spec rather than a spec already over budget.
- Construct the set you need; don't generate a large set and filter it ([examples](references/examples.md#construct-dont-filter)).
- A `VIEW` or state constraint that drops states can hide bugs. Use one only when the dropped part is provably irrelevant, and say why in the cfg ([examples](references/examples.md#views)).
- **Bind a value once in an action that has fairness.** TLC evaluates `ENABLED` for each fairness condition, and there it recomputes a `LET` value or an operator argument at every use. A value read several times, or a chain of `LET`s that use each other, multiplies the cost of every step. In the action, write `\E v \in {expr} : ...` in place of `LET v == expr IN ...` ([examples](references/examples.md#bind-once)).
- **Compare distinct states per minute per worker, not only state counts,** after a change to a spec with liveness configs. A slower spec gives the same verdicts and counts, so only the rate shows it. If a run is ten times slower than its recorded rate, find the commit that slowed it before you shrink the model.
  - Divide by the run's `-workers` count, which TLC prints at the start of its log, because runs often use different counts. Record the count with the rate.
  - The division is only an estimate: workers share the machine, and more workers than free cores lowers each one's rate. For a before-and-after timing, use the same machine, worker count, TLC version and time limit.
  - To tell a costly liveness check from a costly model, time the same config with its fairness and temporal properties removed.
- **A run gets 30 minutes.** `check-configs` stops it there, counted from TLC's first output line. A config that needs longer is fixed, shrunk or split: find out first whether it has too many states or explores them too slowly. One that must stay longer says why in its cfg, as `\* TIMEOUT: <seconds> <reason>`. A slow config holds a run slot, and people stop running it.
- Profile before tuning: TLC's profiler shows which actions and expressions cost the most.
- After any optimisation, every verdict is unchanged ([examples](references/examples.md#verdicts)).

### Reductions ([details](references/reductions.md))

Queue order, sort order, canonical form, symmetry, `VIEW` and atomicity grouping all cut states by asserting something about the code.

- A reduction is sound only when the code really guarantees what it assumes, the guarantee is cited by file and line, and an assertion or test in the code pins it, so that code which loses the guarantee fails there instead of leaving the model silently wrong.
- It hides bugs when the order is only usual (a scheduler, map iteration, arrival across connections, timers), when the bug is the reordering itself, or when the canonical form is read by an action.
- Keep a control config at small constants with the reduction off, checking the same properties.
- Measure before and after: distinct states, depth and every verdict. **A drop in distinct states needs a proof that no behaviour was lost**: the same reachable set under a `VIEW` projecting both specs onto the shared variables, with the new features off, plus an ablation that puts each reduction back alone and accounts for its share ([measuring](references/reductions.md#measuring)).

## Trace export and corpus replay ([examples](references/examples.md#trace-export), [details](references/corpus.md))

A model's traces, replayed against the code's machines, are a test corpus for the package and catch drift in both directions.

- Before exporting traces, add an action variable recording which action took each step, and exclude it from the fingerprint with `VIEW` so it adds no states.
- Export two kinds: random behaviours of each passing config (a recorded seed, count and depth) and the counterexample of each Bug config, with the violated property and the failing step marked.
- Every trace file is stamped with its spec, config and a hash of the spec's modules. A replay or check fails on a stamp that does not match the model revision the corpus claims, so a stale corpus cannot pass.
- Replay a projected corpus: the action plus the compared variables only, small enough to commit, generated by a script and never edited by hand ([examples](references/examples.md#corpus-replay)).
- Map every trace input to one code call and every compared variable to one view field, in a table beside the corpus. A replay that meets an input it has no mapping for fails; it never skips.
- Export and replay are deterministic: fixed seeds, sorted keys and sets, no timestamps or paths, so regenerating an unchanged spec yields identical bytes, and the replay uses no clock and no goroutines.
- Regenerate the corpus in the same change as the spec edit that alters it, and copy the projection to the code repository with the model commit it came from.
- Where the model grants in a later step than the code, export a `settled` flag and compare only settled steps. Where the code decides in one step, fold the model's steps into one rather than bend the comparison.
- The replay sees only the inputs of the component it drives. Other steps (shell, effect performance, environment, init) are skipped and listed. Keep a reviewed table of the expected first divergence of each counterexample; one that violates a skipped step's property is not expected to diverge.
- Traces of configs that model a superseded rule are classified by config, not replayed by bending the code to them.
- Each trace gets one of four verdicts: clean, diverged, skipped, stopped (a trace of a superseded rule) ([examples](references/examples.md#replay-verdicts)).
- Every replay exception gets a ruling: the model learns the code, the code is fixed as its own change, or the defect is kept and pinned. Never a silent skip list.
- A model observable must be observable in the code. A model that decides by information the implementation cannot have (an ID order where the code sees only send order) produces traces no code can follow.
- After regenerating a corpus, check that the key actions are still covered, and raise the simulation count if not ([examples](references/examples.md#coverage)).
- Go: a helper library for replaying a corpus against Go machines is planned. Until it lands, this skill sets no rules for the replay harness beyond those above.

## Running TLC safely ([examples](references/examples.md#running-tlc))

Two scripts in this skill, under its base directory, replace a hand-written runner and whole-file reads. `scripts/check-configs [--jobs N] [--workers N] [--record FILE | --compare FILE] PATH...` runs the configs of a model directory through TLC, checks that each `*Bug.cfg` fails on the property its `\* EXPECT:` line names and every other config passes, and prints one line per config (verdict, distinct states, depth, status), never TLC's own output; `--record` before a change and `--compare` after it mark every changed verdict or state count. `scripts/tla-outline FILE.tla` prints each definition with its line range, so read a spec by range, not whole.

- Cap the heap and the direct memory in the repository's TLC wrapper (`-Xmx6g -XX:MaxDirectMemorySize=2g`), not per invocation, so no run can forget it. The JVM defaults to a quarter of RAM; two uncapped TLC runs plus a test suite will exhaust a workstation.
- Bound concurrent TLC runs machine-wide: one at a time, or a fixed number of slots that start a run only while enough memory is free. The lock or slot file lives at a machine-wide path; a lock in one session's scratch directory serialises nothing against another session.
- Give the worker count explicitly and divide the cores among the instances running: `auto` for a sole instance, a fixed share otherwise. One worker is never the intent; it is the command-line default.
- Never run `make -j` over TLC targets.
- Check one spec directory at a time while working; the full suite is for merges.
- TLC instances that run at the same time each get their own temp and metadata directories; a shared one shows up as a parse failure at end of file that passes on rerun.
- A fresh worktree needs the TLA+ tools (jar, JDK) in place before any run; a missing toolchain makes every config report as failed, which reads like a model regression.

## Verification discipline ([examples](references/examples.md#verdicts))

- A Bug config passes review only if it fails on the property it names. "It failed" is not enough; check which invariant or property TLC reported. The config names it on an `EXPECT` line, and the runner reports a failure on any other property, or a parse or evaluation error, as wrong ([examples](references/examples.md#expect)).
- Give every invariant teeth: a mutation config (the fix removed, a guard dropped) that the invariant catches, and a matching mutation in the code that a test catches.
- **A planted bug is never part of the real spec** ([examples](references/examples.md#planted-bugs)). A reader of the spec must be able to take every line as what the design does.
    - **Its own module.** `Pool.tla` holds the design. `PoolBugs.tla` extends it and holds every planted bug. `Pool.tla` has no fault constant, no `Mutation = ...` test and no mention of a bug.
    - **Its name starts with `Buggy`,** followed by the name of the definition it replaces: `BuggyIsAnswerCurrent` replaces `IsAnswerCurrent`. Two bugs in one definition add what differs: `BuggyIsAnswerCurrentNoBatch`. The naming rules apply to the part after `Buggy`.
    - **Its header says** what is wrong, what it replaces, which config uses it and which property must fail.
    - **The Bug config swaps it in** with `CONSTANT IsAnswerCurrent <- BuggyIsAnswerCurrent`. Only a named definition can be swapped, so give the guard that the bug breaks its own name in the real spec.
    - **A constant stays only for a choice between real designs,** such as the code as it is and the fix proposed for it. Once the choice is made, the rejected version is deleted or moves to the bugs module.
- **A mutation removes a guard; it never builds the bug.** A mutation that itself writes the bad value (emits the duplicate answer, sets the forbidden flag) shows that the property can read the violation, not that the design prevents it. Say which kind each mutation is ([examples](references/examples.md#mutations)).
- A property that holds by construction, because the guard, the precondition or the assignment *is* the property, proves nothing in the passing config. Its only evidence is its Bug and mutation configs; the README says so.
- Check that a passing config is not vacuous: an invariant over a state the config never reaches passes for nothing. Each action and each branch a property depends on has a probe, a `*ProbeBug.cfg` whose "never reached" invariant must fail ([examples](references/examples.md#coverage)).
- Every guard that discards an input (a stale generation, a closed flag) has a probe that a wanted input still acts under it, and a property saying what follows the discarded one. A guard that drops every answer passes every safety invariant.
- A property's name is not its coverage. Before relying on one, mutate the model so the named thing happens and see the property fail.
- Narrow a property's English to what it reads. "Asks nothing of the node after Close" over a variable only one input writes is "no ladder input acts after Close"; either widen what is recorded or narrow the sentence.
- Safety alone is not a design. Wherever the code exists to make something happen (a retry, a recovery ladder, a wake), a liveness property says it eventually does, with its own Bug config.
- A config whose verdict is unchanged is evidence about the model, not the code. Say which code revision a config describes, and re-read the code before citing it as current.
- A config's expected outcome is in its name (`*Bug.cfg` fails, everything else passes), and the runner reports "as expected" or "wrong", not raw pass/fail.
- Record states and time per config before and after any change to a spec; an unexplained drop in distinct states is a lost behaviour until an ablation or a `VIEW` comparison shows otherwise ([measuring](references/reductions.md#measuring)).
- A model one person wrote and nobody else read is unverified. Before code is built on a high-risk spec, a reviewer who did not write it reads the port mappings against the code, and says which traces and configs they did not read.

## A violation, or a suspicious pass ([details](references/triage.md))

When TLC reports a violation, the model, the code or the design is wrong, and the trace does not say which.

1. Read the whole trace, not only the violated property's name.
2. Find every step of the counterexample in the code, citing file and line. A step with no code counterpart is a model bug.
3. Check the model's port mapping and error mapping against each return of the real port, the non-error "busy" and "not current" results included.
4. Reproduce it as a failing test in the code, forcing the trace's interleaving through injected ports and the fake clock.
5. Classify: **model bug** (fix the spec, log it, rerun every config), **code bug** (the test, then the fix as its own change; the Bug config stays), or **design gap** (both are faithful to a design that is wrong or silent; it goes to the design's owner as a ruling, with both shapes behind a switch).

A test that passes does not make it a model bug: name the step the test could not force first.

A pass can be wrong too. Before trusting one, rule out a vacuous pass, a missing interleaving, a guard that drops what the property needed, a port mapping the code contradicts, and a fix that holds by construction ([checklist](references/triage.md#a-pass-that-is-wrong)).
