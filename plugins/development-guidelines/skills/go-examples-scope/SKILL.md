---
name: go-examples-scope
description: Do and Don't pairs for go-guidelines on splitting refactors, moves and fixes into commits. Use when planning or reviewing Go commits.
---

# Go examples: scope of a change

Do and Don't pairs for the rules in [go-guidelines](../go-guidelines/SKILL.md). Identifiers are illustrative.

## Scope of a change

Do: two commits, each reviewable on its own.

```text
refactor: extract fee calculation from Quote      (no behaviour change, tests unchanged)
fix: round fee up to the next whole unit          (one line plus a failing-first test)
```

Don't: one commit that fixes rounding, renames three types, moves two files and reorders imports.

```text
fix: fee rounding and cleanup                     (412 lines changed; the fix is 1 of them)
```

Do: a surgical fix when you are not refactoring.

```diff
-	return base + size*perByte
+	return base + (size*perByte+999)/1000*1000
```

Don't: the same fix with the function rewritten around it.

```diff
-func calc(b, s, p uint64) uint64 {
-	return b + s*p
-}
+func fee(size int, p Params) uint64 {
+	var total uint64 = p.Base
+	// ... 20 new lines ...
+}
```

Do: a reviewed plan, then small steps that each land green.

```text
plan: split Store into cache, writer, reader     (reviewed; diagram; 6 steps; benchmarks named)
refactor: move Entry and errors to store/types    (step 1 of 6)
refactor: extract writer behind Committer         (step 2 of 6)
...
```

Don't: start pulling threads and see where it goes.

```text
refactor: start splitting Store                   (3,800 lines, 41 files, tests disabled "for now")
wip: more splitting
fix: tests after split
```
