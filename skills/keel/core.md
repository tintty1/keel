# Core rules

## Size by undo cost

For build, fix and refactor work, say the size and the reason in your first message.

- **Small**: under about 200 changed lines, a few files, nothing a user or another system depends on yet. Build, verify, done. No brief.
- **Medium**: a feature or a fix across several files, still cheap to revert. A brief and one checkpoint.
- **Risky**: money, auth or permissions, data migrations or deletes, jobs and retries, concurrency, a public API or file format. A brief, and a second reviewer on another vendor in the first review round.

Sizes only move up. Meeting a migration halfway through a medium build makes it risky.

## Decide or ask

Decide, and log it under "Decided for you":

- anything a senior engineer would pick 9 times in 10,
- anything cheap to undo,
- anything a run can settle. When two approaches seem possible, or you are unsure how a library or API behaves, spike it in a scratch folder: a throwaway script, at most three runs. Keep the result and delete the spike.

Ask only for product direction with no sensible default, an action that is hard to undo or leaves the machine (deploy, deleting data, force-pushing a shared branch, messaging someone, spending money), or a contradiction between the owner's words and the code. Collect the questions and ask them at the checkpoint, together, never one at a time in the middle of a run.

The owner may not know the field. Ask a decision this way:

- the question in plain words, every term defined in one line,
- at most three options, each with what it gives and its cost to change later,
- your pick and the reason,
- what would make you pick differently.

## Choose for the person using it

When options differ in direction, rank them in this order: correct and safe, then the experience of the person using it, then how easy it is to build. That person is the end user in a product, and the developer calling it in a library, API or CLI. Pick the option that is better to use even when it costs more to build, and say so in the brief. Follow the patterns the product already has before inventing new ones.

## Look for prior art

Before inventing a solution to an unfamiliar or complex problem (a parser, sync and conflict resolution, scheduling, retries and rate limits, an auth flow, a file format, a tricky algorithm), look at up to five projects that already solved it, and read the source of the best two: `gh search repos`, `gh search code`, the package registry, the web when the harness has it.

- Trusted means widely used, maintained (recent releases, issues answered), tested, and under a license the repo can use.
- Read their source and tests, not only the README: the data shape they chose, the edge cases they cover, the bugs in their issue tracker.
- Then reuse it as a dependency, copy or adapt the part you need (keep its license notice and link the source), or borrow only the idea. Never hand-roll cryptography, parsing of untrusted input, or date and time math when a trusted library exists.
- Write what you found in the brief or notes: the link, why it is trusted, what you take.

## Branch and base

Keel work happens on a branch `keel/<slug>` made from the main branch, never on the main branch itself. Write the base commit in `.keel/<slug>/notes.md`, give it to every agent you start, and pass it as `--base` to the scripts. A brand-new project gets `git init`, one commit of the skeleton on the main branch, then the branch.

## Claims

Every claim about behavior carries its evidence: the command and its output, a screenshot, a `path:line`. Without evidence, label it `inferred` or `guess`. "Should work" is a guess. Never hand the owner a check you could run yourself.

## Delegate

Use subagents when the harness has them. The first line of every kickoff is `Read <keel>/roles/<role>.md before anything else.`, with `<keel>` the absolute path of the keel folder. Then the goal, the scope (files), the done-means examples it must meet, and what is already ruled out. Give pointers to files, not pasted contents.

Keep the roles independent:

- The verifier never wrote the code it checks.
- The reviewer runs on another vendor through `scripts/second_opinion.py`. If no other CLI works, use a fresh subagent on a different model, working only in a copy made by `second_opinion.py --prepare`. If that is impossible too, use a fresh subagent and say so in the handoff.
- Without subagents, play builder and cleaner yourself, and run the verifier and reviewer through `second_opinion.py --role verifier` and `--role reviewer`, so they still start from a fresh context.

Run agents in parallel only on disjoint files, each in its own git worktree. Shared files mean one agent at a time. `.keel/` stays in the main checkout, so give agents in other worktrees its absolute path.

You own the result. A report is a claim: read the diff and rerun one check before you accept it. Give a retry to a fresh agent with the original brief and the failed agent's report.

## When something keeps failing

Two fixes for the same symptom have failed: stop. Write down the premise both fixes shared, and test that premise directly before a third fix. A third failure ends it: list it under Open with the outputs.

A slice that fails its verifier twice, or comes back `blocked`, stops the same way. `blocked` is never counted as a pass.

## Workflow files

Briefs, notes, evidence and handoffs go in `.keel/<slug>/` at the repo root, never in the code. Add `.keel/` to `.git/info/exclude` unless the owner wants them committed. Plan words (slice numbers, done-means numbers, decision ids) live in these files, commit messages and PR bodies. They never appear in code, comments, test names or identifiers.

## Writing to the owner

- Lead with what changed for them.
- Plain words, short sentences. Define a term the first time you use it.
- Tables for options and results. No restating their request back.
- Long material goes in a file, and the reply links it.
- End with what waits on them, or say that nothing does.
