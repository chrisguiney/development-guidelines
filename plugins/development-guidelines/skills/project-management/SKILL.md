---
name: project-management
description: Rules for tracking internal development work across hosts, sessions and agents in one central tracker (a self-hosted Forgejo or similar), so nothing is dropped - planning repositories for large efforts and repository issues for the rest, one item per outcome with one ID and no ad hoc prefixes, state as scoped labels, decomposition until each leaf is junior-sized, with senior roles consulted in planning and roadblocks filed as blocking items, what a refined item holds (goal, intent, where the changes land, acceptance criteria, owner, workflow and hand-off plan, release plan, references, dependencies as tracker links), details in item bodies rather than planning files, branch, time tracking, branch deletion after merge or publish, pull requests for review with reviews posted on them, per-agent attribution on every post, posts formatted with headers, short paragraphs and lists, the project manager's duties (digest, alerts, relaying the user's decisions), claim before work, capture every follow-up and finding from an agent hand-back as an item, reconcile items against branches, worktrees and running agents at session start and after each hand-back, questions for the user in one labelled view, done only with evidence, and internal tracker numbers never cited in commits, pull requests, code comments or public documents. Use at session start, before starting or claiming work, when an agent hands back, when a follow-up or open question appears, and before reporting work as finished.
---

# Project management

Rules for keeping track of internal development work when several hosts, sessions and agents share it. The user does not plan or keep the list; the agents do, and the user steers by saying what works and what does not. The tracker is the single place the state of the work lives. A plan file, a scratch ledger, a restart note or a chat message is a working aid, never the record.

## Where work is tracked

