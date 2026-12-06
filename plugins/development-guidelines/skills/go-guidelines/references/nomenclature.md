# Go nomenclature

Go-specific terms used by [SKILL.md](../SKILL.md) and its examples. Language-neutral terms (port, shell, effect, handle, refusal, Bug config, ...) are in the [core nomenclature](../../core-guidelines/references/nomenclature.md), in the same format: term and aliases, meaning here, where it appears, sources. **House term** marks a word the guidelines coin or narrow.

## Packages and layout

- **Internal package** (`internal/`). A package under a directory named `internal` can be imported only by code in the tree rooted at that directory's parent. Components live under `internal/`, and a package's exported API never names a type from its own internal subpackages. Where: [Packages and interfaces](../SKILL.md#packages-and-interfaces-examples). Refs: [Go 1.4 release notes][go14internal]; [Organizing a Go module][golayout].
- **`doc.go`.** The file that holds the package doc comment and the `package` clause and nothing else. Where: [Layout](../SKILL.md#layout-examples).
- **`handles.go`.** *House term.* The file holding a shell's handle types and their methods. Where: [Layout](../SKILL.md#layout-examples).
- **`ports.go`, `Ports`.** *House terms.* The file holding a shell's `Ports` struct and the consumer interfaces it names. `Ports` carries every external dependency, the clock and logger included; `New` takes it and the shell holds it once in a `ports` field. Never named `Deps` or `Config`. Where: [Packages and interfaces](../SKILL.md#packages-and-interfaces-examples); [example](examples/interfaces.md#ports). Refs: see *Port* in the core nomenclature.
- **Type alias.** `type Old = pkg.New`: a second name for the same type, used to keep an exported name working after a move, marked `Deprecated:`. Where: [Naming](../SKILL.md#naming-examples). Refs: [Go spec: Alias declarations][goalias].
- **Interface satisfaction check.** `var _ Reader = (*File)(nil)`: a compile-time assertion that a type implements an interface, declared with the package variables. Where: [Layout](../SKILL.md#layout-examples).
- **Accept interfaces, return concrete types.** The Go form of consumer-declared interfaces: no `IStore`, `StoreImpl` or interface mirroring its only implementation. Where: [Packages and interfaces](../SKILL.md#packages-and-interfaces-examples). Refs: [Go Code Review Comments: Interfaces][gocrc].

## Machines and effects in Go

- **`//sumtype:decl`, `gochecksumtype`.** The comment that marks a sealed interface as a sum type, and the linter that then rejects a type switch over it that misses a variant without a `default`. Where: [Design patterns](../SKILL.md#design-patterns-examples). Refs: [go-check-sumtype][sumtype].
- **Marker method.** An unexported method (`effect()`) that only the package's own types implement, sealing the interface. Where: [Design patterns](../SKILL.md#design-patterns-examples).
- **`Exec`, `exec`, `do`, `run`, `apply`.** *House terms.* A command's `Exec` steps the machine; the shell's private `exec` runs a command under the lock, `do` and `run` are the entries that lock, execute, unlock and apply, and `apply` is the effect switch. `run` also returns the caller's `result`. `eval` is not used. Where: [Naming](../SKILL.md#naming-examples); [Design patterns](../SKILL.md#design-patterns-examples).
- **`translate*`, `record*`, `forward*`.** *House terms.* Name prefixes for machine-side helpers that turn child effects into the parent's; `apply` is reserved for the shell. Where: [Design patterns](../SKILL.md#design-patterns-examples).
- **`View` and `Equal`.** A machine's view is a value type with `Equal(View) bool`, which `go-cmp` uses for comparison. Where: [Design patterns](../SKILL.md#design-patterns-examples). Refs: [go-cmp `Equal`][gocmp].

## Concurrency and lifecycle

- **Leaf mutex.** A plain `sync.Mutex` commented `// leaf: protects a, b`; nothing under it blocks, locks or reaches a port. Where: [Concurrency](../SKILL.md#concurrency-examples). Refs: [`sync.Mutex`][gomutex].
- **`...Locked` function.** A function that relies on its caller holding a lock. Banned from public API; inside a package the lock is made a type fact or asserted with `check.Held`. Where: [Concurrency](../SKILL.md#concurrency-examples).
- **Direction-restricted channel.** `<-chan T` or `chan<- T`: the only form in which a channel crosses a package boundary, owned and closed by one side. Where: [Concurrency](../SKILL.md#concurrency-examples).
- **`errgroup`.** `golang.org/x/sync/errgroup`: a group of goroutines whose `WithContext` context is cancelled at the first error, which `Wait` returns. The Go form of a group for tasks that can fail fatally. Where: [Concurrency](../SKILL.md#concurrency-examples). Refs: [errgroup][errgroup].
- **`context.Canceled`, `context.DeadlineExceeded`.** A cancellation (never logged) and a timeout (a failure). Where: [Errors](../SKILL.md#errors-examples). Refs: [`context`][gocontext]; [Go blog: Context][goblog-context].
- **Consumer `Clock`, fake clock.** Each package declares a `Clock` interface with only the methods it calls; one system implementation and one hand-driven `Fake` live in a shared internal `clock` package, imported only by tests. The clock is a port, a field of `Ports`. Where: [Time](../SKILL.md#time-examples).
- **`atomic.Pointer`.** The Go form of snapshot publication: an atomically swapped pointer to an immutable value. Where: [Design patterns](../SKILL.md#design-patterns-examples). Refs: [`sync/atomic`][goatomic].
- **`os.Root`.** A directory handle that confines opened paths beneath it, refusing `..`, absolute paths and escaping symlinks. Where: [Untrusted input](../SKILL.md#untrusted-input-examples). Refs: [`os.Root`][goosroot].
- **`semaphore.Weighted`, `rate.Limiter`.** Per-peer quota and log-rate limits. Where: [Untrusted input](../SKILL.md#untrusted-input-examples). Refs: [semaphore][gosem]; [rate][gorate].
- **Happens-before.** The Go memory model's ordering between events in different goroutines; a wake closed after `Unlock` and received by a waiter is such an edge. Not a term of the rules, but the reason a flaky test is fixed by synchronising on an event rather than by sleeping. Refs: [The Go Memory Model][gomem].
- **Race detector** (`-race`). The runtime instrumentation that reports data races; unit test packages are held to a time and memory budget under it. Where: core [Testing](../../core-guidelines/SKILL.md#testing). Refs: [Data Race Detector][gorace].

## Tools and libraries

- **`check` package, `debug` build tag.** *House terms.* A small assertion package whose `Pre`, `Post`, `Held` and `Slow` act only in builds with the `debug` tag (a `//go:build debug` constraint) and compile to nothing otherwise. Where: [Assertions](../SKILL.md#assertions-examples). Refs: [Build constraints][gobuild].
- **`check.Slow`.** Runs its callback only with the tag; without it the empty function and callback inline away. Any check that iterates, allocates or calls a method goes inside. Where: [Assertions](../SKILL.md#assertions-examples).
- **`check.Held`.** Asserts that some goroutine holds a lock, using `TryLock`; it cannot tell which goroutine, so there is no `NotHeld`. Where: [Assertions](../SKILL.md#assertions-examples).
- **`log/slog`.** The standard structured logger; a `*slog.Logger` is a port, with the component attribute added by `New`. Where: [Observability](../SKILL.md#observability-examples). Refs: [`log/slog`][goslog].
- **`promauto.With(reg)`, `prometheus.Registerer`.** Registration of a component's metrics on a registry it is given, never on the process default. Where: [Observability](../SKILL.md#observability-examples). Refs: [promauto][promauto].
- **`runtime/trace` task and region.** A task is one logical operation across goroutines; a region is one stage on one goroutine. Where: [Observability](../SKILL.md#observability-examples). Refs: [`runtime/trace`][gotrace].

## Testing

- **Table test, `t.Run`.** A slice of named cases declared inside the test, each run as a subtest. Where: [Testing](../SKILL.md#testing-examples). Refs: [Go wiki: TableDrivenTests][gotable]; [Subtests][gosubtests].
- **`testing/synctest`, bubble.** `synctest.Test` runs a function and the goroutines it starts in an isolated bubble with a fake clock that advances only when every goroutine in it is durably blocked; `synctest.Wait` waits for that. The guidelines' deterministic-time bubble. Where: [Time](../SKILL.md#time-examples). Refs: [`testing/synctest`][gosynctest]; [Neil 2025][goblog-synctest].
- **`goleak`.** `defer goleak.VerifyNone(t)` fails a test that leaves goroutines running. Where: [Testing](../SKILL.md#testing-examples). Refs: [goleak][goleak].
- **rapid, `T.Repeat`, `-rapid.nofailfile`.** `pgregory.net/rapid` is a property-based testing library; `T.Repeat` runs a random sequence of named actions (a state-machine test), and `-rapid.nofailfile` stops a failing run writing under `testdata/rapid/`. Where: [Testing](../SKILL.md#testing-examples). Refs: [rapid][rapid].
- **Native fuzz target, seed corpus.** A `FuzzXxx(f *testing.F)` function; `f.Add` and files under `testdata/fuzz/<Name>` form the seed corpus. Under plain `go test` only the seeds run. Where: [Testing](../SKILL.md#testing-examples). Refs: [Go fuzzing][gofuzz]; [`testing`: Fuzzing][gotestingfuzz].
- **Port-0 listener.** `net.Listen("tcp", "127.0.0.1:0")`, then `ln.Addr()` for the chosen port. Where: [Testing](../SKILL.md#testing-examples).

## References

Each link was checked at that address. Neil, D. "Testing concurrent code with testing/synctest." The Go Blog, 19 February 2025.

[errgroup]: https://pkg.go.dev/golang.org/x/sync/errgroup
[go14internal]: https://go.dev/doc/go1.4#internalpackages
[goalias]: https://go.dev/ref/spec#Alias_declarations
[goatomic]: https://pkg.go.dev/sync/atomic#Pointer
[goblog-context]: https://go.dev/blog/context
[goblog-synctest]: https://go.dev/blog/synctest
[gobuild]: https://pkg.go.dev/cmd/go#hdr-Build_constraints
[gocmp]: https://pkg.go.dev/github.com/google/go-cmp/cmp#Equal
[gocontext]: https://pkg.go.dev/context
[gocrc]: https://go.dev/wiki/CodeReviewComments#interfaces
[gofuzz]: https://go.dev/doc/security/fuzz/
[golayout]: https://go.dev/doc/modules/layout
[goleak]: https://github.com/uber-go/goleak
[gomem]: https://go.dev/ref/mem
[gomutex]: https://pkg.go.dev/sync#Mutex
[goosroot]: https://pkg.go.dev/os#Root
[gorace]: https://go.dev/doc/articles/race_detector
[gorate]: https://pkg.go.dev/golang.org/x/time/rate
[gosem]: https://pkg.go.dev/golang.org/x/sync/semaphore
[goslog]: https://pkg.go.dev/log/slog
[gosubtests]: https://pkg.go.dev/testing#hdr-Subtests_and_Sub_benchmarks
[gosynctest]: https://pkg.go.dev/testing/synctest
[gotable]: https://go.dev/wiki/TableDrivenTests
[gotestingfuzz]: https://pkg.go.dev/testing#hdr-Fuzzing
[gotrace]: https://pkg.go.dev/runtime/trace
[promauto]: https://pkg.go.dev/github.com/prometheus/client_golang/prometheus/promauto
[rapid]: https://pkg.go.dev/pgregory.net/rapid
[sumtype]: https://github.com/alecthomas/go-check-sumtype
