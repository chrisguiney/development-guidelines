---
name: core-guidelines
description: Language-neutral development rules for writing, refactoring or reviewing code in any language - scope of a change, refactor steps, design inputs, layout, naming, size caps, dependencies, pure computation vs I/O, design patterns (state machines and effects, handles, ports and adapters, snapshots, generations, outbox), errors, logging, secrets, untrusted input, locks, waits and grants, lifecycle and shutdown, assertions, metrics, comments, specifications, tests. Use before writing or reviewing code; then load the language skill (for example go-guidelines) for its specifics and examples.
---

# Core development guidelines

New code meets every rule below, even where the surrounding file does not. Language skills (`go-guidelines`, ...) apply these rules to one language and carry Do and Don't examples; [`sql-guidelines`](../sql-guidelines/SKILL.md) applies them to code that talks to a database, in any language.

- Tests are code: every rule applies to test files too (layout, blank lines, naming, size caps, structure, locks, comments). The Testing section adds rules for tests; it exempts them from none of the rest.
- Write for a reader new to the project and its domain: a component's job is obvious from its name and where it lives.
- Rules marked **(enforce)** are enforced by a test where the repository has one, such as an architecture test. Check the rest in review.
- Code that does not meet a limit yet goes in an allowance file. That file only shrinks; no entry is added.

## Nomenclature

Terms with a specialised meaning here (port, shell, effect, handle, refusal, Bug config, ...) are defined by topic, with sources, in the [nomenclature](references/nomenclature.md).

## Scope of a change

A change either refactors or changes behaviour, never both. Mixed together, a reviewer cannot tell which lines change what the code does, and a regression cannot be bisected to either half.

1. **Refactor first, then change behaviour.** Land a pure refactor (tests unchanged and passing), then the behaviour change on top as its own commit or pull request.
2. **If you are not explicitly refactoring, leave the surrounding code alone.** No renames, reformatting, extracted helpers or "while I'm here" cleanups next to a fix.
3. **Choose one:** refactor first, or make a surgical change now and come back for the refactor later in its own change.
4. A refactor changes no test's expectations. If an expected result has to change, it is a behaviour change.
5. **Plan a large refactor before writing it; don't wing it.** Anything that spans several modules, moves ownership of state or locks, or takes more than a few pull requests gets a written plan, reviewed before the first line of code. The plan names:
    - the target design, with a diagram of the components and what calls what;
    - the ordered steps, each landing on its own with tests green;
    - the model work that lands ahead of each step, for stateful code;
    - how behaviour is shown unchanged at each step: tests that move, tests that stay, the model's verdicts and trace replay, any parity check;
    - what is measured for performance, before and after;
    - where it can stop halfway and still leave the code better than it found it.

### Refactor steps ([details](references/refactoring.md))

