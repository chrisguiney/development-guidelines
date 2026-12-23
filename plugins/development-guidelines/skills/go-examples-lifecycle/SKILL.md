---
name: go-examples-lifecycle
description: Do and Don't pairs for go-guidelines on New and Close, handles, clocks, machines, effects, commands and wait sets. Use when Go code owns state, goroutines or handles.
---

# Go examples: lifecycle and design patterns

## Go examples: Lifecycle

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

### Lifecycle

Do: a goroutine owner starts in `New`; `Close(ctx)` refuses, cancels and waits, and returns only once the loop has exited ([Close](../core-guidelines/SKILL.md#close)).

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

### Port contracts

Do: each field of `Ports` says what the dependency is for, how it must behave, and the contracts its type cannot express ([ports](../go-examples-interfaces/SKILL.md#ports)).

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

### Lazy fields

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

### Handles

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

		p.End(t.Context())
		require.NoError(t, <-done)
		require.Zero(t, g.Outstanding())

		p.End(t.Context()) // no-op after Close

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

### Clock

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

## Go examples: Design patterns

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

### Effects

Do: a sealed effect union, each effect documenting its delivery contract, handled in one exhaustive switch.

```go
// Effect is an action the shell performs after a step.
//
//sumtype:decl
type Effect interface{ effect() }

// Grant hands the permit to a waiter. Acknowledged: the machine emits
// the next Grant only after the waiter's Granted input.
type Grant struct {
	// Waiter is the waiter granted the permit.
	Waiter ID
}

// Expire tells a waiter its deadline passed. Idempotent.
type Expire struct {
	// Waiter is the waiter whose deadline passed.
	Waiter ID
}

// Changed tells readers the view moved. Notify-only: readers call View.
type Changed struct{}

func (Grant) effect()   {}
func (Expire) effect()  {}
func (Changed) effect() {}
```

```go
func (g *Gate) apply(effects []Effect) {
	for _, e := range effects {
		switch e := e.(type) {
		case Grant:
			g.wake(e.Waiter)
		case Expire:
			g.fail(e.Waiter, ErrExpired)
		case Changed:
			g.broadcast()
		}
	}
}
```

Do: the view is a comparable value.

```go
// View is the part of the machine's state readers need.
type View struct {
	// Holder is the waiter holding the permit, or zero.
	Holder ID

	// Waiting counts queued waiters.
	Waiting int
}

// Equal reports whether v and o match; go-cmp uses it.
func (v View) Equal(o View) bool { return v == o }
```

Don't: an open effect type, effects performed in several places, and a callback the machine runs inside the shell's lock.

```go
type Effect any

func (m *Machine) Release(id ID, notify func(ID)) {
	next := m.pop()
	notify(next) // the caller's code runs inside the shell's critical section
}
```

#### One behaviour per effect

Don't make the effect switch branch between behaviours; use different effects to accomplish different behaviours.

Don't: a field picks the behaviour, and with it the delivery contract.

```go
// Woken wakes writer ID. If Admit is set the shell must answer with
// PublishDone before the next writer is admitted; otherwise it only wakes.
type Woken struct {
	// ID is the writer.
	ID uint64

	// Admit selects admission instead of a plain wake.
	Admit bool
}

case state.Woken:
	if e.Admit {
		s.admit(e.ID) // acknowledged
	} else {
		s.wake(e.ID) // notify-only
	}
```

Do: one effect per behaviour, each with its own contract.

```go
// BeginWoken wakes the parked writer ID. Notify-only: a repeat changes
// nothing; the writer reads the view.
type BeginWoken struct {
	// ID is the writer.
	ID uint64
}

// PublishAdmitted admits writer ID to publish. Acknowledged: the shell
// answers with PublishDone before the machine admits another writer.
type PublishAdmitted struct {
	// ID is the writer.
	ID uint64
}

case state.BeginWoken:
	s.wake(e.ID)

case state.PublishAdmitted:
	s.admit(e.ID)
```

#### Child effects

Do: one translator per child, called by every input that steps it; a dropped effect goes through one helper that says why.

```go
// Begin opens a transition for a new writer. Its answer, BeginAdmitted or
// BeginParked, carries the writer's id.
func (m *Machine) Begin() (Result[Began], error) {
	// If the machine is closed, then no writer is enqueued, so that Close
	// has no new writer to wait for.
	if m.closed {
		return Result[Began]{}, ErrClosed
	}

	id := m.enqueue(writer{})

	out := m.translatePinEffects(m.pins.WriterRequest(id, pins.Instant), nil)

	m.verify()

	return Result[Began]{Effects: out}, nil
}

// openTransition admits writer id. The publish machine's Settle is dropped:
// no generation stands while a transition is open, so readers have nothing
// to observe until Finish.
func (m *Machine) openTransition(id uint64) {
	delete(m.writers, id)

	fx := m.publish.Begin()
	check.Slow(func() {
		check.Post(onlySettles(fx), "opening a transition only settles")
	})
}
```

Don't: a second inline switch over the child's effects, and a child call whose effects vanish.

```go
func (m *Machine) Begin() (Result[Began], error) {
	id := m.enqueue(writer{})
	var out []Effect
	for _, e := range m.pins.WriterRequest(id, pins.Instant) {
		switch e := e.(type) {
		case pins.Granted:
			delete(m.writers, id)
			m.publish.Begin()
			out = append(out, WriterAdmitted{ID: id})
		case pins.Park:
			out = append(out, WriterParked{ID: e.ID})
		}
	}

	return Result[Began]{Effects: out}, nil
}
```

### Commands

Do: an input is a value with one `Exec`; the shell executes it through one private entry.

```go
package commands

// Leave ends the turn held by Ticket.
type Leave struct {
	// Ticket is the turn being left.
	Ticket turns.Ticket
}

// Exec steps m with the leave.
func (c Leave) Exec(m *state.Machine, now time.Time) (state.Result[state.None], error) {
	return m.Leave(c.Ticket, now)
}
```

```go
// leave ends turn t; Turn.End calls it.
func (s *Shell) leave(ctx context.Context, t turns.Ticket) error {
	_, err := run(ctx, s, commands.Leave{Ticket: t})

	return err
}
```

`run` locks, executes, unlocks, applies the effects and returns the command's return value ([Answers](#answers)).

Don't: a handle that builds a closure over the machine and hands it to the shell.

```go
func (t Turn) End(ctx context.Context) error {
	return t.do(func(m *state.Machine, now time.Time) (state.Result[state.None], error) {
		return m.Leave(t.ticket, now)
	})
}
```

### Refusals

Do: a refused input changes nothing and returns no effects; a step that happened returns its effects, with its outcome as its return value.

```go
// Begin starts a batch on sel's connection. It returns ErrClosed, with no
// effects, once the machine is closed. A connection a fork candidate holds
// is an outcome: the step consumes the continuation and returns Preempted.
func (m *Machine) Begin(sel Selection, now time.Time) (Result[Began], error) {
	// If the machine is closed, then nothing changes, so that the caller
	// may discard everything but the error.
	if m.closed {
		return Result[Began]{}, ErrClosed
	}

	// If a candidate holds the connection, then the continuation is spent
	// and the caller told, so that the loop does not retry the same start.
	if m.claimed(sel.Conn) {
		m.resume()
		return Result[Began]{Return: Preempted{By: sel.Conn}, Effects: m.publish()}, nil
	}

	return m.begin(sel, now), nil
}
```

Don't: effects with an error. The caller must apply work the error claims did not happen, and every caller must know which errors carry effects.

```go
	if m.claimed(sel.Conn) {
		m.resume()
		return Result[Began]{Effects: m.publish()}, ErrClaimed
	}
```

Do: check every rejection before the first change, and assert in debug builds that a rejected input left the state as it was.

```go
// Step executes in on m, or rejects it with no change.
func Step[R Return](m *Machine, in Input[R], now time.Time) (Result[R], error) {
	var before View

	// Only debug builds keep the prior view, so that release builds pay
	// nothing for the check below.
	check.Slow(func() { before = m.View() })

	out, err := in.Exec(m, now)

	// If the input was rejected, then the view is unchanged, so that a
	// refusal can never leave the machine half-way through a step.
	check.Slow(func() {
		check.Post(err == nil || before.Equal(m.View()),
			"a rejected input changes no state")
	})

	return out, err
}
```

Don't: change state, then reject. The machine is left in a state no complete step reaches.

```go
func (m *Machine) Begin(sel Selection, now time.Time) (Result[Began], error) {
	m.resume() // the continuation is spent...

	if m.closed {
		return Result[Began]{}, ErrClosed // ...and the refusal says nothing happened
	}
	...
}
```

### Answers

Do: the machine hands the caller's result back as the step's return value, beside its effects; the command's type says what that value is, and `run` returns it with the error.

```go
// Return is what a step hands back to its caller.
//
//sumtype:decl
type Return interface{ stateReturn() }

// Result is one step's outcome: the caller's return value, and the effects the
// shell performs.
type Result[R Return] struct {
	// Return is addressed to the caller.
	Return R

	// Effects are addressed to the shell.
	Effects []Effect
}

// TurnRequested answers the request that asked for Ticket: granted at once,
// or parked until a TurnGranted effect names it.
type TurnRequested struct {
	// Ticket is the request's ticket.
	Ticket turns.Ticket

	// Granted is set when the turn was granted in the same step.
	Granted bool
}

// TurnGranted is an effect: it grants the turn to the parked request Ticket,
// and the shell wakes it.
type TurnGranted struct {
	// Ticket is the parked request granted now.
	Ticket turns.Ticket
}
```

```go
// Input is anything the shell executes against the machine, typed by what
// the step returns.
type Input[R state.Return] interface {
	Exec(m *state.Machine, now time.Time) (state.Result[R], error)
}

// Command is an input a caller starts a run with.
//
//sumtype:decl
type Command interface{ command() }

// Feedback reports what a port call came to, inside a run; it never starts
// one.
//
//sumtype:decl
type Feedback interface{ feedback() }

var (
	_ Input[state.TurnRequested] = RequestTurn{}
	_ Command                    = RequestTurn{}
	_ Input[state.None]          = Release{}
	_ Command                    = Release{}
)

func (c RequestTurn) Exec(m *state.Machine, now time.Time) (state.Result[state.TurnRequested], error) {
	return m.RequestTurn(c.Level, now)
}

func (RequestTurn) command() {}
```

A step with several outcomes returns a sealed sub-union, declared in `state` beside the method that produces it; its members belong to no other sub-union.

```go
// Began is what Begin hands back: the batch was preempted, or a request was
// made.
//
//sumtype:decl
type Began interface {
	Return
	began()
}

func (Preempted) began() {}
func (Requested) began() {}
```

```go
// run executes cmd under the lock, applies its effects with the lock
// released, and returns what cmd hands its caller.
func run[R state.Return, C interface {
	commands.Input[R]
	commands.Command
}](ctx context.Context, s *Shell, cmd C) (R, error) {
	res, err := s.exec(ctx, cmd)
	if err != nil {
		var zero R
		return zero, err
	}

	s.apply(res.Effects)

	return res.Return, nil
}

// Request asks for a turn and waits until it is granted.
func (s *Shell) Request(ctx context.Context, level turns.Level) (Turn, error) {
	r, err := run(ctx, s, commands.RequestTurn{Level: level})
	if err != nil {
		return Turn{}, err
	}

	// If the request parked, then wait for its grant, so that the turn is
	// held when Request returns.
	if !r.Granted {
		if err := s.awaitGrant(ctx, r.Ticket); err != nil {
			return Turn{}, err
		}
	}

	return Turn{s: s, t: r.Ticket}, nil
}
```

Do: a port outcome comes back as a `Feedback` input, and one exhaustive switch executes each with its concrete type, so its return value is typed where it is handled.

```go
// follow executes one feedback input and hands on its effects.
func (x *executor) follow(fb commands.Feedback) []state.Effect {
	switch c := fb.(type) {
	case commands.Sent:
		return x.late.account(step(x, c)) // state.Result[state.Returned]
	case commands.Inserted:
		return effectsOf(x, step(x, c)) // state.Result[state.None]
	...
	}
}
```

Don't: return the caller's result inside the effect list. The list then means two things, the shell must pick the result out and cast it, and a marker method is needed to tie the command to its result type.

Don't: search the effects for the caller's data. One effect type then means two things (the requester's own grant and another waiter's), the shell must work out which before it can apply, and every caller repeats the search.

```go
// requested returns the ticket the request's effects name and whether it
// was granted at once.
func requested(fx []state.Effect) (turns.Ticket, bool) {
	for _, e := range fx {
		if g, ok := e.(state.TurnGranted); ok {
			return g.Ticket, true
		}

		if p, ok := e.(state.TurnParked); ok {
			return p.Ticket, false
		}
	}

	return 0, false
}

t, granted := requested(fx)
own := waiter{ticket: t} // apply must skip waking the requester's own grant
s.apply(steps{effects: fx, own: own})
```

Don't: return data beside the effects. The caller then has two channels for what the step did.

```go
func (m *Machine) Begin() (uint64, []Effect)
```

### Broadcast wake

Do: the waiter reads its condition and the current signal in one hold, then waits on the signal and the context; the owner swaps the signal in its own hold and closes the old one after it.

```go
// awaitTurn returns once t holds its turn, or when ctx ends.
func (s *Shell) awaitTurn(ctx context.Context, t turns.Ticket) error {
	for {
		ch := s.pending(t) // condition and signal in one hold
		if ch == nil {
			return nil
		}

		select {
		case <-ch:
		case <-ctx.Done():
			return ctx.Err()
		}
	}
}
```

```go
case state.Changed:
	close(s.swap(&s.changed)) // swapped under mu, closed after it
```

Don't: the condition and the signal read in two holds. A change between them closes a channel the waiter has not taken yet, and the waiter sleeps through it.

```go
if s.holds(t) {
	return nil
}

<-s.signal() // the change may already have happened
```

### Wait set

Do: one channel per parked waiter, in a small type with no lock of its own; its owner calls it under the owner's lock and closes woken channels after `Unlock`.

```go
// waits is the set of parked writers. Shell calls it under Shell.mu.
type waits struct {
	// entries maps a writer to its wake channel, from the first of park and
	// wake until the second.
	entries map[uint64]*wait
}

// wait is one writer's entry.
type wait struct {
	// ch is closed by the shell, after Unlock, to wake the writer.
	ch chan struct{}

	// woken records a wake that arrived before the park.
	woken bool
}

// park returns id's wake channel. A wake that came first is kept: its
// channel is returned, already closed or about to be.
func (w *waits) park(id uint64) <-chan struct{} {
	e, ok := w.entries[id]
	if !ok {
		w.entries[id] = &wait{
			ch: make(chan struct{}),
		}

		return w.entries[id].ch
	}

	check.Pre(e.woken, "waits.park: each writer parks once")

	delete(w.entries, id)

	return e.ch
}

// wake returns id's channel for the owner to close after Unlock. A writer
// that has not parked yet finds the wake when it does.
func (w *waits) wake(id uint64) chan struct{} {
	e, ok := w.entries[id]
	if !ok {
		w.entries[id] = &wait{
			ch:    make(chan struct{}),
			woken: true,
		}

		return w.entries[id].ch
	}

	check.Pre(!e.woken, "waits.wake: each writer is woken once")

	delete(w.entries, id)

	return e.ch
}

// withdraw removes a writer that stopped waiting.
func (w *waits) withdraw(id uint64) {
	delete(w.entries, id)
}

// verifyEmpty is called by the shell's Close.
func (w *waits) verifyEmpty() {
	check.Post(len(w.entries) == 0, "waits: no writer parked at Close")
}
```

```go
// await parks writer id and waits for its wake or for ctx.
func (s *Shell) await(ctx context.Context, id uint64) error {
	ch := s.park(id)

	select {
	case <-ch:
		return nil
	case <-ctx.Done():
		s.abandon(id) // the machine's input; its effects withdraw the entry
		return ctx.Err()
	}
}
```

Don't: a wake that is lost when it beats the park, and a channel closed under the owner's lock.

```go
func (w *waits) wake(id uint64) {
	if e, ok := w.entries[id]; ok {
		close(e.ch) // under Shell.mu
	}

	// not parked yet: the wake is dropped and the writer waits forever
}
```

### Snapshot publication

Do: readers load an immutable snapshot without a lock; the writer publishes a new one after the change commits; a reader that acts on it rechecks its version.

```go
// Tip is a published, immutable view of the chain tip.
type Tip struct {
	// Slot is the tip block's slot.
	Slot uint64

	// Hash is the tip block's hash.
	Hash Hash

	// Version increases with every published tip.
	Version uint64
}

// Tip returns the current snapshot. Callers never modify it.
func (c *Chain) Tip() *Tip {
	return c.tip.Load()
}

// serveTip sends the tip block, unless a rollback replaced it meanwhile.
func (s *Server) serveTip(ctx context.Context) error {
	tip := s.chain.Tip()

	b, err := s.blocks.Read(ctx, tip.Hash)
	if err != nil {
		return fmt.Errorf("serve tip %d: %w", tip.Slot, err)
	}

	if !s.chain.Stands(tip.Version) {
		return ErrTipMoved
	}

	return s.send(ctx, b)
}
```

Don't: a published snapshot changed in place, or published before the change commits.

```go
c.tip.Load().Slot = b.Slot // readers see a half-written tip

c.tip.Store(&next) // before the commit: a failed commit leaves readers on a tip that never was
if err := c.store.Commit(ctx, b); err != nil {
	return err
}
```

### Generations

Do: work started under one generation is applied only if the generation still stands.

```go
// Fill loads key without holding mu across the fetch. A fill that an
// Invalidate overtook is discarded.
func (c *Cache) Fill(ctx context.Context, key string) error {
	gen := c.generation()

	e, err := c.src.Fetch(ctx, key)
	if err != nil {
		return fmt.Errorf("fill %q: %w", key, err)
	}

	c.storeIfCurrent(gen, key, e)

	return nil
}

// Invalidate drops every entry and every fill in flight.
func (c *Cache) Invalidate() {
	c.mu.Lock()
	defer c.mu.Unlock()

	clear(c.entries)
	c.gen++
}

func (c *Cache) storeIfCurrent(gen uint64, key string, e Entry) {
	c.mu.Lock()
	defer c.mu.Unlock()

	if c.gen != gen {
		return
	}

	c.entries[key] = e
}
```

Don't: write back whatever the fetch returned. An entry fetched before `Invalidate` reappears after it.

```go
e, err := c.src.Fetch(ctx, key)
if err != nil {
	return err
}

c.put(key, e)
```

### Transactional outbox

Do: the post-commit steps are recorded in the same transaction as the change, then run in order and cleared one by one; each is idempotent.

```go
// Commit stores b and its post-commit steps atomically, then runs them.
// After a crash, New runs whatever an interrupted drain left.
func (w *Writer) Commit(ctx context.Context, b Block) error {
	steps := []Step{
		PublishTip{
			Hash: b.Hash,
		},
		PruneCache{
			Below: b.Slot,
		},
	}

	if err := w.store.CommitWithSteps(ctx, b, steps); err != nil {
		return fmt.Errorf("commit block %d: %w", b.Slot, err)
	}

	return w.drain(ctx)
}

// drain runs recorded steps in order, clearing each after it runs.
func (w *Writer) drain(ctx context.Context) error {
	for {
		rec, err := w.store.NextStep(ctx)
		if errors.Is(err, ErrNoSteps) {
			return nil
		}

		if err != nil {
			return fmt.Errorf("drain: next step: %w", err)
		}

		if err := w.run(ctx, rec.Step); err != nil {
			return fmt.Errorf("drain: step %d: %w", rec.Seq, err)
		}

		if err := w.store.ClearStep(ctx, rec.Seq); err != nil {
			return fmt.Errorf("drain: clear step %d: %w", rec.Seq, err)
		}
	}
}
```

Don't: steps run after the commit with nothing recorded. A crash between the two loses them for good.

```go
if err := w.store.Commit(ctx, b); err != nil {
	return err
}

w.events.Publish(TipChanged{Hash: b.Hash}) // lost if the process dies here
w.cache.Prune(b.Slot)
```

### Publish and subscribe

Do: publish after the lock is released; the event says what happened; every subscription states its policy when full.

```go
// Extend appends b and publishes the new tip.
func (c *Chain) Extend(b Block) error {
	tip, err := c.extend(b) // locks, appends, unlocks
	if err != nil {
		return fmt.Errorf("extend %d: %w", b.Slot, err)
	}

	c.events.Publish(TipChanged{
		Tip: tip,
	})

	return nil
}

// Subscribe returns tip changes. Capacity 1, coalescing: a new tip replaces
// an unread one, so a slow subscriber sees the latest, never a backlog.
func (c *Chain) Subscribe() *Subscription
```

Don't: publish under the lock, an event that instructs its receiver, and a subscription with no policy.

```go
c.mu.Lock()
defer c.mu.Unlock()

c.tip = b.Tip()
c.events.Publish(InvalidateYourCache{}) // under mu; an instruction, not a fact

func (c *Chain) Subscribe() chan Event { return make(chan Event, 64) } // full: block? drop?
```

### Descriptor

Do: what varies by era is one descriptor value per era, chosen at construction.

```go
// era is what differs between ledger eras.
type era struct {
	// name is the era's name in logs and errors.
	name string

	// maxTxSize is the largest transaction the era accepts, in bytes.
	maxTxSize int

	// validate checks the era's own transaction rules.
	validate func(tx Tx, p Params) error
}

var (
	babbage = era{
		name:      "babbage",
		maxTxSize: 16384,
		validate:  validateBabbage,
	}

	conway = era{
		name:      "conway",
		maxTxSize: 16384,
		validate:  validateConway,
	}
)

func (l *Ledger) check(tx Tx) error {
	if tx.Size > l.era.maxTxSize {
		return fmt.Errorf("%s: tx %s is %d bytes: %w", l.era.name, tx.ID, tx.Size, ErrTooBig)
	}

	return l.era.validate(tx, l.params)
}
```

Don't: a switch on the era wherever behaviour differs; the next era edits every one of them.

```go
func (l *Ledger) check(tx Tx) error {
	switch l.eraName {
	case "babbage":
		// ...
	case "conway":
		// ...
	}
}
```
