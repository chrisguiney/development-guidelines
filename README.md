# development-guidelines

A Claude Code plugin with coding guidelines that Claude loads when writing, refactoring or reviewing code.

| Skill | Loads when | Holds |
| --- | --- | --- |
| `core-guidelines` | any code work | language-neutral rules and the review checklist; refactor steps, model-driven development (the loop, the gate before code, contracts both ways, keeping model and code in sync), the design-pattern catalogue, concurrency detail and the nomenclature in `references/` |
| `go-guidelines` | Go code | Go rules, including lifecycle forms, effect unions, injected clocks and Prometheus metrics; Do and Don't examples in topic files under `references/examples/`, indexed by `references/examples.md` |
| `sql-guidelines` | code that talks to a relational database, in any language | parameters, static query text, bounded reads, transactions, migrations, indexes, NULL, result sets, dialects, generated query code; examples in `references/examples.md` |
| `shell-guidelines` | shell commands run by an agent, and shell scripts | one command per call, quoting, zsh versus bash, exit status, background runs, macOS versus GNU tools, file edits, git and gh, guards, scratch cleanup, agent commands versus scripts; examples in `references/examples.md` |
| `tla-guidelines` | TLA+ specs and TLC configs | modelling real code (goroutines, channels, locks), the model-first workflow, decomposing formulas into predicates, trace export and corpus replay, TLC performance and safe runs; helper scripts `check-configs` (run every config through TLC and check each verdict) and `tla-outline` (list a spec's top-level definitions) in `scripts/`; examples in `references/examples.md`; coverage matrix and fidelity, reductions, trace corpus and violation triage in `references/` |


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
    tla-guidelines/scripts/{check-configs,tla-outline,test_scripts.py,testdata/}
```

## Adding a language

1. Create `skills/<language>-guidelines/SKILL.md` with a `description` naming the language, its file extensions and the topics it covers.
2. State how each core rule applies in that language, plus rules that exist only there. Keep `SKILL.md` to rules; put every Do and Don't pair in `references/examples.md`, one section per rule, and link to it. Once that file passes about 600 lines, split it into topic files under `references/examples/` and keep `examples.md` as their index.
3. Add the skill to the table above and bump `version` in `plugin.json`.


## License

Apache License 2.0; see [LICENSE](LICENSE).
