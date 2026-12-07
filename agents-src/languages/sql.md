---
kind: language
---

SQL text for the code-role variants. `scripts/generate_agents.py` adds these sections to every agent whose language is `sql`; the preloaded `sql-guidelines` carries the detail.

## do

- Bind every value as a parameter; query text is static, and identifiers that cannot be parameters come from a fixed allowlist.
- Bound every read, and page by keyset, not by offset.
- Keep a transaction short, retry only a whole transaction, and close every result set.
- Check a migration or a query change against a real engine where the brief gives one.

## do-not

- No string-built SQL, not even from a value that is already validated or numeric.
- No edit to a migration that has already shipped; add a new one.
- No dialect-specific syntax where the brief names more than one engine.

## refocus

- A query needs its text built at run time => Stop. Name the allowlist the parts can come from, or return `blocked`.
- A change needs an engine or a database the brief does not give => Return `blocked` naming it; do not substitute another engine.
