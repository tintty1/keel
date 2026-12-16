---
name: keel-build
description: Use when the owner types /keel-build, or asks to build a new project or add a feature to an existing codebase. One checkpoint, a one-screen brief with examples of done and only the decisions that need the owner. After their go it builds in thin slices, each checked on the real surface by an agent that did not write it, reviewed by another vendor's model, cleaned of comment noise, and handed off with a map of the few places worth reading.
---

# keel-build

Read `../keel/core.md`, then `../keel/code.md`.

## 1. Understand, no code yet

- Read what the owner gave you, then the code it touches: entry points, the data model, how a similar feature was built, how the app is run and tested. In a large codebase, send an explorer subagent and keep only its summary.
- New project: use the stack the owner named. Otherwise take the most common, boring stack that fits, and list it under Decisions for you, because a stack is costly to change.
- Settle by running what a run can settle (core.md, Decide or ask).

## 2. Brief and checkpoint

Size the work (core.md).

- **Small**: tell the owner in three lines what you will do and what done means, then build it yourself and skip to step 5.
- **Medium or risky**: write `.keel/<slug>/brief.md` from `../keel/brief.md`, and `.keel/<slug>/notes.md` for the agents: the data shape (types, state owners, public signatures), where the new code lives (a new module, not the biggest file nearby), any refactor that makes the change easy (it goes first, as its own commit), the files, the order. Fill notes before slices. Slices follow the shape, not the other way round.

Send the brief whole and wait for the owner's go. This is the only stop. Apply their edits to Done means word for word: they are the best input you will get.

## 3. Build in slices

Slice 1 is a thin end-to-end path through the least known part. In a new project, run `git init` and commit the skeleton first, then slice 1 also sets up one command each to run the app, run the tests, and check the main flow, written in the README, so every later slice can be verified.

For each slice:

1. Start a builder (`../keel/roles/builder.md`) with the slice, its done-means examples, its files and the data shape from notes.
2. Read its diff. Check it against the shape and against `code.md` before anything else runs.
3. Start a verifier (`../keel/roles/verifier.md`) on the slice's done-means. A `fail` goes to a fresh builder together with the verifier's output.

Slices with disjoint files may run at once, each in its own worktree.

When the brief proves wrong mid-build: decide and log it when the change is reversible and inside the goal. When it changes what the owner approved, park that slice, finish the others, and list it under Open.

## 4. Review

Run keel-review on the whole branch. For risky work, also run it after each slice that touches the risky part.

## 5. Clean and hand off

1. Start a cleaner (`../keel/roles/cleaner.md`) on the branch.
2. A verifier reruns every done-means check once at the final commit.
3. Write `.keel/<slug>/handoff.md` from `../keel/handoff.md` and send it.

Open a PR only when the owner asked. Its body is the handoff's Result, Proof and Read these sections.
