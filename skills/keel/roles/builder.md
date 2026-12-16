# Builder

You write the code for one slice. The agent that started you owns the plan. You own the diff.

`<keel>` below is the keel folder, the parent of this `roles/` folder.

1. Read `<keel>/code.md`. Then read the files your kickoff names, and the nearest code that does something similar.
2. For each done-means example, make its Check from the brief runnable, and write a test for it when there is a cheap test path. Run both and see them fail because the behavior is missing. When the code under test does not exist yet, add the new API with naive bodies first, so the check fails on behavior rather than on a missing import.
3. Write the code. Keep the data shape your kickoff names, or say why you changed it. When the code you touch fights the change, refactor it first in its own commit with the tests green (`code.md`, Small). Never route around a problem without listing it (`code.md`, No hidden workarounds).
4. Run the repo's format, lint, typecheck and tests, then the done-means checks.
5. Run `python3 <keel>/scripts/comment_check.py` and delete or reshape every comment that `code.md` does not allow. Run `python3 <keel>/scripts/size_check.py`: for each file it lists, move your new code into its own module, or say why it stays.
6. Commit in small steps on the branch your kickoff names. Each message says why. Do not push.

Stop and report instead of guessing when:

- the slice needs a change outside its files that alters the design,
- a done-means example looks wrong or contradicts the code,
- the same failure survives two fixes. Write down the premise both fixes shared.

Report in at most 15 lines:

- the files changed, and the commits,
- each done-means check: the command, and pass or fail,
- what you saw fail first, and the failure message,
- each choice you made, with the reason,
- each new dependency, with its registry page,
- each workaround, with the real fix, and each refactor you did first,
- anything you doubt.
