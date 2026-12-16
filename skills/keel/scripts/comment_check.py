#!/usr/bin/env python3
"""List the comments a diff adds, and flag the kinds code.md forbids.

Usage: comment_check.py [--base REF] [--json] [--strict]

Compares the working tree (committed, uncommitted and untracked files) with
--base, which defaults to the merge base of HEAD and the main branch. Each
changed file is read whole, so a line added inside an existing docstring or
block comment is seen as a comment.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"

C_LIKE = {
    ".c", ".h", ".cc", ".cpp", ".hpp", ".cs", ".java", ".kt", ".kts", ".scala", ".groovy",
    ".gradle", ".swift", ".m", ".mm", ".go", ".rs", ".dart", ".php", ".zig", ".proto",
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts", ".css", ".scss", ".less",
}
HASH = {
    ".py", ".rb", ".sh", ".bash", ".zsh", ".fish", ".pl", ".r", ".ex", ".exs",
    ".tf", ".ps1", ".nix", ".yaml", ".yml", ".toml", ".cfg", ".conf",
}
DASH = {".sql", ".lua", ".hs", ".elm"}
MARKUP = {".html", ".htm", ".xml", ".vue", ".svelte"}
HASH_NAMES = {"Dockerfile", "Makefile", "Gemfile", "Rakefile", "Justfile"}
NO_LINE_TOKEN = {".css"}
DOUBLE_QUOTES_ONLY = {".rs"}

SKIPPED = [
    "*.md", "*.mdx", "*.txt", "*.rst", "*.min.*", "*.lock", "*-lock.json", "*-lock.yaml",
    "go.sum", "*.json", "*.svg", "*.png", "*.jpg", "*.gif", "*.ico", "*.pdf", "*.snap",
    "node_modules/*", "*/node_modules/*", "vendor/*", "*/vendor/*", "dist/*", "build/*",
    "third_party/*", ".keel/*", "LICENSE*", ".gitignore", ".gitattributes",
]

REF = re.compile(
    r"""(?ix)
    \b(?:per|see|from|in|according\ to|as\ (?:in|per|requested\ in))\s+(?:the\s+)?
        (?:spec|specification|plan|brief|prd|design\ doc|ticket|story|requirements?)\b
    | \b(?:the|this|our)\s+(?:spec|plan|brief|prd|ticket|design\ doc)\b
    | \b(?:spec|plan|brief|prd)\s*(?:§|section|sec\.)\s*\d
    | §\s*\d
    | \bacceptance\ criteri(?:a|on)\b
    | \b(?:AC|REQ|FR|NFR)-?\d+\b
    | \bdone[-\ ]means\b
    | \b(?:slice|step|phase|stage|milestone|task|round|iteration)\s*\#?\d+\b
    | \b(?:issue|ticket|bug|see|fixe?s|fixed|closes|refs?)\s*\#\d+
    | \bdecision\s+D?\d+\b
    | \bPR\s?\#?\d+\b
    | \breview(?:er)?\s+(?:finding|round|feedback)s?\b
    """
)
TICKET = re.compile(
    r"\b(?!(?:UTF|SHA|ISO|IEEE|BCP|RFC|CVE|PEP|ES|MD|HTTP|TLS|SSL|UUID|AES|RSA|IPV|ECMA|TCP|UDP|INT|UINT|X|W3C)-\d)"
    r"[A-Z][A-Z0-9]{1,9}-\d+\b"
)
HISTORY = re.compile(
    r"""(?ix)
    ^(?:now|previously|formerly|changed|updated|replaced|moved|renamed|removed|added)\b
    | ^new:
    | \bnow\ (?:uses|calls|returns|handles|supports|reads|writes|runs)\b
    | \b(?:no\ longer|used\ to|previously|instead\ of\ the\ old|was\ changed|has\ been\ (?:changed|updated|replaced|moved))\b
    """
)
SUPPRESSION = re.compile(
    r"(?i)eslint-disable|@ts-ignore|@ts-expect-error|@ts-nocheck|\bnoqa\b|type:\s*ignore"
    r"|pylint:\s*disable|\bnolint\b|\bnosec\b|biome-ignore|deno-lint-ignore"
    r"|shellcheck\s+disable|rubocop:\s*disable|swiftlint:disable|@SuppressWarnings"
)
DIRECTIVE = re.compile(
    r"^(?:-\*-|go:[a-z]+\b|prettier-ignore\b|istanbul ignore\b|c8 ignore\b|#?(?:end)?region\b(?![\w-])"
    r"|fmt:\s*(?:on|off)\b|@vite-ignore\b|webpack[A-Z]\w*:|eslint-enable\b|@jsx\b|@flow\b|<reference\b|language=)"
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
    quotes: str = "\"'`"


@dataclass
class Comment:
    path: str
    line: int
    end_line: int
    text: str
    kind: str = "note"


@dataclass
class Report:
    comments: list[Comment] = field(default_factory=list)
    changed_files: int = 0
    unscanned: list[str] = field(default_factory=list)


def language(path: str) -> Syntax | None:
    """How comments are written in a file, or None when the type is unknown."""
    p = PurePosixPath(path)
    ext = p.suffix.lower()
    if ext in C_LIKE:
        tokens = () if ext in NO_LINE_TOKEN else ("//",)
        quotes = '"' if ext in DOUBLE_QUOTES_ONLY else "\"'`"
        return Syntax(tokens, (("/*", "*/"),), inline_blocks=True, star_continuation=True, quotes=quotes)
    if ext == ".py":
        triple = ('"""', "'''")
        return Syntax(("#",), tuple((q, q) for q in triple), strings=triple)
    if ext in HASH or p.name in HASH_NAMES:
        return Syntax(("#",))
    if ext in DASH:
        return Syntax(("--",))
    if ext in MARKUP:
        return Syntax(("//",), (("<!--", "-->"), ("/*", "*/")), inline_blocks=True)
    return None


