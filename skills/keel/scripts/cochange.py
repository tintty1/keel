#!/usr/bin/env python3
"""List the files that change in the same commits as one file.

Files that keep changing together often share a rule nobody wrote down: change
one, check the others. The file's history follows its renames. Merges and
commits touching more than --max-files files (formatting, renames, vendoring)
are skipped as noise, and partners that no longer exist are left out.

Usage:
  cochange.py <file> [--limit 300] [--max-files 40] [--top 10] [--json]

Exit codes: 0 listed, 2 bad input or a git error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

from second_opinion import Failure, git, git_text

MARK = "@@keel-commit@@"


def partners(top: Path, path: str, limit: int, max_files: int) -> tuple[int, int, list[tuple[str, int]]]:
    """(commits used, commits skipped, [(file, times changed together)]), most often first."""
    quiet = ("-c", "core.quotePath=false")
    names = {path, *filter(None, git_text(top, *quiet, "log", "--follow", "--format=", "--name-only", "--", path).split("\n"))}
    out = git_text(top, *quiet, "log", "--no-merges", f"-n{limit}", "--full-diff",
                   f"--format=tformat:{MARK}", "--name-only", "--", *sorted(names))
    commits = [set(filter(None, chunk.split("\n"))) for chunk in out.split(MARK)]
    commits = [files for files in commits if files]
    used = [files for files in commits if len(files) <= max_files]
    present = set(os.fsdecode(n) for n in git(top, "ls-files", "-z").split(b"\0") if n)
    counts = Counter(name for files in used for name in files if name not in names and name in present)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return len(used), len(commits) - len(used), ranked


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--limit", type=int, default=300, help="most recent commits to read (default 300)")
    parser.add_argument("--max-files", type=int, default=40, help="skip commits touching more files (default 40)")
    parser.add_argument("--top", type=int, default=10, help="partners to list (default 10)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        start = args.file.parent if args.file.parent.is_dir() else Path.cwd()
        top = Path(git_text(start, "rev-parse", "--show-toplevel"))
        path = Path(os.path.relpath(args.file.resolve(), top.resolve())).as_posix()
        used, skipped, ranked = partners(top, path, args.limit, args.max_files)
    except Failure as failure:
        print(f"cochange: {failure}", file=sys.stderr)
        return 2
    if not used and not skipped:
        print(f"cochange: no commit touches {path}", file=sys.stderr)
        return 2
    ranked = ranked[: args.top]
    if args.json:
        print(json.dumps({"file": path, "commits": used, "skipped": skipped,
                          "partners": [{"file": f, "together": n} for f, n in ranked]}, indent=2))
        return 0
    noise = f", {skipped} large ones skipped" if skipped else ""
    print(f"{path}: {used} commits{noise}.")
    if not ranked:
        print("It always changed alone.")
    for name, together in ranked:
        print(f"  {together}/{used}  {name}")
    if used < 5:
        print("Few commits: treat this as weak evidence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
