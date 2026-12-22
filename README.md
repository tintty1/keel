# keel

A workflow for coding agents that you can trust without reading every line. It works in any harness that reads `SKILL.md` skills: Claude Code, Codex, opencode, Gemini CLI and others. There are no hooks and no harness-specific agent files. Agents are plain role briefs any subagent can read, and the helper scripts are Python with no dependencies.

## The idea

You can't review thousands of generated lines, so keel changes what you review:

| Instead of | You review |
|---|---|
| A long plan full of choices you can't judge | A one-screen **brief**: the goal in the agent's words, 3–7 "done means" examples you can judge without code, one of them what must not change, and only the decisions that need you, each explained in plain words with a recommendation |
| The whole diff | A **handoff**: proof that each example passes on the real app or CLI, the one fact the change is safe because of, proven by a run, the few `path:line` spots where judgment went in, and what was decided for you |
| Review loops that never end | Findings from a fresh agent that shares none of the builder's context, each with a command that reproduces it. Round 2 only checks the fixes, and lows become follow-ups |

The rest:

- **One checkpoint.** You approve the brief, and the agents run to the end. Anything reversible gets decided and logged, never asked mid-run. Medium work skips even that stop when your prompt already says what done means and how to prove it, or when you say not to stop.
- **Proof, not reports.** The agent that verifies never wrote the code. Each check is seen failing once, on the base commit or with the feature off.
- **A recipe for the app.** Each repo gets a committed `VERIFY.md`: how to launch the app, tell it is ready, drive it as a user, capture evidence and clean up. The first verifier that gets the app running writes it, and later ones start in one step. Each feature's own check stays in its brief.
- **Spikes, not questions.** When something can be settled by a run (how a library behaves, which of two approaches works), the agent tries it in up to three runs instead of asking you. It names the decision first, writes down what it expects, and logs a guess it could not settle.
- **Clean code.** No comments that narrate code, tell history, or cite the plan, a spec or a step. A cleaner pass removes them, and `comment_check.py` finds them. Plan ids live in `.keel/`, commits and PRs, never in code.
- **Refactor instead of routing around.** "Small" means the least code to read afterwards, not the fewest changed lines. When the code fights the change, it gets refactored first in its own commit. A workaround is allowed only for a cause outside the repo or too big for the change, and it is listed under Debt in the handoff. A file near 1000 lines gets no new job, and `size_check.py` lists the files a change grew past that.
- **The second time, a check.** A mistake caught twice is fixed where it cannot recur: the wrong way removed, a type, or a lint whose error names the right way, seen failing on the past mistake and listed in the repo's rule table. A written rule is the last resort.
- **Ceremony scales with undo cost.** Small changes skip the brief. Risky ones (money, auth, migrations, concurrency, public APIs) get two reviewers.

## Skills

| Skill | For |
|---|---|
| `/keel-build` | A new project or a feature. Brief, checkpoint, slices built and verified, review and cleanup side by side, handoff |
| `/keel-fix` | A bug, slow path or security hole. Reproduce, rule out hypotheses, fix at the root, show the repro flip. "Diagnose only" stops before the fix |
| `/keel-explain` | How or why something works. A 3-line answer, then one example walked through the code with `file:line`, terms defined, diagrams built up |
| `/keel-think` | Brainstorm an idea. Framing, 3–5 real options including doing nothing, a pick, a spike, and a brief for `/keel-build` |
| `/keel-review` | Review a change and fix it until clean, or review a teammate's PR read-only |
| `/keel-refactor` | Restructure without changing behavior: split a huge file, untangle a module, replace a workaround. Behavior pinned by tests first, small green moves, old path deleted |
| `/keel` | Routes to the right skill, and holds the shared files |

```
skills/keel/
  core.md         sizing, decide-or-ask, delegation, claims, writing to you
  code.md         the bar for code
  search.md       when to use semble, CodeGraph or grep
  brief.md        brief template
  handoff.md      handoff template
  verify.md       template for VERIFY.md, the app's verify recipe
  roles/          builder, verifier, reviewer, cleaner
  scripts/        second_opinion.py, comment_check.py, size_check.py, cochange.py, knockout.py,
                  codegraph_sync.py
```

A build loads its skill, `core.md`, `code.md`, `search.md`, the two templates and keel-review: about 4,900 words. Each agent it starts reads only its role and `code.md`, plus `search.md` for a builder.

## Install

Needs Python 3.10+ and git.

```bash
python3 install.py --dry-run    # preview
python3 install.py              # links into ~/.claude/skills and ~/.agents/skills
python3 install.py --dir ~/.gemini/skills    # any other harness's skills folder
python3 install.py --uninstall
```

