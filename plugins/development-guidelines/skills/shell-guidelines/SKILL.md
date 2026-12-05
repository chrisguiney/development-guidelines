---
name: shell-guidelines
description: Shell rules for an agent running commands through a tool - one command per call with absolute paths, quoting and zsh-versus-bash traps, exit status through pipes, background and long runs, macOS versus GNU tools, file edits from the shell, git and gh without prompts or pagers, guards and hooks, scratch space and cleanup - and which habits belong in shell scripts instead. Use before running shell commands as an agent or writing a shell script.
---

# Shell guidelines

Rules for running shell commands as an agent: one tool call runs one command string, in the user's login shell, and returns its output. Most of them are about that setting, not about shell scripts. Where a habit is right for one and wrong for the other, the rule says so, and the Agent commands versus scripts section collects the differences. Every rule has a Do and Don't in [references/examples.md](references/examples.md).

## Each call stands alone ([examples](references/examples.md#each-call-stands-alone))

- The shell's working directory, variables and functions do not reliably survive between calls. Use absolute paths, or `cd /abs/dir && cmd` in the same call. Prefer `git -C <dir>`, `go -C <dir>` and `make -C <dir>` to a `cd`.
- Batch independent reads into one call (`cmd1; cmd2; cmd3`): every call is a round trip that re-sends the conversation. Don't batch a step whose output decides the next one.
- Keep a step that a guard or hook may refuse in its own call. A refused call runs nothing, so an edit chained in front of a refused commit is lost too.
- Know which shell runs the command. On macOS it is usually zsh; scripts run whatever their shebang names. Write agent commands that mean the same in both, or know the difference (see zsh and bash below).

## Quoting ([examples](references/examples.md#quoting))

- Quote every expansion: `"$var"`, `"$(cmd)"`, `"${arr[@]}"`.
- Single-quote literals that hold `$`, `!`, `*`, `?`, `[`, `{` or `:`: globs, regexes, jq and awk programs, `git` revision-colon-path arguments, `--include=*.go`.
- A multi-line literal goes in a quoted heredoc (`<<'EOF'`), which expands nothing. Use an unquoted `<<EOF` only when you mean to expand variables in it.
- Text for another program (a commit message, a PR body, JSON) goes in a file, and the program reads the file (`-F file`, `--body-file`, `--input`). Don't build it on the command line with `$(...)` and nested quotes.

## zsh and bash ([examples](references/examples.md#zsh-and-bash))

These differences have broken real agent commands:

- **An unquoted parameter does not word-split in zsh.** `set -- $spec` and `for x in $list` see one word in zsh and many in bash. Split explicitly (`${=list}` in zsh, `read -ra` in bash) or loop over lines with `while IFS= read -r`.
- **A glob that matches nothing is an error in zsh** (`no matches found`), and the whole command fails. In bash it passes through as a literal. Quote every glob meant for another program (`--include='*.md'`, `find -name '*.go'`), and guard a glob you mean to expand.
- **`:` modifiers.** In zsh, `$var:h`, `$var:t` and `$var:A` are path modifiers, so `"$rev:$path"` can become something else. Write `"${rev}:${path}"`, and quote the whole revision-colon-path argument to `git show`.
- **Arrays start at 1 in zsh and 0 in bash.** Use `"${arr[@]}"` and avoid indexing.
- **Reserved and tied names.** zsh ties `path` to `PATH` and reserves `status`. Assigning `path=...` empties `PATH`, and `status=...` fails. Use other names (`file`, `rc`).
- **`echo` interprets backslashes in zsh.** Use `printf '%s\n' "$x"` for data.
- **`read`:** `-a` in bash is `-A` in zsh. Avoid it in commands meant for both.
- **`=word` expands to a command path in zsh.** Quote a leading `=` in an argument.

## Exit status ([examples](references/examples.md#exit-status))

- A pipeline's status is its last command's. `cmd | tail -5` reports `tail`'s success when `cmd` failed. When the status matters, print it: `cmd > out.log 2>&1; echo "exit $?"; tail -20 out.log`.
- `cmd1 && cmd2` stops at the first failure. Use `;` only between steps that are truly independent.
- `2>&1` before a filter, or errors bypass it. Never `2>/dev/null` a command whose failure you need to see.
- A filter that finds nothing exits 1 (`grep`). Don't let it mask the real status, and don't read "no output" as "no problem" without knowing which command printed nothing.

## Long and background runs ([examples](references/examples.md#long-and-background-runs))

- Keep a foreground command under the tool's timeout. Bound the work instead of hoping: test `-timeout`, `-run` slices, a smaller `-count`.
- Start a long run with the tool's background mode, never with a trailing `&` or `nohup`. Write its output to a log file, and read the log when it finishes. Don't poll it with `sleep`.
- A command piped into `tail`, `head` or `grep` shows nothing until it ends. For progress, write to a file and read the file.
- A background helper (a load generator, a server) is stopped by a `trap` or `timeout` that runs even when the parent dies. A `kill` at the end of the command leaks it on any early exit.
- When something stalls for a minute with no progress, collect evidence (a goroutine dump, `ps -p <pid> -o command=`) and move on rather than waiting longer.

## Termination and child processes ([examples](references/examples.md#termination-and-child-processes))

Every command and script ends, and leaves no process behind, on a clean exit or an error exit alike.

