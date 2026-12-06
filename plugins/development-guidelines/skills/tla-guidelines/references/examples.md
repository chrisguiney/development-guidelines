# TLA+ examples

Do and Don't pairs for the rules in [SKILL.md](../SKILL.md). Specs model Go; operator names follow a shared `GoConcurrency` module where one helps.

## Model-first

Do: reproduce the defect as a failing config before touching the code.

```text
specs/indexer-store-ready/
  IndexerStoreReady.tla
  IndexerStoreReadyBug.cfg        \* the code as it is: fails WriteSeesReadyStore
  IndexerStoreReadyFixed.cfg      \* the proposed fix: passes
  IndexerStoreReadyWorkerBug.cfg  \* same defect with the new worker present: still fails
```

```text
$ scripts/run-model.sh specs/indexer-store-ready
  fails  IndexerStoreReadyBug.cfg (as expected)
  pass   IndexerStoreReadyFixed.cfg
specs/indexer-store-ready: 5 as expected, 0 wrong
```

Then the Go test that fails for the reason TLC printed, then the fix.

Don't: rerun the flaky test in a loop for an hour, then write the model afterwards to match the fix you already chose.

## Traceability

Do:

```tla
(***************************************************************************)
(* Models dingo node.go at a0d5b50a4.                                      *)
(*   StartWriter   node.go:1397  indexer writer started under the gate     *)
(*   FailLater     node.go:1412  a later startup step returns an error     *)
(*   Rollback      node.go:1602  cleanupFailedStartup closes the store     *)
(*   ReleaseGate   node.go:1610  gate released after rollback              *)
(***************************************************************************)
```

```markdown
| Id | Code | Model | Why | Config |
| D44 | stall clock sampled every 30 s | clock advanced on applied tip | the sample is the bug | AntiFlapPinSampledStampBug |
```

Don't: a spec with no commit and no line references. When the code moves, nobody can tell which actions still describe it.

## Goroutines

Do: one process per goroutine, so their steps interleave.

```tla
\* go s.readLoop(); go s.sendLoop(); the caller returns
Spawn == /\ pc["caller"] = "spawn"
         /\ pc' = [pc EXCEPT !["caller"] = "done",
                              !["read"]   = "loop",
                              !["send"]   = "loop"]
         /\ UNCHANGED <<queue, closed>>
```

Don't: one action that reads, sends and returns at once.

```tla
Serve == /\ msg' = Read(conn)
         /\ conn' = Send(conn, Reply(msg'))   \* no interleaving between reader and sender
```

## Channels

Do: capacity, blocking and close semantics, with panics as checked states.

```tla
CanSend(ch)   == ~closed[ch] /\ Len(buf[ch]) < Cap[ch]
Send(ch, v)   == /\ IF closed[ch] THEN panicked' = TRUE ELSE panicked' = panicked
                 /\ Len(buf[ch]) < Cap[ch] \/ closed[ch]
                 /\ buf' = IF closed[ch] THEN buf ELSE [buf EXCEPT ![ch] = Append(@, v)]
CanRecv(ch)   == buf[ch] # <<>> \/ closed[ch]
Close(ch)     == /\ IF closed[ch] THEN panicked' = TRUE ELSE panicked' = panicked
                 /\ closed' = [closed EXCEPT ![ch] = TRUE]
NoPanic       == ~panicked
```

Don't:

```tla
Send(ch, v) == buf' = [buf EXCEPT ![ch] = Append(@, v)]   \* never full, never closed
```

That model cannot find a blocked sender or a send-on-closed panic, which are the bugs channels cause.

## Select default

Do: `default` is enabled exactly when no other case is.

```tla
\* select { case done <- struct{}{}: ; default: }   // non-blocking notify
Notify == \/ /\ CanSend("done") /\ Send("done", 1)
          \/ /\ ~CanSend("done")
             /\ dropped' = dropped + 1                 \* the signal is lost
             /\ UNCHANGED <<buf, closed, panicked>>
```

Don't: model the notify as always delivered; the lost wakeup disappears with it.

## Broadcast

Do: close-and-replace as a generation; reading the generation and waiting are separate steps.

