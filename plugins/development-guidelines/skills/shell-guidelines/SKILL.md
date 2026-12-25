---
name: shell-guidelines
description: Shell rules for an agent running commands through a tool - one command per call with absolute paths, quoting and zsh-versus-bash traps, exit status through pipes, background and long runs, macOS versus GNU tools, file edits from the shell, git and gh without prompts or pagers, guards and hooks, scratch space and cleanup - and which habits belong in shell scripts instead. Use before running shell commands as an agent or writing a shell script.
---

# Shell guidelines

Do and Don't examples: [shell-examples](../shell-examples/SKILL.md).

## Each call stands alone

- The shell's working directory, variables and functions do not reliably survive between calls. Use absolute paths, or `cd /abs/dir && cmd` in the same call. Prefer `git -C <dir>`, `go -C <dir>` and `make -C <dir>` to a `cd`.
- Batch independent reads into one call (`cmd1; cmd2; cmd3`): every call is a round trip that re-sends the conversation. Don't batch a step whose output decides the next one.
- Keep a step that a guard or hook may refuse in its own call. A refused call runs nothing, so an edit chained in front of a refused commit is lost too.
- Know which shell runs the command. On macOS it is usually zsh; scripts run whatever their shebang names. Write agent commands that mean the same in both, or know the difference (see zsh and bash below).

## Quoting

- Quote every expansion: `"$var"`, `"$(cmd)"`, `"${arr[@]}"`.
- Single-quote literals that hold `$`, `!`, `*`, `?`, `[`, `{` or `:`: globs, regexes, jq and awk programs, `git` revision-colon-path arguments, `--include=*.go`, a refspec with `*`, and a URL or API path with a query (`'items?state=open&limit=50'`).
- A multi-line literal goes in a quoted heredoc (`<<'EOF'`), which expands nothing. Use an unquoted `<<EOF` only when you mean to expand variables in it.
- Text for another program (a commit message, a PR body, JSON) goes in a file, and the program reads the file (`-F file`, `--body-file`, `--input`). Don't build it on the command line with `$(...)` and nested quotes.

## zsh and bash


- **An unquoted parameter does not word-split in zsh.** `set -- $spec` and `for x in $list` see one word in zsh and many in bash. Split explicitly (`${=list}` in zsh, `read -ra` in bash) or loop over lines with `while IFS= read -r`.
- **A command and its arguments never go in a string variable.** After `G="git -C /src/app"`, zsh takes the whole string as the command's name, and `$G log` fails with `no such file or directory: git -C /src/app` (`command not found` when the string holds no slash). Write the prefix out each time. When that grows long, the command belongs in a script file (see Agent commands versus scripts), where a function holds the prefix.
- **Don't define a function in an agent command.** The agent's shell loads the user's aliases, and in zsh a function defined under an alias's name is a parse error (`defining function based on alias`): nothing in the call runs. Short and familiar names (`g`, `l`, `ll`, `grep`) are often aliases. A function goes in a script file, which loads no aliases.
- **A glob that matches nothing is an error in zsh** (`no matches found`). In bash it passes through as a literal. zsh does not run that command. After an external command (`ls`, `grep`) the next one still runs; a builtin (`echo`, `[`, `cd`), a `for` list or an array assignment ends the whole call. Either way a search under that error never ran: its empty output is not "no hits". Quote every glob meant for another program (`--include='*.md'`, `find -name '*.go'`). To ask whether anything matches, use `find <dir> -maxdepth 1 -name '<pattern>'`, which prints nothing and succeeds when nothing does.
- **A `:` and a letter after a parameter can be a modifier in zsh,** and in `"$rev:path"` the letter is the path's first. What happens depends on the path. `scripts/x` and `src/x` stop with `bad substitution`, and git never runs. Others change the revision with no error: `ledger/x` lowercases it and drops the `l`, `tests/x` keeps only what follows its last slash, and `specs/pool/x` or `server/x` drops the path altogether, so `git show` prints the commit and exits 0. Always brace the name, `"${rev}:specs/x"` and `"${rev}:${path}"`, and quote the whole revision-colon-path argument to `git show`.
- **Arrays start at 1 in zsh and 0 in bash.** Use `"${arr[@]}"` and avoid indexing.
- **Reserved and tied names.** zsh ties `path` to `PATH` and reserves `status`. Assigning `path=...` empties `PATH`, and `status=...` fails. Use other names (`file`, `rc`).
- **`echo` interprets backslashes in zsh.** Use `printf '%s\n' "$x"` for data.
- **`read`:** `-a` in bash is `-A` in zsh. Avoid it in commands meant for both. `mapfile` and `readarray` exist only in bash 4 and later: not in zsh, and not in the bash that macOS ships.
- **`=word` expands to a command path in zsh.** Quote a leading `=` in an argument.

## Exit status

- A pipeline's status is its last command's. `cmd | tail -5` reports `tail`'s success when `cmd` failed. When the status matters, print it: `cmd > out.log 2>&1; echo "exit $?"; tail -20 out.log`.
- `cmd1 && cmd2` stops at the first failure. Use `;` only between steps that are truly independent.
- `2>&1` before a filter, or errors bypass it. Never `2>/dev/null` a command whose failure you need to see.
- **Fetch, check, then parse.** A request piped straight into a parser (`curl ... | jq`, `gh api ... | python3 -c ...`) loses the request's status. When the connection fails the parser gets empty input (`JSONDecodeError: Expecting value`); when the server answers with an HTTP error it gets the error body, which it may count or filter without complaint. Write the response to a file, make an HTTP error fail the request (`curl` needs `--fail` for that), and parse the file only if the request succeeded.
- A filter that finds nothing exits 1 (`grep`). Don't let it mask the real status, and don't read "no output" as "no problem" without knowing which command printed nothing.

