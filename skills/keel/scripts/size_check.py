#!/usr/bin/env python3
"""List the files a change grew past a healthy size.

Usage: size_check.py [--base REF] [--max-lines 1000] [--max-growth 200] [--json] [--strict]

Compares the working tree (committed, uncommitted and untracked files) with
--base, which defaults to the merge base of HEAD and the main branch. A file is
flagged when the change grew it and it now has at least --max-lines lines, or
when the change added at least --max-growth lines to a file that already
existed. A new file only needs to stay under --max-lines.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from comment_check import NOTHING_TO_COMPARE, git, is_skipped, resolve, untracked


@dataclass
class Growth:
    path: str
    lines: int
    added: int
    removed: int
    new: bool = False
    reason: str = ""


def count_lines(path: Path) -> int | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.count(b"\n") + (0 if data.endswith(b"\n") or not data else 1)


def changes(repo: Path, base: str) -> list[Growth]:
    numstat = git(repo, "diff", "--numstat", "-z", "-M", "--no-textconv", "--diff-filter=AMR", base, "--")
    found: list[Growth] = []
    fields = numstat.split("\0")
    i = 0
    while i < len(fields) - 1:
        added, removed, path = fields[i].split("\t", 2)
        if path == "":
            path = fields[i + 2]
            i += 3
        else:
            i += 1
        if added != "-":
            found.append(Growth(path, 0, int(added), int(removed)))
    created = set(git(repo, "diff", "--name-only", "-z", "-M", "--no-textconv", "--diff-filter=A", base, "--").split("\0"))
    for growth in found:
        growth.new = growth.path in created
    tracked = {g.path for g in found}
    for path in untracked(repo):
        if path not in tracked:
            found.append(Growth(path, 0, -1, 0, new=True))
    return found


def flag(found: list[Growth], repo: Path, max_lines: int, max_growth: int) -> list[Growth]:
    flagged = []
    for growth in found:
        if is_skipped(growth.path):
            continue
        lines = count_lines(repo / growth.path)
        if lines is None:
            continue
        growth.lines = lines
        if growth.added < 0:
            growth.added = lines
        grew = growth.added - growth.removed
        if grew > 0 and lines >= max_lines:
            growth.reason = f"now {lines} lines"
        elif grew >= max_growth and not growth.new:
            growth.reason = f"grew by {grew} lines"
        if growth.reason:
            flagged.append(growth)
    return sorted(flagged, key=lambda g: -g.lines)


def render(flagged: list[Growth], base: str, how: str, max_lines: int) -> str:
    if not flagged:
        return f"No file grew past {max_lines} lines, against {base[:12]} ({how})."
    out = [f"{len(flagged)} files grew past a healthy size, against {base[:12]} ({how}):"]
    for g in flagged:
        out.append(f"  {g.path}  {g.lines} lines, +{g.added} -{g.removed}: {g.reason}")
    out.append("Put the new code in its own module, or split the file first in a commit that changes no behavior.")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="commit to compare against (default: merge base with main)")
    parser.add_argument("--repo", default=".", help="any folder in the repository (default: current directory)")
    parser.add_argument("--max-lines", type=int, default=1000, help="size a file should not grow past (default 1000)")
    parser.add_argument("--max-growth", type=int, default=200, help="lines one change should not add to a file (default 200)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--strict", action="store_true", help="exit 1 when a file is flagged")
    args = parser.parse_args(argv)

    try:
        top, base, how = resolve(Path(args.repo), args.base)
        found = changes(top, base)
    except RuntimeError as error:
        print(f"size_check: {error}", file=sys.stderr)
        return 2
    if not found and how != "given":
        print(f"size_check: {NOTHING_TO_COMPARE}", file=sys.stderr)
        return 2
    flagged = flag(found, top, args.max_lines, args.max_growth)

    print(json.dumps([asdict(g) for g in flagged], indent=2) if args.json else render(flagged, base, how, args.max_lines))
    return 1 if args.strict and flagged else 0


if __name__ == "__main__":
    sys.exit(main())
