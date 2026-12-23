---
name: go-examples-runtime
description: Do and Don't pairs for go-guidelines on locks, channels, goroutines, the check package, logs, metrics and traces. Use when Go code is concurrent or instrumented.
---

# Go examples: concurrency, assertions and observability

## Go examples: Concurrency

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

### Locks

Do:

```go
type Store struct {
	mu sync.Mutex // leaf: protects entries, hits

	// entries maps a key to its entry; Get and Put read and write it.
	entries map[string]Entry

	// hits counts Get calls that found their key, for the hit-rate metric.
	hits int
}

func (s *Store) Get(key string) (Entry, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()

	e, ok := s.entries[key]
	if ok {
		s.hits++
	}

	return e, ok
}
```

Don't: the lock leaks into the API, and nothing says what it guards.

```go
type Store struct {
	Mu      sync.Mutex
	Entries map[string]Entry
}

// GetLocked returns an entry. Caller must hold s.Mu.
func (s *Store) GetLocked(key string) Entry
```

### Lock ownership

Do: the owner's lock guards plain data, and the owner's private methods take it. The child holds no pointer back.

```go
// line is one connection's send order. Pool.mu guards it.
type line struct {
	// next is the lowest number whose call has not returned.
	next uint64
}

type Pool struct {
	mu sync.Mutex // protects lines

	// lines holds each open connection's send order, keyed by connection.
	lines map[ConnID]*line
}

// turn reports whether call n on id may be made now.
func (p *Pool) turn(id ConnID, n uint64) bool {
	p.mu.Lock()
	defer p.mu.Unlock()

	return p.lines[id].next == n
}
```

Don't: a child that points back at its owner and takes the owner's lock. The pointers form a cycle, and a type that does not own the mutex locks it.

```go
type line struct {
	pool *Pool // back-pointer: Pool -> lines -> line -> Pool
	next uint64
}

func (l *line) turn(n uint64) bool {
	l.pool.mu.Lock() // another type's lock
	defer l.pool.mu.Unlock()

	return l.next == n
}
```

### Lock order

Do: the ranks are data in one package; a table test checks every program that takes more than one lock, and the debug acquire check and the model read the same constants.

```go
package lockorder

// Rank orders the locks, outermost first. A goroutine acquires in
// ascending rank and never takes a lower rank while holding a higher one.
type Rank int

const (
	// Chain guards the chain tip.
	Chain Rank = iota + 1

	// Ledger guards ledger state.
	Ledger

	// Utxo guards the UTxO set. A leaf: nothing is acquired under it.
	Utxo
)
```

```go
func TestProgramsAcquireInRankOrder(t *testing.T) {
	tests := []struct {
		// name is the code path.
		name string

		// locks are the locks it takes, in acquisition order.
		locks []lockorder.Rank
	}{
		{
			name:  "apply block",
			locks: []lockorder.Rank{lockorder.Chain, lockorder.Ledger, lockorder.Utxo},
		},
		{
			name:  "rollback",
			locks: []lockorder.Rank{lockorder.Chain, lockorder.Utxo},
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			require.True(t, ascending(tt.locks), "out of rank order: %v", tt.locks)
		})
	}
}
```

Don't: the order only in a comment, which nothing checks, and a path that breaks it.

```go
// Lock order: chain, ledger, utxo.

func (s *Set) spend(in Input) {
	s.mu.Lock() // Utxo
	defer s.mu.Unlock()

	s.ledger.note(in) // takes Ledger under Utxo: inverts the order
}
```

### Lock scope

Do: one `Lock` and `defer Unlock` per function; a release around I/O is two locked methods with the I/O between them.

```go
// Refresh reloads a stale entry without holding mu across the fetch.
func (c *Cache) Refresh(ctx context.Context, key string) error {
	ver, stale := c.staleVersion(key)
	if !stale {
		return nil
	}

	e, err := c.src.Fetch(ctx, key)
	if err != nil {
		return fmt.Errorf("refresh %q: %w", key, err)
	}

	c.store(key, ver, e)

	return nil
}

func (c *Cache) staleVersion(key string) (uint64, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()

	return c.versions[key], c.expired(key)
}

func (c *Cache) store(key string, ver uint64, e Entry) {
	c.mu.Lock()
	defer c.mu.Unlock()

	// A newer write landed during the fetch; keep it.
	if c.versions[key] != ver {
		return
	}

	c.entries[key] = e
}
```

