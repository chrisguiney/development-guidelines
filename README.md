# development-guidelines

A Claude Code plugin with coding guidelines that Claude loads when writing, refactoring or reviewing code, and tiered role subagents for the work the guidelines describe.

| Skill | Loads when | Holds |
| --- | --- | --- |
| `core-guidelines` | any code work | language-neutral rules and the review checklist; refactor steps, model-driven development (the loop, the gate before code, contracts both ways, keeping model and code in sync), the design-pattern catalogue, concurrency detail and the nomenclature in `references/` |
| `go-guidelines` | Go code | Go rules, including lifecycle forms, effect unions, injected clocks and Prometheus metrics; Do and Don't examples in topic files under `references/examples/`, indexed by `references/examples.md` |
| `sql-guidelines` | code that talks to a relational database, in any language | parameters, static query text, bounded reads, transactions, migrations, indexes, NULL, result sets, dialects, generated query code; examples in `references/examples.md` |
| `shell-guidelines` | shell commands run by an agent, and shell scripts | one command per call, quoting, zsh versus bash, exit status, background runs, macOS versus GNU tools, file edits, git and gh, guards, scratch cleanup, agent commands versus scripts; examples in `references/examples.md` |
| `tla-guidelines` | TLA+ specs and TLC configs | modelling real code (goroutines, channels, locks), the model-first workflow, trace export and corpus replay, TLC performance and safe runs; examples in `references/examples.md`; coverage matrix and fidelity, reductions, trace corpus and violation triage in `references/` |
| `agent-dispatch` | dispatching subagents | choosing role and tier, escalation triggers, cost rules, orchestrator duties, model-first sequencing; the brief template and tier-fit measures in `references/` |
| `project-management` | session start, claiming work, agent hand-backs, reporting work finished | one central tracker for internal work, planning repositories for large efforts, one ID per item and no ad hoc prefixes, state labels, decomposition to junior-sized leaves, the ready checklist (goal, intent, where changes land), details in item bodies, dependency links, issue branches, time tracking, branch deletion after merge or publish, pull requests and reviews on the tracker, per-agent attribution, the project manager's duties, claim before work, capture every follow-up, reconcile items against branches and agents, `needs-user` questions, done with evidence, internal numbers never in public artifacts |

## Agents

Role subagents in four tiers, named `<tier>-<role>`, with a `<tier>-<lang>-<role>` variant of each code role per language. Every agent preloads its guideline skills through the `skills` frontmatter field. The tier sets the model and the judgment the agent is trusted with; dispatch the lowest tier that can verify its own result ([`agent-dispatch`](plugins/development-guidelines/skills/agent-dispatch/SKILL.md)).

| Tier | Model | Trusted with |
| --- | --- | --- |
| `principal-` | `fable` | cross-cutting design, final review gates, contradictions between specs |
| `staff-` | `opus` | concurrency, lock order, cross-package redesign, model-first defect fixes, triage |
| `senior-` | `sonnet` | well-specified implementation, replay authoring, re-reviews, merges, surveys |
| `junior-` | `haiku` | mechanical, fully specified edits that a check proves |

| Role | Does | Tiers |
| --- | --- | --- |
| `designer` | design documents, decompositions and decisions; no code | principal, staff |
| `model-design-reviewer` | reviews models and designs against code and spec; read-only | principal, staff, senior |
| `model-author` | writes and extends formal models; never edits product code | staff, senior |
| `defect-fixer` | fixes one defect test-first, to a signed local commit | staff, senior |
| `refactorer` | reshapes code with behaviour unchanged | staff, senior |
| `replay-engineer` | trace-corpus replay and coverage tests | staff, senior |
| `code-reviewer` | reviews a change, each finding verified; read-only | principal, staff, senior |
| `integrator` | merges branches and ports fixes; builds the merged tree | staff, senior |
| `surveyor` | read-only research returning facts with file and line | senior, junior |
| `doc-steward` | propagates decided rulings into documents | senior, junior |
| `mechanical-mover` | moves, renames and format passes with an empty semantic diff | senior, junior |
| `release-engineer` | rewrites agent-authored integration work to the user's identity, scans out internal forge details, signs with the user's key and pushes the release branch | senior |
| `issue-refiner` | drafts refinements of tracker items from sources; read-only | staff, senior |
| `project-manager` | reviews and posts refinements, records state, orders the queue; never edits code or documents | staff, senior |

