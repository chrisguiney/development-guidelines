---
name: go-examples-testing
description: Do and Don't pairs for go-guidelines on component, table, property and fuzz tests and mutation proofs. Use when writing or reviewing Go tests.
---

# Go examples: testing

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

## Testing

Do: the constructor takes the dependencies as `Ports`; the test injects fakes, closes the component and checks for leaks.

```go
func TestWorkerFlushesOnTick(t *testing.T) {
	defer goleak.VerifyNone(t)

	synctest.Test(t, func(t *testing.T) {
		clk := clock.NewFake(start)
		sink := &recordSink{}
		w := NewWorker(Ports{
			Clock:  clk,
			Sink:   sink,
			Logger: slog.New(slog.DiscardHandler),
		}, time.Second)

		clk.Advance(time.Second)
		synctest.Wait()
		require.Len(t, sink.batches, 1)

		require.NoError(t, w.Close(t.Context()))
	})
}
```

Don't: a struct literal with half its fields, a package-level seam, and a sleep.

```go
var nowFunc = time.Now // seam

func TestWorkerFlushesOnTick(t *testing.T) {
	nowFunc = func() time.Time { return fixed }
	w := &Worker{sink: &recordSink{}, every: time.Millisecond}
	w.Start()
	time.Sleep(50 * time.Millisecond)
	// no Close, no leak check
}
```

## Table tests

