# Design patterns

Detail for the "Design patterns" section of [SKILL.md](../SKILL.md). Each entry names the recognised pattern, the problem it solves here, and the rules that keep it honest. Language skills carry the examples.

Use a pattern because the problem in front of you is the one it solves, and name it in the package documentation when you do, so a reader knows what shape to expect.

## 1. Functional core, imperative shell (state machines)

Also known as sans-I/O design. Suits a subsystem whose state many callers change concurrently and whose correctness depends on the order of those changes.

### Shape

1. **One shell per subsystem, one leaf lock, one coordinator.** Every input: lock, call one coordinator method, unlock, perform the returned effects. Nothing slow runs under the lock, and the lock covers one input.
2. **Machines are side-effect free.** A machine takes no lock, reads no clock, starts nothing, does no I/O and does not log. Time arrives as an argument. It owns its state privately; nothing it holds is reachable from outside.
3. **Split by independent sets of state.** Two sets joined by a couple of rules are two machines, and the rules live in the coordinator. Children never know their parent or siblings; the parent translates its children's effects. A parent translates each child's effects in one place: one translator per child, called by every input that steps that child, never a second inline switch over the same effects. A parent never discards a child's effects silently: a call whose effects it drops goes through one named helper that states why, and asserts the dropped effects are only the expected ones.
4. **Views.** Each machine exposes a view: a plain-data copy of what readers and cross-machine invariants need, comparable for equality. The coordinator's view composes its children's.
5. **Cross-goroutine state inside an otherwise confined component** gets its own small shell; the rest stays a value owned by its goroutine.
6. **Diagrams in the folder's `README.md`.** A machine's folder has a Mermaid `stateDiagram-v2`: every state, and every transition labelled with the input that causes it (and the effects it emits, where that helps). A shell's folder has a Mermaid `sequenceDiagram`: the participants (callers, the shell, its machines, goroutines and workers, external ports) and the message order of its main operations, including the handle lifecycle (`Start`, `End`, and the steps of [`Close(ctx)`](../SKILL.md#close)) and where the lock is held. Where a machine and its shell share a folder, the README holds both. A change that adds or removes a state, input, transition, participant or message updates the diagram in the same commit.

### Inputs (commands)

The shell steps its machine with command values, not closures.

- Each input is a command: a struct whose fields are the input's values, in an internal package beside the machine, with an `Exec` method that calls exactly one machine method and returns its effects. Fields are values only, so what an input captured is explicit, and a command prints, so a failed check, trace or log names the input.
- The shell's public methods and its handles build a command and pass it to one private entry that locks, executes it, unlocks and applies the effects. A handle calls a private shell method; it never reaches the machine or builds a closure over it.
- Commands are an open interface with no central switch: adding an input adds a type and never edits a list. Public methods need not map one-to-one to commands.
- Shell tests drive the public API, never commands. Commands are tested below the shell: fuzzed and property-tested against the machine in generated orders, and every ordering of commands that independent holders can issue concurrently keeps the invariants, with the same final view where they commute.

### Effects (the command pattern, outbound)

A machine returns what should happen as data; the shell does it.

- `Exec` only steps the machine. One effect switch handles every effect, exhaustively, so a new effect cannot go unhandled. A group of related effects may be handled by small helper methods, but there is only one switch over the effect type.
- Each effect has exactly one delivery contract across steps, stating what the receiver may assume when it arrives twice, late or out of order:
    - **idempotent**: performing it twice, or out of order, changes nothing;
    - **versioned**: it carries a version and the receiver drops a stale one;
    - **acknowledged**: one is outstanding at a time, and the machine emits the next only after the result comes back as an input;
    - **notify-only**: it carries no data, and the receiver reads the view.

  An effect that fits none becomes state.
- The effect switch does not branch on an effect's fields to choose a behaviour: different behaviours are different effects. An effect whose delivery contract would depend on one of its fields is two effects, each with its own contract ([Go example](../../go-guidelines/references/examples/patterns.md#one-behaviour-per-effect)).
- The machine carries the step; the payload stays in the shell, keyed by the step, until a component owns it.
- Order that came from registration or from control flow becomes recorded order, checked by a grammar rather than a fixed list. Before replacing registrations with recorded steps, check whether anything registers while the list is being drained.
- No callbacks run inside the shell. Methods take values, not closures over the caller's state; inputs are commands.