```tla
Wake   == /\ gen' = gen + 1                          \* close(ch); ch = make(chan struct{})
ReadCh == /\ pc[w] = "read" /\ seen' = [seen EXCEPT ![w] = gen] /\ pc' = [pc EXCEPT ![w] = "wait"]
Wait   == /\ pc[w] = "wait" /\ gen > seen[w]          \* woken only by a later close
          /\ pc' = [pc EXCEPT ![w] = "run"]
```

Don't: `Wait == pc[w] = "wait" /\ work # {}` checks the condition directly and never misses a wakeup the code can miss.

## Locks

Do: split the critical section where it can block.

```tla
\* mu.Lock(); queue <- msg; mu.Unlock()
Lock    == holder = None /\ holder' = self
SendIn  == holder = self /\ CanSend("queue") /\ Send("queue", msg)   \* may block while holding mu
Unlock  == holder = self /\ holder' = None
```

Don't: `LockSendUnlock == CanSend("queue") /\ Send("queue", msg)` as one step: the lock is never observed held while the send blocks, so the deadlock with a goroutine that needs `mu` to drain the queue is unreachable.

## Wait groups

Do: a counter with `Add`, `Done` and a `Wait` enabled at zero, and a check that nothing outlives the join.

```tla
\* wg.Add(1); go worker(w) ... defer wg.Done() ... wg.Wait()
Spawn(w) == /\ pc[w] = "idle" /\ pc["owner"] = "run"
            /\ wg' = wg + 1
            /\ pc' = [pc EXCEPT ![w] = "work"]
Done(w)  == /\ pc[w] = "exit"
            /\ wg' = wg - 1
            /\ pc' = [pc EXCEPT ![w] = "gone"]
Wait     == /\ pc["owner"] = "wait" /\ wg = 0
            /\ pc' = [pc EXCEPT !["owner"] = "joined"]
            /\ UNCHANGED wg

NothingOutlivesJoin == pc["owner"] = "joined" => \A w \in Workers : pc[w] \in {"idle", "gone"}
```

Don't: workers that vanish in the step that ends their work, and a `Wait` that does not wait for zero. Goroutine exit and the join are where leaks and use-after-close live.

```tla
Finish(w) == pc' = [pc EXCEPT ![w] = "gone"]     \* no Done step, no counter
Wait      == pc' = [pc EXCEPT !["owner"] = "joined"]
```

## Timers

Do: an armed timer fires at any later step; `Stop` and the fire race, and both orders are reachable.

```tla
\* t := clk.NewTimer(d); select { case <-t.C(): retry; case <-ctx.Done(): return }
Arm   == /\ ~armed /\ armed' = TRUE /\ UNCHANGED fired
Fire  == /\ armed  /\ armed' = FALSE /\ fired' = TRUE    \* no clock: any time after Arm
Stop  == /\ armed' = FALSE /\ UNCHANGED fired             \* if Fire won, fired stays TRUE
```

Don't: a clock that ticks every step with deadlines compared against it, unless an ordering of deadlines is the bug. Every tick multiplies the state space and adds nothing a nondeterministic fire does not cover.

```tla
Tick == now' = now + 1
Fire == armed /\ now >= deadline /\ fired' = TRUE
```

## Handles

Do: handles are a count of obligations; `Close` is one process whose steps are refuse, then cancel and wait, then return.

```tla
VARIABLES held, closePc, refused, cancelled, escalated

Start  == /\ ~refused                            \* StartWrite: refused after Close begins
          /\ held' = held + 1
          /\ UNCHANGED <<closePc, refused, cancelled, escalated>>
End    == /\ held > 0                            \* Permit.End()
          /\ held' = held - 1
          /\ UNCHANGED <<closePc, refused, cancelled, escalated>>

\* Close(ctx): refuse first, as Close's own step.
Refuse == /\ closePc = "idle"
          /\ refused' = TRUE
          /\ closePc' = "cancel"
          /\ UNCHANGED <<held, cancelled, escalated>>
Cancel == /\ closePc = "cancel"
          /\ cancelled' = TRUE
          /\ closePc' = "wait"
          /\ UNCHANGED <<held, refused, escalated>>
Return == /\ closePc = "wait"
          /\ held = 0                            \* waits even after escalation
          /\ closePc' = "returned"
          /\ UNCHANGED <<held, refused, cancelled, escalated>>

\* ctx ends before the holders finish: Close cancels harder, and still waits.
Escalate == /\ closePc = "wait" /\ ~escalated
            /\ escalated' = TRUE
            /\ UNCHANGED <<held, closePc, refused, cancelled>>

NoHandleAfterClose == closePc = "returned" => held = 0
```

