# Coverage and fidelity

Detail for the "Coverage and fidelity" and "Traceability" rules in [SKILL.md](../SKILL.md): how to bring a codebase that started without models under them, and how to know, row by row, what the models do and do not say about the code.

Three files in the model repository carry it, each with stable ids so the others can cite them:

| File | Holds | One entry per |
| --- | --- | --- |
| concurrency inventory (`CONCURRENCY.md`) | goroutines, locks, channels and the hazards found in them | hazard |
| coverage matrix (`COVERAGE.md`, or one per subsystem) | which spec action stands for each code input and effect, and how faithfully | code input, return or effect |
| DRIFT log (`DRIFT.md`) | every difference between model and code, or code and a reference | difference |

## Inventory

Before the first spec of a subsystem, list what the code has. Enumerate mechanically where the code allows it; a count taken from a design document is a grouping, not an inventory (core [Before designing](../../core-guidelines/references/refactoring.md#before-designing)).

- **Inputs:** every way state can change from outside: exported methods, command types, callbacks other components run, timer callbacks, and each outcome a port can return (success, each error, and each non-error "did nothing" result).
- **Effects:** every way the code acts on the outside: port calls, sends, wakes, published events, timers armed and stopped.
- **Locks:** each lock by acquisition site, with the fields it protects. Mark every place one logical decision releases a lock and takes it again; the gap is where other inputs interleave.
- **Goroutines:** every `go` statement, worker pool and timer callback, with its owner, its cancellation signal and its join point. One with no join is a finding already.
- **Channels:** capacity, who sends, who receives, who closes, and what a full or closed channel does to each sender.
- **Lifecycle:** the constructor, `Close`, every handle's `Start` and `End`, and what is refused, cancelled and waited for at shutdown.
- **Existing checks:** every assertion, precondition and invariant the code already states. Each becomes a model invariant or guard, or gets a recorded reason why not (core [contracts both ways](../../core-guidelines/references/model-driven.md#contracts-both-ways)).

Read the code at one pinned revision and record it. Each input and effect becomes a matrix row, starting at `unmodelled`; each hazard gets an id in the concurrency inventory.

## Priority

Model by risk, not by file order. The order that has found the most:

1. **A lock released between the steps of one decision.** A question asked of a port with no lock held, and its answer applied as a later input: anything can step in between, and no per-step check in the code can see it.
2. **`Close` and shutdown.** Refuse, cancel and wait, return; every handle and goroutine against every in-flight step.
3. **Fault accounting that decides recovery.** The counters are arithmetic, but what they decide (recycle a connection, abandon a batch) is often what a blocked call's return, and so `Close`, depends on.
4. **Handle lifecycle.** `End` on every path, acknowledged once, the pin an `End` returns being the one its `Start` took.
5. **Wakes.** Broadcast generations, per-waiter wakes, timers that fire after `Close` or after the state they were armed for.
6. **The rest:** reads, one-step state drops, routing.

Split what is found along the line between state over time and pure computation:

- Bookkeeping with no ordering hazard (counters, sums, prefix relations within one machine's state) gets a property test in the code, and the model keeps only the bounded decision it feeds ("strikes reached, so recycle").
- Observation-only effects (a metric, a log line) are ruled out of scope by a test showing that emitting them changes no state, and reported in their own column, never as covered.

Put new subjects in side specs over a small shared base rather than growing the main spec; give each item its properties, Bug configs, the rows it closes and the code change it must land before.

## The coverage matrix

One row per code input, return or effect. Rows that share one model action may be grouped; say that the counts are of rows.

| Column | Holds |
| --- | --- |
| Code name | the type or method, with `file:line` at the pinned revision |
| Kind | command, feedback, return, effect, or a named non-type row (a counter group, a shell step) |
| Modelled by | spec file, action or variable, and the action's line span |
| Configs | the configs in which the action fires |
| Fidelity | exact, renamed, abstracted, drifted, unmodelled, or `n/a` |
| Verified | who read it, at which code revision and which model revision; or `unverified` |
| Covered | yes, no, or out of scope |
| Why not | the condition of "covered" that fails; the DRIFT id for a drifted row |
| Notes | what an abstracted row drops; the name map of a renamed row |

```markdown
## Sources read

| Side | Revision | Read as |
| --- | --- | --- |
| Code, block fetch | `fa70339`, `internal/blockfetch/` | `git show` |
| Models | branch `integration` at `a9e6ab4` | worktree |

| Code name | Kind | Modelled by | Configs | Fidelity | Verified | Covered | Why not |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Begin (C:88) | command | Fetch.tla `Begin` 410-436 | Target, Small | exact | rk, fa70339 / a9e6ab4 | yes | |
| Restarted (C:140) | feedback | Expiry.tla `Restarted` 380-398 | Expiry | abstracted | unverified | no | action body not read |
| Install (C:171) | command | Fetch.tla `FkReset`, `FkInstall` | TargetFork | drifted | rk, fa70339 / a9e6ab4 | no | D104: two model steps, one code step |
| TimedOut (E:60) | effect | | | unmodelled | | out of scope | metric only; TestObservationKeepsView |
```

Rules:

- A "Sources read" table pins the revision of each side. Every `file:line` and line span is at those revisions.
- **Covered** means all of: modelled, with the action body read; exercised, the action firing in a config that passes (the trace exporter's action counts, or TLC's coverage output, above zero); teeth, a Bug or mutation config failing on each property that mentions it; and replay-checked where a corpus exists, the input being one the replay drives with a clean verdict or a ruling.
- **`unverified`** marks a row whose mapping was taken from a spec's README, header comment or action name. It is counted in its own column and never as covered. Verifying it is a task: record the span and guard, then decide the fidelity.
- A row that stands for no code item (a `None` return, a cross-reference to another row) is `n/a` and left out of every count.
- The summary table sits between generated-section markers and is written by the check script. A parent line is the sum of its indented lines; a summary whose top-level lines do not add up to the total is a bug in the summary.
- The matrix records configs, not verdicts, unless it says which run produced them. Say so at the top.
- Rows are judgement and are maintained by hand, in the same commit as the spec change that alters them. The summary is arithmetic and is never typed.

## Fidelity

| Fidelity | Counts as covered | Bar |
| --- | --- | --- |
| exact | yes | Guard, state change and refusal agree, read on both sides at the pinned revisions |
| renamed | yes | Same semantics under another name; the name map is in the row and in the code's README diagram |
| abstracted | only at the bar | The row lists what the model drops, and one holds: (a) a recorded argument, as a model-only DRIFT entry, that no checked property reads the dropped part; (b) another spec models the dropped part at exact or renamed, and the row names it; (c) the dropped part is pure, and a named table, property or fuzz test in the code covers it |
| drifted | never | The model describes older code or a different decision. Open until the model changes to the code or the code to the model, and the DRIFT entry names the config that shows it |
| unmodelled | no | No action or variable stands for it. The one exception is an observation-only effect ruled out of scope by a test |

- "Folds two code steps into one" meets the abstracted bar only if no other process can step between them in the code, one lock being held throughout. A fold across a lock release never counts.
- Planned code that does not exist yet cannot be exact: a row whose semantics match the design one for one is renamed, and is re-read when the code lands.
- Fidelity is per row, not per spec. A spec with three exact rows and forty abstracted ones is not "the model of" its package.

## Auditing a row

An audit reads both sides; it does not compare names.

1. Open the code at the pinned revision and the spec at the pinned model revision.
2. Record the action's line span and its guard in the row.
3. Compare, in order:
    - the **guard** against every condition under which the code refuses or does nothing;
    - the **state change** against every field the code writes;
    - the **refusal**: an input the code refuses changes nothing and emits nothing in the model too;
    - each **port outcome** the action consumes against each return of the real port, with the file and line of each. A result with a nil error that means "busy" or "no longer current" is not an error in the model either;
    - **what can step in between**: every lock release in the code path is an action boundary in the spec, and every wait in the code (before a grant, on a full queue) is a parked state, not an immediate answer;
    - **gates**: an action the model enables only while open, where the code refuses only new work and lets admitted work finish, has lost a window.
4. Decide the fidelity, and write what an abstracted row drops.
5. Record who verified it and against which two revisions.

A premise taken from a comment in the code, rather than from the code, is listed as unverified in the audit. For rows in the first three risk classes, the auditor is not the spec's author.

## The DRIFT log

One table, one id per difference, ids never reused.

| Field | Holds |
| --- | --- |
| Id | `D<n>`, unique; a duplicate id is a check failure |
| Area | the component and the behaviour |
| Code | what the code does, with revision, file and line |
| Model, or reference | what the model does; or what a reference implementation does, with its pinned source |
| Kind | `model-only choice` (deliberate and permanent), `drift` (open), or `code defect` (the code is wrong against the reference or the design) |
| Verdict | why, and for drift or a defect, which side changes and where it was fixed |
| Config | the config that shows the difference |

- A model-only choice carries the argument an abstracted row leans on: which part is dropped and why no checked property reads it.
- Drift is a debt with a config attached. Closing it changes one side and re-audits the rows that cite it.
- Matrix rows cite entries by id. A row marked drifted with no entry, or citing an entry that was superseded, is a finding of the next audit.
- A hazard gets a second id in the concurrency inventory (`DC<n>`): what interleaving goes wrong, its status, and the Bug config that reproduces it.

## The mechanical check

A script, run first by the repository's `check` target, needing no TLC:

- **Code side:** read from a checkout at the "Sources read" revision with `git show`, never from a working tree. The inputs and effects are enumerated from what the compiler already closes over: the members of each sealed union (types with the union's marker method) and the interface assertions of each command type.
- **Matrix side:** the first token of each row's code name, with the `(file:line)` part removed and grouped names split.
- **It fails on:** a code type with no row; a row naming a type that is gone; a summary that differs from the one computed from the rows; a section in which no code types were found at all (a moved path or renamed marker, not an empty package).
- **Allowlist:** rows that are not types (counter groups, shell steps, rows for planned code) are named in a small file, each leaving it when its code exists.
- **Skipped is not passed:** without the code checkout or the revision, the code side is reported as skipped, in those words.

```text
$ make check-matrix
ok   types BF1: 40 Go types match the rows (fa70339)
FAIL types BF3: Go type RetryDue has no matrix row (fa70339)
ok   summary matches the rows
```

The check keeps the matrix complete. It cannot keep it true: that is the audit.

## Re-auditing

- When the code revision in "Sources read" moves, list the files changed between the old and new revision and re-read every row that cites one. A change to a machine's package re-reads that machine's rows in full.
- When a spec action is edited, re-read every row that cites it, in the same commit.
- A new, renamed or removed input or effect type adds, renames or removes a row in the next model change, before the code that introduced it is integrated. A new row may start unmodelled; it may not be missing.
- At the close of each phase of a refactor, re-read every row against the phase's final revision.
- Unverified rows are worked off in two passes: a cheap one records each cited action's span and guard, a careful one decides the fidelity.
