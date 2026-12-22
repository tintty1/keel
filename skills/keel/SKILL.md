---
name: keel
description: Use when the owner types /keel, or asks for careful engineering work without naming a kind. Routes to keel-build, keel-fix, keel-explain, keel-think, keel-review or keel-refactor, and holds the rules, templates, roles and scripts they share.
---

# keel

The owner cannot read every line you write. They trust evidence they can check and a few decisions they understand. Everything here serves those two.

## Route

| The owner wants | Skill |
|---|---|
| A new project, or a feature in an existing one | keel-build |
| A bug fixed or diagnosed, a slow path, a security hole | keel-fix |
| To understand how or why something works | keel-explain |
| To explore an idea before building it | keel-think |
| A change reviewed and fixed until clean, or a teammate's PR reviewed | keel-review |
| A refactor: split a huge file, untangle a module, remove duplication, delete an old API | keel-refactor |

Open that skill's `SKILL.md` in the sibling folder (such as `../keel-build/SKILL.md`) and follow it. For work that fits none, follow `core.md` and `code.md` with your own judgment.

## What lives here

`<keel>` is this folder's absolute path. Use it to point agents and scripts at these files.

- `core.md`: sizing, deciding, asking, delegating, reporting. Every skill reads it first.
- `code.md`: the bar for code. Read it before writing or reviewing code.
- `search.md`: how to find code with semble, CodeGraph or grep.
- `brief.md`: the one-screen brief the owner approves before a build.
- `handoff.md`: what the owner gets at the end, with a map of what to read.
- `verify.md`: the template for `VERIFY.md`, the committed recipe a verifier follows to launch and drive the owner's app.
- `roles/`: briefs for the builder, verifier, reviewer and cleaner agents.
- `scripts/second_opinion.py`: runs a prompt in a fresh agent (Claude Code at high effort, unless another CLI is asked for) in a throwaway clone of the repo.
- `scripts/comment_check.py`: lists the comments a diff adds and flags those that cite the plan or narrate history.
- `scripts/size_check.py`: lists the files a change grew past a healthy size.
- `scripts/cochange.py`: lists the files that change in the same commits as one file.
- `scripts/codegraph_sync.py`: gives a worktree a CodeGraph index by copying the main or master worktree's and syncing it.
- `scripts/knockout.py`: deletes or replaces lines in a throwaway copy and runs a check, to see what depends on them.
