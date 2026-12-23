---
name: go-examples-interfaces
description: Do and Don't pairs for go-guidelines on consumer interfaces, Ports and pure functions apart from I/O. Use when Go code gains or changes an interface or a dependency.
---

# Go examples: interfaces and pure computation

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

## Interfaces

Do: the consumer declares what it calls, exported because it appears in its `Ports`.

```go
package quote

// TxSource is the part of a transaction store that Service needs.
type TxSource interface {
	Tx(ctx context.Context, id string) (Tx, error)
}

// Ports are Service's external dependencies.
type Ports struct {
	// Txs looks up the transactions Service quotes. It must be safe for
	// concurrent use.
	Txs TxSource
}

func New(p Ports) *Service {
	return &Service{
		ports: p,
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

## Method contracts

Do: each method states what an implementation must do, and what the caller must do that the signature cannot say.

```go
// Store holds applied blocks, keyed by point.
type Store interface {
	// Get returns the block at p, or ErrNotFound if none is stored there.
	// It is safe for concurrent use and does not block on writers. The
	// caller must not modify the returned block: it may be shared.
	Get(ctx context.Context, p Point) (Block, error)

	// Iter returns the blocks from p onward, in slot order. The caller
	// must Close the iterator, and must not call Put on this store until
	// it has: the iterator holds the store's read snapshot.
	Iter(ctx context.Context, p Point) (Iterator, error)
}
```

Don't: the interface is documented but its methods are not, so each implementer and caller has to guess the contract from one implementation.

```go
// Store holds applied blocks.
type Store interface {
	Get(ctx context.Context, p Point) (Block, error)
	Iter(ctx context.Context, p Point) (Iterator, error)
}
```

## One-method interfaces

Do: aim for one behaviour per interface, after the `io` package; a wider contract is composed, and one type implements several small interfaces. An interface the consumer uses as a unit may keep two or three methods.

```go
// Committer makes a batch durable.
type Committer interface {
	Commit(ctx context.Context, b Batch) error
}

// Syncer forces written data to stable storage.
type Syncer interface {
	Sync(ctx context.Context) error
}

// CommitSyncer is a Committer that can also be synced, composed as
// io.ReadWriter is composed from io.Reader and io.Writer.
type CommitSyncer interface {
	Committer
	Syncer
}

// Store implements Committer and Syncer; each consumer asks only for the one
// it calls.
type Store struct {
	// db is the write connection.
	db *sql.DB
}

func (s *Store) Commit(ctx context.Context, b Batch) error { ... }

func (s *Store) Sync(ctx context.Context) error { ... }
```

Don't: grow one interface past the cap, method by method, until every consumer depends on all of it and every fake must implement all of it. Equally, don't split a three-method interface the consumer uses as a whole just to reach one method.

```go
type Store interface {
	Commit(ctx context.Context, b Batch) error
	Sync(ctx context.Context) error
	Get(ctx context.Context, k Key) (Value, error)
	Scan(ctx context.Context, from Key) Iterator
	Stats() Stats
	Compact(ctx context.Context) error
	Close(ctx context.Context) error
}
```

## Own API

Do: the package declares the types its callers see, and its shell translates them into the internal packages' types.

```go
package blockfetch

// Header is a header the block-fetch shell may fetch a body for.
type Header struct {
	Point  ocommon.Point
	Hash   lcommon.Blake2b256
	Height uint64
}

// Ports are the shell's external dependencies.
type Ports struct {
	// Header returns the header at point, or false if the chain has none.
	Header func(point ocommon.Point) (Header, bool)
}

func (h Header) batch() batches.Header {
	return batches.Header{Point: h.Point, Hash: h.Hash, Height: h.Height}
}
```

Don't: an exported field or signature that names an internal package's type. Every caller must import `batches`, and `batches` can never move under `internal/` or change shape without breaking them.

```go
package blockfetch

type Ports struct {
	Header func(point ocommon.Point) (batches.Header, bool)
}
```

## Ports

Do: one `Ports` struct in `ports.go`, beside the consumer interfaces it names. The clock and the logger are ports too. `New` takes it, adds the component attribute to the logger, and holds it once; every method reaches a dependency through `w.ports`. Domain ports (`Store`) come first and count toward the dependency cap; system ports (`Clock`, `Logger`) come last and do not.

```go
// ports.go
package writer

// Store is the part of the block store Writer commits through.
type Store interface {
	// Commit makes b durable, or returns an error and stores nothing. It is
	// called from Writer's goroutine only, never concurrently.
	Commit(ctx context.Context, b Batch) error
}

// Clock is the part of a clock Writer uses.
type Clock interface {
	// Now returns the current time.
	Now() time.Time
}

// Ports are Writer's external dependencies. New does not take ownership
// of any of them.
type Ports struct {
	// Store receives each flushed batch. The caller closes it after
	// Writer.Close returns.
	Store Store

	// Clock stamps each batch. Tests pass a fake; nil is not allowed.
	Clock Clock

	// Logger gets the component attribute added by New. It must be safe
	// for concurrent use.
	Logger *slog.Logger
}
```

```go
// writer.go

// Writer batches blocks and commits them to its Store.
type Writer struct {
	// ports are New's dependencies, with the component attribute on Logger.
	ports Ports

	// every is the time between flushes.
	every time.Duration
}

// New returns a Writer that flushes to p.Store every interval.
func New(p Ports, every time.Duration) *Writer {
	p.Logger = p.Logger.With("component", "writer")

	return &Writer{
		ports: p,
		every: every,
	}
}

func (w *Writer) flush(ctx context.Context, b Batch) error {
	b.Stamp = w.ports.Clock.Now()

	if err := w.ports.Store.Commit(ctx, b); err != nil {
		return fmt.Errorf("flush batch %d: %w", b.Seq, err)
	}

	w.ports.Logger.Debug("batch flushed", "seq", b.Seq)

	return nil
}
```

Don't: a bundle named `Deps` held twice, once whole and once field by field, with the clock and logger copied out beside it and the clock also taken as its own argument. Two copies of one dependency can disagree, and a reader cannot tell which one a method uses.

```go
// Deps holds Writer's dependencies.
type Deps struct {
	Store  Store
	Clock  Clock
	Logger *slog.Logger
}

type Writer struct {
	deps   Deps
	store  Store        // a second copy of deps.Store
	clk    Clock        // and of deps.Clock
	logger *slog.Logger // and of deps.Logger
}

func New(d Deps, clk Clock) *Writer { // a clock in Deps and another beside it
	return &Writer{
		deps:   d,
		store:  d.Store,
		clk:    clk,
		logger: d.Logger.With("component", "writer"),
	}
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
