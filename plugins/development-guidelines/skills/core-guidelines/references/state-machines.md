# State machines

Detail for the "State machines" rules in [SKILL.md](../SKILL.md). The pattern suits a subsystem whose state many callers change concurrently and whose correctness depends on the order of those changes. Language skills carry the examples.

## Shape

1. **One shell per subsystem, one leaf lock, one coordinator.** Every input: lock, call one coordinator method, unlock, perform the returned effects. Nothing slow runs under the lock, and the lock covers one input.
2. **Machines are side-effect free.** A machine takes no lock, reads no clock, starts nothing, does no I/O and does not log. Time arrives as an argument. It owns its state privately; nothing it holds is reachable from outside.
3. **Split by independent sets of state.** Two sets joined by a couple of rules are two machines, and the rules live in the coordinator. Children never know their parent or siblings; the parent applies its children's effects.
4. **Views.** Each machine exposes a view: a plain-data copy of what readers and cross-machine invariants need, comparable for equality. The coordinator's view composes its children's.
5. **Cross-goroutine state inside an otherwise confined component** gets its own small shell; the rest stays a value owned by its goroutine.

## Exclusions and handles

- An exclusion that spans I/O is machine state (a turn, a permit, a pin), never the shell lock. The shell may unlock before it performs effects; it never gives up the exclusion before the last acknowledged step.
- Every obligation is a handle returned by a `Start` method and closed by `End`. A failed `Start` returns no handle, so there is nothing to forget to close.
- Holding the handle is the proof. A function that needs the exclusion takes the handle as a parameter: no `...Locked` functions, no held flags, no re-entrant `Start`.
- No callbacks run inside the shell. Methods take values, not closures over the caller's state.

## Effects

- `apply` only steps the machine. One evaluation switch handles every effect, exhaustively, so a new effect cannot go unhandled.
- Each effect has exactly one class across steps:
    - **idempotent**: performing it twice, or out of order, changes nothing;
    - **versioned**: it carries a version and the receiver drops a stale one;
    - **acknowledged**: one is outstanding at a time, and the machine emits the next only after the result comes back as an input;
    - **notify-only**: it carries no data, and the receiver reads the view.

  An effect that fits none becomes state.
- The machine carries the step; the payload stays in the shell, keyed by the step, until a component owns it.
- Order that came from registration or from control flow becomes recorded order, checked by a grammar rather than a fixed list. Before replacing registrations with recorded steps, check whether anything registers while the list is being drained.

## Tests

- Per machine: a table test of each input from each relevant state, a property-based state-machine test against a small reference model, and a fuzz target that decodes bytes into input sequences.
- Coordinator: a property test with an adversarial effect scheduler that performs pending effects in any order their classes allow and feeds results back as inputs; replay of model traces where a model exists.
- Shell: effects applied, the lock never held while performing, close joins everything.
