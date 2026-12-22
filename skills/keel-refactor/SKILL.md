---
name: keel-refactor
description: >-
  Use when the owner types /keel-refactor, or asks to restructure code without changing behavior: split a huge file, untangle a module, remove duplication, replace a workaround with a real fix, delete an old API. Pins behavior with tests first, moves in small commits that keep the tests green, migrates every caller and deletes the old path in the same change, and asks the owner before keeping a result that is not easier to read.
---

# keel-refactor

Read `../keel/core.md`, then `../keel/code.md`.

Behavior does not change. A bug or behavior change found on the way is a separate task. List it under Open and do not fix it here.

## 1. Map

What the code does, every caller (`codegraph callers` when there is an index, then grep the whole repo, including scripts, configs and tests), and which tests cover it. For a large file, list its jobs: the groups of functions that change together and share state. `<keel>/scripts/cochange.py <file>` lists the files that change with it, which often share a rule nobody wrote down.

## 2. Pin the behavior

Where tests are thin (a public function of the target that no test calls, or the coverage report when the repo has one), first add characterization tests. They call the public surface with real inputs and assert today's outputs, bugs included. See each one fail once on a planted bug. Commit them before any move. They pass before and after the refactor.

## 3. Target shape

Write the target shape in `.keel/<slug>/notes.md`: each new module, its one job, and what moves there (code.md, Shape before logic).

Size it (core.md). Medium or risky: send the owner a short brief (`../keel/brief.md`) and wait for their go. It holds In my words, the target as a file tree with expected line counts, and Done means: the full test suite and the characterization tests pass unchanged, and every caller uses the new path.

## 4. Move in small steps

- One kind of change per commit (move, rename, extract, inline), tests green after each.
- Move code without rewriting its logic.
- For many callers, write a codemod or script instead of editing by hand, and keep it in `.keel/<slug>/` so it can be rerun.

## 5. Finish the migration

Migrate every caller and delete the old path in the same change. No re-exports, aliases or "kept for compatibility" shims, unless the old API is public outside the repo. Then deprecate it the way the repo does.

## 6. Prove nothing changed

- The full test suite and the characterization tests pass.
- When it is cheap, a differential check: run the base commit and the new code on the same inputs and compare outputs.
- `python3 <keel>/scripts/size_check.py --base <base>` shows the new files under the limit.
- Run keel-review with the intent "behavior unchanged".

## 7. The reader test

Give a fresh agent the new tree and three "where does X live" questions about jobs the code does. If file and folder names do not answer them, the shape is not done. Rename or regroup. If the result is still not easier to read than the start, list it under Open and ask the owner whether to keep it.

Handoff (`../keel/handoff.md`): the shape before and after as two trees with line counts, the proof, and the behavior changes listed under Open.