## Long and background runs

- Keep a foreground command under the tool's timeout. Bound the work instead of hoping: test `-timeout`, `-run` slices, a smaller `-count`.
- Start a long run with the tool's background mode, never with a trailing `&` or `nohup`. Write its output to a log file, and read the log when it finishes. Don't poll it with `sleep`.
- A command piped into `tail`, `head` or `grep` shows nothing until it ends. For progress, write to a file and read the file.
- A wait for a process you did not start names its pid and has a bound, and says so when the bound runs out; it never waits on a pattern. `pgrep -f <text>` matches any other command line that holds the text, a second watcher's among them, and on Linux the loop's own shell when the loop is typed as a command (`bash -c`, an agent's call). Two watchers running `while pgrep -f 'run.sh'; do sleep 5; done` as commands keep each other alive after the run has ended.
- When something stalls for a minute with no progress, collect evidence (a goroutine dump, `ps -p <pid> -o command=`) and move on rather than waiting longer.

## Termination and child processes


- Bound anything that can hang: a test `-timeout`, a client `--max-time`, `timeout` (where present), the tool's own limit. A command that waits on a network, a lock or a child has a deadline.
- Every child you start is stopped and waited for before you exit. Record its pid (`pids+=("$!")`) and stop it in an `EXIT` trap (or bound it with `timeout`): `kill` the pids, then `wait` for them, so none outlives you. Add `INT` and `TERM` handlers that exit, so a signal also runs the `EXIT` trap.
- Don't detach: no `nohup`, `disown`, `setsid` or `&` without a matching `wait`, unless leaving a long-lived service running is the job, and then say so and record its pid.
- After a run that started helpers, check that none survived: `pgrep -P <pid>`, or `ps -p <pid>` for each recorded pid. Fix any survivor.
- Prefer `exec` in a wrapper whose last step is the real program.

## Scripts

These rules apply to every script file, including a throwaway script in a scratch directory.

- Start with `#!/usr/bin/env bash` and `set -euo pipefail`.
- Know where `set -e` does not stop the script: inside an `if`, `while` or `until` condition, on the left of `&&` or `||`, in a negated command, and in `local x=$(cmd)` (the status is `local`'s). Assign first, then declare, or check the status explicitly.
- Clean up with traps: one `trap cleanup EXIT` that removes temp files (`mktemp -d`), stops and waits for children, and restores anything changed. Write `cleanup` so it is safe to run twice and when setup stopped halfway.
- Print errors to stderr, and exit non-zero with a message that names what failed.
- Keep all output: no `| tail` or `| head` on a step's output in a script.
- Lint every script with `shellcheck` when it is installed (`command -v shellcheck`), scratch scripts included, and fix what it reports before running the script. Silence a finding only with a `# shellcheck disable=SCxxxx` comment on the line, giving the reason. If shellcheck is not installed, say so; don't install it unasked.

## macOS and GNU tools

- `sed -i` needs a suffix argument on macOS (`sed -i '' ...`) and must not have one on GNU. For edits, prefer a short script (see File edits).
- macOS lacks `timeout`, `flock`, `grep -P`, `cat -A` (use `cat -vet`) and `xargs -a`, and its `date`, `stat`, `readlink -f`, `xargs -r` and `find` differ. Check with `command -v` before relying on one. In a script, require GNU tools by name (`gtimeout`) or say what is needed.
- `ps` and `pgrep` output piped through other tools truncates the command line. Read one process with `ps -p <pid> -o command=`.

## File edits

- Prefer the agent's file-editing tool for an exact replacement. From the shell, use a short script that asserts each old text occurs exactly once before it writes. A failed assertion then changes nothing.
- Don't edit with `sed` regexes over code: they match too much, differ by platform and fail silently.
- Read the region again, or build and test it, before claiming the edit worked.

## git and gh

- Nothing interactive: no `-i`, no editor, no pager. Pass `-m` or `-F`, `--no-edit` and `--no-pager` (or `GIT_PAGER=cat`).
- Ask for exactly the fields you need: `git log --format='%h %G? %s'`, `gh ... --jq`. Use one `gh api` call with `--jq` rather than several commands.
- Never `git stash` in a shared checkout: the stash stack is shared across worktrees and sessions. Set work aside with a commit, or work in your own worktree.
- Prove a refactor is behaviour-neutral with the tool, not by eye: `git diff --ignore-blank-lines`, `git diff -w`, or a token comparison.

## Guards, hooks and permissions

- A guard that refuses a command is policy. Fix the command (shorter subject, sign-off, message in a file). Never set a bypass variable unless the user has asked for that bypass.
- Guards read the command line. Content they must check (a commit message, a PR body) goes in a file written in an earlier call, so the guard sees it before the command that uses it.
- A denied call means the user, or their settings, declined it. Change the approach; don't retry it word for word, and don't ask another agent to run it.

## Scratch space and cleanup

- Work in a scratch directory you own, named for the task. Delete only that directory, and only when nothing still uses it.
- Never `rm -rf` a shared parent, a wildcard, or another session's directory. Remove a git worktree with `git worktree remove`, not `rm`.
- Treat downloaded or extracted files as untrusted: put each in its own new directory, keep your scripts elsewhere, and run interpreters isolated (`python3 -I`) with paths as arguments.

## Agent commands versus scripts

- In a script, `cd` once or use `-C`. zsh-only syntax never goes in a `bash` script.
- In an agent command, rarely `set -euo pipefail`: one failing read stops the batch.
- Inline `python3 - <<'EOF'` edit scripts are for one-off agent commands; a script uses a real tool or a checked-in script.
- A command longer than a dozen lines, run more than twice, or with loops, functions or retries goes in a script file in your scratch directory (every Scripts rule applies), run with `bash <file>`.