Code roles (`defect-fixer`, `refactorer`, `replay-engineer`, `code-reviewer`, `integrator`, `mechanical-mover`) have language variants that preload the language skill and add its rules:

| Language | Skill | Variants of |
| --- | --- | --- |
| `go` | `go-guidelines` | all six code roles, such as `senior-go-defect-fixer` |
| `sql` | `sql-guidelines` | `defect-fixer`, `refactorer`, `code-reviewer`, such as `staff-sql-code-reviewer` |

The unsuffixed code roles stay for repositories in other languages; they preload only `core-guidelines` and `shell-guidelines`. The model roles are TLA+ only and have no variants.

The agent files are generated. Edit `agents-src/` (one file per role, one per tier, one per language, and the text all agents share), then run:

```sh
scripts/generate_agents.py          # write plugins/development-guidelines/agents/
scripts/generate_agents.py --check  # fail on drift, or on a mismatch with the dispatch guide
```

## Install

```sh
claude plugin marketplace add chrisguiney/development-guidelines
claude plugin install development-guidelines@development-guidelines
```

Update after a new release:

```sh
claude plugin marketplace update development-guidelines
```

## Layout

```text
.claude-plugin/marketplace.json
agents-src/
  shared.md                                     (text every agent carries)
  roles/<role>.md                               (one per role, with a section per tier)
  tiers/<tier>.md                               (one per tier)
  languages/<lang>.md                           (Do, Do not and refocusing text of one language)
scripts/generate_agents.py                      (writes agents/; --check fails on drift)
plugins/development-guidelines/
  .claude-plugin/plugin.json
  agents/<tier>-<role>.md                       (generated)
  agents/<tier>-<lang>-<role>.md                (generated language variants)
  skills/
    agent-dispatch/SKILL.md
    agent-dispatch/references/{brief,measuring}.md
    core-guidelines/SKILL.md
    core-guidelines/references/{refactoring,model-driven,patterns,concurrency,nomenclature}.md
    go-guidelines/SKILL.md
    go-guidelines/references/nomenclature.md
    go-guidelines/references/examples.md        (index)
    go-guidelines/references/examples/*.md      (one file per topic)
    sql-guidelines/SKILL.md
    sql-guidelines/references/examples.md
    shell-guidelines/SKILL.md
    shell-guidelines/references/examples.md
    tla-guidelines/SKILL.md
    tla-guidelines/references/examples.md
    tla-guidelines/references/{coverage,reductions,corpus,triage}.md
```

## Adding a language

1. Create `skills/<language>-guidelines/SKILL.md` with a `description` naming the language, its file extensions and the topics it covers.
2. State how each core rule applies in that language, plus rules that exist only there. Keep `SKILL.md` to rules; put every Do and Don't pair in `references/examples.md`, one section per rule, and link to it. Once that file passes about 600 lines, split it into topic files under `references/examples/` and keep `examples.md` as their index.
3. Add the skill to the table above and bump `version` in `plugin.json`.
4. To give agents a variant in that language, add one entry to `LANGUAGES` in `scripts/generate_agents.py` (title, skill, roles) and write `agents-src/languages/<lang>.md` with `do`, `do-not` and `refocus` sections. Then follow the steps below for the dispatch guide.

## Adding a role or tier

1. Add or edit `agents-src/roles/<role>.md`: list its tiers in the frontmatter and give each a section with a `description`, a `scope` and its escalation rows. Name extra preloaded skills in `preload:` and on-demand loads in `also:`. For a code role, add it to the languages it applies to in `LANGUAGES`.
2. Run `scripts/generate_agents.py`, then add the new language-neutral agents to the decision table in `agent-dispatch` and, for a new language, its row in the languages table; `--check` fails until every neutral agent is named, a `-<lang>-` variant is mentioned, and every agent name the guide mentions exists. It also fails on a preloaded skill that does not exist.
3. Add the role to the table above and bump `version` in `plugin.json`.

## License

Apache License 2.0; see [LICENSE](LICENSE).
