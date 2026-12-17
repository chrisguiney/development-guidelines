# Triage: model bug, code bug or design gap

Detail for "A violation, or a suspicious pass" in [SKILL.md](../SKILL.md). TLC checks the spec. Whether a result says anything about the code depends on whether the spec says what the code does, and that is checked by reading, every time.

## A violation

1. **Read the whole trace.** Write the counterexample out as a numbered list of steps in plain words. Confirm it is the scenario the config is named for: a Bug config can fail on its named property by a path nobody intended.
2. **Find each step in the code.** For every step, cite the file and line that performs it at the pinned revision, and for every pair of adjacent steps taken by different processes, say what in the code lets the second run there (a lock released, a port call with no lock held, a goroutine not yet joined).
    - A step with no code counterpart is a **model bug**.
    - An interleaving the code excludes (the lock is still held; the caller has already been joined) is a **model bug**: the spec's atomicity is too fine or an exclusion is missing.
3. **Check the port and error mappings on the trace's path.** For each port outcome the trace uses, open the real port and list its returns. The usual faults:
    - the model answers an error where the code returns a non-error result ("busy", "already current") that the caller treats as nothing to do;
    - the model has no failing outcome where the code's call can fail;
    - the model answers at once where the code waits, with or without a limit.
4. **Reproduce it in the code.** Write a test that forces the trace's interleaving: fake ports that block until released, the fake clock, a deterministic-time bubble. It must fail for the reason the trace gives.
5. **Classify.**

| Class | Sign | What happens |
| --- | --- | --- |
| Model bug | a step or interleaving the code cannot perform; a port or error mapping the code contradicts | Fix the spec. Record a DRIFT entry if the difference was unlisted. Rerun every config of the spec and re-record state counts: a corrected mapping moves other verdicts |
| Code bug | every step cited, and the test fails | The Bug config stays as the reproduction; the test, then the fix as its own change; the fixed shape passes; the fix's guard gets a mutation |
| Design gap | spec and code both do what the design says, and the outcome is still unwanted; or the design is silent and the two chose differently | Not the modeller's or the developer's to settle. Put both shapes behind a switch, show what each costs (which property each fails), and take a ruling from the design's owner. The ruling is recorded where the design lives |

- **A test that passes is not yet a model bug.** First name the step of the trace the test could not force. If the harness cannot hold a port open or order two goroutines, the test proved nothing.
- **A violation of a property the fix was never meant to keep** is a design question about the property, not a defect in either side.
- **A defect the refactor deliberately keeps** stays a failing Bug config with the same verdict, pinned by a test (core [Tests across a reshape](../../core-guidelines/references/refactoring.md#tests-across-a-reshape)).
- A parse or evaluation error is none of the three: it is a broken spec, and the runner reports it as wrong, never as "fails as expected".

## A pass that is wrong

A passing config is a claim that the property holds for the behaviours the spec has. Each line below is a way the spec can lack the behaviour that matters.

| Fault | What it looks like | Check |
| --- | --- | --- |
| Vacuous pass | the invariant constrains states the config never reaches: constants too small, an action never enabled | a probe per action and per branch the property depends on, failing as "reached" |
| A guard that drops what was needed | a staleness guard (a generation, a closed flag) discards an input the design needs acted on, such as a failure reported after the component's own step moved the generation. Every safety invariant passes, because nothing happens | a probe that a wanted input acts under the guard; a property stating what must follow the input (a failed restart is followed by an alternate, a resync or a running batch) |
| Missing interleaving | steps folded across a lock release; a wait modelled as an immediate answer; an action gated on "open" where the code lets admitted work finish after refusing new work | the row audit's "what can step in between"; every lock release an action boundary |
| Port mapping the code contradicts | the model's fallback runs on an outcome the code treats as success, so the model has a recovery the code never takes | a table of the port's returns with file and line beside the model's outcomes |
| Holds by construction | the fix's guard, precondition or assignment is the property (`pen = {c.conn}` under `PenaltyToArmedConn`) | say so in the README; count only the Bug and mutation configs as evidence |
| Missing liveness | safety says nothing bad happens; nothing says the retry, recovery or wake the code exists for ever happens | a liveness property per purpose, in its own config, with a Bug config that fails it |
| A mutation that builds the bug | the mutation writes the violating value itself, so the failure shows the property can read it, not that anything prevents it | the mutation removes one guard and the violation arises from the remaining actions |
| English wider than the property | the name or README claims more than the variables the property reads | restate the property in words from its definition alone; narrow the words or widen the record |
| A planted bug inside the real spec | a step tests a fault constant (`Mutation = "NoStamp" \/ ...`), so a reader takes the wrong branch for the design | the bug moves to the `...Bugs` module as a `Buggy...` definition, swapped in by its config |
| No as-is config | each Bug config isolates one defect with the other fixes switched on | one config with every switch at the code's value |
| Fails on the wrong property | a Bug config fails, on something other than what it names | the `EXPECT` line, enforced by the runner |
| The fix holds only at the bound | one batch, one install, a one-bit queue | state the bounds beside the verdict; a config at the next size for properties that count or order |
| A model observable the code lacks | the model decides by an id order or a global view the code cannot see | every guard reads only what the code at that line can read |
| Fairness that assumes the answer | strong fairness "so liveness passes"; fairness over `Next` | fairness per action with the code's reason for it |
| Deadlock check off | a stuttering disjunct or `CHECK_DEADLOCK FALSE` | the cfg's reason, and the liveness property that stands in |
| A syntactic mutation | the mutated spec errors or the mutated code fails closed, and the test stays green for the wrong reason | read the mutated text; prefer flipping an operator to deleting a block |

## Reviewing a spec

A review of a high-risk spec answers four questions and reports what it did not read.

1. **Faithfulness.** Is every lock-released step its own action, and can everything the code allows run between any two? List omissions and additions.
2. **Properties.** Is each one non-vacuous, does each fail in its Bug config, and which hold by construction? What is missing, liveness first?
3. **Rulings.** Does each design ruling the spec was written to decide follow from a config, or is it only illustrated by a mutation that builds its own violation?
4. **State space and hygiene.** Symmetry conditions, deadlock check, `VIEW` and constraints, fairness reasons, bounds, an as-is config.

The reviewer runs each config once, says which traces were read in full and which were only confirmed by the violated property's name, and lists every premise taken from a comment instead of the code.
