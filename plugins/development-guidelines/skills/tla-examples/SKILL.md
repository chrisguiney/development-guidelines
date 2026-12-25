---
name: tla-examples
description: Do and Don't pairs for tla-guidelines on modelling, formulas, liveness and performance, and the state-space reductions. Use when writing or reviewing a spec.
---

# TLA+ examples and reductions

## TLA+ examples

Do and Don't pairs for the rules in [SKILL.md](../tla-guidelines/SKILL.md). Specs model Go; operator names follow a shared `GoConcurrency` module where one helps.

### Model-first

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

### Goroutines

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

### Channels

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

### Select default

Do: `default` is enabled exactly when no other case is.

```tla
\* select { case done <- struct{}{}: ; default: }   // non-blocking notify
Notify == \/ /\ CanSend("done") /\ Send("done", 1)
          \/ /\ ~CanSend("done")
             /\ dropped' = dropped + 1                 \* the signal is lost
             /\ UNCHANGED <<buf, closed, panicked>>
```

Don't: model the notify as always delivered; the lost wakeup disappears with it.

### Broadcast

Do: close-and-replace as a generation; reading the generation and waiting are separate steps.

```tla
Wake   == /\ gen' = gen + 1                          \* close(ch); ch = make(chan struct{})
ReadCh == /\ pc[w] = "read" /\ seen' = [seen EXCEPT ![w] = gen] /\ pc' = [pc EXCEPT ![w] = "wait"]
Wait   == /\ pc[w] = "wait" /\ gen > seen[w]          \* woken only by a later close
          /\ pc' = [pc EXCEPT ![w] = "run"]
```

Don't: `Wait == pc[w] = "wait" /\ work # {}` checks the condition directly and never misses a wakeup the code can miss.

### Locks

Do: split the critical section where it can block.

```tla
\* mu.Lock(); queue <- msg; mu.Unlock()
Lock    == holder = None /\ holder' = self
SendIn  == holder = self /\ CanSend("queue") /\ Send("queue", msg)   \* may block while holding mu
Unlock  == holder = self /\ holder' = None
```

Don't: `LockSendUnlock == CanSend("queue") /\ Send("queue", msg)` as one step: the lock is never observed held while the send blocks, so the deadlock with a goroutine that needs `mu` to drain the queue is unreachable.

### Wait groups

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

### Timers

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

### Handles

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

### Cancellation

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

### Bounded queues

Do: `Cap["sendQueue"] = 80` as in the code, or a small constant that still lets it fill in the model (2 or 3).

Don't: `Cap["sendQueue"] = Infinity`, or a sequence with no capacity check.

### Formulas

#### Types

Do: the tag says what the formula is, and the name follows from it.

```tla
\* @type predicate
IsStaleAnswer(f) == f.k \in Ladder /\ f.g # m.dg

\* @type fact
NewFeedbackRecord(f, o) == [err |-> o.x, changed |-> o.s # m, k |-> f.k]

\* @type step
ExecuteFeedback(p) == ...

\* @type temporal
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
```

Don't: a predicate that primes a variable, or a step tagged as a predicate.

```tla
\* @type predicate
IsStaleAnswer(f) == /\ f.k \in Ladder
                    /\ m' = [m EXCEPT !.dl = "spent"]
```

Don't: a predicate that calls a step. Calling a step primes the variables it sets, so the caller is a step too.

```tla
\* @type predicate
IsBusy(w) == Take(w)
```

#### Action shape

Do: the guard comes first, then the primed assignments, then the frame. The right side of each assignment is one call or one field.

```tla
Take(w) == /\ pc[w] = "idle"
           /\ CanTake(w)
           /\ inflight' = SuccessorInflight(inflight, queue)
           /\ queue'    = Tail(queue)
           /\ pc'       = [pc EXCEPT ![w] = "busy"]
           /\ UNCHANGED <<closed, paused>>
```

Don't: the guard and the value built inline, so the reader cannot see what the step does without reading every clause.

```tla
Take(w) == /\ pc[w] = "idle"
           /\ Len(inflight) < Cap /\ queue # <<>> /\ ~paused
           /\ inflight' = Append(inflight, Head(queue))
           /\ queue'    = Tail(queue)
           /\ pc'       = [pc EXCEPT ![w] = "busy"]
           /\ UNCHANGED <<closed, paused>>
```

Do: a long frame is defined once and checked to name every variable.

```tla
OtherState == <<queue, inflight, closed, paused>>

Idle(w) == /\ pc[w] = "idle"
           /\ pc' = [pc EXCEPT ![w] = "busy"]
           /\ UNCHANGED OtherState
```

Don't: the same long list copied into every action, where one copy later drops a variable.

```tla
Idle(w)  == /\ pc[w] = "idle"
            /\ pc' = [pc EXCEPT ![w] = "busy"]
            /\ UNCHANGED <<queue, inflight, closed, paused>>

Drain(w) == /\ pc[w] = "busy"
            /\ pc' = [pc EXCEPT ![w] = "idle"]
            /\ UNCHANGED <<queue, inflight, closed>>
```

