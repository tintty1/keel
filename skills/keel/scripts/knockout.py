#!/usr/bin/env python3
"""Delete or replace some lines in a throwaway copy of the repo and see which checks notice.

Usage:
  knockout.py <file>:<line>[-<line>] [--replace TEXT] [--out FILE] [--timeout 300] -- <check>

Give the check as one quoted shell string, or as separate words. The copy holds
HEAD plus your uncommitted and untracked work (the copy second_opinion.py
makes). node_modules is rebuilt there as links to your packages, so an install
or clean in the check removes links, never your packages. Virtualenvs and other
ignored folders are not copied: use a check that builds its own environment
(`uv run pytest`) when it needs one. The copy is reset between runs and deleted
afterwards. POSIX only.

The check runs as is, then with the lines knocked out. When both pass, it runs
once more with the whole file broken, to prove the check reads the copy's file
at all: an editable install, a workspace link, an absolute path or a pipe that
hides the exit code would otherwise pass it silently.

Deleting a whole block body breaks the syntax, which turns any check red:
replace it with a no-op instead (--replace pass, --replace "return 0").

Exit codes: 0 the knockout changed the result (a passing check went red, or a
failing one went green), 1 nothing noticed though the check reads the file
(dead or untested code), 2 bad input, or the check fails with and without the
lines, 3 no evidence: the check passes even with the whole file broken.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import signal
import sys
import tempfile
import threading
import time
from pathlib import Path

from second_opinion import (Failure, Invocation, exit_on_signal, git, git_text, make_snapshot,
                            remove_stale_copies, run)

PREFIX = "keel-knockout-"
TARGET = re.compile(r"^(?P<file>.+?):(?P<start>\d+)(?:-(?P<end>\d+))?$")
CANARY = b"\x00 keel knockout: this file is broken on purpose ((\n"


def parse_target(target: str) -> tuple[str, int, int]:
    match = TARGET.match(target)
    if not match:
        raise Failure("the target is <file>:<line> or <file>:<from>-<to>")
    start = int(match["start"])
    end = int(match["end"] or start)
    if start < 1 or end < start:
        raise Failure(f"bad line range {start}-{end}")
    return match["file"], start, end


def link_packages(source: Path, target: Path, scoped: bool = True) -> None:
    """A real folder of links to each package, so a workspace link points into the copy and rm -rf removes links."""
    target.mkdir(parents=True, exist_ok=True)
    for entry in source.iterdir():
        made = target / entry.name
        if made.exists() or made.is_symlink() or entry.name == ".cache":
            continue
        if entry.is_symlink():
            made.symlink_to(os.readlink(entry))
        elif scoped and entry.is_dir() and entry.name.startswith("@"):
            link_packages(entry, made, scoped=False)
        else:
            made.symlink_to(entry)


def link_dependencies(top: Path, copy: Path, folders: list[Path]) -> None:
    for folder in folders:
        source = top / folder / "node_modules"
        if source.is_dir():
            link_packages(source, copy / folder / "node_modules")


def reset(copy: Path) -> None:
    """Undo whatever the last run wrote, so each run starts from the same files."""
    git(copy, "reset", "--quiet", "--hard")
    git(copy, "clean", "-fdxq", "-e", "node_modules", "-e", ".keel")


def write(path: Path, data: bytes) -> None:
    """Write and move the mtime on, so caches keyed on mtime (Python bytecode, make) see the change."""
    old = path.stat().st_mtime_ns
    path.write_bytes(data)
    later = max(old, time.time_ns()) + 2_000_000_000
    os.utime(path, ns=(later, later))


def knock_out(path: Path, start: int, end: int, replace: str | None) -> list[str]:
    """Edit lines as an editor numbers them: split on \\n only, keep \\r\\n endings and every other byte."""
    lines = path.read_bytes().decode("utf-8", "surrogateescape").split("\n")
    count = len(lines) - (lines[-1] == "")
    if end > count:
        raise Failure(f"{path.name} has {count} lines")
    removed = lines[start - 1:end]
    if replace is None:
        lines[start - 1:end] = []
    else:
        first = next((line for line in removed if line.strip()), "")
        indent = re.match(r"[ \t]*", first).group()
        lines[start - 1:end] = [indent + replace + ("\r" if removed[-1].endswith("\r") else "")]
    write(path, "\n".join(lines).encode("utf-8", "surrogateescape"))
    return [line.rstrip("\r") for line in removed]


def verdict(before: int, after: int, canary: int | None, relative: Path) -> tuple[str, int]:
    if before == 0 and after != 0:
        return (f"Red: the check fails without these lines (exit {after}). Something depends on them, unless the"
                " output below is a syntax error: then rerun with --replace and a no-op."), 0
    if before != 0 and after == 0:
        return (f"Green: the check fails with these lines (exit {before}) and passes without them."
                " The failure depends on them."), 0
    if before != 0:
        hint = " Exit 127 is a command not found: virtualenvs are not copied, so use `uv run` or install first." if before == 127 else ""
        return (f"The check fails with and without these lines (exit {before}, then {after}). They are not the"
                f" cause, or the command itself fails: read the output below.{hint}"), 2
    if canary == 0:
        return (f"No evidence: the check still passes with all of {relative} broken, so it never reads this file"
                " from the copy (an editable install, a workspace link, an absolute path, a pipe that hides the"
                " exit code) or nothing loads it."), 3
    return ("Nothing noticed: the check reads this file but does not need these lines. The code is dead or"
            " untested: look for other callers (crons, flags, other services) before deleting it."), 1


def tail(text: str, n: int = 30) -> str:
    return "\n".join(text.rstrip().splitlines()[-n:])


def parse(argv: list[str]) -> tuple[argparse.Namespace, str]:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", help="<file>:<line> or <file>:<from>-<to>, relative to the current folder")
    parser.add_argument("--replace", help="one line to put in place of the range, indented like it")
    parser.add_argument("--out", type=Path, help="save the full report and every run's output here")
    parser.add_argument("--timeout", type=int, default=300, help="seconds per check run (default 300)")
    if "--" not in argv:
        if {"-h", "--help"} & set(argv):
            parser.parse_args(["--help"])
        raise Failure("put the check command after --")
    split = argv.index("--")
    words = argv[split + 1:]
    command = words[0] if len(words) == 1 else shlex.join(words)
    if not command.strip():
        raise Failure("the check command after -- is empty")
    return parser.parse_args(argv[:split]), command


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    previous = {}
    if threading.current_thread() is threading.main_thread():
        previous = {sig: signal.signal(sig, exit_on_signal) for sig in (signal.SIGTERM, signal.SIGHUP)}
    remove_stale_copies(Path(tempfile.gettempdir()), time.time(), PREFIX)
    scratch = Path(tempfile.mkdtemp(prefix=PREFIX))
    try:
        args, command = parse(argv)
        name, start, end = parse_target(args.target)
        top = Path(git_text(Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
        here = Path.cwd().resolve().relative_to(top)
        try:
            relative = (Path.cwd() / name).resolve().relative_to(top)
        except ValueError:
            raise Failure(f"{args.target} is outside the repository") from None
        space = make_snapshot(top, scratch)
        workdir = space.path / here
        target = space.path / relative
        if not target.is_file():
            raise Failure(f"{relative} is not in the repository")
        folders = list(dict.fromkeys([Path("."), here]))
        check = Invocation("check", [command], None, shell=True)

        def run_check() -> tuple[int, str]:
            workdir.mkdir(parents=True, exist_ok=True)
            link_dependencies(top, space.path, folders)
            code, _, log = run(check, workdir, args.timeout)
            return code, log

        before, out_before = run_check()
        reset(space.path)
        removed = knock_out(target, start, end, args.replace)
        after, out_after = run_check()
        canary, out_canary = None, ""
        if before == 0 and after == 0:
            reset(space.path)
            write(target, CANARY)
            canary, out_canary = run_check()

        said, code = verdict(before, after, canary, relative)
        shown = "\n".join(f"  - {line}" for line in removed)
        if args.replace is not None:
            shown += f"\n  + {args.replace}"
        report = f"{relative}:{start}-{end} at {space.head[:12]}\n{shown}\n\n$ {command}\n{said}"
        print(report)
        print(tail(out_before if code == 2 else out_after))
        if args.out:
            runs = [("before the knockout", before, out_before), ("after the knockout", after, out_after)]
            if canary is not None:
                runs.append(("with the whole file broken", canary, out_canary))
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(report + "\n\n" + "".join(f"--- {what}, exit {n}\n{out}\n" for what, n, out in runs))
        return code
    except Failure as failure:
        print(f"knockout: {failure}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"knockout: {error}", file=sys.stderr)
        return 2
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    sys.exit(main())
