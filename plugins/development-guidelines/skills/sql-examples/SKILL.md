---
name: sql-examples
description: Do and Don't pairs for each sql-guidelines rule. Use when writing or reviewing SQL or database access code.
---

# SQL examples

Do and Don't pairs for the rules in [SKILL.md](../sql-guidelines/SKILL.md). Host code is Go with `database/sql`; identifiers are illustrative. Go layout follows `go-guidelines`.

## Parameters

Do: values are bound; a list is one array parameter.

```go
const txsByIDs = `SELECT id, slot FROM txs WHERE id = ANY($1) ORDER BY id`

rows, err := s.db.QueryContext(ctx, txsByIDs, pq.Array(ids))
```

```go
const usersByName = `SELECT id, name FROM users WHERE name LIKE $1 ESCAPE '\' ORDER BY id LIMIT $2`

pattern := likeEscaper.Replace(prefix) + "%"

rows, err := s.db.QueryContext(ctx, usersByName, pattern, int(lim))
```

Don't: a value in the query text, even a number, and a list joined into text.

```go
q := fmt.Sprintf("SELECT id FROM txs WHERE slot > %d AND addr = '%s'", slot, addr)
q := "SELECT id FROM txs WHERE id IN (" + strings.Join(ids, ",") + ")"
```

## Static query text

Do: each allowed sort is a complete static query; input picks a key.

```go
// txsBySort holds one static query per allowed sort order.
var txsBySort = map[string]string{
	"slot": `SELECT id, slot FROM txs WHERE addr = $1 ORDER BY slot, id LIMIT $2`,
	"time": `SELECT id, slot FROM txs WHERE addr = $1 ORDER BY created_at, id LIMIT $2`,
}

func (s *Store) Txs(ctx context.Context, addr string, sort string, lim Limit) ([]Tx, error) {
	q, ok := txsBySort[sort]
	if !ok {
		return nil, fmt.Errorf("unknown sort %q", sort)
	}

	rows, err := s.db.QueryContext(ctx, q, addr, int(lim))
	if err != nil {
		return nil, fmt.Errorf("txs for %s: %w", addr, err)
	}
	defer rows.Close()

	return scanTxs(rows)
}
```

Don't: an identifier from input, or a builder that appends clauses.

```go
q := "SELECT id, slot FROM txs WHERE addr = $1 ORDER BY " + r.URL.Query().Get("sort")

q := "SELECT id FROM txs WHERE 1=1"
if f.Addr != "" {
	q += " AND addr = '" + f.Addr + "'"
}
```

## Bounded reads

Do: a keyset page, ordered by a unique key, with a limit.

```sql
-- name: TxsAfter :many
SELECT id, slot, created_at
FROM txs
WHERE addr = $1
  AND (created_at, id) > ($2, $3)
ORDER BY created_at, id
LIMIT $4;
```

Do: an API that returns everything still reads in pages.

```go
// eachTx calls fn for every transaction of addr, one page in memory at a time.
func (s *Store) eachTx(ctx context.Context, addr string, fn func(Tx) error) error {
	var after Cursor

	for {
		page, err := s.txsAfter(ctx, addr, after, pageSize)
		if err != nil {
			return fmt.Errorf("txs for %s after %v: %w", addr, after, err)
		}

		for _, tx := range page {
			if err := fn(tx); err != nil {
				return err
			}
		}

		if len(page) < pageSize {
			return nil
		}

		after = page[len(page)-1].Cursor()
	}
}
```

Don't: no limit, and a deep `OFFSET` with an order that ties.

```sql
SELECT * FROM txs WHERE addr = $1;
SELECT * FROM txs WHERE addr = $1 ORDER BY created_at LIMIT 50 OFFSET 200000;
```

## Transactions

Do: database work only, rollback on every path, the whole body retried on a transient error.

```go
// Transfer moves amount between accounts. The body runs again from the
// start on a serialization failure.
func (s *Store) Transfer(ctx context.Context, t Transfer) error {
	return s.retry(ctx, func() error {
		return s.transferOnce(ctx, t)
	})
}

func (s *Store) transferOnce(ctx context.Context, t Transfer) error {
	tx, err := s.db.BeginTx(ctx, &sql.TxOptions{Isolation: sql.LevelSerializable})
	if err != nil {
		return fmt.Errorf("transfer %s: begin: %w", t.ID, err)
	}
	defer tx.Rollback() // no-op after Commit

	if err := debit(ctx, tx, t.From, t.Amount); err != nil {
		return fmt.Errorf("transfer %s: %w", t.ID, err)
	}

	if err := credit(ctx, tx, t.To, t.Amount); err != nil {
		return fmt.Errorf("transfer %s: %w", t.ID, err)
	}

	if err := tx.Commit(); err != nil {
		return fmt.Errorf("transfer %s: commit: %w", t.ID, err)
	}

	return nil
}
```

`retry` retries only when the dialect descriptor classifies the error as transient, with a bounded number of attempts and an interruptible backoff.

Don't: a network call and a process lock inside the transaction, a commit error ignored, and a retry of every error.

```go
s.mu.Lock()
defer s.mu.Unlock()

tx, _ := s.db.Begin()
rate, _ := s.fx.Rate(ctx, t.Currency) // HTTP call while the transaction holds row locks
tx.Exec("UPDATE accounts SET balance = balance - $1 WHERE id = $2", t.Amount*rate, t.From)
tx.Commit()