Do: a two-clause formula stays inline, since a name would add nothing.

```tla
Close == /\ ~closed
         /\ closed' = TRUE
         /\ UNCHANGED <<queue, inflight, paused>>
```

Don't: a one-clause operator, named once, used once, where the name adds nothing.

```tla
IsNotClosed == ~closed

Close == /\ IsNotClosed
         /\ closed' = TRUE
         /\ UNCHANGED <<queue, inflight, paused>>
```

Do: `Next` dispatches to steps by name, because it sets no variables of its own.

```tla
Next == \E w \in Workers : Take(w) \/ Idle(w)
```

#### Frame

Do: every branch names its frame.

```tla
Finish(w) == /\ pc[w] = "idle"
             /\ Drained
             /\ pc' = [pc EXCEPT ![w] = "done"]
             /\ UNCHANGED <<queue, inflight, closed, paused>>
```

Don't: an `ELSE` branch that never names `closed`, so TLC may change it on that step.

```tla
Dispatch(w) ==
    /\ pc[w] = "idle"
    /\ IF queue # <<>> /\ Len(inflight) < Cap /\ ~paused
          THEN /\ inflight' = Append(inflight, Head(queue))
               /\ queue'    = Tail(queue)
               /\ pc'       = [pc EXCEPT ![w] = "busy"]
               /\ UNCHANGED closed
          ELSE /\ closed /\ queue = <<>>
               /\ pc' = [pc EXCEPT ![w] = "done"]
               /\ UNCHANGED <<queue, inflight>>
    /\ UNCHANGED paused
```

`closed'` is unconstrained in the `ELSE` branch.

#### Guards and predicates

Do: a guard shared by two actions is one named predicate.

```tla
CanSend(ch) == ~closed[ch] /\ Len(buf[ch]) < Cap[ch]

Send(ch, v) == /\ CanSend(ch)
               /\ buf' = [buf EXCEPT ![ch] = Append(@, v)]
               /\ UNCHANGED <<closed, panicked>>
```

Don't: the same guard copied into each action, where the copies drift apart.

```tla
Send(ch, v)       == /\ ~closed[ch] /\ Len(buf[ch]) < Cap[ch]
                     /\ buf' = [buf EXCEPT ![ch] = Append(@, v)]
                     /\ UNCHANGED <<closed, panicked>>

SelectSend(ch, v) == /\ ~closed[ch] /\ Len(buf[ch]) < Cap[ch]
                     /\ buf' = [buf EXCEPT ![ch] = Append(@, v)]
                     /\ UNCHANGED <<closed, panicked>>
```

#### Facts about inputs and built values

Do: a fact about an input that an action uses more than once is a predicate of that input.

```tla
IsRoundEnd(o) == o.k = "End" /\ o.s = m.dg

Settle(o) == /\ IsRoundEnd(o)
             /\ m' = [m EXCEPT !.dl = "spent"]
             /\ UNCHANGED <<q, res>>

Retire(o) == /\ IsRoundEnd(o)
             /\ q' = [q EXCEPT ![o.p] = Tail(@)]
             /\ UNCHANGED <<m, res>>
```

Don't: the same test copied into each action, where it drifts apart.

```tla
Settle(o) == /\ o.k = "End" /\ o.s = m.dg
             /\ m' = [m EXCEPT !.dl = "spent"]
             /\ UNCHANGED <<q, res>>

Retire(o) == /\ o.k = "End" /\ o.s # m.dg
             /\ q' = [q EXCEPT ![o.p] = Tail(@)]
             /\ UNCHANGED <<m, res>>
```

Do: a value built from parts is an operator that takes the old value as a parameter and primes nothing.

```tla
SuccessorQueue(qp, a) == JoinQueue(WithoutEntry(qp, 1), a)

Answer(p, a) == /\ q' = [q EXCEPT ![p] = SuccessorQueue(q[p], a)]
                /\ UNCHANGED <<m, res>>
```

Don't: the same value built inside the step, so the rule for the queue can only be read there and cannot be reused.

```tla
Answer(p, a) == /\ q' = [q EXCEPT ![p] = JoinQueue(WithoutEntry(q[p], 1), a)]
                /\ UNCHANGED <<m, res>>
```

#### Branches and outcomes

Do: a choice among values is a `CASE` in a fact, and the step reads it.

```tla
TakenPosition(w) ==
    CASE HasWork /\ HasRoom /\ Accepting -> Len(inflight) + 1
      [] OTHER                              -> 0

Take(w) == /\ pc[w] = "idle"
           /\ TakenPosition(w) # 0
           /\ inflight' = Append(inflight, Head(queue))
           /\ queue'    = Tail(queue)
           /\ pc'       = [pc EXCEPT ![w] = "busy"]
           /\ UNCHANGED <<closed, paused>>
```

