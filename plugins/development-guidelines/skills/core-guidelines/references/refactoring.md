# Refactor steps

Detail for the "Scope of a change" rules in [SKILL.md](../SKILL.md). Language skills carry the examples.

## Commits

- **A commit either moves code unchanged or reshapes it in place, never both.** A reviewer checks a move by comparing text and a reshape by reading logic; a commit that does both gets neither check, and the edit hides in the moved lines.
- Order each stage: move, then model (see `tla-guidelines`), then reshape. Never redesign while moving.
- The model of a reshape is finished before the reshape's first commit: the new shape behind a switch, every existing failing config still failing, the new shape passing and reaching the same states as the old, each new guard mutated ([done in the model](model-driven.md#done-in-the-model)). Every later design change in the loop, however small, goes through the model the same way before the code.
- A move re-pins the model's file and line references and changes nothing else in it.
- Swap a lock in one commit, every site of it. A lock that is half swapped excludes nothing: the sites still on the old lock and the sites on the new one no longer exclude each other.
- New components with no callers can be built in parallel. The commits that wire them in, swap a lock or move a caller are serial.
- Each fix shows a test that fails without it, and the commit body says how: `Fail-before: <mutation> -> <test> fails`.
- Merge the upstream base into the refactor's base before each wave of work, and each item branch merges that base. A stale base turns into conflicts in files nobody meant to touch.

## Tests across a reshape

- Before a reshape, route the tests through one fixtures file whose bodies equal today's code. The reshape then edits only the fixture bodies, and every test keeps its expectations.
- Pin every defect the refactor deliberately keeps with a deterministic test before the reshape, so the reshape cannot fix or worsen it by accident. A kept defect is an invariant the new code deliberately lacks; if a model exists, its failing config must keep the same verdict.
- Before designing on a kept defect, check that the code still has it. A defect already fixed upstream gets a guard test, not a pin.
- Port an old type's tests to its replacement, same cases, before deleting the old type. Move its consumers to a small interface first, so their tests need no edit.
- A test that probes a lock's implementation (a stack frame of the lock call, a held flag) cannot survive a lock swap. Replace the probe with one of observable state, and keep the expectation.
- Before swapping instrumentation, give the replacement every label and level the old sites recorded.

## Before designing

- Re-read the code at the head you will change. Notes, plans and models cite an older revision, and the code moves under them.
- A design states what it did not verify, and lists the code facts that contradict its decisions as open questions before its plan.
- Where the code has no model yet, inventory the part the refactor touches (inputs, effects, lock sites, goroutines, lifecycle) and model it as it is before designing its replacement ([coverage](../../tla-guidelines/references/coverage.md#inventory)). The as-is model is the control the new shape is compared against.
- Count lock sites by acquisition, not by mention of the lock's name. A grep for the name counts declarations, comments and helpers; the count that matters is the number of places that take it.
- Boolean parameters are modes. Count them and name the programs they actually select before decomposing: one function with five flags can be nine programs, not five types and not thirty-two.
- A count of types in a plan is a grouping, not an inventory. Enumerate entry points, sets of state and goroutines separately, and design to the sets of state.
- "Which tests change under rule X" is a run, not a guess. Build the rule into a scratch copy of the file through a build overlay, leave the repository unedited, run the tests, then run them without the overlay for a baseline.