def is_skipped(path: str) -> bool:
    return any(fnmatch.fnmatch(path, pattern) for pattern in SKIPPED)


def inline_comment_start(code: str, token: str, quotes: str = "\"'`", after_space: bool = True) -> int:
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
        elif ch in quotes:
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
    """Reads one file line by line and keeps the comments on added lines.

    Adjacent added whole-line comments merge into one entry.
    """

    def __init__(self, path: str, syntax: Syntax):
        self.path = path
        self.syntax = syntax
        self.closer = ""
        self.string_closer = ""
        self.comments: list[Comment] = []
        self.last_whole_line = 0

    def add(self, line_no: int, raw: str, added: bool = True) -> None:
        inside_block = bool(self.closer)
        found = self.comment_text(line_no, raw)
        if found is None or not added:
            self.last_whole_line = 0
            return
        text, whole_line = found
        if DIRECTIVE.match(text):
            self.last_whole_line = 0
            return
        last = self.comments[-1] if self.comments else None
        follows = self.last_whole_line == line_no - 1 or (inside_block and last and last.end_line == line_no - 1)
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
        quotes = self.syntax.quotes
        starts = [(inline_comment_start(raw, t, quotes), t, "") for t in self.syntax.line_tokens]
        if self.syntax.inline_blocks:
            starts += [(inline_comment_start(raw, o, quotes, after_space=False), o, c) for o, c in self.syntax.blocks]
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


def scan_lines(path: str, lines: list[str], added: set[int] | None = None) -> list[Comment]:
    """Comments on the added lines of one file; every line counts as added when added is None."""
    syntax = language(path)
    if syntax is None or is_skipped(path):
        return []
    scanner = Scanner(path, syntax)
    for line_no, raw in enumerate(lines, start=1):
        scanner.add(line_no, raw, added is None or line_no in added)
    return [c for c in map(classify, scanner.comments) if c]