Do: a choice among possible answers is a `\E` over the set of outcomes, in the step.

```tla
ExecuteFeedback(p) ==
    /\ IsFeedbackAtHead(p)
    /\ \E o \in FeedbackOutcomes(f) :
         /\ m' = o.s
         /\ ref' = NewFeedbackRecord(f, o)
```

Don't: a step that calls another step to set its variables, so the primed variables are hidden in the callee.

```tla
Dispatch(w) == Take(w) \/ Finish(w)

Take(w)   == ...                   \* sets inflight, queue and pc
Finish(w) == ...                   \* sets pc
```

Don't: the same choice as nested `IF`s in the step, with each branch's frame written by hand.

```tla
Dispatch(w) ==
    /\ pc[w] = "idle"
    /\ IF queue # <<>> /\ Len(inflight) < Cap /\ ~paused
          THEN /\ inflight' = Append(inflight, Head(queue))
               /\ queue'    = Tail(queue)
               /\ UNCHANGED closed
          ELSE /\ closed /\ queue = <<>>
               /\ UNCHANGED <<queue, inflight>>
    /\ UNCHANGED paused
```

#### Records

Do: a multi-line record whose fields are names or operator calls.

```tla
NewFeedbackRecord(f, o) ==
    [err     |-> o.x,
     changed |-> o.s # m,
     k       |-> f.k,
     x       |-> ViolatedGuardName(f, o)]
```

Don't: a conditional inside a one-line record.

```tla
NewFeedbackRecord(f, o) == [err |-> o.x, x |-> CASE stale -> "stale" [] OTHER -> "none"]
```

Do: a conditional moves into its own formula, and the record uses that formula.

```tla
StaleKind(f) ==
    CASE IsStaleAnswer(f) -> "stale"
      [] OTHER            -> "none"

NewFeedbackRecord(f, o) ==
    [err     |-> o.x,
     k       |-> f.k,
     x       |-> StaleKind(f)]
```

#### Conditionals

Do: multi-line, with the sub-formulas named.

```tla
ResolveAfter(g, f) ==
    IF f.k # "Resolve"
    THEN g.rs
    ELSE ResolveOutcome(g, f)

ResolveOutcome(g, f) ==
    CASE ~IsStale(f) -> "fresh"
      [] g.lost      -> "lost"
      [] OTHER       -> "stale"
```

Don't: a nested conditional on one line.

```tla
ResolveAfter(g, f) == IF f.k # "Resolve" THEN g.rs ELSE CASE ~IsStale(f) -> "fresh" [] g.lost -> "lost" [] OTHER -> "stale"
```

Do: a conditional that fits on one line stays on one line.

```tla
Flag(o) == IF o.k = "End" THEN TRUE ELSE FALSE
```

#### Names

Do: full words, predicates that start with `Is`, actions as verbs, values as facts, and the `Successor` and `Record` conventions.

```tla
NewMachine == [cont |-> FALSE, on |-> FALSE]
IsStaleAnswer(f) == f.k \in Ladder /\ f.g # m.dg
ExecuteFeedback(p) == ...
SuccessorGhost(g, f) == ...
NewFeedbackRecord(f, o) == ...
```

Don't: abbreviations, a predicate without `Is`, a name that says nothing about the step, and a value that is not derived from the variable's previous value but still carries `Successor`.

```tla
M0 == [cont |-> FALSE, on |-> FALSE]
Stale(f) == f.k \in Ladder /\ f.g # m.dg
Feed(p) == ...
GhAfter(gh, f) == ...
SuccessorFeedbackRecord(f, o) == ...
```

Do: `s` names the machine, a one-letter parameter that is allowed because `m` is a state variable.

```tla
\* @param s the machine: the coordinator's state record
BatchStarted(s) == s.on
```

Don't: `m` as the parameter, which hides the state variable `m` in the same formula.

```tla
BatchStarted(m) == m.on
```

Do: name the step for what the code does: `ExecuteFeedback`, because the code calls the input feedback.

```tla
ExecuteFeedback(p) == ...
```

Don't: a name that does not say what happens, so a reader has to ask "what is being fed?".

```tla
Feed(p) == ...
```

#### Comments

#### Tag order

Do: `@type` first, with a blank comment line above it, then the other tags in the fixed order.

```tla
\* IsStaleAnswer(f): the answer was asked under a deadline that has since moved.
\*
\* @type predicate
\*
\* @param f a queue entry
\*
\* @reads f.k the kind
\*
\* @used-by FeedbackOutcomes
```

Don't: `@type` directly under the prose.

```tla
\* IsStaleAnswer(f): the answer was asked under a deadline that has since moved.
\* @type predicate
```

Don't: `@type` after the other tags.

```tla
\* IsStaleAnswer(f): the answer was asked under a deadline that has since moved.
\*
\* @param f a queue entry
\*
\* @used-by FeedbackOutcomes
\*
\* @type predicate
```

