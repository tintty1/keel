---
name: keel-fix
description: Use when the owner types /keel-fix, or reports a bug, a regression, a slow path or a security hole to fix or diagnose. Reproduces it on the real surface, rules out hypotheses with runs to find the root cause, fixes it there and shows the repro flip from failing to passing, or stops before the fix for "diagnose only".
---

# keel-fix

Read `../keel/core.md`, then `../keel/code.md`.

Every changed line traces to evidence. A change that "might help" is a hypothesis and does not ship.

## 1. Restate

Two lines: what happens, what should happen, where. Size it (core.md) and work on a branch (core.md, Branch and base).

## 2. Reproduce

First check it is not fixed already. Search open PRs and recent commits for it (`gh pr list --search <words>`, `git log --grep <words>`). If a fix exists, verify that fix instead of writing another.

Reproduce it yourself on the real surface (the app, the CLI, the request the user made), following `VERIFY.md` when the repo has one, then shrink it to the smallest repeatable repro. A repro names the right end state and the broken one, reaches the broken state the way the user did without forcing it, and shows it twice from a fresh start. That is the proof: a failing test in the repo's own suite when there is a cheap test path, else a script under `.keel/<slug>/`. For a slow path, the repro is a baseline, the median of at least five runs on the same build and data. For a security hole, it is the input that gets through.

If it will not reproduce, tighten the conditions, add logging, or build the input it needs. Then stop at one of three ends: reproduced; not reproduced, with what you tried (on the main branch's head a bug the report saw on an older build may be fixed already); or blocked, asking the owner for exactly what is missing. No repro, no fix.

## 3. Root cause

For a bug in or near a library, first search its issue tracker and changelog for a known fix or a documented workaround. List the hypotheses and what each predicts. Each round, run the experiment that rules out the most: a log line, `git bisect`, knocking code out (`<keel>/scripts/knockout.py`), a working input next to a failing one. Name the first place the system goes wrong, with the evidence and `path:line`. A guard is a fix only when the state it guards against is legitimate.

After two failed fixes for the same symptom, stop and test their shared premise (core.md, When something keeps failing).

**Diagnose only**: stop here and report the cause, the fix you would make, and its risk.

## 4. Fix

Make the smallest change at the root cause, even when that takes a refactor. A workaround follows `../keel/code.md`, No hidden workarounds. Hand a large fix to a builder (`../keel/roles/builder.md`). When the repro is a test, commit it before the fix. The repro flips from failing to passing on the same surface.

Before applying a risky fix (a backfill, a data migration, a delete), send the owner the cause and the planned fix in five lines and wait for their go.

## 5. Look around

Search for the same pattern elsewhere. Fix the instances that share this root cause, or list them. When finding the cause took a long dig, propose under Open the cheap, always-on signal (a log line, a metric, an assertion) that would have shown it at first look. Run the repo's checks. For a medium or risky fix, a verifier (`../keel/roles/verifier.md`) confirms the repro flip on the real surface, then run keel-review on the diff.

## Report

What was broken, the root cause with its evidence, the fix, the one fact the fix is safe because of with the run that proves it, the repro output before and after (pasted), where else the pattern lives, and Debt: every workaround with its real fix, or "None."