for err != nil {
	err = s.Transfer(ctx, t) // retries a constraint violation forever
}
```

## Migrations

Do: numbered files, expand then contract over two releases.

```text
migrations/
  0041_add_txs_block_hash.up.sql      ALTER TABLE txs ADD COLUMN block_hash bytea;
  0042_index_txs_block_hash.up.sql    CREATE INDEX CONCURRENTLY txs_block_hash ON txs (block_hash);
  (release N writes block_hash and block_id; a batched job backfills block_hash)
  0043_drop_txs_block_id.up.sql       (release N+1, once nothing reads block_id)
```

Don't: an edited migration that already shipped, a rename the running version still reads, and a backfill of every row in one statement.

```sql
-- 0041_add_txs_block_hash.up.sql (edited after release)
ALTER TABLE txs RENAME COLUMN block_id TO block_hash;
UPDATE txs SET block_hash = (SELECT hash FROM blocks WHERE blocks.id = txs.block_id);
```

## Indexes

Do: the index matches the query's filter and order, and the plan is checked.

```sql
CREATE INDEX txs_addr_created ON txs (addr, created_at, id);

EXPLAIN SELECT id FROM txs WHERE addr = $1 AND (created_at, id) > ($2, $3) ORDER BY created_at, id LIMIT 50;
-- Index Scan using txs_addr_created on txs
```

Don't: a new query path with no index, found later as a sequential scan in production.

```sql
SELECT id FROM txs WHERE fee > $1 ORDER BY fee DESC LIMIT 50;
-- Seq Scan on txs  (rows=48,000,000)
```

## NULL

Do: a nullable column scans into a nullable type; absence is compared with `IS`.

```go
var (
	id      int64
	retired sql.Null[time.Time]
)

if err := row.Scan(&id, &retired); err != nil {
	return Pool{}, fmt.Errorf("scan pool: %w", err)
}
```

```sql
SELECT id FROM pools WHERE retired_at IS NULL;
SELECT COALESCE(SUM(amount), 0) FROM rewards WHERE epoch = $1;
```

Don't: `= NULL`, `NOT IN` over a nullable subquery, and a `SUM` that is `NULL` over no rows.

```sql
SELECT id FROM pools WHERE retired_at = NULL;                         -- never true
SELECT id FROM pools WHERE id NOT IN (SELECT pool_id FROM retirements); -- empty if any pool_id is NULL
SELECT SUM(amount) FROM rewards WHERE epoch = $1;                     -- NULL, scanned as an error or 0
```

## Result sets

Do: close after the error check, check the iteration error, and tell "no row" from failure.

```go
func scanTxs(rows *sql.Rows) ([]Tx, error) {
	var out []Tx

	for rows.Next() {
		var tx Tx

		if err := rows.Scan(&tx.ID, &tx.Slot); err != nil {
			return nil, fmt.Errorf("scan tx: %w", err)
		}

		out = append(out, tx)
	}

	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("read txs: %w", err)
	}

	return out, nil
}
```

```go
err := s.db.QueryRowContext(ctx, keyByID, id).Scan(&k.ID, &k.Public)
if errors.Is(err, sql.ErrNoRows) {
	return Key{}, ErrNoKey
}

if err != nil {
	return Key{}, fmt.Errorf("load key %s: %w", id, err)
}
```

Don't: no `Close`, no `Err`, and a missing row reported as a failure.

```go
rows, _ := s.db.QueryContext(ctx, q, addr)
for rows.Next() {
	rows.Scan(&tx.ID, &tx.Slot)
	out = append(out, tx)
}
return out, nil // a dropped connection reads as a short page
```

## Context

Do: the caller's context on every call.

```go
res, err := s.db.ExecContext(ctx, deleteExpired, cutoff)
```

Don't: calls the caller cannot cancel.

```go
res, err := s.db.Exec(deleteExpired, cutoff)
rows, err := s.db.QueryContext(context.Background(), q)
```

## Dialects

Do: one descriptor per engine, chosen at construction; the same tests run against each engine.

```go
// dialect is what differs between the supported engines.
type dialect struct {
	// upsertKey is the static upsert query for the key table.
	upsertKey string

	// transient reports whether err is worth retrying the transaction for.
	transient func(err error) bool
}

var (
	postgres = dialect{
		upsertKey: `INSERT INTO keys (id, public) VALUES ($1, $2) ON CONFLICT (id) DO UPDATE SET public = EXCLUDED.public`,
		transient: pgTransient,
	}

	mysql = dialect{
		upsertKey: `INSERT INTO keys (id, public) VALUES (?, ?) ON DUPLICATE KEY UPDATE public = VALUES(public)`,
		transient: mysqlTransient,
	}
)
```

```go
func TestStore(t *testing.T) {
	for _, engine := range []string{"postgres", "mysql", "sqlite"} {
		t.Run(engine, func(t *testing.T) {
			s := newTestStore(t, engine) // a container per engine

			runStoreTests(t, s)
		})
	}
}
```

Don't: a switch on the engine inside each query function, and tests that only ever run on SQLite.

```go
func (s *Store) PutKey(ctx context.Context, k Key) error {
	switch s.engine {
	case "postgres":
		// ...
	case "mysql":
		// ...
	}
}
```

## Generated query code

Do: the query file is the source; the Go is generated and checked in CI.

```sql
-- queries/keys.sql
-- name: KeyByID :one
SELECT id, public FROM keys WHERE id = $1;
```

```sh
sqlc generate && git diff --exit-code   # CI: generated code is current
```

Don't: an edit to the generated file, lost at the next `sqlc generate`.

```go
// Code generated by sqlc. DO NOT EDIT.
func (q *Queries) KeyByID(ctx context.Context, id string) (Key, error) {
	row := q.db.QueryRowContext(ctx, keyByID+" FOR UPDATE", id) // hand edit
```