Do: the prose says what the formula means to the design, `@literal` reads it aloud as a bulleted list, and each parameter, read, local and primed variable has its own tag.

```tla
\* IsStaleAnswer(f): the answer was asked under a deadline that has since moved,
\* so it describes a situation that no longer holds. Stale answers must change nothing.
\*
\* @literal IsStaleAnswer(f) holds when:
\*   - f is in the expiry ladder, and
\*   - the generation f was asked under is not the deadline's current generation.
\*
\* @param f a queue entry
\*
\* @reads f.k   whether the answer belongs to the expiry ladder
\* @reads f.g   the deadline generation it was asked under
\* @reads m.dg  the deadline generation now
\*
\* @used-by FeedbackOutcomes, IsStaleAnswerViolating, NewFeedbackRecord, ResolveVerdict
```

Don't: the literal reading in the prose, with no tag and no structure.

```tla
\* IsStaleAnswer(f) is true when f.k is in Ladder and f.g is not equal to m.dg.
```

Don't: tags with unaligned descriptions, or with no blank line between groups.

```tla
\* @reads f.k whether the answer belongs to the expiry ladder
\* @reads f.g the deadline generation it was asked under
\* @reads m.dg the deadline generation now
```

Do: the same tags, aligned.

```tla
\* @reads f.k   whether the answer belongs to the expiry ladder
\* @reads f.g   the deadline generation it was asked under
\* @reads m.dg  the deadline generation now
```

#### Comment content

Do: the explanation lives in the header, and the body has no inline comments.

```tla
\* IsRoundEnd(o): the answer closes the round the machine is on.
\*
\* @type predicate
\*
\* @literal IsRoundEnd(o) holds when o.k is "End" and o.s is the current deadline
\*          generation.
\*
\* @param o the answer being checked
\*
\* @reads m.dg  the deadline generation now
\*
\* @used-by Settle, Retire
IsRoundEnd(o) ==
    /\ o.k = "End"
    /\ o.s = m.dg
```

Don't: a comment on each clause, which is noise inside the definition and repeats what the header says.

```tla
IsRoundEnd(o) ==
    /\ o.k = "End"       \* the answer is the end of a round
    /\ o.s = m.dg        \* and it is the current generation
```

Do: each parameter has its own `@param` line, and each operator read has its own `@uses` line.

```tla
\* @param p the caller applying its head effect
\* @param a one set of entries that the effect's answers queue
\*
\* @uses SuccessorQueue, AnswerEntries
```

Don't: two parameters on one `@param` line.

```tla
\* @param p, a the caller and the answer
```

Do: each `@next` and `@local` binding has its own line.

```tla
\* @local e the head entry of p's queue
\*
\* @next q'      the queue of p, with e removed and a joined
\* @next res'    the result of p, after the effect
\* @next shared' the shell's shared result, after the effect
```

Don't: two primed variables on one `@next` line, so the reader cannot tell which description covers which variable.

```tla
\* @next q' and res' the queue and the result, after the effect
```

Do: every formula says where it is called.

```tla
\* @used-by Next
ApplyEffect(p) == ...
```

Don't: a formula with no `@used-by`, so the reader cannot tell whether it is still used.

```tla
ApplyEffect(p) == ...
```

Do: each annotation on its own comment line.

```tla
\* IsRoundEnd(o): the answer closes the round the machine is on.
\*
\* @type predicate
\*
\* @param o the answer being checked
IsRoundEnd(o) == ...
```

Don't: an annotation sharing a line with prose, with code, or with another tag.

```tla
\* IsRoundEnd(o): the answer closes the round the machine is on. @type predicate
\* @param o the answer being checked @used-by Settle
IsRoundEnd(o) == ... \* @type predicate
```

Do: a box whose closing `*)` lines up on every line, with each line padded to the frame.

```tla
(***************************************************************************)
(* Models dingo node.go at a0d5b50a4.                                      *)
(*   StartWriter   node.go:1397  indexer writer started under the gate     *)
(*   FailLater     node.go:1412  a later startup step returns an error     *)
(***************************************************************************)
```

Don't: lines that close early or run past the frame.

```tla
(***************************************************************************)
(* Models dingo node.go at a0d5b50a4. *)
(*   StartWriter   node.go:1397  indexer writer started under the gate     *)
(*   FailLater     node.go:1412  a later startup step returns an error, which rolls back *)
(***************************************************************************)
```

#### Module header

Do: define the module's terms once, before the definitions, and use them in that sense everywhere.

```tla
\* run: one caller's sequence of work on the coordinator, from a command until
\*      its queue is empty.
\*
\* ghost: bookkeeping a run keeps for the checks. The machine never reads it.
```

Don't: use "ghost" for a variable the machine reads, or leave a term undefined.

#### Decomposition and verdicts

Do: after a decomposition, run every config and compare each verdict and passing state count with the original.