Do: a compound condition over guarded state is a named method.

```go
// idle reports whether nobody holds or waits for the permit.
func (q *Queue) idle() bool {
	return q.holder == nil && len(q.waiting) == 0
}
```

Don't: unlock in a branch and again below, so every path must be traced to see that the lock is released once.

```go
func (c *Cache) Refresh(ctx context.Context, key string) error {
	c.mu.Lock()
	if !c.expired(key) {
		c.mu.Unlock()
		return nil
	}
	ver := c.versions[key]
	c.mu.Unlock()

	e, err := c.src.Fetch(ctx, key)
	c.mu.Lock()
	if err == nil && c.versions[key] == ver {
		c.entries[key] = e
	}
	c.mu.Unlock()
	return err
}
```

Don't: a closure helper. The critical section has no name, and the closure can capture anything.

```go
func (c *Cache) with(fn func()) {
	c.mu.Lock()
	defer c.mu.Unlock()
	fn()
}
```

### Atomics

Do: the counter sits under the lock the type already takes.

```go
type Pool struct {
	mu sync.Mutex // leaf: protects idle, waits

	// idle holds open connections not in use.
	idle []*Conn

	// waits counts Get calls that found no idle connection.
	waits uint64
}
```

Don't: an atomic beside fields the lock guards. Two ways to reach one type's state is two protocols to check, and a reader of `waits` with `idle` sees an inconsistent pair.

```go
type Pool struct {
	mu   sync.Mutex // protects idle
	idle []*Conn

	waits atomic.Uint64
}
```

### Channels

Do: the owner hands out a receive-only channel, closes it, and says what happens when it is full.

```go
// Updates returns a channel that receives each new snapshot. The Feed
// closes it in Close. Capacity 1, coalescing: a new snapshot replaces an
// unread one, so a slow reader sees the latest, never a backlog.
func (f *Feed) Updates() <-chan Snapshot
```

Don't: an exported, bidirectional channel any side can send on or close, and a buffer with no policy.

```go
type Feed struct {
	Updates chan Snapshot
}

var Events = make(chan Event, 64) // full: block? drop? nobody says
```

### Goroutine failure

Do: goroutines that can fail fatally run in an `errgroup` (`golang.org/x/sync/errgroup`). The first error cancels the group's context, which stops the siblings, and `Close` returns it.

```go
// New starts the take and flush loops. A fatal error in either stops both;
// Close returns it.
func New(p Ports) *Consumer {
	p.Logger = p.Logger.With("component", "consumer")

	ctx, cancel := context.WithCancel(context.Background())
	g, ctx := errgroup.WithContext(ctx)

	c := &Consumer{
		ports:  p,
		cancel: cancel,
		group:  g,
	}

	g.Go(func() error { return c.loop(ctx) })
	g.Go(func() error { return c.flushLoop(ctx) })

	return c
}

// Close cancels both loops and waits for them. Cancelling is all the
// escalation there is, so when ctx ends first Close logs and keeps waiting.
// It returns the first fatal error, or nil after a clean stop.
func (c *Consumer) Close(ctx context.Context) error {
	c.cancel()

	done := make(chan error, 1)

	go func() { done <- c.group.Wait() }()

	select {
	case err := <-done:
		return err
	case <-ctx.Done():
		c.ports.Logger.Warn("close waiting for consumer loops")
		return <-done
	}
}
```

Don't: a goroutine that logs its fatal error and exits. The owner keeps running without it, and nothing tells the caller.

```go
go func() {
	if err := c.loop(ctx); err != nil {
		c.ports.Logger.Error("consumer loop", "error", err) // the loop is gone; Close returns nil
	}
}()
```

### Interruptible sleep

Do: wait on the injected clock's timer and the context together, so `Close` never waits for a backoff to run out.

```go
// pause waits d, or less if ctx ends first.
func (r *Retrier) pause(ctx context.Context, d time.Duration) error {
	t := r.ports.Clock.NewTimer(d)
	defer t.Stop()

	select {
	case <-t.C():
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}
```