Do: one case per entry, named, run as a subtest. The case table lives inside the test function; its data lines do not count toward the function-length cap ([size caps](../go-examples-style/SKILL.md#size-caps)).

```go
func TestFee(t *testing.T) {
	tests := []struct {
		// name describes the case.
		name string

		// size is the transaction size in bytes.
		size int

		// want is the expected fee.
		want uint64
	}{
		{
			name: "empty",
			size: 0,
			want: 155381,
		},
		{
			name: "one kilobyte",
			size: 1024,
			want: 200437,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			require.Equal(t, tt.want, fee(tt.size, params))
		})
	}
}
```

Don't: a copied assertion per case. A failure names a line, not a case, and a new case is another copy.

```go
func TestFee(t *testing.T) {
	require.Equal(t, uint64(155381), fee(0, params))
	require.Equal(t, uint64(200437), fee(1024, params))
}
```

## Property tests

Do: a rapid state machine against a small reference model, checking every invariant after every action.

```go
func TestMachineKeepsFIFO(t *testing.T) {
	rapid.Check(t, func(t *rapid.T) {
		m := New(2)
		ref := newModel(2) // a slice of waiters and a free count

		t.Repeat(map[string]func(*rapid.T){
			"request": func(t *rapid.T) {
				id := ID(rapid.IntRange(1, 9).Draw(t, "id"))
				require.Equal(t, ref.request(id), m.Request(id))
			},
			"release": func(t *rapid.T) {
				if ref.holders() == 0 {
					t.Skip("nothing to release")
				}

				id := rapid.SampledFrom(ref.holding()).Draw(t, "id")
				require.Equal(t, ref.release(id), m.Release(id))
			},
			"": func(t *rapid.T) {
				requireFIFO(t, m.View(), ref)
			},
		})
	})
}
```

Do: a native fuzz target that decodes bytes into the shell's commands, seeded so every effect appears. It executes each command as the shell would, and checks that a refused one emitted nothing and left the machine unchanged.

```go
func FuzzMachineOps(f *testing.F) {
	f.Add([]byte{opRequest, 1, opRequest, 2, opRelease, 1}) // Grant
	f.Add([]byte{opRequest, 1, opExpire, 1})                // Expire
	f.Add([]byte{opRequest, 1})                             // Changed

	f.Fuzz(func(t *testing.T, ops []byte) {
		m := New(1)
		now := time.Unix(0, 0)

		for _, cmd := range decode(ops) {
			before := m.View()

			fx, err := cmd.Exec(m, now)
			if err != nil {
				// If the machine refuses a command, then it emits nothing and
				// keeps its state, so that a refusal is atomic.
				require.Empty(t, fx)
				require.True(t, before.Equal(m.View()))

				continue
			}

			requireInvariants(t, m)
			now = now.Add(time.Second)
		}
	})
}
```

Do: a run that expects failures leaves the tree clean.

```sh
go test -run TestMachineKeepsFIFO -rapid.nofailfile ./queue/
git status --porcelain
```

Don't: only hand-picked tables for a machine with interleaving inputs, and a property test whose failure file lands in the next commit.

## Mutation proof

Do: name the mutation and the test that catches it, in the commit body.

```text
fix: grant waiters in arrival order

Fail-before: drop the head-of-queue check in Machine.admit -> TestMachineKeepsFIFO fails
```

Don't: a mutation caught only because the package timed out. Nothing names the invariant, and a slower machine would pass.

```text
Fail-before: drop the head-of-queue check -> go test panics: test timed out after 10m
```

Do: one mutation for each clause of a compound guard, each with the test that catches it.

```text
Fail-before: drop `p.held == 0` from the guard in Pool.finish -> TestCloseWaitsForEveryHandle fails
Fail-before: drop `p.refusing` from the guard in Pool.finish -> TestIdlePoolStaysOpen fails
```

Don't: one mutation for the whole guard. Deleting it is caught, but that does not show that each clause is needed: one may be removable with every test passing.

```text
Fail-before: delete the guard in Pool.finish -> TestCloseWaitsForEveryHandle fails
```

Do: assert the refusal the test is named for.

```go
func TestDecodeRefusesDeepInput(t *testing.T) {
	_, err := Decode(nested(maxDepth+1), maxDepth)

	require.ErrorIs(t, err, ErrTooDeep)
}
```

Don't: accept any error. With the depth check removed, this truncated input still fails to decode, further down and for another reason, so the test passes on the mutant.

```go
func TestDecodeRefusesDeepInput(t *testing.T) {
	_, err := Decode(truncated(nested(maxDepth+1)), maxDepth)

	require.Error(t, err)
}
```

Do: run the mutation from an overlay, so the tree never holds it.

```sh
# drop-depth-check.json: {"Replace":{"/src/app/codec/decode.go":"/scratch/task/decode.go"}}
go test -overlay /scratch/task/drop-depth-check.json -run 'TestDecodeRefusesDeepInput' ./codec/; echo "exit $?"
```

Read the failure: it is the named test's assertion, not a build error.

Don't: mutate the file in the tree and restore it by hand. A run that stops halfway leaves the mutation in place for the next commit to pick up, and the checkout also throws away any uncommitted edit in that file.

```sh
python3 /scratch/task/drop-depth-check.py codec/decode.go && go test ./codec/; git checkout codec/decode.go
```

## Networking tests

Do:

```go
ln, err := net.Listen("tcp", "127.0.0.1:0")
require.NoError(t, err)

// NewServer takes the listener, not a port, and starts serving on it. Close
// stops it, closes the listener and joins every goroutine it started.
srv := NewServer(ln)
t.Cleanup(func() { require.NoError(t, srv.Close(context.Background())) })

conn, err := net.Dial("tcp", ln.Addr().String())
require.NoError(t, err)
```

Don't: a fixed port collides with parallel tests and anything else on the machine.

```go
srv := NewServer(":3001")
```

Don't: probe-then-bind races; the port can be taken between `Close` and `Listen`.

```go
func freePort() int {
	l, _ := net.Listen("tcp", "127.0.0.1:0")
	defer l.Close()
	return l.Addr().(*net.TCPAddr).Port
}

srv := NewServer(fmt.Sprintf(":%d", freePort()))
```

## Case-table rows

Do: plain values that fit in 80 columns stay on one line, keyed.

```go
for _, tt := range []struct {
	n    int
	noun string
	want string
}{
	{n: 0, noun: "run", want: "0 runs"},
	{n: 12, noun: "range request", want: "12 range requests"},
} {
```

Do: rows built from nested expressions go vertical.

```go
	{
		name: "another slot",
		a:    NewPoint(7, hash(1)),
		b:    NewPoint(8, hash(1)),
		want: false,
	},
```

Don't: positional rows, which break or change meaning when the struct's fields move.

```go
	{"another slot", NewPoint(7, hash(1)), NewPoint(8, hash(1)), false},
```
