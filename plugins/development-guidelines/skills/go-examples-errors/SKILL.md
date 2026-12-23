---
name: go-examples-errors
description: Do and Don't pairs for go-guidelines on error wrapping, secrets, cancellation, parsing and peer limits. Use when Go code does I/O or reads untrusted input.
---

# Go examples: errors and untrusted input

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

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

## Results with an error

Do: the callee returns zero values with its error; the caller reads nothing else once the error is set. A step that happened is reported as a result, not an error.

```go
// Begin starts a batch on sel's connection. It returns the step's effects,
// and ErrClosed, with no effects, once the machine is closed. A connection
// a fork candidate claims is an outcome: Started.Claimed is set.
func (m *Machine) Begin(sel Selection, now time.Time) (Started, error) {
	// If the machine is closed, then nothing changes, so that the caller
	// may discard everything but the error.
	if m.closed {
		return Started{}, ErrClosed
	}

	return m.begin(sel, now), nil
}

started, err := m.Begin(sel, now)
if err != nil {
	return fmt.Errorf("begin batch: %w", err)
}

apply(started.Effects)
```

Don't: return work alongside an error, so that every caller must know which results still count.

```go
// Begin returns the effects to perform, which are set even with ErrClaimed.
func (m *Machine) Begin(sel Selection, now time.Time) (Result[Began], error) {
	if m.claimed(sel) {
		m.consume(sel)
		return Result[Began]{Effects: m.publish()}, ErrClaimed
	}
	...
}

out, err := m.Begin(sel, now)
apply(out) // runs effects the caller cannot tell apart from a refusal's
if err != nil && !errors.Is(err, ErrClaimed) {
	return err
}
```

Don't: read another result before the error, or use one as a fallback.

```go
n, err := strconv.Atoi(s)
log.Info("parsed", "n", n) // n is meaningless when err is set
if err != nil {
	n = 0
}
```

## Cancellation

Do: return a cancellation without logging it; log a failure of one job and go on; return a fatal failure to the group that runs the loop ([goroutine failure](../go-examples-runtime/SKILL.md#goroutine-failure)).

```go
func (c *Consumer) loop(ctx context.Context) error {
	for {
		job, err := c.ports.Queue.Next(ctx)
		if errors.Is(err, context.Canceled) {
			return nil // shutdown: expected, nothing to report
		}

		if err != nil {
			return fmt.Errorf("take job: %w", err) // fatal: the group stops its siblings, Close returns it
		}

		if err := c.run(ctx, job); err != nil && !errors.Is(err, context.Canceled) {
			c.ports.Logger.Warn("run job", "job_id", job.ID, "error", err)
		}
	}
}
```

Don't: an error line on every clean shutdown.

```go
job, err := c.ports.Queue.Next(ctx)
if err != nil {
	c.ports.Logger.Error("take job", "error", err) // "context canceled" at every stop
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

SQL examples (parameters, static query text with an allowlisted sort, result sets) are in [`sql-guidelines`](../sql-examples/SKILL.md).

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
	if err := p.conn.SetReadDeadline(p.ports.Clock.Now().Add(p.idle)); err != nil {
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
		p.ports.Logger.Warn("rejected message", "peer", p.id, "error", err)
	}
}
```

Don't: a log line per bad message. A peer that sends garbage in a loop fills the disk and drowns every other line.

```go
p.ports.Logger.Warn("rejected message", "peer", p.id, "error", err)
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
