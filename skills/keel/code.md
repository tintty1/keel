# The bar for code

Code reads like a careful engineer wrote it, in fewer lines than you first thought of.

## Shape before logic

- Name the data first: the types, the state, and who owns each piece. One owner per piece of state, one way to do each task.
- When two shapes are possible, sketch both as signatures and keep the one where callers need to know least.
- Repeated branching on the same condition is a missing type, table or state machine.

## Small, and shaped right

- Small means the least code to read afterwards, not the fewest changed lines. Fit the change as if the design had planned for it.
- Delete before you add. No option, flag, layer or wrapper the task does not need today.
- Make the change easy, then make the easy change. When the code you touch fights the change (a function doing three jobs, copied logic, a file of unrelated things), refactor just that code first, in its own commit, behavior unchanged and tests green.
- A file near 1000 lines, or one doing unrelated jobs, gets no new job. Put the new code in its own module, or split the file first when that is cheap. The same goes for a function past about 100 lines. `scripts/size_check.py` lists the files a change grew past 1000 lines, or by 200 lines or more.
- No new dependency when the language, the repo or an existing dependency does the job. Before adding one, check that its registry has that exact name and that it is the widely used package (repository, maintainer, downloads). Agents invent plausible names.

## Fit the repo

- Copy the nearest good example: its structure, naming, error handling and test style.
- Validate input where it enters the system, then trust internal types.

## Dependencies at boundaries

- Invert I/O, the database, the network, external services and their SDKs, the clock, randomness, the filesystem and environment variables. Business logic receives them as a parameter, a constructor argument or a small interface it owns, and never imports or constructs them.
- Wire them the repo's way (DI container, ports and adapters, passed functions), never a new way.
- Keep it idiomatic: a small consumer-side interface in Go, a function or narrow type in TypeScript, a `Protocol` in Python. No class hierarchy just to inject a dependency.
- No interface for in-process code with one implementation, unless a test needs the seam or a second implementation exists.
- Tests swap these boundaries for fakes and exercise the real logic.

## No hidden workarounds

A workaround routes around a problem instead of fixing it: a special case for one caller, a flag keeping old and new behavior side by side, a copied function with one line changed, a catch that carries on, a sleep or retry around a race, a cast or ignore that silences a type error, a test edited to match the bug.

Fix the cause instead, even when that takes a refactor. When the cause is outside the repo (a vendor bug) or too big for this change, keep the workaround small, name it after what it works around, link the source, and list it with the real fix under Debt in the handoff. An unlisted workaround is a bug.

## Comments

Default to none. Names and types carry the meaning. If your code needs a comment to be understood, rename or reshape it instead.

Allowed:

- a why the code cannot express (a vendor quirk, a protocol rule, a constraint), linked to a stable source (an RFC, vendor docs, an upstream issue),
- doc comments on a public API, where the repo's style has them,
- license headers and tool directives (`// eslint-disable-next-line <rule>`, `# noqa`), each with its reason.

Never:

- narration of what the next lines do,
- history: "now uses", "changed from", "no longer", "added to fix",
- references to the brief, plan, spec, design doc, ticket, slice, step, phase, done-means number, decision id or review round. When the document changes, nothing tells the reader the comment is now wrong. Put them in the commit message or PR, which stay tied to the moment they describe. When code follows a spec rule, state the rule itself in the code or a test name.

## Tests

- Assert what a caller or user can observe, through the public surface.
- See each new test fail for the right reason: missing behavior, not a typo or a missing import.
- Name each test after the behavior it guards.
- No mocks of the thing under test, and no assertions that only repeat the implementation. No test beats a bad test.

## Errors

- No swallowed errors, catch-alls that hide failures, or fallbacks that mask bugs.
- An error a user or caller sees says what went wrong and what to do next.
- Guard only against states that can really happen.

## Before you call it done

- No debug output, dead or commented-out code, or TODO without an owner.
- The repo's format, lint, typecheck and tests pass.
- Every done-means check passes on the real surface.
