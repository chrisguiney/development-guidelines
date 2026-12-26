---
name: go-guidelines
description: Go coding rules for writing, refactoring or reviewing Go code - naming, size caps, layout (doc.go, file order, var blocks, blank lines, struct literals, field comments), interfaces, packages, results, pure vs I/O, error wrapping, slog, secrets, untrusted input and peer limits, mutexes and lock scope, channels, goroutine failure (errgroup), lifecycle (New, one Close(ctx)), sealed effect unions, injected clocks, interruptible sleeps and synctest, debug assertions with a check package and build tag, Prometheus metrics, runtime/trace, doc comments, table, rapid and fuzz tests, mutation proofs, port-0 listeners. Use before writing or reviewing any .go file, together with core-guidelines.
---

# Go guidelines

`core-guidelines` in Go, plus Go-only rules. Do and Don't examples are in the skills [go-examples-style](../go-examples-style/SKILL.md), [-interfaces](../go-examples-interfaces/SKILL.md), [-errors](../go-examples-errors/SKILL.md), [-runtime](../go-examples-runtime/SKILL.md), [-lifecycle](../go-examples-lifecycle/SKILL.md), [-testing](../go-examples-testing/SKILL.md), [-scope](../go-examples-scope/SKILL.md) and [-diagrams](../go-examples-diagrams/SKILL.md): load the ones that fit the change. Examples use a `check` package, a `debug` build tag and Prometheus; substitute the project's equivalents. Terms: [Go nomenclature](references/nomenclature.md).

## Naming

- The package name is part of the identifier: `cache.Store`, not `cache.CacheStore` or `CacheEntryStorageManager`.
- A method named for a critical section replaces an inline lock, defer and closure block.
- A public name stays public. Never move an exported type, function, constant or variable into `internal/`, and never re-export one from there: no type alias, constant or variable copy, embedded internal type, or forwarding function.
- A public name may move to another public package, to split up or isolate an API (`ledger.BlockEvent` to `ledger/events`). Move it in one change that updates every caller in the repository, and leave no alias or forwarding function behind. Say so in the pull request, so that callers elsewhere can update. Renaming it needs the user's yes to the new name.
- Don't grow the public API. New code goes under `internal/`, and the public package declares its own equivalent of an internal type only where callers need one. A refactor adds no public names. A field or function that only tests use is unexported.
- Commands are executed (`Exec`, the shell's `exec`); effects are applied (the shell's `apply`). `eval` is not used for effects.
- A command that feeds a port's outcome back is past tense (`Sent`, `Inserted`, `InsertFailed`); success and failure are separate commands, not a flag; the shell keeps the error value and returns it.
- A file named for what it holds respects number: a file of many effects is `effects.go`, of many results `results.go`, of many commands `commands.go`; a file for one type takes that type's name in the singular (`shell.go`, `executor.go`).
- The sealed union of what the machine hands back is `Return`, in `results.go`.

## Functions

- Mode flags and option structs become two types behind one small interface, chosen at construction.

## Layout

