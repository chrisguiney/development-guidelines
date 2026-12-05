# Go examples: Concurrency

Do and Don't pairs for the rules in [SKILL.md](../../SKILL.md); the [index](../examples.md) lists every topic. Identifiers are illustrative.

## Locks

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

## Lock ownership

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

## Lock order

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

## Lock scope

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

## Atomics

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

## Channels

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

## Goroutine failure

Do: goroutines that can fail fatally run in an `errgroup` (`golang.org/x/sync/errgroup`). The first error cancels the group's context, which stops the siblings, and `Close` returns it.

```go
// New starts the take and flush loops. A fatal error in either stops both;
// Close returns it.
func New(q Queue, sink Sink, logger *slog.Logger) *Consumer {
	ctx, cancel := context.WithCancel(context.Background())
	g, ctx := errgroup.WithContext(ctx)

	c := &Consumer{
		queue:  q,
		sink:   sink,
		logger: logger.With("component", "consumer"),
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
		c.logger.Warn("close waiting for consumer loops")
		return <-done
	}
}
```

Don't: a goroutine that logs its fatal error and exits. The owner keeps running without it, and nothing tells the caller.

```go
go func() {
	if err := c.loop(ctx); err != nil {
		c.logger.Error("consumer loop", "error", err) // the loop is gone; Close returns nil
	}
}()
```

## Interruptible sleep

Do: wait on the injected clock's timer and the context together, so `Close` never waits for a backoff to run out.

```go
// pause waits d, or less if ctx ends first.
func (r *Retrier) pause(ctx context.Context, d time.Duration) error {
	t := r.clk.NewTimer(d)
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
