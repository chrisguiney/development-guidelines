# Go examples: Logging, metrics and traces

Do and Don't pairs for the rules in [SKILL.md](../../SKILL.md); the [index](../examples.md) lists every topic. Identifiers are illustrative.

## Logging

Do:

```go
logger.Info("batch committed",
	"blocks", n,
	"took", time.Since(start).Round(time.Millisecond),
	"size", humanize.IBytes(uint64(size)),
	"cache_hit_pct", fmt.Sprintf("%.1f", hitRatio*100),
)
// level=INFO msg="batch committed" component=writer blocks=50 took=1.42s size="12 MiB" cache_hit_pct=97.3
```

`humanize` is `github.com/dustin/go-humanize`; any byte formatter will do.

Don't: unstructured text, raw nanoseconds and E notation.

```go
log.Printf("committed %d blocks in %v ns, %v bytes, hit %v",
	n, time.Since(start).Nanoseconds(), float64(size), hitRatio)
// committed 50 blocks in 1423117000 ns, 1.2582912e+07 bytes, hit 0.9731
```

## Metrics

Prometheus (`github.com/prometheus/client_golang`) is the library of choice.

Do: base units in the name, bounded labels, the right type for the question, and registration once, by the component, on a registry it is given.

```go
// metrics are the writer's Prometheus metrics.
type metrics struct {
	// commits counts committed batches, by result ("ok", "conflict", "error").
	commits *prometheus.CounterVec

	// commitDuration is the time a commit holds the database writer.
	commitDuration prometheus.Histogram

	// queued is the number of batches waiting for the writer.
	queued prometheus.Gauge
}

func newMetrics(reg prometheus.Registerer) *metrics {
	f := promauto.With(reg)

	return &metrics{
		commits: f.NewCounterVec(prometheus.CounterOpts{
			Name: "writer_commits_total",
			Help: "Committed batches, by result.",
		}, []string{"result"}),
		commitDuration: f.NewHistogram(prometheus.HistogramOpts{
			Name:    "writer_commit_duration_seconds",
			Help:    "Time a commit holds the database writer.",
			Buckets: prometheus.ExponentialBuckets(0.001, 2, 14), // 1 ms to 8 s
		}),
		queued: f.NewGauge(prometheus.GaugeOpts{
			Name: "writer_queued_batches",
			Help: "Batches waiting for the writer.",
		}),
	}
}
```

Do: rename through a deprecation path: both names for at least a release, the old one marked, and removal only after dashboards and alerts have moved.

```go
// Deprecated alias, removed in v0.30 once the dashboards use the new name.
legacy: f.NewCounter(prometheus.CounterOpts{
	Name: "writer_batches_committed",
	Help: "Deprecated: use writer_commits_total.",
}),
```

```go
func TestMetricNamesOnlyGrow(t *testing.T) {
	reg := prometheus.NewRegistry()
	newMetrics(reg)

	got := registeredNames(t, reg)

	for _, name := range readLines(t, "testdata/metric-names.txt") {
		require.Contains(t, got, name, "metric removed without a deprecation entry")
	}
}
```

Don't: an unbounded label, a unit hidden in the help text, a gauge for a count of events, registration on the global default registry from a library, and a metric read back to make a decision.

```go
var commits = promauto.NewCounterVec(prometheus.CounterOpts{ // default registry, at import
	Name: "writer_commits",                                   // no _total
}, []string{"peer", "block_hash"})                         // a new series per peer and per block

var commitTime = promauto.NewGauge(prometheus.GaugeOpts{
	Name: "writer_commit_time", // milliseconds? seconds? a gauge keeps only the last one
})

if testutil.ToFloat64(queued) > 100 { // behaviour driven by a metric
	w.shed()
}
```

Don't: rename or remove a metric in one step. Every dashboard and alert on the old name goes blank, silently.

```diff
-	Name: "writer_batches_committed",
+	Name: "writer_commits_total",
```

## Traces

Do: one task per operation, a region per stage, a region around each non-leaf lock wait, `trace.Log` for the job kind at a shared resource; names are constants.

```go
func (l *Loop) applyChunk(ctx context.Context, c chunk) error {
	ctx, task := trace.NewTask(ctx, tracing.TaskApplyChunk)
	defer task.End()

	trace.WithRegion(ctx, tracing.RegionSort, func() { c.sort() })

	var (
		p   writer.Permit
		err error
	)

	trace.WithRegion(ctx, tracing.RegionWriterWait, func() {
		p, err = l.writer.StartWrite(ctx)
	})
	if err != nil {
		return fmt.Errorf("apply chunk %d: wait for writer: %w", c.id, err)
	}
	defer p.End(ctx)

	trace.Log(ctx, tracing.LogJob, "apply_chunk")

	if err := l.writer.Commit(ctx, p, c.delta()); err != nil {
		return fmt.Errorf("apply chunk %d: %w", c.id, err)
	}

	return nil
}
```

Do: work that crosses goroutines stays in one task. The task's context goes with the work; each goroutine opens its own regions under it, and the group that started them joins them before the function returns.

```go
// readAhead reads the chunk's inputs while it validates the chunk.
func (l *Loop) readAhead(ctx context.Context, c chunk) (Utxos, error) {
	var utxos Utxos

	g, ctx := errgroup.WithContext(ctx)

	g.Go(func() error {
		defer trace.StartRegion(ctx, tracing.RegionPrefetch).End()

		u, err := l.store.Read(ctx, c.keys())
		if err != nil {
			return fmt.Errorf("read inputs: %w", err)
		}

		utxos = u

		return nil
	})

	g.Go(func() error {
		defer trace.StartRegion(ctx, tracing.RegionValidate).End()

		return c.validate()
	})

	if err := g.Wait(); err != nil {
		return Utxos{}, fmt.Errorf("read ahead chunk %d: %w", c.id, err)
	}

	return utxos, nil
}
```

Don't: names typed inline drift apart, and a region left open on an early return hides the stage that failed.

```go
r := trace.StartRegion(ctx, "apply validate")
if err := c.validate(); err != nil {
	return err // region never ended
}
r.End()
```

Don't: a region that starts on one goroutine and ends on another. Regions are per goroutine; the trace tool rejects or misattributes it.

```go
r := trace.StartRegion(ctx, tracing.RegionDelivery)
go func() {
	deliver(batch)
	r.End() // wrong goroutine
}()
```

Don't: drop the task's context when handing off work. `context.Background()` detaches the goroutine's regions from the operation, so the trace no longer shows what it was part of.

```go
g.Go(func() error {
	defer trace.StartRegion(context.Background(), tracing.RegionPrefetch).End()

	u, err := l.store.Read(ctx, c.keys())
	utxos = u

	return err
})
```

Don't: a task per item in a hot loop, or a region around a leaf lock. Each adds an event per call: noise in the trace and cost on the hot path.

```go
for _, tx := range block.Txs {
	ctx, task := trace.NewTask(ctx, "tx") // one task per transaction
	trace.WithRegion(ctx, "utxo lock", func() { s.mu.Lock() })
	// ...
	task.End()
}
```