Don't: a sleep that shutdown has to sit through.

```go
for attempt := range r.attempts {
	if err := r.send(ctx); err == nil {
		return nil
	}

	time.Sleep(backoff(attempt)) // Close waits up to the whole backoff
}
```

## Go examples: Assertions

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

### Assertions

The package: two files selected by the build tag, so release builds carry no check code.

```go
//go:build debug

package check

// Slow runs fn: checks that cost more than a comparison.
func Slow(fn func()) { fn() }

// Held panics when nobody holds l. It cannot tell who holds it.
func Held(l Locker) {
	if l.TryLock() {
		l.Unlock()
		panic(caller() + ": lock not held")
	}
}
```

```go
//go:build !debug

package check

// Slow does nothing without the debug tag; the call and its callback inline away.
func Slow(func()) {}

// Held does nothing without the debug tag.
func Held(Locker) {}
```

```go
package check

// Pre panics when a caller broke the method's contract.
func Pre(ok bool, what string)

// Post panics when the method broke its own contract.
func Post(ok bool, what string)

// Locker is a sync.Mutex or sync.RWMutex.
type Locker interface {
	TryLock() bool
	Unlock()
}
```

Do:

```go
func (s *Store) Put(e Entry) {
	check.Pre(e.Key != "", "Store.Put: entry has a key")

	s.mu.Lock()
	defer s.mu.Unlock()

	s.evictFor(e.Key)
	s.entries[e.Key] = e

	check.Post(len(s.entries) <= s.capacity, "Store.Put: eviction keeps the store within capacity")
}
```

Don't: the check is only a comment, so nothing catches a caller that breaks it.

```go
// Put stores e. e.Key must not be empty.
func (s *Store) Put(e Entry) { ... }
```

### Slow checks

Do: everything that scans, allocates or calls a method sits inside the callback, visibly apart from the logic.

```go
func (s *Store) insert(e Entry) {
	s.order = append(s.order, e.Key)
	s.entries[e.Key] = e

	check.Slow(func() {
		check.Post(len(s.order) == len(s.entries), "Store.insert: index matches map")
		check.Post(sort.StringsAreSorted(s.order), "Store.insert: order sorted")
	})
}
```

Do: one expensive condition on its own takes the same form.

```go
check.Slow(func() {
	check.Pre(validChain(blocks), "Loop.apply: blocks link up")
})
```

Don't: the scan runs in every release build, because the argument is evaluated before `Post` is called. Measured on Go 1.27: 239 ns per call for a 1,000-item slice, against 1.6 ns for the callback form.

```go
func (s *Store) insert(e Entry) {
	// ...
	check.Post(sort.StringsAreSorted(s.order), "order sorted")
}
```

Don't: a slow check that changes state. Release builds skip the callback, so they behave differently.

```go
check.Slow(func() {
	s.cache = rebuild(s.entries) // side effect
	check.Post(s.cache.Valid(), "cache valid")
})
```

Don't: logic inside the slow block. A constant flag (`if check.Slow { ... }`) invites this; the callback form makes it stand out, but it is still wrong.

```go
check.Slow(func() {
	if len(s.order) > s.max {
		s.order = s.order[1:] // trims only in debug builds
	}
})
```

### Lock-held checks

Do: make the lock a type fact. The guarded fields live in a state type whose methods are reached only from the type's locking methods, so a helper that needs the lock is a method on the state and cannot be called on the outer type.

```go
type Queue struct {
	mu sync.Mutex // protects st

	// st holds every guarded field; only Queue's locking methods touch it.
	st queueState
}

type queueState struct {
	// pending holds requests in arrival order.
	pending []Request

	// byID maps a request ID to its index in pending.
	byID map[ID]int
}

func (q *Queue) Deliver(id ID) {
	q.mu.Lock()
	defer q.mu.Unlock()

	q.st.remove(id)
}

// remove is reachable only through q.st.
func (st *queueState) remove(id ID) { ... }
```

Do: where the lock pattern does not split cleanly (several locks, a lock held across a call into another type), assert the hold and say where it was taken in a comment.