def parse_diff(diff: str) -> dict[str, set[int]]:
    """Map each file to the line numbers the diff adds to it."""
    added: dict[str, set[int]] = {}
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
            continue
        if path is not None and line.startswith("+"):
            added.setdefault(path, set()).add(line_no)
            line_no += 1
    return added


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def resolve(repo: Path, base: str | None) -> tuple[Path, str, str]:
    """The repository root, the commit to compare with, and how it was chosen."""
    top = Path(git(repo, "rev-parse", "--show-toplevel").strip())
    if base:
        return top, git(top, "rev-parse", "--verify", f"{base}^{{commit}}").strip(), "given"
    try:
        head = git(top, "rev-parse", "--verify", "-q", "HEAD^{commit}").strip()
    except RuntimeError:
        return top, EMPTY_TREE, "no commits yet"
    candidates = []
    try:
        candidates.append(git(top, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD").strip())
    except RuntimeError:
        pass
    candidates += ["main", "master", "origin/main", "origin/master"]
    for ref in candidates:
        try:
            git(top, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}")
        except RuntimeError:
            continue
        merge_base = git(top, "merge-base", "HEAD", ref).strip()
        if merge_base == head:
            return top, head, f"HEAD is on {ref}, so only uncommitted work is compared"
        return top, merge_base, f"merge base with {ref}"
    return top, head, "no main branch found, so only uncommitted work is compared"


def untracked(top: Path) -> list[str]:
    names = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "-z"],
                           cwd=top, capture_output=True).stdout
    return [os.fsdecode(n) for n in names.split(b"\0") if n]


def read_lines(file: Path) -> list[str] | None:
    try:
        data = file.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace").splitlines()


def collect(top: Path, base: str) -> Report:
    diff = git(top, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=a/",
               "--dst-prefix=b/", "-U0", "--diff-filter=AMR", base, "--")
    changed: dict[str, set[int] | None] = dict(parse_diff(diff))
    for name in untracked(top):
        changed.setdefault(name, None)
    report = Report(changed_files=len(changed))
    for path, added in sorted(changed.items()):
        if is_skipped(path):
            continue
        if language(path) is None:
            report.unscanned.append(path)
            continue
        lines = read_lines(top / path)
        if lines is not None:
            report.comments += scan_lines(path, lines, added)
    return report


SECTIONS = [
    ("ref", "Cite the plan, spec, ticket or a step (delete them)"),
    ("history", "Tell history (delete them, it belongs in the commit message)"),
    ("suppression", "Suppress a check (fix the cause, or give the rule's reason)"),
    ("note", "Other comments (keep only a why the code cannot say)"),
]


def render(report: Report, base: str, how: str) -> str:
    comments = report.comments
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
    if report.unscanned:
        out.append(f"\nNot scanned, unknown file type: {', '.join(report.unscanned)}")
    return "\n".join(out)


NOTHING_TO_COMPARE = (
    "Nothing to compare: no file differs from the base. "
    "Work on a branch, or pass --base <the commit before your work>."
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="commit to compare against (default: merge base with main)")
    parser.add_argument("--repo", default=".", help="any folder in the repository (default: current directory)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--strict", action="store_true", help="exit 1 when a comment cites the plan or tells history")
    args = parser.parse_args(argv)

    try:
        top, base, how = resolve(Path(args.repo), args.base)
        report = collect(top, base)
    except RuntimeError as error:
        print(f"comment_check: {error}", file=sys.stderr)
        return 2
    if report.changed_files == 0 and how != "given":
        print(f"comment_check: {NOTHING_TO_COMPARE}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps([asdict(c) for c in report.comments], indent=2))
    else:
        print(render(report, base, how))
    forbidden = any(c.kind in ("ref", "history") for c in report.comments)
    return 1 if args.strict and forbidden else 0


if __name__ == "__main__":
    sys.exit(main())