Mutation: drop `held = 0` from `Return`; `NoHandleAfterClose` fails with one handle held.

Don't: refusing as an action any caller can take, or a `Close` that returns when its context ends.

```tla
Seal    == refused' = TRUE /\ UNCHANGED <<held, closePc, cancelled, escalated>>   \* a public step
Timeout == /\ closePc = "wait" /\ escalated
           /\ closePc' = "returned"                                            \* returns with handles held
           /\ UNCHANGED <<held, refused, cancelled, escalated>>
```

## Cancellation

Do: cancellation is a flag each blocked step can take; a holder that sees it may finish its in-flight step before it ends.

```tla
\* select { case <-ctx.Done(): return ctx.Err(); case q <- item: }
SendOrCancel(p) == /\ pc[p] = "send"
                   /\ \/ /\ CanSend("q") /\ Send("q", item[p])
                         /\ pc' = [pc EXCEPT ![p] = "flush"]
                      \/ /\ cancelled
                         /\ pc' = [pc EXCEPT ![p] = "end"]
                         /\ UNCHANGED <<buf, closed, panicked>>
                   /\ UNCHANGED cancelled

\* An in-flight flush is not interrupted: it completes, then the holder ends.
Flush(p) == /\ pc[p] = "flush" /\ pc' = [pc EXCEPT ![p] = "end"]
            /\ UNCHANGED <<buf, closed, panicked, cancelled>>
```

Don't: a blocked step with no cancelled branch (it can block forever, and `Close` with it), or a cancel that ends every holder in the same step, which hides the in-flight work `Close` must wait for.

```tla
CancelAll == /\ cancelled' = TRUE
             /\ pc' = [p \in Holders |-> "end"]     \* nothing finishes its flush
             /\ UNCHANGED <<buf, closed, panicked>>
```

## Bounded queues

Do: `Cap["sendQueue"] = 80` as in the code, or a small constant that still lets it fill in the model (2 or 3).

Don't: `Cap["sendQueue"] = Infinity`, or a sequence with no capacity check.

## Deadlock

Do: keep the check on and name what the code waits for.

```tla
Next == \E p \in Procs : Step(p)
Spec == Init /\ [][Next]_vars /\ \A p \in Procs : WF_vars(Step(p))
EveryCallReturns == \A c \in Callers : pc[c] = "call" ~> pc[c] = "returned"
```

Don't:

```tla
Next == \/ \E p \in Procs : Step(p)
        \/ UNCHANGED vars                  \* TLC can never report a deadlock
```

or `CHECK_DEADLOCK FALSE` with no reason in the cfg and no liveness property.

## Fairness

Do: choose fairness per action, from how the code schedules it, and say why in the spec.

```tla
Spec == /\ Init /\ [][Next]_vars
        \* A worker that can step keeps being able to until it does: weak fairness.
        /\ \A w \in Workers : WF_vars(Step(w))
        \* Grant is enabled only while the turn is free, which other holders keep
        \* taking: enabled intermittently. The code grants FIFO by ticket, so
        \* strong fairness is the code's own guarantee, not a convenience.
        /\ \A w \in Waiters : SF_vars(Grant(w))
```

Don't: one fairness condition over the whole of `Next`, which lets one process run forever while another starves; or strong fairness everywhere, which assumes a scheduler the code does not have and hides real starvation.

```tla
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Spec == Init /\ [][Next]_vars /\ \A p \in Procs : SF_vars(Step(p))   \* "so liveness passes"
```

## Split configs

Do:

```text
ConnLifecycleSafety.cfg     INVARIANTS NoPanic NoLeak   SYMMETRY Symmetry   (run with -workers auto)
ConnLifecycleLiveness.cfg   PROPERTY EveryCallReturns   smaller constants, no SYMMETRY
```

Don't: one cfg with both, which forces single-threaded checking and rules out symmetry for the invariants.

## Refinement

Do: an abstract interface spec, and a refinement check.

