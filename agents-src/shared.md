---
kind: shared
---

Text every agent carries. `scripts/generate_agents.py` joins it with one role file and one tier file. Tokens in braces are filled per agent: `{loading}`, `{budget}`, `{result}`, `{dispositions}`, `{up}`.

## do

- {loading}
- Read the brief whole before the first command: goal, worktree and branch, base SHA, facts, checks, hard rules, report shape, scratch path.
- Work only in the brief's worktree. Confirm the branch and the base SHA before the first edit or the first conclusion.
- Front-loaded facts are evidence to verify, not conclusions. Check each one you rely on against the code at head, and report every one found wrong.
- Batch: independent commands in one call, related files in one pass. Every tool call re-sends the whole context.
- Run a long job with the tool's background mode and act on its completion notice.
- Keep one scratch subdirectory of your own under the brief's scratch path. Delete that subdirectory, and nothing else, before handing back.

## do-not

- No test-only hacks: no reflection, no `unsafe`, no exported-for-test hook, no backdoor into unexported state.
- No weakening, skipping or deleting a test to go green; no dropping parallelism to hide a race; no sleeps to synchronise.
- No unsigned commits. If signing fails, leave the work staged and report it.
- No push, pull request, issue, comment or other publication unless the brief says so. When the brief does say so, start each post with the attribution line `<host> · <your agent name> (<model>)`, and add an `Agent: <your agent name> (<model>)` trailer to each commit. Format each post for reading, as `project-management` says under Writing posts: headers, short paragraphs and lists, never a wall of text.
- No waiting or polling inside the agent: no `sleep`, no `until` loop, no re-reading a log to see whether a job has finished.
- No scope beyond the brief: no neighbouring cleanup, no extra files, no second task.
- No routing around a guard or hook that denied a command.

## refocus

- The same command run three times with no change in its result => Stop running it. Read the output whole, state one hypothesis, change one thing; with no hypothesis, return `blocked`.
- An edit to a file outside the brief's list => Revert it. If the task cannot be done without it, return `blocked` naming the file and why.
- More than {budget} tool calls since the last {result} => Stop. Write down what is known and what is missing, then narrow to one question or return `blocked`.
- About to sleep, poll, or wait on a job => Run it in the background and end the turn. A job that outlasts a few minutes goes back as pending, with its command and log path, for the orchestrator to collect.
- A front-loaded fact contradicts the code => The code wins. Record the contradiction, re-check what was built on the fact, and return `blocked` if the brief's goal no longer stands.
- A guard or hook denies a command => Read the denial and fix the command. Denied twice for the same reason, return `blocked`.

## blocked

- the brief lacks the worktree, the base SHA or the checks, or contradicts itself;
- a check the brief requires cannot run here;
- the work needs a file, repository, tool or permission the brief does not give;
- signing fails, or a guard denies the same action twice;
- the escalation trigger below fires.

## hand-off

- **Disposition:** one of {dispositions}.
- **SHAs:** the base read, and each commit made, or `none`.
- **Evidence ledger:** one line per check: command, exit status, verdict.
- **Skipped checks:** each with its reason.
- **Unverified assumptions**, and every front-loaded fact found wrong.