- **A commit either moves code unchanged or reshapes it in place, never both.** A move with edits in it cannot be reviewed as a move.
- Order each stage: move, then model, then reshape. Never redesign while moving. The reshape is finished in the model before its first code commit ([Model first](#model-first)).
- **Remove or replace a lock only on evidence of what it excludes** ([details](references/refactoring.md#removing-or-replacing-a-lock)). First list every acquisition and every pair of operations it keeps apart, then state the invariant each pair protects, or show that the pair shares no state. The replacement must cover every row: the model fails each row without the replacement and passes with it, and a test drives each pair concurrently.
- Swap a lock in one commit, every site of it. A half-swapped lock excludes nothing: old sites and new sites no longer exclude each other.
- Before a reshape: route the tests through one fixtures file, pin every deliberately kept defect with a deterministic test, and port an old type's tests to its replacement before deleting it.
- Merge the upstream base before each wave of work.
- Each fix's commit body says `Fail-before: <mutation> -> <test> fails`.

### Before designing ([details](references/refactoring.md#before-designing))

- Re-read the code at head. Notes, plans and models cite an older revision.
- A design states what it did not verify, and lists code facts that contradict it as open questions before its plan.
- Count lock sites by acquisition, not by mention.
- Boolean parameters are modes: count them and name the programs before decomposing.
- Enumerate entry points, sets of state and goroutines separately; design to the sets of state.
- "Which tests change under rule X" is a run, not a guess.

## Layout

- Separate the steps of a function with blank lines: around every block statement (loops, conditionals, switches, deferred calls) except an error check that stays under its call and a deferred release that stays under the acquisition it releases, after a lock's acquire-and-release prologue, before declarations that start a new step, before the final return of a body longer than two statements, and after any statement that spans several lines. A call into another component (a child, a port) and a self-check each stand apart, a check of a value stays under the line that produced it, and the body reads as groups, one per step. Code with no vertical space reads as one undivided task.
- Build a value once all its parts are known, in one expression. Don't create it half-empty and fill it in with assignments afterwards.
- Document every field of a type: what it holds and how it is used, directly above the declaration. A lock keeps its `protects a, b, c` comment instead (see Concurrency).
- Package or module documentation lives in one place, the file the language reserves for it.
- Order a file: constants, then package-level variables, then type aliases, then interfaces, then exported types, then unexported types, then free functions; within constants and variables, exported before unexported. Each type is followed by its constructor and then its methods, never interwoven with another type's. A free constructor is the exception to free functions going last: it sits directly after its type's declaration.
- A shell's handle types live together in one file named `handles`, so that a reader knows where to find them.
- Put a blank line before each comment inside a block, unless the comment is the block's first line.
- Group successive declarations of one kind into one block.

## Naming

- Short, human-readable words; aim for 20 characters or fewer. The module and the parameter types carry the rest.
- No Java-style compounds: no `Manager`, `Helper`, `Impl`, `Util`, and no name that repeats its module.
- No umbrella names that collect whatever did not fit elsewhere (`Book`, `Hub`, `Core`, `Manager`). Name the one job.
- No `-erer` names. A name must not suggest another concept: `st` names a State value and nothing else, so `st` for a step reads as state.
- Module and package names are one plain word; no `utils`, `common` or two words run together.
- Name a function for the one thing it does.
- A function that does work (mutates, translates, records, performs) is named with a verb: `applyTurnEffects`, `recordRequest`, `forwardSettles`. A noun or past participle (`turnEffects`, `admitted`, `settles`) reads as an accessor, and nouns are kept for accessors that return state (`View`, `Generations`).

## Size

| Unit | Limit | How |
| --- | --- | --- |
| Function length | 80 lines | test (enforce) |
| Nesting depth | 3 levels; aim for 1 | test (enforce) |
| Function results | 2; past that, return a composite | review |
| Exported members per type | 20 fields plus methods; past that, split | review |
| Unexported methods per type | 16 | review |
| Domain ports per component | about 7; more means it does two jobs. System ports (clock, logger, metrics, tracer) do not count | review |
| File | 3,000 lines is big; split well before it | review |
| Package or module | about 25 files; past that, split | review |

A table test's case table, its data lines, does not count toward the function-length cap; the rest of the test function does.

Reduce depth with guard clauses and early return; turn a long loop body into a method on a small per-iteration type; choose a mode once at construction instead of branching on a flag at every step.

A cap that blocks a change says the unit does too much: factor the behaviour out into its own structure. Bookkeeping is the usual candidate, such as the set of parked callers a shell wakes (a wait set with explicit park, wake and withdraw, used under the shell's lock), a retry schedule or a window of in-flight requests. Never fit under a cap by merging two operations into one call whose meaning depends on its caller or on order, by inlining a second entry point that bypasses the shared one, or by moving code into a free function that still reaches into the type. Each of these dodges meets the number and keeps the problem ([Go examples](../go-guidelines/references/examples/size.md#size-caps)):

- a dependency bundle counted as one dependency: every domain-port field of a `Ports` struct still counts, and a bundle that hides the number keeps every dependency;
- a grab-bag result struct or out-parameters to beat the result count: unrelated outputs mean several jobs;
- embedding, or a sub-struct holding the same methods, to beat a method cap: the methods still serve one overloaded type;
- closures, or positional `step1`/`step2` helpers sharing one mutable struct, to beat length or depth: it is still one function, split by position;
- bigger files to beat the files-per-package cap: the package does as much as before;
- a test's case table hoisted into a package variable: the table's data lines already do not count, and the variable is shared mutable state;
- toggle methods (`SetDraining`) that make one call mean two things;
- inlining a helper to beat a method count: the logic is duplicated and the job count is unchanged.

## Structure

- Low coupling, high cohesion: each component has one obvious responsibility and reaches others only through narrow interfaces declared by the consumer.
- **A package's API is its own.** Nothing a package exports (a signature, a struct field, a returned value, an embedded type) names a type from one of its internal packages, even when the package is itself internal, so that its callers never import its internals and its internals can change without touching them. Declare the package's own type and translate at the boundary.
- A type's fields are all exported (plain data, no behaviour) or all unexported (behaviour through methods), never mixed.
- Dependencies form a DAG. An injected implementation is never the caller, a pointer to it, or a closure over its state; results flow up as return values.
- **No circular pointers** (enforce). No value reaches itself by following pointers: no parent holding a child that points back, no two values pointing at each other. A child that needs its owner's state gets it as an argument from the owner's method. A handle may point at the value that issued it: that is a cycle only if the issuer, or a machine it owns, also keeps a pointer to the handle.
- **Pure computation is apart from I/O.** A function either computes or does I/O, not both. Pure functions take values and return values (no database, network, clock, file or global state) and are tested with tables of inputs and outputs. The I/O around them stays thin: read, compute, write.
- Where an upstream or reference implementation has the same boundary, take it, and name the upstream file so the two can be read side by side.

## Errors, logging and secrets

1. Every function that does I/O reports failure to its caller (an error return, a result type); it never crashes, swallows the error, or logs and carries on.
2. Wrap each error with the operation and the non-sensitive identifiers it ran on, keeping the original matchable.
3. Sensitive data never goes into an error or a log, at any level: keys, seeds, mnemonics, passwords, tokens, signed payloads, credentials in connection strings, personal data. Log an identifier or a fingerprint instead. Types holding secrets print a redacted value.
4. Log structured key-value records with short, stable `snake_case` keys.
5. Give values in units a human reads at a glance: durations, `12 MiB`, plain integer counts, percentages. Never make a human read E notation or raw nanoseconds.
6. **Don't log a cancellation.** It is expected: shutdown, or a caller that went away. Return it so the caller stops, and log nothing. A deadline that expired is a timeout, not a cancellation, and is reported like any other failure.

## Untrusted input

Everything from outside the process is hostile until validated: requests, peers, files, environment, config, and storage another process can write.

1. Validate at the boundary, once, into a typed value; inner code accepts the type, not raw strings or bytes.
2. Allowlist what is valid; never blocklist what looks bad.
3. Bound every read: body size, item counts, nesting depth. Check a length field before allocating from it.
4. SQL always uses query parameters, never string building. Identifiers that cannot be parameters come from a fixed allowlist. The rest of the database rules are in [`sql-guidelines`](../sql-guidelines/SKILL.md).
5. No shell: run commands with an argument vector. Confine user-named paths to a root. Render HTML with an escaping template engine.
6. **Peers and protocol inputs get resource limits.** A peer (another node, the other end of a wire protocol) can be slow, malicious or broken, and one peer must not exhaust what every peer shares:
    - a depth limit when decoding or walking nested input, checked as the walk descends, so a deep message cannot exhaust the stack;
    - a deadline on every read and write to a peer, renewed per message, so a silent peer cannot hold a task and its buffers;
    - per-peer quotas (requests in flight, bytes buffered, messages per window) with backpressure: stop reading from a peer over quota rather than buffer without bound;
    - errors a peer can trigger are logged at a limited rate and always counted, so one peer cannot flood the log;
    - arithmetic on untrusted lengths and counts (`offset + length`, `count * size`) is checked for overflow before it allocates or slices;
    - secrets (tokens, MACs, password hashes) are compared in constant time.

   These limits apply by default to peer and protocol inputs. A client-facing API follows its project's policy; where that forbids default limits, each limit is an option the client opts into.

## Design patterns ([catalogue](references/patterns.md))

Reach for a recognised pattern when the problem is the one it solves, and name it in the package documentation. The ones in use, each detailed in the catalogue:

1. **Functional core, imperative shell**: side-effect-free machines return effects as data; one thin shell with one leaf lock steps them and performs the effects. One effect switch handles every effect; each effect has one delivery contract (idempotent, versioned, acknowledged, notify-only) and one behaviour, never chosen by its fields, or becomes state. **Every input is atomic: it is applied in full or rejected.** A rejected input returns an error, changes no state and returns no effects; there is no partially applied state. Check everything that can reject before changing anything. Every machine has a Mermaid state diagram, and every shell a Mermaid sequence diagram, in its folder's `README.md`, updated in the same commit as the code. A port's outcome returns to the machine as an input named for what happened (`InsertFailed`), never for the reaction (`RecoverFailedInsert`); success and failure are separate inputs, and the machine, not the shell, decides the response.
2. **Handles**: an obligation that outlives a call is a value from `Start`, closed by `End`; holding it is the proof. A handle may point at its issuer; the issuer and its machines never point at the handle. Nothing in the language makes a caller end a handle, so three things do:
    1. **Documentation.** `Start` says the caller must end the handle on every path, immediately after a successful start (`defer h.End()`), what the held handle blocks (writers, Close), and what the holder must not wait on while holding it. Every interface that passes the handle on repeats the obligation.
    2. **`End` is idempotent.** A second `End`, from a `defer` after an explicit `End`, from a copy of the handle, or from another goroutine, does nothing and is safe; only the first releases. A handle whose `End` misbehaves on a second call turns every early-return path into a hazard.
    3. **The model.** Every acquisition in the model releases on every path, including errors and cancellation, and the model checks that Close returns only after every handle ends. Drafting code from the model keeps each acquisition paired with its release.
    4. **Tests.** Every place that takes a handle has a test of each way out (success, error, early return, cancellation) that checks the issuer holds no handle afterwards; the issuer has a test that Close waits for a held handle, and a test that ending a handle twice releases once.
3. **Turns, permits and pins**: exclusions as machine state, granted FIFO, never the shell lock.
4. **Ports and adapters**: consumer-declared interfaces, injected through the constructor, forming a DAG. A shell's external dependencies, the clock and logger included, are its ports: one value named `Ports`, passed to the constructor and held once. Ports are of two kinds: **system ports** (clock, logger, metrics, tracer), the same in every component and exempt from the dependency cap, and **domain ports** (stores, the chain, other shells, network clients, policies), which count; both are injected, never ambient.
5. **Sealed unions**: a closed set of variants consumed by an exhaustive switch.
6. **Strategy by descriptor**: one descriptor per variant, chosen at construction, instead of switches in logic.
7. **Snapshot publication**: readers read an immutable published snapshot and recheck its version at use.
8. **Generations**: optimistic concurrency; work revalidates the generation it started under.
9. **Broadcast wake**: one shared change signal, swapped under the lock and fired after it.
10. **Wait set**: one channel per parked waiter, with explicit park, wake and withdraw; a wake before the park is kept; empty at Close.
11. **Transactional outbox**: post-commit steps recorded with the change, run in order, idempotent.
12. **Publish and subscribe**: publish after unlock; every subscription states its full policy.
13. **Single owner**: each loop has one owner; others enqueue on it; a caller-paced loop is a pull method.
14. **Lock hierarchy**: ranked locks acquired in ascending order, checked as data.
15. **Reference model**: behaviour stated once in a model, written before the code, and checked against it by property tests, debug checks and trace replay.

## Concurrency ([details](references/concurrency.md))

- **Locking is encapsulated.** A lock is never part of a public interface: callers never lock, and nothing exported asks them to.
- Each lock is a private field of the type whose fields it protects, declared next to them with `// protects a, b, c` (enforce).
- **Only the owning type takes its lock** (enforce). A method of one type never locks another type's mutex, even in the same package. If it needs an operation done under that lock, the owner provides a private method that takes the lock and does it. Two types never share one lock.
- Write down the lock order, outermost first, and pin it as data: one rank list, a table test that every program acquires in ascending rank, a debug check at each acquire. A leaf lock wraps no call that can block, take a lock, or reach a port. It may call lock-free values its owner holds exclusively (machines, wait sets, state structs).
- Never hold a lock across an event publish, a blocking send, a network call or a wait for a shared resource.
- No atomics where the lock already taken would do.
- Wakes are a broadcast over one shared change signal ([broadcast wake](references/patterns.md#9-broadcast-wake-a-change-signal)), or a per-waiter wake through a wait set ([wait set](references/patterns.md#10-wait-set-a-wake-per-waiter)). A wake admits every consecutive queued request it frees. Grants are FIFO. A release never waits.
- Request two exclusions in sequence, in a documented order; never both at once.
- On a serialized resource (a single database writer, one connection, one event lane) keep work short, never block it on another lock, and measure changes to that path before they merge.

### Lifecycle

- Every background task has one owner, one cancellation signal and one join point. The owner that starts it stops it; every blocking operation observes cancellation; timeouts come from the cancellation context, never a bare wait.
- **Every sleep is interruptible.** A delay, backoff or retry wait ends as soon as the cancellation signal fires, so shutdown never waits for a sleep to run out.
- **Every wait has a way out,** so nothing takes long to close:
    - **Blocking I/O can be hung up.** A read or write blocked in the operating system doesn't observe a context. Give it a deadline, or let the closing side close the connection or file to end it.
    - **Lock waits are short.** A lock guards a few field updates, never I/O or a wait on another task. A wait that can be long goes over a channel or a condition the waiter can abandon.
    - **No long channel wait without the cancellation signal.** A send or receive that can block for long selects on the context too.
    - **Every network operation has a timeout or deadline:** dial, handshake, each read and write, each request.
    - **Cancellation flows down through contexts.** A function that can wait takes the caller's context and passes it on; it never starts a fresh one to wait on.
- Lifecycle takes one of three forms, chosen by what the component owns:
    1. owns goroutines: the constructor starts them; `Close(ctx)` is the one shutdown call ([Close](#close));
    2. owns none: its handles are its lifecycle, and it has no lifecycle methods;
    3. a loop its caller drives: a blocking pull method (`Next(ctx)`).

  No separate `Start` after the constructor.
- The top-level close computes one deadline and passes it to every component's close. Close order: producers first, then the loops they feed, timers and drivers last. A loop blocked on I/O may return only through a timer.
- A method returns an error only if it can observe closed, does I/O that can fail, or waits on a context that can end. Enqueues and releases return nothing.
- **A task that can fail fatally belongs to a group whose owner observes the failure.** Background tasks generally cannot fail fatally: they handle a failed item (log it, count it, retry or drop it) and stop only on cancellation. A task that can fail fatally runs in a group whose first failure cancels its siblings and reaches the owner through its join (`Close`, `Wait`). A task never logs a fatal error and exits on its own, leaving the owner running without it.
- Never start a background task from a callback another component runs; the callback enqueues on the owner, and the enqueue never blocks while the caller holds an exclusion the owner needs.

#### Close

This is the one statement of what `Close(ctx)` does; other rules, skills and examples link here. `Close` initiates shutdown and finishes it, in three steps:

1. **Refuse.** New work and new handles get the closed error from now on. Refusing is the first step of `Close`, never a separate public call.
2. **Cancel and wait.** `Close` starts cancellation of outstanding work and waits for every task it owns and every handle it issued to finish. Handles respect cancellation but may complete their in-flight work.
3. **Return.** `Close` returns only once all of them have finished. **When `Close` returns, no handle is outstanding** and no task is running; a later `End()` is a no-op or returns the closed error without touching released state.

The context does not cut the wait short. When it ends first, `Close` escalates cancellation (aborts the in-flight work it was letting finish, ends handles whose work can be abandoned safely) and may log the handles and tasks it is still waiting on, but it still returns only after they finish.

## Assertions

State each function's contract as pre- and post-condition checks that run in debug builds and tests and cost nothing in release builds. Expensive checks (iteration, allocation, I/O) must be removed by the compiler in release builds, and checks never have side effects.

- A check relates several fields, state to an exclusion, or state to its history. It never restates the line above it.
- **Model constraints become code checks, and code checks become model constraints** ([contracts both ways](references/model-driven.md#contracts-both-ways)). A model invariant one component's state can express is a self-check; an action guard is a refusal or a precondition; what an action establishes is a postcondition. In the other direction, a precondition is an action guard or an invariant, and a self-check is an invariant.
- Every model invariant has a code check or a named test, and every code assertion has a model counterpart or a recorded reason why not (it is over pure computation, or observation only).
- A value or order the model assumes (a positive timeout, a queue taken first-in-first-out) is pinned by a check where it enters the code.
- A debug check holds in every legal state, shutdown interleavings included. For stateful code, check it in the model before writing it ([Model first](#model-first)); a check that fires on a legal path is a defect in the check.
- Dropped handles are found by an idle check at test cleanup and a static rule that every `Start` has an `End` on every path, not by a runtime check.

## Model first

Model-driven development is the default for stateful code, in new work and in refactoring alike ([details](references/model-driven.md)). What gets modelled depends on whether the code has state over time.

- **Stateful code is modelled first.** Code whose correctness depends on interleaving, ordering, lifecycle, locks, exclusion or a state machine is modelled before it is written or changed (`tla-guidelines`). The loop is model, test, code, review, and back to the model.
- **Every design change goes into the model before the code**, a refactor's as much as a fix's, in four steps: reshape the model, see the property fail without the change, see it pass with it, and mutate each new guard to see it caught. Drift stays bounded by one change, and a design that does not work is found before any code moves.
- **Code starts when the change is done in the model** ([the gate](references/model-driven.md#done-in-the-model)): checked as above, state counts recorded, actions mapped to code, coverage rows and the DRIFT log updated, the trace corpus regenerated, and the model committed. The code change's brief names that commit.
- **Every review change goes back into the model**, before it goes into the code.
- **Pure code goes straight to a failing test.** A computation with no state over time (a fee formula, a decoder, a validation rule) gains nothing from a model of interleavings. Write a failing table test, plus a fuzz target where the input is untrusted, then the code.
- Code with both splits along the line between pure computation and I/O (see Structure): the machine and its shell are modelled; the pure functions they call are table-tested.
- **Code that started without a model is caught up by risk**, tracked in a coverage matrix with one row per input and effect, each rated for fidelity and checked mechanically against the code ([coverage](../tla-guidelines/references/coverage.md)). "Has a model" is not "is covered": a row whose model has drifted from the code counts as uncovered.
- **A model violation is a model bug, a code bug or a design gap**, decided by finding each step of the trace in the code and reproducing it as a failing test ([triage](../tla-guidelines/references/triage.md)). A design gap goes to the design's owner, not to whoever found it.
- Where agents do the work, each role is its own dispatch, at the lowest tier that can verify its own result.
- Model and code are kept in step by the same commit discipline as code and tests: the spec, its coverage rows and its corpus change together, on an integration branch that pairs with the code's ([keeping in sync](references/model-driven.md#keeping-in-sync)).

## Observability

- Name a metric for what it measures, in base units, with the unit as a suffix: `_seconds`, `_bytes`, and `_total` on counters. Never milliseconds, and never a unit only in the help text.
- Labels have bounded cardinality: values from a small set fixed in code (a result, a message type, a stage). Never a peer id, address, hash, key or user id as a label value: each new value is a new series, kept forever.
- Choose the type by the question: a counter for events (rates come from the query), a gauge for a level that goes up and down, a histogram for a distribution such as latency or size, with buckets chosen for the range that matters.
- Register each metric once, in the component that owns the state, on a registry passed to its constructor. A library never registers on the process-wide default registry.
- Metrics observe; they never decide. No code reads a metric to choose what to do; it reads the state the metric reports.
- **Never rename or remove a published metric without a deprecation path**: dashboards and alerts depend on the names. Publish the new name beside the old one, mark the old deprecated in its help text and the release notes, keep both for at least one release, and remove the old one only after its dashboards and alerts have moved (enforce: compare the registered set before and after; a missing name needs a deprecation entry).
- Each component registers the metrics for the state it owns. Add metrics that answer a real operational question: wait and hold time on shared resources, step durations, staleness, background jobs started, finished and discarded.
- Trace each logical operation and its stages, with names defined once as constants.

## Comments and documentation

- Comment why: an invariant, a non-obvious algorithm, a gotcha. Each major block of a function body carries a brief comment saying why it runs and to what end; one line where one line will do. A conditional step's comment reads "If <condition>, then <effect>, so that <goal>", and the goal names the concrete consequence, not a restated outcome. Delete comments that restate the code, label a block with what it does instead of why, or narrate history.
- Public API gets proper doc comments.
- **No walls of text.** A comment longer than four lines is split into paragraphs of one idea each, separated by a blank comment line. Where it lists cases, conditions, steps or consequences, write them as bullet points. A comment that still runs long after that is documentation: move it to the package or folder README and link to it.
- **Link to the specification** the code implements (RFC, CIP, protocol or format spec, formal model, upstream source file), to the section, at a pinned version where the spec changes over time.
- Don't cite an issue or pull request as a stand-in for the reason. A citation is fine in addition, for history on a problem that keeps coming back.
- Draw component structure, lock order, data flow, state machines and shell sequences as Mermaid in the folder's `README.md`, never in source comments, and change it in the same commit as the code it draws. The package documentation links to it.

## Testing

1. Test each component as a unit, built through its constructor, with dependencies injected (clock, store, network). Keep whole-system integration tests to a small safety net over startup, restart, recovery and lifecycle transitions.
2. No global seam variables for tests; make the value a constructor parameter.
3. Every component test checks for leaked background tasks after shutdown.
4. Remove an integration test only in the change that adds unit tests for the same behaviour, and list the pairs.
5. **Inject time**: a clock interface and a hand-driven fake. Tests that need real goroutines run in a deterministic-time bubble where the language has one. Never sleep to synchronise.
6. **Every invariant has a mutation that it catches**: break the guard, see the named test fail, restore. A mutation caught only by a timeout is a weak test.
7. Fuzz every machine. A coordinator over several machines needs an input encoding that produces only enabled actions.
8. A failing property-test run may write a failure file into the tree. A run that expects failures disables it and checks the tree after.
9. **Where a model exists, its traces are a test corpus for the package**: exported by script, committed in projected form, replayed against the machine on every run, and regenerated when the model changes. A model invariant is also ported as a property test named for it.
10. **Networking tests bind port 0** on the loopback address and read the port back from the open listener. Never hardcode a port, and never probe for a free one: between the probe closing and the test binding, another process can take it.

A unit test package stays under 60 seconds and 2 GiB under the race detector.

## Review checklist

- [ ] Behaviour unchanged for users, unless the change says otherwise
- [ ] Refactor or behaviour change, not both; no cleanups around a fix; large refactors have a reviewed plan
- [ ] Each commit moves or reshapes, not both; a lock swapped whole; kept defects pinned; `Fail-before` line per fix
- [ ] Design re-read against head; unverified points stated
- [ ] No function over 80 lines, nested deeper than 3 levels, or with more than 2 results; no new allowance entry
- [ ] Member, method and dependency caps met; fields all exported or all unexported; dependencies a DAG
- [ ] Names short and plain; no umbrella or `-erer` names; functions that do work start with a verb; each type has one responsibility
- [ ] Methods grouped by type, constructors under their type, free functions last; steps separated by blank lines; values built once, complete; every field documented
- [ ] Pure computation apart from I/O; interfaces narrow and declared by the consumer
- [ ] Machines free of locks, clocks, goroutines and I/O; exclusions over I/O are handles; every effect has one delivery contract and one behaviour, handled in one switch; a state diagram per machine and a sequence diagram per shell in the folder's `README.md`, matching the code
- [ ] I/O reports errors, wrapped with context; no secrets in errors or logs; structured logs with readable units
- [ ] Input validated at the boundary, reads bounded, SQL meets `sql-guidelines`, no shell
- [ ] No lock in a public API; each lock taken only by its own type; no circular pointers; locks documented and ranked; none held across blocking work; no atomics beside a lock
- [ ] Every wait has a way out: blocking I/O has a deadline or is closed by the closer, lock waits are short, long channel waits select on the context, every network operation has a deadline
- [ ] Every background task owned, cancellable and joined; one of the three lifecycle forms; one close call, one deadline; `Close` refuses, cancels and waits for every handle ([Close](#close)); every sleep interruptible
- [ ] Stateful changes modelled first, refactors included: reshape, fails, passes, mutation, done in the model before code; review changes factored back; pure changes start from a failing test
- [ ] Coverage rows, DRIFT log and trace corpus updated with the model; each model invariant paired with a code check or test, each code assertion with a model counterpart or a reason
- [ ] Every task that can fail fatally is in a group its owner joins; peer inputs have depth, deadline, quota, log-rate, overflow and constant-time limits
- [ ] Checks relate state, hold in every legal state and have a mutation that they catch; assumed values and orders pinned by a check
- [ ] Metrics in base units with bounded labels, registered by their owner, never read for decisions; renames and removals go through a deprecation path
- [ ] Unit tests through constructors, time injected, no sleeps, leak-checked, machines fuzzed, sockets on port 0
- [ ] Serialized paths measured if touched
