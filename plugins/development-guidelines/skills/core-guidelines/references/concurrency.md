# Concurrency

Detail for the "Concurrency" rules in [SKILL.md](../SKILL.md). Language skills carry the examples.

## Lock order

- Pin a lock order where it is data: one rank list, a table test that every program acquires in ascending rank, a debug check at each acquire, and the model's order over the same list. One black-box test pins one edge, not the order.
- No atomics where the lock already taken would do. Two ways to reach one field is two protocols to check.

## Waits and wakes

- A wake is a broadcast over one shared change signal ([broadcast wake](patterns.md#9-broadcast-wake-a-change-signal)), or a per-waiter wake through a wait set ([wait set](patterns.md#10-wait-set-a-wake-per-waiter)) when the grant names its waiter. For a broadcast, swap the signal in its own short hold after the input's hold ends, and fire it after that unlock. A waiter rechecks its condition and takes the current signal in one hold, so it cannot miss a change that lands between the two.
- A wake admits every consecutive queued request it frees, not only the head.
- A release never waits.

## Grants

- Grants are FIFO: deterministic, easy to model, and no starvation question.
- Request two exclusions in sequence, in a documented order. Requesting both at once deadlocks against a caller that holds one and waits for the other.
- A cancel that races a grant: the grant wins and the caller gets the handle, which it must release. Say so in the doc comment.
- A nested permission names its parent by identity (the parent's ticket), not by kind. A match on kind admits an unrelated holder of the same kind, or refuses the real child and stalls holding the parent.
- A handle that replaces a lock needs every form the lock is taken in today, the non-blocking try included.

## Refusals and generations

- A refusal refuses exactly what today's code refuses. Before adding one, list today's readers of the flag it replaces.
- A refusal at request time says nothing about waiters already queued. Every "refuse after X" rule states both: new requests, and what happens to the queue at X.
- A generation counter is owned by whoever bumps it. Before making one part of a machine's state, find every bump.