- Bound anything that can hang: a test `-timeout`, a client `--max-time`, `timeout` (where present), the tool's own limit. A command that waits on a network, a lock or a child has a deadline.
- Every child you start is stopped and waited for before you exit. Record its pid (`pids+=("$!")`) and stop it in an `EXIT` trap: `kill` the pids, then `wait` for them, so none outlives you. A trap on `EXIT` runs on success, on `set -e` failure and on `exit`. Add `INT` and `TERM` handlers that exit, so a signal also runs the `EXIT` trap.
- Don't detach: no `nohup`, `disown`, `setsid` or `&` without a matching `wait`, unless leaving a long-lived service running is the job, and then say so and record its pid.
- After a run that started helpers, check that none survived: `pgrep -P <pid>`, or `ps -p <pid>` for each recorded pid. A survivor is a defect to fix, not to ignore.
- Prefer `exec` in a wrapper whose last step is the real program: it replaces the wrapper, so signals reach the program and no shell is left waiting.

## Scripts ([examples](references/examples.md#scripts))

These rules apply to every script file, including a throwaway script in a scratch directory.

- Start with `#!/usr/bin/env bash` and `set -euo pipefail`: stop at the first failure, treat an unset variable as an error, and fail a pipeline when any stage fails.
- Know where `set -e` does not stop the script: inside an `if`, `while` or `until` condition, on the left of `&&` or `||`, in a negated command, and in `local x=$(cmd)` (the status is `local`'s). Assign first, then declare, or check the status explicitly.
- Clean up with traps: one `trap cleanup EXIT` that removes temp files (`mktemp -d`), stops and waits for children, and restores anything changed. Write `cleanup` so it is safe to run twice and when setup stopped halfway.
- Print errors to stderr, and exit non-zero with a message that names what failed.
- Keep all output: no `| tail` or `| head` on a step's output in a script. Logs are for reading later.
- Lint every script with `shellcheck` when it is installed (`command -v shellcheck`), scratch scripts included, and fix what it reports before running the script. Silence a finding only with a `# shellcheck disable=SCxxxx` comment on the line, giving the reason. If shellcheck is not installed, say so; don't install it unasked.

[examples](references/examples.md#macos-and-gnu-tools))

- `sed -i` needs a suffix argument on macOS (`sed -i '' ...`) and must not have one on GNU. For edits, prefer a short script (see File edits).
- macOS lacks `timeout`, `flock` and `grep -P`, and its `date`, `stat`, `readlink -f`, `xargs -r` and `find` differ. Check with `command -v` before relying on one. In a script, require GNU tools by name (`gtimeout`) or say what is needed.
- `ps` and `pgrep` output piped through other tools truncates the command line. Read one process with `ps -p <pid> -o command=`.

## File edits ([examples](references/examples.md#file-edits))

- Prefer the agent's file-editing tool for an exact replacement. From the shell, use a short script that asserts each old text occurs exactly once before it writes. A failed assertion then changes nothing.
- Don't edit with `sed` regexes over code: they match too much, differ by platform and fail silently.
- Read the region again, or build and test it, before claiming the edit worked.

## git and gh ([examples](references/examples.md#git-and-gh))

- Nothing interactive: no `-i`, no editor, no pager. Pass `-m` or `-F`, `--no-edit` and `--no-pager` (or `GIT_PAGER=cat`).
- Ask for exactly the fields you need: `git log --format='%h %G? %s'`, `gh ... --jq`. Use one `gh api` call with `--jq` rather than several commands.
- Never `git stash` in a shared checkout: the stash stack is shared across worktrees and sessions. Set work aside with a commit, or work in your own worktree.
- Prove a refactor is behaviour-neutral with the tool, not by eye: `git diff --ignore-blank-lines`, `git diff -w`, or a token comparison.

## Guards, hooks and permissions ([examples](references/examples.md#guards-hooks-and-permissions))

- A guard that refuses a command is policy. Fix the command (shorter subject, sign-off, message in a file). Never set a bypass variable unless the user has asked for that bypass.
- Guards read the command line. Content they must check (a commit message, a PR body) goes in a file written in an earlier call, so the guard sees it before the command that uses it.
- A denied call means the user, or their settings, declined it. Change the approach; don't retry it word for word, and don't ask another agent to run it.

## Scratch space and cleanup ([examples](references/examples.md#scratch-space-and-cleanup))

- Work in a scratch directory you own, named for the task. Delete only that directory, and only when nothing still uses it.
- Never `rm -rf` a shared parent, a wildcard, or another session's directory. Remove a git worktree with `git worktree remove`, not `rm`.
- Treat downloaded or extracted files as untrusted: put each in its own new directory, keep your scripts elsewhere, and run interpreters isolated (`python3 -I`) with paths as arguments.

## Agent commands versus scripts ([examples](references/examples.md#agent-commands-versus-scripts))

| Habit | Agent command | Shell script |
| --- | --- | --- |
| `cd dir && cmd` in every call | yes: state doesn't carry over | no: `cd` once, or use `-C` |
| `; echo "exit $?"` after a step | yes: the status is otherwise hidden | no: `set -euo pipefail` and check status |
| `| tail -20` or `| head` on output | yes: keeps context small | no: it hides output from logs and can break pipelines (SIGPIPE under `pipefail`) |
| inline `python3 - <<'EOF'` edit scripts | yes: one-off, asserted | no: use a real tool or a checked-in script |
| `2>&1` into a log, then read it | yes | yes |
| `set -euo pipefail` | rarely: one failing read stops the batch | yes, at the top |
| a shebang | n/a | `#!/usr/bin/env bash`; never rely on the caller's shell |
| zsh-only syntax | only if the tool's shell is zsh | never in a `bash` script |
| `trap` for cleanup | for background helpers | yes, for temp files and children |
| long loops, functions, retries | put them in a scratch script file, which follows every script rule | yes |

A command longer than a dozen lines, or one you will run more than twice, belongs in a script file in your scratch directory, run with `bash <file>`. It can be read, re-run and fixed without re-typing it.