It only creates symlinks, and never replaces a file or link it did not make.

## The second opinion

`second_opinion.py` runs the reviewer (or a brainstorm partner) as a fresh agent that shares none of the caller's context: Claude Code (`claude -p`) at high effort, so a Claude subscription is all it needs. It runs in a throwaway clone with no remote, holding your uncommitted and untracked work as one snapshot commit. The reviewer can run, edit, stash or commit anything there without touching your repository. Ignored files such as `.env` are not copied. Each CLI runs with browser opening turned off, so a missing login fails instead of opening a sign-in page. `--no-repo` runs it in an empty folder, for brainstorming before a repo exists. `--prepare` only makes the copy and prints its path, for a subagent reviewer to work in. Otherwise the first line of output is `copy made`, after which your repository is free to change while the reviewer works.

```bash
python3 skills/keel/scripts/second_opinion.py --role reviewer \
  --prompt .keel/x/review/r1-prompt.md --out .keel/x/review/r1.md
```

Pick the model and effort per run with `--model` (`opus`, `fable`, `sonnet` or a full name) and `--effort` (`low`, `medium`, `high`, `xhigh`, `max`), or once in your shell:

```bash
export KEEL_SECOND_OPINION_MODEL=opus      # default: the CLI's own default model
export KEEL_SECOND_OPINION_EFFORT=xhigh    # default: high
```

Risky work gets a second reviewer at `--effort max`. Another vendor's CLI runs only when you ask for it: `--cli codex`, `--cli gemini` or `--cli opencode`. Anything else works as a command that reads the prompt on stdin and prints the answer, set with `--cmd` or `KEEL_SECOND_OPINION_CMD`.

The CLI must be logged in for non-interactive use. A failed run's answer file holds the end of the CLI's log.

## Comments

```bash
python3 skills/keel/scripts/comment_check.py            # against the merge base with main
python3 skills/keel/scripts/comment_check.py --strict   # exit 1 when a comment cites the plan or tells history
```

It lists every comment the change adds (committed, uncommitted and untracked) by kind: cites the plan, tells history, suppresses a check, or other. It is a report for the cleaner, not a gate. In a repo whose own domain is plans or PRs, expect some false positives.

## File size

```bash
python3 skills/keel/scripts/size_check.py                     # files the change grew past 1000 lines, or by 200+ lines
python3 skills/keel/scripts/size_check.py --max-lines 600     # a repo with a stricter norm
```

New files only need to stay under the limit. Like the comment check, it is a report, not a gate.

## Investigating code

Both are optional. An agent reaches for them when it does not know what some code is for.

```bash
python3 skills/keel/scripts/cochange.py src/billing/invoice.py         # files that change in the same commits
python3 skills/keel/scripts/knockout.py src/billing/invoice.py:40-52 -- npm test
python3 skills/keel/scripts/knockout.py app.py:88 --replace "return None" --out .keel/x/k1.txt -- uv run pytest -q
```

The knockout runs the check as is, then with the lines removed, in a copy of the repo with your uncommitted work. When both pass, it runs once more with the whole file broken, to prove the check reads that file at all.

- Exit 0: the result changed. A passing check went red, so something depends on the lines, or a failing repro went green, so the failure depends on them.
- Exit 1: nothing noticed, though the check reads the file. The code is dead or untested.
- Exit 2: bad input, or the check fails with and without the lines.
- Exit 3: no evidence. The check passes even with the file broken: an editable install, a workspace link, an absolute path or `| tail` hid it.

`node_modules` is rebuilt in the copy as links to your packages, so an install or clean in the check cannot touch yours. Virtualenvs are not copied: use `uv run pytest` or a check that installs first. Replace a whole block body with a no-op instead of deleting it, or the syntax error turns every check red. Both scripts need git; knockout needs a POSIX shell.

## Finding code

Agents use [semble](https://github.com/MinishLab/semble) (search by meaning) and CodeGraph (who calls what) when they are installed, and grep when they are not. `search.md` says which to use when. Neither is required.

```bash
python3 skills/keel/scripts/codegraph_sync.py    # run inside a worktree
```

CodeGraph needs an index per worktree. The script copies the one from the worktree on `main` or `master` (else the repo's main worktree) and syncs the files that differ. When it fails or finds no index to copy, the agent can build one with `codegraph init`, which is slower and takes more memory. An index in your main worktree avoids that. Syncs of one repo run one at a time to save memory, and the copy stays out of `git status`.

## Tests

```bash
python3 -m unittest discover -s tests
```

Credits: many ideas come from [pstack](https://github.com/cursor/plugins/tree/main/pstack) by Lauren Tan (MIT). See `NOTICE.md`.
