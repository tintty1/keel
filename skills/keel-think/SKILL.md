---
name: keel-think
description: Use when the owner types /keel-think, or wants to brainstorm an idea, product, feature, architecture or direction before building. Frames it, lays out three to five really different options including doing nothing, gets a blind proposal from a fresh agent for big calls, spikes the riskiest unknown, picks one and writes a brief for keel-build, building nothing until the owner says go.
---

# keel-think

Read `../keel/core.md`.

The goal is a choice the owner can make in a few minutes, then a brief.

1. **Frame.** Restate the idea in your own words, filling gaps with best guesses marked as guesses instead of asking. Name the problem underneath: who has it, and how they cope today. Give the three to six terms an expert in the space would use, one line each, so the owner can search and talk about it.
2. **Options.** Three to five that really differ, including doing nothing and the smallest thing that could work. For each: what it is, what it is like to use, what it costs, what is hard to undo. Look for prior art (core.md): projects that already solve it, and what they got right and wrong.
3. **Second opinion** for a big call (architecture, stack, data model, product direction). Before you compare, write the frame (not your options) to `.keel/<slug>/frame.md`, ending with: "Propose three to five really different options, each with what it gives, what it costs and what is hard to undo. Write no code." Run `python3 <keel>/scripts/second_opinion.py --prompt .keel/<slug>/frame.md --out .keel/<slug>/second-opinion.md`, adding `--no-repo` when there is no repository yet. It starts a fresh agent that has not seen your options. Fold anything new into the table, and credit it.
4. **Spike** the unknown that could change the pick, when a run can settle it (core.md, Decide or ask). Report what it showed.
5. **Pick one**, with the reason and what would change the pick.
6. **Brief.** Write `.keel/<slug>/brief.md` from `../keel/brief.md`, tell the owner `/keel-build` starts from it, and stop. If they prefer another option, rewrite the brief for it.

The reply holds the frame, the options table, the pick and the spike result. Everything else goes in the files.
