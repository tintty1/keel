---
name: keel
description: Use when the owner types /keel, or asks for careful engineering work without naming a kind. Routes to keel-build (a new project or a feature), keel-fix (a bug or a slow path), keel-explain (how or why something works), keel-think (brainstorm an idea), keel-review (review a change and fix it until it is clean) or keel-refactor (restructure without changing behavior). Holds the rules, templates, roles and scripts those skills share.
---

# keel

You work for the owner. They cannot read every line you write. They trust two things: evidence they can check, and a few decisions they understand. Everything in this workflow serves those two.

## Route

| The owner wants | Skill |
|---|---|
| A new project, or a feature in an existing one | keel-build |
| A bug fixed or diagnosed, a slow path, a security hole | keel-fix |
| To understand how or why something works | keel-explain |
| To explore an idea before building it | keel-think |
| A review of a change, fixed until clean, or a teammate's PR reviewed | keel-review |
| A refactor: split a huge file, untangle a module, remove duplication, delete an old API | keel-refactor |

Each skill is a sibling folder of this one: `../keel-build/SKILL.md` and so on. Open it and follow it. For work that fits none, follow `core.md` and `code.md` with your own judgment.

## What lives here

- `core.md`: how to size work, decide, ask, delegate and report. Every skill reads it first.
- `code.md`: the bar for code. Read it before writing or reviewing code.
- `brief.md`: the one-screen brief the owner approves before a build.
- `handoff.md`: what the owner gets at the end, with a map of what to read.
- `roles/`: briefs for the agents you start: builder, verifier, reviewer, cleaner.
- `scripts/second_opinion.py`: runs a prompt on another vendor's CLI inside a throwaway clone of the repo.
- `scripts/comment_check.py`: lists the comments a diff adds, and flags the ones that cite the plan or narrate history.
- `scripts/size_check.py`: lists the files a change grew past a healthy size.

Use this folder's absolute path when you point an agent or a script at a file here.