```text
BlockFetchCommands.cfg   pass  distinct 7743   (before 7743)
BlockFetchCommandsX.cfg  bug   violated:Y     (before violated:Y)
```

Don't: call a decomposition behaviour-preserving without the comparison. A clause rewritten during the split can drop a guard, and the passing configs then show a different state count. A Bug config that starts passing means the split removed the behaviour the bug needs.

### Deadlock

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

### Fairness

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

### Split configs

Do:

```text
ConnLifecycleSafety.cfg     INVARIANTS NoPanic NoLeak   SYMMETRY Symmetry   (run with -workers auto)
ConnLifecycleLiveness.cfg   PROPERTY EveryCallReturns   smaller constants, no SYMMETRY
```

Don't: one cfg with both, which forces single-threaded checking and rules out symmetry for the invariants.

### Refinement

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

### Performance

Do: a fast config for iteration beside the real one.

```text
BlockFetchSmall.cfg:  Peers = {p1, p2}   MaxBlocks = 2
BlockFetch.cfg:       Peers = {p1, p2, p3}  MaxBlocks = 4
```

Don't: iterate on the large config and wait twenty minutes per edit.

### Symmetry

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

### Construct, don't filter

Do:

```tla
Assignments == { [i \in Items |-> f[i]] : f \in [Items -> Workers] }
```

Don't:

```tla
Assignments == { a \in SUBSET (Items \X Workers) : IsFunction(a) }   \* 2^(|I|*|W|) candidates
```

### Bind once

Do: bind a value that the step reads more than once, inside the arm that uses it.

```tla
Finish(w) ==
    /\ queue # <<>>
    /\ \E result \in {Outcome(w, Head(queue))} :
         /\ pool'  = result.pool
         /\ queue' = result.queue
         /\ act'   = result.act
```

The set has one member, so the step has the same successors as with `LET`, and TLC works `Outcome` out once.

Don't:

```tla
Finish(w) ==
    /\ queue # <<>>
    /\ LET result == Outcome(w, Head(queue))      \* under ENABLED: worked out three times
       IN /\ pool'  = result.pool
          /\ queue' = result.queue
          /\ act'   = result.act
```

This matters only where TLC evaluates `ENABLED`, which is in a config that checks liveness under fairness. Ordinary next-state evaluation keeps a `LET` value after its first use. In one real spec, binding one value once made a liveness run 12 times faster.

- `\E` works its set out at once and `LET` only when the value is read. Bind after the guards, in the `CASE` arm that uses the value, or an expression such as `Head(queue)` fails on an empty queue.
- It works only in an action or a predicate. A `fact` that returns a value keeps its `LET`s.

### Views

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

### Verdicts

Do: compare per config before and after any change.

```text
config                          before                  after
BlockFetchQueueBug.cfg          fails NoLostRange       fails NoLostRange      unchanged
BlockFetchQueue.cfg             pass  1,204,331 states  pass  211,880 states    unchanged (symmetry)
```

Don't: accept "all configs as expected" after an optimisation without checking that each Bug config still fails on the same property. A Bug config that starts passing means the optimisation removed the behaviour the bug needs.

Do: quote a figure with the record it comes from.

```text
PoolQueue.cfg passes with 211,880 distinct states at depth 31 (runs/pool.tsv, recorded at this commit).
```

Don't: a figure typed from an earlier run. The README and the record now disagree, and a reader cannot tell which run is the real one.

```text
README.md:       PoolQueue.cfg passes with 1,204,331 distinct states.
runs/pool.tsv:   PoolQueue.cfg  pass  -  pass  211880  31  12.4  ok  ...
```

### Expect

Do: name the property a Bug config must violate, and which kind of Bug config it is.

```text
\* PoolCloseNoWaitBug.cfg
\* Mutation: Return without `held = 0`.
\* EXPECT: NoHandleAfterClose
\* SPEC: PoolBugs.tla
CONSTANT IsEveryHandleReturned <- BuggyIsEveryHandleReturned
INVARIANT NoHandleAfterClose
```

```text
$ scripts/run-model.sh specs/pool
  fails  PoolCloseNoWaitBug.cfg (as expected) [NoHandleAfterClose]
  WRONG  PoolLeakBug.cfg: violated 'TypeOK', expected 'NoLeak'
  WRONG  PoolGrantBug.cfg: TLC could not check it (parse or evaluation error)
```

Don't: accept any failure. After an edit that swaps an `INVARIANT` line or breaks a definition, the config still "fails as expected" and no longer shows its defect.

### Planted bugs

Do: keep the design in one module, with the guard under its own name.

```tla
---- MODULE Pool ----
\* The answer is for the batch that is still current.
IsAnswerCurrent(r) == pending[r].batch = current

Answer(r) ==
    /\ pending[r] # None
    /\ IsAnswerCurrent(r)
    /\ Apply(r)
```

Do: put every planted bug in a second module that extends it.

