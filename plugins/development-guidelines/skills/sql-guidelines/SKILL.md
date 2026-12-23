---
name: sql-guidelines
description: SQL rules for writing, migrating or reviewing code that talks to a relational database, in any language and engine - bound parameters, static query text with allowlisted identifiers, bounded reads and keyset pagination, transactions and retries, migrations, indexes, NULL handling, closing result sets, a context on every call, dialect portability and generated query code (sqlc). Use before writing or reviewing SQL or database access code, together with core-guidelines and the language skill.
---

# SQL guidelines

Database applications of `core-guidelines` (untrusted input, errors, I/O, lifecycle), for any host language and engine. Every rule has a Do and Don't example in [references/examples.md](../sql-examples/SKILL.md); the host language there is Go with `database/sql`, and the same shapes apply elsewhere.

## Parameters ([examples](../sql-examples/SKILL.md#parameters))

- Every value reaches the database as a bound parameter (`?`, `$1`, `:name`). Never concatenate, format or interpolate a value into query text, not even one that is already validated or numeric.
- A list of values is one parameter: an array parameter (`= ANY($1)`) where the engine has one, otherwise a temporary table or fixed-size batches, each batch size with its own static query.
- `LIKE` patterns are parameters too; escape `%`, `_` and the escape character in the value, and name the escape character with `ESCAPE`.

## Static query text ([examples](../sql-examples/SKILL.md#static-query-text))

- Query text is a constant: a literal, a named constant, an embedded `.sql` file or generated code. Nothing assembles it at run time.
- When an identifier must vary (a sort column, a per-shard table), each allowed choice maps to a complete static query, or to an identifier from a fixed allowlist in code. Input only selects a key of that map; it never becomes text.
- Optional filters are one static query per combination where the combinations are few. A clause builder that appends text is string building with extra steps.

## Bounded reads ([examples](../sql-examples/SKILL.md#bounded-reads))

- A query that can return many rows has a `LIMIT`, from a validated value with a maximum, so one call never reads an unbounded result into memory.
- Page with a keyset: `WHERE (created_at, id) > ($1, $2) ORDER BY created_at, id LIMIT $3`. No `OFFSET` for deep pages: the database reads and discards every skipped row, and rows inserted between pages shift the window.
- Every `ORDER BY` that pages ends with a unique key, so pages neither skip nor repeat rows.
- Where an API must return everything (a client-facing API whose policy forbids a default limit), the code still reads in keyset pages and streams them out; the bound is on memory, not on the answer.

## Transactions ([examples](../sql-examples/SKILL.md#transactions))

- One transaction per unit of work that must be atomic. Begin it as late as possible and end it as early as possible.
- Inside a transaction, only database work: no network call, no wait on a channel or another component, no user interaction. No process lock is held across a transaction either: the hold then lasts as long as the slowest query, and the database's locks and the process's lock can deadlock each other.
- Every transaction ends on every path: commit, or roll back. A deferred rollback that is a no-op after commit covers the early returns.
- Retry the whole transaction, and only it, on the engine's transient errors: busy or locked (SQLite `SQLITE_BUSY`), serialization failure (PostgreSQL `40001`), deadlock (PostgreSQL `40P01`, MySQL `1213`). The body is a function of its inputs, so a retry recomputes everything; the backoff is bounded and interruptible. Never retry other errors, and never retry part of a transaction.
- Name the isolation level where correctness depends on it.
- On a serialized resource (a single writer connection), keep transactions short and measure changes to them (see core Concurrency).

## Migrations ([examples](../sql-examples/SKILL.md#migrations))

- Schema changes are numbered migration files applied in order by one tool that records the applied version in the database. No ad hoc DDL in application code.
- A shipped migration is never edited; fix forward with a new one.
- A migration runs in one transaction where the engine allows DDL in a transaction; otherwise it is idempotent (`IF NOT EXISTS`) and safe to run again.
- Expand, then contract: add the new column or table, ship code that writes both, backfill, switch reads, and drop the old one in a later release. Never rename or drop what the running version still reads.
- A large backfill runs in bounded batches outside the schema migration's transaction, so it neither holds locks for minutes nor fails as one unit.
- Test migrations from the oldest supported schema, with data in it.

## Indexes ([examples](../sql-examples/SKILL.md#indexes))

- Every query path has an index that serves its `WHERE` and its `ORDER BY`. Check the plan (`EXPLAIN`) for each new or changed query, and pin the plan of hot queries in a test where the engine allows.
- The referencing side of every foreign key is indexed.
- Build an index on a live table online where the engine can (`CREATE INDEX CONCURRENTLY`), in its own migration.
- Drop an index only after showing no query uses it.

## NULL ([examples](../sql-examples/SKILL.md#null))

- Columns are `NOT NULL` unless absence means something; say what it means in the schema.
- Scan a nullable column into a nullable type. A `NULL` scanned into a plain value fails, or worse, reads as zero.
- `= NULL` is never true: use `IS NULL` or `IS NOT DISTINCT FROM`. `NOT IN` over a list or subquery that contains `NULL` matches nothing.
- `SUM`, `MAX` and the like return `NULL` over no rows; `COALESCE` them where zero is meant.

## Result sets ([examples](../sql-examples/SKILL.md#result-sets))

- Close every result set on every path, right after the error check of the call that opened it.
- Check the iteration error after the loop. A loop that stops on a dropped connection otherwise reads as a short, successful result.
- "No row" is its own result, not a failure: test for it (`sql.ErrNoRows`) and return a typed not-found.
- Check the affected row count where a change must touch exactly one row.

## Context ([examples](../sql-examples/SKILL.md#context))

- Every database call carries the caller's context, so cancellation and deadlines reach the database: no call without one, and no `context.Background()` below the top level.

## Dialects ([examples](../sql-examples/SKILL.md#dialects))

- Where several engines are supported, every query runs in tests against each of them, not only the default one (containers in CI).
- What differs between engines (placeholders, upsert syntax, `RETURNING`, array parameters, error codes) lives in one descriptor per engine, chosen at construction (core: strategy by descriptor), never in a switch inside a query function.
- Store times in UTC with an explicit type; mind integer widths, boolean types, collation and case sensitivity, which differ between engines.

## Generated query code ([examples](../sql-examples/SKILL.md#generated-query-code))

- Where a generator such as sqlc is present, the schema and the `.sql` query files are the source of truth. Generated code is regenerated, never edited, and CI fails when it is stale.
- A hand-written query beside generated ones for the same tables says why in a comment.

## Errors and secrets

- Wrap each error with the operation and non-sensitive identifiers (the table, the key), keeping the driver error matchable.
- A connection string with credentials, and any sensitive parameter value, never appears in an error or a log.

## Review checklist

- [ ] Values bound as parameters; query text static; varying identifiers from an allowlist of complete queries
- [ ] Reads limited and paged by keyset, ordered by a unique key
- [ ] Transactions short, database-only, ended on every path, retried whole on transient errors only
- [ ] Migrations numbered, never edited after shipping, expand-then-contract, backfills batched
- [ ] An index for every query path; plans checked
- [ ] NULL scanned into nullable types and compared with `IS`
- [ ] Result sets closed, iteration errors checked, no-row distinguished
- [ ] A context on every call
- [ ] Every supported engine tested; engine differences in a descriptor
- [ ] Generated query code current and unedited
