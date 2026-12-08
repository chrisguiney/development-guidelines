# Go examples: Layout and comments

Do and Don't pairs for the rules in [SKILL.md](../../SKILL.md); the [index](../examples.md) lists every topic. Identifiers are illustrative.

## Layout

### Package documentation

Do: `doc.go` holds the package comment and nothing else.

```go
// doc.go

// Package cache keeps recently read entries in memory so repeated
// lookups skip the database.
package cache
```

```go
// store.go

package cache

type Store struct{ ... }
```

Don't: the package comment sits in whichever file was written first, or is split across several.

```go
// store.go

// Package cache provides a cache.
package cache

type Store struct{ ... }
```

```go
// evict.go

// Package cache evicts least recently used entries.
package cache
```

### File order

Do: constants, variables (interface checks included), aliases, interfaces, exported types, unexported types, free functions; exported before unexported; each type followed by its constructor and methods. A free constructor (`NewPool`, `newIdle`) is the one free function that does not go last: it sits directly after its type.

```go
const DefaultSize = 8

const dialRetries = 3

var ErrClosed = errors.New("pool: closed")

var _ io.Closer = (*Conn)(nil)

type ID = uint64

type Dialer interface {
	Dial(ctx context.Context) (*Conn, error)
}

type Pool struct{ ... }

func NewPool(size int) *Pool { ... }

func (p *Pool) Get(ctx context.Context) (*Conn, error) { ... }

func (p *Pool) Put(c *Conn) { ... }

type Conn struct{ ... }

func (c *Conn) Close() error { ... }

type idle struct{ ... }

func newIdle(size int) *idle { ... }

func (i *idle) take() (*Conn, bool) { ... }

func dialTimeout(cfg Config) time.Duration { ... }
```

Don't: a variable declared between methods, an interface after the types that use it, an unexported type before an exported one, methods of two types woven together, the constructor far from its type.

```go
type idle struct{ ... }

type Pool struct{ ... }

func (p *Pool) Get(ctx context.Context) (*Conn, error) { ... }

var ErrClosed = errors.New("pool: closed")

type Conn struct{ ... }

func (c *Conn) Close() error { ... }

type Dialer interface {
	Dial(ctx context.Context) (*Conn, error)
}

func NewPool(size int) *Pool { ... }

func (p *Pool) Put(c *Conn) { ... }

const dialRetries = 3
```

Do: a shell's handles together in `handles.go`, each type with its methods; the shell's `Start...` methods stay in `shell.go`.

```go
// handles.go
type Pin struct{ ... }

func (p Pin) End(_ context.Context) { ... }

type Ranges struct{ ... }

func (r Ranges) Done(id ID) error { ... }
```

Don't: one file per handle with a name that says nothing about what it holds (`shell_ranges.go`, `shell_route.go`), or the issuing method beside the handle instead of in the shell's file.

### Var blocks

Do:

```go
var (
	total   uint64
	skipped int
	seen    = make(map[string]bool)
)
```

Don't:

```go
var total uint64
var skipped int
var seen = make(map[string]bool)
```

### Blank lines

Do: each step stands on its own.

```go
func (s *Store) Compact(ctx context.Context) (int, error) {
	keys, err := s.db.Keys(ctx)
	if err != nil {
		return 0, fmt.Errorf("compact: list keys: %w", err)
	}

	cutoff, err := s.cutoff(ctx)
	if err != nil {
		return 0, fmt.Errorf("compact: cutoff: %w", err)
	}

	var stale []string

	for _, k := range keys {
		if k.Written.Before(cutoff) {
			stale = append(stale, k.ID)
		}
	}

	if len(stale) == 0 {
		return 0, nil
	}

	removed, err := s.db.Delete(ctx, stale)
	if err != nil {
		return 0, fmt.Errorf("compact: delete %d keys: %w", len(stale), err)
	}

	return removed, nil
}
```

Don't: one wall of code, and a check pulled away from the call it checks.

