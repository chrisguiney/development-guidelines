---
name: shell-examples
description: Do and Don't pairs for each shell-guidelines rule. Use when writing a shell script or a long agent command.
---

# Shell examples

Do and Don't pairs for the rules in [SKILL.md](../shell-guidelines/SKILL.md). Paths and names are illustrative. "Agent" means a command run through a shell tool. "Script" means a file run with `bash`.

## Each call stands alone

Do: carry the directory in the command, or name it with `-C`.

```sh
git -C /src/app log --format='%h %s' -3
cd /src/app && go test ./store/...
```

Don't: rely on a `cd` from an earlier call. The next call may start in a different directory.

```sh
cd /src/app
# next call:
go test ./store/...
```

Do: batch independent reads into one call.

```sh
git -C /src/app status --short; git -C /src/app log --oneline -3; ls /src/app/store
```

Don't: chain an edit and a guarded commit in one call. If the guard refuses the commit, the edit never ran either.

```sh
python3 edit.py && git commit -s -m "fix: a subject the guard will refuse because it is far too long"
```

## Quoting

Do: quote expansions, and single-quote literals that hold shell metacharacters.

```sh
grep -rn --include='*.go' 'func (s \*Shell)' "$dir"
git show 'HEAD~1:ledger/state.go' | head -40
jq -r '.items[] | select(.state == "open") | .id' "$file"
```

Don't: leave a glob or a colon argument unquoted. zsh rejects the glob, and may rewrite the colon.

```sh
grep -rn --include=*.go func $dir
git show HEAD~1:$path
```

Do: put text for another program in a file, written in an earlier call.

```sh
# call 1: write the message with the file tool, or:
cat > /scratch/task/msg.txt <<'EOF'
fix(store): bound the scan

The scan read every key; it now stops at the page limit.
EOF
# call 2:
git commit -s -F /scratch/task/msg.txt
```

Don't: build multi-line or quoted text inline.

```sh
git commit -s -m "$(printf 'fix(store): bound the scan\n\nThe scan read "every" key')"
```

## zsh and bash

Do: loop over lines, which means the same in both shells.

```sh
git diff --name-only | while IFS= read -r f; do gofmt -l "$f"; done
```

Don't: rely on word splitting of a parameter. zsh passes one argument.

```sh
files="a.go b.go"
gofmt -l $files        # bash: two files; zsh: one file named "a.go b.go"
set -- $spec           # zsh: $1 is the whole string
```

Do: write a repeated prefix out. In a script file, a function holds it.

```sh
git -C /src/app log --format='%h %s' -3; git -C /src/app show 'HEAD~1:store/scan.go' | head -40
```

```bash
#!/usr/bin/env bash
set -euo pipefail

show_at() { git -C /src/app show "${1}:${2}"; }

show_at HEAD~1 store/scan.go
```

Don't: keep the prefix in a string, or define a function in the command. zsh takes the string as one command name, and refuses a function whose name is one of the user's aliases.

