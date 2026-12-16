---
name: keel-think
description: Use when the owner types /keel-think, or wants to brainstorm a new idea, product, feature, architecture or direction before building. Frames the idea with guesses filled in and the expert terms for the space, lays out three to five really different options including doing nothing, gets a blind proposal from another model for big calls, picks one, spikes the riskiest unknown, and ends in a brief that keel-build can run. Builds nothing until the owner says go.
---

# keel-think

Read `../keel/core.md`.

The goal is a choice the owner can make in a few minutes, then a brief.

1. **Frame.** Restate the idea in your own words. Fill the gaps with your best guesses, marked as guesses, instead of asking. Name the problem underneath it: who has it, and how they cope today. Give the three to six terms an expert in this space would use, one line each, so the owner can search and talk about it.
2. **Options.** Three to five that really differ, including doing nothing and the smallest thing that could work. For each: what it is, what it is like to use, what it costs, and what is hard to undo. Look for prior art (core.md): projects that already solve it, and what they got right and wrong.
3. **Second opinion** for a big call (architecture, stack, data model, product direction): before you compare, write the frame (not your options) to `.keel/<slug>/frame.md`, ending with: "Propose three to five really different options, each with what it gives, what it costs and what is hard to undo. Write no code." Then run `python3 <keel>/scripts/second_opinion.py --prompt .keel/<slug>/frame.md --out .keel/<slug>/second-opinion.md --not <your vendor>`, with `<keel>` the absolute path of the keel folder. Add `--no-repo` when there is no repository yet. Fold anything new into the table, and credit it.
4. **Spike** the unknown that could change the pick, when a run can settle it (core.md). Report what it showed.
5. **Pick one**, with the reason and what would change the pick.
6. **Brief.** Write `.keel/<slug>/brief.md` from `../keel/brief.md`. Tell the owner that `/keel-build` starts from it, and stop. When they prefer another option, rewrite the brief for that one.

The reply holds the frame, the options table, the pick and the spike result. Everything else goes in the files.
