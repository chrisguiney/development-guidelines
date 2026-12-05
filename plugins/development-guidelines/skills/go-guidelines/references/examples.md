# Go examples

Do and Don't pairs for each rule in `SKILL.md`. Identifiers are illustrative.

## Scope of a change

Do: two commits, each reviewable on its own.

```text
refactor: extract fee calculation from Quote      (no behaviour change, tests unchanged)
fix: round fee up to the next whole unit          (one line plus a failing-first test)
```

Don't: one commit that fixes rounding, renames three types, moves two files and reorders imports.

```text
fix: fee rounding and cleanup                     (412 lines changed; the fix is 1 of them)
```

Do: a surgical fix when you are not refactoring.

```diff
-	return base + size*perByte
+	return base + (size*perByte+999)/1000*1000
```

Don't: the same fix with the function rewritten around it.

```diff
-func calc(b, s, p uint64) uint64 {
-	return b + s*p
-}
+func fee(size int, p Params) uint64 {
+	var total uint64 = p.Base
+	// ... 20 new lines ...
+}
```

Do: a reviewed plan, then small steps that each land green.

```text
plan: split Store into cache, writer, reader     (reviewed; diagram; 6 steps; benchmarks named)
refactor: move Entry and errors to store/types    (step 1 of 6)
refactor: extract writer behind Committer         (step 2 of 6)
...
```

Don't: start pulling threads and see where it goes.

```text
refactor: start splitting Store                   (3,800 lines, 41 files, tests disabled "for now")
wip: more splitting
fix: tests after split
```

## Naming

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

### Type aliases

Do: a moved type keeps its old name through an alias, marked deprecated, so callers move in their own time.

```go
package store

// Entry is the old name of entry.Entry.
//
// Deprecated: use entry.Entry.
type Entry = entry.Entry
```

Don't: a defined type in place of the alias, or the old name deleted in the move. A defined type has none of the original's methods and needs a conversion at every call; a deletion breaks every caller at once.

```go
type Entry entry.Entry // a new type, not the old one
```

## Functions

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

Don't: a `Deps` or `Config` bundle to beat the dependency count. The component still has nine dependencies; the bundle hides the count from review, and a field left unset is found at run time.

```go
// Deps is everything Writer needs, so New takes one argument.
type Deps struct {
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

func New(d Deps) *Writer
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

## Results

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

Do: each type, then its constructor, then its methods; free functions last.

```go
type Pool struct{ ... }

func NewPool(size int) *Pool { ... }

func (p *Pool) Get(ctx context.Context) (*Conn, error) { ... }

func (p *Pool) Put(c *Conn) { ... }

type Conn struct{ ... }

func (c *Conn) Close() error { ... }

func dialTimeout(cfg Config) time.Duration { ... }
```

Don't: methods of two types woven together, the constructor far from its type, helpers in between.

```go
type Pool struct{ ... }

type Conn struct{ ... }

func (p *Pool) Get(ctx context.Context) (*Conn, error) { ... }

func dialTimeout(cfg Config) time.Duration { ... }

func (c *Conn) Close() error { ... }

func NewPool(size int) *Pool { ... }

func (p *Pool) Put(c *Conn) { ... }
```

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
func (m *Machine) Finish() ([]Effect, error) {
	fx, err := m.publish.Finish()
	if err != nil {
		return nil, fmt.Errorf("finish: %w", err)
	}
	out := forwardSettles(fx, nil)
	m.verify()
	return out, nil
}
```

Do: a blank line after the check's closing brace, and the self-check on its own.

```go
func (m *Machine) Finish() ([]Effect, error) {
	fx, err := m.publish.Finish()
	if err != nil {
		return nil, fmt.Errorf("finish: %w", err)
	}

	out := forwardSettles(fx, nil)

	m.verify()

	return out, nil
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
s.eval(steps{
	effects: fx,
	now:     now,
})

id, admitted := enqueued(fx)
```

Do: one group per step: the guard, the state removed, the child call with its check, the translation, the self-check, the return.

