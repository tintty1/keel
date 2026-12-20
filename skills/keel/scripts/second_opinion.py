#!/usr/bin/env python3
"""Run a prompt in a fresh agent that shares none of the caller's context, inside a throwaway copy of the repo.

Usage:
  second_opinion.py --prompt FILE --out FILE [--role reviewer]
                    [--cli claude|codex|gemini|opencode | --cmd "SHELL COMMAND"]
                    [--model MODEL] [--effort low|medium|high|xhigh|max]
                    [--no-repo] [--timeout SECONDS] [--keep]
  second_opinion.py --prepare

The copy is a separate clone with no remote, holding HEAD plus the uncommitted
and untracked work as one snapshot commit, every local branch, and the .keel
folder. The agent can run, edit, stash or commit anything there without
touching your repository. Other ignored files (.env, node_modules) are not
copied. The copy is deleted afterwards unless --keep. --prepare only makes the
copy and prints its path, for a subagent to work in. Otherwise the first line
of output says the copy is made, so the repository is free to change again
while the agent works. With --no-repo the agent runs in an empty folder, for
questions that need no code.

The agent is Claude Code (claude -p) unless --cli names another vendor's CLI.
For claude, --model and --effort pick the model and the effort level, with
KEEL_SECOND_OPINION_MODEL and KEEL_SECOND_OPINION_EFFORT as defaults; the effort
is high when neither is set. KEEL_SECOND_OPINION_CMD sets a default --cmd: a
shell command that reads the prompt on stdin and prints the answer.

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
import time
from dataclasses import dataclass
from pathlib import Path

CLIS = ("claude", "codex", "gemini", "opencode")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
DEFAULT_EFFORT = "high"
ALIASES = {"claude-code": "claude", "gemini-cli": "gemini", "codex-cli": "codex"}
KEEL = Path(__file__).resolve().parent.parent
CLAUDE_TOOLS = ("Bash", "Read", "Edit", "Write", "Glob", "Grep")
NO_BROWSER = {"BROWSER": "true", "NO_BROWSER": "true"}
TIMED_OUT = 124
PREFIX = "keel-second-opinion-"
STALE_AFTER = 24 * 3600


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


def choose_cli(requested: str | None, which=shutil.which) -> str:
    """Claude Code, unless the caller names another vendor's CLI."""
    if requested:
        name = ALIASES.get(requested.lower(), requested.lower())
        if name not in CLIS:
            raise Failure(f"unknown CLI {requested!r}; use one of {', '.join(CLIS)} or --cmd")
        if not which(name):
            raise Failure(f"{name} is not on PATH")
        return name
    if which("claude"):
        return "claude"
    raise Failure(
        "claude is not on PATH. Use a fresh subagent working in a copy made by --prepare "
        "(keel core.md, Delegate), or pass --cli or --cmd.",
        code=3,
    )


def choose_effort(cli: str, requested: str | None, env) -> str | None:
    """The effort level for claude: the flag, else the environment, else high. Other CLIs take none."""
    if cli != "claude":
        if requested:
            raise Failure("--effort works only with claude")
        return None
    effort = (requested or env.get("KEEL_SECOND_OPINION_EFFORT") or DEFAULT_EFFORT).lower()
    if effort not in EFFORTS:
        raise Failure(f"unknown effort {effort!r}; use one of {', '.join(EFFORTS)}")
    return effort