```go
func (s *Store) Compact(ctx context.Context) (int, error) {
	keys, err := s.db.Keys(ctx)

	if err != nil {
		return 0, fmt.Errorf("compact: list keys: %w", err)
	}
	cutoff, err := s.cutoff(ctx)
	if err != nil {
		return 0, fmt.Errorf("compact: cutoff: %w", err)
	}
	var removed int
	var stale []string
	for _, k := range keys {
		if k.Written.Before(cutoff) {
			stale = append(stale, k.ID)
		}
	}
	if len(stale) == 0 {
		return 0, nil
	}
	removed, err = s.db.Delete(ctx, stale)
	if err != nil {
		return 0, fmt.Errorf("compact: delete %d keys: %w", len(stale), err)
	}
	return removed, nil
}
```

Don't: the error check runs straight into the next step.

```go
func (m *Machine) Finish() (Result[None], error) {
	fx, err := m.publish.Finish()
	if err != nil {
		return Result[None]{}, fmt.Errorf("finish: %w", err)
	}
	out := forwardSettles(fx, nil)
	m.verify()
	return Result[None]{Effects: out}, nil
}
```

Do: a blank line after the check's closing brace, and the self-check on its own.

```go
func (m *Machine) Finish() (Result[None], error) {
	fx, err := m.publish.Finish()
	if err != nil {
		return Result[None]{}, fmt.Errorf("finish: %w", err)
	}

	out := forwardSettles(fx, nil)

	m.verify()

	return Result[None]{Effects: out}, nil
}
```


Do: the lock prologue, each block and the final return stand apart.

```go
func (s *Shell) pending(t turns.Ticket) <-chan struct{} {
	s.mu.Lock()
	defer s.mu.Unlock()

	if s.m.Holds(t) {
		return nil
	}

	return s.changed
}

func (s *Shell) swap(ch *chan struct{}) chan struct{} {
	s.mu.Lock()
	defer s.mu.Unlock()

	old := *ch
	*ch = make(chan struct{})

	return old
}
```

Do: a statement that spans several lines stands apart from the next.

```go
s.apply(steps{
	effects: fx,
	now:     now,
})

id, admitted := enqueued(fx)
```

Do: one group per step: the guard, the state removed, the child call with its check, the translation, the self-check, the return.

```go
func (m *Machine) PublishDone(id uint64) (Result[None], error) {
	if id == 0 || id != m.inflight {
		return Result[None]{}, ErrNotPublishing
	}

	w := m.writers[id]
	delete(m.writers, id)
	m.inflight = 0

	fx, err := m.publish.Published(w.generation)
	check.Post(err == nil, "publish requests are monotone")

	out := forwardSettles(fx, nil)
	out = m.drain(m.translatePinEffects(m.pins.PublishDone(), 0, out))

	m.verify()

	return Result[None]{Effects: out}, err
}
```

Don't: every step in one block.

```go
func (m *Machine) PublishDone(id uint64) (Result[None], error) {
	if id == 0 || id != m.inflight {
		return Result[None]{}, ErrNotPublishing
	}
	w := m.writers[id]
	delete(m.writers, id)
	m.inflight = 0
	fx, err := m.publish.Published(w.generation)
	check.Post(err == nil, "publish requests are monotone")
	out := forwardSettles(fx, nil)
	out = m.drain(m.translatePinEffects(m.pins.PublishDone(), 0, out))
	m.verify()

	return Result[None]{Effects: out}, err
}
```

Do: an `if` on a value from the line above stays attached.

```go
id, admitted := enqueued(fx)
if !admitted {
	err = s.await(ctx, waiter{writer: id})
}
```

Don't: the prologue, the condition and the return run together.

```go
func (s *Shell) pending(t turns.Ticket) <-chan struct{} {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.m.Holds(t) {
		return nil
	}
	return s.changed
}
```

### Comment spacing

Do: a blank line before each comment, except the block's first line.

```go
func (q *Queue) admit(now time.Time) []Effect {
	// Expire first, so a stale request cannot take a free slot.
	q.expire(now)

	var out []Effect

	// Grants are FIFO: stop at the first waiter that does not fit.
	for len(q.waiting) > 0 && q.free >= q.waiting[0].size {
		out = append(out, q.grant(q.waiting[0]))
	}

	return out
}
```

Don't: comments run into the code above them, so a reader cannot see where a step starts.

```go
func (q *Queue) admit(now time.Time) []Effect {
	// Expire first, so a stale request cannot take a free slot.
	q.expire(now)
	var out []Effect
	// Grants are FIFO: stop at the first waiter that does not fit.
	for len(q.waiting) > 0 && q.free >= q.waiting[0].size {
		out = append(out, q.grant(q.waiting[0]))
	}
	return out
}
```

