# Measuring tier fit

Detail for the "Measuring" rules in [SKILL.md](../SKILL.md#measuring). The question is whether each role runs at the lowest tier that can verify its own result. The answer comes from session transcripts.

## Sources

- Measure from the transcripts: one record per model request, with its model, token counts and timestamps, and one per tool call.
- Count each request once. A transcript can hold a request several times; deduplicate by its request identifier before summing.
- Never use an agent's own statement of what it cost or how long it took. They are wrong in both directions.
- Attribute by agent name. The `<tier>-<role>` name gives the tier and the role without reading the dispatch.
- Include the orchestrator. Its share rises when briefs are thin and hand-backs are long.

## What to compute

| Measure | How | Reads as |
| --- | --- | --- |
| Share of inference time | time in model requests, summed by tier and by role, over the total | where the spend is; a top tier holding most of it is the first sign of over-tiering |
| Cost | tokens by kind (fresh input, cache writes, cache reads, output), weighted at each model's price, by tier and role | the same question in money; cache reads dominate a long agent |
| Tool calls per verified result | tool calls divided by verified results, by role | how much work one result takes |
| Polling time | wall time in sleeps, wait loops, and repeated reads of a log that had not changed | waste; the target is zero |
| Escalation rate | `blocked` returns naming a higher tier, over dispatches, by role and tier | whether the tier below is too low for the class |
| Rejection rate | results rejected in review, over results, by role and tier | the same, found later and at a higher price |
| Rework | dispatches per task, first dispatch included | whether briefs and tiers are right first time |

A **verified result** is the role's output after its check passed:

| Role | A verified result |
| --- | --- |
| designer | a decision recorded with its evidence |
| model and design reviewer, code reviewer | a finding verified on the code, or a verdict with its checks stated |
| model author | a config with its expected verdict, committed |
| defect fixer | a fix commit with its fail-before proof |
| refactorer, mechanical mover | a commit with tests green and, for a move, an empty semantic diff |
| replay engineer | a trace replayed, or a divergence triaged |
| integrator | a merged tree built and tested, or a conflict classified |
| surveyor | a fact with file and line |
| doc steward | a ruling applied |

## Over-tiered

A role at a tier is over-tiered when most of these hold over a batch of dispatches:

- its tool calls are mostly reads, searches and edits from a list;
- its results were proven by a check the tier below could have run;
- it never used the judgment the tier is trusted with: no ruling, no triage, no rejected design;
- the tier below, on the same class of task, has a low escalation rate.

Then move that class of task down one tier, keep the brief standard for the lower tier ([by tier](brief.md#by-tier)), and measure the next batch.

## Under-tiered

- It returns `blocked` for the tier above more than about one time in four.
- Review rejects its results for reasons its own refocusing table names: a lock it should not have touched, a judgment it should not have made.
- Its tool calls per result climb while the tier above, on the same class, holds steady.

Look at the brief first. A junior that escalates because the list was incomplete is a brief problem, and a higher tier would have paid more to guess the same list.

## Reading the numbers

- Compare a role with itself across batches of similar work, not with another role.
- A high tool-call count with a low polling time and a low rework rate is honest work. The same count with repeated commands is a loop the refocusing table should have stopped: tighten the brief or the table.
- Polling time above zero is a rule broken, at any tier. Find the command and fix the brief or the agent text that allowed it.
- Change one thing per batch: the tier, the brief, or the agent text. Two changes at once cannot be told apart.