```tla
---- MODULE PoolBugs ----
EXTENDS Pool

\* BUG: accepts every answer, without checking again which batch it was for.
\*
\* Replaces:   IsAnswerCurrent
\* Used by:    PoolStaleAnswerBug.cfg
\* Must fail:  NoStaleAnswer
BuggyIsAnswerCurrent(r) == TRUE
```

Do: swap it in from the Bug config.

```text
\* PoolStaleAnswerBug.cfg
\* EXPECT: NoStaleAnswer
\* SPEC: PoolBugs.tla
SPECIFICATION Spec
CONSTANT IsAnswerCurrent <- BuggyIsAnswerCurrent
INVARIANT NoStaleAnswer
```

Don't: test a fault constant inside the real step. Nothing marks the first clause as wrong, so it reads as something the design does.

```tla
Answer(r) ==
    /\ pending[r] # None
    /\ (Mutation = "NoStamp" \/ pending[r].batch = current)
    /\ Apply(r)
```

### Cases

Do: list the primed assignments once, and pick the case in a named value.

```tla
TakeAnswer(c) ==
    /\ answers[c] # <<>>
    /\ machine' = MachineAfterAnswer(c, Head(answers[c]))
    /\ answers' = [answers EXCEPT ![c] = Tail(@)]
    /\ UNCHANGED peers

MachineAfterAnswer(c, answer) ==
    CASE IsBlock(answer)    -> MachineAfterBlock(c, answer)
      [] IsRangeEnd(answer) -> MachineAfterRangeEnd(c, answer)
```

Do: make separate steps when the cases set different variables.

```tla
Connect(p) ==
    /\ p \notin peers
    /\ peers' = peers \cup {p}
    /\ UNCHANGED <<machine, answers>>
```

Don't: repeat the same list in a step per case. To see what `TakeAnswer` changes, a reader must open every case and compare the lists.

```tla
TakeBlock(c) ==
    /\ IsBlock(Head(answers[c]))
    /\ machine' = MachineAfterBlock(c, Head(answers[c]))
    /\ answers' = [answers EXCEPT ![c] = Tail(@)]
    /\ UNCHANGED peers

TakeRangeEnd(c) ==
    /\ IsRangeEnd(Head(answers[c]))
    /\ machine' = MachineAfterRangeEnd(c, Head(answers[c]))
    /\ answers' = [answers EXCEPT ![c] = Tail(@)]
    /\ UNCHANGED peers

TakeAnswer(c) ==
    /\ answers[c] # <<>>
    /\ TakeBlock(c) \/ TakeRangeEnd(c)
```

### Constructors

Do: make a record in its constructor, from the things it is made of, and document each field there.

```tla
\* A block that has arrived and waits for its verification.
\*
\* @type   fact
\*
\* @param  c      the connection the block came from
\* @param  block  the block as the peer sent it
\*
\* @field  conn   the connection to penalise if the block is invalid
\* @field  hash   the block's hash, which tells two copies apart
\* @field  batch  the batch that was running when the block arrived
\*
\* @reads  machine  the running batch
NewUnverifiedBlock(c, block) ==
    [conn  |-> c,
     hash  |-> block.hash,
     batch |-> machine.batch]
```

Don't: give the constructor one parameter for each field. It only renames the brackets, and each caller still has to know how to fill them.

```tla
NewUnverifiedBlock(conn, hash, batch) ==
    [conn |-> conn, hash |-> hash, batch |-> batch]
```

### Arguments

Do: give every value its own name, so that the step only lists them.

```tla
NewUnverifiedBlock(c, block) ==
    [conn  |-> c,
     hash  |-> block.hash,
     batch |-> machine.batch]

MachineWithBlock(c, block) ==
    [machine EXCEPT !.verifying = @ \cup {NewUnverifiedBlock(c, block)}]

IsBlockAlreadyHeld(block) ==
    \E held \in machine.held : held.hash = block.hash

HistoryAfterBlock(block) ==
    [history EXCEPT !.isDuplicateSeen = @ \/ IsBlockAlreadyHeld(block)]

TakeBlock(c, block) ==
    /\ machine' = MachineWithBlock(c, block)
    /\ history' = HistoryAfterBlock(block)
    /\ effects' = Append(effects, VerifyEffect(c, block))
```

Don't: build the values in place. The reader has to take the formula apart to find its parts, and none of them can be checked alone.

```tla
TakeBlock(c, block) ==
    LET entry == [conn |-> c, hash |-> block.hash, batch |-> machine.batch]
    IN /\ machine' = [machine EXCEPT !.verifying = @ \cup {entry}]
       /\ history' = [history EXCEPT !.isDuplicateSeen = @ \/ \E held \in machine.held :
                                                                held.hash = block.hash]
       /\ effects' = Append(effects, VerifyEffect(c, block))
```

### Versions

Do: write the result once, with a line for each field that changes.