```go
// requeue moves r to the back of the pending list.
func (q *Queue) requeue(r Request) {
	check.Held(&q.mu) // acquired in Deliver or Timeout

	q.pending = append(q.pending, r)
}
```

Don't: a bare `TryLock` in a slow block. The intent is hidden, the unlock is easy to forget, and the reader cannot tell which acquisition the helper depends on.

```go
check.Slow(func() {
	if q.mu.TryLock() {
		q.mu.Unlock()
		panic("requeue: lock not held")
	}
})
```

Don't: put the call site in the assertion. Names in strings drift as code is renamed; a comment says the same without pretending to be checked.

```go
check.Held(&q.mu, "Queue.Deliver", "Queue.Timeout")
```

Don't: a "not held" check built on `TryLock`. When another goroutine legitimately holds the lock, `TryLock` fails and the check fires on correct code.

```go
// notHeld is wrong: it panics whenever any other goroutine is inside a critical section.
func notHeld(m *sync.Mutex) {
	if !m.TryLock() {
		panic("lock held")
	}
	m.Unlock()
}
```

Don't: `check.Held` in a helper that is also reached without the lock on a legal path, such as construction or single-threaded start-up. The check then fires in debug builds on correct code; either take the lock there too or split the helper.

```go
func New() *Queue {
	q := &Queue{}
	q.requeue(seed) // requeue asserts check.Held(&q.mu): fires here
	return q
}
```

## Go examples: Logging, metrics and traces

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

### Logging

Do:

```go
logger.Info("batch committed",
	"blocks", n,
	"took", time.Since(start).Round(time.Millisecond),
	"size", humanize.IBytes(uint64(size)),
	"cache_hit_pct", fmt.Sprintf("%.1f", hitRatio*100),
)
// level=INFO msg="batch committed" component=writer blocks=50 took=1.42s size="12 MiB" cache_hit_pct=97.3
```

`humanize` is `github.com/dustin/go-humanize`; any byte formatter will do.

Don't: unstructured text, raw nanoseconds and E notation.

```go
log.Printf("committed %d blocks in %v ns, %v bytes, hit %v",
	n, time.Since(start).Nanoseconds(), float64(size), hitRatio)
// committed 50 blocks in 1423117000 ns, 1.2582912e+07 bytes, hit 0.9731
```

### Metrics

Prometheus (`github.com/prometheus/client_golang`) is the library of choice.

Do: base units in the name, bounded labels, the right type for the question, and registration once, by the component, on a registry it is given.

```go
// metrics are the writer's Prometheus metrics.
type metrics struct {
	// commits counts committed batches, by result ("ok", "conflict", "error").
	commits *prometheus.CounterVec

	// commitDuration is the time a commit holds the database writer.
	commitDuration prometheus.Histogram

	// queued is the number of batches waiting for the writer.
	queued prometheus.Gauge
}

func newMetrics(reg prometheus.Registerer) *metrics {
	f := promauto.With(reg)

	return &metrics{
		commits: f.NewCounterVec(prometheus.CounterOpts{
			Name: "writer_commits_total",
			Help: "Committed batches, by result.",
		}, []string{"result"}),
		commitDuration: f.NewHistogram(prometheus.HistogramOpts{
			Name:    "writer_commit_duration_seconds",
			Help:    "Time a commit holds the database writer.",
			Buckets: prometheus.ExponentialBuckets(0.001, 2, 14), // 1 ms to 8 s
		}),
		queued: f.NewGauge(prometheus.GaugeOpts{
			Name: "writer_queued_batches",
			Help: "Batches waiting for the writer.",
		}),
	}
}
```

Do: rename through a deprecation path: both names for at least a release, the old one marked, and removal only after dashboards and alerts have moved.

```go
// Deprecated alias, removed in v0.30 once the dashboards use the new name.
legacy: f.NewCounter(prometheus.CounterOpts{
	Name: "writer_batches_committed",
	Help: "Deprecated: use writer_commits_total.",
}),
```

```go
func TestMetricNamesOnlyGrow(t *testing.T) {
	reg := prometheus.NewRegistry()
	newMetrics(reg)

	got := registeredNames(t, reg)

	for _, name := range readLines(t, "testdata/metric-names.txt") {
		require.Contains(t, got, name, "metric removed without a deprecation entry")
	}
}
```