```go
func (m *Machine) PublishDone(id uint64) ([]Effect, error) {
	if id == 0 || id != m.inflight {
		return nil, ErrNotPublishing
	}

	w := m.writers[id]
	delete(m.writers, id)
	m.inflight = 0

	fx, err := m.publish.Published(w.generation)
	check.Post(err == nil, "publish requests are monotone")

	out := forwardSettles(fx, nil)
	out = m.drain(m.applyPinEffects(m.pins.PublishDone(), 0, out))

	m.verify()

	return out, err
}
```

Don't: every step in one block.

```go
func (m *Machine) PublishDone(id uint64) ([]Effect, error) {
	if id == 0 || id != m.inflight {
		return nil, ErrNotPublishing
	}
	w := m.writers[id]
	delete(m.writers, id)
	m.inflight = 0
	fx, err := m.publish.Published(w.generation)
	check.Post(err == nil, "publish requests are monotone")
	out := forwardSettles(fx, nil)
	out = m.drain(m.applyPinEffects(m.pins.PublishDone(), 0, out))
	m.verify()

	return out, err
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

### Building structs

Do: compute every field, then build the value once.

```go
func NewWorker(clk Clock, sink Sink, every time.Duration, logger *slog.Logger) *Worker {
	if every <= 0 {
		every = time.Second
	}

	return &Worker{
		clk:    clk,
		sink:   sink,
		every:  every,
		logger: logger.With("component", "worker"),
	}
}
```

Don't: build a half-empty value and patch it, so a reader has to scan the whole function to learn what it holds.

```go
func NewWorker(clk Clock, sink Sink, every time.Duration, logger *slog.Logger) *Worker {
	w := &Worker{}
	w.clk = clk
	w.sink = sink
	w.every = every
	if w.every <= 0 {
		w.every = time.Second
	}
	w.logger = logger.With("component", "worker")
	return w
}
```

### Field comments

Do: each field says what it holds and how it is used.

```go
type Worker struct {
	// clk supplies the time for each tick; tests pass a fake clock.
	clk Clock

	// sink receives each flushed batch; a failed write keeps the batch for the next tick.
	sink Sink

	// every is the time between flushes. NewWorker defaults it to one second.
	every time.Duration

	// logger is tagged with component=worker.
	logger *slog.Logger
}
```

Don't: a reader has to find every use of a field to learn what it is.

```go
type Worker struct {
	clk    Clock
	sink   Sink
	every  time.Duration // interval
	logger *slog.Logger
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

## Interfaces

Do: the consumer declares what it calls, exported because it appears in `New`.

```go
package quote

// TxSource is the part of a transaction store that Service needs.
type TxSource interface {
	Tx(ctx context.Context, id string) (Tx, error)
}

func New(src TxSource) *Service {
	return &Service{
		src: src,
	}
}
```

```go
package store

type Store struct{ ... }

func New(db *sql.DB) *Store
func (s *Store) Tx(ctx context.Context, id string) (Tx, error)
func (s *Store) Put(ctx context.Context, tx Tx) error
```

Don't: the producer declares a mirror of itself and returns it.

```go
package store

type IStore interface {
	Tx(ctx context.Context, id string) (Tx, error)
	Put(ctx context.Context, tx Tx) error
	Delete(ctx context.Context, id string) error
	List(ctx context.Context) ([]Tx, error)
}

type StoreImpl struct{ ... }

func NewStore(db *sql.DB) IStore { return &StoreImpl{db: db} }
```

Do: one purpose, a few methods, a plain role name.

```go
// Sink receives flushed batches.
type Sink interface {
	Write(ctx context.Context, b Batch) error
}
```

Don't: an `-erer` name, and one interface that serves several purposes.

```go
type Flusherer interface {
	Flush(ctx context.Context) error
}

type BatchManager interface {
	Write(ctx context.Context, b Batch) error
	Stats() Stats
	SetLimit(n int)
	Subscribe() <-chan Event
	Close() error
}
```

## Pure computation

Do:

```go
// fee is pure: tested with a table of inputs.
func fee(size int, p Params) uint64 {
	return p.Base + uint64(size)*p.PerByte
}

func (s *Service) Quote(ctx context.Context, id string) (uint64, error) {
	tx, err := s.db.Tx(ctx, id)
	if err != nil {
		return 0, fmt.Errorf("quote %s: %w", id, err)
	}

	p, err := s.db.Params(ctx)
	if err != nil {
		return 0, fmt.Errorf("quote %s: params: %w", id, err)
	}

	return fee(tx.Size, p), nil
}
```

Don't: the calculation can only be tested with a database.

```go
func (s *Service) Quote(ctx context.Context, id string) (uint64, error) {
	tx, err := s.db.Tx(ctx, id)
	if err != nil {
		return 0, err
	}
	base, _ := s.db.Param(ctx, "base")
	fee := base
	for i := 0; i < tx.Size; i++ {
		per, _ := s.db.Param(ctx, "per_byte")
		fee += per
	}
	return fee, nil
}
```

## Errors

Do:

```go
func (s *Store) Load(ctx context.Context, id string) (Key, error) {
	raw, err := s.db.Get(ctx, id)
	if err != nil {
		return Key{}, fmt.Errorf("load key %s: %w", id, err)
	}

	k, err := parseKey(raw)
	if err != nil {
		return Key{}, fmt.Errorf("parse key %s: %w", id, err)
	}

	return k, nil
}

// Secret is key material. Every way of printing it prints "[redacted]".
type Secret []byte

const redacted = "[redacted]"

func (Secret) String() string { return redacted }

func (Secret) GoString() string { return redacted }

// Format covers %v, %x, %q and the rest; Formatter has no error result.
func (Secret) Format(f fmt.State, _ rune) { _, _ = io.WriteString(f, redacted) }

func (Secret) MarshalJSON() ([]byte, error) { return json.Marshal(redacted) }

func (Secret) LogValue() slog.Value { return slog.StringValue(redacted) }
```

Don't: I/O without an error return, an unwrapped error, and a secret in both the error and the log.

```go
func (s *Store) Load(id string) Key {
	raw, _ := s.db.Get(context.Background(), id)
	k, err := parseKey(raw)
	if err != nil {
		log.Printf("bad key %x: %v", raw, err)
		panic(fmt.Errorf("invalid key material %x", raw))
	}
	return k
}

return err // which call failed, and on what?
```

## Logging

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

## Cancellation

Do: return a cancellation without logging it; log a failure of one job and go on; return a fatal failure to the group that runs the loop ([goroutine failure](#goroutine-failure)).

```go
func (c *Consumer) loop(ctx context.Context) error {
	for {
		job, err := c.queue.Next(ctx)
		if errors.Is(err, context.Canceled) {
			return nil // shutdown: expected, nothing to report
		}

		if err != nil {
			return fmt.Errorf("take job: %w", err) // fatal: the group stops its siblings, Close returns it
		}

		if err := c.run(ctx, job); err != nil && !errors.Is(err, context.Canceled) {
			c.logger.Warn("run job", "job_id", job.ID, "error", err)
		}
	}
}
```

Don't: an error line on every clean shutdown.

```go
job, err := c.queue.Next(ctx)
if err != nil {
	c.logger.Error("take job", "error", err) // "context canceled" at every stop
	return err
}
```

## Untrusted input

Do:

```go
type Limit int

func parseLimit(s string) (Limit, error) {
	n, err := strconv.Atoi(s)
	if err != nil || n < 1 || n > 1000 {
		return 0, fmt.Errorf("limit must be 1 to 1000, got %q", s)
	}

	return Limit(n), nil
}
```

SQL examples (parameters, static query text with an allowlisted sort, result sets) are in [`sql-guidelines`](../../sql-guidelines/references/examples.md).

Don't: user input pasted into SQL and a shell, with no bound on the body.

```go
body, _ := io.ReadAll(r.Body)
addr := r.URL.Query().Get("addr")
q := fmt.Sprintf("SELECT * FROM txs WHERE addr = '%s' ORDER BY %s", addr, r.URL.Query().Get("sort"))
rows, _ := db.Query(q)

exec.Command("sh", "-c", "tar xf "+r.URL.Query().Get("file")).Run()
```

## Confined paths

Do: a user-named path is opened through an `os.Root`, which refuses `..`, absolute paths and symlinks that leave it.

```go
// New opens the export directory once; every user-named file is opened under it.
func New(dir string) (*Server, error) {
	root, err := os.OpenRoot(dir)
	if err != nil {
		return nil, fmt.Errorf("open export dir %s: %w", dir, err)
	}

	return &Server{
		root: root,
	}, nil
}

func (s *Server) open(name string) (*os.File, error) {
	f, err := s.root.Open(name)
	if err != nil {
		return nil, fmt.Errorf("open export %q: %w", name, err)
	}

	return f, nil
}
```

Don't: join and check a prefix. A symlink inside the directory still leads out, and the check is easy to get subtly wrong.

```go
p := filepath.Join(s.dir, name)
if !strings.HasPrefix(p, s.dir) {
	return nil, errEscape
}
f, err := os.Open(p) // a symlink under s.dir can point anywhere
```

## Peer limits

These limits are for peers and protocol inputs. A client-facing API follows its project's policy; where that forbids default limits, a limit is an option the client turns on.

Do: a depth limit on nested input, checked as the walk descends.

```go
// maxDepth bounds nesting in a peer's message; real messages use fewer than 8.
const maxDepth = 64

func decodeValue(d *Decoder, depth int) (Value, error) {
	if depth > maxDepth {
		return Value{}, fmt.Errorf("decode: nested deeper than %d: %w", maxDepth, ErrTooDeep)
	}

	if !d.IsArray() {
		return d.Scalar()
	}

	return decodeArray(d, depth+1)
}
```

Don't: recursion with no depth limit. A peer sends a few kilobytes of opening brackets and the goroutine's stack overflows, which crashes the process.

```go
func decodeValue(d *Decoder) (Value, error) {
	if d.IsArray() {
		return decodeArray(d) // calls decodeValue for every element
	}

	return d.Scalar()
}
```

Do: a deadline on every read from a peer, renewed per message, from the injected clock.

```go
func (p *Peer) readMessage() (Message, error) {
	if err := p.conn.SetReadDeadline(p.clk.Now().Add(p.idle)); err != nil {
		return Message{}, fmt.Errorf("peer %s: set deadline: %w", p.id, err)
	}

	return p.codec.Read(p.conn)
}
```

Don't: a read with no deadline. A silent peer holds the goroutine and its buffers until the TCP keepalive gives up, hours later.

```go
msg, err := p.codec.Read(p.conn)
```

Do: a quota per peer with backpressure. A peer over its in-flight quota is not read from until it drops back under.

```go
// serve reads requests while the peer is under its quota of in-flight
// requests; past it, the peer waits and TCP pushes back on its sender.
func (p *Peer) serve(ctx context.Context) error {
	for {
		if err := p.inflight.Acquire(ctx, 1); err != nil {
			return fmt.Errorf("peer %s: wait for quota: %w", p.id, err)
		}

		req, err := p.readMessage()
		if err != nil {
			p.inflight.Release(1)

			return fmt.Errorf("peer %s: read: %w", p.id, err)
		}

		p.work.enqueue(p.id, req) // the worker releases the slot when done
	}
}
```

Don't: read as fast as the peer sends and queue without bound. One fast peer fills memory for everyone.

```go
for {
	req, _ := p.readMessage()
	p.pending = append(p.pending, req)
}
```

Do: errors a peer can trigger are logged at a limited rate and always counted.

```go
func (p *Peer) reject(err error) {
	p.metrics.rejected.WithLabelValues(reason(err)).Inc()

	if p.logLimit.Allow() { // a rate.Limiter per peer: 1 line per second, burst 5
		p.logger.Warn("rejected message", "peer", p.id, "error", err)
	}
}
```

Don't: a log line per bad message. A peer that sends garbage in a loop fills the disk and drowns every other line.

```go
p.logger.Warn("rejected message", "peer", p.id, "error", err)
```

Do: check arithmetic on untrusted lengths before slicing or allocating.

```go
func field(buf []byte, off, n uint64) ([]byte, error) {
	end, carry := bits.Add64(off, n, 0)
	if carry != 0 || end > uint64(len(buf)) {
		return nil, fmt.Errorf("field %d+%d past %d bytes: %w", off, n, len(buf), ErrTruncated)
	}

	return buf[off:end], nil
}
```

Don't: add first and compare after. `off + n` wraps around, the bound check passes, and the slice panics or reads the wrong bytes.

```go
if off+n > uint64(len(buf)) {
	return nil, ErrTruncated
}

return buf[off : off+n], nil
```

Do: compare secrets in constant time.

```go
if subtle.ConstantTimeCompare(got, p.token) != 1 {
	return ErrUnauthorized
}
```

Don't: `bytes.Equal` or `==` on a secret. Both stop at the first differing byte, so response time leaks how much of a guess was right.

```go
if string(got) == string(p.token) {
	return nil
}
```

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

## Lifecycle

Do: a goroutine owner starts in `New`; `Close(ctx)` refuses, cancels and waits, and returns only once the loop has exited ([Close](../../core-guidelines/SKILL.md#close)).

```go
// New starts the flush loop. Close stops it.
func New(clk Clock, sink Sink, every time.Duration, logger *slog.Logger) *Batcher {
	var (
		stop, cancel   = context.WithCancel(context.Background())
		abort, abandon = context.WithCancel(context.Background())
	)

	b := &Batcher{
		clk:     clk,
		sink:    sink,
		every:   every,
		logger:  logger.With("component", "batcher"),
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
		b.logger.Warn("close waiting for the flush loop", "queued", b.queued())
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

## Effects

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
func (g *Gate) eval(effects []Effect) {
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

### One behaviour per effect

Don't make the effect evaluator branch between behaviours; use different effects to accomplish different behaviours.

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

### Child effects

Do: one translator per child, called by every input that steps it; a dropped effect goes through one helper that says why.

```go
// Begin opens a transition for a new writer.
func (m *Machine) Begin() (uint64, []Effect) {
	id := m.enqueue(writer{})

	out := m.applyPinEffects(m.pins.WriterRequest(id, pins.Instant), nil)

	m.verify()

	return id, out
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
func (m *Machine) Begin() (uint64, []Effect) {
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

	return id, out
}
```

## Commands

Do: an input is a value with one `Apply`; the shell runs it through one private entry.

```go
package commands

// Leave ends the turn held by Ticket.
type Leave struct {
	// Ticket is the turn being left.
	Ticket turns.Ticket
}

// Apply steps m with the leave.
func (c Leave) Apply(m *state.Machine, now time.Time) ([]state.Effect, error) {
	return m.Leave(c.Ticket, now)
}
```

```go
// leave ends turn t; Turn.End calls it.
func (s *Shell) leave(t turns.Ticket) error {
	return s.do(commands.Leave{Ticket: t})
}

// do locks, applies cmd, unlocks and performs the effects.
func (s *Shell) do(cmd commands.Input) error {
	out, err := s.apply(cmd)
	if err != nil {
		return fmt.Errorf("%T: %w", cmd, err)
	}

	s.eval(out)

	return nil
}
```

Don't: a handle that builds a closure over the machine and hands it to the shell.

```go
func (t Turn) End() error {
	return t.do(func(m *state.Machine, now time.Time) ([]state.Effect, error) {
		return m.Leave(t.ticket, now)
	})
}
```

## Diagrams

Do: the machine's `README.md` has a state diagram; each transition is labelled with its input and, after a `/`, the effects it emits.

````markdown
<!-- gate/README.md -->

# gate

## Machine

```mermaid
stateDiagram-v2
  [*] --> Free
  Free --> Held: Acquire(w) / Grant(w)
  Held --> Held: Acquire(w) (queued)
  Held --> Held: Release(w) / Grant(next)
  Held --> Free: Release(w) (queue empty) / Changed
  Held --> Held: Deadline(w) / Expire(w)
```
````

Do: the shell's `README.md` has a sequence diagram of each main operation, with the handle lifecycle and where the lock is held.

````markdown
<!-- gate/README.md -->

## Shell

```mermaid
sequenceDiagram
  participant C as Caller
  participant S as Gate (shell)
  participant M as Machine
  participant W as Waker (goroutine)

  C->>S: StartWrite(ctx)
  activate S
  Note over S: mu held
  S->>M: Acquire(w)
  M-->>S: effects [Grant(w)]
  deactivate S
  S->>W: perform Grant(w)
  W-->>C: Permit
  C->>S: Permit.End()
  activate S
  Note over S: mu held
  S->>M: Release(w)
  M-->>S: effects [Changed]
  deactivate S
  C->>S: Close(ctx)
  activate S
  Note over S: mu held
  S->>M: Close()
  M-->>S: effects [Refused, Cancel(outstanding)]
  deactivate S
  Note over S: wait for every Permit.End(); on ctx.Done() escalate, log, keep waiting
  S->>W: join
  S-->>C: nil, no permit outstanding
```
````

Don't: a diagram that has drifted from the code, or no diagram at all.

````markdown
```mermaid
stateDiagram-v2
  Free --> Held
```
````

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
func (g *Gate) StartWrite(ctx context.Context) (Permit, error)

// End returns the permit. It never waits.
func (p Permit) End()

// flush needs the permit, so it cannot run without one.
func (g *Gate) flush(p Permit, b Batch) error

// Close refuses new permits, cancels the outstanding one's context and waits
// for its End. If ctx ends first it logs the permits still held and keeps
// waiting; it returns only when none is outstanding.
func (g *Gate) Close(ctx context.Context) error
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

		p.End()
		require.NoError(t, <-done)
		require.Zero(t, g.Outstanding())

		p.End() // no-op after Close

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

## Broadcast wake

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

## Wait set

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

## Snapshot publication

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

## Generations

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

## Transactional outbox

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

## Publish and subscribe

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

## Descriptor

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

## Clock

Do: each package declares the clock methods it calls; production and tests share one implementation each.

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
		b := batch.New(clk, sink, time.Second, slog.New(slog.DiscardHandler))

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
	t := time.NewTimer(b.every)
	...
	if time.Since(b.last) > b.every { ... }
}
```

```go
// main.go
clk := clock.NewFake(time.Now())
```

## Assertions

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

## Slow checks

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

## Lock-held checks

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

## Metrics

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

## Traces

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
	defer p.End()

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

Do: the diagram sits in the package doc comment, in `doc.go`.

````go
// doc.go

// Package writer owns the single database write connection.
//
//	```mermaid
//	flowchart LR
//	  apply --> writer --> db[(database)]
//	  rollback --> writer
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

## Testing

Do: the constructor takes the dependencies; the test injects fakes, closes the component and checks for leaks.

```go
func TestWorkerFlushesOnTick(t *testing.T) {
	defer goleak.VerifyNone(t)

	synctest.Test(t, func(t *testing.T) {
		clk := clock.NewFake(start)
		sink := &recordSink{}
		w := NewWorker(clk, sink, time.Second, slog.New(slog.DiscardHandler))

		clk.Advance(time.Second)
		synctest.Wait()
		require.Len(t, sink.batches, 1)

		require.NoError(t, w.Close(t.Context()))
	})
}
```

Don't: a struct literal with half its fields, a package-level seam, and a sleep.

```go
var nowFunc = time.Now // seam

func TestWorkerFlushesOnTick(t *testing.T) {
	nowFunc = func() time.Time { return fixed }
	w := &Worker{sink: &recordSink{}, every: time.Millisecond}
	w.Start()
	time.Sleep(50 * time.Millisecond)
	// no Close, no leak check
}
```

## Table tests

Do: one case per entry, named, run as a subtest. The case table lives inside the test function; its data lines do not count toward the function-length cap ([size caps](#size-caps)).

```go
func TestFee(t *testing.T) {
	tests := []struct {
		// name describes the case.
		name string

		// size is the transaction size in bytes.
		size int

		// want is the expected fee.
		want uint64
	}{
		{
			name: "empty",
			size: 0,
			want: 155381,
		},
		{
			name: "one kilobyte",
			size: 1024,
			want: 200437,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			require.Equal(t, tt.want, fee(tt.size, params))
		})
	}
}
```

Don't: a copied assertion per case. A failure names a line, not a case, and a new case is another copy.

```go
func TestFee(t *testing.T) {
	require.Equal(t, uint64(155381), fee(0, params))
	require.Equal(t, uint64(200437), fee(1024, params))
}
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

## Property tests

Do: a rapid state machine against a small reference model, checking every invariant after every action.

```go
func TestMachineKeepsFIFO(t *testing.T) {
	rapid.Check(t, func(t *rapid.T) {
		m := New(2)
		ref := newModel(2) // a slice of waiters and a free count

		t.Repeat(map[string]func(*rapid.T){
			"request": func(t *rapid.T) {
				id := ID(rapid.IntRange(1, 9).Draw(t, "id"))
				require.Equal(t, ref.request(id), m.Request(id))
			},
			"release": func(t *rapid.T) {
				if ref.holders() == 0 {
					t.Skip("nothing to release")
				}

				id := rapid.SampledFrom(ref.holding()).Draw(t, "id")
				require.Equal(t, ref.release(id), m.Release(id))
			},
			"": func(t *rapid.T) {
				requireFIFO(t, m.View(), ref)
			},
		})
	})
}
```

Do: a native fuzz target over the same invariants, seeded so every effect appears.

```go
func FuzzMachineOps(f *testing.F) {
	f.Add([]byte{opRequest, 1, opRequest, 2, opRelease, 1}) // Grant
	f.Add([]byte{opRequest, 1, opExpire, 1})                // Expire
	f.Add([]byte{opRequest, 1})                             // Changed

	f.Fuzz(func(t *testing.T, ops []byte) {
		m := New(1)

		for _, op := range decode(ops) {
			op.apply(m)

			requireInvariants(t, m)
		}
	})
}
```

Do: a run that expects failures leaves the tree clean.

```sh
go test -run TestMachineKeepsFIFO -rapid.nofailfile ./queue/
git status --porcelain
```

Don't: only hand-picked tables for a machine with interleaving inputs, and a property test whose failure file lands in the next commit.

## Mutation proof

Do: name the mutation and the test that catches it, in the commit body.

```text
fix: grant waiters in arrival order

Fail-before: drop the head-of-queue check in Machine.admit -> TestMachineKeepsFIFO fails
```

Don't: a mutation caught only because the package timed out. Nothing names the invariant, and a slower machine would pass.

```text
Fail-before: drop the head-of-queue check -> go test panics: test timed out after 10m
```

## Networking tests

Do:

```go
ln, err := net.Listen("tcp", "127.0.0.1:0")
require.NoError(t, err)

// NewServer takes the listener, not a port, and starts serving on it. Close
// stops it, closes the listener and joins every goroutine it started.
srv := NewServer(ln)
t.Cleanup(func() { require.NoError(t, srv.Close(context.Background())) })

conn, err := net.Dial("tcp", ln.Addr().String())
require.NoError(t, err)
```

Don't: a fixed port collides with parallel tests and anything else on the machine.

```go
srv := NewServer(":3001")
```

Don't: probe-then-bind races; the port can be taken between `Close` and `Listen`.

```go
func freePort() int {
	l, _ := net.Listen("tcp", "127.0.0.1:0")
	defer l.Close()
	return l.Addr().(*net.TCPAddr).Port
}

srv := NewServer(fmt.Sprintf(":%d", freePort()))
```