```tla
PublishedBatch(batch) ==
    [batch EXCEPT
        !.ends    = SuccessorEnds(batch),
        !.version = SuccessorVersion(batch),
        !.isEmpty = IsEmptyPlanKept(batch)]

SuccessorEnds(batch) ==
    IF IsBatchEnding(batch)
    THEN batch.ends + 1
    ELSE batch.ends
```

Don't: build it in numbered steps. To learn when `version` changes, a reader has to follow all three.

```tla
PublishedBatch(batch) ==
    LET b1 == IF IsBatchEnding(batch) THEN [batch EXCEPT !.ends = @ + 1] ELSE batch
        b2 == IF IsReadingChanged(b1) THEN [b1 EXCEPT !.version = @ + 1] ELSE b1
        b3 == IF b2.isDue THEN b2 ELSE [b2 EXCEPT !.isEmpty = FALSE]
    IN b3
```

When a later step reads a field that an earlier one changed, its predicate says so by name. If the order still matters after that, the code has two steps there, and so has the model.

### Parameters

Do: one formula for each thing the step changes, each taking the input. `TakeBlock` above has two parameters, and so has everything it calls.

Don't: one formula that takes every value the step needs and hands them back in a parcel.

```tla
StepOutcome(caller, newMachine, newEffects, newHistory, record) ==
    [machine |-> Published(newMachine),
     effects |-> newEffects,
     history |-> newHistory,
     record  |-> record]

TakeBlock(c, block) ==
    LET outcome == StepOutcome("shell", MachineWithBlock(c, block),
                               <<VerifyEffect(c, block)>>, HistoryAfterBlock(block),
                               BlockRecord(c, block))
    IN ...
```

`caller` is not used, and three others only pass through. What is left is one formula with one parameter, `Published(newMachine)`, and the step can call that itself.

### Size

Don't: move the primed assignments into a helper to make the step shorter. A reader at `TakeAnswer` can no longer see what the step changes.

```tla
TakeAnswer(c) ==
    /\ answers[c] # <<>>
    /\ SetAfterAnswer(c)
```

Don't: one step that works out every value first and passes them all down. A reader has to know what eight short names mean, and the limit is three parameters.

```tla
TakeAnswer(c) ==
    LET a   == Head(answers[c])
        cur == IF a.kind = "end" THEN IsEndCurrent(c, a) ELSE IsBlockCurrent(c, a)
        dis == IF cur THEN 0 ELSE discards[c]
        m0  == IF dis > 0 THEN Drained(machine, c) ELSE machine
    IN /\ machine' = MachineAfterAnswer(c, a, cur, dis, m0, hist, rec, eff)
       /\ answers' = [answers EXCEPT ![c] = Tail(@)]
       /\ UNCHANGED peers
```

### Mutations

Do: remove one guard and let the remaining actions produce the violation. `BuggyIsAnswerCurrent` above does this: it is `TRUE`, and `Answer` does the rest.

Don't: a mutation that writes the violation itself.

```tla
\* Proves that OneAnswer can see two answers, not that anything prevents them.
BuggySuccessorAnswers == answers + 2
```

Such a config may stay as an illustration, labelled as one.

## Reductions

