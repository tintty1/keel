---
name: keel-review
description: Use when the owner types /keel-review, when a keel build or fix is ready for review, or when the owner asks to review a change or a teammate's PR. A reviewer on another vendor's model tries to break the change, and a finding counts only with a command that shows it. Accepted findings are fixed, round two checks only the fixes, and the rounds end on their own. A teammate's PR is reviewed read-only, with comments drafted and nothing posted.
---

# keel-review

Read `../keel/core.md`, then `../keel/code.md`.

Scope: what the owner names. Otherwise the current branch from its merge base with the main branch, plus uncommitted work.

## Round 1: the whole change

Commit the work before each round. The next round diffs from this round's head, the `head` in the answer's header line.

1. **Intent.** Take it from `.keel/<slug>/brief.md` when there is one, else from the owner's words, the commits and the PR body. Three lines, plus the done-means examples.
2. **Prompt.** Write `.keel/<slug>/review/r1-prompt.md`: the intent, the done-means, the base and head commits, and the command that shows the diff (`git diff <base>...HEAD`).
3. **Run it on another vendor:**

   ```
   python3 <keel>/scripts/second_opinion.py --role reviewer \
     --prompt .keel/<slug>/review/r1-prompt.md --out .keel/<slug>/review/r1.md \
     --not <your vendor: claude, codex, gemini or opencode>
   ```

   The script prepends `roles/reviewer.md` and runs the reviewer in a throwaway clone that includes uncommitted and untracked files. The header line of the answer names the CLI and its exit code. When a CLI fails (login, quota, timeout), the answer holds the end of its log: rerun with that CLI added to `--not`. For risky work, run a second vendor too, or a fresh subagent on a different model when only one other CLI works. With no other CLI working, follow core.md, Delegate.
4. **Triage** every finding yourself. Rerun its `Run:` command. Accept it when the output shows the failure and the failure breaks the intent. Reject it with the output that disproves it. A finding without a run is a question: answer it or drop it.
5. **Fix** accepted findings, each with its run flipping to pass. Anything beyond a few lines goes to a builder. Hand the reader issues you agree with to a cleaner.

## Round 2: only the fixes

Hold it only when round 1 accepted a high or a medium. The prompt carries the round 1 findings, your verdict on each, and `git diff <round 1 head>...HEAD`. It tells the reviewer to check the fixes and raise only new highs.

## Stop

- Stop after round 2, or after round 1 when nothing at or above medium was accepted.
- Lows become follow-ups in the handoff, never another round.
- A third round only checks a high that was fixed in round 2. If that fix still fails, stop and list it under Open.
- When the same area draws accepted findings in two rounds, stop patching. Question the design there and log the answer.

Record each round in the handoff's Review section: the vendor and model, and what was found, fixed, rejected and deferred.

## A teammate's PR

Read-only. Fetch it with the forge's CLI (`gh pr checkout` or similar) into a separate worktree. Run the same reviewer, then triage. Report instead of fixing:

- a verdict: merge, merge after fixes, or rethink,
- must-fix findings, each with its run,
- up to three questions and up to three nits,
- what you checked that held.

Draft comments in `.keel/review-<pr>/comments.md`. Post nothing until the owner says so.