```tla
---- MODULE ChainSyncIface ----   \* agency, messages, done/error only
...
---- MODULE ChainSyncClient ----
Iface == INSTANCE ChainSyncIface WITH state <- AbstractState(pc, queue)
Refines == Iface!Spec
```

```text
ChainSyncClientRefines.cfg:  PROPERTY Refines
```

Compose `ChainSyncIface` with the muxer and handshake interfaces in the connection model.

Don't: paste the detailed chain-sync, block-fetch and muxer specs into one module; the product of their state spaces will not finish.

## Performance

Do: a fast config for iteration beside the real one.

```text
BlockFetchSmall.cfg:  Peers = {p1, p2}   MaxBlocks = 2
BlockFetch.cfg:       Peers = {p1, p2, p3}  MaxBlocks = 4
```

Don't: iterate on the large config and wait twenty minutes per edit.

## Symmetry

Do: model values, no CHOOSE, safety only.

```tla
CONSTANT Peers                       \* model values
Symmetry == Permutations(Peers)
```

```text
CONSTANT Peers = {p1, p2, p3}
SYMMETRY Symmetry
INVARIANT NoDoubleRegistration
```

Don't:

```tla
Leader == CHOOSE p \in Peers : TRUE     \* breaks symmetry: TLC may report wrong results
```

or `SYMMETRY` on a config that also checks `PROPERTY EveryCallReturns`.

## Construct, don't filter

Do:

```tla
Assignments == { [i \in Items |-> f[i]] : f \in [Items -> Workers] }
```

Don't:

```tla
Assignments == { a \in SUBSET (Items \X Workers) : IsFunction(a) }   \* 2^(|I|*|W|) candidates
```

## Views

Do: a `VIEW` that drops only what no action reads, with the reason in the cfg.

```text
\* PoolTrace.cfg
\* VIEW Fingerprint drops act only. Every action writes act and none reads
\* it, so two states that differ only in act have the same successors.
VIEW Fingerprint
```

Don't: a `VIEW` that drops state an action reads, added because the run was slow. Two states that behave differently become one, and the bug reachable from the dropped one disappears.

```text
\* "faster"
VIEW <<holder>>        \* drops waiting, which Grant reads
```

## Verdicts

Do: compare per config before and after any change.

```text
config                          before                  after
BlockFetchQueueBug.cfg          fails NoLostRange       fails NoLostRange      unchanged
BlockFetchQueue.cfg             pass  1,204,331 states  pass  211,880 states    unchanged (symmetry)
```

Don't: accept "all configs as expected" after an optimisation without checking that each Bug config still fails on the same property. A Bug config that starts passing means the optimisation removed the behaviour the bug needs.

## Expect

Do: name the property a Bug config must violate, and which kind of Bug config it is.

```text
\* PoolCloseNoWaitBug.cfg
\* Mutation: Return without `held = 0`.
\* EXPECT: NoHandleAfterClose
\* SPEC: Pool.tla
INVARIANT NoHandleAfterClose
```

```text
$ scripts/run-model.sh specs/pool
  fails  PoolCloseNoWaitBug.cfg (as expected) [NoHandleAfterClose]
  WRONG  PoolLeakBug.cfg: violated 'TypeOK', expected 'NoLeak'
  WRONG  PoolGrantBug.cfg: TLC could not check it (parse or evaluation error)
```

Don't: accept any failure. After an edit that swaps an `INVARIANT` line or breaks a definition, the config still "fails as expected" and no longer shows its defect.

## Mutations

Do: remove one guard and let the remaining actions produce the violation.

```tla
\* Mutation "NoStamp": the answer skips the re-read of the batch it was asked about.
Answer(r) == /\ pending[r] # None
             /\ (Mutation = "NoStamp" \/ pending[r].batch = current)
             /\ Apply(r)
```

Don't: a mutation that writes the violation itself.

```tla
\* "AnswerTwice": proves OneAnswer can see two answers, not that anything prevents them.
Answer(r) == /\ pending[r] # None
             /\ answers' = IF Mutation = "AnswerTwice" THEN answers + 2 ELSE answers + 1
```

Such a config may stay as an illustration, labelled as one.

## Trace export

Do: an action variable that the fingerprint leaves out.

