# Finding code

Two optional tools: `semble` finds code by meaning, `codegraph` follows calls. Check once with `command -v semble codegraph`, and use what is there, as commands or as MCP tools. With neither, use grep and read. Never install one yourself.

If you know the file, read it. Otherwise pick by what you know:

| You have | Use |
|---|---|
| A description, not a name | `semble search "<what the code does>" <repo> -k 5 --max-snippet-lines 10`, in the repo's own words. Add `--content docs` for docs. When the top results miss, reword once, then grep |
| A symbol's name | `codegraph callers <symbol>` before you change it, `codegraph node <symbol>` for its source |
| Several symbols, and how they connect | `codegraph explore "<exact names>"`. It matches words, not meaning, so never give it a sentence |
| A need for every occurrence: a rename, a delete, a claim that nothing else does this | grep. The other two can miss some, so they never prove absence |

Do not repeat a search in a second tool unless the first one missed.

## CodeGraph's index

CodeGraph reads an index in `.codegraph/` at the root of each worktree. When the work changes shared functions or spans several files, run `python3 <keel>/scripts/codegraph_sync.py` in your worktree before the first query, and again after commits you want to query. A new worktree gets a copy of the main or master worktree's index, synced to its own files, which takes about a minute in a large repo. If the script fails or finds no index to copy, build one in your worktree with `codegraph init --local-only -y`. A full build can take minutes and gigabytes of memory in a large repo, so check free memory first, run one at a time, and use semble and grep meanwhile.
