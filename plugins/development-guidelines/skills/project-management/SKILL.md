---
name: project-management
description: Rules for tracking internal development work across hosts, sessions and agents in one central tracker (a self-hosted Forgejo or similar), so nothing is dropped - one item per outcome with one ID and no ad hoc prefixes, claim before work, capture every follow-up and finding from an agent hand-back as an item, reconcile items against branches, worktrees and running agents at session start and after each hand-back, questions for the user in one labelled view, done only with evidence, and internal tracker numbers never cited in commits, pull requests, code comments or public documents. Use at session start, before starting or claiming work, when an agent hands back, when a follow-up or open question appears, and before reporting work as finished.
---

# Project management

Rules for keeping track of internal development work when several hosts, sessions and agents share it. The user does not plan or keep the list; the agents do, and the user steers by saying what works and what does not. The tracker is the single place the state of the work lives. A plan file, a scratch ledger, a restart note or a chat message is a working aid, never the record.

## Where work is tracked

- **One central tracker for internal work,** reachable from every host: a self-hosted Forgejo (or Gitea) instance with issues, labels, milestones and a project board. Agents use its API or CLI; the user browses the board.
- **Public trackers stay public.** An upstream or organization tracker (a GitHub repository's issues) holds problems in the product that its maintainers need to see. Internal coordination, refactor steps, model work and tooling never go there. A defect found during internal work that exists in the published code gets a public issue as well, when the user asks for one.
- **Until the tracker exists,** keep one tracked file per project with the same fields and the same rules, and move its open rows into the tracker when it comes up.

## One item, one ID

- **An item is one outcome a check can prove:** a fix with its test, a model with its configs, a merge with its gate, a decision with its answer. It fits one dispatch or a short sequence of them. Larger efforts are a milestone or a parent item with its items listed.
- **The tracker's number is the only handle.** In conversation, briefs, hand-offs and internal notes, name an item by its number and title. Do not invent prefixes (`Q37`, `MC-28`, `P7-M9`, `W8`). Where an older name exists, put it in the title once as an alias, then use the number.
- **Catalogue IDs stay in their catalogue.** A findings table, a drift list or a coverage matrix may number its rows, because the document cites them. Each row that needs work gets an item, and the item names the row. Allocate catalogue numbers from the item when two branches can add rows at once, so parallel branches cannot pick the same number.
- **Labels, not prefixes,** say what kind of work an item is: `model`, `go`, `docs`, `merge`, `test`, `flake`, `design`, `needs-user`, `blocked`, plus one label per project area. Keep the label set small and reuse it.

## Never in public artifacts

- **Do not cite internal tracker numbers in commits, pull requests, code comments, design documents in a published repository, or branch names that may be published.** The tracker is internal; a commit must make sense to someone who cannot see it. State the failure mode, the invariant or the missing piece instead, as the code-comment rules already require for public issue numbers.
- The link runs the other way: the item records the branch and the commit SHAs that resolve it.
- **Agent work reaches the public repository only through a release:** `senior-release-engineer` rewrites the authorship to the user, scans the messages, comments and documents for internal forge details, and signs with the user's key. Agents push to the internal forge only.

## Lifecycle

| State | Means | Who moves it |
| --- | --- | --- |
| Backlog | captured, not ready: needs a decision, a design or a dependency | anyone |
| Ready | the next action is clear and nothing blocks it | the orchestrator |
| In progress | claimed: one owner, one branch | the owner |
| Integrating | committed; waiting for merge, gate or push | the integrator |
| Done | merged and verified, evidence recorded | the integrator |

`blocked` and `needs-user` are labels on any state, each with a comment saying what it waits for.

## Claim before work

- **No work starts without an item in In progress.** Create it if none exists, assign it, and say which host and session own it (assignee plus a `host:<name>` label, or a first comment).
- **One owner, one branch per item.** Another host or agent does not touch a claimed item's branch; it comments on the item instead.
- **Record each state change on the item** as it happens, in one line: dispatched (role, tier, worktree, base SHA), committed (SHA), merged (SHA), gate (command, verdict), blocked (on what). That comment trail is the hand-off between hosts and the restart point after a crash, so no separate restart file is needed for the work itself.
- **A claim goes stale** when its owner has not commented for a working day and no agent or branch shows progress. Ask the owner (another session on the same machine, or the user) before taking it over, and say so on the item.

## Capture everything

Work is dropped in the gap between an agent's report and the next decision. Close that gap every time:

- **Every follow-up, finding, open question and skipped check in an agent's hand-back becomes an item or a comment on one,** before the orchestrator moves on. "Left alone", "a separate ticket", "worth a follow-up", "not run" and "open question" in a report are triggers.
- **Every decision the user makes is recorded on the item it decides,** in their words, with the date. A design document still gets the ruling, but the item is where it is found.
- **Every question for the user is an item or a comment labelled `needs-user`,** with the options and a recommendation, so the user has one view of everything waiting on them. Asking in chat as well is fine; the item is the record.
- A note that only lives in chat, a scratch file or a restart document is lost by the next session. Write it to the tracker first.

## Reconcile

At session start, after each agent hand-back, and before reporting a batch finished:

1. List the items In progress or Integrating that this host owns.
2. Compare them with the live state: branches and their heads, worktrees, running agents and background jobs, unpushed commits.
3. Fix each mismatch on the tracker: a branch or worktree with no item gets one; an item with no live work is resumed, re-dispatched or marked `blocked` with the reason; an item whose work merged is moved on.
4. Check what other hosts claimed since the last look, and drop anything from your own queue that they now own.

## Done means verified

Close an item only with a closing comment that lists the commits (SHA, branch, signed), the merge or integration SHA, every check that ran with its verdict, every check skipped and why, and the follow-up items filed from it. An item that is abandoned or superseded is closed with the reason and a pointer to what replaced it, not silently dropped.

## Pick the next work

- Keep Ready ordered: dependencies first, then what unblocks the most other items, then what the user asked for most recently.
- Before claiming, check the item is not claimed elsewhere, and that nobody holds a branch touching the same files. Prefer work that does not collide with another host's open branches; when a collision is unavoidable, say so on both items and agree the order.
- Hold the agent concurrency limit as a work-in-progress limit: no more items In progress on a host than agents it may run.

## Feedback

The user steers by reaction, not by planning. After a batch, say in a line or two what the tracker shows (done, waiting on the user, next), and ask about the process only when something visibly went wrong. Record any change the user asks for in this skill or the project's own notes, so the next session works the same way.