Don't: an unbounded label, a unit hidden in the help text, a gauge for a count of events, registration on the global default registry from a library, and a metric read back to make a decision.

```go
var commits = promauto.NewCounterVec(prometheus.CounterOpts{ // default registry, at import
	Name: "writer_commits",                                   // no _total
}, []string{"peer", "block_hash"})                         // a new series per peer and per block

var commitTime = promauto.NewGauge(prometheus.GaugeOpts{
	Name: "writer_commit_time", // milliseconds? seconds? a gauge keeps only the last one
})

if testutil.ToFloat64(queued) > 100 { // behaviour driven by a metric
	w.shed()
}
```

Don't: rename or remove a metric in one step. Every dashboard and alert on the old name goes blank, silently.

```diff
-	Name: "writer_batches_committed",
+	Name: "writer_commits_total",
```

### Traces

Do: one task per operation, a region per stage, a region around each non-leaf lock wait, `trace.Log` for the job kind at a shared resource; names are constants.

```go
func (l *Loop) applyChunk(ctx context.Context, c chunk) error {
	ctx, task := trace.NewTask(ctx, tracing.TaskApplyChunk)
	defer task.End()

	trace.WithRegion(ctx, tracing.RegionSort, func() { c.sort() })

	var (
		p   writer.Permit
		err error
	)

	trace.WithRegion(ctx, tracing.RegionWriterWait, func() {
		p, err = l.writer.StartWrite(ctx)
	})
	if err != nil {
		return fmt.Errorf("apply chunk %d: wait for writer: %w", c.id, err)
	}
	defer p.End(ctx)

	trace.Log(ctx, tracing.LogJob, "apply_chunk")

	if err := l.writer.Commit(ctx, p, c.delta()); err != nil {
		return fmt.Errorf("apply chunk %d: %w", c.id, err)
	}

	return nil
}
```

Do: work that crosses goroutines stays in one task. The task's context goes with the work; each goroutine opens its own regions under it, and the group that started them joins them before the function returns.

```go
// readAhead reads the chunk's inputs while it validates the chunk.
func (l *Loop) readAhead(ctx context.Context, c chunk) (Utxos, error) {
	var utxos Utxos

	g, ctx := errgroup.WithContext(ctx)

	g.Go(func() error {
		defer trace.StartRegion(ctx, tracing.RegionPrefetch).End()

		u, err := l.store.Read(ctx, c.keys())
		if err != nil {
			return fmt.Errorf("read inputs: %w", err)
		}

		utxos = u

		return nil
	})

	g.Go(func() error {
		defer trace.StartRegion(ctx, tracing.RegionValidate).End()

		return c.validate()
	})

	if err := g.Wait(); err != nil {
		return Utxos{}, fmt.Errorf("read ahead chunk %d: %w", c.id, err)
	}

	return utxos, nil
}
```

Don't: names typed inline drift apart, and a region left open on an early return hides the stage that failed.

```go
r := trace.StartRegion(ctx, "apply validate")
if err := c.validate(); err != nil {
	return err // region never ended
}
r.End()
```

Don't: a region that starts on one goroutine and ends on another. Regions are per goroutine; the trace tool rejects or misattributes it.

```go
r := trace.StartRegion(ctx, tracing.RegionDelivery)
go func() {
	deliver(batch)
	r.End() // wrong goroutine
}()
```

Don't: drop the task's context when handing off work. `context.Background()` detaches the goroutine's regions from the operation, so the trace no longer shows what it was part of.

```go
g.Go(func() error {
	defer trace.StartRegion(context.Background(), tracing.RegionPrefetch).End()

	u, err := l.store.Read(ctx, c.keys())
	utxos = u

	return err
})
```

Don't: a task per item in a hot loop, or a region around a leaf lock. Each adds an event per call: noise in the trace and cost on the hot path.

```go
for _, tx := range block.Txs {
	ctx, task := trace.NewTask(ctx, "tx") // one task per transaction
	trace.WithRegion(ctx, "utxo lock", func() { s.mu.Lock() })
	// ...
	task.End()
}
```
