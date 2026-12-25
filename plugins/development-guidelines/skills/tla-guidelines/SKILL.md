---
name: tla-guidelines
description: TLA+ and TLC rules for modelling real code, Go services in particular - the model-first loop for greenfield, refactoring and defects, catching up unmodelled code with a coverage matrix and fidelity levels, concurrency and lifecycle, deadlock and liveness, TLC performance and sound state-space reductions, safe runs, verification discipline, telling a model bug from a code bug, and trace export and corpus replay. Use before writing, extending, optimising or reviewing any .tla spec or .cfg file, together with core-guidelines.
---

# TLA+ guidelines

`core-guidelines` applied to TLA+. Do and Don't examples and the reductions are in [tla-examples](../tla-examples/SKILL.md); coverage, corpus replay and violation triage are in [tla-replay](../tla-replay/SKILL.md). The Go examples apply to any language with threads and channels.

## Model-first workflow

The loop, the code gate and who updates what: core [model-driven development](../core-model-driven/SKILL.md).

- **Every design change takes four steps in the spec before any code or test is touched:**
    1. **reshape**: the new design goes in behind a constant, and the old shape stays selectable as a control;
    2. **fails**: a `*Bug.cfg` shows the property the change is for failing, on the old shape or on the code as it is;
    3. **passes**: the target config passes, deadlock check on, with a probe showing each new action is reached;
    4. **mutation**: each new guard, removed, fails the property that names it.
