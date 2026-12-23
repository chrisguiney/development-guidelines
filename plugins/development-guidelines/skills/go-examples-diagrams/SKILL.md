---
name: go-examples-diagrams
description: Do and Don't pairs for go-guidelines on state and sequence diagrams in a package README. Use when a Go machine, shell or its README changes.
---

# Go examples: diagrams

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

## Diagrams

Do: the machine's `README.md` has a state diagram; each transition is labelled with its input and, after a `/`, the effects it emits.

````markdown
<!-- gate/README.md -->

# gate

## Machine

```mermaid
stateDiagram-v2
  [*] --> Free
  Free --> Held: Acquire(w) / Grant(w)
  Held --> Held: Acquire(w) (queued)
  Held --> Held: Release(w) / Grant(next)
  Held --> Free: Release(w) (queue empty) / Changed
  Held --> Held: Deadline(w) / Expire(w)
```
````

Do: the shell's `README.md` has a sequence diagram of each main operation, with the handle lifecycle and where the lock is held.

````markdown
<!-- gate/README.md -->

## Shell

```mermaid
sequenceDiagram
  participant C as Caller
  participant S as Gate (shell)
  participant M as Machine
  participant W as Waker (goroutine)

  C->>S: StartWrite(ctx)
  activate S
  Note over S: mu held
  S->>M: Acquire(w)
  M-->>S: effects [Grant(w)]
  deactivate S
  S->>W: perform Grant(w)
  W-->>C: Permit
  C->>S: Permit.End(ctx)
  activate S
  Note over S: mu held
  S->>M: Release(w)
  M-->>S: effects [Changed]
  deactivate S
  C->>S: Close(ctx)
  activate S
  Note over S: mu held
  S->>M: Close()
  M-->>S: effects [Refused, Cancel(outstanding)]
  deactivate S
  Note over S: wait for every Permit.End(ctx); on ctx.Done() escalate, log, keep waiting
  S->>W: join
  S-->>C: nil, no permit outstanding
```
````

Don't: a diagram that has drifted from the code, or no diagram at all.

````markdown
```mermaid
stateDiagram-v2
  Free --> Held
```
````
