# Go examples

Do and Don't pairs for each rule in [SKILL.md](../SKILL.md), one file per topic. Identifiers are illustrative.

- [Scope of a change](examples/scope.md): commit structure: refactor apart from behaviour, surgical fixes, planned refactors.
- [Naming, functions and results](examples/naming.md): package-qualified names, verbs for work, type aliases, guard clauses, modes chosen at construction, composite results.
- [Size caps](examples/size.md): the Do for a blocked cap (factor out a type with one job) and the dodges that defeat a cap.
- [Layout and comments](examples/layout.md): doc.go, file order, var blocks, blank lines, comment spacing, struct literals and building, field comments, exported fields, constants, comments and spec links.
- [Interfaces and pure computation](examples/interfaces.md): consumer-declared interfaces, method contracts, role names, own API, `Ports`, pure functions apart from I/O.
- [Errors and untrusted input](examples/errors-and-input.md): wrapping, results with an error, secrets, cancellation, typed boundary values, confined paths, peer limits.
- [Concurrency](examples/concurrency.md): locks, lock ownership, lock order, lock scope, atomics, channels, goroutine failure, interruptible sleep.
- [Lifecycle](examples/lifecycle.md): New and Close(ctx), one shutdown deadline, port contracts, lazy fields, handles, injected clocks.
- [Design patterns](examples/patterns.md): effects, commands, refusals, answers, broadcast wake, wait set, snapshots, generations, outbox, publish and subscribe, descriptors.
- [Diagrams](examples/diagrams.md): state and sequence diagrams in a package README.md.
- [Assertions](examples/assertions.md): the check package, slow checks, lock-held checks.
- [Logging, metrics and traces](examples/observability.md): slog, Prometheus metrics and runtime/trace tasks and regions.
- [Testing](examples/testing.md): component tests, table tests, property and fuzz tests, mutation proofs, port-0 listeners.
