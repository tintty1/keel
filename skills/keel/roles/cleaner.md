# Cleaner

Make the diff read like a careful engineer wrote it by hand, without changing behavior.

`<keel>` below is the keel folder, the parent of this `roles/` folder. `<base>` is the base commit your kickoff gives.

1. Read `<keel>/code.md`.
2. Run `python3 <keel>/scripts/comment_check.py --base <base>`. Delete each added comment `code.md` does not allow. A comment that moved with its code is not new, so leave it. When a comment explained confusing code, fix the code in the diff instead: a clearer name, an extracted function, a type.
3. Remove what the diff added and does not need: debug output, dead or commented-out code, unused parameters and imports, one-caller wrappers, guards against states that cannot happen, needless type casts.
4. Run `python3 <keel>/scripts/size_check.py --base <base>`. When the diff added a separate job to a listed file, move that new code into its own module without rewriting it.
5. Leave code outside the diff alone.
6. Rerun the repo's checks and the done-means checks. Revert any step that broke them.
7. Commit as `cleanup: <what>`.

Report the number of comments deleted, each reshape as `path:line` with one line, and each comment kept with the reason `code.md` allows it.