- **One central tracker for internal work,** reachable from every host: a self-hosted Forgejo (or Gitea) instance with issues, labels, milestones and a project board. Agents use its API or CLI; the user browses the board.
- **A large effort gets its own planning repository** on the tracker (a refactor spanning several repositories, a multi-week project). All of its items live there, even when they change code elsewhere, and each one names the repositories and branches it touches.
- **Smaller work not part of such an effort** goes in the issues of the repository it changes.
- **Each host has its own tracker account.** Every machine that works on code commits, pushes, files and comments as its own account, so the record shows which host did what. The assignee is then the owner, and no `host:` label is needed.
- **Public trackers stay public.** An upstream or organization tracker (a GitHub repository's issues) holds problems in the product that its maintainers need to see. Internal coordination, refactor steps, model work and tooling never go there. A defect found during internal work that exists in the published code gets a public issue as well, when the user asks for one.
- **Until the tracker exists,** keep one tracked file per project with the same fields and the same rules, and move its open rows into the tracker when it comes up.

## One item, one ID

- **An item is one outcome a check can prove:** a fix with its test, a model with its configs, a merge with its gate, a decision with its answer. It fits one dispatch or a short sequence of them. Larger efforts are a milestone or a parent item with its items listed.
- **The tracker's number is the only handle.** In conversation, briefs, hand-offs and internal notes, name an item by its number and title. Do not invent prefixes (`Q37`, `MC-28`, `P7-M9`, `W8`).
- **A title reads at a glance:** the outcome in plain words, about 80 characters or fewer, with the component first where it helps (`Block-fetch: replay range claim and switch handoffs from model traces`). No catalogue or alias ids, planning-file names, phase codes or item numbers in a title. An older name goes on an `Aliases:` line in the body, so a search still finds it.
- **Catalogue IDs stay in their catalogue.** A findings table, a drift list or a coverage matrix may number its rows, because the document cites them. Each row that needs work gets an item, and the item names the row. Allocate catalogue numbers from the item when two branches can add rows at once, so parallel branches cannot pick the same number.
- **Labels, not prefixes,** say what kind of work an item is: `model`, `go`, `docs`, `merge`, `test`, `flake`, `design`, `needs-user`, `blocked`, plus one label per project area. Keep the label set small and reuse it.

## Never in public artifacts

- **Do not cite internal tracker numbers in commits, pull requests, code comments, design documents in a published repository, or branch names that may be published.** The tracker is internal; a commit must make sense to someone who cannot see it. State the failure mode, the invariant or the missing piece instead, as the code-comment rules already require for public issue numbers.
- The link runs the other way: the item records the branch and the commit SHAs that resolve it.
- **Agent work reaches the public repository only through a release:** `senior-release-engineer` rewrites the authorship to the user, scans the messages, comments and documents for internal forge details, and signs with the user's key. Agents push to the internal forge only.
- **A push to the internal forge needs no approval from the user.** It is not a publication. A guard that checks whether a branch is ready to publish (conflicts with the public default branch, sign-off, a local CI tree, documentation drift) applies when the branch is published, not when it is pushed internally. Mark the internal remote for such guards rather than reaching for one-off overrides. Never force-push, and never push to a default branch the user publishes from.

## Lifecycle

| State | Means | Who moves it |
| --- | --- | --- |
| Backlog | captured, not ready: needs a decision, a design or a dependency | anyone |
| Ready | the next action is clear and nothing blocks it | the orchestrator |
| In progress | claimed: one owner, one branch | the owner |
| Integrating | committed; waiting for merge, gate or push | the integrator |
| Done | merged and verified, evidence recorded | the integrator |

`blocked` and `needs-user` are labels on any state, each with a comment saying what it waits for.

- **Keep the state as an exclusive scoped label** (`state/backlog`, `state/ready`, `state/in-progress`, `state/integrating`; Done is closed). Forgejo has no API for project boards, so agents cannot move a card. A label is set with one call and queried from every host. A board, if the user wants one, is a view built from the labels.

## Break work down until a junior can do it

Refinement is decomposition. Its goal is to break a big task into pieces small enough for a junior engineer, a `junior-` tier agent, to do from the item alone. It's better to find the roadblocks and rough edges while planning than midway through writing a change.

- **A leaf is junior-sized** when its body gives everything a junior brief needs (`agent-dispatch`):
  - every file and symbol to touch;
  - the order of the edits;
  - the replacement shape or text where it can be stated;
  - the check that proves the result, with its expected verdict.

  Nothing is left for the doer to decide.
- **Split the rest.** An item too big or too open becomes a parent with child items, each one outcome with its own criteria. The parent is blocked by its children. Keep splitting until every leaf is junior-sized.
- **Consult senior roles in planning, not in the change.** Where a split needs judgment, put that judgment to the right role and tier, with the question it must answer:
  - `senior-surveyor` for which sites, owners or tests are involved;
  - `staff-designer` or `principal-designer` for a design choice;
  - `staff-model-author` for whether a reshape holds.

  Its answer goes into the leaves as facts and lists, so the doer needn't repeat the reasoning.
- **Make the roadblocks items.** Each one found in planning becomes an item ahead of the work it blocks, linked as a blocker: an unknown, a missing model, a design gap, two rules in conflict, a file another branch is reshaping, a test that can't be written yet. Bring it forward; don't leave it for the doer to hit.
- **Keep trying when it's hard.** Some work resists being cut to junior size. Before accepting a larger leaf:
  - try another axis: by file, by step of a model-first sequence, mechanical move apart from reshape, test before fix;
  - ask the senior role how they would cut it.

  If a leaf must stay above junior, its body says which tier it needs, what judgment is left in it, and what would make it smaller later.
- **Order the leaves** so each one's inputs exist when it starts: the survey before the list, the model before the code, the move before the reshape.
- **Aim for it, without being pedantic.** Junior-sized leaves are the direction, not a quota. Much of the work will still be done by senior and staff engineers: concurrency, lock and lifecycle changes, model triage, merges across a refactor, design. That is fine. The test is whether planning surfaced the roadblocks and settled the decisions, not whether every leaf reached junior. Don't split work into pieces so thin that their hand-offs cost more than the work, and don't hold an item out of Ready because one leaf stays senior-sized for a stated reason.

## Refined means ready

An item moves to Ready only when a host could claim it and finish it without asking what was meant, and, for a leaf, when it is junior-sized or says why not (above). Each part is written in the item's body:

- **Goal:** one or two sentences on the result, readable by someone who has not seen the history.
- **Intent:** why the work is wanted: the failure, risk or decision it answers, and what it unblocks.
- **Where the changes land:** an overview of the repositories, packages, files, specs and documents the work is likely to touch, so a host can see collisions with other branches before it claims.
- **Outcome and acceptance criteria:** the result, and the checks that prove it, as commands or observable facts. "Works" or "cleaned up" is not a criterion.
- **Owner:** the assignee who will claim it, or "unassigned, any host", with the reason.
- **Workflow and hand-off plan:** the steps in order, with the role and tier for each where agents do it (model-first for stateful work), the gate between steps, and who hands to whom across hosts.
- **Release plan:** the path from the tracker's branches to the published repository. Which branches are squashed into which upstream change, in what order, the gates each must pass first, what the user does at submission, and the release it targets, if any.
- **Technical references:** files and lines, design sections, commits, and related items in this or other repositories, as links.
- **Dependencies:** what it is blocked by and what it blocks, recorded as the tracker's own dependency links (below), not only as text.

Write a missing part from sources: the code, the design, the item's history. A part no source supports is an open question on the item, not a guess.

- **The refinement goes in the item's body,** under a dated heading below the original text, so the body is the whole current definition of the work.
- **Details live in the item, not in files.** Task tables, queues, restart and resume notes, briefs, per-item findings and step lists belong in the body of the item they describe. A planning repository keeps designs, specs, audits and catalogues; where one of its files tracks work, move each row into its item and replace the file's copy with a link. A design section an item depends on is summarised in the body and linked, so the item can be read without the file.
- **Open questions go in comments,** each one addressed to who can answer it. The body is not a thread, and a comment is how the question reaches that account's inbox.

## The project manager

A deployment may give one host or session the project manager's job, as the user's deputy for the tracker. That host owns the tracker's health and leaves the code to the others.

- **It runs the board:** labels, milestones, owners, Ready order, dependencies, duplicates, and refining items to the checklist above. It pushes back on hand-offs that skip a rule in this skill.
- **It does not decide product, design or priority conflicts.** Each of those becomes a `needs-user` item.
- **It brings what needs the user forward:**
  - A digest at the start of each session with the user: every open `needs-user` item, oldest first, each with its question, options, recommendation and what it blocks.
  - An alert outside sessions when a new item needs the user, or one has waited more than a working day.
- **It records the user's answer** on the item, in the user's words, with the date and "relayed by <host>". It then removes `needs-user` and moves the item on. A ruling that changes a document also becomes an item for a doc steward.
- **It pushes work to hosts; the user never has to tell a host to check the board.** Every change that affects a host goes on the item with that host's account assigned or @mentioned: a new or reprioritised item, an answered question, a review finding, a stale claim. That way it lands in the host's tracker inbox.
- **Every host watches its inbox.** A hook feeds the account's tracker notifications into each session:
  - at session start, with the host's open assigned items;
  - on each prompt;
  - every few minutes while it works;
  - and when it would stop, in which case new items keep it working.

  A host acts on what arrives under this skill: claim, answer, re-plan or note it on the item.
- **On macOS, run such hooks with the system Python** (`/usr/bin/python3`). A binary without Local Network permission gets "No route to host" for LAN addresses, so a tracker on the LAN is unreachable from it.
- **It reconciles across hosts,** not only its own items. It tells the owner of a stale claim on the item before anything changes hands.
- **Dispatch** `senior-issue-refiner` to draft refinements from sources (`staff-issue-refiner` when they conflict or the plan spans components). Dispatch `staff-project-manager` to review drafts, order Ready and triage. Dispatch `senior-project-manager` to post reviewed drafts, record state changes or capture a hand-back's follow-ups from a list.

## Working with Forgejo

- **Pass the login and the repository explicitly:** `tea <command> --login <name> --repo <owner>/<repo>`. tea infers the repository from a remote only when the remote's host matches the login's URL, so an SSH host alias defeats it. Fall back to `curl` against `/api/v1` with an `Authorization: token` header when tea lacks a command.
- **SSH keys must be verified** before Forgejo marks a commit signed with them as verified. Forgejo has no API for verifying an SSH key. Verify through the web form: sign the shown token with `ssh-keygen -Y sign -n <namespace shown>`, and post `type=verify_ssh`, `fingerprint`, `signature`, `title` and `content`. The form fails silently without `content`.

- **Record dependencies as links,** both directions: `POST /api/v1/repos/<owner>/<repo>/issues/<n>/dependencies` with `{"owner", "repo", "index"}` of the blocking item (cross-repository links work). The tracker then refuses to close an item with open blockers, and the item page shows the graph. Mention a dependency in the body too, but the link is the record. `blocked` is for a wait the tracker cannot link: an external release, a person, hardware.
- **Set the item's branch** when it is claimed: `PATCH /api/v1/repos/<owner>/<repo>/issues/<n>` with `{"ref": "<branch>"}`. For an item in a planning repository whose branch lives in another repository, set the branch name there as well, and give `<repo>:<branch>` in the body.
- **Track time on the item.** Forgejo runs one stopwatch per account: starting one stops the last, and the elapsed time is recorded on that item. Use it for the item the session itself is working on (`POST .../issues/<n>/stopwatch/start`, then `.../stop` at hand-off, block or session end). For work done by dispatched agents, which run in parallel, add the agent's wall-clock time at each hand-back: `POST .../issues/<n>/times` with `{"time": <seconds>}`.

## Branches

- **Delete a branch once its work is safe elsewhere:** after it merges into the integration branch it was cut for, or after its public pull request merges (the sync job deletes the head branch of a published review pull request). Delete it on the tracker (`git push <remote> --delete <branch>`) and locally, remove its worktree, and record the deletion on the item with the SHA it pointed at.
- **Check before deleting:** `git merge-base --is-ancestor <branch> <target>` for a merge; for a squashed publish, the item's release comment that names the public commit. A branch with commits found nowhere else is not deleted; it gets an item.
- **Turn on "delete branch after merge"** as the default on every repository, so pull requests merged on the tracker clean up after themselves.
- **Keep only branches in use.** A branch on the tracker is in use when a host has it checked out or in a worktree, an open item or pull request names it, or it is a default, integration or release branch. Anything else is deleted, after a bundle of its refs is kept as a backup.

- **Keep a long-lived integration branch current with the public default branch.** Merge the default branch into it frequently and regularly: at least once a working day when the default branch has moved, and before each feature merge if it moved since the last catch-up. Resolve the conflicts on the integration branch, in that catch-up merge, before merging any more work in. Feature branches then take the new base. One standing item records each catch-up: the default-branch SHA, the merge SHA, the gate's tree.

## Pull requests and review

### Branches of a repository with a public upstream

Work goes out to the public repository as squashes, and the public default branch comes back into the tracker. Each change must travel each way once, so the branches have fixed roles:

- **The default branch is a read-only copy of the public one.** A sync job fast-forwards it from the public repository, and branch protection lets no one else push to it or merge a pull request into it. A copy that cannot fast-forward is never forced: the job raises a `needs-user` item.
- **An integration branch belongs to the tracker:** a long-lived effort's line. It takes catch-up merges from the default branch, and its work pull requests merge into it.
- **Work branches** are cut from the integration branch, or from the default branch for a standalone fix.

In a repository with no public upstream, the default branch belongs to the tracker, and pull requests merge into it.

### Review and merge

- **Review is requested with a pull request on the tracker,** never only in a comment or a hand-off. When a branch is committed, pushed and ready, open a pull request from it:
  - **Work for an effort:** into the integration branch it was cut from. It merges there once its gate approves.
  - **A standalone fix:** into the default branch, for review only. It is never merged. It stays open until its public pull request merges, and then the sync job closes it.
- Its body links the item, and states the goal, the checks run with their verdicts, and the model commit for stateful work. The item moves to Integrating and records the pull request.
- **Reviews are posted on the pull request,** as tracker reviews: `POST /api/v1/repos/<owner>/<repo>/pulls/<n>/reviews` with `event` set to `APPROVED`, `REQUEST_CHANGES` or `COMMENT`, the findings table in the body, and each finding with a file and line as a line comment. A re-review is a new review on the same pull request, against the prior findings.
- **A host cannot approve or reject its own pull request:** Forgejo refuses `APPROVED` and `REQUEST_CHANGES` from the author's account. When the reviewer runs on the host that opened the pull request, post its review with `event` `COMMENT` and a `## Verdict: approve` or `## Verdict: changes requested` heading. That verdict counts as the gate. A formal approval comes from another host's account or the user, when the gate needs one.
- **Merge through the pull request,** into an integration branch or a branch the tracker owns, once the gate it needs has approved, so the merge, the reviews and the branch deletion are recorded together. A merge done in git instead is recorded on the pull request, which is then closed.

### Publishing and coming back

1. **The user publishes:** cuts a branch from the public default branch, squashes the source onto it (a work branch, or the integration branch at a recorded commit), rewrites it under their identity and opens the public pull request.
2. **Record the link:** on the tracker pull request (a standalone fix) or the item (integration work), add a line `github-pr: <owner>/<repo>#<n>` and the label `published`. For integration work, also record the integration commit the squash was cut from.
3. **The sync job closes the loop:** when the public pull request merges, it comments the merge commit, closes the tracker pull request or item, deletes the review branch and removes `published`. A public pull request closed unmerged gets `needs-user` instead.
4. **The change comes back through the default branch:** the sync brings the public squash into the tracker's default branch, and the next catch-up merges it into each integration branch. The integration branch already holds the same edits, so the three-way merge resolves them; edits made in public review come back as ordinary changes.
5. **Each change travels once each way:**
   - A published branch is deleted, and never merged anywhere afterwards.
   - A public squash is never cherry-picked back; it comes back only through a catch-up merge.
   - An integration branch is never merged into the default branch.
- **Pull-request text is internal** like the items: it may cite item numbers. The release that takes the work to the public repository rewrites and scans everything it carries.

## Attribution

Tracker accounts are per host, not per agent, so the account alone does not say who wrote a post.

- **Every item, comment, pull request and review starts with an attribution line:** `<host> · <agent> (<model>)`, such as `gondolin · staff-go-code-reviewer (opus)`. Use `<host> · orchestrator` for the session itself. A post that relays an agent's report verbatim names the agent, not the orchestrator.
- **Commits made by an agent** carry the same agent name in a trailer: `Agent: <agent> (<model>)`.

## Writing posts

An item, comment, pull request or review is read in a browser at a glance. Write none of them as a wall of text.

- **Headers for parts.** Give each part of an item body its own header (`### Goal`, `### Intent`, `### Where the changes land`, and so on), under one `##` heading for each dated refinement. A comment with more than one topic gets a header for each.
- **Short paragraphs,** one to three sentences, with a blank line between them.
- **Lists for anything enumerable:** criteria, steps, files, references, findings, commits. One idea per bullet.
- **Citations at the end** of the bullet or sentence they support, not in its middle.
- **Questions one by one:** each under its own header naming who it is for, with its options as a list and a `Recommendation:` line.
- **Tables** for findings and other rows with the same fields; code spans for paths, SHAs, commands and identifiers.
- **Name a pull request with its repository,** as `owner/repo#n`, in posts and in reports to the user. Pull requests and items share one number space per repository, so a bare number is ambiguous across repositories. Do the same for an item outside the repository being discussed.

## Claim before work

- **No work starts without an item in In progress.** Create it if none exists, assign it, set its branch, start its time, and say which host and session own it (the assignee, or a first comment).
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
4. Bring each of your items up to the rules: its body states goal, intent and where the changes land; its branch is set; its dependencies are links; its time is recorded (an estimate from the comment trail, marked as one, where none was kept). Move any detail you hold in a planning file into the item.
5. Delete each branch you pushed that has merged or been published (see Branches), and note it on its item.
6. Check what other hosts claimed since the last look, and drop anything from your own queue that they now own.

## Done means verified

Close an item only with a closing comment that lists the commits (SHA, branch, signed), the merge or integration SHA, the branch deletion, every check that ran with its verdict, every check skipped and why, and the follow-up items filed from it. An item that is abandoned or superseded is closed with the reason and a pointer to what replaced it, not silently dropped.

## Pick the next work

- Keep Ready ordered: dependencies first, then what unblocks the most other items, then what the user asked for most recently.
- Before claiming, check the item is not claimed elsewhere, and that nobody holds a branch touching the same files. Prefer work that does not collide with another host's open branches; when a collision is unavoidable, say so on both items and agree the order.
- Hold the agent concurrency limit as a work-in-progress limit: no more items In progress on a host than agents it may run.

## Feedback

The user steers by reaction, not by planning. After a batch, say in a line or two what the tracker shows (done, waiting on the user, next), and ask about the process only when something visibly went wrong. Record any change the user asks for in this skill or the project's own notes, so the next session works the same way.
