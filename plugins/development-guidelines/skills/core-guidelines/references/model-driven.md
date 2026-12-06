# Model-driven development

Detail for the "Model first" rules in [SKILL.md](../SKILL.md#model-first). The model is the first place a design exists and the last place a change is finished. This page covers the loop that keeps a model and a codebase in step, the gate a change passes before code starts, how constraints move between the two, and who updates what. The specification rules are in [`tla-guidelines`](../../tla-guidelines/SKILL.md); the language skills carry the code forms.

It applies to stateful code: anything whose correctness depends on interleaving, ordering, lifecycle, locks, exclusion or a state machine. Pure computation goes straight to a failing test.

## The loop

```text
model  ->  test  ->  code  ->  review  ->  model
```

1. **Model.** The change is made in the spec first and checked there: reshape, fails, passes, mutation (below).
2. **Test.** The model says what to test: a test that reproduces each counterexample, a property test named for each invariant, and the replay of the regenerated trace corpus. The tests fail on the present code for the reason the model gives.
3. **Code.** The smallest change that makes them pass, with the model's invariants and guards as debug checks ([contracts both ways](#contracts-both-ways)).
4. **Review.** Every finding and every change made in review goes back into the model before it goes into the code.
5. **Model.** The spec, its coverage rows and its DRIFT entries describe the code that merged, at the revision that merged.

The loop is the same for the three kinds of work; what "fails" means differs.

| Work | Reshape | Fails | Passes | Mutation |
| --- | --- | --- | --- | --- |
| Greenfield design | the design as a spec, its open choices as constants | each rejected alternative fails the property that rejects it | the chosen design passes, with liveness | every guard, removed, fails its property |
| Refactor | the new shape behind a constant; the old shape stays as a control | every existing Bug config keeps its verdict on both shapes; a defect the refactor keeps still fails | the new shape passes, and reaches the same states as the old with new features off | every guard the new shape adds |
| Defect or behaviour change | the fix behind a constant | the code as it is fails the named property | the fix passes | the fix removed is the as-is config; plus one per new guard |

- **In a refactoring loop, every design change goes into the model first, however small it looks in the code.** Moving a lock, splitting a step in two, turning a call into an effect, changing who answers a port: each is a reshape in the spec, checked, before the code is touched. Drift is then bounded by one change, and a design that does not work is found for the price of a spec edit.
- A refactor's stages run move, then model, then reshape ([refactor steps](refactoring.md#commits)). A move changes no behaviour and needs no model change beyond re-pinning line references; the model of a reshape is finished before the reshape's first commit.
- Design questions are settled in the model, not in review of the code. Where two shapes are in dispute, both go behind a switch and the configs show what each fails.

## Done in the model

A code change may start only when its model change is done. Done means all of:

1. **Reshape:** the spec has the new design behind a constant, and the old one is still selectable.
2. **Fails:** a config shows the property the change is for failing without it, on the property it names.
3. **Passes:** the target config passes with the deadlock check on, each new action is shown reached by a probe, and each thing the design must eventually do has a liveness property.
4. **Mutation:** each new guard and each new invariant has a mutation that removes one guard and fails the named property.
5. **Measured:** distinct states and verdicts are recorded before and after for every config of the spec; with the new feature off the counts are unchanged, and any drop is proved harmless.
6. **Mapped:** each action cites the code file and line it stands for (for new code, the planned input's name), each port outcome is mapped to a return of the real port, and the coverage rows and DRIFT entries are edited in the same commit.
7. **Corpus:** where the package has a trace corpus, it is regenerated from the new spec.
8. **Read:** for a change in a high-risk class (a lock released between steps, shutdown, fault accounting, handle lifecycle, wakes), someone other than the author has read the port mappings against the code.
9. **Committed** on the model's integration branch.

The dispatch for the code change then carries, as facts: the model commit; the name map from actions to inputs and effects; each invariant with the check or test that will carry it; each counterexample the tests must reproduce; and what the model does not cover. A developer handed a design with no model commit for stateful code hands it back.

## Review

- A review finding on the code is first a question for the model: does the spec have the same flaw? A spec transcribed into a test shares its mistakes.
    - If the model has the flaw, add a Bug config the finding fails and an invariant that would have caught it, then the fix.
    - If the model was right and the code diverged, the replay or a property test should have caught it; add the missing one.
- A change that cannot affect the model (a rename, a log line, a comment) gets one line in the spec's README saying why, so the next reader does not have to decide again.
- Fixes found by other means (a golden file, reference vectors, a production trace) are modelled too, where the rule is stateful: the acceptance rule goes in the spec so the defect shows there.
- A review of the model itself is a review of faithfulness, not of TLA+ style ([reviewing a spec](../../tla-guidelines/references/triage.md#reviewing-a-spec)).

## Contracts both ways

The model's constraints and the code's assertions are one set of contracts, written twice. Each is carried across, in both directions, and the pairing is recorded.

**Model into code.**

| In the model | In the code |
| --- | --- |
| An invariant over one component's state | a self-check after every input, in debug builds, compiled out of release builds; and a property test named for the invariant |
| An invariant across components | a check on the coordinator's composed view, or a replay comparison; never a runtime check inside one child |
| An action guard the component enforces | a refusal: an error, no state change, no effects |
| An action guard the caller must guarantee | a precondition check |
| What an action establishes (its primed state) | a postcondition check |
| An action property (what a step may change) | a debug check comparing the view before and after the input |
| A constant the model assumes (a timeout is positive, a capacity is at least one) | a precondition where the value enters, so an unreachable path stays unreachable |
| An order a reduction relies on (first-in-first-out, sorted) | a postcondition or self-check that pins it |
| A liveness property | a test in deterministic time that the thing happens; not an assertion |

**Code into model.**

| In the code | In the model |
| --- | --- |
| A precondition | the guard of the action, or an invariant that no caller breaks it, with the violation a reachable error state the invariant forbids |
| A postcondition or self-check | an invariant or action property |
| A panic the language defines (send on a closed channel, a double close) | a reachable error state and an invariant that it is never reached |
| A refusal | the action's refusal branch: no state change, checked by a property |
| An assertion over pure arithmetic | no model counterpart; a table or property test, and a recorded reason |

Rules:

- **Every model invariant has a code check or a named test, and every code assertion has a model counterpart or a recorded reason why not.** The pairing is a table in the spec's README or the coverage matrix: invariant, code check or test, the mutation on each side.
- Acceptable reasons for no counterpart: the assertion is over pure computation; it is observation only; the component it guards is outside the modelled set (recorded as a gap, with the next model that will take it).
- A check holds in every legal state, shutdown interleavings included. Check it in the model before writing it in the code; one that fires on a legal path is a defect in the check.
- The pair shares its mutation: the guard removed in the spec fails the invariant, and the same guard removed in the code fails the named test or trips the check.
- A check that restates the line above it carries nothing across. A check relates several fields, state to an exclusion, or state to its history.
- Go: `check.Pre`, `check.Post` and `check.Slow` under the `debug` build tag ([Go assertions](../../go-guidelines/SKILL.md#assertions-examples)).

## Keeping in sync

**Branches.**

- The model repository has an integration branch for each integration branch of the code, with the same name. Model changes land on topic branches and merge into it; code that depends on a model change names the model commit.
- Both integration branches merge their upstream base before each wave of work.
- The corpus in the code repository is the projection of one model commit, and says which.

**Who updates what, and when.**

| When | Model author | Developer | Reviewer | Integrator |
| --- | --- | --- | --- | --- |
| A design change is proposed | reshapes the spec; fails, passes, mutation; rows, DRIFT, corpus | waits | reads high-risk port mappings against the code | records the model commit in the dispatch |
| Code is written | answers questions by adding configs, not prose | tests from the model, then code, then debug checks; reports every new or renamed input, effect and assertion | | |
| An input or effect is added, renamed or removed in the code | adds, renames or removes the matrix row in the next model change | names it in the hand-back | | opens the model item; holds the code until the row exists |
| A review finding lands | models it first | fixes after the model | re-reads the changed rows | |
| Code merges | re-pins line references and the matrix's revision; re-audits rows whose files changed | | | runs the matrix check and the corpus replay at each integration |
| A phase closes | re-reads every row against the final revision | | checks the matrix against the code | merges both integration branches together |

- One role may be one person or one agent; the rule is that each cell has an owner. Where agents do the work, the roles are separate dispatches, and the model author never edits product code.
- The matrix and the DRIFT log are edited in the same commit as the spec change that alters them, never in a later tidy-up.
- "Has a model" is reported as counts by fidelity, with unverified rows counted apart, at each integration.

## Catching up

Code that started without a model is brought under one by inventory, risk and a coverage matrix, in that order: [coverage and fidelity](../../tla-guidelines/references/coverage.md). Until a row is covered, changes to its code still go model first: the change is the reason to model that row now.
