#!/usr/bin/env python3
"""Run a prompt on another vendor's agent CLI, inside a throwaway copy of the repo.

Usage:
  second_opinion.py --prompt FILE --out FILE [--role reviewer] [--not claude]
                    [--cli codex|gemini|claude|opencode | --cmd "SHELL COMMAND"]
                    [--model MODEL] [--no-repo] [--timeout SECONDS] [--keep]

The copy is a separate clone with no remote, holding HEAD plus the uncommitted
and untracked work as one snapshot commit. The agent can run, edit, stash or
commit anything there without touching your repository. Ignored files (.env,
node_modules) are not copied. The copy is deleted afterwards unless --keep.
With --no-repo the agent runs in an empty folder instead, for questions that
need no code.

Without --cli or --cmd, the first installed CLI in this order is used, skipping
those named by --not: codex, gemini, claude, opencode. KEEL_SECOND_OPINION_CMD
sets a default --cmd: a shell command that reads the prompt on stdin and prints
the answer. --not does not apply to --cmd.

Exit codes: 0 answered, 1 the CLI failed, timed out or gave no answer (the
answer file says which, with the end of the log), 2 bad input or a git error,
3 no CLI available.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

ORDER = ("codex", "gemini", "claude", "opencode")
ALIASES = {"claude-code": "claude", "gemini-cli": "gemini", "codex-cli": "codex"}
KEEL = Path(__file__).resolve().parent.parent
CLAUDE_TOOLS = ("Bash", "Read", "Edit", "Write", "Glob", "Grep")
NO_BROWSER = {"BROWSER": "true", "NO_BROWSER": "true"}
TIMED_OUT = 124


class Failure(Exception):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


@dataclass
class Invocation:
    label: str
    argv: list[str]
    stdin: str | None
    shell: bool = False
    answer_file: Path | None = None


@dataclass
class Workspace:
    path: Path
    head: str | None = None
    snapshot: str | None = None
    skipped: tuple[str, ...] = ()


def choose_cli(requested: str | None, excluded: list[str], which=shutil.which) -> str:
    if requested:
        name = ALIASES.get(requested.lower(), requested.lower())
        if name not in ORDER:
            raise Failure(f"unknown CLI {requested!r}; use one of {', '.join(ORDER)} or --cmd")
        if not which(name):
            raise Failure(f"{name} is not on PATH")
        return name
    skip = {ALIASES.get(n.lower(), n.lower()) for n in excluded}
    for name in ORDER:
        if name not in skip and which(name):
            return name
    raise Failure(
        "no other vendor's CLI is installed. Use a fresh subagent on a different model "
        "(keel core.md, Delegate), or pass --cmd.",
        code=3,
    )


def invocation(cli: str, prompt: str, model: str | None, workdir: Path) -> Invocation:
    model_flag = {"codex": "-m", "gemini": "-m", "claude": "--model", "opencode": "-m"}[cli]
    with_model = [model_flag, model] if model else []
    if cli == "codex":
        answer = workdir.parent / "answer.md"
        argv = ["codex", "exec", "--sandbox", "workspace-write", "--cd", str(workdir),
                "-o", str(answer), *with_model, "-"]
        return Invocation("codex", argv, prompt, answer_file=answer)
    if cli == "gemini":
        return Invocation("gemini", ["gemini", "--yolo", *with_model, "-p", "Do the task above."], prompt)
    if cli == "claude":
        return Invocation("claude", ["claude", "-p", *with_model, "--allowedTools", *CLAUDE_TOOLS], prompt)
    return Invocation("opencode", ["opencode", "run", "--auto", *with_model, prompt], None)


def git(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    result = subprocess.run(["git", *args], cwd=repo, input=stdin, capture_output=True)
    if result.returncode != 0:
        raise Failure(f"git {' '.join(args)}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def git_text(repo: Path, *args: str) -> str:
    return git(repo, *args).decode(errors="replace").strip()


def make_snapshot(repo: Path, scratch: Path) -> Workspace:
    """A standalone clone of HEAD plus uncommitted and untracked work, as one commit."""
    try:
        top = Path(git_text(repo, "rev-parse", "--show-toplevel"))
    except Failure:
        raise Failure(f"{repo} is not a git repository; pass --no-repo for a question that needs no code") from None
    try:
        head = git_text(top, "rev-parse", "--verify", "HEAD^{commit}")
    except Failure:
        raise Failure("the repository has no commits yet; commit once, or pass --no-repo") from None

    copy = scratch / "repo"
    git(scratch, "clone", "--quiet", "--shared", "--no-checkout", str(top), str(copy))
    git(copy, "remote", "remove", "origin")
    git(copy, "checkout", "--quiet", "--detach", head)

    patch = git(top, "-c", "core.quotePath=false", "diff", "--binary", "--no-color", "--no-ext-diff",
                "--src-prefix=a/", "--dst-prefix=b/", "HEAD")
    if patch:
        git(copy, "apply", "--binary", "--whitespace=nowarn", stdin=patch)

    skipped = []
    for name in filter(None, git(top, "ls-files", "--others", "--exclude-standard", "-z").decode().split("\0")):
        source, target = top / name, copy / name
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_symlink():
                target.symlink_to(os.readlink(source))
            elif source.is_file():
                shutil.copy2(source, target)
        except OSError:
            skipped.append(name)

    git(copy, "add", "-A")
    if git_text(copy, "status", "--porcelain"):
        git(copy, "-c", "user.name=keel", "-c", "user.email=keel@localhost", "-c", "commit.gpgsign=false",
            "commit", "--quiet", "--no-verify", "-m", "keel snapshot of uncommitted and untracked work")
    return Workspace(copy, head, git_text(copy, "rev-parse", "HEAD"), tuple(skipped))


def build_prompt(prompt_file: Path, role: str | None, space: Workspace) -> str:
    parts = []
    if role:
        role_file = KEEL / "roles" / f"{role}.md"
        if not role_file.is_file():
            raise Failure(f"no role file {role_file}")
        parts.append(role_file.read_text())
    parts.append(prompt_file.read_text())
    if space.snapshot is None:
        parts.append("The current directory is an empty scratch folder. Nothing you write there is kept.")
    else:
        where = f"The current directory is a throwaway clone of the repository at commit {space.snapshot[:12]}."
        if space.snapshot != space.head:
            where += (f" That commit is a snapshot on top of {space.head[:12]} holding the uncommitted and"
                      " untracked work, so `git diff <base>...HEAD` shows the whole change.")
        where += (" Ignored files such as .env and node_modules were not copied: install dependencies"
                  " if you need to run the code. Nothing you change here is kept.")
        parts.append(where)
    return "\n\n---\n\n".join(parts)


def run(inv: Invocation, workdir: Path, timeout: int) -> tuple[int, str, str]:
    """Run the CLI in its own process group, so a timeout or an interruption kills all of it."""
    process = subprocess.Popen(
        inv.argv[0] if inv.shell else inv.argv,
        shell=inv.shell, cwd=workdir, env={**os.environ, **NO_BROWSER},
        stdin=subprocess.PIPE if inv.stdin is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", start_new_session=True,
    )
    try:
        stdout, stderr = process.communicate(inv.stdin, timeout=timeout)
        code = process.returncode
    except subprocess.TimeoutExpired:
        kill_group(process)
        stdout, stderr = process.communicate()
        code, stderr = TIMED_OUT, f"{stderr}\ntimed out after {timeout}s"
    except BaseException:
        kill_group(process)
        raise
    answer = stdout
    if inv.answer_file and inv.answer_file.is_file():
        answer = inv.answer_file.read_text(encoding="utf-8", errors="replace")
    return code, answer, stdout + stderr


def kill_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    process.wait()


def exit_on_signal(signum, _frame):
    raise SystemExit(128 + signum)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prompt", required=True, type=Path, help="file holding the task")
    parser.add_argument("--out", required=True, type=Path, help="file to write the answer to")
    parser.add_argument("--role", help="a keel role to prepend, such as reviewer")
    parser.add_argument("--cli", help="force one CLI: " + ", ".join(ORDER))
    parser.add_argument("--cmd", default=os.environ.get("KEEL_SECOND_OPINION_CMD"),
                        help="shell command that reads the prompt on stdin and prints the answer")
    parser.add_argument("--not", dest="excluded", action="append", default=[],
                        help="a CLI to skip, usually your own vendor (repeatable)")
    parser.add_argument("--model", help="model to ask the CLI for")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="repository (default: current directory)")
    parser.add_argument("--no-repo", action="store_true", help="run in an empty folder; for questions with no code")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds before giving up (default 1800)")
    parser.add_argument("--keep", action="store_true", help="keep the copy for inspection")
    args = parser.parse_args(argv)

    previous = {}
    if threading.current_thread() is threading.main_thread():
        previous = {sig: signal.signal(sig, exit_on_signal) for sig in (signal.SIGTERM, signal.SIGHUP)}

    scratch = Path(tempfile.mkdtemp(prefix="keel-second-opinion-"))
    try:
        if not args.prompt.is_file():
            raise Failure(f"no prompt file {args.prompt}")
        if args.cmd and not args.cli:
            label, cli = f"cmd: {args.cmd}", None
        else:
            cli = choose_cli(args.cli, args.excluded)
            label = cli
        if args.no_repo:
            space = Workspace(scratch / "work")
            space.path.mkdir()
        else:
            space = make_snapshot(args.repo.resolve(), scratch)
        prompt = build_prompt(args.prompt, args.role, space)
        inv = (Invocation(label, [args.cmd], prompt, shell=True) if cli is None
               else invocation(cli, prompt, args.model, space.path))

        code, answer, log = run(inv, space.path, args.timeout)
        failed = code != 0 or not answer.strip()
        if failed:
            reason = "timed out" if code == TIMED_OUT else f"exited {code}" if code else "gave no answer"
            tail = "\n".join(log.strip().splitlines()[-15:]) or "(the log is empty)"
            answer = f"{answer.strip()}\n\nThe CLI {reason}. The end of its log:\n\n{tail}".strip()

        model = args.model or "default"
        where = f"head {space.head[:12]}, snapshot {space.snapshot[:12]}" if space.snapshot else "no repo"
        header = f"<!-- second_opinion: {label}, model {model}, {where}, exit {code} -->"
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(f"{header}\n\n{answer.strip()}\n")
        args.out.with_name(args.out.name + ".log").write_text(log)
        print(f"{label} (model {model}) {'failed' if failed else 'answered'}, exit {code}: {args.out}")
        if space.skipped:
            print(f"not copied (unreadable): {', '.join(space.skipped)}", file=sys.stderr)
        if args.keep:
            print(f"copy kept at {space.path}")
        return 1 if failed else 0
    except Failure as failure:
        print(f"second_opinion: {failure}", file=sys.stderr)
        return failure.code
    finally:
        if not args.keep:
            shutil.rmtree(scratch, ignore_errors=True)
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    sys.exit(main())