Detail for the "Reductions" rules in [SKILL.md](../tla-guidelines/SKILL.md#reductions-details). A reduction is any modelling choice that cuts distinct states or interleavings by asserting something about the code: an order, a canonical form, an interchangeability, an irrelevance, an atomicity. Each is a claim about the code, and a false one removes exactly the behaviours a bug lives in.

### The reductions

| Reduction | Cuts | The code must guarantee | Hides, when it does not |
| --- | --- | --- | --- |
| **Queue order**: a first-in-first-out sequence taken at the head, instead of a free pick from a set | every interleaving of the other pick orders | one consumer, taking in arrival order, under one lock or from one channel | out-of-order delivery, a second consumer, a requeue at the tail |
| **Sort or canonical order**: a set kept as a sorted sequence, or a record normalised after each step | permutations of equal content | the code keeps the same order, or nothing reads the order | a bug in the insert position; anything that compares by position |
| **Order as an unordered collection**: a bag or set where the code has a queue | orderings of the queue | nothing in the code or a property depends on the order | starvation, FIFO violations, head-of-line blocking |
| **Symmetry** over model values | about n! | the elements are interchangeable: nothing ranks, orders or names one | anything decided by rank, id order or send order |
| **`VIEW`** dropping a variable from the fingerprint | states that differ only there | no action and no checked property reads it | the behaviours reachable only from the merged states |
| **Atomicity grouping**: several code steps as one action | the interleavings between them | no other process can step in between: one lock held throughout, or state no one else reaches | every bug between the steps; the classic is a fold across a lock release |
| **Imposed order between processes**: one process's step enabled only after another's | orders the code cannot produce | a happens-before edge in the code: a join, a channel receive, a held exclusion | the race, if the edge is a habit of the scheduler and not a guarantee |
| **Small constants** | everything larger | the bug needs no more than the bound | a per-item bound that coincides with the aggregate at one item; a wrap at three |

Two of these pull in opposite directions, and both mistakes are common:

- A sequence where the code is unordered adds states that differ only in an order nothing reads. Use a bag.
- A free pick where the code is ordered adds interleavings the code cannot perform, and traces a corpus replay cannot follow. Splitting inputs into commands and per-run feedback, with each run's feedback in a first-in-first-out queue, grows the state count if any run may take any entry; it shrinks again once the model takes entries in the order the code's executor already does.

Model the order the code has, no more and no less.

### When a reduction is sound

All three, recorded in the cfg or the spec beside the reduction:

1. **The code guarantees it.** Cite the file and line that makes it so: the single consumer loop, the sorted insert, the lock held across both steps, the join before the next start.
2. **An assertion or test pins it in the code.** A postcondition that the queue is taken at the head, a self-check that the slice is sorted, a test that a second consumer is refused. If the code later loses the guarantee, the assertion fails; without it the model stays green and wrong (core [contracts both ways](../core-model-driven/SKILL.md#contracts-both-ways)).
3. **The reduction is measured**, as below, and a control config keeps it off.

```text
\* FetchFeedback.cfg
\* Order = "fifo": a run takes its feedback at the head of its own queue.
\* Code: executor.go cascade 102-125 applies a round's effects in order and
\* executes their answers in order; one goroutine per run.
\* Pinned by: check.Post in cascade (answers executed == answers queued, in
\* order) and TestCascadeOrder.
\* Control: FetchFeedbackFreeSmall.cfg, Order = "free", same invariants.
CONSTANT Order = "fifo"
```

Symmetry has its own conditions (model values, no `CHOOSE`, nothing ordered or named, no liveness), listed in [SKILL.md](../tla-guidelines/SKILL.md#performance). A `CHOOSE` of the least element to canonicalise a set orders it, and so rules symmetry out on that set.

### When it hides bugs

Don't reduce when:

- **the order is only usual.** Goroutine start order, map iteration, arrival order across two connections, which of two timers fires first, which waiter a broadcast wakes: the scheduler's habit is not the code's guarantee;
- **the reordering is the bug.** A model of a suspected out-of-order publish cannot assume publication order;
- **something reads the canonical form.** A property or action that compares by position, takes "the first", or counts distinct entries sees the normalised value, not the code's;
- **the grouped steps straddle a lock release, a blocking send or a wait.** That boundary is where every other process steps in;
- **the dropped variable feeds a guard**, even indirectly through a definition;
- **the constants make two bounds coincide.** One item, one connection or one batch often makes a per-item rule and an aggregate rule the same number, so the property is decided by whichever is checked first and the other is unpinned. Use the smallest constants at which they differ.

A reduction added because a run was slow, with the justification written afterwards, is the pattern to refuse.

### Measuring

Record for every config, before and after any change to a spec: distinct states, depth, time and verdict (and for a Bug config, the property it fails on).

```text
config                  before                     after                      note
FetchTarget.cfg         pass  19,248,075  d 61     pass  9,611,204  d 61      halved: see proof
FetchTargetForkBug.cfg  fails ForkNotLost          fails ForkNotLost          unchanged
FetchSmall.cfg          pass  7,743  d 23          pass  7,743  d 23          feature off: unchanged
```

- **With the new feature off, the count is unchanged.** A refactor of a spec that adds a switch leaves every old config at its old distinct-state count and depth when the switch is at its old value. A different number means the refactor changed the old behaviour.
- **A drop needs a proof that no behaviour was lost.** Two parts:
    1. **Equal reachable sets under a `VIEW`.** Define one projection onto the variables both versions share (the old spec's variables, expressed in the new one's). Run the old spec and the new one, new features off, each with that `VIEW`, and compare: the same number of distinct states at least, and the same set where the states can be dumped and diffed. A smaller set is a lost behaviour; a larger one is a new behaviour that should have been behind the switch.
    2. **An ablation.** Put each reduction back alone and rerun. Each one's share of the drop is recorded, the shares account for the whole, and every verdict is the same with it on and off. A share nobody can attribute is a lost behaviour until found.
- **A rise is explained too**: which new variable or interleaving it comes from, and whether a ghost variable belongs in the fingerprint.
- **Every Bug config still fails on the same property.** One that starts passing means the reduction removed the behaviour the bug needs.
- **Keep the control.** A config at small constants with the reduction off, checking the same properties, stays in the suite. When it and the reduced config disagree, the reduction is wrong.
- A config whose trace needs both halves of a split stays unsplit, as a long-run config outside the routine check.

### Budgets

- Set two budgets per config and write them down: one for iteration, one for the full run. A config over budget is split by subject, the steps the subject does not read made atomic, before anything is added to it.
- Prefer an exact reduction (resetting scratch state that is dead after a step, so two states become equal) to a `VIEW`, which only declares them equal.
- A reachability probe that needs large constants reports "unreachable at this bound", with the bound; it does not report unreachable.
