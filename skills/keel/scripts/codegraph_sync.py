#!/usr/bin/env python3
"""Bring this worktree's CodeGraph index up to date without building one from scratch.

A worktree with no index gets a copy of the one in the main or master worktree,
then syncs only the files that differ. That takes a fraction of the time and
memory of `codegraph init`, the fallback when this script fails. Syncs of one repo's
worktrees wait for each other, so parallel agents do not run out of memory. The
copy ignores itself in git.

Usage:
  codegraph_sync.py [--timeout SECONDS]

Exit codes: 0 the index is ready, 1 the sync failed (a fresh copy is removed),
2 bad input or a git error, 3 no codegraph command, or no index to copy.
"""

from __future__ import annotations

import argparse
import fcntl
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from second_opinion import Failure, git_text

DB = Path(".codegraph") / "codegraph.db"


def index_to_copy(top: Path) -> Path | None:
    """The index of the worktree on main or master, else of the repo's main worktree."""
    entries = []
    for block in git_text(top, "worktree", "list", "--porcelain").split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        entries.append((Path(fields["worktree"]), fields.get("branch")))
    on_trunk = [path for path, branch in entries if branch in ("refs/heads/main", "refs/heads/master")]
    for path in (*on_trunk, entries[0][0]):
        if path.resolve() != top.resolve() and (path / DB).is_file():
            return path / DB
    return None


def copy_index(source: Path, target: Path) -> None:
    """SQLite's own backup, since a daemon may be writing to the source."""
    with closing(sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)) as old:
        with closing(sqlite3.connect(target)) as new:
            old.backup(new)


def sync(top: Path, timeout: float) -> None:
    try:
        result = subprocess.run(["codegraph", "sync"], cwd=top, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Failure(f"codegraph sync did not finish in {timeout:g}s", code=1) from None
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-5:])
        raise Failure(f"codegraph sync exited {result.returncode}\n{tail}", code=1)


def copy_and_sync(source: Path, top: Path, timeout: float) -> None:
    folder = top / DB.parent
    is_new = not folder.exists()
    folder.mkdir(exist_ok=True)
    try:
        if is_new:
            (folder / ".gitignore").write_text("*\n")
        copy_index(source, top / DB)
        sync(top, timeout)
    except BaseException:
        if is_new:
            shutil.rmtree(folder)
        else:
            for leftover in folder.glob(f"{DB.name}*"):
                leftover.unlink()
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--timeout", type=float, default=600, help="seconds the sync may take (default 600)")
    args = parser.parse_args(argv)
    try:
        top = Path(git_text(Path.cwd(), "rev-parse", "--show-toplevel"))
        if not shutil.which("codegraph"):
            raise Failure("codegraph is not on PATH", code=3)
        shared = Path(git_text(top, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        with open(shared / "keel-codegraph.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if (top / DB).is_file():
                sync(top, args.timeout)
                print(f"synced {top / DB.parent}")
                return 0
            source = index_to_copy(top)
            if source is None:
                raise Failure("no index here or in the main worktree. Build one with `codegraph init --local-only -y`", code=3)
            copy_and_sync(source, top, args.timeout)
            print(f"copied {source.parent} and synced it")
            return 0
    except sqlite3.Error as error:
        print(f"codegraph_sync: could not copy the index: {error}", file=sys.stderr)
        return 1
    except Failure as failure:
        print(f"codegraph_sync: {failure}", file=sys.stderr)
        return failure.code


if __name__ == "__main__":
    sys.exit(main())
