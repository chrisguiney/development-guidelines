---
kind: language
---

Go text for the code-role variants. `scripts/generate_agents.py` adds these sections to every agent whose language is `go`; the preloaded `go-guidelines` carries the detail.

## do

- Inject time: a clock interface and a hand-driven fake, with `testing/synctest` for tests that need real goroutines. Tests never sleep to synchronise.
- Keep `t.Parallel()`. Run the touched packages under `-race`, and a flaky test many times under `-race` before calling it fixed.
- Scope `golangci-lint` to the touched packages.
- Test through exported behaviour and the constructors; state only the package's own code can reach is checked through that behaviour.

## do-not

- No reflection except for serialization.
- No test-only access to unexported state: no export-for-test file, no `unsafe`, no linkname.
- No `time.Sleep`, and no wall clock, in code or tests under change.

## refocus

- A test needs reflection, `unsafe` or an exported hook to see a value => Stop. Restructure the test to observe through the real API, or report that the code lacks an observation point.
- A test passes alone but fails under `-race` or with the package's tests in parallel => It is a missing happens-before edge, not a reason to drop `t.Parallel()`. Synchronise on the event the test observes, or report it.
