# Go examples: Naming, functions and results

Do and Don't pairs for the rules in [SKILL.md](../../SKILL.md); the [index](../examples.md) lists every topic. Identifiers are illustrative.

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
