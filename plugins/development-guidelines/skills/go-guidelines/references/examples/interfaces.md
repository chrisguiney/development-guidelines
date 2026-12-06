# Go examples: Interfaces and pure computation

Do and Don't pairs for the rules in [SKILL.md](../../SKILL.md); the [index](../examples.md) lists every topic. Identifiers are illustrative.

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

// Deps holds the shell's dependencies.
type Deps struct {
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

type Deps struct {
	Header func(point ocommon.Point) (batches.Header, bool)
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
