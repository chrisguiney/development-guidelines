# Trace corpus

Detail for the "Trace export and corpus replay" rules in [SKILL.md](../SKILL.md). The model's behaviours, written out as files and replayed against the code's machines, are a test corpus for the package: the model supplies the input sequences and the expected state after each, and the code is checked against them on every test run, with no TLC involved.

## Export

One script in the model repository, with three modes:

| Mode | From | Writes |
| --- | --- | --- |
| simulate | a config that passes, in TLC's simulation mode, with a recorded seed, count and depth | one file per behaviour, stutter steps removed |
| counterexample | a `*Bug.cfg` | its error trace as one file, the failing step marked and the violated property named |
| project | the full traces | a slim copy holding the action and the compared variables, in the layout the code's replay reads |

Each file:

```json
{"spec": "Pool", "config": "PoolSmall", "specHash": "sha256 of the module and every module it extends",
 "kind": "simulation", "violated": null, "divergeAt": null, "seed": 7,
 "steps": [{"i": 0, "action": {"init": true}, "state": {"holder": null, "waiting": 0, "settled": true}},
           {"i": 1, "action": {"input": {"op": "Request", "by": "w1"}}, "state": {"holder": null, "waiting": 1, "settled": false}},
           {"i": 2, "action": {"shell": "Granted", "by": "w1"}, "state": {"holder": "w1", "waiting": 0, "settled": true}}]}
```

- The **action** is the spec's action variable, and its class says who took the step: `input` (an input of the component under replay), `perform` (an effect the shell performed), `shell`, `env`, `init`. Only `input` steps are driven.
- Values map one way, written down once: records and string-keyed functions to objects, sequences and tuples to arrays, sets to sorted arrays, model values to strings.
- Full traces carry every variable and can run to tens of megabytes; they stay in the model repository or are regenerated. The projection is what is committed beside the code.
- The projection keeps every step and its index, so `divergeAt` still points at the right one.

## Mapping

The corpus has a README, generated or checked with it, holding two tables. They are the contract between the repositories.

```markdown
| Trace field | Meaning | Code view field |
| --- | --- | --- |
| `holder` | `null` when free, else the holder | `View.Holder` (`None` when free) |
| `waiting` | queue length | `View.Waiting` |
| `settled` | no slot is free while a ticket waits | none: selects the steps to compare |

| op | Fields | Code call |
| --- | --- | --- |
| `Request` | `by`, `refused` on a refused request | `Request(kind)` |
| `Leave` | `by` | `Leave(ticket)` |
```

- Inputs are named for the code's methods. Where the model's name differs, the map is here and in the matrix row.
- A model process name (`w1`, `closer`) ties a later input to the ticket an earlier one created; the code never sees it.
- Every compared variable is one the code's view can answer for. A variable with no view field is not exported in the projection, and its absence is a line in the README, not a silent omission.
- A refused input is exported with what refused it, so the replay checks the refusal and that it changed nothing.

## Replay test

One test per corpus, in the package that owns the machine:

1. Build the machine through its constructor, with fake ports.
2. For each step whose action is an `input`, make the mapped call.
3. On each settled step, compare the machine's view with the step's state.
4. Give the trace a verdict: clean, diverged (at which step), skipped, or stopped.

- A simulation trace must be clean. A counterexample must diverge at or before `divergeAt`, or be refused there, as the expected-divergence table says; a counterexample the code follows to the end is the defect, reproduced.
- An input with no mapping fails the test. It never falls through to a default.
- The replay drives the machine below the shell, so it needs no lock, clock or goroutine.
- A trace of a config that models a rule the code no longer has is stopped, by config name, with the reason in the table.
- Port the model's invariants as well: a property test named for each invariant, over generated input sequences, catches what the sampled traces miss.

## Determinism

- **Export:** the seed, count and depth of every simulation are arguments recorded in the file or the README. Keys are sorted, sets are sorted arrays, output is compact, and no timestamp, host name or absolute path is written.
- **Regeneration is a no-op on an unchanged spec:** run the export twice and the tree is identical. A diff with no spec change is a bug in the exporter.
- **Replay:** no wall clock, no real goroutines, no map-order dependence in the comparison.
- **Counterexamples:** TLC's breadth-first search with several workers can return different shortest traces between runs. Export a counterexample once per spec change and commit it; don't regenerate it on every run and expect the same bytes.

## Keeping it current

- The corpus is regenerated in the same change as the spec edit that alters it; a spec change with a stale corpus is not done in the model.
- The model repository's check regenerates the projection and fails if the tree differs.
- The code repository's copy records the model commit it was projected from. The replay, or a check beside it, fails when a file's `specHash` is not the hash of that commit's spec, so a hand-edited or half-updated corpus cannot pass.
- After regenerating, count the actions the corpus reaches. A key action at zero means raise the simulation count or add a config; a refusal or `Close` path that only a rare interleaving reaches gets a directed config.
- When an input is added, renamed or removed in the code, the mapping table, the matrix row and the corpus change together, model first.
