# development-guidelines

A Claude Code plugin with coding guidelines that Claude loads when writing, refactoring or reviewing code.

| Skill | Loads when | Holds |
| --- | --- | --- |
| `core-guidelines` | any code work | language-neutral rules; the nomenclature in `references/` |
| `core-patterns` | stateful or concurrent code | the design-pattern catalogue and concurrency detail |
| `core-refactoring` | a refactor, or its review | commits of a refactor, replacing a lock, tests across a reshape |
| `core-model-driven` | a stateful change that starts from a model | the loop, the gate before code, contracts both ways, keeping model and code in sync |
| `go-guidelines` | Go code | Go rules, including lifecycle forms, effect unions, injected clocks and Prometheus metrics |
| `go-examples-style`, `-interfaces`, `-errors`, `-runtime`, `-lifecycle`, `-testing`, `-scope`, `-diagrams` | Go code on that topic | Do and Don't pairs for the Go rules |
| `sql-guidelines` | code that talks to a relational database, in any language | parameters, static query text, bounded reads, transactions, migrations, indexes, NULL, result sets, dialects, generated query code |
| `sql-examples` | SQL work | Do and Don't pairs for the SQL rules |
| `shell-guidelines` | shell commands run by an agent, and shell scripts | one command per call, quoting, zsh versus bash, exit status, background runs, macOS versus GNU tools, file edits, git and gh, guards, scratch cleanup, agent commands versus scripts |
| `shell-examples` | shell scripts and long commands | Do and Don't pairs for the shell rules |
| `tla-guidelines` | TLA+ specs and TLC configs | modelling real code, the model-first workflow, formulas, TLC performance and safe runs; helper scripts `check-configs` and `tla-outline` in `scripts/` |
| `tla-examples` | writing or reviewing a spec | Do and Don't pairs for the TLA+ rules, and the state-space reductions |
| `tla-replay` | coverage, trace replay, a violation | the coverage matrix and fidelity, trace corpora, violation triage, with examples |

Rules and examples are separate skills so that a subagent preloads the examples its role needs: preloading brings in a `SKILL.md`, never the files it links to.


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
plugins/development-guidelines/
  .claude-plugin/plugin.json
  skills/
    core-guidelines/SKILL.md
    core-guidelines/references/nomenclature.md
    core-{patterns,refactoring,model-driven}/SKILL.md
    go-guidelines/SKILL.md
    go-guidelines/references/nomenclature.md
    go-examples-*/SKILL.md                      (one skill per topic)
    {sql,shell}-guidelines/SKILL.md
    {sql,shell}-examples/SKILL.md
    tla-guidelines/SKILL.md
    tla-guidelines/scripts/{check-configs,tla-outline,test_scripts.py,testdata/}
    tla-{examples,replay}/SKILL.md
```

## Adding a language

1. Create `skills/<language>-guidelines/SKILL.md` with a `description` naming the language, its file extensions and the topics it covers.
2. State how each core rule applies in that language, plus rules that exist only there. Keep `SKILL.md` to rules; put every Do and Don't pair in a `<language>-examples` skill, one section per rule, and link to it. Once that passes about 600 lines, split it into one skill per topic.
3. Add the skill to the table above and bump `version` in `plugin.json`.


## License

Apache License 2.0; see [LICENSE](LICENSE).
