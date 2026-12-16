#!/usr/bin/env python3
"""List the comments a diff adds, and flag the kinds code.md forbids.

Usage: comment_check.py [--base REF] [--json] [--strict]

Compares the working tree (committed, uncommitted and untracked files) with
--base, which defaults to the merge base of HEAD and the main branch.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"

C_LIKE = {
    ".c", ".h", ".cc", ".cpp", ".hpp", ".cs", ".java", ".kt", ".kts", ".scala",
    ".swift", ".go", ".rs", ".dart", ".php", ".zig", ".proto",
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".css", ".scss", ".less",
}
HASH = {
    ".py", ".rb", ".sh", ".bash", ".zsh", ".fish", ".pl", ".r", ".ex", ".exs",
    ".tf", ".ps1", ".nix", ".yaml", ".yml", ".toml", ".cfg", ".conf",
}
DASH = {".sql", ".lua", ".hs", ".elm"}
MARKUP = {".html", ".htm", ".xml", ".vue", ".svelte"}
HASH_NAMES = {"Dockerfile", "Makefile", "Gemfile", "Rakefile", "Justfile"}
NO_LINE_TOKEN = {".css", ".scss", ".less"}

SKIPPED = [
    "*.md", "*.mdx", "*.txt", "*.rst", "*.min.*", "*.lock", "*-lock.json",
    "*-lock.yaml", "go.sum", "node_modules/*", "*/node_modules/*", "vendor/*",
    "*/vendor/*", "dist/*", "build/*", "third_party/*", ".keel/*",
]

REF = re.compile(
    r"""(?ix)
    \b(?:per|see|from|in|according\ to|as\ (?:in|per))\s+(?:the\s+)?
        (?:spec|specification|plan|brief|prd|design\ doc|ticket|story|requirements?)\b
    | \b(?:the|this|our)\s+(?:spec|plan|brief|prd|ticket)\b
    | \b(?:spec|plan|brief|prd)\s*(?:§|section|sec\.)\s*\d
    | §\s*\d
    | \b(?:AC|REQ|FR|NFR)-?\d+\b
    | \bdone[-\ ]means\b
    | \b(?:slice|step|phase|stage|milestone|task|round|iteration)\s*\#?\d+\b
    | \b(?:issue|ticket|bug)\s*\#\d+
    | \bdecision\s+D?\d+\b
    | \bPR\s?\#?\d+\b
    | \breview(?:er)?\s+(?:finding|round|feedback)s?\b
    """
)
TICKET = re.compile(
    r"\b(?!(?:UTF|SHA|ISO|RFC|CVE|PEP|ES|MD|HTTP|TLS|SSL|UUID|AES|RSA|IPV|ECMA|TCP|UDP|INT|UINT|X)-\d)"
    r"[A-Z][A-Z0-9]{1,9}-\d+\b"
)
HISTORY = re.compile(
    r"""(?ix)
    ^(?:now|previously|formerly|changed|updated|replaced|moved|renamed|removed|added|new:)\b
    | \b(?:no\ longer|used\ to|previously|instead\ of\ the\ old|was\ changed|has\ been\ (?:changed|updated|replaced|moved))\b
    """
)
SUPPRESSION = re.compile(
    r"(?i)eslint-disable|@ts-ignore|@ts-expect-error|@ts-nocheck|\bnoqa\b|type:\s*ignore"
    r"|pylint:\s*disable|\bnolint\b|\bnosec\b|biome-ignore|deno-lint-ignore"
    r"|shellcheck\s+disable|rubocop:\s*disable|swiftlint:disable|@SuppressWarnings"
)
DIRECTIVE = re.compile(
    r"(?i)^(?:-\*-|go:|prettier-ignore|istanbul\s|c8\s|#?region|#?endregion|fmt:|"
    r"@vite-ignore|webpack|eslint-enable|@jsx|@flow|<reference|language=)"
)


STAR_LINE = re.compile(r"^\*(?:$|/|\s+[A-Za-z@])")
OPENER = re.compile(r"^\s*(?:<!--|/\*+|//+|--|#+|\*+)")


@dataclass(frozen=True)
class Syntax:
    line_tokens: tuple[str, ...]
    blocks: tuple[tuple[str, str], ...] = ()
    inline_blocks: bool = False
    star_continuation: bool = False
    strings: tuple[str, ...] = ()


@dataclass
class Comment:
    path: str
    line: int
    end_line: int
    text: str
    kind: str = "note"


def language(path: str) -> Syntax | None:
    """How comments are written in a file, or None to skip the file."""
    p = PurePosixPath(path)
    ext = p.suffix.lower()
    if ext in C_LIKE:
        tokens = () if ext in NO_LINE_TOKEN else ("//",)
        return Syntax(tokens, (("/*", "*/"),), inline_blocks=True, star_continuation=True)
    if ext == ".py":
        quotes = ('"""', "'''")
        return Syntax(("#",), tuple((q, q) for q in quotes), strings=quotes)
    if ext in HASH or p.name in HASH_NAMES:
        return Syntax(("#",))
    if ext in DASH:
        return Syntax(("--",))
    if ext in MARKUP:
        return Syntax(("//",), (("<!--", "-->"), ("/*", "*/")), inline_blocks=True)
    return None


