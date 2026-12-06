# Go examples: Lifecycle

Do and Don't pairs for the rules in [SKILL.md](../../SKILL.md); the [index](../examples.md) lists every topic. Identifiers are illustrative.

## Lifecycle

Do: a goroutine owner starts in `New`; `Close(ctx)` refuses, cancels and waits, and returns only once the loop has exited ([Close](../../../core-guidelines/SKILL.md#close)).

```go
// New starts the flush loop. Close stops it.
func New(p Ports, every time.Duration) *Batcher {
	p.Logger = p.Logger.With("component", "batcher")

	var (
		stop, cancel   = context.WithCancel(context.Background())
		abort, abandon = context.WithCancel(context.Background())
	)

	b := &Batcher{
		ports:   p,
		every:   every,
		cancel:  cancel,
		abandon: abandon,
		done:    make(chan struct{}),
	}

	go b.loop(stop, abort)

	return b
}

// Close refuses new items (Add returns ErrClosed from now on) and stops the
// flush loop, which flushes what is queued on its way out. If ctx ends
// first, Close abandons that last flush and logs that it is still waiting.
// It returns only once the loop has exited, with the loop's error.
func (b *Batcher) Close(ctx context.Context) error {
	if !b.refuse() {
		return ErrClosed
	}

	b.cancel()

	select {
	case <-b.done:
	case <-ctx.Done():
		b.ports.Logger.Warn("close waiting for the flush loop", "queued", b.queued())
		b.abandon()
		<-b.done
	}

	return b.err
}

// refuse marks the batcher closed and reports whether this call did; Add
// checks the same flag under the same lock.
func (b *Batcher) refuse() bool {
	b.mu.Lock()
	defer b.mu.Unlock()

	if b.closed {
		return false
	}

	b.closed = true

	return true
}
```

Do: one deadline for the whole shutdown, one `Close` per component, producers before consumers.

```go
func (s *Server) Close(ctx context.Context) error {
	ctx, cancel := context.WithTimeout(ctx, s.closeTimeout)
	defer cancel()

	return errors.Join(
		s.intake.Close(ctx),
		s.batcher.Close(ctx),
	)
}
```

Do: a component with no goroutine has handles and no lifecycle methods; a loop its caller drives is a blocking pull.

```go
// StartConn waits for a connection; the caller returns it with Conn.End.
func (p *Pool) StartConn(ctx context.Context) (Conn, error)

// Next blocks until a job is ready or ctx ends.
func (q *Queue) Next(ctx context.Context) (Job, error)
```

```go
for {
	job, err := q.Next(ctx)
	if err != nil {
		return err
	}

	run(job)
}
```

Don't: a value that is unusable until `Start`, a `Close` with no context to escalate on, and a ticker nobody stops.

```go
b := NewBatcher(sink)
b.Start() // a goroutine with no context, no join, time.Tick inside
...
b.Close() // no context: nothing tells it when to stop waiting politely
```

Don't: a `Close` that gives up when its context ends. The loop is still writing after `Close` returns, so the caller tears down the sink under it.

```go
func (b *Batcher) Close(ctx context.Context) error {
	b.refuse()
	b.cancel()

	select {
	case <-b.done:
		return nil
	case <-ctx.Done():
		return fmt.Errorf("close batcher: %w", ctx.Err()) // the loop outlives Close
	}
}
```

Don't: each component picks its own timeout, so shutdown takes their sum, and producers keep running while consumers close.

```go
func (s *Server) Close() error {
	s.batcher.CloseWithin(5 * time.Second)
	s.intake.CloseWithin(5 * time.Second)
	return nil
}
```

## Port contracts

Do: each field of `Ports` says what the dependency is for, how it must behave, and the contracts its type cannot express ([ports](interfaces.md#ports)).

```go
// Ports are the Writer's external dependencies. New does not take ownership
// of any of them.
type Ports struct {
	// DB is the write connection batches are committed through. Writer is
	// its only writer; the caller closes it after Writer.Close returns.
	DB *sql.DB

	// Sink receives each committed batch, in commit order. It is called from
	// Writer's own goroutine, never concurrently, and must return promptly:
	// a slow Sink holds back the next commit.
	Sink Sink

	// Clock times batch deadlines. Tests pass a fake; nil is not allowed.
	Clock Clock

	// Logger gets the component attribute added by New. It must be safe for
	// concurrent use.
	Logger *slog.Logger
}
```

Don't: fields with no comment, or a comment that only repeats the type. The reader cannot tell who closes `DB`, whether `Sink` may block, or whether `Clock` may be nil.

```go
type Ports struct {
	DB     *sql.DB      // the database
	Sink   Sink         // the sink
	Clock  Clock
	Logger *slog.Logger
}
```

## Lazy fields

Do: the field's comment says it is lazy, what builds it, and what it is until then.

```go
type Ledger struct {
	// shellOnce guards the one construction of shell.
	shellOnce sync.Once

	// shell serialises the tip writers. It is built on first use by
	// tipShell, not by New; it is nil until the first turn is requested.
	shell *tip.Shell
}
```

Don't: a lazy field documented as if New set it. A reader trusts it to be non-nil and reads it directly.

```go
type Ledger struct {
	shellOnce sync.Once

	// shell serialises the tip writers.
	shell *tip.Shell
}
```

## Handles

Do: holding the handle is the proof of the exclusion.

```go
// Permit is the right to write. End returns it.
type Permit struct {
	// gate issued the permit.
	gate *Gate

	// id identifies the permit in the gate's machine.
	id ID
}

// StartWrite waits for the write permit. On error there is no permit.
//
// The caller must end the permit on every path, immediately after a
// successful start:
//
//	p, err := g.StartWrite(ctx)
//	if err != nil {
//		return err
//	}
//	defer p.End(ctx)
//
// A held permit blocks every other writer and blocks Close. While holding
// it, the caller must not wait on anything that waits for a permit.
func (g *Gate) StartWrite(ctx context.Context) (Permit, error)

// End returns the permit. It never waits, never panics, and is safe to call
// more than once and from a defer: only the first call does anything.
func (p Permit) End(_ context.Context)

// flush needs the permit, so it cannot run without one.
func (g *Gate) flush(p Permit, b Batch) error

// Close refuses new permits, cancels the outstanding one's context and waits
// for its End. If ctx ends first it logs the permits still held and keeps
// waiting; it returns only when none is outstanding.
func (g *Gate) Close(ctx context.Context) error
```

Every caller that takes a permit has a test of each way out, checking that no permit is left held:

```go
func TestFlushEndsPermitOnEveryPath(t *testing.T) {
	for _, tc := range []struct {
		name    string
		sink    sink
		wantErr error
	}{
		{"success", okSink{}, nil},
		{"sink error", failingSink{}, errSink},
		{"cancelled", blockingSink{}, context.Canceled},
	} {
		t.Run(tc.name, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				g := gate.New()
				ctx, cancel := context.WithCancel(t.Context())
				defer cancel()

				// The cancelled case is ended mid-flush, so that the early
				// return is the path under test.
				if tc.name == "cancelled" {
					go func() {
						synctest.Wait()
						cancel()
					}()
				}

				err := flushOnce(ctx, g, tc.sink)
				require.ErrorIs(t, err, tc.wantErr)

				// Whatever the outcome, the permit is back, so that the
				// next writer is not blocked by a forgotten End.
				require.Zero(t, g.Outstanding())
			})
		})
	}
}
```

Don't: a `Start` whose doc says nothing about ending the handle, an `End` that panics on a second call, and an interface that passes the handle on without repeating the obligation.

```go
// StartWrite returns a write permit.
func (g *Gate) StartWrite(ctx context.Context) (Permit, error)

// Committer commits under a permit.
type Committer interface {
	StartCommit() (Permit, bool)
}
```

`Close` returns only with zero outstanding handles, and `End` after `Close` touches nothing:

```go
func TestGateCloseWaitsForPermit(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		g := gate.New()

		p, err := g.StartWrite(t.Context())
		require.NoError(t, err)

		done := make(chan error)

		go func() { done <- g.Close(t.Context()) }()

		synctest.Wait()
		require.Equal(t, 1, g.Outstanding())

		p.End(ctx)
		require.NoError(t, <-done)
		require.Zero(t, g.Outstanding())

		p.End(ctx) // no-op after Close

		_, err = g.StartWrite(t.Context())
		require.ErrorIs(t, err, gate.ErrClosed)
	})
}
```

Mutation: have `Close` return without waiting; the test fails on `Outstanding`. In the model this is `NoHandleAfterClose`.

Don't: a flag or a naming convention stands in for the exclusion.

```go
// flushLocked writes b. Caller must hold the write lock.
func (g *Gate) flushLocked(b Batch) error

// a permit even on error: the caller must remember to End it, or not
func (g *Gate) StartWrite(ctx context.Context) (*Permit, error)
```

## Clock

Do: each package declares the clock methods it calls and takes the clock as a port, a field of its `Ports`; production and tests share one implementation each.

```go
package batch

// Clock is the part of a clock Batcher uses.
type Clock interface {
	Now() time.Time
	NewTimer(d time.Duration) clock.Timer
}
```

```go
package clock // internal/clock

// System reads the real clock.
type System struct{}

// Fake is a clock that moves only when Advance is called. Tests only.
type Fake struct{ ... }

// Advance moves the clock forward by d and fires every timer due.
func (f *Fake) Advance(d time.Duration)
```

```go
func TestBatcherFlushesOnTimer(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		clk := clock.NewFake(start)
		sink := &recordSink{}
		b := batch.New(batch.Ports{
			Clock:  clk,
			Sink:   sink,
			Logger: slog.New(slog.DiscardHandler),
		}, time.Second)

		require.NoError(t, b.Add(item))

		clk.Advance(time.Second)
		synctest.Wait()
		require.Len(t, sink.batches, 1)

		require.NoError(t, b.Close(t.Context()))
	})
}
```

Don't: real time in a component, so its test must sleep; or the fake in production code.

```go
func (b *Batcher) loop(ctx context.Context) {
	t := time.NewTimer(b.every) // not b.ports.Clock.NewTimer
	...
	if time.Since(b.last) > b.every { ... }
}
```

```go
// main.go
clk := clock.NewFake(time.Now())
```
