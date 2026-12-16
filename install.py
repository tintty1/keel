#!/usr/bin/env python3
"""Link keel's skills into the folders agent harnesses read skills from.

Usage: install.py [--dir DIR ...] [--uninstall] [--dry-run]

Without --dir it links into ~/.claude/skills (Claude Code) and ~/.agents/skills
(Codex, opencode and other harnesses that read the shared folder), each only
when its parent folder exists. It only creates symlinks, and never replaces a
file or a link it did not make.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parent / "skills"
DEFAULT_DIRS = ("~/.claude/skills", "~/.agents/skills")


def skill_folders(skills: Path = SKILLS) -> list[Path]:
    return sorted(p for p in skills.iterdir() if (p / "SKILL.md").is_file())


def ours(link: Path, skills: Path) -> bool:
    """A link this installer made: same name as the skill it points to, in this repo
    or in a checkout that has since moved away."""
    if not link.is_symlink():
        return False
    target = link.parent / os.readlink(link)
    if target.name != link.name:
        return False
    if target.parent.resolve() == skills.resolve():
        return True
    return not target.exists() and target.parent.name == "skills"


def install(target: Path, skills: Path, dry_run: bool) -> list[str]:
    problems = []
    if not dry_run:
        target.mkdir(parents=True, exist_ok=True)
    for folder in skill_folders(skills):
        link = target / folder.name
        if link.is_symlink() and link.resolve() == folder.resolve():
            print(f"ok       {link}")
            continue
        if link.exists() or link.is_symlink():
            if not ours(link, skills):
                problems.append(f"{link} exists and was not made by this installer; left alone")
                continue
            if not dry_run:
                link.unlink()
        print(f"link     {link} -> {folder}")
        if not dry_run:
            link.symlink_to(folder, target_is_directory=True)
    return problems


def uninstall(target: Path, skills: Path, dry_run: bool) -> None:
    if not target.is_dir():
        return
    for folder in skill_folders(skills):
        link = target / folder.name
        if ours(link, skills):
            print(f"remove   {link}")
            if not dry_run:
                link.unlink()


def main(argv: list[str] | None = None, skills: Path = SKILLS) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", action="append", type=Path, help="a skills folder to link into (repeatable)")
    parser.add_argument("--uninstall", action="store_true", help="remove the links this installer made")
    parser.add_argument("--dry-run", action="store_true", help="print what would change")
    args = parser.parse_args(argv)

    if args.dir:
        targets = [d.expanduser() for d in args.dir]
    else:
        targets = [Path(d).expanduser() for d in DEFAULT_DIRS if Path(d).expanduser().parent.is_dir()]
    if not targets:
        print("no skills folder found; pass --dir", file=sys.stderr)
        return 1

    problems = []
    for target in targets:
        if args.uninstall:
            uninstall(target, skills, args.dry_run)
        else:
            problems += install(target, skills, args.dry_run)
    for problem in problems:
        print(f"skipped  {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