def invocation(cli: str, prompt: str, model: str | None, effort: str | None, workdir: Path) -> Invocation:
    """The command line for one CLI. Files it needs go next to workdir, never inside it."""
    model_flag = {"codex": "-m", "gemini": "-m", "claude": "--model", "opencode": "-m"}[cli]
    with_model = [model_flag, model] if model else []
    if cli == "codex":
        answer = workdir.parent / "answer.md"
        argv = ["codex", "exec", "--sandbox", "workspace-write", "--skip-git-repo-check",
                "-c", "sandbox_workspace_write.network_access=true",
                "--cd", str(workdir), "-o", str(answer), *with_model, "-"]
        return Invocation("codex", argv, prompt, answer_file=answer)
    if cli == "gemini":
        return Invocation("gemini", ["gemini", "--yolo", *with_model, "-p", "Do the task above."], prompt)
    if cli == "claude":
        with_effort = ["--effort", effort] if effort else []
        return Invocation("claude", ["claude", "-p", *with_model, *with_effort, "--allowedTools", *CLAUDE_TOOLS],
                          prompt)
    prompt_file = workdir.parent / "prompt.md"
    prompt_file.write_text(prompt)
    argv = ["opencode", "run", "--auto", *with_model, "--file", str(prompt_file),
            "Do the task in the attached file."]
    return Invocation("opencode", argv, None)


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
    git(scratch, "clone", "--quiet", "--shared", "--no-checkout", "--origin", "origin", str(top), str(copy))
    for line in git_text(copy, "for-each-ref", "--format=%(refname:strip=3) %(objectname)", "refs/remotes/origin").splitlines():
        name, sha = line.rsplit(" ", 1)
        if name != "HEAD":
            git(copy, "update-ref", f"refs/heads/{name}", sha)
    git(copy, "remote", "remove", "origin")
    git(copy, "checkout", "--quiet", "--detach", head)

    patch = git(top, "-c", "core.quotePath=false", "diff", "--binary", "--no-color", "--no-ext-diff",
                "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/", "HEAD")
    if patch:
        git(copy, "apply", "--binary", "--whitespace=nowarn", stdin=patch)

    names = [os.fsdecode(n) for n in git(top, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0") if n]
    skipped = []
    for name in names:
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
    if (top / ".keel").is_dir():
        shutil.copytree(top / ".keel", copy / ".keel", symlinks=True, dirs_exist_ok=True)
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
        where += (" Local branches and the .keel folder are there. Other ignored files such as .env and"
                  " node_modules were not copied: install dependencies if you need to run the code."
                  " Nothing you change here is kept, so put any probe script inside your finding.")
        parts.append(where)
    return "\n\n---\n\n".join(parts)


def run(inv: Invocation, workdir: Path, timeout: int) -> tuple[int, str, str]:
    """Run the CLI in its own process group, and kill the group once it is done or out of time.

    Output is read by threads, so a background process that keeps the pipes open
    cannot hold the run past its timeout.
    """
    process = subprocess.Popen(
        inv.argv[0] if inv.shell else inv.argv,
        shell=inv.shell, cwd=workdir, env={**os.environ, **NO_BROWSER},
        stdin=subprocess.PIPE if inv.stdin is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
    )
    chunks: dict[str, list[bytes]] = {"out": [], "err": []}
    readers = [threading.Thread(target=drain, args=(stream, chunks[key]), daemon=True)
               for key, stream in (("out", process.stdout), ("err", process.stderr))]
    for reader in readers:
        reader.start()
    if inv.stdin is not None:
        threading.Thread(target=feed, args=(process.stdin, inv.stdin), daemon=True).start()
    try:
        code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        code = TIMED_OUT
    finally:
        kill_group(process)
    for reader in readers:
        reader.join(timeout=2)
    stdout = b"".join(chunks["out"]).decode("utf-8", errors="replace")
    stderr = b"".join(chunks["err"]).decode("utf-8", errors="replace")
    if code == TIMED_OUT:
        stderr += f"\ntimed out after {timeout}s"
    answer = stdout
    if inv.answer_file and inv.answer_file.is_file():
        answer = inv.answer_file.read_text(encoding="utf-8", errors="replace")
    return code, answer, stdout + stderr


def drain(stream, into: list[bytes]) -> None:
    for chunk in iter(lambda: stream.read1(65536), b""):
        into.append(chunk)


def feed(stream, text: str) -> None:
    try:
        stream.write(text.encode())
        stream.close()
    except (BrokenPipeError, OSError):
        pass


def kill_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    process.wait()


def remove_stale_copies(tmp: Path, now: float, prefix: str = PREFIX) -> None:
    """Copies left by a run that was killed with SIGKILL, which no cleanup can catch."""
    for old in tmp.glob(f"{prefix}*"):
        try:
            if now - old.stat().st_mtime > STALE_AFTER:
                shutil.rmtree(old, ignore_errors=True)
        except OSError:
            pass


def exit_on_signal(signum, _frame):
    raise SystemExit(128 + signum)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prompt", type=Path, help="file holding the task")
    parser.add_argument("--out", type=Path, help="file to write the answer to")
    parser.add_argument("--role", help="a keel role to prepend, such as reviewer")
    parser.add_argument("--cli", help="another vendor's CLI instead of claude: " + ", ".join(CLIS))
    parser.add_argument("--cmd", default=os.environ.get("KEEL_SECOND_OPINION_CMD"),
                        help="shell command that reads the prompt on stdin and prints the answer")
    parser.add_argument("--model", help="model to ask the CLI for (claude default: KEEL_SECOND_OPINION_MODEL)")
    parser.add_argument("--effort", help="claude's effort level: " + ", ".join(EFFORTS) + " (default high)")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="any folder in the repository")
    parser.add_argument("--no-repo", action="store_true", help="run in an empty folder; for questions with no code")
    parser.add_argument("--prepare", action="store_true", help="only make the copy, print its path, and keep it")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds before giving up (default 1800)")
    parser.add_argument("--keep", action="store_true", help="keep the copy for inspection")
    args = parser.parse_args(argv)
    if not args.prepare and not (args.prompt and args.out):
        parser.error("--prompt and --out are required unless --prepare is given")

    previous = {}
    if threading.current_thread() is threading.main_thread():
        previous = {sig: signal.signal(sig, exit_on_signal) for sig in (signal.SIGTERM, signal.SIGHUP)}

    tmp = Path(tempfile.gettempdir())
    remove_stale_copies(tmp, time.time())
    scratch = Path(tempfile.mkdtemp(prefix=PREFIX))
    keep = args.keep or args.prepare
    try:
        if args.prepare:
            space = make_snapshot(args.repo.resolve(), scratch)
            print(space.path)
            return 0
        if not args.prompt.is_file():
            raise Failure(f"no prompt file {args.prompt}")
        model, effort = args.model, None
        if args.cmd and not args.cli:
            if args.effort:
                raise Failure("--effort works only with claude, not --cmd")
            label, cli = f"cmd: {args.cmd}", None
        else:
            cli = choose_cli(args.cli)
            label = cli
            effort = choose_effort(cli, args.effort, os.environ)
            if cli == "claude":
                model = model or os.environ.get("KEEL_SECOND_OPINION_MODEL")
        if args.no_repo:
            space = Workspace(scratch / "work")
            space.path.mkdir()
        else:
            space = make_snapshot(args.repo.resolve(), scratch)
            print(f"copy made, snapshot {space.snapshot[:12]}", flush=True)
        prompt = build_prompt(args.prompt, args.role, space)
        inv = (Invocation(label, [args.cmd], prompt, shell=True) if cli is None
               else invocation(cli, prompt, model, effort, space.path))

        code, answer, log = run(inv, space.path, args.timeout)
        failed = code != 0 or not answer.strip()
        if failed:
            reason = "timed out" if code == TIMED_OUT else f"exited {code}" if code else "gave no answer"
            tail = "\n".join(log.strip().splitlines()[-15:]) or "(the log is empty)"
            answer = f"{answer.strip()}\n\nThe CLI {reason}. The end of its log:\n\n{tail}".strip()

        model = model or "default"
        where = f"head {space.head[:12]}, snapshot {space.snapshot[:12]}" if space.snapshot else "no repo"
        header = f"<!-- second_opinion: {label}, model {model}, effort {effort or 'default'}, {where}, exit {code} -->"
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(f"{header}\n\n{answer.strip()}\n")
        args.out.with_name(args.out.name + ".log").write_text(log)
        print(f"{label} (model {model}, effort {effort or 'default'}) {'failed' if failed else 'answered'},"
              f" exit {code}: {args.out}")
        if space.skipped:
            print(f"not copied (unreadable): {', '.join(space.skipped)}", file=sys.stderr)
        if args.keep:
            print(f"copy kept at {space.path}")
        return 1 if failed else 0
    except Failure as failure:
        print(f"second_opinion: {failure}", file=sys.stderr)
        keep = False
        return failure.code
    finally:
        if not keep:
            shutil.rmtree(scratch, ignore_errors=True)
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    sys.exit(main())