- A suspected defect in stateful code (interleaving, ordering, lifecycle, locks, exclusion, a state machine) is reproduced in the model before any test or fix is written: a `<Name>Bug` config that models the code as it is and fails, and a `<Name>Fixed` config that models the proposed fix and passes.
- A refactor that changes no behaviour still reshapes the model first: the new shape passes, every Bug config keeps its verdict, and the reachable states are shown equal ([reductions](../tla-examples/SKILL.md#measuring)).
- Then a test in the real code that fails for the same reason, then the code.
- Stress loops and reruns confirm what the model found; they never replace it. A flake that does not reproduce in isolation is a cue to model, not to rerun.
- Every review change goes back into the model, behaviour changes and findings alike: a finding becomes a new Bug config that fails on it. A change that cannot affect the model gets one line in the spec's README saying why.
- Model the test harness too when the defect is in a test: what the test waits for, and what that wait actually guarantees. "The gate is free" can mean started *or* rolled back.
- A config ending in `Bug` is one of three kinds, and its header says which: the code as it is, a mutation, or a reachability probe. Each carries a `\* EXPECT: <Property>` line that the runner enforces.
- Keep one as-is config with every switch at the code's present value. Configs that each isolate one defect with the other fixes on never show what the code does today.

## Traceability

- A spec names the code commit it models and, for every action, the file and line it stands for.
- Every difference between model and code is an entry in the DRIFT log ([format](../tla-replay/SKILL.md#the-drift-log)): what the code does, what the model does, why, and which config shows it. An entry is a **model-only choice** (deliberate, argued, permanent) or **drift** (open until one side changes); the log says which.
- Keep the code's `README.md` state and sequence diagrams consistent with the model: diagram states and transitions use the model's names for states and actions, or the name map is in the diagram.
- Re-check a model against the code it claims to model whenever that code moves; a model of an older commit hides the goroutines added since.
- Don't model names; model behaviour. An action named for a code method proves nothing: the guard, the state change, the refusal and each port outcome must match the code, read side by side.

## Coverage and fidelity ([details](../tla-replay/SKILL.md))

- **Catching up code that started without a model:** inventory its inputs, effects, locks (by acquisition, and every release between two steps of one decision), goroutines, channels and lifecycle before writing a spec ([inventory](../tla-replay/SKILL.md#inventory)).
- **Model by risk, in this order:** a lock released between the steps of one decision; `Close` and shutdown; fault accounting that decides recovery; handle lifecycle; wakes; then the rest. Pure arithmetic goes to property tests, not the model ([priority](../tla-replay/SKILL.md#priority)).
- **One matrix row per code input, return or effect**, naming the spec action and its line span, the configs that exercise it, its fidelity, and who verified it against which code and model revisions ([matrix](../tla-replay/SKILL.md#the-coverage-matrix)).
- **Fidelity is one of five:** exact, renamed, abstracted, drifted, unmodelled. Abstracted counts only when it meets a stated bar; drifted never counts as covered ([fidelity](../tla-replay/SKILL.md#fidelity)).
- A row is **covered** when its action is modelled and read, fires in a passing config, has a Bug or mutation config with teeth, and is replay-checked where a corpus exists.
- A row asserted from a spec's README or header, its action body unread, is flagged **unverified** and counted apart. It is a mapping claim nobody has checked.
- Audit a row by reading the action body against the code at the pinned revision: guard, state change, refusal, port outcomes, and what can step in between ([audit](../tla-replay/SKILL.md#auditing-a-row)).
- The summary is generated from the rows, never typed. A mechanical check diffs the code's input and effect types against the rows and fails on a type with no row, a row naming a type that is gone, or a stale summary; a missing code checkout reports skipped, not passed ([check](../tla-replay/SKILL.md#the-mechanical-check)).
- Code the matrix has no row for is still classified, function by function: modelled (an invariant names it), checked against reference vectors, a documented caller contract, or a gap. Report the gaps.
- Re-audit the affected rows when either side changes: the code revision moves past a commit touching a modelled file, or a cited action is edited.

## Concurrency, not just state

- Each goroutine (`go` statement, worker pool member, timer callback) is its own process, interleaving with the others. One action that does what several goroutines do hides every bug between them.
- A channel is a sequence with its real capacity and a `closed` flag:
    - send is enabled only when the channel is not full; an unbuffered channel is a rendezvous;
    - receive is enabled only when it is non-empty or closed; a receive on a closed, empty channel yields the zero value;
    - send on a closed channel and close of a closed channel are panics: model them as reachable error states and check an invariant that they never happen.
- `select` is a nondeterministic choice among its enabled cases. A `default` branch is enabled exactly when no other case is; model it, because that is where signals are dropped.
- A channel closed and replaced to wake waiters ("broadcast") is a generation counter; a waiter that read the old generation and the closer are separate steps, so lost wakeups are reachable.
- A mutex is an explicit holder. Split the critical section into steps only where something inside it can block (a channel send, a wait, a call that takes another lock); keep it one step otherwise.
- A wait group is a counter with `Add`, `Done` and `Wait` enabled at zero. Joins matter: model goroutine exit, and check that nothing outlives the owner that should have joined it.
- Model handles as counted obligations, and `Close` as one process following core [Close](../core-guidelines/SKILL.md#close): refuse, then cancel and wait, then return. Refusing is never an action a caller can take. Return is enabled only at zero outstanding handles, checked by `NoHandleAfterClose`, with a mutation that lets `Close` return with one outstanding. The context ending is a nondeterministic escalation step that changes how hard `Close` cancels, never whether it waits.
- Timers and timeouts fire nondeterministically once armed; don't model wall-clock time unless an ordering of deadlines is the bug.
- Context cancellation is a flag every blocked step can observe; a step that cannot observe it is a step that can block forever. Observing it does not end a handle at once: a holder that sees the flag may still finish its in-flight step, then ends, so `Close` waits on the holders' `End`, not on the flag.
- Bound every queue as the code bounds it. An unbounded model queue hides the deadlock where a lock is held across a send to a full queue.
- Use one shared module for the language's primitives (channel, mutex, wait group, once, timer) so every spec names them the same way and specs can be composed.

## Formulas and predicates

Decompose a formula until each named part can be read and checked on its own, and say what each part means.

### Types

- **Every formula has an `@type` tag: `predicate`, `fact`, `init`, `step` or `temporal`.** A `predicate` is a condition that is true or false and primes nothing. A `fact` is a value that describes something and primes nothing. An `init` constrains the initial state and primes nothing. A `step` relates the current state to the next and primes at least one variable. A formula that calls a step is a step, unless it is temporal. A `temporal` formula speaks about whole behaviours, with `[]`, `<>`, `~>`, `WF` or `SF`: `Spec`, the fairness conditions, and the liveness and action properties.
- **A predicate, fact or init contains no primed variable, and a step contains one.** A temporal formula may contain either, because it can hold an action such as `[Next]_vars`. A mechanical check verifies this.
- **The name follows the type.** A predicate starts with `Is`. A fact is a noun phrase. A step is a verb.

### Structure

- **Name the guard.** An action opens with the condition under which the step may run. That is a state predicate: it reads the state and primes nothing.
- **Name each fact about an input** that the action uses more than once, as a predicate of that input.
- **Name each value built from parts** (a record, a list, a bookkeeping value) as an operator. It takes the old value as a parameter and never primes a variable.
- **Keep the action to its shape**: the guard, the primed assignments and the frame. The right side of a primed assignment is one operator call or one field.
- **A step sets its variables itself.** Each primed assignment takes its value from a fact or a predicate, so every primed variable is visible in the step that sets it. A step never calls another step to set variables.
- **The `\E` over a set of outcomes or entries stays in the step.** It is the choice the model explores.
- **A step may dispatch to another step by name only when it sets no variables itself,** as `Next` and `CommandSteps` do.
- **Every action that primes a variable states its frame.** An `UNCHANGED` names each variable the step does not set. A variable missing from both sides is free to change on that step. A long frame is defined once, as a `vars`-style tuple, and checked to name every variable.
- **A formula that combines values does not also build them**. Each argument of a call, and each field of a record or an `EXCEPT`, is a name, a field, a constant or a call whose own arguments are as simple. Anything else becomes its own named fact or predicate.
    - The one thing built in place is a single set or sequence step on `@`, such as `@ \cup {NewEntry(c)}` or `Append(@, NewEntry(c))`.
    - A flag that records something seen is `@ \/ IsSomethingSeen(c)`, and the condition itself is the named predicate.
- **A record is made in one place, by its constructor, named `New` and what it is**: `NewUnverifiedBlock(c, block)`. No other formula writes that record's fields out. A step that changes a record uses `EXCEPT`.
    - **The constructor takes what the record is made from,** not one parameter for each field, and works the fields out. The limit of three parameters holds. If it cannot be met, the record is a parameter bag, or it holds two things that need a constructor each.
    - **Its header documents every field** with a `@field` line: what the value means and, where the code has it, which field it stands for.
    - **The first value of a state variable is a constructor without parameters,** such as `NewMachine`. Like `Init`, it lists every field, however many there are.
- **A `LET` binds at most three values, and each is a name, a field or a simple call.** A record, an `EXCEPT` or a conditional there becomes its own definition.
- **The limits are ceilings, not targets.** Split whenever a reader must hold an earlier line in mind to understand a later one.
- **No numbered versions of a value**. No `m1`, `m2`, `m3` built one from another. Write the result once, as one `EXCEPT` with a line for each field that changes, and name the value of each field.
- **A condition the code tests in two places is one named predicate,** not two copies that can drift apart.
- **Stop where a name adds nothing.** A two-clause formula reads well inline.
- **A formula is at most 12 lines long**. Comments and blank lines do not count. It also has at most three conditionals. Split a formula that goes over, even when the change that takes it over adds one line.
- **A formula has at most three parameters,** and each is something the design has a word for: a connection, an event, a batch.
    - **Don't pack parameters into a record or a tuple to get under the limit.** A record is natural when the code has that structure, or when a reader can say what it is without listing its fields. `[machine |-> m, effects |-> e, history |-> h]` is a parcel, not a thing.
    - **Don't pass what the formula only hands back.** The step assigns the history itself.
    - **Don't pass state.** A formula reads a variable directly, unless it is called with a later value of it.
    - **A formula that needs more does more than one thing.** Split it by what it works out, usually one formula for each primed variable.
- **Exception to the 12 lines:** a conjunction of primed assignments, in a step or `Init`, lists every variable however long.
- **Keep the primed assignments near the top of the call stack.** A reader who starts at `Next` must reach them in one or two definitions. This matters more than the line limit: never move a primed assignment down into a helper to make a step shorter. Shorten the values on the right side instead.
- **One step, one list of primed assignments.**
    - **Cases that set the same variables are one step.** The step lists the primed assignments once, and a named value picks the case with a `CASE`, one line per case. A new case is a new line there and a new named value, never another `IF` inside an existing value.
    - **Cases that set different variables are separate steps,** each with its own guard, its own full list and its own `UNCHANGED`. One list would need an `IF` that keeps a variable as it was.
    - **Cases that need their own fairness are separate steps** too, because fairness is stated for an action.
- **Splitting must remove what a reader has to hold in mind, not move it.** A step takes the input it acts on, and named definitions work out the rest. Ten values bound at the top and passed down to each case are the same formula with more headers.

### Layout

- **Records are multi-line.** A record with more than one field puts one field on each line.
- **Conditionals are multi-line.** `THEN` and `ELSE` each start a line, and each `CASE` arm gets its own line. A conditional stays on one line only when it fits on one line.
- **No nested conditionals.** A conditional inside another becomes sub-formulas, each one condition or one choice.

### Names

- **Spell names out.** No abbreviations, except those the code already uses. `GhostAfter`, not `GhAfter`; `NewMachine`, not `M0`.
- **A record that describes one step ends in `Record`,** named for what it describes: `NewFeedbackRecord`, `NewCommandRecord`.
- **A value derived from a variable's previous value is prefixed `Successor`.** `SuccessorGhost(g, f)` is the ghost after `f`; `SuccessorQueue(s, j, effects)` is the queue after the step. A value that does not read the previous value takes no `Successor` prefix.
- **A one-letter parameter is allowed only where its natural name is a state variable.** A parameter that stands for the machine is `s`, not `m`, because a parameter named `m` would hide the state variable `m`. The `@param` line says that `s` is the machine. Record fields may share the letter, since TLA+ keeps them apart from variables.
- **A name is true at the point where it is used.** A block that is sent to be verified is an `UnverifiedBlock`, not a `VerifiedBlock`.
- **Name for meaning, in the code's vocabulary.** `ExecuteFeedback`, not `Feed`, because the code calls the input feedback.
- **The module header defines its terms once.** Words such as run, queue, feedback, outcome, guard, ghost, stale, batch and successor get one definition each, and every comment uses them in that sense.

### Comments

Each formula has a header comment: prose, then tags, laid out like a javadoc block.

- **Tags come in one fixed order: `@type`, `@literal`, `@param`, `@field`, `@local`, `@reads`, `@next`, `@uses`, `@used-by`.** A blank comment line goes above it, so the tags stand apart from the prose. Each kind of tag is one group, and a blank comment line separates groups.

- **The prose says what the formula means to the design**: why its clauses exist, what the step does, and what breaks without them. It does not restate the clauses.
- **`@literal` reads the formula aloud, as one person would to another.** It is a bulleted list that follows the formula's structure. Each `/\` conjunct is a bullet at its level, and an `\E` or `\/` opens a nested list of its branches. Spell out the quantifiers and connectives: "there exists one `o` in `FeedOuts(f)` such that", "and".
- **Each parameter has its own `@param` line** saying what it is and how the formula uses it.
- **Each value read from state or from another formula has its own line:** `@reads` for state, `@uses` for operators.
- **Each `@local` binding and each `@next` primed variable has its own line.** For a `\E` binding, say what each field of the element means and what the choice covers.
- **`@used-by` says where the formula is called.**
- **A formula's header changes with it.** An edit to a formula re-reads its header in the same commit: each `@literal` bullet against the conjunct it reads, `@type`, `@param` and `@field` against the signature and the record, `@reads`, `@uses`, `@local` and `@next` against the names in the body, the prose against what the formula now means, and the `@used-by` line of every formula it starts or stops calling. A header that lists a variable as left alone, over a formula that now primes it, is false.
- Within a group, the descriptions line up in one column.
- **Sub-expressions get no inline comments.** Their meaning belongs in the header.
- **Every annotation goes on its own comment line.** `@type`, every other tag, and tool annotations such as Apalache's `@type:` never share a line with code, with prose, or with another tag. A tag's description may wrap onto continuation lines, but the next tag starts a new line.
- **A boxed comment closes in one column.** In a `(*** ... ***)` box, every line's closing `*)` lines up with the end of the top and bottom rules. Pad each line with spaces up to that column, and never let one line close early or run past it. When a line is too long for the box, wrap it, and keep the frame the same width.

Decomposing changes no verdict and, when it is a pure rename-and-split, no state count. If either moves, a clause changed too, and the change needs its own explanation ([verdicts](../tla-examples/SKILL.md#verdicts)).

## Deadlock and liveness

- Keep TLC's deadlock check on. A `Next` with an unconditional stuttering disjunct, or `CHECK_DEADLOCK FALSE`, hides every blocked caller.
- When a config must turn the deadlock check off (a modelled terminal state, or deadlocks known and reported elsewhere), the cfg says why, and a liveness property ("every call eventually returns") covers what the deadlock check would have.
- Liveness needs fairness: weak fairness on each process that must make progress, strong fairness only where an action is enabled intermittently. A liveness property without fairness fails for a trivial stuttering reason. Choose per action and say why in the spec.
- Safety (invariants, action properties) and liveness (temporal properties) live in separate configs.

## Composition

- Compose through interfaces, not by pasting specs together. Write a small abstract spec of what a component promises (its states, messages, agency, done and error), and check with TLC that the detailed spec refines it.
- Compose the abstract specs; keep detail in the component's own spec, checked once.
- Components that will be composed use the same names for the same objects (the send queue, the done channel, the registration), from the shared module.

## Performance

Shrink the state space before speeding up states (usually 10x against 5-10%).

- Run safety configs with `-workers auto`; the command line defaults to one worker. Liveness checking is single-threaded regardless.
- Keep a small-constants config for iteration; run the large one only once the small one passes. Most bugs appear at the smallest sizes that allow them.
- Use symmetry sets for interchangeable model values (peers, connections, workers): about n! fewer states. Only on safety configs, and only when sound:
    - the elements are model values, not numbers or strings;
    - no `CHOOSE` over the set or anything derived from it;
    - nothing orders or compares the elements, and no element is named in `Init` or `Next`;
    - the config checks no liveness property (TLC's liveness checking is unsound under symmetry).
- Choose atomicity deliberately: fine-grained steps only where goroutines interleave on shared state; coarse elsewhere. Too coarse hides bugs; too fine explodes the state space. Two code steps fold into one action only if no other process can step between them in the code (one lock held throughout); never across a lock release.
- Remove processes that only load initial state; enumerate the initial states instead.
- Model the order the code has, no more and no less. Nondeterminism the code does not have (a free pick where the code is first-in-first-out or sorted) adds states and traces no code can follow; an order the code does not guarantee hides every bug of the other orders. A deterministic choice (`CHOOSE`) replaces a nondeterministic one only where the code is deterministic there or the choice cannot change a checked outcome ([reductions](../tla-examples/SKILL.md)).
- Use bags, not sequences, when order does not matter.
- A ghost or history variable multiplies the state count by every value it takes. Keep it a flag rather than a counter, keep only what a property reads, and drop it per config with a `VIEW` where that config's properties do not read it.
- One feature per config: a config's subject is one switch, with the steps it does not read made atomic. Combining features multiplies their state spaces and blurs which one a verdict is about. Set a state budget per config (one for iteration, one for the full run), and put new behaviour in a side spec rather than a spec already over budget.
- Construct the set you need; don't generate a large set and filter it.
- Use a `VIEW` or state constraint that drops states only when the dropped part is provably irrelevant, and say why in the cfg.
- **Bind a value once in an action that has fairness.** TLC evaluates `ENABLED` for each fairness condition, and there it recomputes a `LET` value or an operator argument at every use. A value read several times, or a chain of `LET`s that use each other, multiplies the cost of every step. In the action, write `\E v \in {expr} : ...` in place of `LET v == expr IN ...`.
- **Compare distinct states per minute per worker, not only state counts,** after a change to a spec with liveness configs. If a run is ten times slower than its recorded rate, find the commit that slowed it before you shrink the model.
  - Divide by the run's `-workers` count, which TLC prints at the start of its log, because runs often use different counts. Record the count with the rate.
  - The division is only an estimate: workers share the machine, and more workers than free cores lowers each one's rate. For a before-and-after timing, use the same machine, worker count, TLC version and time limit.
  - To tell a costly liveness check from a costly model, time the same config with its fairness and temporal properties removed.
- **A run gets 30 minutes.** `check-configs` stops it there, counted from TLC's first output line. A config that needs longer is fixed, shrunk or split: find out first whether it has too many states or explores them too slowly. One that must stay longer says why in its cfg, as `\* TIMEOUT: <seconds> <reason>`.
- Profile before tuning: TLC's profiler shows which actions and expressions cost the most.
- After any optimisation, every verdict is unchanged.

### Reductions ([details](../tla-examples/SKILL.md))

Queue order, sort order, canonical form, symmetry, `VIEW` and atomicity grouping all cut states by asserting something about the code.

- A reduction is sound only when the code really guarantees what it assumes, the guarantee is cited by file and line, and an assertion or test in the code pins it, so that code which loses the guarantee fails there instead of leaving the model silently wrong.
- It hides bugs when the order is only usual (a scheduler, map iteration, arrival across connections, timers), when the bug is the reordering itself, or when the canonical form is read by an action.
- Keep a control config at small constants with the reduction off, checking the same properties.
- Measure before and after: distinct states, depth and every verdict. **A drop in distinct states needs a proof that no behaviour was lost**: the same reachable set under a `VIEW` projecting both specs onto the shared variables, with the new features off, plus an ablation that puts each reduction back alone and accounts for its share ([measuring](../tla-examples/SKILL.md#measuring)).

## Trace export and corpus replay ([examples](../tla-replay/SKILL.md#trace-export), [details](../tla-replay/SKILL.md))

- Before exporting traces, add an action variable recording which action took each step, and exclude it from the fingerprint with `VIEW` so it adds no states.
- Export two kinds: random behaviours of each passing config (a recorded seed, count and depth) and the counterexample of each Bug config, with the violated property and the failing step marked.
- Every trace file is stamped with its spec, config and a hash of the spec's modules. A replay or check fails on a stamp that does not match the model revision the corpus claims, so a stale corpus cannot pass.
- Replay a projected corpus: the action plus the compared variables only, small enough to commit, generated by a script and never edited by hand.
- Map every trace input to one code call and every compared variable to one view field, in a table beside the corpus. A replay that meets an input it has no mapping for fails; it never skips.
- Export and replay are deterministic: fixed seeds, sorted keys and sets, no timestamps or paths, so regenerating an unchanged spec yields identical bytes, and the replay uses no clock and no goroutines.
- Regenerate the corpus in the same change as the spec edit that alters it, and copy the projection to the code repository with the model commit it came from.
- Where the model grants in a later step than the code, export a `settled` flag and compare only settled steps. Where the code decides in one step, fold the model's steps into one rather than bend the comparison.
- The replay sees only the inputs of the component it drives. Other steps (shell, effect performance, environment, init) are skipped and listed. Keep a reviewed table of the expected first divergence of each counterexample; one that violates a skipped step's property is not expected to diverge.
- Traces of configs that model a superseded rule are classified by config, not replayed by bending the code to them.
- Each trace gets one of four verdicts: clean, diverged, skipped, stopped (a trace of a superseded rule).
- Every replay exception gets a ruling: the model learns the code, the code is fixed as its own change, or the defect is kept and pinned. Never a silent skip list.
- A model observable must be observable in the code. A model that decides by information the implementation cannot have (an ID order where the code sees only send order) produces traces no code can follow.
- After regenerating a corpus, check that the key actions are still covered, and raise the simulation count if not.

## Running TLC safely

Use this skill's scripts, not a hand-written runner or whole-file reads. `scripts/check-configs [--jobs N] [--workers N] [--record FILE | --compare FILE] PATH...` runs the configs of a model directory through TLC, checks that each `*Bug.cfg` fails on the property its `\* EXPECT:` line names and every other config passes, and prints one line per config (verdict, distinct states, depth, status), never TLC's own output; `--record` before a change and `--compare` after it mark every changed verdict or state count. `scripts/tla-outline FILE.tla` prints each definition with its line range, so read a spec by range, not whole.

- Cap the heap and the direct memory in the repository's TLC wrapper (`-Xmx6g -XX:MaxDirectMemorySize=2g`), not per invocation, so no run can forget it.
- Bound concurrent TLC runs machine-wide: one at a time, or a fixed number of slots that start a run only while enough memory is free. The lock or slot file is at a machine-wide path, not in a session's scratch directory.
- Give the worker count explicitly and divide the cores among the instances running: `auto` for a sole instance, a fixed share otherwise.
- Never run `make -j` over TLC targets.
- Check one spec directory at a time while working; the full suite is for merges.
- TLC instances that run at the same time each get their own temp and metadata directories; a shared one shows up as a parse failure at end of file that passes on rerun.
- A fresh worktree needs the TLA+ tools (jar, JDK) in place before any run; a missing toolchain makes every config report as failed, which reads like a model regression.

## Verification discipline

- A Bug config passes review only if TLC reports the invariant or property its `EXPECT` line names; any other property, or a parse or evaluation error, is wrong.
- Give every invariant teeth: a mutation config (the fix removed, a guard dropped) that the invariant catches, and a matching mutation in the code that a test catches.
- **A planted bug is never part of the real spec**.
    - **Its own module.** `Pool.tla` holds the design. `PoolBugs.tla` extends it and holds every planted bug. `Pool.tla` has no fault constant, no `Mutation = ...` test, and no comment that names or describes a planted bug, a mutation, or what one fails with. That evidence goes in the bugs module's headers and the README.
    - **Its name starts with `Buggy`,** followed by the name of the definition it replaces: `BuggyIsAnswerCurrent` replaces `IsAnswerCurrent`. Two bugs in one definition add what differs: `BuggyIsAnswerCurrentNoBatch`. The naming rules apply to the part after `Buggy`.
    - **Its header says** what is wrong, what it replaces, which config uses it and which property must fail.
    - **The Bug config swaps it in** with `CONSTANT IsAnswerCurrent <- BuggyIsAnswerCurrent`. Only a named definition can be swapped, so give the guard that the bug breaks its own name in the real spec.
    - **A constant stays only for a choice between real designs,** such as the code as it is and the fix proposed for it. Once the choice is made, the rejected version is deleted or moves to the bugs module.
- **A mutation removes a guard; it never builds the bug.** A mutation that itself writes the bad value (emits the duplicate answer, sets the forbidden flag) shows that the property can read the violation, not that the design prevents it. Say which kind each mutation is.
- A property that holds by construction, because the guard, the precondition or the assignment *is* the property, proves nothing in the passing config. Its only evidence is its Bug and mutation configs; the README says so.
- Check that a passing config is not vacuous: an invariant over a state the config never reaches passes for nothing. Each action and each branch a property depends on has a probe, a `*ProbeBug.cfg` whose "never reached" invariant must fail.
- Every guard that discards an input (a stale generation, a closed flag) has a probe that a wanted input still acts under it, and a property saying what follows the discarded one. A guard that drops every answer passes every safety invariant.
- A property's name is not its coverage. Before relying on one, mutate the model so the named thing happens and see the property fail.
- Narrow a property's English to what it reads. "Asks nothing of the node after Close" over a variable only one input writes is "no ladder input acts after Close"; either widen what is recorded or narrow the sentence.
- Safety alone is not a design. Wherever the code exists to make something happen (a retry, a recovery ladder, a wake), a liveness property says it eventually does, with its own Bug config.
- A config whose verdict is unchanged is evidence about the model, not the code. Say which code revision a config describes, and re-read the code before citing it as current.
- Record states and time per config before and after any change to a spec; an unexplained drop in distinct states is a lost behaviour until an ablation or a `VIEW` comparison shows otherwise ([measuring](../tla-examples/SKILL.md#measuring)).
- **A figure in prose is copied from a recorded run.** A state count, a depth, a number of configs or a verdict written in a README, a header, a DRIFT row or a description comes from the recorded output of the revision it describes (`check-configs --record FILE`), and says which file. Quote no state count or depth for a Bug config: its run stops at the violation, and they differ from run to run. Never type one from memory or from an earlier run. When the record changes, the prose that quotes it changes in the same commit.
- A model one person wrote and nobody else read is unverified. Before code is built on a high-risk spec, a reviewer who did not write it reads the port mappings against the code, and says which traces and configs they did not read.

## A violation, or a suspicious pass ([details](../tla-replay/SKILL.md))

1. Read the whole trace, not only the violated property's name.
2. Find every step of the counterexample in the code, citing file and line. A step with no code counterpart is a model bug.
3. Check the model's port mapping and error mapping against each return of the real port, the non-error "busy" and "not current" results included.
4. Reproduce it as a failing test in the code, forcing the trace's interleaving through injected ports and the fake clock.
5. Classify: **model bug** (fix the spec, log it, rerun every config), **code bug** (the test, then the fix as its own change; the Bug config stays), or **design gap** (both are faithful to a design that is wrong or silent; it goes to the design's owner as a ruling, with both shapes behind a switch).

A test that passes does not make it a model bug: name the step the test could not force first.

Before trusting a pass, rule out a vacuous pass, a missing interleaving, a guard that drops what the property needed, a port mapping the code contradicts, and a fix that holds by construction ([checklist](../tla-replay/SKILL.md#a-pass-that-is-wrong)).
