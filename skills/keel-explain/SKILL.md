---
name: keel-explain
description: Use when the owner types /keel-explain, asks how some code, system or concept works or why it is built that way, or says they are confused by something. Reads the real code first, answers in three lines, then walks one concrete example through the code with file:line references, defined terms and diagrams that grow one part at a time, and changes no code.
---

# keel-explain

Read `../keel/core.md`.

The owner wants to understand, not a summary. Assume they do not know the terms.

1. **Read the code first.** Never answer about this repo from memory. For a library, read the source or docs of the version the repo uses. For a general concept with no code behind it, name your sources.
2. **Answer in three lines**, before any walkthrough.
3. **Walk one example.** Follow one concrete case (a real request, a real input) through the code, each step with `path:line`. Define each term in one plain line where it first appears.
4. **Draw when there are more than three moving parts**, in plain text or mermaid. The first diagram has two or three boxes, and each later one adds one part.
5. **Why questions** need the record: `git log`, `git blame`, PR and issue discussions. Cite commits. Keep what the record says apart from what you infer, and label the inference.
6. **End** with anything surprising or risky you saw, and the one or two questions they are likely to ask next.

The reply carries the whole answer. Only past about 150 lines does the walkthrough move to `.keel/explain/<topic>.md`, with the three-line answer and the link in the reply.
