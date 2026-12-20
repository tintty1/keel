# Handoff template

The owner reads this instead of the whole diff: what works, how it was proven, and the few places worth their eyes. Write it to `.keel/<slug>/handoff.md` and send it in the reply. Copy from the line below.

---

# <title>: handoff

## Result

<Two or three lines: what works now, what does not, and how it feels to use, from the verifier's friction list.>

## Proof

| Done means | Check | Result |
|---|---|---|
| 1. <example> | `<command>` | pass. Output: `.keel/<slug>/evidence/1.txt` |

Seen failing first: <which checks, and how: on the base commit, or with the feature switched off>.

Safe because: <the one fact the change relies on>. Proof: <said, pointed, walked, ran or reproduced>: `<command>`.

## Read these

The places where judgment went in. At most seven.

- `path:line`: <what to look at, and why it matters>

## Skim or skip

- <Mechanical changes: wiring, renames, generated files, fixtures. Globs and line counts.>

## Decided for you

- <choice>: <reason>. Undo: <how>.
- Borrowed: <what> from <link>, <license>. <Only when code was copied or adapted.>

## Debt

- Workarounds added: `path:line`, what it works around, the real fix.
- Files grown past a healthy size (`size_check.py`), and why they were not split.
- Refactors done to make the change easy, one line each.

<"None." when there is nothing. Never leave this section out.>

## Review

<Rounds held, reviewer CLI, model and effort, findings fixed, findings rejected with the evidence, lows left as follow-ups.>

## Open

<What waits on the owner, including problems found outside the task, or "Nothing.">
