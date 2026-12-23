# Nomenclature

The terms these guidelines use with a specialised meaning, grouped by topic. Each entry gives the term and its aliases, what it means here (and where that differs from common use), where it appears, and its sources. **House term** marks a word the guidelines coin or narrow; the linked section is its definition. Full citations are under [References](#references). Go-only terms (`internal/`, `synctest`, `//sumtype:decl`, build tags, ...) are in the [Go nomenclature](../../go-guidelines/references/nomenclature.md).

## Architecture and dependencies

- **Component.** A unit with one job, built by its constructor, that owns its state and reaches others only through narrow interfaces. Here it is usually one package or module. Where: [Structure](../SKILL.md#structure). Refs: [Stevens, Myers and Constantine 1974][stevens1974].
- **Cohesion and coupling** (high cohesion, low coupling). Cohesion is how closely the parts of one component serve one job; coupling is how much one component depends on another's internals. The rules aim for one obvious responsibility per component and narrow, consumer-declared interfaces between them. Where: [Structure](../SKILL.md#structure). Refs: [Stevens, Myers and Constantine 1974][stevens1974].
- **Hexagonal architecture** (ports and adapters). The application talks to everything outside it (users, tests, databases, clocks, networks) through ports it defines, and an adapter per technology plugs into each port. Here it is applied per component, not only at the application's edge: every component declares the small interfaces it needs and receives their implementations through its constructor. Where: [Design patterns 4](../../core-patterns/SKILL.md#4-ports-and-adapters-with-constructor-injection). Refs: [Cockburn 2005][cockburn2005]; Cockburn and Garrido de Paz 2024.
- **Port.** An interface, owned and declared by the component that uses it, named for the role it plays (`Sink`, `Clock`, `TxSource`), with 1 to 3 methods. Cockburn's ports are coarse ("for getting data", "for notifications"); these guidelines keep each port to one purpose, so one external system may sit behind several ports. Where: [Design patterns 4](../../core-patterns/SKILL.md#4-ports-and-adapters-with-constructor-injection). Refs: [Cockburn 2005][cockburn2005].
- **Adapter.** A concrete implementation that satisfies a port: a database store, the system clock, a test fake. An adapter is never the caller, a pointer to it, or a closure over its state. Where: [Design patterns 4](../../core-patterns/SKILL.md#4-ports-and-adapters-with-constructor-injection). Refs: [Cockburn 2005][cockburn2005].
- **Driving port, driven port** (primary, secondary). A driving port is how the outside calls in (an API, a test driving the component); a driven port is how the component calls out (storage, clock, network). The guidelines' "ports" are almost always driven ports: a component's public methods are its driving side. Refs: [Cockburn 2005][cockburn2005]; Cockburn and Garrido de Paz 2024.
- **Ports** (the struct). *House term.* The one value that carries all of a shell's external dependencies, the clock and logger included, passed to its constructor and held once; never named `Deps` or `Config`. Where: [Design patterns 4](../../core-patterns/SKILL.md#4-ports-and-adapters-with-constructor-injection); Go form in [Packages and interfaces](../../go-guidelines/SKILL.md#packages-and-interfaces).
- **System port.** *House term.* A port every component has in the same form: the clock, the logger, metrics, the tracer. Exempt from the dependency cap; listed last in `Ports`. Also called a technical or infrastructure port. Orthogonal to driving/driven. Where: [Design patterns 4](../../core-patterns/SKILL.md#4-ports-and-adapters-with-constructor-injection).
- **Domain port.** *House term.* A port to one of the component's real collaborators: a store, the chain, another shell, a network client, a policy. Counts toward the dependency cap; listed first in `Ports`. Where: [Design patterns 4](../../core-patterns/SKILL.md#4-ports-and-adapters-with-constructor-injection).
- **Consumer-declared interface** ("accept interfaces, return concrete types"). The interface lives in the package that calls it and lists only the methods that package calls; the producer exports a concrete type and declares no interface of itself. Where: [Structure](../SKILL.md#structure). Refs: [Go Code Review Comments: Interfaces][gocrc].
- **Constructor injection** (dependency injection). Dependencies are passed to the constructor and complete when it returns: no setters, no late binding, no global seams. Where: [Design patterns 4](../../core-patterns/SKILL.md#4-ports-and-adapters-with-constructor-injection), [Testing](../SKILL.md#testing). Refs: [Fowler 2004][fowler2004].
- **Dependency inversion.** High-level code depends on abstractions it owns, and low-level code implements them, so source dependencies point toward the policy rather than the mechanism. Consumer-declared ports are how the guidelines get it. Refs: Martin 1996.
- **Composition root** (the assembling package). The one place, near the program's entry point, that builds the adapters and wires them into components. A component never imports the package that assembles it. Where: [Go: Packages and interfaces](../../go-guidelines/SKILL.md#packages-and-interfaces). Refs: [Seemann 2011][seemann2011].
- **Dependency DAG.** Dependencies form a directed acyclic graph: no component depends, directly or through an injected callback, on its caller. Results flow up as return values. Where: [Structure](../SKILL.md#structure).
- **Circular pointer.** *House term.* A value that can reach itself by following pointers, such as a parent holding a child that points back. Forbidden, except that a handle may point at its issuer as long as the issuer keeps no pointer to the handle. Where: [Structure](../SKILL.md#structure).
- **Internal package** (internal module). A package only its parent tree may import, so its API can change without breaking outside callers. Here a package's own exported API also never names an internal package's type. Where: [Structure](../SKILL.md#structure). Refs: see the Go nomenclature.
- **Own API.** *House term.* A package's exported signatures, fields and returned values name only its own types (and outside libraries'), never a type from its internal packages; the package translates at its boundary. Where: [Structure](../SKILL.md#structure).
- **Strategy by descriptor.** One value per variant (an era, a protocol version, an engine), a struct of data and function fields chosen at construction, instead of a `switch` on the variant inside logic. A data-driven form of the Strategy pattern. Where: [Design patterns 6](../../core-patterns/SKILL.md#6-strategy-by-descriptor). Refs: Gamma et al. 1994 (Strategy).
- **Single owner** (active object). Each background loop has one owner that starts, stops and joins it; others enqueue work on the owner instead of starting tasks. Unlike the full active-object pattern, no proxy or future is implied. Where: [Design patterns 13](../../core-patterns/SKILL.md#13-single-owner-active-object). Refs: Lavender and Schmidt 1996.

## State machines and effects

- **Functional core, imperative shell** (sans-I/O). Decisions are made by side-effect-free code that returns what should happen as data; a thin outer layer performs the I/O. Bernhardt's core is "functional" in style; here it is a set of stateful but pure machines stepped under one lock. Where: [Design patterns 1](../../core-patterns/SKILL.md#1-functional-core-imperative-shell-state-machines). Refs: [Bernhardt 2012a][bernhardt-fcis]; [Bernhardt 2012b][bernhardt-boundaries]; [Sans-I/O][sansio].
- **Machine** (state machine, the core). A value that owns private state and changes it only in response to inputs. It takes no lock, reads no clock (time arrives as an argument), starts nothing, does no I/O and does not log. Where: [Design patterns 1](../../core-patterns/SKILL.md#1-functional-core-imperative-shell-state-machines).
- **Shell.** The imperative layer around one subsystem's machines: one leaf lock and one entry that locks, steps the coordinator with one input, unlocks, then performs the returned effects. A shell's external dependencies are its ports. Where: [Design patterns 1](../../core-patterns/SKILL.md#1-functional-core-imperative-shell-state-machines).
- **Coordinator** (parent machine). The machine the shell steps; it owns child machines, one per independent set of state, and holds the rules that join them. Children never know their parent or siblings. Where: [Design patterns 1](../../core-patterns/SKILL.md#1-functional-core-imperative-shell-state-machines).
- **Set of state.** *House term.* A group of fields that change together and are read together; two sets joined by a few rules are two machines. Designs are drawn to the sets of state, not to a count of types. Where: [Before designing](../../core-refactoring/SKILL.md#before-designing).
- **Input.** One request to a machine: a method call that either applies in full or is refused. Every input is atomic. Where: [Design patterns 1](../../core-patterns/SKILL.md#inputs-commands).
- **Command.** An input as a value: a struct of the input's values with an `Exec` method that calls exactly one machine method and returns its effects. It is the GoF Command pattern on the inbound side; commands are an open interface, so adding one never edits a central list. Where: [Inputs (commands)](../../core-patterns/SKILL.md#inputs-commands). Refs: Gamma et al. 1994 (Command).
- **Exec.** The command's one method: step the machine, return the effects and an error. It only steps the machine; it never performs effects. Where: [Inputs (commands)](../../core-patterns/SKILL.md#inputs-commands); [Go: Naming](../../go-guidelines/SKILL.md#naming).
- **Effect.** Something that should happen as a result of a step, returned by the machine as data for the shell to perform: a wake, a write, a notification, an answer. The outbound use of the Command pattern. Where: [Effects](../../core-patterns/SKILL.md#effects-the-command-pattern-outbound). Refs: Gamma et al. 1994 (Command); [Bernhardt 2012b][bernhardt-boundaries].
- **Delivery contract.** *House term.* What a receiver may assume when one effect arrives twice, late or out of order. Exactly one of: **idempotent** (repeating it changes nothing), **versioned** (it carries a version; a stale one is dropped), **acknowledged** (one outstanding at a time; the next waits for the result to come back as an input), **notify-only** (it carries no data; the receiver reads the view). An effect that fits none becomes state. Where: [Effects](../../core-patterns/SKILL.md#effects-the-command-pattern-outbound).
- **Apply** (the effect switch). *House term.* The shell's one exhaustive switch over the effect type that performs every effect. The guidelines reserve "apply" for performing effects, and "execute" for commands. Where: [Effects](../../core-patterns/SKILL.md#effects-the-command-pattern-outbound); [Go: Naming](../../go-guidelines/SKILL.md#naming).
- **Translate** (translator). *House term.* The coordinator's one method per child that turns that child's effects into its own effects or state. A dropped child effect goes through one named helper that says why. Where: [Design patterns 1](../../core-patterns/SKILL.md#shape).
- **Step.** One input applied to a machine: the checks, the state change and the returned effects. A step happens completely or not at all. Where: [Design patterns 1](../../core-patterns/SKILL.md#1-functional-core-imperative-shell-state-machines).
- **Atomic input.** *House term in this sense.* An input is applied in full or rejected; a rejection changes no state and returns no effects, so there is no partially applied state. Every check that can reject comes before the first change. Not database atomicity: no rollback is involved, because nothing changes before the last check. Where: [Design patterns](../SKILL.md#design-patterns).
- **Refusal** (rejected input). A step the machine declines: it returns an error, no effects and no change. An outcome the caller did not want but that did happen (a park, a claim) is not a refusal; it is an effect. Where: [Refusals and generations](../../core-patterns/SKILL.md#refusals-and-generations); [Go example](../../go-examples-lifecycle/SKILL.md#refusals).
- **Result and answer.** *House terms.* The answer is the effect that carries back what the caller needs (its ticket, whether it was granted), addressed to the caller; apply records it into the run's private result as it performs it. Nothing scans an effect list for data. Where: [Go: Design patterns](../../go-guidelines/SKILL.md#design-patterns); [Go example](../../go-examples-lifecycle/SKILL.md#answers).
- **View.** A plain-data, comparable copy of the part of a machine's state that readers and cross-machine invariants need. A coordinator's view composes its children's. Where: [Shape](../../core-patterns/SKILL.md#shape).
- **Recorded order** (grammar). *House term.* Order that once came from registration or control flow, kept as data and checked by a grammar of allowed sequences rather than a fixed list. Where: [Effects](../../core-patterns/SKILL.md#effects-the-command-pattern-outbound).
- **Sealed union** (sum type, algebraic data type, tagged union, closed variant set). A closed set of variants as one interface with an unexported marker method and one type per variant, consumed by an exhaustive switch a linter checks. Preferred over a struct with a kind field. Where: [Design patterns 5](../../core-patterns/SKILL.md#5-sealed-unions-algebraic-data-types). Refs: [go-check-sumtype][sumtype].
- **State diagram, sequence diagram.** The Mermaid `stateDiagram-v2` of a machine (states, transitions labelled by input) and the `sequenceDiagram` of a shell (participants, message order, lock held, `Close`), kept in the folder's `README.md`. Where: [Shape](../../core-patterns/SKILL.md#shape). Refs: [Mermaid state diagrams][mermaid-state]; [Mermaid sequence diagrams][mermaid-seq].

## Handles, exclusions and lifecycle

- **Handle** (scope guard). An obligation that outlives one call, as a value: returned by `Start`, ended by `End`. Holding it is the proof of the obligation; a failed `Start` returns none. Where: [Design patterns 2](../../core-patterns/SKILL.md#2-handles-scope-guards). Refs: Alexandrescu and Marginean 2000.
- **Start, End.** *House terms.* The pair that issues and ends a handle; every `End` takes the caller's context, so all handles share one shape. `End` is safe to call more than once and from a deferred call; after `Close`, it is a no-op. Where: [Design patterns](../SKILL.md#design-patterns).
- **Ticket.** The identifier by which an issuer tracks an outstanding handle or a queued request in machine state, so that it never holds a pointer to the handle. Where: [Design patterns 2](../../core-patterns/SKILL.md#2-handles-scope-guards).
- **Exclusion.** A right that keeps others out while held: a turn, a permit or a pin. An exclusion that spans I/O is machine state, never the shell's lock. Where: [Design patterns 3](../../core-patterns/SKILL.md#3-turns-permits-and-pins).
- **Turn** (ticket lock). One holder at a time, granted in arrival order. Where: [Design patterns 3](../../core-patterns/SKILL.md#3-turns-permits-and-pins). Refs: [Mellor-Crummey and Scott 1991][mcs1991].
- **Permit** (counting semaphore). Up to N holders at once. Where: [Design patterns 3](../../core-patterns/SKILL.md#3-turns-permits-and-pins). Refs: [Dijkstra, EWD 123][ewd123].
- **Pin** (reference count on a version). A reader keeps a version alive; a writer waits for, or refuses, pinned versions. Also used in a second sense, see *kept defect* under Testing. Where: [Design patterns 3](../../core-patterns/SKILL.md#3-turns-permits-and-pins).
- **Grant.** The step in which a machine gives a queued request its exclusion. Grants are FIFO, and a wake admits every consecutive queued request it frees. A grant that races a cancel wins. Where: [Grants](../../core-patterns/SKILL.md#grants).
- **Nested exclusion.** An exclusion taken under another; it names its parent by identity (the parent's ticket), not by kind. Where: [Grants](../../core-patterns/SKILL.md#grants).
- **Lifecycle forms.** *House term.* The three shapes a component takes by what it owns: owns goroutines (constructor starts, `Close(ctx)` stops), owns none (its handles are its lifecycle), or a loop its caller drives (a blocking pull method). Where: [Lifecycle](../SKILL.md#lifecycle).
- **Pull method** (`Next(ctx)`). A blocking method the caller calls in its own loop, instead of a goroutine the component runs. Where: [Lifecycle](../SKILL.md#lifecycle).
- **Close rule** (refuse, cancel and wait, return). *House term.* `Close(ctx)` refuses new work, cancels outstanding work and waits for every task and handle, and returns only when none is left. Where: [Close](../SKILL.md#close).
- **Refuse** (at Close). The first step of `Close`: new work and new handles get the closed error from now on. Never a separate public call. Distinct from a machine's *refusal* of an input, though both return an error and change nothing else. Where: [Close](../SKILL.md#close).
- **Escalate.** *House term.* When `Close`'s context ends first, it aborts the in-flight work it was letting finish and ends abandonable handles, but still waits; the context changes how hard `Close` cancels, never whether it waits. Where: [Close](../SKILL.md#close).
- **Join point.** The place an owner waits for its background tasks to finish (a wait group, a group's `Wait`, a done channel). Every task has one. Where: [Lifecycle](../SKILL.md#lifecycle).
- **Cancellation versus timeout.** A cancellation is expected (shutdown, a caller that left) and is returned without logging. A deadline that expired is a timeout and is a failure like any other. Where: [Errors, logging and secrets](../SKILL.md#errors-logging-and-secrets). Refs: [Go blog: Context][goblog-context].
- **Interruptible sleep.** A delay, backoff or retry wait that ends as soon as cancellation fires. Where: [Lifecycle](../SKILL.md#lifecycle).
- **Fatal failure** (group). A failure after which a task cannot go on; such a task runs in a group whose first failure cancels its siblings and reaches the owner through its join. Where: [Lifecycle](../SKILL.md#lifecycle).
- **Idle check.** *House term.* A check at test cleanup that the issuer holds no handle and runs no task, used with a static rule that every `Start` has an `End`, to find dropped handles. Where: [Assertions](../SKILL.md#assertions).

## Locks, waits and wakes

- **Lock ownership.** *House term.* Only the type that declares a lock takes it, and it is a private field next to the fields it protects, commented `protects a, b, c`. Where: [Concurrency](../SKILL.md#concurrency).
- **Leaf lock.** A lock under which no call can block, take another lock, or reach a port. It may call lock-free values its owner holds exclusively. Where: [Concurrency](../SKILL.md#concurrency).
- **Lock order, rank, lock hierarchy.** Every lock has a rank; every path acquires in ascending rank. The rank list is data, checked by a table test, a debug check at each acquire, and the model. Where: [Lock order](../../core-patterns/SKILL.md#lock-order); [Design patterns 14](../../core-patterns/SKILL.md#14-lock-hierarchy). Refs: [Linux lockdep][lockdep].
- **Lock site.** One place that acquires a lock; counted by acquisition, not by mention of its name. Where: [Before designing](../../core-refactoring/SKILL.md#before-designing).
- **Lock swap.** Replacing one lock with another. Done in one commit, at every site, because a half-swapped lock excludes nothing. Where: [Commits](../../core-refactoring/SKILL.md#commits).
- **Release around I/O.** *House term.* Splitting a critical section that would span I/O into two holds: one reads what the I/O needs (and a generation), the other revalidates and applies the result. Where: [Design patterns 8](../../core-patterns/SKILL.md#8-generations-optimistic-concurrency).
- **Serialized resource.** A resource only one task uses at a time (one database writer, one connection, one event lane); work on it is kept short and measured. Where: [Concurrency](../SKILL.md#concurrency).
- **Broadcast wake** (change signal). One shared signal all waiters wait on; the owner swaps in a fresh one under its lock and fires the old one after unlocking. A waiter rechecks its condition and takes the signal in one hold. Where: [Design patterns 9](../../core-patterns/SKILL.md#9-broadcast-wake-a-change-signal).
- **Wait set** (park, wake, withdraw). *House term.* One wake channel per parked waiter, in a lock-free structure its owner uses under the owner's lock. `park` returns the channel, keeping a wake that came first; `wake` returns a channel to close after unlock; `withdraw` removes a waiter that stopped waiting. Empty at `Close`. Where: [Design patterns 10](../../core-patterns/SKILL.md#10-wait-set-a-wake-per-waiter).
- **Lost wakeup.** A wake that fires between a waiter checking its condition and starting to wait, so the waiter sleeps through it. Both wake patterns exist to make it impossible. Where: [Waits and wakes](../../core-patterns/SKILL.md#waits-and-wakes); [TLA+: Concurrency](../../tla-guidelines/SKILL.md#concurrency-not-just-state).

## Data and publication

- **Snapshot publication** (read-copy-update). Readers read an immutable published value without waiting; the writer builds the next one and publishes it in one step, after its change commits, and never edits a published one. Where: [Design patterns 7](../../core-patterns/SKILL.md#7-snapshot-publication-read-copy-update). Refs: [Linux: What is RCU?][rcu].
- **Version recheck.** A reader that acts on a snapshot checks that its version still stands at the point of use. Where: [Design patterns 7](../../core-patterns/SKILL.md#7-snapshot-publication-read-copy-update).
- **Generation** (generation counter, optimistic concurrency). A counter bumped by every invalidating event; work started under one generation is applied only if the generation still stands. A generation is owned by whoever bumps it. Where: [Design patterns 8](../../core-patterns/SKILL.md#8-generations-optimistic-concurrency). Refs: [Kung and Robinson 1981][kung1981].
- **Transactional outbox** (post-commit steps). Side effects that must follow a durable change are recorded in the same transaction as the change, then run in order and cleared one by one; recovery completes an interrupted run, so each step is idempotent. Where: [Design patterns 11](../../core-patterns/SKILL.md#11-transactional-outbox-post-commit-steps). Refs: [Richardson][outbox].
- **Drain.** Running an outbox's recorded steps in order, clearing each after it runs, until none is left. Where: [Go example](../../go-examples-lifecycle/SKILL.md#transactional-outbox).
- **Publish and subscribe.** Components that react to another's changes subscribe to events, which are published after the lock is released and carry facts, not instructions. Where: [Design patterns 12](../../core-patterns/SKILL.md#12-publish-and-subscribe). Refs: [Hohpe and Woolf: Publish-Subscribe Channel][eip-pubsub].
- **Subscription policy** (block, drop, coalesce). What a subscription or bounded channel does when its buffer is full, stated in full for each one. Coalescing replaces an unread item with the newer one. Where: [Design patterns 12](../../core-patterns/SKILL.md#12-publish-and-subscribe).
- **Reference model** (model-based testing). Behaviour stated once in a small model (a formal spec or a reference implementation in the test) and the code checked against it by property tests and trace replay. Where: [Design patterns 15](../../core-patterns/SKILL.md#15-reference-model-model-based-testing). Refs: [Davis, Hirschhorn and Schvimer 2020][xmodel].

## Errors and untrusted input

- **Indeterminate result.** *House term.* When a call returns an error, every other result is indeterminate and is not read, not even to log it. An outcome the caller must act on is a result, not an error. Where: [Go: Errors](../../go-guidelines/SKILL.md#errors).
- **Untrusted input.** Anything from outside the process: requests, peers, files, environment, config, and storage another process can write. Validated once at the boundary into a typed value. Where: [Untrusted input](../SKILL.md#untrusted-input).
- **Allowlist.** Accepting only values known to be valid, instead of blocking values that look bad (a blocklist). Where: [Untrusted input](../SKILL.md#untrusted-input).
- **Peer.** The other end of a wire protocol (another node), which can be slow, malicious or broken; it gets resource limits by default. A client-facing API follows its project's policy instead. Where: [Untrusted input](../SKILL.md#untrusted-input).
- **Resource limits** (depth limit, deadline, quota). Per-peer bounds on nesting depth, time per read or write, requests in flight, bytes buffered and log rate, so one peer cannot exhaust what all share. Where: [Untrusted input](../SKILL.md#untrusted-input).
- **Backpressure.** Slowing the producer instead of buffering without bound: stop reading from a peer that is over quota. Where: [Untrusted input](../SKILL.md#untrusted-input). Refs: [Reactive Manifesto glossary][backpressure].
- **Constant-time comparison.** Comparing secrets in time that does not depend on where they differ, so timing leaks nothing. Where: [Untrusted input](../SKILL.md#untrusted-input). Refs: [Go `crypto/subtle`][subtle].
- **Redaction.** A type holding a secret prints, formats and serialises as a redacted value, so it cannot leak through a log or error. Where: [Errors, logging and secrets](../SKILL.md#errors-logging-and-secrets).

## Assertions

- **Precondition, postcondition** (design by contract). Checks of a function's contract on entry and on exit, run in debug builds and tests and free in release builds. Where: [Assertions](../SKILL.md#assertions). Refs: [Meyer 1992][meyer1992].
- **Invariant.** A property that holds in every legal state, shutdown interleavings included. In code it is a debug check; in a model it is a TLC invariant. A check that fires on a legal path is a defect in the check. Where: [Assertions](../SKILL.md#assertions).
- **Slow check.** A check that iterates, allocates, calls a method or does I/O, so it must compile away in release builds. Where: [Assertions](../SKILL.md#assertions); Go form in the [Go nomenclature](../../go-guidelines/references/nomenclature.md#tools-and-libraries).
- **Self-check.** A check over a whole value's state (`verify()`), set apart from the logic by blank lines. Where: [Layout](../SKILL.md#layout).

## Testing

- **Unit test through the constructor.** A component tested as built in production, with fakes injected for its ports, then closed and leak-checked. Integration tests are a small safety net. Where: [Testing](../SKILL.md#testing).
- **Fake.** A small working implementation of a port for tests, such as a hand-driven clock that moves only when told to. Unlike a mock, it has behaviour, not scripted expectations. Where: [Testing](../SKILL.md#testing).
- **Seam** (global seam variable). A package-level variable tests overwrite to change behaviour (`var nowFunc = time.Now`). Forbidden; the value becomes a constructor parameter. Where: [Testing](../SKILL.md#testing).
- **Table test** (table-driven test). A list of named cases, each run as its own subtest. Its data lines do not count toward the function-length cap. Where: [Size](../SKILL.md#size). Refs: [Go wiki: TableDrivenTests][gotable].
- **Property-based test.** A test that generates many inputs and checks a property holds for each, shrinking a failure to a small case. Where: [Testing](../SKILL.md#testing). Refs: [Claessen and Hughes 2000][quickcheck].
- **State-machine property test.** A property test that generates sequences of inputs, applies each to the machine and to a small reference model, and compares after every step. Where: [Design patterns 1](../../core-patterns/SKILL.md#tests). Refs: Hughes 2016; [rapid][rapid].
- **Adversarial effect scheduler.** *House term.* A coordinator test harness that performs pending effects in any order their delivery contracts allow, feeding results back as inputs. Where: [Design patterns 1](../../core-patterns/SKILL.md#tests).
- **Fuzz target, seed corpus.** A test that runs the code on bytes from a coverage-guided fuzzer, here decoded into input sequences; the seed corpus is the hand-given inputs it starts from, chosen so every effect appears at least once. Where: [Testing](../SKILL.md#testing). Refs: [Go fuzzing][gofuzz].
- **Failure file.** A file a property-test library writes into the tree when a run fails, to replay it. A run that expects failures disables it. Where: [Testing](../SKILL.md#testing).
- **Deterministic-time bubble.** A test environment where goroutines run on a fake clock that advances only when every goroutine in it is blocked, so time-dependent tests need no sleeps. Where: [Testing](../SKILL.md#testing). Refs: see `synctest` in the Go nomenclature.
- **Leak check.** A check after a component closes that none of its background tasks is still running. Where: [Testing](../SKILL.md#testing).
- **Mutation testing** (mutation proof). Breaking the code on purpose (drop a guard, flip a comparison) to see that a named test fails. Here it is done by hand, per invariant, and never committed; a mutation caught only by a timeout is a weak test. Where: [Testing](../SKILL.md#testing). Refs: [DeMillo, Lipton and Sayward 1978][demillo1978]; [Jia and Harman 2011][jia2011].
- **Fail-before.** *House term.* The commit-body line `Fail-before: <mutation> -> <test> fails`, recording the mutation that shows a fix's test fails without the fix. Where: [Commits](../../core-refactoring/SKILL.md#commits).
- **Kept defect** (pin). *House term.* A defect a refactor deliberately keeps, pinned by a deterministic test before the reshape so the reshape can neither fix nor worsen it. A defect already fixed gets a guard test instead. Where: [Tests across a reshape](../../core-refactoring/SKILL.md#tests-across-a-reshape).
- **Fixtures file.** *House term.* One file that every test goes through to build the code under test, so a reshape edits only the fixture bodies and no expectation. Where: [Tests across a reshape](../../core-refactoring/SKILL.md#tests-across-a-reshape).
- **Port 0.** Binding a test listener to port 0 so the operating system picks a free port, then reading it back from the listener. Not related to ports in the hexagonal sense. Where: [Testing](../SKILL.md#testing).

## Model checking

- **Model first** (model-driven development). *House term.* Stateful code (interleaving, ordering, lifecycle, locks, a state machine) is modelled before tests or code, in new work, refactoring and fixes alike: the design or defect in the model, then the failing test the model points to, then the code, then every review change back into the model. Pure code goes straight to a failing test. Where: [Model first](../SKILL.md#model-first); [model-driven development](../../core-model-driven/SKILL.md); [TLA+: Model-first workflow](../../tla-guidelines/SKILL.md#model-first-workflow).
- **Reshape, fails, passes, mutation.** *House term.* The four steps a design change takes in the model before any code: the new design behind a constant, the property failing without it, the target passing, and each new guard removed to see its property fail. "Reshape" here is the model's counterpart of a code reshape (see Change scope). Where: [The loop](../../core-model-driven/SKILL.md#the-loop).
- **Done in the model.** *House term.* The gate before a code change may start: the four steps, state counts recorded, actions mapped to code, coverage rows, DRIFT log and corpus updated, high-risk mappings read by a second person, and the model committed. Where: [Done in the model](../../core-model-driven/SKILL.md#done-in-the-model).
- **TLA+, spec.** Lamport's specification language for systems as state machines; a spec defines the initial states, the next-state actions and the properties. Where: [`tla-guidelines`](../../tla-guidelines/SKILL.md). Refs: [Lamport 2002][specsys]; [TLA+ home page][tlahome]; [Learn TLA+][learntla].
- **TLC, config.** The explicit-state model checker for TLA+; a config (`.cfg`) fixes the constants and names the invariants and properties one run checks. Where: [`tla-guidelines`](../../tla-guidelines/SKILL.md). Refs: [TLC repository][tlc]; [Lamport 2002][specsys].
- **Bug config, Fixed config.** *House terms.* `<Name>Bug.cfg` must fail on the property its `EXPECT` line names; it models the code as it is, a mutation, or a probe, and says which. `<Name>Fixed.cfg` models the proposed fix and passes. The expected outcome is in the name. Where: [Model-first workflow](../../tla-guidelines/SKILL.md#model-first-workflow).
- **Mutation config.** *House term.* A config with the fix removed or a guard dropped, which an invariant must catch, so the invariant has teeth. It removes a guard; one that writes the violation itself only illustrates. Where: [Verification discipline](../../tla-guidelines/SKILL.md#verification-discipline).
- **Probe.** *House term.* A Bug config whose invariant says a state or action is never reached, and which must fail, showing that a passing config is not vacuous. Where: [Verification discipline](../../tla-guidelines/SKILL.md#verification-discipline).
- **As-is config.** *House term.* The one config with every switch at the code's present value, so the model can say what the code does today. Where: [Model-first workflow](../../tla-guidelines/SKILL.md#model-first-workflow).
- **Holds by construction.** A property the passing config cannot fail because the fix's guard or assignment is the property; its only evidence is its Bug and mutation configs. Where: [A pass that is wrong](../../tla-replay/SKILL.md#a-pass-that-is-wrong).
- **Safety property, invariant.** Something bad never happens; violated by a finite trace. An invariant is a safety property over single states. Where: [Deadlock and liveness](../../tla-guidelines/SKILL.md#deadlock-and-liveness). Refs: [Lamport 1977][lamport1977]; [Alpern and Schneider 1985][alpern1985].
- **Liveness property** (temporal property). Something good eventually happens ("every call eventually returns"); needs fairness. Checked in separate configs from safety. Where: [Deadlock and liveness](../../tla-guidelines/SKILL.md#deadlock-and-liveness). Refs: [Alpern and Schneider 1985][alpern1985]; [Lamport 2002][specsys].
- **Fairness** (weak, strong). An assumption that an action continuously (weak) or repeatedly (strong) enabled eventually happens. Without it a liveness check fails by stuttering. Where: [Deadlock and liveness](../../tla-guidelines/SKILL.md#deadlock-and-liveness). Refs: [Lamport 2002][specsys].
- **Stuttering.** A step that changes no variable. An unconditional stuttering disjunct in `Next` hides every deadlock. Where: [Deadlock and liveness](../../tla-guidelines/SKILL.md#deadlock-and-liveness). Refs: [Lamport 2002][specsys].
- **Deadlock check.** TLC's report of a reachable state with no enabled action; kept on unless the config says why. Where: [Deadlock and liveness](../../tla-guidelines/SKILL.md#deadlock-and-liveness).
- **Refinement** (interface spec). A detailed spec implements an abstract one if every behaviour of the first, mapped through a refinement mapping, is a behaviour of the second. Specs compose through their abstract interfaces. Where: [Composition](../../tla-guidelines/SKILL.md#composition). Refs: [Abadi and Lamport 1991][abadi1991].
- **Symmetry set.** A set of interchangeable model values whose permutations TLC treats as one state, cutting states by about n!. Sound only on safety configs under stated conditions. Where: [Performance](../../tla-guidelines/SKILL.md#performance). Refs: [Lamport 2002][specsys].
- **State count** (distinct states). The number of distinct states TLC explored; the main cost driver, recorded before and after any spec change. An unexplained drop is a lost behaviour until a `VIEW` comparison and an ablation show otherwise. Where: [Verification discipline](../../tla-guidelines/SKILL.md#verification-discipline).
- **`VIEW`, fingerprint.** The expression TLC hashes to decide whether two states are the same. A `VIEW` that drops variables can hide bugs; an action variable is excluded on purpose. Where: [Performance](../../tla-guidelines/SKILL.md#performance).
- **Atomicity** (step granularity). How much of the code one model action covers. Fine-grained only where goroutines interleave on shared state. Where: [Performance](../../tla-guidelines/SKILL.md#performance).
- **Vacuous pass.** A property that passes because the config never reaches the states it constrains. Where: [Verification discipline](../../tla-guidelines/SKILL.md#verification-discipline).
- **Traceability.** *House term.* A spec names the code commit and, per action, the file and line it models. Where: [Traceability](../../tla-guidelines/SKILL.md#traceability).
- **DRIFT log** (drift table). *House term.* One entry, with a stable id, per difference between model and code or code and a reference: a model-only choice (deliberate and argued), drift (open until one side changes) or a code defect, each with the config that shows it. Where: [The DRIFT log](../../tla-replay/SKILL.md#the-drift-log).
- **Coverage matrix.** *House term.* One row per code input, return or effect, naming the spec action and line span that models it, the configs that exercise it, its fidelity, and who verified it at which revisions; its summary is generated and a script checks its rows against the code's types. Where: [The coverage matrix](../../tla-replay/SKILL.md#the-coverage-matrix).
- **Fidelity** (exact, renamed, abstracted, drifted, unmodelled). *House term.* How faithfully a matrix row's model reflects the code. Exact and renamed count as covered; abstracted counts only at a stated bar; drifted never counts. Where: [Fidelity](../../tla-replay/SKILL.md#fidelity).
- **Covered.** *House term.* A row that is modelled with its action body read, exercised in a passing config, has a Bug or mutation config with teeth, and is replay-checked where a corpus exists. Where: [The coverage matrix](../../tla-replay/SKILL.md#the-coverage-matrix).
- **Unverified row.** *House term.* A matrix row whose mapping was taken from a spec's description instead of its action body; counted apart, never as covered. Where: [The coverage matrix](../../tla-replay/SKILL.md#the-coverage-matrix).
- **Row audit.** *House term.* Reading one action body against the code at pinned revisions: guard, state change, refusal, port outcomes, and what can step in between. Where: [Auditing a row](../../tla-replay/SKILL.md#auditing-a-row).
- **Reduction.** A modelling choice that cuts states or interleavings by asserting something about the code: a queue or sort order, a canonical form, symmetry, a `VIEW`, an atomicity grouping. Sound only when the code guarantees it and an assertion pins it. Where: [Reductions](../../tla-examples/SKILL.md).
- **Ablation.** Putting each reduction back alone and rerunning, so each one's share of a drop in distinct states is accounted for and no verdict depends on it. Where: [Measuring](../../tla-examples/SKILL.md#measuring).
- **Ghost variable** (history variable). A variable that records the past for a property and that no action's guard reads; it multiplies the state count by the values it takes. Where: [Performance](../../tla-guidelines/SKILL.md#performance).
- **Triage** (model bug, code bug, design gap). *House term.* Classifying a violation by finding each step of the trace in the code, checking the port and error mappings, and reproducing it as a failing test. Where: [Triage](../../tla-replay/SKILL.md).
- **Contract pairing.** *House term.* The table that pairs each model invariant with its code check or test, and each code assertion with its model counterpart or the reason it has none. Where: [Contracts both ways](../../core-model-driven/SKILL.md#contracts-both-ways).
- **Action variable.** A variable recording which action took each step, excluded from the fingerprint, so exported traces say which input each step was. Where: [Trace export and corpus replay](../../tla-guidelines/SKILL.md#trace-export-and-corpus-replay-examples-details).
- **Trace export, corpus replay.** Writing model behaviours out as traces (random behaviours of passing configs and counterexamples of Bug configs), stamped with a hash of the spec, and replaying them against the code's machines, comparing after each step, to catch drift both ways. Where: [Trace export and corpus replay](../../tla-guidelines/SKILL.md#trace-export-and-corpus-replay-examples-details). Refs: [Davis, Hirschhorn and Schvimer 2020][xmodel].
- **Projected corpus.** *House term.* The committed, script-generated set of traces holding only the action and the compared variables. Where: [Trace export and corpus replay](../../tla-guidelines/SKILL.md#trace-export-and-corpus-replay-examples-details).
- **Settled step.** *House term.* A model step at which model and code agree on timing; where the model grants a step later than the code, only settled steps are compared. Where: [Trace export and corpus replay](../../tla-guidelines/SKILL.md#trace-export-and-corpus-replay-examples-details).
- **Replay verdict, ruling.** *House terms.* Each trace's verdict is clean, diverged, skipped or stopped (models a superseded rule). Every exception gets a ruling: the model learns the code, the code is fixed, or the defect is kept and pinned. Where: [Trace export and corpus replay](../../tla-guidelines/SKILL.md#trace-export-and-corpus-replay-examples-details).

## Change scope and refactoring

- **Refactor, behaviour change.** A refactor changes no test's expectations; anything that does is a behaviour change. A change is one or the other. Where: [Scope of a change](../SKILL.md#scope-of-a-change).
- **Surgical change.** A behaviour change that touches only what the fix needs, leaving the refactor for its own later change. Where: [Scope of a change](../SKILL.md#scope-of-a-change).
- **Move, reshape.** *House terms.* A move relocates code unchanged and is reviewed by comparing text; a reshape edits code in place and is reviewed by reading logic. A commit does one. Stages run move, then model, then reshape. Where: [Commits](../../core-refactoring/SKILL.md#commits).
- **Wave.** *House term.* A batch of refactor work started from a freshly merged upstream base. Where: [Commits](../../core-refactoring/SKILL.md#commits).
- **Mode, program.** *House terms.* A boolean parameter is a mode; a program is one combination of modes the code actually runs. Decompose by programs, not by flags. Where: [Before designing](../../core-refactoring/SKILL.md#before-designing).
- **Build overlay.** Building a scratch copy of a file in place of the real one without editing the repository, to see which tests a rule would change. Where: [Before designing](../../core-refactoring/SKILL.md#before-designing).

## Code shape

- **Size caps.** Fixed limits on function length, nesting, results, members, methods, dependencies, file and package size. Some are enforced by test. Where: [Size](../SKILL.md#size).
- **Extraction** (factoring out). *House term in this sense.* The one way to meet a cap that blocks a change: move the behaviour into its own type with one job (a wait set, a retry schedule). Where: [Size](../SKILL.md#size).
- **Dodge.** *House term.* A change that meets a cap's number and keeps the problem: a dependency bundle counted as one, a grab-bag result, embedding, positional helpers, bigger files, a hoisted test table, toggle methods, inlining. Where: [Size](../SKILL.md#size).
- **Toggle method.** A setter that changes what another call means (`SetDraining`). Where: [Size](../SKILL.md#size).
- **Allowance file.** *House term.* A list of existing code that does not meet a limit yet. It only shrinks. Where: [Core development guidelines](../SKILL.md#core-development-guidelines).
- **(enforce).** *House term.* A rule checked by a test where the repository has one, such as an architecture test. Where: [Core development guidelines](../SKILL.md#core-development-guidelines).
- **Umbrella name, `-erer` name, Java-style compound.** Names that hide the job: a catch-all (`Manager`, `Hub`), a doubled agent noun (`Flusherer`), a suffix like `Impl` or `Util`. Where: [Naming](../SKILL.md#naming).
- **Step group.** A run of statements that does one step, separated from the next by a blank line. Where: [Layout](../SKILL.md#layout).

## Observability

- **Base unit.** Seconds and bytes, named in the metric as a suffix (`_seconds`, `_bytes`, `_total` on counters). Where: [Observability](../SKILL.md#observability). Refs: [Prometheus: Metric and label naming][promnaming].
- **Label cardinality.** The number of distinct values a label takes; each is a new series kept forever, so labels come from a small fixed set. Where: [Observability](../SKILL.md#observability). Refs: [Prometheus: Metric and label naming][promnaming]; [Prometheus: Instrumentation][prominstr].
- **Counter, gauge, histogram.** Event counts, levels that go up and down, and distributions. Where: [Observability](../SKILL.md#observability). Refs: [Prometheus: Instrumentation][prominstr].
- **Deprecation path.** Publishing a metric's new name beside the old one, marked deprecated, for at least a release before removing the old one. Where: [Observability](../SKILL.md#observability).

## Databases

- **Bound parameter.** A value sent separately from the query text, never interpolated into it. Where: [`sql-guidelines`: Parameters](../../sql-guidelines/SKILL.md#parameters-examples).
- **Static query text.** Query text that is a constant; varying identifiers come from an allowlist of complete queries. Where: [Static query text](../../sql-guidelines/SKILL.md#static-query-text-examples).
- **Keyset pagination** (seek method). Paging by filtering on the last row's sort key instead of `OFFSET`. Where: [Bounded reads](../../sql-guidelines/SKILL.md#bounded-reads-examples). Refs: [Winand][keyset].
- **Expand and contract** (parallel change). A schema change in releases: add the new form, write both, backfill, switch reads, drop the old. Where: [Migrations](../../sql-guidelines/SKILL.md#migrations-examples). Refs: [Sato 2014][parallelchange].
- **Transient error, isolation level.** An engine error after which the whole transaction may be retried (busy, serialization failure, deadlock); the isolation level states which anomalies the engine allows. Where: [Transactions](../../sql-guidelines/SKILL.md#transactions-examples). Refs: [PostgreSQL: Transaction Isolation][pgiso]; [PostgreSQL error codes][pgerr]; [SQLite result codes][sqlitebusy].

## Shell

- **Word splitting.** Breaking an unquoted expansion into several arguments; bash does it, zsh does not by default. Where: [`shell-guidelines`: zsh and bash](../../shell-guidelines/SKILL.md#zsh-and-bash). Refs: [POSIX Shell Command Language][posixsh]; [zsh options][zshopts].
- **`pipefail`, errexit.** Shell options that fail a pipeline when any stage fails and stop a script at a failing command, with known exceptions. Where: [Scripts](../../shell-guidelines/SKILL.md#scripts). Refs: [Bash: The Set Builtin][bashset].
- **Trap.** A handler the shell runs on exit or a signal; here it stops and waits for children and removes temporary files. Where: [Termination and child processes](../../shell-guidelines/SKILL.md#termination-and-child-processes). Refs: [POSIX Shell Command Language][posixsh].
- **Guard** (hook). A check the agent's harness runs before a command that may refuse it; a refusal is policy to work with, not to bypass. Where: [Guards, hooks and permissions](../../shell-guidelines/SKILL.md#guards-hooks-and-permissions).

## References

Entries with a link were checked at that address; the others are cited by publication.

- Abadi, M. and Lamport, L. "The existence of refinement mappings." *Theoretical Computer Science* 82(2), 1991. [doi:10.1016/0304-3975(91)90224-P][abadi1991]
- Alexandrescu, A. and Marginean, P. "Generic: Change the Way You Write Exception-Safe Code — Forever." *C/C++ Users Journal* (Dr. Dobb's), December 2000.
- Alpern, B. and Schneider, F. B. "Defining liveness." *Information Processing Letters* 21(4), 1985. [doi:10.1016/0020-0190(85)90056-0][alpern1985]
- Bernhardt, G. "Functional Core, Imperative Shell." Destroy All Software screencast, 2012. [Link][bernhardt-fcis]
- Bernhardt, G. "Boundaries." Talk at SCNA, 2012. [Link][bernhardt-boundaries]
- Claessen, K. and Hughes, J. "QuickCheck: a lightweight tool for random testing of Haskell programs." *Proceedings of ICFP*, ACM, 2000. [doi:10.1145/351240.351266][quickcheck]
- Cockburn, A. "Hexagonal Architecture" (Ports and Adapters), 2005. [Link][cockburn2005]
- Cockburn, A. and Garrido de Paz, J. M. *Hexagonal Architecture Explained.* Humans and Technology Press, 2024. ISBN 978-1-7375197-8-2.
- Davis, A. J. J., Hirschhorn, M. and Schvimer, J. "eXtreme Modelling in Practice." *PVLDB* 13(9), 2020. [arXiv:2006.00915][xmodel]
- DeMillo, R. A., Lipton, R. J. and Sayward, F. G. "Hints on Test Data Selection: Help for the Practicing Programmer." *IEEE Computer* 11(4), 1978. [doi:10.1109/C-M.1978.218136][demillo1978]
- Dijkstra, E. W. "Cooperating sequential processes." Manuscript EWD 123, undated in the transcription. [Transcription][ewd123]
- Fowler, M. "Inversion of Control Containers and the Dependency Injection pattern," 2004. [Link][fowler2004]
- Gamma, E., Helm, R., Johnson, R. and Vlissides, J. *Design Patterns: Elements of Reusable Object-Oriented Software.* Addison-Wesley, 1994. Command and Strategy.
- Hohpe, G. and Woolf, B. *Enterprise Integration Patterns.* Addison-Wesley, 2003. [Publish-Subscribe Channel][eip-pubsub]
- Hughes, J. "Experiences with QuickCheck: Testing the Hard Stuff and Staying Sane." In *A List of Successes That Can Change the World*, LNCS 9600, Springer, 2016.
- Jia, Y. and Harman, M. "An Analysis and Survey of the Development of Mutation Testing." *IEEE Transactions on Software Engineering* 37(5), 2011. [doi:10.1109/TSE.2010.62][jia2011]
- Kung, H. T. and Robinson, J. T. "On Optimistic Methods for Concurrency Control." *ACM Transactions on Database Systems* 6(2), 1981. [doi:10.1145/319566.319567][kung1981]
- Lamport, L. "Proving the Correctness of Multiprocess Programs." *IEEE Transactions on Software Engineering* SE-3(2), 1977. [doi:10.1109/TSE.1977.229904][lamport1977]
- Lamport, L. *Specifying Systems: The TLA+ Language and Tools for Hardware and Software Engineers.* Addison-Wesley, 2002. [Link][specsys]; [TLA+ home page][tlahome]; [TLC][tlc]
- Lavender, R. G. and Schmidt, D. C. "Active Object: An Object Behavioral Pattern for Concurrent Programming." In *Pattern Languages of Program Design 2*, Addison-Wesley, 1996.
- Martin, R. C. "The Dependency Inversion Principle." *C++ Report*, 1996.
- Mellor-Crummey, J. M. and Scott, M. L. "Algorithms for scalable synchronization on shared-memory multiprocessors." *ACM Transactions on Computer Systems* 9(1), 1991. [doi:10.1145/103727.103729][mcs1991]
- Meyer, B. "Applying 'Design by Contract'." *IEEE Computer* 25(10), 1992. [doi:10.1109/2.161279][meyer1992]
- Richardson, C. "Pattern: Transactional outbox." microservices.io. [Link][outbox]
- Sato, D. "Parallel Change," 2014. [Link][parallelchange]
- Seemann, M. "Composition Root," 2011. [Link][seemann2011]
- Stevens, W. P., Myers, G. J. and Constantine, L. L. "Structured design." *IBM Systems Journal* 13(2), 1974. [doi:10.1147/sj.132.0115][stevens1974]
- Wayne, H. *Learn TLA+.* [Link][learntla]
- Winand, M. "We need tool support for keyset pagination." Use The Index, Luke. [Link][keyset]
- Documentation: [Go Code Review Comments][gocrc]; [Go wiki: TableDrivenTests][gotable]; [Go fuzzing][gofuzz]; [Go blog: Context][goblog-context]; [Go `crypto/subtle`][subtle]; [go-check-sumtype][sumtype]; [rapid][rapid]; [Linux lockdep][lockdep]; [Linux: What is RCU?][rcu]; [Mermaid state diagrams][mermaid-state]; [Mermaid sequence diagrams][mermaid-seq]; [Sans-I/O][sansio]; [Reactive Manifesto glossary][backpressure]; [Prometheus naming][promnaming]; [Prometheus instrumentation][prominstr]; [PostgreSQL isolation][pgiso]; [PostgreSQL error codes][pgerr]; [SQLite result codes][sqlitebusy]; [POSIX shell][posixsh]; [zsh options][zshopts]; [Bash set builtin][bashset].

[abadi1991]: https://doi.org/10.1016/0304-3975(91)90224-P
[alpern1985]: https://doi.org/10.1016/0020-0190(85)90056-0
[backpressure]: https://www.reactivemanifesto.org/glossary
[bashset]: https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html
[bernhardt-boundaries]: https://www.destroyallsoftware.com/talks/boundaries
[bernhardt-fcis]: https://www.destroyallsoftware.com/screencasts/catalog/functional-core-imperative-shell
[cockburn2005]: https://alistair.cockburn.us/hexagonal-architecture/
[demillo1978]: https://doi.org/10.1109/C-M.1978.218136
[eip-pubsub]: https://www.enterpriseintegrationpatterns.com/patterns/messaging/PublishSubscribeChannel.html
[ewd123]: https://www.cs.utexas.edu/~EWD/transcriptions/EWD01xx/EWD123.html
[fowler2004]: https://martinfowler.com/articles/injection.html
[goblog-context]: https://go.dev/blog/context
[gocrc]: https://go.dev/wiki/CodeReviewComments#interfaces
[gofuzz]: https://go.dev/doc/security/fuzz/
[gotable]: https://go.dev/wiki/TableDrivenTests
[jia2011]: https://doi.org/10.1109/TSE.2010.62
[keyset]: https://use-the-index-luke.com/no-offset
[kung1981]: https://doi.org/10.1145/319566.319567
[lamport1977]: https://doi.org/10.1109/TSE.1977.229904
[learntla]: https://learntla.com/
[lockdep]: https://www.kernel.org/doc/html/latest/locking/lockdep-design.html
[mcs1991]: https://doi.org/10.1145/103727.103729
[mermaid-seq]: https://mermaid.js.org/syntax/sequenceDiagram.html
[mermaid-state]: https://mermaid.js.org/syntax/stateDiagram.html
[meyer1992]: https://doi.org/10.1109/2.161279
[outbox]: https://microservices.io/patterns/data/transactional-outbox.html
[parallelchange]: https://martinfowler.com/bliki/ParallelChange.html
[pgerr]: https://www.postgresql.org/docs/current/errcodes-appendix.html
[pgiso]: https://www.postgresql.org/docs/current/transaction-iso.html
[posixsh]: https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html
[prominstr]: https://prometheus.io/docs/practices/instrumentation/
[promnaming]: https://prometheus.io/docs/practices/naming/
[quickcheck]: https://doi.org/10.1145/351240.351266
[rapid]: https://pkg.go.dev/pgregory.net/rapid
[rcu]: https://www.kernel.org/doc/html/latest/RCU/whatisRCU.html
[sansio]: https://sans-io.readthedocs.io/
[seemann2011]: https://blog.ploeh.dk/2011/07/28/CompositionRoot/
[specsys]: https://lamport.azurewebsites.net/tla/book.html
[sqlitebusy]: https://www.sqlite.org/rescode.html#busy
[stevens1974]: https://doi.org/10.1147/sj.132.0115
[subtle]: https://pkg.go.dev/crypto/subtle#ConstantTimeCompare
[sumtype]: https://github.com/alecthomas/go-check-sumtype
[tlahome]: https://lamport.azurewebsites.net/tla/tla.html
[tlc]: https://github.com/tlaplus/tlaplus
[xmodel]: https://arxiv.org/abs/2006.00915
[zshopts]: https://zsh.sourceforge.io/Doc/Release/Options.html