- Package documentation lives in `doc.go`, which holds the package doc comment and the `package` clause and nothing else. No other file in the package has a package comment.
- File order is core's. Package-level variables include the interface checks (`var _ Reader = (*File)(nil)`). A constructor is `New`, `new` or any function whose job is to build one type.
- `handles.go` holds the handle types (each value a `Start...` method returns with `End(ctx)`, and facades such as `Ranges`), each followed by its methods; the shell methods that issue them stay in the shell's file.
- A type and every one of its methods live in one file, the file that declares the type. Never split a type's methods across files (`shell.go`, `shell_ranges.go`, `shell_route.go`). A file that outgrows its cap is split by extracting a type with one job into its own file, never by moving methods of the same type elsewhere.
- Blank lines separate the steps of a function:
    - before and after a `for` loop. A statement that sets the loop up (the start value it offsets from, the accumulator it fills, the value it ranges over) is part of the loop and stays directly above it; the blank line goes above that setup;
    - after the lock prologue: the `mu.Lock()` and `defer mu.Unlock()` pair is followed by a blank line when the body goes on;
    - after the closing brace of every `if`, `for`, `switch` or `select`, unless the next line is a closing brace, an `else`, or a `case`/`default` label;
    - before every block statement (`if`, `for`, `switch`, `select`, `go`, `defer`) that is not the first line of its block. The exceptions:
        - an `if` that tests a value assigned on the line directly above it (an error check, an `ok` from a lookup or assertion, a flag a call returned) stays attached to that line;
        - a `defer` that releases what the line directly above acquired stays attached (`mu.Lock()` then `defer mu.Unlock()`; `ctx, task := trace.NewTask(...)` then `defer task.End()`), and so does one that follows the acquiring call's error check; successive defers stay together;
    - before the final `return` of a body with more than two statements;
    - after a statement that spans more than one line (a call or assignment with a multi-line literal or argument list), unless the next line is a closing brace;
    - around a call into another component (a method called on a field of the receiver, such as a child machine or a port): a blank line before it and after it, with the checks of its result (`if err != nil`, a `check.Post` on what it returned, or a `check.Slow` block over what it returned) kept directly under it;
    - around a self-check (`m.verify()`, a `check.Slow(...)` block over the receiver's state, an assertion over the whole value): a blank line before and after;
    - between the steps of a function body: reading and removing state, calling a child, translating its effects, verifying, returning. Each step is one group; groups are separated by one blank line;
    - before a `var` declaration, unless it is the first line of its block (a function, `if`, `for`, `switch` case or `select` case body);
    - between successive related `if` statements. A call stays directly above the `if err != nil` that checks it; the blank line goes between one call-and-check and the next;
- A struct literal with fields spans multiple lines: one field per line, trailing comma.
- **Struct literals use keyed fields**, written in the order the struct declares them. Reorder the struct, and reorder its literals with it, keyed or not.
- **A row of a table test's case table may stay on one line** while it fits in 80 columns and every field is a plain value. A row wider than that, or one whose fields are built from nested expressions (a call such as `NewPoint(7, hash(1))`, a nested literal), is laid out one field per line: the vertical layout shows the symmetry between rows.
- Build a struct in one literal; assigning a field later (`x.y = ...`) is only for state that changes during the value's life.

## Packages and interfaces

- Components live under `internal/`. A component never imports the package that assembles it, and never imports another component's concrete type (enforce).
- Internal packages are insulated from the public API (enforce): no exported alias, field, signature, constant or variable names a type or value from an `internal/` package. An internal package that needs public data declares its own type for it, and the public package converts.
- Imports point inward (enforce): nothing under `x/internal/`, tests included, imports `x`. Needing a type from `x` is not a reason to move it inward or into a shared package: declare the value the internal package reads.
- The shell translates between its own types and its `internal/` subpackages' types (`blockfetch.Ports` takes a `blockfetch.Header`, not a `batches.Header`).
- Define an interface in the package that uses it, with only the methods that package calls, for one purpose.
- **A shell's external dependencies are its ports, the clock and logger included.** They arrive as one exported struct named `Ports` (never `Deps` or `Config`), the only dependency argument to `New`, which holds it once in a `ports` field and reaches each through it (`s.ports.Clock.Now()`). No dependency is copied into a field of its own. `Ports` and the consumer interfaces it names live in `ports.go`. Domain ports come first; system ports (`Clock`, `Logger`, the metrics `Registerer`, `Observer`) follow as a last block after a blank line. Never group the system ports into a shared struct embedded in every `Ports`: it hides which component uses which. Values that tune the component (an interval, a size) are not ports and stay separate parameters. No exported setters.
- **Aim for one method.** Two or three are fine when the consumer calls them together; the cap is 3. Compose wider contracts from small ones (`io.ReadWriter`), and don't split an interface already within the cap.
- **Accept interfaces, return concrete types.** No `IStore`, `StoreInterface` or `StoreImpl`; no interface mirroring a struct; no interface declared next to its only implementation "for mocking".
- An interface in an exported signature is exported and documented. Name single-method interfaces for the method (`Reader`, `Committer`), or a role noun where the `-er` form reads badly (`Sink`, `Source`); never `-erer`.
- Add an interface when a second implementation or a test fake needs it, not in advance.
- **New JSON code uses `encoding/json/v2`** in a module whose `go` line is 1.27 or later, in one `Marshal` or `Unmarshal` of a typed value or a map. Never put JSON together from strings or a buffer. An older module keeps `encoding/json`, and moving existing code over is a change of its own. Where v2 differs:
    - a nil slice or map is written as `[]` or `{}`, so no code is needed to make it non-nil;
    - a map's keys come in no fixed order. Pass `json.Deterministic(true)` when a reader, a diff or a test sees the order;
    - text that isn't valid UTF-8 and a repeated name are errors, and names match by exact case.
- **Reserve `reflect` for serialization and deserialization:** encoders, decoders and the struct-tag machinery behind them. Elsewhere it is allowed but a last resort. Prefer an interface, a type switch over a sealed set, generics, or code generation.

## Errors

- No `_ =` on an I/O error.
- **A non-nil error means every other result is indeterminate and is not used.** The caller reads no other result then, not even to log it, as a partial answer or as a default. The callee returns zero values with an error, and doesn't put work it did into the other results. An outcome the caller must act on, such as a partial batch or a state change that happened anyway, is a result, not an error. The one exception is a standard contract that says otherwise, such as `io.Reader`'s `n`; implement it as documented, and say so on the method.
- Wrap with `fmt.Errorf("load key %s: %w", id, err)`, using `%w`; no bare `return err`.
- Types holding secrets implement `String`, `GoString`, `Format`, `MarshalJSON` and `LogValue` to redact.
- `errors.Is(err, context.Canceled)` is a cancellation; `context.DeadlineExceeded` is a timeout.

## Untrusted input

- Parse into a typed value at the boundary (`parseLimit(string) (Limit, error)`).
- Bound reads with `http.MaxBytesReader` and `io.LimitReader`.
- SQL follows [`sql-guidelines`](../sql-guidelines/SKILL.md): placeholders through `QueryContext`, static query text, `rows.Close` and `rows.Err`.
- Peer and protocol limits: a `maxDepth` argument through every recursive decode; `conn.SetReadDeadline(clk.Now().Add(idle))` before each message; a per-peer `semaphore.Weighted` (`golang.org/x/sync/semaphore`) or bounded queue that stops the read loop when full; a per-peer `rate.Limiter` (`golang.org/x/time/rate`) on peer-triggered log lines beside a counter; `math/bits.Add64` and `Mul64`, or a comparison against the remaining length, before slicing with untrusted offsets; `crypto/subtle.ConstantTimeCompare` or `hmac.Equal` for secrets.
- `exec.Command(name, args...)`, never `sh -c`. User-named paths through `os.Root`. HTML through `html/template`.

## Concurrency

- `Lock`, `Unlock`, `RLock`, `RUnlock` and `TryLock` on a mutex are called only by methods of the type that declares it (enforce).
- Circular pointers include paths through map, slice and interface fields (enforce).
- `sync.Mutex` is an unexported field declared directly above the fields it protects, with a trailing `// protects a, b, c`. Exported methods take their own locks; no `...Locked` methods or "caller must hold" docs in the public API.
- Lock ranks are constants in one package.
- A leaf mutex is a plain `sync.Mutex` commented `// leaf: protects a, b`. Non-leaf locks get a trace region around their acquisition (see Observability).
- One `Lock` and `defer Unlock` per function, at the top of its critical section. No unlock inside a conditional, no `with(func())` helpers. A release around I/O is two methods: one locked method reads what the I/O needs, another applies the result.
- A compound condition over guarded state is a named method (`q.idle()`), not an inline `&&` chain.
- Channels: none exported as a field or package variable. A channel crosses a package boundary only as a direction-restricted value (`<-chan T`) that one side owns and closes. Every bounded channel states its full policy when full: block, drop or coalesce.
- A goroutine that can fail fatally runs in an `errgroup.Group` from `errgroup.WithContext` (`golang.org/x/sync/errgroup`): its first error cancels the group's context, stopping its siblings, and the owner returns `g.Wait()`'s error from `Close`.
- Every blocking operation selects on `ctx.Done()`. Timeouts use `context.WithTimeout`. Timers come from the injected clock and are stopped by their creator; no `time.Tick`.
- No `time.Sleep` in a component, not even for a backoff: select on the timer beside `ctx.Done()`.

## Lifecycle

Core's three lifecycle forms, in Go:

1. **Owns goroutines**: `Close(ctx context.Context) error`. After it, refused calls return `ErrClosed`; on `ctx.Done()` it cancels a second, abort context for in-flight I/O.
2. **Owns none**: `Start...` returns a value with `End(ctx)`.
3. **Caller-driven loop**: `Next(ctx context.Context) (T, error)`.

- No `Start` or `Run` after `New`.
- A field may be built lazily (`sync.Once`, first use) to keep the constructor tidy. Its comment says that it is lazy, what first builds it, and what it is before then.
- **Each field of `Ports` has a comment saying what the dependency is for and how it is expected to behave, and names every contract the type system does not enforce**: who closes it and when (the caller closes it after `Close` returns), whether it must be safe for concurrent use, whether it may block or must return promptly, whether it may be nil, and whether it must outlive the component.
- No `Seal`, `Stop` or `Shutdown` beside `Close`.

## Design patterns

- **Functional core, imperative shell**: a machine's effects are a sealed union, an interface annotated `//sumtype:decl` with an unexported marker method, one struct per effect, each documenting its delivery contract. The `gochecksumtype` linter then rejects a non-exhaustive switch. Inside a coordinator, each child's effects are translated by one method (`translatePinEffects`) that every input stepping that child calls; a dropped child effect goes through one named helper that says why and asserts what it drops. Machine-side helpers are named `translate*`, `record*` or `forward*`; `apply` is reserved for the shell's effect switch that performs effects. `View()` returns a value type with an `Equal(View) bool` method, which `go-cmp` uses. Inputs are commands in an internal package beside the machine (`internal/commands`): a struct of values per input with `Exec(m *state.Machine, now time.Time) (state.Result[R], error)` calling one machine method (`commands.Input[R]`); the shell passes them to one private `exec`, and handles call private shell methods.
- **Machine inputs return `(Result[R], error)` and are atomic.** On error it returns no effects and no return value, and a debug build asserts it: under `check.Slow`, the view taken before an input that returns an error equals the view after. A step that happened returns its effects and a nil error, even when the outcome is not the one asked for (a claim, a park); that outcome is its return value. The same holds for every command's `Exec` and for each child machine's input.
- **What the caller needs back is the step's return value, never an effect.** An input returns `state.Result[R]`, a struct of `Return R` and `Effects []Effect`: the return value is addressed to the caller, the effects to the shell, and the two never mix, so `Return` does not embed `Effect` and nothing scans an effect list for data. Inputs come in two disjoint sealed sets: `commands.Command` (`command()`), what a caller starts a run with, and `commands.Feedback` (`feedback()`), what a port's outcome is reported back as inside a run; a feedback input never starts a run. A `var _ Input[state.X] = X{}` table, with each input's `Command` or `Feedback` line, lists every input. Both kinds take one lock hold per input, with the same refusal assertion; what differs is who handles a refusal. `R` is the narrowest type that covers the step's outcomes: the struct itself when there is one outcome (`Sent` returns `Returned`); a sealed sub-union declared in `state` beside the machine method that produces it when there are several (`Begin` returns `Began`, implemented by `Preempted` and `Requested`), so the caller's exhaustive switch is checked by `gochecksumtype`; `state.None` when there is nothing to say. The member sets of sealed unions are disjoint by convention: a struct implements one sub-union, and an exception (such as `None`) needs a reason. The shell runs a command through `run(ctx, s, cmd) (R, error)`, constrained to `Input[R]` and `Command`, a free generic function (until the module's minimum Go version has generic methods): it executes under the lock, applies `Effects` with the lock released, and returns `Return`. There is no second error field beside it and no `answered` flag; an outcome that may not happen is a member of the return type or a field whose zero value says so. Where a port's outcome is fed back as a follow-up command, the feedback inputs are consumed by one exhaustive switch over `Feedback` that executes each with its concrete type, so each follow-up's return value is typed where it is handled, with no erasure and no cast. An effect type has one meaning; a grant that wakes another waiter is an effect, the requester's own grant is its return value.
- **Diagrams**: the package `README.md` holds a `stateDiagram-v2` for each machine (inputs as transition labels, effects after a `/`) and a `sequenceDiagram` for each shell (lock held shown with `rect` or a note; `Close(ctx)` shown as refuse, cancel and wait, return); `doc.go` links to it.
- **Handles**: a small value with a pointer to the shell that issued it and an `End(ctx context.Context)` method; every handle's `End` has that one shape, so handles conform to one interface, and an `End` that does not use the context names it `_`. Neither the shell nor its machines keep a pointer to the handle; they track it by ticket, so there is no cycle. A function that needs the exclusion takes the handle as a parameter.
- A handle's idempotent `End` usually comes from a `sync.Once` behind a pointer the copies share.
- **Strategy by descriptor**: a `switch` on a variant (version, era, backend) inside logic becomes a descriptor struct per variant with function fields.
- **Broadcast wake**: one `chan struct{}` field replaced under the lock and closed after `Unlock`; a waiter reads its condition and the channel in one locked method, then selects on it with `ctx.Done()`.
- **Wait set**: a small type holding `map[key]` entries of a channel and a woken flag, with no mutex of its own (its owner calls it under the owner's lock): `park(k) <-chan struct{}`, `wake(k) chan struct{}` (closed by the owner after `Unlock`), `withdraw(k)`, each asserting the key's state with `check`. The waiter selects on its channel with `ctx.Done()` and withdraws through the owner's normal input on cancellation.
- **Snapshot publication**: an `atomic.Pointer[T]` to an immutable value, stored after the change commits; a reader that acts on it rechecks its version.
- **Generations**: a `gen uint64` under the owner's lock, bumped by every invalidation; a release around I/O reads it first and applies its result only if it still matches.
- **Transactional outbox**: post-commit steps written in the same database transaction as the change, drained in order and cleared one by one.
- **Publish and subscribe**: events are facts.

## Time

- The clock is a port: each package declares its own consumer `Clock` interface with only the methods it calls, from `Now`, `NewTimer` and `AfterFunc`, and takes it as the `Clock` field of `Ports`.
- One system implementation and one hand-driven fake live in a shared internal `clock` package. Only `_test.go` files import the fake (enforce).
- Components never call `time.Now`, `time.NewTimer`, `time.AfterFunc` or `time.After` directly (enforce). Machines take `now time.Time` as an argument.
- Tests of goroutines, waits and shutdown run inside `testing/synctest`, with timeouts driven by the fake clock.

## Assertions

A small `check` package, gated by a `debug` build tag:

- `check.Pre(ok bool, what string)` and `check.Post(ok bool, what string)` panic with the component and method name when `ok` is false in debug builds. The argument is evaluated in every build, so pass only a comparison or two.
- `check.Slow(fn func())` runs `fn` only with the tag; without it `Slow` is empty and inlines away, callback and all. Anything that iterates, allocates, calls a method or does I/O goes inside `check.Slow(func() { ... })`.
- An expensive condition, alone or several sharing one computation, is a `check.Pre`/`check.Post` inside `check.Slow`: one form for every slow check.
- A helper that relies on its caller's lock: first, split the guarded fields into a state type reachable only inside a critical-section method, so the lock is a type fact. Where that does not fit, assert `check.Held(&mu)` and name the intended acquisition site in a comment on that line (`// acquired in Deliver or Timeout`), not in the call.
- `check.Held` proves only that some goroutine holds the lock (either mode of an `RWMutex`), never the caller, so there is no `NotHeld` or read-hold variant. "Must not hold" stays a comment, enforced by the lock order and by review or a model.
- Tests, the race job and test environments build with the tag; release builds do not.

## Observability

Logging:

- Log with `log/slog` key-value attributes; take a `*slog.Logger` as the `Logger` field of `Ports`, and attach the component in `New` (`p.Logger.With("component", "writer")`).
- Durations as `time.Duration` rounded (`1.42s`), bytes formatted (`12 MiB`), ratios as percentages. Convert a `float64` before logging so `slog` never prints `1.2582912e+07`.

Metrics use Prometheus (`github.com/prometheus/client_golang`):

- Each component takes a `prometheus.Registerer` as a field of its `Ports` and registers through `promauto.With(reg)`; no `promauto.New...` or `prometheus.MustRegister` on the default registry outside `main`.
- Names are `snake_case`, prefixed by the component, with the base unit and type suffix: `writer_commits_total`, `writer_commit_duration_seconds`, `writer_queued_batches`.
- Label values come from constants in the package.
- Histograms set `Buckets` explicitly (`prometheus.ExponentialBuckets`).
- `testutil.ToFloat64` is for tests only.
- A deprecated metric's `Help` starts `Deprecated: use <new>.`; a test compares the registered names against a committed list that only grows until a deprecation entry allows a removal.

Traces:

- `runtime/trace`: a task per logical operation crossing goroutines, a region per stage, a region around each non-leaf lock acquisition, `trace.Log` for the job kind at shared resources. Pass the task's context to every goroutine working on the operation.
- Task and region names are constants in one package. End regions with `defer` or `trace.WithRegion` so an early return cannot leave one open.
- A region starts and ends on the same goroutine; work handed to another goroutine gets its own region there, under the same task's context.
- No task per item inside a hot loop: one task per operation (a block chunk, a request), regions for its stages. No region around a leaf lock or a cheap step.

## Comments

- Doc comments on every exported identifier.
- In a doc comment, paragraphs are separated by a bare `//` line and a list item is `// - item`.
- **Every constant has a comment, exported or not:** what it represents (its unit, and the quantity it bounds or names) and what it is for, including why it has this value when the value was chosen rather than given. In a `const ( ... )` block of one enumeration, the block's comment says what the set is and each value says what it means.
- **Every interface method has a comment stating the behaviour an implementation must provide**: what it returns or does, its errors, and whether it may block, must be safe for concurrent use, or may be called again after it fails. It also names any out-of-band requirement on the caller that the signature does not show: a lock the caller holds, an order of calls, who closes or releases what is returned, what the caller must not do with a returned value.
- **Comment each step** (core's why and "If <condition>, then <effect>, so that <goal>"): step group, child call, self-check, lock, loop, outcome-changing branch. One line, two at most. Write "so that", not "in order to". The goal names the real stake ("keys are never reused, so the map would grow without bound"). A body of one obvious step needs none.

## Testing

- Construct through `New...`, inject fakes (clock, sink, store), drive it, then `Close` and require a nil error.
- Table tests: a slice of named cases declared inside the test, each run with `t.Run(tt.name, ...)`.
- `defer goleak.VerifyNone(t)` (or the project's leak check) in each component test.
- No test-only access to unexported state: no `reflect`, `unsafe` or `go:linkname` to read another package's fields, and no exported backdoor that only tests call. Read what the test needs through the real read surface (a View or accessor that production code also uses), assert on observable effects, or move the test into the owning package.
- Each machine gets a table test per input, a `pgregory.net/rapid` state-machine test against a small reference model in the test, and a native fuzz target whose seed corpus emits every effect at least once.
- Never commit a mutation proof's mutation. `go test -overlay <file.json>` builds the test with a mutated copy of a source file and leaves the tree untouched; the JSON is `{"Replace":{"<file in the tree>":"<mutated copy>"}}`. It does not change a file that a test reads while it runs.
- Assert an error with `require.ErrorIs` or `require.ErrorAs`, or with `require.ErrorContains` where there is no sentinel. `require.Error` alone is for a call with one way to fail.
- A run that expects rapid failures passes `-rapid.nofailfile`, then checks `git status`: a failing rapid test otherwise writes a file under `testdata/rapid/`.
- Listen on `127.0.0.1:0`, pass the `net.Listener` to the code under test, dial `ln.Addr().String()`. `httptest.NewServer` for HTTP.
