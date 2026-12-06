# Reductions

Detail for the "Reductions" rules in [SKILL.md](../SKILL.md#reductions-details). A reduction is any modelling choice that cuts distinct states or interleavings by asserting something about the code: an order, a canonical form, an interchangeability, an irrelevance, an atomicity. Each is a claim about the code, and a false one removes exactly the behaviours a bug lives in.

## The reductions

| Reduction | Cuts | The code must guarantee | Hides, when it does not |
| --- | --- | --- | --- |
| **Queue order**: a first-in-first-out sequence taken at the head, instead of a free pick from a set | every interleaving of the other pick orders | one consumer, taking in arrival order, under one lock or from one channel | out-of-order delivery, a second consumer, a requeue at the tail |
| **Sort or canonical order**: a set kept as a sorted sequence, or a record normalised after each step | permutations of equal content | the code keeps the same order, or nothing reads the order | a bug in the insert position; anything that compares by position |
| **Order as an unordered collection**: a bag or set where the code has a queue | orderings of the queue | nothing in the code or a property depends on the order | starvation, FIFO violations, head-of-line blocking |
| **Symmetry** over model values | about n! | the elements are interchangeable: nothing ranks, orders or names one | anything decided by rank, id order or send order |
| **`VIEW`** dropping a variable from the fingerprint | states that differ only there | no action and no checked property reads it | the behaviours reachable only from the merged states |
| **Atomicity grouping**: several code steps as one action | the interleavings between them | no other process can step in between: one lock held throughout, or state no one else reaches | every bug between the steps; the classic is a fold across a lock release |
| **Imposed order between processes**: one process's step enabled only after another's | orders the code cannot produce | a happens-before edge in the code: a join, a channel receive, a held exclusion | the race, if the edge is a habit of the scheduler and not a guarantee |
| **Small constants** | everything larger | the bug needs no more than the bound | a per-item bound that coincides with the aggregate at one item; a wrap at three |

Two of these pull in opposite directions, and both mistakes are common:

- A sequence where the code is unordered adds states that differ only in an order nothing reads. Use a bag.
- A free pick where the code is ordered adds interleavings the code cannot perform, and traces a corpus replay cannot follow. Splitting inputs into commands and per-run feedback, with each run's feedback in a first-in-first-out queue, grows the state count if any run may take any entry; it shrinks again once the model takes entries in the order the code's executor already does.

Model the order the code has, no more and no less.

## When a reduction is sound

All three, recorded in the cfg or the spec beside the reduction:

1. **The code guarantees it.** Cite the file and line that makes it so: the single consumer loop, the sorted insert, the lock held across both steps, the join before the next start.
2. **An assertion or test pins it in the code.** A postcondition that the queue is taken at the head, a self-check that the slice is sorted, a test that a second consumer is refused. If the code later loses the guarantee, the assertion fails; without it the model stays green and wrong (core [contracts both ways](../../core-guidelines/references/model-driven.md#contracts-both-ways)).
3. **The reduction is measured**, as below, and a control config keeps it off.

```text
\* FetchFeedback.cfg
\* Order = "fifo": a run takes its feedback at the head of its own queue.
\* Code: executor.go cascade 102-125 applies a round's effects in order and
\* executes their answers in order; one goroutine per run.
\* Pinned by: check.Post in cascade (answers executed == answers queued, in
\* order) and TestCascadeOrder.
\* Control: FetchFeedbackFreeSmall.cfg, Order = "free", same invariants.
CONSTANT Order = "fifo"
```

Symmetry has its own conditions (model values, no `CHOOSE`, nothing ordered or named, no liveness), listed in [SKILL.md](../SKILL.md#performance-examples). A `CHOOSE` of the least element to canonicalise a set orders it, and so rules symmetry out on that set.

## When it hides bugs

Don't reduce when:

- **the order is only usual.** Goroutine start order, map iteration, arrival order across two connections, which of two timers fires first, which waiter a broadcast wakes: the scheduler's habit is not the code's guarantee;
- **the reordering is the bug.** A model of a suspected out-of-order publish cannot assume publication order;
- **something reads the canonical form.** A property or action that compares by position, takes "the first", or counts distinct entries sees the normalised value, not the code's;
- **the grouped steps straddle a lock release, a blocking send or a wait.** That boundary is where every other process steps in;
- **the dropped variable feeds a guard**, even indirectly through a definition;
- **the constants make two bounds coincide.** One item, one connection or one batch often makes a per-item rule and an aggregate rule the same number, so the property is decided by whichever is checked first and the other is unpinned. Use the smallest constants at which they differ.

A reduction added because a run was slow, with the justification written afterwards, is the pattern to refuse.

## Measuring

Record for every config, before and after any change to a spec: distinct states, depth, time and verdict (and for a Bug config, the property it fails on).

```text
config                  before                     after                      note
FetchTarget.cfg         pass  19,248,075  d 61     pass  9,611,204  d 61      halved: see proof
FetchTargetForkBug.cfg  fails ForkNotLost          fails ForkNotLost          unchanged
FetchSmall.cfg          pass  7,743  d 23          pass  7,743  d 23          feature off: unchanged
```

- **With the new feature off, the count is unchanged.** A refactor of a spec that adds a switch leaves every old config at its old distinct-state count and depth when the switch is at its old value. A different number means the refactor changed the old behaviour.
- **A drop needs a proof that no behaviour was lost.** Two parts:
    1. **Equal reachable sets under a `VIEW`.** Define one projection onto the variables both versions share (the old spec's variables, expressed in the new one's). Run the old spec and the new one, new features off, each with that `VIEW`, and compare: the same number of distinct states at least, and the same set where the states can be dumped and diffed. A smaller set is a lost behaviour; a larger one is a new behaviour that should have been behind the switch.
    2. **An ablation.** Put each reduction back alone and rerun. Each one's share of the drop is recorded, the shares account for the whole, and every verdict is the same with it on and off. A share nobody can attribute is a lost behaviour until found.
- **A rise is explained too**: which new variable or interleaving it comes from, and whether a ghost variable belongs in the fingerprint.
- **Every Bug config still fails on the same property.** One that starts passing means the reduction removed the behaviour the bug needs.
- **Keep the control.** A config at small constants with the reduction off, checking the same properties, stays in the suite. When it and the reduced config disagree, the reduction is wrong.
- A config whose trace needs both halves of a split stays unsplit, as a long-run config outside the routine check.

## Budgets

- Set two budgets per config and write them down: one for iteration, one for the full run. A config over budget is split by subject, the steps the subject does not read made atomic, before anything is added to it.
- Prefer an exact reduction (resetting scratch state that is dead after a step, so two states become equal) to a `VIEW`, which only declares them equal.
- A reachability probe that needs large constants reports "unreachable at this bound", with the bound; it does not report unreachable.
