---
name: keel-build
description: Use when the owner types /keel-build, or asks to build a new project or add a feature to an existing codebase. One checkpoint on a one-screen brief, then thin slices verified on the real surface by an agent that did not write them, a review by another vendor's model, cleanup, and a handoff that maps the few places worth reading.
---

# keel-build

Read `../keel/core.md`, then `../keel/code.md`.

## 1. Understand, no code yet

- Read what the owner gave you, then the code it touches: entry points, the data model, how a similar feature was built, how the app is run and tested. In a large codebase, send an explorer subagent and keep only its summary.
- New project: use the stack the owner named. Otherwise pick the most common, boring stack that fits and list it under Decisions for you, since a stack is costly to change.
- Look for prior art on unfamiliar or complex parts (core.md, Look for prior art), and run what a run can settle (core.md, Decide or ask).

## 2. Brief and checkpoint

Size the work (core.md). If keel-think already wrote `.keel/<slug>/brief.md`, start from it.

- **Small**: tell the owner in three lines what you will do, what done means and what stays the same. Build it yourself on a branch (core.md, Branch and base), verify it once on the real surface, run `comment_check.py` and `size_check.py`, and report in five lines: what changed, the proof, and Debt. Skip steps 3 to 5.
- **Medium or risky**: write `.keel/<slug>/brief.md` from `../keel/brief.md`. Before slicing, write `.keel/<slug>/notes.md` for the agents: the data shape (types, state owners, public signatures), where new code lives (a new module, not the biggest file nearby), any refactor that makes the change easy (first, in its own commit), the files and the order. Slices follow the shape, not the other way round.

Send the whole brief and wait for the owner's go. This is the only stop. Apply their edits to Done means word for word.

Medium work does not wait in two cases. The owner's message already gives the goal, a done check and the proof they want, and no decision passes the ask test (core.md, Decide or ask). Or the owner says not to stop, and each decision that passes the ask test is taken the way cheapest to undo and listed under Open. Either way, write the brief from their words, send its In my words and Done means, and start. Risky work always waits for the go.

## 3. Build in slices

Make the branch and record the base (core.md, Branch and base). A slice is at most about 400 changed lines, so split bigger ones. Slice 1 is a thin end-to-end path through the least known part. In a new project it also adds one command each to run the app, run the tests and check the main flow, written in the README, and its verifier writes `VERIFY.md` from them.

For each slice:

1. Start a builder (`../keel/roles/builder.md`) with the slice, its done-means examples and their Checks, its files, the data shape from notes, the bar, the branch and the base.
2. Read its diff and check it against the shape and `code.md` before anything else runs.
3. Start a verifier (`../keel/roles/verifier.md`) on the slice's done-means. A `fail` goes to a fresh builder with the verifier's output. Two fails or a `blocked` park the slice under Open (core.md, When something keeps failing).

If the brief proves wrong mid-build, decide and log a change that is reversible and inside the goal. A change to what the owner approved parks that slice under Open while you finish the others.

## 4. Review and clean

Commit and start keel-review round 1 on the whole branch in the background. Once its copy exists (`second_opinion.py` prints `copy made`, or `--prepare` prints a path), run a cleaner (`../keel/roles/cleaner.md`) on the branch meanwhile: it changes no behavior. When both finish, triage as keel-review says, skipping reader issues the cleaner fixed.

## 5. Hand off

1. A verifier reruns every done-means check once at the final commit.
2. Write `.keel/<slug>/handoff.md` from `../keel/handoff.md` and send it.

Open PRs only when the owner asked: one per slice, stacked in slice order. Each body is the handoff's Result, Proof and Read these sections for that slice.
