# Go examples: Size caps

Do and Don't pairs for the rules in [SKILL.md](../../SKILL.md); the [index](../examples.md) lists every topic. Identifiers are illustrative.

## Size caps

Do: when a cap blocks a change, factor the behaviour out into a type with one job. Here a peer's retry bookkeeping becomes its own value, and the peer calls it.

```go
// backoff is one peer's retry schedule.
type backoff struct {
	// failures counts attempts since the last success.
	failures int

	// first is the delay after the first failure; each failure doubles it.
	first time.Duration

	// limit caps the delay.
	limit time.Duration
}

// fail records a failure and returns the delay before the next attempt.
func (b *backoff) fail() time.Duration {
	b.failures++

	return min(b.first<<(b.failures-1), b.limit)
}

// succeed resets the schedule.
func (b *backoff) succeed() {
	b.failures = 0
}
```

```go
func (p *Peer) redial(ctx context.Context) error {
	if err := p.pause(ctx, p.retry.fail()); err != nil {
		return err
	}

	return p.dial(ctx)
}
```

Each dodge below meets the number and misses the point. None is a substitute for the Do above.

Don't: count a dependency bundle as one dependency to beat the cap. `Ports` is how dependencies arrive ([ports](interfaces.md#ports)), but each field counts: this component still has nine dependencies, and calling it one argument hides that from review.

```go
// Ports is everything Writer needs, so New takes one argument.
type Ports struct {
	Store   Store
	Clock   Clock
	Sink    Sink
	Index   Index
	Cache   Cache
	Peers   Peers
	Fees    Fees
	Metrics *Metrics
	Logger  *slog.Logger
}

func New(p Ports) *Writer
```

Don't: a grab-bag result struct, or out-parameters, to beat the result count. Unrelated outputs mean the function does several jobs; the struct names no one thing.

```go
type loadResult struct {
	Entry   Entry
	Hit     bool
	Evicted []string
	Err     error
}

func (c *Cache) load(key string) loadResult
func (c *Cache) load2(key string, hit *bool, evicted *[]string) (Entry, error)
```

Don't: embedding, or a sub-struct that holds the same methods, to beat a method cap. Embedded methods are promoted, so `Peer` still offers all 26, and moving methods one level down splits no job.

```go
type Peer struct {
	peerIO   // 14 methods
	peerSync // 12 methods
}
```

Don't: closures, or positional `step1`/`step2` helpers sharing one mutable struct, to beat length or depth. It is still one function: every helper reads and writes all of the shared state, so none can be read, tested or reused alone.

```go
func (s *Sync) run(ctx context.Context) error {
	var r runState

	if err := s.step1(ctx, &r); err != nil {
		return err
	}

	return s.step2(ctx, &r)
}
```

Don't: bigger files to beat the files-per-package cap. The package still does as much; each file now holds several jobs.

```text
peer/all.go   4,100 lines, merged from nine files to stay under 25 per package
```

Don't: hoist a test's case table into a package variable to beat the length cap. The table's data lines already do not count, and a package variable is shared by every test in the package, which any of them can change.

```go
var feeTests = []struct {
	name string
	size int
	want uint64
}{
	// ...
}
```

Don't: a toggle method to merge two operations into one call. The call's meaning now depends on what was called before it.

```go
func (q *Queue) SetDraining(on bool)

func (q *Queue) Admit(r Request) []Effect // refuses or queues, depending on SetDraining
```

Don't: inline a helper into its callers to beat a method count. The logic is now in two places, the callers grew, and the job count is unchanged.

```go
func (q *Queue) Tick(now time.Time) []Effect {
	// expire, copied from Deliver
	for len(q.waiting) > 0 && q.waiting[0].deadline.Before(now) {
		// ...
	}

	// ...
}
```
