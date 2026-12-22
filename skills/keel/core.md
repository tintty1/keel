# Core rules

`<keel>` is the absolute path of the keel folder, which holds this file.

## Size by undo cost

State the size of build, fix and refactor work, and why, in your first message. Sizes only move up.

- **Small**: under about 200 changed lines, a few files, nothing a user or another system depends on yet. Build, verify, done. No brief.
- **Medium**: a feature or fix across several files, still cheap to revert. A brief and one checkpoint.
- **Risky**: money, auth or permissions, data migrations or deletes, jobs and retries, concurrency, a public API or file format. A brief, and a second fresh reviewer in review round 1, at max effort and aimed at the risk the brief names. Meeting one of these halfway through medium work makes it risky.

## Decide or ask

Decide, and log under "Decided for you", what a senior engineer would pick 9 times in 10, what is cheap to undo, and what a run can settle.

When you are unsure (which of two approaches, how a library or API behaves, what some code is for), name the decision the answer serves. If no answer would change it, pick and move on. Otherwise spike it in a scratch folder: a throwaway script, or `scripts/knockout.py` to see what depends on some lines. Write what you expect before each run. A surprise means your model is wrong: reread before the next run. At most three runs. Still unsure: take the option cheapest to undo and log it as a `guess`, under Open when it is costly if wrong. Keep the result, delete the spike.

Ask only about product direction with no sensible default, an action that is hard to undo or leaves the machine (deploy, deleting data, force-pushing a shared branch, messaging someone, spending money), or a contradiction between the owner's words and the code. Ask all questions together at the checkpoint, never one at a time mid-run.

The owner may not know the field. Ask each decision in plain words, every term defined in one line. Give at most three options, each with what it gives and its cost to change later, then your pick, why, and what would change it.

## Choose for the person using it

When options differ in direction, rank correct and safe first, then the experience of the person using it (the end user of a product, the developer calling a library, API or CLI), then ease of building. Pick the better experience even when it costs more to build, and say so in the brief. Follow the product's existing patterns before inventing new ones.

## Find code

Before searching a codebase, read `search.md`: when to use semble, CodeGraph or grep, and how to get a CodeGraph index cheaply.

## Look for prior art

Before inventing a solution to an unfamiliar or complex problem (a parser, sync and conflict resolution, scheduling, retries and rate limits, an auth flow, a file format, a tricky algorithm), find up to five trusted projects that solved it with `gh search repos`, `gh search code`, the package registry or the web. Trusted means widely used, maintained (recent releases, issues answered), tested, and under a license the repo can use.

- Read the source and tests of the best two, not just the README: their data shape, their edge cases, the bugs in their issue tracker.
- Reuse it as a dependency, copy or adapt the part you need (keep its license notice, link the source), or borrow only the idea.
- Never hand-roll cryptography, parsing of untrusted input, or date and time math when a trusted library exists.
- Record the link, why it is trusted and what you take in the brief or notes.

## Branch and base

Work on a branch `keel/<slug>` made from the main branch, never on the main branch. Write the base commit in `.keel/<slug>/notes.md`, give it to every agent, and pass it to the scripts as `--base`. A brand-new project first gets `git init` and one skeleton commit on the main branch.

## Claims

Every claim about behavior carries evidence: a command and its output, a screenshot, a `path:line`. Otherwise label it `inferred` or `guess`. "Should work" is a guess. Never hand the owner a check you could run yourself.

## Delegate

Use subagents when the harness has them. The first line of every kickoff is `Read <keel>/roles/<role>.md before anything else.` Then give the goal, the scope (files), the done-means examples to meet and what is ruled out, as file pointers, not pasted contents.

State the bar: the proof that is enough for this task. Workers add no checks, tests or layers above it. With no bar stated, the bar is: no worse than the base, and the done-means checks pass.

Keep the roles independent:

- The verifier never wrote the code it checks.
- The reviewer is a fresh agent that shares none of your context: `scripts/second_opinion.py` runs Claude Code at high effort in a throwaway copy. If that cannot run, use a fresh subagent on the same or a stronger model, at high effort where the harness lets you set it, working only in a copy made by `second_opinion.py --prepare`. If that is impossible too, use a fresh subagent and say so in the handoff. Another vendor's CLI (`--cli codex`, `gemini` or `opencode`) runs only when the owner asks for it.
- Without subagents, play builder and cleaner yourself, and run the verifier and reviewer through `second_opinion.py --role verifier` and `--role reviewer` so they start from a fresh context. Commit any `VERIFY.md` the verifier's report carries.

Run agents in parallel only on disjoint files, each in its own git worktree. `.keel/` stays in the main checkout, so give them its absolute path.

You own the result. A report is a claim. Read the diff and rerun one check before accepting it. Retry with a fresh agent, giving it the original brief and the failed agent's report.

## When something keeps failing

After two failed fixes for the same symptom, stop. Write down the premise both shared and test it directly before a third fix. If the third fails, stop and list it under Open with the outputs.

A slice that fails its verifier twice, or comes back `blocked`, stops the same way. `blocked` never counts as a pass.

## The second time

When the same kind of mistake is caught a second time (the owner says so, a finding breaks a rule already in the repo's AGENTS.md or CLAUDE.md, or a finding returns in a later round), fix the kind at the highest level that works: remove the wrong way or hide it so the wrong import fails, then a type, then a lint whose error names the right way, then a test. A written rule comes last, for judgment calls, since nothing fails when an agent skips it. Show the new check failing on the past mistake, and add it to the rule table in AGENTS.md or CLAUDE.md, starting one if needed. A small fix gets its own commit. A larger one goes under Open.

## Workflow files

Briefs, notes, evidence and handoffs go in `.keel/<slug>/` at the repo root, never in the code. Add `.keel/` to `.git/info/exclude` unless the owner wants them committed. Plan words (slice and done-means numbers, decision ids) stay in these files, commit messages and PR bodies, never in code, comments, test names or identifiers. `VERIFY.md` is the one workflow file committed to the repo, and it holds no plan words.

## Writing to the owner

Lead with what changed for them. Use plain words and short sentences, and define each term on first use. Put options and results in tables. Do not restate their request. Put long material in a file and link it. End with what waits on them, or say nothing does.