```sh
G="git -C /src/app"
$G log -3              # zsh: no such file or directory: git -C /src/app
g() { git -C /src/app show "$1"; }   # zsh, with an alias g: defining function based on alias `g'
```

Do: brace the name in front of a colon.

```sh
rev=origin/main
git show "${rev}:specs/pool/Pool.tla" | head -40
git show "${rev}:${file}" | head -40
```

Don't: leave the name bare in front of a colon. zsh reads the path's first letter as a modifier.

```sh
git show "$rev:scripts/run.sh"        # zsh: bad substitution; git never runs
git show "$rev:specs/pool/Pool.tla"   # zsh asks git for origin/main: the commit prints, exit 0
git show "$rev:ledger/state.go"       # zsh asks git for origin/mainedger/state.go
git show "$rev:tests/run.sh"          # zsh asks git for mainests/run.sh
```

Do: quote a glob meant for another program, and guard one you mean to expand.

```sh
find . -name '*.md'
```

```zsh
for f in ./*.log(N); do rm "$f"; done   # zsh only: (N) allows no match
```

Don't: an unquoted glob that may match nothing. In zsh the command fails with `no matches found`.

```sh
ls CHANGELOG*
grep -rn --include=*.md TODO .
```

Do: ask whether anything matches with `find`. No match prints nothing and is not an error.

```sh
find /scratch/task -maxdepth 1 -name 'run-*.log'
```

Don't: probe with a bare glob in a batch. zsh skips the `ls` and the `grep`, runs the `echo`, and the empty result reads as "nothing found" when nothing was searched.

```sh
ls /scratch/task/run-*.log; grep -rn --include=*.go 'Deprecated' /src/app; echo done
```

Do: names that are not special in either shell.

```sh
rc=$?
file=/tmp/x
```

Don't: `path` and `status` in zsh. The first empties `PATH`; the second is read-only.

```sh
path=/tmp/x            # zsh: PATH is now /tmp/x; every command is "not found"
status=$?              # zsh: read-only variable: status
```

Do: `printf` for data.

```sh
printf '%s\n' "$line"
```

Don't: `echo` with data that may hold a backslash. zsh turns `\n` into a newline.

```sh
echo "$line"
```

## Exit status

Do: capture the status of the command you care about, then trim the output.

```sh
go test ./store/... > /scratch/task/test.log 2>&1; echo "exit $?"; tail -20 /scratch/task/test.log
```

Don't: pipe into a filter and read its status. This reports success when the tests failed.

```sh
go test ./store/... | tail -20
```

Do: send errors into the filter, and stop at the first failure when steps depend on each other.

```sh
go build ./... 2>&1 | head -20
go build ./... && go vet ./... && go test ./...
```

Don't: hide errors, or run dependent steps after a failure.

```sh
go build ./... 2>/dev/null; go test ./...
```

Do: write a response to a file, and parse it only if the request succeeded.

```sh
if gh api 'repos/acme/app/pulls?state=open' > /scratch/task/pulls.json 2> /scratch/task/pulls.err; then
  jq -r '.[].number' /scratch/task/pulls.json
else
  echo "request failed: exit $?"; cat /scratch/task/pulls.err
fi
```

Don't: pipe a request into a parser. A failed request reaches the parser as empty input, or as the server's error body, which it may count without any error.

```sh
gh api 'repos/acme/app/pulls?state=open' 2>/dev/null | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))'
# connection refused: JSONDecodeError: Expecting value: line 1 column 1 (char 0)
# HTTP 401: prints 3, the number of keys in the error body
```

## Long and background runs

Do: bound a foreground run, and start a long one in the tool's background mode with a log.

```sh
go test -race -timeout 240s -run 'TestStore' ./store/
# background mode:
make check > /scratch/task/check.log 2>&1; echo "exit $?"
```

Don't: background with `&` and poll with `sleep`.

```sh
make check > check.log 2>&1 &
sleep 60; tail check.log
```

Do: stop a helper process with a `trap`, so it stops on every exit path.

```sh
(
  load() { while :; do :; done; }
  load & pid=$!
  trap 'kill "$pid"' EXIT
  go test -run TestUnderLoad ./store/
)
```

Don't: kill it on the last line. Any earlier exit leaks it to PID 1.

```sh
(while :; do :; done) & pid=$!
go test -run TestUnderLoad ./store/
kill $pid
```

Do: wait for another session's run by its pid, with a bound, and fail aloud when the bound runs out.

```sh
for _ in $(seq 20); do ps -p 4242 > /dev/null || break; sleep 5; done
if ps -p 4242 > /dev/null; then echo 'pid 4242 still running after 100 s' >&2; exit 1; fi
```

Don't: wait on a pattern, with no bound. Typed as a command, the loop's own shell holds `run.sh`: on Linux `pgrep -f` finds it, and on Linux and macOS two such loops find each other.

```sh
while pgrep -f 'run.sh' > /dev/null; do sleep 5; done
```

Do: read one process's full command line.

```sh
ps -p 4242 -o command=
```

Don't: read it through a pipe that truncates it.

```sh
ps aux | grep dingo | head
```

## Termination and child processes

Do: record every child, stop it and wait for it in an `EXIT` trap, and let signals run that trap.

```sh
#!/usr/bin/env bash
set -euo pipefail

pids=()
cleanup() {
  # Stop every child we started, then wait so none outlives the script.
  if ((${#pids[@]})); then
    kill "${pids[@]}" 2>/dev/null || true
    wait "${pids[@]}" 2>/dev/null || true
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

./bin/server --port 0 & pids+=("$!")
./bin/loadgen --duration 30s & pids+=("$!")
go test -timeout 120s -run TestUnderLoad ./store/
```

Don't: start children with no trap. A failing test or a Ctrl-C leaves the server and the load generator running.

```sh
#!/usr/bin/env bash
./bin/server --port 0 &
./bin/loadgen &
go test -run TestUnderLoad ./store/
kill %1 %2
```

Do: give anything that can hang a deadline.

```sh
curl --fail --max-time 10 "$url"
go test -timeout 240s ./...
```

Don't: wait without a bound.

```sh
curl "$url"
while ! nc -z localhost 8080; do sleep 1; done
```

Do: check that nothing survived a run that started helpers.

```sh
pgrep -P "$$" || echo "no children left"
```

Don't: detach a helper so it outlives the run.

```sh
nohup ./bin/server >/dev/null 2>&1 &
disown
```

Do: `exec` the real program at the end of a wrapper.

```sh
#!/usr/bin/env bash
set -euo pipefail
export GOMAXPROCS=4
exec ./bin/server "$@"
```

## Scripts

Do: every script, scratch scripts too, starts strict and cleans up with a trap.

```sh
#!/usr/bin/env bash
set -euo pipefail

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

go test -c -o "$work/store.test" ./store/
"$work/store.test" -test.timeout 120s -test.run 'TestScan'
```

Don't: a scratch script without `set -e` or a trap. A failed build runs a stale binary, and the temp directory is left behind.

```sh
work=/tmp/scan
mkdir -p $work
go test -c -o $work/store.test ./store/
$work/store.test -test.run TestScan
```

Do: lint the script before running it, when shellcheck is there.

```sh
command -v shellcheck >/dev/null && shellcheck /scratch/task/run.sh
bash /scratch/task/run.sh
```

Do: silence a finding only on its line, with the reason.

```sh
# shellcheck disable=SC2086 # $GOFLAGS holds several flags and must split
go test $GOFLAGS ./...
```

Don't: run a script shellcheck would have stopped, or disable a check for the whole file.

```sh
# shellcheck disable=SC2086,SC2046
for f in $(ls *.go); do gofmt -l $f; done
```

Do: assign, then check, where `set -e` would not stop.

```sh
head_rev() {
  local rev
  rev=$(git rev-parse HEAD)
  printf '%s\n' "$rev"
}
```

Don't: rely on `set -e` in a place it does not reach.

```sh
head_rev() {
  local rev=$(git rev-parse HEAD)   # failure is ignored: the status is local's
  printf '%s\n' "$rev"
}
if ! check; then :; fi              # set -e never fires inside a condition
```

## macOS and GNU tools

Do: check that a tool exists before you depend on it.

```sh
command -v timeout >/dev/null || echo "no timeout; use the tool's limit or gtimeout"
```

Don't: use GNU-only forms on macOS.

```sh
sed -i 's/a/b/' f.go       # macOS: "invalid command code"
cat -A f.go                # macOS: illegal option; use cat -vet
grep -P '\d+' f.go         # macOS: no -P
readlink -f ./link         # older macOS: no -f
```

## File edits

Do: a script that asserts each old text occurs exactly once before writing.

```sh
python3 - <<'EOF'
p = "/src/app/store/scan.go"
s = open(p).read()
old = "for it.Next() {"
assert s.count(old) == 1, s.count(old)
open(p, "w").write(s.replace(old, "for n := 0; n < limit && it.Next(); n++ {"))
EOF
```

Don't: a regex over code that may match more than you meant, or nothing, without saying which.

```sh
sed -i '' 's/for .*Next() {/for n := 0; n < limit \&\& it.Next(); n++ {/' store/*.go
```

## git and gh

Do: no prompts or pagers, and only the fields you need.

```sh
git --no-pager log --format='%h %G? %s' origin/main..HEAD
git merge --no-edit -S --signoff -m "chore: merge main" origin/main
gh pr view 42 --json headRefOid,reviewDecision --jq '.headRefOid + " " + .reviewDecision'
```

Don't: commands that open an editor or pager, or that dump everything.

```sh
git rebase -i HEAD~3
git log
gh pr view 42
```

Do: set work aside with a commit or a separate worktree.

```sh
git -C /src/app worktree add /src/app/.worktrees/try origin/main
```

Don't: `git stash` in a shared checkout. Another session can pop your entry.

```sh
git stash && git pull && git stash pop
```

## Guards, hooks and permissions

Do: when a guard refuses, fix what it names.

```text
blocked: subject is 73 characters (72 or fewer)
-> git commit -s -m "fix: aim for one-method interfaces, keep those within the cap"
```

Don't: reach for the bypass, or have another agent run the refused command.

```sh
SKIP_COMMIT_GUARD=1 git commit -m "..."
```

## Scratch space and cleanup

Do: own a scratch directory and delete only it.

```sh
mkdir -p /scratch/session/race-fix && cd /scratch/session/race-fix && go test -c -o store.test ./store/
rm -rf /scratch/session/race-fix
git -C /src/app worktree remove /src/app/.worktrees/try
```

Don't: delete a shared parent or a pattern. One such cleanup deleted two live agents' worktrees.

```sh
rm -rf /scratch/session/*
rm -rf "$TMPDIR/worktrees"
```

Do: isolate untrusted downloads from your scripts.

```sh
mkdir /scratch/task/pkg && tar -xzf pkg.tgz -C /scratch/task/pkg
python3 -I /scratch/task/tools/scan.py /scratch/task/pkg
```

Don't: run an interpreter from inside an untrusted directory. A planted `json.py` runs on `import json`.

```sh
cd pkg && python3 scan.py
```

## Agent commands versus scripts

Do: in an agent command, trim output and print the status.

```sh
cd /src/app && go vet ./... > /scratch/task/vet.log 2>&1; echo "exit $?"; head -30 /scratch/task/vet.log
```

Do: in a script, fail fast, clean up, and keep all output (see Scripts).

```sh
#!/usr/bin/env bash
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$(dirname "$0")/.."
go vet ./...
go test -race ./...
```

Don't: agent habits in a script. Here `| tail` hides failures, the `cd` repeats, and zsh-only syntax breaks under `bash`.

```sh
#!/usr/bin/env bash
cd /src/app && go test ./... | tail -20
cd /src/app && for f in ./*.go(N); do gofmt -l $f; done
```
