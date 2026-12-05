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
