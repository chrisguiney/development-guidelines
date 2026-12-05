# Go examples: Assertions

Do and Don't pairs for the rules in [SKILL.md](../../SKILL.md); the [index](../examples.md) lists every topic. Identifiers are illustrative.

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