def is_skipped(path: str) -> bool:
    return any(fnmatch.fnmatch(path, pattern) for pattern in SKIPPED)


def inline_comment_start(code: str, token: str, after_space: bool = True) -> int:
    """Index of a comment token outside string literals, or -1.

    A line-comment token must follow a space, so `a//b` and `$#` are not comments.
    """
    quote = ""
    i = 0
    while i < len(code):
        ch = code[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in "\"'`":
            quote = ch
        elif code.startswith(token, i) and i > 0 and (code[i - 1].isspace() or not after_space):
            return i
        i += 1
    return -1


def strip_markers(text: str) -> str:
    for closer in ("-->", "*/", '"""', "'''"):
        text = text.replace(closer, "")
    return OPENER.sub("", text, count=1).strip()


class Scanner:
    """Turns the added lines of one file into comments, merging adjacent whole-line comments."""

    def __init__(self, path: str, syntax: Syntax):
        self.path = path
        self.syntax = syntax
        self.closer = ""
        self.string_closer = ""
        self.comments: list[Comment] = []
        self.last_whole_line = 0

    def new_hunk(self) -> None:
        self.closer = ""
        self.string_closer = ""

    def add(self, line_no: int, raw: str) -> None:
        inside_block = bool(self.closer)
        found = self.comment_text(line_no, raw)
        if found is None:
            return
        text, whole_line = found
        if DIRECTIVE.match(text):
            self.last_whole_line = 0
            return
        last = self.comments[-1] if self.comments else None
        follows = self.last_whole_line == line_no - 1 or inside_block
        if whole_line and last and follows and last.end_line == line_no - 1:
            last.end_line = line_no
            last.text = f"{last.text} {text}".strip()
        else:
            self.comments.append(Comment(self.path, line_no, line_no, text))
        self.last_whole_line = line_no if whole_line else 0

    def comment_text(self, line_no: int, raw: str) -> tuple[str, bool] | None:
        stripped = raw.strip()
        if self.string_closer:
            if self.string_closer in stripped:
                self.string_closer = ""
            return None
        if self.closer:
            if self.closer in stripped:
                self.closer = ""
            return strip_markers(stripped), True
        for opener, closer in self.syntax.blocks:
            if stripped.startswith(opener):
                if closer not in stripped[len(opener):]:
                    self.closer = closer
                return strip_markers(stripped), True
        if self.syntax.star_continuation and STAR_LINE.match(stripped) and not stripped.endswith((";", "{")):
            return strip_markers(stripped), True
        for token in self.syntax.line_tokens:
            if stripped.startswith(token):
                if line_no == 1 and stripped.startswith("#!"):
                    return None
                return strip_markers(stripped), True
        for quote in self.syntax.strings:
            if stripped.count(quote) % 2 == 1:
                self.string_closer = quote
                return None
        return self.inline_comment(raw)

    def inline_comment(self, raw: str) -> tuple[str, bool] | None:
        starts = [(inline_comment_start(raw, t), t, "") for t in self.syntax.line_tokens]
        if self.syntax.inline_blocks:
            starts += [(inline_comment_start(raw, o, after_space=False), o, c) for o, c in self.syntax.blocks]
        starts = sorted(s for s in starts if s[0] >= 0)
        if not starts:
            return None
        at, opener, closer = starts[0]
        if closer and closer not in raw[at + len(opener):]:
            self.closer = closer
        return strip_markers(raw[at:]), False


def classify(comment: Comment) -> Comment | None:
    text = comment.text
    if not text:
        return None
    if SUPPRESSION.search(text):
        comment.kind = "suppression"
    elif REF.search(text) or TICKET.search(text):
        comment.kind = "ref"
    elif HISTORY.search(text):
        comment.kind = "history"
    return comment


def parse_diff(diff: str) -> dict[str, list[tuple[int, str]]]:
    """Map each file to its added lines as (new line number, text)."""
    added: dict[str, list[tuple[int, str]]] = {}
    path = None
    in_header = False
    line_no = 0
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            in_header, path = True, None
            continue
        if in_header:
            if line.startswith("+++ "):
                target = line[4:]
                path = target[2:].rstrip("\t") if target.startswith("b/") else None
            if not line.startswith("@@"):
                continue
            in_header = False
        if line.startswith("@@"):
            match = re.match(r"@@ -\S+ \+(\d+)(?:,\d+)? @@", line)
            line_no = int(match.group(1)) if match else 0
            if path is not None:
                added.setdefault(path, []).append((-1, ""))
            continue
        if path is None:
            continue
        if line.startswith("+"):
            added.setdefault(path, []).append((line_no, line[1:]))
            line_no += 1
    return added


def scan(added: dict[str, list[tuple[int, str]]]) -> list[Comment]:
    found: list[Comment] = []
    for path, lines in added.items():
        syntax = language(path)
        if syntax is None or is_skipped(path):
            continue
        scanner = Scanner(path, syntax)
        for line_no, text in lines:
            if line_no < 0:
                scanner.new_hunk()
            else:
                scanner.add(line_no, text)
        found.extend(c for c in map(classify, scanner.comments) if c)
    return found


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def default_base(repo: Path) -> tuple[str, str]:
    try:
        git(repo, "rev-parse", "--verify", "-q", "HEAD^{commit}")
    except RuntimeError:
        return EMPTY_TREE, "no commits yet"
    candidates = []
    try:
        candidates.append(git(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD").strip())
    except RuntimeError:
        pass
    candidates += ["main", "master", "origin/main", "origin/master"]
    for ref in candidates:
        try:
            git(repo, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}")
            return git(repo, "merge-base", "HEAD", ref).strip(), f"merge base with {ref}"
        except RuntimeError:
            continue
    return "HEAD", "HEAD, no main branch found"


def untracked_lines(repo: Path) -> dict[str, list[tuple[int, str]]]:
    added: dict[str, list[tuple[int, str]]] = {}
    for path in filter(None, git(repo, "ls-files", "--others", "--exclude-standard", "-z").split("\0")):
        file = repo / path
        if file.is_symlink() or not file.is_file():
            continue
        try:
            content = file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        added[path] = [(-1, "")] + list(enumerate(content.splitlines(), start=1))
    return added


def collect(repo: Path, base: str) -> list[Comment]:
    diff = git(repo, "diff", "--no-color", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/",
               "-U0", "--diff-filter=AMR", base, "--")
    added = parse_diff(diff)
    added.update(untracked_lines(repo))
    return scan(added)


SECTIONS = [
    ("ref", "Cite the plan, spec, ticket or a step (delete them)"),
    ("history", "Tell history (delete them, it belongs in the commit message)"),
    ("suppression", "Suppress a check (fix the cause, or give the rule's reason)"),
    ("note", "Other comments (keep only a why the code cannot say)"),
]


def render(comments: list[Comment], base: str, how: str) -> str:
    files = len({c.path for c in comments})
    out = [f"{len(comments)} comments added in {files} files, against {base[:12]} ({how})."]
    for kind, title in SECTIONS:
        group = [c for c in comments if c.kind == kind]
        if not group:
            continue
        out.append(f"\n{title}: {len(group)}")
        for c in group:
            where = f"{c.path}:{c.line}" + (f"-{c.end_line}" if c.end_line != c.line else "")
            text = c.text if len(c.text) <= 100 else c.text[:97] + "..."
            out.append(f"  {where}  {text}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="commit to compare against (default: merge base with main)")
    parser.add_argument("--repo", default=".", help="repository path (default: current directory)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--strict", action="store_true", help="exit 1 when a comment cites the plan or tells history")
    args = parser.parse_args(argv)

    repo = Path(args.repo)
    try:
        base, how = (args.base, "given") if args.base else default_base(repo)
        comments = collect(repo, base)
    except RuntimeError as error:
        print(f"comment_check: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps([asdict(c) for c in comments], indent=2))
    else:
        print(render(comments, base, how))
    forbidden = any(c.kind in ("ref", "history") for c in comments)
    return 1 if args.strict and forbidden else 0


if __name__ == "__main__":
    sys.exit(main())
