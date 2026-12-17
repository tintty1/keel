#!/usr/bin/env python3
"""Delete or replace some lines in a throwaway copy of the repo and see which checks notice.

Usage:
  knockout.py <file>:<line>[-<line>] [--replace TEXT] [--out FILE] [--timeout 600] -- <check command>

The copy holds HEAD plus your uncommitted and untracked work (the same copy
second_opinion.py makes). Dependency folders that git ignores (node_modules,
.venv, venv, vendor) are linked in from the repo. The check runs once as is, then
once with the lines knocked out, so a failure is caused by the knockout. Your
repository is never touched. The copy is deleted afterwards.

A red check names what depends on the lines. Nothing red means the code is dead
or no check covers it: look for other callers (crons, flags, other services)
before deleting it. A check that loads the code from outside the copy (an
editable install, an absolute path) cannot see the knockout.

Deleting a whole block body breaks the syntax, which turns any check red:
replace it with a no-op instead (--replace pass, --replace "return 0").

Exit codes: 0 the knockout broke the check, 1 nothing noticed, 2 bad input or
the check already fails before the knockout.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import signal
import sys
import tempfile
import threading
import time
from pathlib import Path

from second_opinion import Failure, Invocation, exit_on_signal, git_text, make_snapshot, run

DEPENDENCY_DIRS = ("node_modules", ".venv", "venv", "vendor")
TARGET = re.compile(r"^(?P<file>.+?):(?P<start>\d+)(?:-(?P<end>\d+))?$")


def parse_target(target: str) -> tuple[str, int, int]:
    match = TARGET.match(target)
    if not match:
        raise Failure("the target is <file>:<line> or <file>:<from>-<to>")
    start = int(match["start"])
    end = int(match["end"] or start)
    if start < 1 or end < start:
        raise Failure(f"bad line range {start}-{end}")
    return match["file"], start, end


def link_dependencies(top: Path, copy: Path) -> list[str]:
    linked = []
    for name in DEPENDENCY_DIRS:
        if (top / name).is_dir() and not (copy / name).exists():
            (copy / name).symlink_to(top / name, target_is_directory=True)
            linked.append(name)
    return linked


def knock_out(path: Path, start: int, end: int, replace: str | None) -> list[str]:
    """Edit the file and move its mtime on, so build caches keyed on mtime (Python bytecode, make) see the change."""
    lines = path.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
    if end > len(lines):
        raise Failure(f"{path.name} has {len(lines)} lines")
    removed = lines[start - 1:end]
    indent = re.match(r"\s*", removed[0]).group() if replace is not None else ""
    newline = "\n" if removed[-1].endswith("\n") else ""
    lines[start - 1:end] = [] if replace is None else [indent + replace + newline]
    old = path.stat().st_mtime_ns
    path.write_text("".join(lines), encoding="utf-8", errors="surrogateescape")
    later = max(old, time.time_ns()) + 2_000_000_000
    os.utime(path, ns=(later, later))
    return [line.rstrip("\n") for line in removed]


def tail(text: str, n: int = 30) -> str:
    return "\n".join(text.rstrip().splitlines()[-n:])


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--" not in argv:
        print("knockout: put the check command after --", file=sys.stderr)
        return 2
    split = argv.index("--")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", help="<file>:<line> or <file>:<from>-<to>, relative to the current folder")
    parser.add_argument("--replace", help="one line to put in place of the range, indented like it")
    parser.add_argument("--out", type=Path, help="save the full report and both outputs here")
    parser.add_argument("--timeout", type=int, default=600, help="seconds per check run (default 600)")
    args = parser.parse_args(argv[:split])
    command = " ".join(argv[split + 1:]).strip()
    if not command:
        print("knockout: the check command after -- is empty", file=sys.stderr)
        return 2

    previous = {}
    if threading.current_thread() is threading.main_thread():
        previous = {sig: signal.signal(sig, exit_on_signal) for sig in (signal.SIGTERM, signal.SIGHUP)}
    scratch = Path(tempfile.mkdtemp(prefix="keel-knockout-"))
    try:
        name, start, end = parse_target(args.target)
        top = Path(git_text(Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
        relative = (Path.cwd() / name).resolve().relative_to(top)
        space = make_snapshot(top, scratch)
        workdir = space.path / Path.cwd().resolve().relative_to(top)
        target = space.path / relative
        if not target.is_file():
            raise Failure(f"{relative} is not in the repository")
        link_dependencies(top, space.path)
        check = Invocation("check", [command], None, shell=True)

        before, _, out_before = run(check, workdir, args.timeout)
        removed = knock_out(target, start, end, args.replace)
        after, out_after = None, ""
        if before == 0:
            after, _, out_after = run(check, workdir, args.timeout)
    except Failure as failure:
        print(f"knockout: {failure}", file=sys.stderr)
        return 2
    except ValueError:
        print(f"knockout: {args.target} is outside the repository", file=sys.stderr)
        return 2
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        for sig, handler in previous.items():
            signal.signal(sig, handler)

    shown = "\n".join(f"  - {line}" for line in removed)
    if args.replace is not None:
        shown += f"\n  + {args.replace}"
    if before != 0:
        verdict, code = f"The check already fails before the knockout (exit {before}). Fix the command first.", 2
    elif after != 0:
        verdict, code = (f"Red: the check fails without these lines (exit {after}). Something depends on them,"
                         " unless the output below is a syntax error: then rerun with --replace and a no-op."), 0
    else:
        verdict, code = ("Nothing noticed: the code is dead, or no check covers it."
                         " Look for other callers (crons, flags, other services) before deleting it."), 1
    report = f"{relative}:{start}-{end} at {space.head[:12]}\n{shown}\n\n$ {command}\n{verdict}"
    print(report)
    print(tail(out_after if before == 0 else out_before))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        after_part = f"--- after the knockout, exit {after}\n{out_after}\n" if after is not None else ""
        args.out.write_text(f"{report}\n\n--- before the knockout, exit {before}\n{out_before}\n{after_part}")
    return code


if __name__ == "__main__":
    sys.exit(main())
