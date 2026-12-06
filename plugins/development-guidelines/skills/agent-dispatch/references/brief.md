# The brief

The template for the "The brief" rules in [SKILL.md](../SKILL.md#the-brief). Fill every section; write `none` where a section is empty, so the agent knows it was considered. Text in angle brackets is replaced.

## Template

```text
## Goal
<One outcome. One sentence on how you will know it is done.>

## Where
- Repository: <absolute path>
- Worktree:   <absolute path>, created for this task; work nowhere else
- Branch:     <name>
- Base SHA:   <sha>; confirm it before the first edit
- Files in scope: <list, or the rule that bounds them>

## Established facts: verify, don't trust
Each is an observation with its source. Check the ones you rely on against
the code at head, and report any that is wrong.
- <fact> (<who or what observed it>, <command or file:line>, at <sha>)
- Already validated, do not re-run: <check> at <sha>
- Asserted but never read: <claim>

## Checks to run
Run exactly these. Report command, exit status and verdict for each.
- <command>            expect <verdict>, bound <duration>
- Fail-before: <how to revert the fix in place>, expect <test> to fail

## Hard rules
- No test-only hacks: no reflection, no unsafe, no backdoor into unexported state.
- No weakening or deleting tests, no dropped parallelism, no sleeps to synchronise.
- Commits: <signing flags>, <message form>, subject at most <n> characters.
  Never commit unsigned; if signing fails, leave the work staged and report.
- No push and no publication of any kind<, except ...>.
- No sleeping or polling: background the job and act on its completion notice.
- Nothing outside the files in scope.
- <each rule a guard or hook enforces here: forbidden paths, words, commands>
- <resource limits: heap, workers, concurrent runs, ports>

## Escalation
Stop and return `blocked` when <the triggers for this task>. Name the decision
needed. Do not improvise.

## Report
Your hand-off list, and also:
- <anything this task needs back>

## Scratch
<absolute path>; make one subdirectory of your own under it and delete only
that when you finish.
```

## Notes on filling it

- **Goal.** One outcome. Two outcomes are two dispatches.
- **Facts.** Give the observation and where it came from, not the conclusion drawn from it. An agent handed a hypothesis tends to return it confirmed.
- **Checks.** Commands, not descriptions: "run the tests" is answered with whichever tests are fastest. Give each a time bound, so a hang is a result and not a wait.
- **Hard rules.** Repeat the rules the agent file carries. Add the local ones the agent cannot know: the signing setup, the commit form, what the guards deny.
- **Escalation.** The agent file has the general triggers. Add the ones this task makes likely: "if the fix needs the lock in `<file>`, stop".
- **Report.** Short by construction: a disposition, SHAs, a ledger, skips, assumptions. Ask for anything more by name, and never for logs.

## By tier

| Tier | The brief must also carry |
| --- | --- |
| `junior-` | the complete list: every file, symbol, location and replacement, in order, and the one check that proves each item. No "and similar". |
| `senior-` | the target stated in full, the files in scope, and each concurrency or contract question already settled, with the answer. |
| `staff-` | the design or model commit it works from, the invariants at stake, and what the design deliberately leaves open. |
| `principal-` | the question to rule on, the sources to read first-hand, what the user has already decided, and what a lower tier has already verified. |

## Re-dispatch

A re-dispatch after `blocked` or a rejection is a new brief, not a pointer to the old one:

- the original goal and place, unchanged;
- the prior agent's ledger, as established facts with their provenance;
- the findings table or the blocking reason, verbatim;
- the commits already made and whether they stand;
- what not to redo.

A re-review brief also carries the commit range since the reviewed head. If that range holds no new commits beyond a merge of the base, say so: it is a merge audit, not a re-review.
