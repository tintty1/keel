---
name: keel-review
description: Use when the owner types /keel-review, when a keel build or fix is ready for review, or when the owner asks to review a change or a teammate's PR. A fresh agent that shares none of the builder's context tries to break the change, findings count only with a command that shows them, accepted ones are fixed in rounds that end on their own, and a teammate's PR gets a read-only review with comments drafted, not posted.
---

# keel-review

Read `../keel/core.md`, then `../keel/code.md`.

Scope: what the owner names, else the current branch from its merge base with the main branch, plus uncommitted work.

## Round 1: the whole change

In a keel build or fix, commit before each round so the next round can diff from this round's head (the `head` in the answer's header line). In a review the owner asked for, never commit their work. The copy includes it, and round 2 names the files and lines each fix changed instead of a diff.

1. **Intent.** Take it from `.keel/<slug>/brief.md` if there is one, else from the owner's words, the commits and the PR body. Three lines, plus the done-means examples.
2. **Prompt.** Write `.keel/<slug>/review/r1-prompt.md`: the intent, the done-means, the base and head commits, and the command that shows the diff (`git diff <base>...HEAD`).
3. **Run it in a fresh context:**

   ```
   python3 <keel>/scripts/second_opinion.py --role reviewer \
     --prompt .keel/<slug>/review/r1-prompt.md --out .keel/<slug>/review/r1.md
   ```

   It can take many minutes. Run it in the background when the harness can, else set `--timeout` below your shell's time limit. A shell that killed the command is not a reviewer failure.

   The script prepends `roles/reviewer.md` and runs Claude Code at high effort in a throwaway clone that includes uncommitted and untracked files, so the reviewer starts with none of your context. The answer's header line names the CLI, model, effort and exit code. When the CLI fails (login, quota, timeout), the answer holds the end of its log: fix the cause and rerun, or follow core.md, Delegate. For risky work, also run a second reviewer with `--effort max` and a prompt aimed at the risk the brief names. Use another vendor's CLI (`--cli codex`) only when the owner asks.
4. **Triage** every finding yourself by rerunning its `Run:` command. Accept it when the output shows a failure that breaks the intent. A failure the base branch already has is a follow-up, not a fix, unless the change copies it or newly reaches it: run the command on the base to tell. Reject it with the output that disproves it, and for a high, paste both outputs in the handoff. A finding without a run is a question to answer or drop. An answer whose Could not run section covers the change is not a review. Fix the setup (dependencies, a test command in the prompt) and rerun. Rerun the Safe because command too: the fact and how far its proof got go in the handoff.
5. **Fix** accepted findings, each with its run flipping to pass. Give fixes beyond a few lines to a builder, and the reader issues you agree with to a cleaner.

## Round 2: only the fixes

Hold it only when round 1 accepted a high or a medium. The prompt carries the round 1 findings, your verdict on each, and `git diff <round 1 head>...HEAD`, and tells the reviewer to check the fixes and raise only new highs.

## Stop

- Stop after round 1 when nothing at or above medium was accepted, else after round 2.
- Lows become follow-ups in the handoff, never another round.
- One exception: a high fixed in round 2 gets a third round that checks only that fix. If it still fails, stop and list it under Open.
- When the same area draws accepted findings in two rounds, stop patching. Question the design there and log the answer.

Record each round in the handoff's Review section: the CLI, model and effort, and what was found, fixed, rejected and deferred.

## A teammate's PR

Read-only. Make a separate worktree (`git worktree add ../review-<pr>`) and check the PR out inside it (`gh pr checkout <pr>` or the forge's equivalent). Run the same reviewer and triage. Report instead of fixing:

- a verdict: merge, merge after fixes, or rethink,
- the one fact it is safe because of, and how far its proof got,
- must-fix findings, each with its run, and none the base branch already has unless the PR copies it or newly reaches it,
- up to three questions and up to three nits,
- what you checked that held.

Draft comments in `.keel/review-<pr>/comments.md`. Post nothing until the owner says so.