### Struct literals

Do:

```go
e := Entry{
	Key:     key,
	Value:   raw,
	Written: now,
}
```

Don't:

```go
e := Entry{Key: key, Value: raw, Written: now}
```

### Loop setup

Do: the line that sets the loop up stays with it.

```go
start := time.Unix(100, 0)
for _, a := range tc.arrivals {
	b.NoteArrival(conn(a.port), a.size, start.Add(a.after))
}

got, ok := b.Measure(conn(tc.from))
```

### Building structs

Do: compute every field, then build the value once.

```go
func NewWorker(p Ports, every time.Duration) *Worker {
	p.Logger = p.Logger.With("component", "worker")

	if every <= 0 {
		every = time.Second
	}

	return &Worker{
		ports: p,
		every: every,
	}
}
```

Don't: build a half-empty value and patch it, so a reader has to scan the whole function to learn what it holds.

```go
func NewWorker(p Ports, every time.Duration) *Worker {
	w := &Worker{}
	w.ports = p
	w.every = every
	if w.every <= 0 {
		w.every = time.Second
	}
	w.ports.Logger = p.Logger.With("component", "worker")
	return w
}
```

### Field comments

Do: each field says what it holds and how it is used.

```go
type Worker struct {
	// ports are the clock, sink and logger NewWorker was given; the logger
	// is tagged with component=worker.
	ports Ports

	// every is the time between flushes. NewWorker defaults it to one second.
	every time.Duration
}
```

Don't: a reader has to find every use of a field to learn what it is.

```go
type Worker struct {
	ports Ports
	every time.Duration // interval
}
```

### Exported fields

Do: plain data exports every field; a type with behaviour exports none.

```go
// Stats is a snapshot of a pool, safe to copy.
type Stats struct {
	// Open is the number of open connections.
	Open int

	// Idle is the number of open connections not in use.
	Idle int
}

// Pool hands out connections; all its state is behind methods.
type Pool struct {
	mu sync.Mutex // leaf: protects idle, open

	// idle holds open connections not in use, most recent last.
	idle []*Conn

	// open counts connections dialled and not yet closed.
	open int
}

func (p *Pool) Stats() Stats
```

Don't: an exported field beside guarded state. Writing it after `New` races the methods, or does nothing.

```go
type Pool struct {
	Size int // read once in NewPool; changing it later does nothing

	mu   sync.Mutex
	idle []*Conn
}
```

## Step comments

Do: one short line per step, saying why it runs and what it buys.

```go
func (m *Machine) PublishDone(id uint64) (Result[None], error) {
	// A stale or forged id must not end another writer's publish.
	if id == 0 || id != m.inflight {
		return Result[None]{}, ErrNotPublishing
	}

	// Free the slot first, so the drain below can admit the next writer.
	w := m.writers[id]
	delete(m.writers, id)
	m.inflight = 0

	// Readers may only see a generation once it is published.
	fx, err := m.publish.Published(w.generation)
	check.Post(err == nil, "publish requests are monotone")

	// Waiters on this generation settle now; pins released by the publish
	// may unblock queued writers.
	out := forwardSettles(fx, nil)
	out = m.drain(m.translatePinEffects(m.pins.PublishDone(), 0, out))

	m.verify()

	return Result[None]{Effects: out}, err
}
```

Do: a conditional step reads "If <condition>, then <effect>, so that <goal>", and the goal is the real stake.

```go
func (s *Set[K]) Park(k K) <-chan error {
	// The first of park and wake creates the entry the second one finds.
	e, ok := s.entries[k]
	if !ok {
		e = &entry{
			ch: make(chan error, 1),
		}

		s.entries[k] = e
	}

	check.Pre(!e.parked, "a waiter parks once")
	e.parked = true

	// If the wake already came, both sides are done with the entry; drop it
	// so that the map stays bounded, since keys are never reused.
	if e.woken {
		delete(s.entries, k)
	}

	return e.ch
}
```

Don't: an outcome with no stake. "None outlives both" and "one entry per finished wait" say what happens, not why it matters; the reader still has to discover that keys never repeat, so a kept entry is a leak.

```go
	// The second party removes the entry, so none outlives both.
	if e.woken {
		delete(s.entries, k)
	}
```

Don't: comments that restate each line, or a paragraph where a line will do.