```tla
VARIABLES holder, waiting, act
vars == <<holder, waiting, act>>

Grant(w) == /\ holder = None
            /\ waiting # <<>> /\ Head(waiting) = w
            /\ holder' = w
            /\ waiting' = Tail(waiting)
            /\ act' = [name |-> "Grant", waiter |-> w]

Fingerprint == <<holder, waiting>>
```

```text
PoolTrace.cfg:  VIEW Fingerprint
```

Don't: export traces from a spec with no action variable, so the replay has to guess which input each step was; or keep `act` in the fingerprint, which multiplies the state count by the number of actions.

## Corpus replay

Do: a small, generated corpus of the action and the compared variables.

```text
testdata/model/
  README.md                 generated by scripts/project-traces; do not edit
  sim-0001.json             {"config": "PoolSmall", "steps": [{"act": "Grant", "holder": "w1", "waiting": 0, "settled": true}, ...]}
  PoolGrantBug-cex.json
  expected-divergence.md    PoolGrantBug-cex.json: step 7, Grant to w2 ahead of w1
```

Do: mark the steps where model and code agree on timing.

```tla
\* The code grants inside Release; the model grants in the following step.
settled' = (holder' # None \/ waiting' = <<>>)
```

Don't: every variable of every state, hundreds of megabytes, and a few traces hand-edited until the replay passes.

## Replay verdicts

Do: one verdict per trace, and a ruling for every exception.

```text
trace                     verdict    note
sim-0001.json             clean
PoolGrantBug-cex.json     diverged   at step 7, as the table expects
PoolCloseBug-cex.json     skipped    violates a shell-step property; shell steps are not replayed
PoolKindRule-sim.json     stopped    models the superseded kind-match rule; the code refuses step 4
```

```text
exception                     ruling
Release before Bind           model learns the code: Release is refused with ErrNotBound
waiters ordered by ID         model learns the code: the code sees only send order
expired waiter keeps a slot   defect kept: pinned by TestExpiredWaiterKeepsSlot, fixed separately
```

Don't: a skip list with no reasons.

```go
var skip = map[string]bool{
	"sim-0013.json": true,
	"sim-0027.json": true,
}
```

## Coverage

Do: check the corpus still reaches the key actions after regenerating it.

```text
$ scripts/project-traces --num 16 && scripts/corpus-coverage
  Grant 412  Release 398  Expire 37  WaitAtCapacity 0     <- not covered
$ scripts/project-traces --num 28 && scripts/corpus-coverage
  Grant 701  Release 688  Expire 61  WaitAtCapacity 9
```

Do: before relying on a property, make the named thing happen and see it fail.

```tla
NoSendAfterClose == closed => sent = sentAtClose

Dial == /\ ~closed            \* mutation: drop this guard
        /\ conns' = conns \cup {NewConn}
        /\ UNCHANGED <<closed, sent, sentAtClose>>

\* If NoSendAfterClose still passes with the guard dropped, it covers
\* queued sends only, not new connections.
```

Don't: trust a pass over a state the config never reaches.

```text
PoolSafety.cfg:  Capacity = 10  Waiters = {w1, w2}
INVARIANT CapacityRespected      \* passes: two waiters can never fill ten slots
```

Do: say which code a config describes.

```text
\* PoolLeakBug.cfg: models pool.go at a1b2c3d; fails NoLeak as named.
\* Re-read pool.go at head before citing this as a current defect.
```

## Running TLC

Do:

```sh
flock "$LOCK" env JAVA_TOOL_OPTIONS=-Xmx6g scripts/run-model.sh specs/muxer
```

Don't:

```sh
make -j check &          # every config spawns a JVM at 25% of RAM
make -j check -C ../other-models &
go test -race ./... &
```

This exact combination exhausted 61 GB and the kernel killed the session.

Do: concurrent instances each get their own directories.

```sh
run=$(mktemp -d)
java -Xmx6g -Djava.io.tmpdir="$run/tmp" -cp tla2tools.jar tlc2.TLC \
  -metadir "$run/states" -workers auto -config PoolSafety.cfg Pool.tla
```

Don't: two instances sharing the default temp directory. One reads the other's partial files and fails to parse at end of file; the rerun passes, and the failure looks like a flake.
