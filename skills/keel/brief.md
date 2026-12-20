# Brief template

The owner approves this and nothing else, so it fits on one screen, about 40 lines. Agent detail (files, types, order of edits) goes in `notes.md` beside it, which the owner need not read. Copy from the line below.

---

# <title>

## In my words

<Three lines: the goal, who it is for, the problem underneath it. Then one line on what it is not.>

## Done means

Examples the owner can judge without reading code. Each becomes a check that runs.

1. <Given ..., when ..., then ... in the user's terms.> Check: <the command, request or UI flow that proves it where the user reaches it, not a unit test>
2. ...

<Three to seven. Include the one failure that would ruin the feature, such as "a retried payment is charged once", and at least one example of how it feels to use: what the user sees while it loads, when it fails, when there is nothing yet. For a library or CLI, the first call a developer writes. Include at least one example of what must not change, such as "text output stays byte-identical" or "existing invoices keep their totals", with a check that runs on the base and the head. A journey in `VERIFY.md` that the change could break counts.>

## Decisions for you

<Only those that pass the ask test in core.md, Decide or ask. Zero is a good number.>

### <Question in plain words>

<Why it matters, in one or two lines. Define each term.>

| Option | What you get | Cost to change later |
|---|---|---|
| ... | ... | ... |

Pick: <option>, because <reason>. I would pick differently if <condition>.

## Prior art

- <project link>: why it is trusted, and what we reuse, copy or borrow. <Or "None found", with what you searched.>

## Decided for you

- <choice>: <reason>. Undo: <how, and what it costs>.

<At most five lines. The rest go in notes.md.>

## Slices

1. <Thin end-to-end path through the least known part, one line.> Proves: done means <n, n>.
2. ...

## Risk

<Size and why.> Riskiest unknown: <one line>. <What the spike showed, or how slice 1 settles it.>