```go
func (m *Machine) PublishDone(id uint64) (Result[None], error) {
	// Check that the id is not zero and equals inflight.
	if id == 0 || id != m.inflight {
		return Result[None]{}, ErrNotPublishing
	}

	// Get the writer, delete it from the map and set inflight to zero.
	w := m.writers[id]
	delete(m.writers, id)
	m.inflight = 0

	// Here we call Published on the publish machine. Historically this was
	// done after the drain, but that ordering caused a problem where readers
	// could, in some interleavings involving rollbacks and pins, observe a
	// generation that had not yet been published, so it was moved up here.
	fx, err := m.publish.Published(w.generation)
	check.Post(err == nil, "publish requests are monotone")

	out := forwardSettles(fx, nil)
	out = m.drain(m.translatePinEffects(m.pins.PublishDone(), 0, out))

	m.verify()

	return Result[None]{Effects: out}, err
}
```

## Comments

Do:

```go
// Publish the tip before releasing mu: a rollback that takes mu
// between commit and publish reads a stale tip and skips the undo.
// This race has reappeared three times (#101, #214, #377).
s.tip.Publish(next)
s.mu.Unlock()
```

Don't: the first restates the code; the second hides the reason behind a link.

```go
// unlock the mutex
s.mu.Unlock()

// see #377
s.tip.Publish(next)
```

## Long comments

Do: past four lines, one idea per paragraph, and the cases as bullets.

```go
// drainPending settles every wait queued before the close, so that no
// caller blocks on a turn that will never be granted.
//
// A wait ends in one of three ways:
//   - granted, when it reached the head before the close;
//   - closed, when it was still queued;
//   - cancelled, when its context ended first, which wins over closed.
//
// The queue is empty afterwards; a later Acquire fails at once.
func (q *queue) drainPending() {
```

Don't: one block of prose that hides the cases in a sentence.

```go
// drainPending settles every wait queued before the close so that no caller
// blocks on a turn that will never be granted, where a wait that reached the
// head before the close is granted, one that was still queued is closed, and
// one whose context ended first is cancelled, which wins over closed, and the
// queue is empty afterwards so that a later Acquire fails at once.
func (q *queue) drainPending() {
```

## Constants

Do: each constant says what it represents and what it is for; a chosen value says why.

```go
const (
	// nearTipTimeout bounds one block-fetch batch near the tip, where a
	// block is due every 20s on average. Five seconds leaves room for a
	// slow peer while a stalled one is dropped before the next block.
	nearTipTimeout = 5 * time.Second

	// maxBatchBlocks caps the blocks requested in one batch, so that a
	// peer's reply is bounded in memory before any block is checked.
	maxBatchBlocks = 500
)

// Level is how strongly a turn holds the tip.
type Level uint8

const (
	// Read lets the holder read the tip; any number hold it at once.
	Read Level = iota

	// Write lets the holder change the tip; it excludes every other turn.
	Write
)
```

Don't: no comment, or one that repeats the name.

```go
const nearTipTimeout = 5 * time.Second

// maxBatchBlocks is the max batch blocks.
const maxBatchBlocks = 500
```

Do: the diagram sits in the package's `README.md`; `doc.go` links to it.

````markdown
<!-- writer/README.md -->
## Data flow

```mermaid
flowchart LR
  apply --> writer --> db[(database)]
  rollback --> writer
```
````

```go
// doc.go

// Package writer owns the single database write connection. Its data flow is
// drawn in README.md.
package writer
```

Don't: a Mermaid diagram in a doc comment, which godoc shows as raw text.

````go
// Package writer owns the single database write connection.
//
//	```mermaid
//	flowchart LR
//	  apply --> writer --> db[(database)]
//	```
package writer
````

Do: link the exact section the code follows, at a pinned version.

```go
// decodeHeader parses a frame header as defined in RFC 9113, section 4.1:
// https://www.rfc-editor.org/rfc/rfc9113#section-4.1
// The reserved bit is ignored on receipt, as that section requires.
func decodeHeader(b []byte) (Header, error)
```

Don't: name the spec without a link, or link a moving target.

```go
// decodeHeader parses the header per the spec.
func decodeHeader(b []byte) (Header, error)

// See https://github.com/example/spec/blob/main/README.md
func decodeHeader(b []byte) (Header, error)
```
