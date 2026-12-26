---
name: go-examples-style
description: Do and Don't pairs for go-guidelines on naming, functions, size caps, layout and comments. Use when writing or reviewing Go.
---

# Go examples: naming, size and layout

## Go examples: Naming, functions and results

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

### Naming

Do:

```go
package cache

type Store struct{ ... }

func (s *Store) Put(e Entry) error
```

Don't:

```go
package cache

type CacheEntryStorageManager struct{ ... }

func (m *CacheEntryStorageManager) PutCacheEntryIntoStore(newCacheEntryToStore CacheEntry) error
```

Do: a function that does work starts with a verb; nouns are for accessors.

```go
func (m *Machine) applyTurnEffects(fx []turns.Effect) []Effect
func (m *Machine) recordRequest(t turns.Ticket, fx []turns.Effect) []Effect
func (m *Machine) View() View
```

Don't: a noun or participle that reads as a getter but mutates state.

```go
func (m *Machine) turnEffects(fx []turns.Effect) []Effect
func (m *Machine) requested(t turns.Ticket, fx []turns.Effect) []Effect
```

#### Public names stay public

Do: the public type stays where it is. The internal package declares the value it needs, and the public package converts at the call.

```go
package store // public

// Entry is one stored record.
type Entry struct {
	Key   string
	Value []byte
	Owner string
}

// Put queues e for the next flush.
func (s *Store) Put(e Entry) {
	s.queue.Add(flush.Record{Key: e.Key, Value: e.Value})
}
```

```go
package flush // store/internal/flush

// Record is what a flush writes. It holds only what flush reads.
type Record struct {
	Key   string
	Value []byte
}
```

Don't: move the type under `internal/` and hand it back through the public package. The alias, the constant copy and the forwarding function each make the internal package part of the public API: its fields, methods and name can no longer change without breaking callers.

```go
package store

type Entry = flush.Entry // the public API is now internal/flush

const MaxValue = flush.MaxValue

func NewEntry(k string) Entry { return flush.NewEntry(k) }
```

### Functions

Do: guard clauses keep the happy path at one level.

```go
func (s *Store) Load(key string) (Entry, error) {
	if key == "" {
		return Entry{}, ErrNoKey
	}

	raw, err := s.db.Get(key)
	if err != nil {
		return Entry{}, fmt.Errorf("get %q: %w", key, err)
	}

	return decode(raw)
}
```

Don't: each check pushes the work one level deeper.

```go
func (s *Store) Load(key string) (Entry, error) {
	if key != "" {
		raw, err := s.db.Get(key)
		if err == nil {
			return decode(raw)
		} else {
			return Entry{}, err
		}
	}
	return Entry{}, ErrNoKey
}
```

Do: choose the mode once, at construction.

```go
type verifier interface{ Verify(b Block) error }

func newVerifier(trusted bool) verifier {
	if trusted {
		return skipVerifier{}
	}

	return fullVerifier{}
}
```

Don't: branch on a flag at every step.

```go
func (p *Processor) step(b Block) error {
	if !p.opts.Trusted {
		// verify
	}
	// ...
	if !p.opts.Trusted && p.opts.Strict {
		// verify again
	}
}
```

### Results

Do: a result with several parts is a named struct.

```go
// Claim is the outcome of one claim on the queue.
type Claim struct {
	// Job is the claimed job.
	Job Job

	// Attempt counts claims of this job, starting at 1.
	Attempt int

	// Deadline is when the claim lapses unless renewed.
	Deadline time.Time
}

func (q *Queue) Claim(now time.Time) (Claim, error)
```

Don't: positional results the caller must keep in order.

```go
func (q *Queue) Claim(now time.Time) (Job, int, time.Time, error)
```

## Go examples: Size caps

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

### Size caps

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

Don't: count a dependency bundle as one dependency to beat the cap. `Ports` is how dependencies arrive ([ports](../go-examples-interfaces/SKILL.md#ports)), but each field counts: this component still has nine dependencies, and calling it one argument hides that from review.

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

## Go examples: Layout and comments

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

### Layout

#### Package documentation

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

#### File order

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

#### Var blocks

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

#### Blank lines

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

#### Comment spacing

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

#### Struct literals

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

#### Loop setup

Do: the line that sets the loop up stays with it.

```go
start := time.Unix(100, 0)
for _, a := range tc.arrivals {
	b.NoteArrival(conn(a.port), a.size, start.Add(a.after))
}

got, ok := b.Measure(conn(tc.from))
```

#### Building structs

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

#### Field comments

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

#### Exported fields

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

### Step comments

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

### Comments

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

Do: change the comment in the commit that changes what it describes.

```go
// hits counts lookups answered without a fetch: from memory or
// from the disk tier. The eviction policy reads it.
hits uint64
```

Don't: add a case and leave the sentence it makes false. The next reader trusts the comment and tunes the memory tier on a number that now includes the disk.

```go
// hits counts lookups answered from memory.
hits uint64

func (c *Cache) readDisk(key string) (Entry, bool) {
	entry, ok := c.disk[key]
	if ok {
		c.hits++
	}

	return entry, ok
}
```

Do: after a rename, search for the old name in any case and inside longer names, and read every hit. Change each one that means the renamed thing; another type's method of the same name stays.

```sh
git grep -n -i 'flush' -- .
```

Don't: rename the definition and its callers only. The compiler checks those; it does not check the doc comment, the log text or the test name.

```go
// Flush writes the queued batches to the sink.
func (w *Writer) Drain(ctx context.Context) error { ... }

func TestFlushTwice(t *testing.T) { ... }
```

### The simple form

Do: use the call as it comes. A comment gives the reason only for the option that needs one.

```go
func Encode(hosts map[string]Reading) ([]byte, error) {
	// The panel lists the hosts in key order, so a random order would move them
	// at each refresh.
	return json.Marshal(hosts, json.Deterministic(true))
}
```

Don't: do the encoder's work by hand, with a comment that names a difference and no harm.

```go
func Encode(hosts map[string]Reading) ([]byte, error) {
	var out bytes.Buffer

	// The object is put together by hand, since a map would be written with its
	// keys sorted.
	out.WriteByte('{')

	for i, name := range order {
		entry, err := json.Marshal(hosts[name])
		if err != nil {
			return nil, fmt.Errorf("encode %s: %w", name, err)
		}

		if i > 0 {
			out.WriteByte(',')
		}

		fmt.Fprintf(&out, "%q:%s", name, entry)
	}

	out.WriteByte('}')

	return out.Bytes(), nil
}
```

### Long comments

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

### Constants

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
