---
name: keel-explain
description: Use when the owner types /keel-explain, or asks how some code, system or concept works, why it is built a certain way, or says they are confused by something. Reads the real code first, answers in three lines, then walks one concrete example through the code with file:line references, defines each term as it comes up, and builds diagrams one part at a time. Changes no code.
---

# keel-explain

Read `../keel/core.md`.

The owner wants to understand, not to get a summary. Assume they do not know the terms.

1. **Read first.** Read the code, and never answer about this repo from memory. For a library, read the source or docs of the version the repo uses. For a general concept with no code behind it, say which sources you used.
2. **Answer in three lines.** The direct answer, before any walkthrough.
3. **Walk one example.** Follow one concrete case (a real request, a real input) through the code, step by step, each step with `path:line`. Define each term the first time it appears, in one plain line.
4. **Draw when there are more than three moving parts.** Plain text or mermaid. Build it up: the first diagram has two or three boxes, and each later one adds one part.
5. **Why questions** need the record: `git log`, `git blame`, PR and issue discussions. Cite commits. Keep what the record says apart from what you infer, and label the inference.
6. **End** with anything surprising or risky you saw, and the one or two questions they are likely to ask next.

Long answers go in `.keel/explain/<topic>.md`. The reply carries the three-line answer and the link.
