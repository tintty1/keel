---
name: keel-fix
description: Use when the owner types /keel-fix, or reports a bug, a regression, a slow path or a security hole to fix or diagnose. Reproduces it on the real surface, finds the root cause by ruling out hypotheses with runs, fixes it where the system first goes wrong, and shows the reproduction flip from failing to passing. "Diagnose only" stops before the fix.
---

# keel-fix

Read `../keel/core.md`, then `../keel/code.md`.

Every changed line traces to evidence. A change that "might help" is a hypothesis, and it does not ship.

## 1. Restate

Two lines: what happens, what should happen, where. Size it (core.md), and work on a branch (core.md, Branch and base).

## 2. Reproduce

Reproduce it yourself on the real surface: the app, the CLI, the request the user made. Then shrink it to the smallest repeatable repro: a failing test in the repo's own test suite when there is a cheap test path, else a script under `.keel/<slug>/`. It is the proof.

- A slow path: the repro is a baseline, the median of at least five runs on the same build and data.
- A security hole: the repro is the input that gets through.

When it will not reproduce, tighten the conditions, add logging, or build the input it needs. Ask the owner only after that, and say exactly what is missing.

## 3. Root cause

When the bug sits in or near a library, search its issue tracker and changelog first: it may be known, with a fix or a documented workaround. List the hypotheses. Each round, run the experiment that rules out the most: a log line, `git bisect`, knocking code out, a working input next to a failing one. Name the first place the system goes wrong, with the evidence and `path:line`. A guard is a fix only when the state it guards against is legitimate.

Two fixes for the same symptom failed: stop and test the premise they shared (core.md).

**Diagnose only**: stop here. Report the cause, the fix you would make, and its risk.

## 4. Fix

Make the smallest change at the root cause, even when the root cause asks for a refactor. A workaround follows `../keel/code.md`, No hidden workarounds. Hand a large fix to a builder (`../keel/roles/builder.md`). The repro flips from failing to passing on the same surface. When the repro is a test, commit it before the fix.

Risky fix (a backfill, a data migration, a delete): before applying it, send the owner the cause and the planned fix in five lines, and wait for their go.

## 5. Look around

Search for the same pattern elsewhere. Fix the instances that share this root cause, or list them. Run the repo's checks.

Medium or risky fix: a verifier (`../keel/roles/verifier.md`) confirms the repro flip on the real surface, then run keel-review on the diff.

## Report

What was broken, the root cause with its evidence, the fix, the repro output before and after (pasted), where else the pattern lives, and Debt: every workaround with its real fix, or "None."
