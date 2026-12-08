---
name: go-guidelines
description: Go coding rules for writing, refactoring or reviewing Go code - naming, size caps, layout (doc.go, file order, var blocks, blank lines, struct literals, field comments), interfaces, packages, results, pure vs I/O, error wrapping, slog, secrets, untrusted input and peer limits, mutexes and lock scope, channels, goroutine failure (errgroup), lifecycle (New, one Close(ctx)), sealed effect unions, injected clocks, interruptible sleeps and synctest, debug assertions with a check package and build tag, Prometheus metrics, runtime/trace, doc comments, table, rapid and fuzz tests, mutation proofs, port-0 listeners. Use before writing or reviewing any .go file, together with core-guidelines.
---

# Go guidelines

Go applications of `core-guidelines`, plus Go-only rules. Every rule has a Do and Don't example in [references/examples.md](references/examples.md); read the section that matches the code in hand. Examples use a `check` package, a `debug` build tag and Prometheus; substitute the project's equivalents. Go-specific terms are defined in the [Go nomenclature](references/nomenclature.md), the rest in the [core nomenclature](../core-guidelines/references/nomenclature.md).

## Naming ([examples](references/examples/naming.md#naming))

- The package name is part of the identifier: `cache.Store`, not `cache.CacheStore` or `CacheEntryStorageManager`.
- Package names are one word: no `util`, `common`, `core`, and no mashed compounds (`connpool`).
- Let the parameter type speak so the variable stays short: `Put(e Entry)`.
- A method named for a critical section replaces an inline lock, defer and closure block.
- An exported type that moves keeps its old name through a type alias, marked `Deprecated:` ([examples](references/examples/naming.md#type-aliases)).
- Commands are executed (`Exec`, the shell's `exec`); effects are applied (the shell's `apply`). `eval` is not used for effects.
- A command that feeds a port's outcome back to the machine is named in the past tense for what happened (`Sent`, `Inserted`, `InsertFailed`), never for the reaction the shell expects (`RecoverFailedInsert`, `ReleaseBatch`): the machine decides the response. Success and failure are separate commands, not one command with a flag; the machine gets the fact, and the shell keeps the error value and returns it.
- A file named for what it holds respects number: a file of many effects is `effects.go`, of many results `results.go`, of many commands `commands.go`; a file for one type takes that type's name in the singular (`shell.go`, `executor.go`).
- What the machine hands back to a caller is a return value: the sealed union is `Return`, in `results.go`, and `Result[R]` bundles it with the step's effects. An input names what it returns through its `Exec` signature, `commands.Input[R]`; a caller's input is also a `commands.Command`, a port's outcome a `commands.Feedback`.

## Functions ([examples](references/examples/naming.md#functions))

- Guard clauses keep the happy path at one level.
- Mode flags and option structs become two types behind one small interface, chosen at construction.
- A `switch` on a variant inside logic becomes a descriptor per variant (see Design patterns).
- No function returns three or more results; return a struct ([examples](references/examples/naming.md#results)).

## Size ([examples](references/examples/size.md#size-caps))

- The core size caps apply to every function, test functions included. A table test's case table does not count toward the length cap; keep it inside the test function, never in a package variable.
- A cap that blocks a change is met by factoring the behaviour out into a type with one job, never by the dodges core lists (a dependency bundle counted as one dependency, though every domain-port field of `Ports` counts, a grab-bag result, embedding, closures or `step1`/`step2` helpers, bigger files, toggle methods, inlining).

## Layout ([examples](references/examples/layout.md#layout))

- Package documentation lives in `doc.go`, which holds the package doc comment and the `package` clause and nothing else. No other file in the package has a package comment ([examples](references/examples/layout.md#package-documentation)).
- A file declares, in this order ([examples](references/examples/layout.md#file-order)):
    1. constants, exported then unexported;
    2. package-level variables, exported then unexported, including the checks that a type satisfies an interface (`var _ Reader = (*File)(nil)`);
    3. type aliases;
    4. interfaces;
    5. exported types, each followed by its `New` constructor and then its methods;
    6. unexported types, each followed by its `new` constructor and then its methods;
    7. free functions, except constructors: a free constructor (`New`, `new`, or any function whose job is to build one type) sits directly after its type's declaration, before the type's methods, never with the free functions.
  One type's methods are never interwoven with another's, so that the reader finds a type's whole behaviour under its declaration.
- A shell's handle types (each value a `Start...` method returns with an `End(ctx)`, and each facade such as `Ranges` that the shell hands out) live together in `handles.go`, each followed by its methods, so that a reader knows where to find them. The shell's methods that issue them stay in the shell's file.
- A type and every one of its methods live in one file, the file that declares the type, so that a reader who opens the type's file finds all of its behaviour. Never split a type's methods across files (`shell.go`, `shell_ranges.go`, `shell_route.go`). A file that outgrows its cap is split by extracting a type with one job into its own file, never by moving methods of the same type elsewhere.
- Two or more successive `var` declarations become one `var ( ... )` block ([examples](references/examples/layout.md#var-blocks)).
- Blank lines separate the steps of a function, so a reader sees where one task ends and the next begins ([examples](references/examples/layout.md#blank-lines)):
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
    - between the steps of a function body: reading and removing state, calling a child, translating its effects, verifying, returning. Each step is one group; groups are separated by one blank line ([examples](references/examples/layout.md#blank-lines));
    - before a `var` declaration, unless it is the first line of its block (a function, `if`, `for`, `switch` case or `select` case body);
    - between successive related `if` statements. A call stays directly above the `if err != nil` that checks it; the blank line goes between one call-and-check and the next;
    - before every `//` comment inside a function body or struct, unless it is the block's first line ([examples](references/examples/layout.md#comment-spacing)).
- A struct literal with fields spans multiple lines: one field per line, trailing comma ([examples](references/examples/layout.md#struct-literals)).
- **Struct literals use keyed fields**, written in the order the struct declares them. A positional literal breaks or silently changes meaning when the struct's fields are reordered, and that forces test changes that could have been avoided. Reorder the struct, and reorder its literals with it, keyed or not.
- **A row of a table test's case table may stay on one line** while it fits in 80 columns and every field is a plain value. A row wider than that, or one whose fields are built from nested expressions (a call such as `NewPoint(7, hash(1))`, a nested literal), is laid out one field per line: the vertical layout shows the symmetry between rows ([examples](references/examples/testing.md#case-table-rows)).
- Compute every field first, then build the struct in one literal. Don't create a struct and then fill it in with `x.y = ...`; assigning a field later is for state that changes during the value's life, not for finishing construction ([examples](references/examples/layout.md#building-structs)).
- A struct's fields are all exported (plain data, no methods that guard them) or all unexported (behaviour through methods) ([examples](references/examples/layout.md#exported-fields)).
- Every struct field has a doc comment on the line directly above it, saying what the field holds and how it is used. The exception is a mutex, which keeps its `// protects a, b, c` comment at the end of its line ([examples](references/examples/layout.md#field-comments)).

## Packages and interfaces ([examples](references/examples/interfaces.md#interfaces))

- Components live under `internal/`. A component never imports the package that assembles it, and never imports another component's concrete type (enforce).
- A package's exported identifiers never mention a type from its own `internal/` subpackages, even when the package is itself under `internal/`: `blockfetch.Ports` takes a `blockfetch.Header`, not a `batches.Header`. The shell translates between its own types and its internal packages' types, so that a caller imports only the package, and a subpackage moved under `internal/` breaks no caller ([examples](references/examples/interfaces.md#own-api)).
- Define an interface in the package that uses it, with only the methods that package calls: 1 to 3, for one purpose.
- **A shell's external dependencies are its ports, the clock and logger included.** They arrive as one exported struct named `Ports` (never `Deps` or `Config`), the only dependency argument to `New`, which holds it once in a `ports` field and reaches each through it (`s.ports.Clock.Now()`). No dependency is copied into a field of its own, so a reader finds every port in one place and a test fakes them all through one value. `Ports` and the consumer interfaces it names live in `ports.go`. Domain ports come first; system ports (`Clock`, `Logger`, the metrics `Registerer`, `Observer`) follow as a last block after a blank line. Never group the system ports into a shared struct embedded in every `Ports`: that is a grab bag, and it hides which component uses which. Values that tune the component (an interval, a size) are not ports and stay separate parameters ([examples](references/examples/interfaces.md#ports)).
- **Aim for one method.** `io.Reader`, `io.Writer` and `io.Closer` each name one behaviour, so anything can satisfy them and a fake is a few lines. Two or three methods are fine when the consumer really calls them together; the cap is 3. Wider contracts are composed from small ones (`io.ReadWriter`, `io.ReadCloser`), never grown past the cap. Don't split an interface that already sits within the cap just to reach one method ([examples](references/examples/interfaces.md#one-method-interfaces)).
- **Accept interfaces, return concrete types.** No `IStore`, `StoreInterface` or `StoreImpl`; no interface mirroring a struct; no interface declared next to its only implementation "for mocking".
- An interface in an exported signature is exported and documented. Name single-method interfaces for the method (`Reader`, `Committer`), or a role noun where the `-er` form reads badly (`Sink`, `Source`); never `-erer`.
- Add an interface when a second implementation or a test fake needs it, not in advance.
- Pure functions apart from I/O ([examples](references/examples/interfaces.md#pure-computation)).
- **Reserve `reflect` for serialization and deserialization:** encoders, decoders and the struct-tag machinery behind them. Elsewhere it is allowed but a last resort: it trades compile-time checks for runtime panics, hides which fields and types a function touches, and survives a rename it should have broken. Prefer an interface, a type switch over a sealed set, generics, or code generation.

## Errors ([examples](references/examples/errors-and-input.md#errors))

- A function that does I/O returns `error`. No `panic`, no `_ =` on an I/O error, no log-and-continue.
- **A non-nil error means every other result is indeterminate and is not used.** The caller checks the error first and reads no other result when it is set: not to log it, not as a partial answer, not as a default. The callee returns zero values with an error, and doesn't put work it did into the other results. An outcome the caller must act on, such as a partial batch or a state change that happened anyway, is a result, not an error. The one exception is a standard contract that says otherwise, such as `io.Reader`'s `n`; implement it as documented, and say so on the method ([examples](references/examples/errors-and-input.md#results-with-an-error)).
- Wrap with `fmt.Errorf("load key %s: %w", id, err)`; `%w` keeps `errors.Is` and `errors.As` working. A bare `return err` loses which call failed.
- Types holding secrets implement `String`, `GoString`, `Format`, `MarshalJSON` and `LogValue` to redact.
- Never log an error that `errors.Is(err, context.Canceled)`: return it and stay quiet. `context.DeadlineExceeded` is a timeout and is logged or returned like any other failure ([examples](references/examples/errors-and-input.md#cancellation)).

## Untrusted input ([examples](references/examples/errors-and-input.md#untrusted-input))

- Parse into a typed value at the boundary (`parseLimit(string) (Limit, error)`).
- Bound reads with `http.MaxBytesReader` and `io.LimitReader`.
- SQL follows [`sql-guidelines`](../sql-guidelines/SKILL.md), whose examples are in Go: placeholders through `QueryContext`, static query text, `rows.Close` and `rows.Err`.
- Peer and protocol limits ([examples](references/examples/errors-and-input.md#peer-limits)): a `maxDepth` argument through every recursive decode; `conn.SetReadDeadline(clk.Now().Add(idle))` before each message; a per-peer `semaphore.Weighted` (`golang.org/x/sync/semaphore`) or bounded queue that stops the read loop when full; a per-peer `rate.Limiter` (`golang.org/x/time/rate`) on peer-triggered log lines beside a counter; `math/bits.Add64` and `Mul64`, or a comparison against the remaining length, before slicing with untrusted offsets; `crypto/subtle.ConstantTimeCompare` or `hmac.Equal` for secrets. A client-facing API makes these options where its project forbids default limits.
- `exec.Command(name, args...)`, never `sh -c`. User-named paths through `os.Root` ([examples](references/examples/errors-and-input.md#confined-paths)). HTML through `html/template`.

## Concurrency ([examples](references/examples/concurrency.md#locks))

- Only methods of the type that declares a mutex call `Lock`, `Unlock`, `RLock`, `RUnlock` or `TryLock` on it; `other.mu.Lock()` from another type's method is never allowed, in the same package or not (enforce). The owner offers a private method that takes the lock and does the operation ([examples](references/examples/concurrency.md#lock-ownership)).
- No circular pointers: no struct reaches itself through pointer, map, slice or interface fields; a child gets its owner's state as an argument, not a back-pointer (enforce) ([examples](references/examples/concurrency.md#lock-ownership)).
- `sync.Mutex` is an unexported field declared directly above the fields it protects, with `// protects a, b, c`. Exported methods take their own locks; no `...Locked` methods or "caller must hold" docs in the public API.
- Lock ranks are constants in one package, outermost first; a table test lists every program that takes more than one lock and checks it acquires in ascending rank ([examples](references/examples/concurrency.md#lock-order)).
- A leaf mutex is a plain `sync.Mutex` commented `// leaf: protects a, b`. Non-leaf locks get a trace region around their acquisition (see Observability).
- No `sync/atomic` in a type whose lock would do ([examples](references/examples/concurrency.md#atomics)).
- One `Lock` and `defer Unlock` per function, at the top of its critical section. No unlock inside a conditional, no `with(func())` helpers. A release around I/O is two methods: one locked method reads what the I/O needs, another applies the result ([examples](references/examples/concurrency.md#lock-scope)).
- A compound condition over guarded state is a named method (`q.idle()`), not an inline `&&` chain.
- Channels ([examples](references/examples/concurrency.md#channels)): none exported as a field or package variable. A channel crosses a package boundary only as a direction-restricted value (`<-chan T`) that one side owns and closes. Every bounded channel states its full policy when full: block, drop or coalesce.
- A goroutine that can fail fatally runs in an `errgroup.Group` from `errgroup.WithContext` (`golang.org/x/sync/errgroup`): its first error cancels the group's context, stopping its siblings, and the owner returns `g.Wait()`'s error from `Close`. A goroutine never logs a fatal error and returns on its own ([examples](references/examples/concurrency.md#goroutine-failure)).
- Never start a goroutine from a callback another component runs; enqueue work on the owner.
- Every blocking operation selects on `ctx.Done()`. Timeouts use `context.WithTimeout`. Timers come from the injected clock and are stopped by their creator; no `time.Tick`.
- Every sleep selects on `ctx.Done()` beside its timer, so shutdown never waits for it to run out. No `time.Sleep` in a component, not even for a backoff ([examples](references/examples/concurrency.md#interruptible-sleep)).

## Lifecycle ([examples](references/examples/lifecycle.md#lifecycle))

A component has one of three forms, chosen by what it owns:

1. **Owns goroutines**: `New` starts them. `Close(ctx context.Context) error` is the only shutdown method and follows the core [Close](../core-guidelines/SKILL.md#close) rule: refused calls return `ErrClosed`; it cancels the context its goroutines run under and waits on their join point; on `ctx.Done()` it cancels a second, abort context for in-flight I/O, logs what it still waits on, and keeps waiting.
2. **Owns none**: handles only (`Start...` returns a value with `End(ctx)`); no lifecycle methods.
3. **A loop its caller drives**: a blocking pull method, `Next(ctx context.Context) (T, error)`.

- No `Start` or `Run` after `New`: a constructed value is ready to use.
- A field may be built lazily (`sync.Once`, first use) to keep the constructor tidy. Its comment says that it is lazy, what first builds it, and what it is before then ([examples](references/examples/lifecycle.md#lazy-fields)).
- Every domain-port field of `Ports` (see Packages and interfaces) counts toward the dependency cap; system ports do not. **Each field has a comment saying what the dependency is for and how it is expected to behave, and names every contract the type system does not enforce**: who closes it and when (the caller closes it after `Close` returns), whether it must be safe for concurrent use, whether it may block or must return promptly, whether it may be nil, and whether it must outlive the component ([examples](references/examples/lifecycle.md#port-contracts)).
- No `Seal`, `Stop` or `Shutdown` beside `Close`: one call to manage. The top-level `Close` computes one deadline with `context.WithTimeout` and passes that context to every component's `Close`, producers first, timers and drivers last.

## Design patterns ([examples](references/examples/patterns.md#effects))

Go forms of the patterns in `core-guidelines` (catalogue: its `references/patterns.md`).

- **Functional core, imperative shell**: a machine's effects are a sealed union, an interface annotated `//sumtype:decl` with an unexported marker method, one struct per effect, each documenting its delivery contract; a case in the effect switch never branches on the effect's fields to pick a behaviour ([examples](references/examples/patterns.md#one-behaviour-per-effect)). The `gochecksumtype` linter then rejects a non-exhaustive switch. The shell handles every effect in one exhaustive type switch. Inside a coordinator, each child's effects are translated by one method (`translatePinEffects`) that every input stepping that child calls; a dropped child effect goes through one named helper that says why and asserts what it drops. Machine-side helpers are named `translate*`, `record*` or `forward*`; `apply` is reserved for the shell's effect switch that performs effects. `View()` returns a value type with an `Equal(View) bool` method, which `go-cmp` uses. Inputs are commands in an internal package beside the machine (`internal/commands`): a struct of values per input with `Exec(m *state.Machine, now time.Time) (state.Result[R], error)` calling one machine method (`commands.Input[R]`); the shell passes them to one private `exec`, and handles call private shell methods ([examples](references/examples/patterns.md#commands)).
- **Machine inputs return `(Result[R], error)` and are atomic.** An error means the machine refused the input: it changed no state and returns no effects and no return value. There is no partially applied state: a step either completes or is rejected. Every check that can reject comes before the first change, and a debug build asserts it: under `check.Slow`, the view taken before an input that returns an error equals the view after. A step that happened returns its effects and a nil error, even when the outcome is not the one asked for (a claim, a park); that outcome is its return value. The same holds for every command's `Exec` and for each child machine's input ([examples](references/examples/patterns.md#refusals)).
- **What the caller needs back is the step's return value, never an effect.** An input returns `state.Result[R]`, a struct of `Return R` and `Effects []Effect`: the return value is addressed to the caller, the effects to the shell, and the two never mix, so `Return` does not embed `Effect` and nothing scans an effect list for data. An input is `commands.Input[R]`, whose `Exec(m, now) (state.Result[R], error)` names what it returns. Inputs come in two disjoint sealed sets: `commands.Command` (`command()`), what a caller starts a run with, and `commands.Feedback` (`feedback()`), what a port's outcome is reported back as inside a run; a feedback input never starts a run. A `var _ Input[state.X] = X{}` table, with each input's `Command` or `Feedback` line, lists every input. Both kinds execute through the shell's one `exec`, one lock hold per input, with the same refusal assertion; what differs is who handles a refusal. `R` is the narrowest type that covers the step's outcomes: the struct itself when there is one outcome (`Sent` returns `Returned`); a sealed sub-union declared in `state` beside the machine method that produces it when there are several (`Begin` returns `Began`, implemented by `Preempted` and `Requested`), so the caller's exhaustive switch is checked by `gochecksumtype`; `state.None` when there is nothing to say. The member sets of sealed unions are disjoint by convention: a struct implements one sub-union, and an exception (such as `None`) needs a reason. The shell runs a command through `run(ctx, s, cmd) (R, error)`, constrained to `Input[R]` and `Command`, a free generic function because a method cannot take a type parameter (until the module's minimum Go version has generic methods): it executes under the lock, applies `Effects` with the lock released, and returns `Return`. A non-nil error makes the return value unusable: there is no second error field beside it and no `answered` flag; an outcome that may not happen is a member of the return type or a field whose zero value says so. Where a port's outcome is fed back as a follow-up command, the feedback inputs are consumed by one exhaustive switch over `Feedback` that executes each with its concrete type, so each follow-up's return value is typed where it is handled, with no erasure and no cast. An effect type has one meaning; a grant that wakes another waiter is an effect, the requester's own grant is its return value ([examples](references/examples/patterns.md#answers)).
- **Diagrams**: the package `README.md` holds a `stateDiagram-v2` for each machine (inputs as transition labels, effects after a `/`) and a `sequenceDiagram` for each shell (lock held shown with `rect` or a note; `Close(ctx)` shown as refuse, cancel and wait, return); `doc.go` links to it ([examples](references/examples/diagrams.md#diagrams)).
- **Handles**: a small value with a pointer to the shell that issued it and an `End(ctx context.Context)` method; every handle's `End` has that one shape, so handles conform to one interface, and an `End` that does not use the context names it `_`. Neither the shell nor its machines keep a pointer to the handle; they track it by ticket, so there is no cycle. Shutdown ends it as the core [Close](../core-guidelines/SKILL.md#close) rule says. A function that needs the exclusion takes the handle as a parameter ([examples](references/examples/lifecycle.md#handles)).
- A handle's `End` is idempotent and safe from any goroutine: copies share one release, usually a `sync.Once` behind a pointer the copies share, so `defer h.End(ctx)` after an explicit `h.End(ctx)` is harmless. Each handle type has a test that calls `End` twice and checks the issuer released once.
- **Ports and adapters**: interfaces declared in the consuming package, collected in one `Ports` struct in `ports.go`, passed to `New` and held once; no exported setters ([examples](references/examples/interfaces.md#ports)).
- **Strategy by descriptor**: a `switch` on a variant (version, era, backend) inside logic becomes a descriptor struct per variant with function fields ([examples](references/examples/patterns.md#descriptor)).
- **Broadcast wake**: one `chan struct{}` field replaced under the lock and closed after `Unlock`; a waiter reads its condition and the channel in one locked method, then selects on it with `ctx.Done()` ([examples](references/examples/patterns.md#broadcast-wake)).
- **Wait set**: a small type holding `map[key]` entries of a channel and a woken flag, with no mutex of its own (its owner calls it under the owner's lock): `park(k) <-chan struct{}`, `wake(k) chan struct{}` (closed by the owner after `Unlock`), `withdraw(k)`, each asserting the key's state with `check`. The waiter selects on its channel with `ctx.Done()` and withdraws through the owner's normal input on cancellation ([examples](references/examples/patterns.md#wait-set)).
- **Snapshot publication**: an `atomic.Pointer[T]` to an immutable value, stored after the change commits; a reader that acts on it rechecks its version ([examples](references/examples/patterns.md#snapshot-publication)).
- **Generations**: a `gen uint64` under the owner's lock, bumped by every invalidation; a release around I/O reads it first and applies its result only if it still matches ([examples](references/examples/patterns.md#generations)).
- **Transactional outbox**: post-commit steps written in the same database transaction as the change, drained in order and cleared one by one ([examples](references/examples/patterns.md#transactional-outbox)).
- **Publish and subscribe**: `Publish` after `Unlock`; events are facts; each `Subscribe` documents its full policy ([examples](references/examples/patterns.md#publish-and-subscribe)).
- **Single owner**: a pull method `Next(ctx context.Context) (T, error)` where the caller paces the loop.

## Time ([examples](references/examples/lifecycle.md#clock))

- The clock is a port: each package declares its own consumer `Clock` interface with only the methods it calls, from `Now`, `NewTimer` and `AfterFunc`, and takes it as the `Clock` field of `Ports`.
- One system implementation and one hand-driven fake live in a shared internal `clock` package. Only `_test.go` files import the fake (enforce).
- Components never call `time.Now`, `time.NewTimer`, `time.AfterFunc` or `time.After` directly (enforce). Machines take `now time.Time` as an argument.
- Tests of goroutines, waits and shutdown run inside `testing/synctest`, with timeouts driven by the fake clock.

## Assertions ([examples](references/examples/assertions.md#assertions))

A small `check` package, gated by a `debug` build tag:

- `check.Pre(ok bool, what string)` and `check.Post(ok bool, what string)` panic with the component and method name when `ok` is false in debug builds. The argument is evaluated in every build, so pass only a comparison or two.
- `check.Slow(fn func())` runs `fn` only with the tag; without it `Slow` is empty and inlines away, callback and all. Anything that iterates, allocates, calls a method or does I/O goes inside `check.Slow(func() { ... })`. It is a function, not a constant, so a slow check reads as a separate block and cannot be mistaken for, or mixed with, the logic around it ([examples](references/examples/assertions.md#slow-checks)).
- An expensive condition, alone or several sharing one computation, is a `check.Pre`/`check.Post` inside `check.Slow`: one form for every slow check.
- Slow checks never change state: release builds skip them.
- A helper that relies on its caller's lock: first, split the guarded fields into a state type reachable only inside a critical-section method, so the lock is a type fact. Where that does not fit, assert `check.Held(&mu)` and name the intended acquisition site in a comment on that line (`// acquired in Deliver or Timeout`), not in the call ([examples](references/examples/assertions.md#lock-held-checks)).
- `check.Held` is deliberately weak: a plain `sync.Mutex` has no owner, so it can only prove that some goroutine holds the lock (on an `RWMutex`, a read or a write hold), never that the caller does. For the same reason there is no `NotHeld` or read-hold variant: a failed `TryLock` cannot tell "I hold it" from "another goroutine holds it", so those would fire on correct code. "Must not hold" stays a comment, enforced by the lock order and by review or a model.
- Tests, the race job and test environments build with the tag; release builds do not.

## Observability ([examples](references/examples/observability.md#logging))

Logging ([examples](references/examples/observability.md#logging)):

- Log with `log/slog` key-value attributes; take a `*slog.Logger` as the `Logger` field of `Ports`, and attach the component in `New` (`p.Logger.With("component", "writer")`) ([examples](references/examples/observability.md#logging)).
- Durations as `time.Duration` rounded (`1.42s`), bytes formatted (`12 MiB`), ratios as percentages. Convert a `float64` before logging so `slog` never prints `1.2582912e+07`.
- What is logged, and when, follows the Errors section: never log a cancellation, never log and continue past an I/O error.

Metrics use Prometheus (`github.com/prometheus/client_golang`) ([examples](references/examples/observability.md#metrics)):

- Each component takes a `prometheus.Registerer` as a field of its `Ports` and registers through `promauto.With(reg)`; no `promauto.New...` or `prometheus.MustRegister` on the default registry outside `main`.
- Names are `snake_case`, prefixed by the component, with the base unit and type suffix: `writer_commits_total`, `writer_commit_duration_seconds`, `writer_queued_batches`.
- Label values come from constants in the package; a `*Vec` whose label could take a peer id, hash or address is a defect.
- Histograms set `Buckets` explicitly (`prometheus.ExponentialBuckets`), covering the range that matters.
- No code reads a metric (`testutil.ToFloat64` outside tests) to decide what to do.
- A renamed metric keeps its old name registered, with `Help` starting `Deprecated: use <new>.`, for at least one release; a test compares the registered names against a committed list that only grows until a deprecation entry allows a removal.

Traces ([examples](references/examples/observability.md#traces)):

- `runtime/trace`: a task per logical operation crossing goroutines, a region per stage, a region around each non-leaf lock acquisition, `trace.Log` for the job kind at shared resources. A task is the span of one operation: pass its context to every goroutine that works on it, so the trace groups their regions under it.
- Task and region names are constants in one package. End regions with `defer` or `trace.WithRegion` so an early return cannot leave one open.
- A region starts and ends on the same goroutine; work handed to another goroutine gets its own region there, under the same task's context.
- No task per item inside a hot loop: one task per operation (a block chunk, a request), regions for its stages. No region around a leaf lock or a cheap step; it only adds noise.

## Comments ([examples](references/examples/layout.md#comments))

- Doc comments on every exported identifier.
- **A comment over four lines is split into paragraphs**, separated by a bare `//` line, one idea each. Lists of cases, conditions or steps are bullet points, which gofmt renders as a list in a doc comment: `//   - item` (three spaces, dash, space). A comment is not a wall of text; prose about how a component works belongs in its `README.md` ([examples](references/examples/layout.md#long-comments)).
- **Every constant has a comment, exported or not:** what it represents (its unit, and the quantity it bounds or names) and what it is for, including why it has this value when the value was chosen rather than given. In a `const ( ... )` block of one enumeration, the block's comment says what the set is and each value says what it means ([examples](references/examples/layout.md#constants)).
- **Every interface method has a comment stating the behaviour an implementation must provide**: what it returns or does, its errors, and whether it may block, must be safe for concurrent use, or may be called again after it fails. It also names any out-of-band requirement on the caller that the signature does not show: a lock the caller holds, an order of calls, who closes or releases what is returned, what the caller must not do with a returned value ([examples](references/examples/interfaces.md#method-contracts)).
- **Each major block or statement in a function body gets a brief comment: why it has to happen, and to what end.** A step group, a child call, a self-check, a lock, a loop, a branch that changes the outcome. One line, two at most; never what the code already says. A comment on a conditional step reads "If <condition>, then <effect>, so that <goal>" ("so that", not "in order to": "order" reads as a sort order): what the step does, why only that branch does it, and the concrete consequence it prevents or achieves. The goal names the real stake ("keys are never reused, so the map would grow without bound"), not a restated outcome ("so none outlives both", "one entry per finished wait"). A body of one obvious step needs none ([examples](references/examples/layout.md#step-comments)).
- Every Mermaid diagram goes in the package's `README.md`, never in a doc comment: godoc does not render Mermaid, so a diagram in a comment is noise to every reader of the code. `doc.go` links to the README. This covers component structure, lock order and data flow as well as a machine's `stateDiagram-v2` and a shell's `sequenceDiagram`. The README changes in the same commit as the code it draws.
- Specification links name the section and a pinned version.

## Testing ([examples](references/examples/testing.md#testing))

- Construct through `New...`, inject fakes (clock, sink, store), drive it, then `Close` and require a nil error.
- Table tests: a slice of named cases declared inside the test, each run with `t.Run(tt.name, ...)` ([examples](references/examples/testing.md#table-tests)).
- `defer goleak.VerifyNone(t)` (or the project's leak check) in each component test.
- No package-level `var nowFunc = time.Now` seams; no `time.Sleep` to wait for an event.
- No test-only access to unexported state: no `reflect`, `unsafe` or `go:linkname` to read another package's fields, and no exported backdoor that only tests call. Read what the test needs through the real read surface (a View or accessor that production code also uses), assert on observable effects, or move the test into the owning package.
- Each machine gets a table test per input, a `pgregory.net/rapid` state-machine test against a small reference model in the test, and a native fuzz target whose seed corpus emits every effect at least once ([examples](references/examples/testing.md#property-tests)).
- Each invariant has a mutation proof: break the guard, see the named test fail, restore. Never commit the mutation ([examples](references/examples/testing.md#mutation-proof)).
- A run that expects rapid failures passes `-rapid.nofailfile`, then checks `git status`: a failing rapid test otherwise writes a file under `testdata/rapid/`.
- Listen on `127.0.0.1:0`, pass the `net.Listener` to the code under test, dial `ln.Addr().String()`. `httptest.NewServer` for HTTP ([examples](references/examples/testing.md#networking-tests)).