### Tests

- Per machine: a table test of each input from each relevant state, a property-based state-machine test against a small reference model, and a fuzz target that decodes bytes into input sequences.
- Coordinator: a property test with an adversarial effect scheduler that performs pending effects in any order their delivery contracts allow and feeds results back as inputs; replay of model traces where a model exists.
- Commands: a fuzz target and a property test that execute generated command sequences to the machine, checking invariants after each, a refused command leaving the view unchanged, and permutations of concurrently issuable commands; a mutated `Exec` is caught.
- Shell: through its public API: effects applied, the lock never held while performing, close joins everything.

## 2. Handles (scope guards)

An obligation that outlives one call, such as an exclusion, a pin or a reservation, is a value the caller holds and ends.

- Every obligation is a handle returned by a `Start` method and closed by `End`. A failed `Start` returns no handle, so there is nothing to forget to close.
- Holding the handle is the proof. A function that needs the exclusion takes the handle as a parameter: no `...Locked` functions, no held flags, no re-entrant `Start`.
- A handle may point at the shell that issued it. That is not a cycle: neither the shell nor its machines keep a pointer to the handle. They track the obligation by an identifier (a ticket) in machine state.
- An exclusion that spans I/O is machine state (a turn, a permit, a pin), never the shell lock. The shell may unlock before it performs effects; it never gives up the exclusion before the last acknowledged step.
- How handles end at shutdown is the [Close](../SKILL.md#close) rule. The issuer tracks each outstanding handle by ticket, so `Close` can cancel it, wait for its `End`, and name it in a log while it waits.
- Dropped handles are found by an idle check at test cleanup and a static rule that every `Start` has an `End` on every path.

## 3. Turns, permits and pins

The exclusions a machine hands out, named for what they are:

- **Turn** (a ticket lock): one holder at a time, granted in arrival order. Grants are FIFO: deterministic, modelable, no starvation question.
- **Permit** (a counting semaphore): up to N holders.
- **Pin** (a reference count on a version): readers keep a version alive; a writer waits for, or refuses, pinned versions.
- A wake admits every consecutive queued request it frees, not only the head. A release never waits.
- Request two exclusions in sequence, in a documented order, never both at once.
- A nested exclusion names its parent by identity (its ticket), not by kind.
- A cancel that races a grant: the grant wins and the handle is returned. Say so in the doc comment.

## 4. Ports and adapters with constructor injection

Also known as hexagonal architecture. A component declares, in its own package, the small interfaces (ports) it needs, and receives implementations (adapters) through its constructor.

- Each port has 1 to 3 methods and one purpose, named for the role.
- Dependencies are complete when the constructor returns: no setters, no late binding.
- At most about 7 dependencies per component; more means it does two jobs.
- Dependencies form a DAG. An adapter is never the caller, a pointer to it, or a closure over its state.
- Time, randomness, storage and the network are ports, so tests inject fakes.
- A shell's external dependencies, the clock and logger included, are its ports, and arrive together as one value named `Ports` (never `Deps` or `Config`), passed to the constructor and held once. No dependency is copied into a field of its own beside it, so a reader finds every port in one place and a test fakes them all through one value.
- Ports are system ports or domain ports. System ports (clock, logger, metrics, tracer) are the same in every component, carry no design signal and do not count toward the dependency cap; domain ports (stores, the chain, other shells, network clients, policies) are the component's real collaborators and do. Too many domain ports means the component has two jobs. Both kinds are injected through `Ports`; neither is reached through a global or ambient context, so the clock stays fakeable.

## 5. Sealed unions (algebraic data types)

A closed set of variants (effects, events, results) is one interface with an unexported marker method and one type per variant, consumed by an exhaustive switch the linter checks. Prefer it to a struct with a kind field and optional members, which lets invalid combinations exist.

## 6. Strategy by descriptor

A variant (a protocol version, an era, a backend) that changes behaviour in many places becomes one descriptor value per variant: a struct of data and function fields, chosen once at construction. No `switch` on the variant inside logic.

## 7. Snapshot publication (read-copy-update)

Readers that must not wait for a writer read an immutable published snapshot. The writer builds the next snapshot, publishes it in one step, and never changes a published one.

- A reader that acts on a snapshot rechecks that its version still stands at the point of use, under the owner's exclusion if the action must be atomic with the check.
- Publish after the change commits, never before.

## 8. Generations (optimistic concurrency)

A counter that changes on every invalidating event. Work that started under one generation is checked against the current one before it takes effect.

- A release around I/O is two operations: the first reads what the I/O needs plus the generation; the second revalidates the generation and applies or discards the result.
- A generation is owned by whoever bumps it. Before making one part of a machine's state, find every bump.

## 9. Broadcast wake (a change signal)

Waiters wait on one shared change signal instead of a channel each. After the input that changed the state, the owner swaps in a fresh signal, then fires the old one once the lock is released. A waiter rechecks its condition and takes the current signal in one hold, so a change between the two cannot be lost.

## 10. Wait set (a wake per waiter)

When each grant names its waiter (a ticket, a writer id), keep one channel per parked waiter instead of a broadcast. The wait set is its own structure, used under the owner's lock, with explicit operations:

- **park(key)** returns the waiter's channel. A wake that already arrived for the key returns a closed channel, so a grant evaluated before the waiter parks is not lost.
- **wake(key)** returns the channel for the owner to close after the lock is released; if the waiter has not parked yet, the wake is recorded.
- **withdraw(key)** removes a waiter that stopped waiting (abandoned, refused, cancelled).

Each key is parked once and woken at most once, and both are asserted. A grant answered at once creates no entry. The set is empty when the owner closes, and its Close checks that. Use a broadcast wake when every waiter must recheck shared state; use a wait set when the machine's effects already name who was granted.

## 11. Transactional outbox (post-commit steps)

Side effects that must follow a durable change, such as events, cache updates or deletes, are recorded with the change and run after the commit, in recorded order. An interrupted run is completed from the record on restart.

- Record the intent before the first irreversible step; clear it after the last.
- The steps after commit are idempotent, because recovery may run one again.

## 12. Publish and subscribe

Components that react to another's changes subscribe to events rather than being called directly.

- Publish after the lock is released, never under it.
- Each subscription states its policy when its buffer is full: block, drop, or coalesce.
- An event carries what happened, not instructions for the receiver.

## 13. Single owner (active object)

Each background loop has one owner that starts it, stops it and joins it. Other components hand it work by enqueueing on the owner, never by starting goroutines of their own.

- The enqueue never blocks while the caller holds an exclusion the owner's loop needs.
- A loop whose pace the caller sets is a blocking pull method (`Next(ctx)`), an iterator the caller drives, instead of a goroutine.

## 14. Lock hierarchy

Every lock has a rank, and every code path acquires in ascending rank. The rank list is data: a table test checks every program against it, and a debug check runs at each acquire. A leaf lock wraps no call that can block, take a lock, or reach a port. It may call lock-free values its owner holds exclusively (machines, wait sets, state structs). Only the owning type takes its lock.

## 15. Reference model (model-based testing)

The behaviour that matters is stated once in a small model, either a formal specification or a reference implementation in the test, and the real code is checked against it. For stateful code the model comes first and the code follows it ([model-driven development](model-driven.md)).

- Property tests drive random input sequences through both and compare after every step; each is named for the model invariant it ports.
- Traces exported from a formal model are a committed test corpus, replayed against the code; every divergence gets a ruling: the model learns the code, the code is fixed, or the defect is kept and pinned.
- The model's invariants and guards are the code's debug checks, and the code's assertions are the model's invariants ([contracts both ways](model-driven.md#contracts-both-ways)).
- The model observes only what the code can observe.
- How faithfully the model reflects each input and effect is recorded per row and audited; a model that has drifted proves nothing about the code.
