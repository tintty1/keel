import contextlib
import io
import json
import unittest

from helpers import commit_file, git, new_repo

import comment_check


def scan_file(path: str, *lines: str):
    return comment_check.scan_lines(path, list(lines))


def kinds(comments):
    return [(c.line, c.kind) for c in comments]


class ClassifiesComments(unittest.TestCase):
    def test_plan_reference_is_ref(self):
        found = scan_file("src/retry.ts", "// per the spec §3.2, retry three times", "retry(3);")
        self.assertEqual(kinds(found), [(1, "ref")])

    def test_slice_and_acceptance_ids_are_ref(self):
        found = scan_file("a.go", "x := 1 // Slice 2: wire the store", "", "// covers AC-4")
        self.assertEqual(kinds(found), [(1, "ref"), (3, "ref")])

    def test_history_is_history(self):
        found = scan_file("a.ts", "// Now uses the cache instead of disk")
        self.assertEqual(kinds(found), [(1, "history")])

    def test_suppression_is_suppression(self):
        found = scan_file("a.ts", "// eslint-disable-next-line no-console", "console.log(x);")
        self.assertEqual(kinds(found), [(1, "suppression")])

    def test_plain_why_comment_is_note(self):
        found = scan_file("a.ts", "// Stripe sends amounts in cents")
        self.assertEqual(kinds(found), [(1, "note")])
        self.assertEqual(found[0].text, "Stripe sends amounts in cents")


class FindsCommentsNotCode(unittest.TestCase):
    def test_comment_token_inside_a_string_is_not_a_comment(self):
        self.assertEqual(scan_file("a.ts", 'const url = "http://example.com";', "const s = 'a // b';"), [])

    def test_inline_comment_after_code(self):
        found = scan_file("a.ts", 'const url = "http://example.com"; // the API root')
        self.assertEqual([c.text for c in found], ["the API root"])

    def test_pointer_dereference_is_not_a_comment(self):
        self.assertEqual(scan_file("a.c", "*ptr = 5;"), [])

    def test_block_comment_is_one_entry(self):
        found = scan_file("a.ts", "/**", " * Parses the header.", " */", "function parse() {}")
        self.assertEqual([(c.line, c.end_line, c.text) for c in found], [(1, 3, "Parses the header.")])

    def test_adjacent_line_comments_merge_but_inline_ones_do_not(self):
        found = scan_file("a.ts", "// first", "// second", "run(); // third")
        self.assertEqual([(c.line, c.end_line, c.text) for c in found], [(1, 2, "first second"), (3, 3, "third")])

    def test_python_docstring_and_hash_comments(self):
        found = scan_file(
            "a.py",
            "#!/usr/bin/env python3",
            "# -*- coding: utf-8 -*-",
            '"""Phase 2 loader."""',
            "x = 1  # noqa: E501",
        )
        self.assertEqual(kinds(found), [(3, "ref"), (4, "suppression")])

    def test_tool_directives_are_ignored(self):
        self.assertEqual(scan_file("a.go", "//go:build linux"), [])

    def test_docs_lockfiles_and_unknown_types_are_skipped(self):
        self.assertEqual(scan_file("README.md", "# per the plan"), [])
        self.assertEqual(scan_file("web/package-lock.json", "// per the plan"), [])
        self.assertEqual(scan_file("data.bin", "// per the plan"), [])

    def test_trailing_block_jsx_and_css_comments(self):
        self.assertEqual(kinds(scan_file("a.c", "int x = 0; /* per the plan, step 3 */")), [(1, "ref")])
        self.assertEqual(kinds(scan_file("a.jsx", "  {/* added to fix review round 2 */}")), [(1, "ref")])
        self.assertEqual(kinds(scan_file("a.css", "a { color: red; /* no longer blue */ }")), [(1, "history")])

    def test_trailing_block_that_stays_open_continues(self):
        found = scan_file("a.ts", "run(); /* first", "second */", "stop();")
        self.assertEqual([(c.line, c.end_line) for c in found], [(1, 2)])

    def test_wrapped_multiplication_is_not_a_comment(self):
        self.assertEqual(scan_file("a.c", "int total = price", "    * 2;", "    * count;"), [])

    def test_python_multiline_string_is_not_a_comment(self):
        found = scan_file("a.py", 'sql = """', "SELECT 1", '"""', "y = compute(2)", "# Stripe rounds down")
        self.assertEqual([(c.line, c.text) for c in found], [(5, "Stripe rounds down")])

    def test_ticket_and_decision_ids_are_ref(self):
        found = scan_file("a.py", "# Fixes PAY-1234", "", "# see issue #42", "", "# decision D3", "", "# TODO(slice2)")
        self.assertEqual([k for _, k in kinds(found)], ["ref", "ref", "ref", "ref"])

    def test_standard_names_with_numbers_are_not_tickets(self):
        self.assertEqual(kinds(scan_file("a.py", "# Hash with SHA-256, encode as UTF-8")), [(1, "note")])
        self.assertEqual(kinds(scan_file("a.py", "# Round to IEEE-754, tag as BCP-47")), [(1, "note")])

    def test_lines_added_inside_an_existing_block_are_comments(self):
        lines = ['"""Charge an order once.', "", "Implements slice 2 of the plan.", '"""', "def pay(): pass"]
        found = comment_check.scan_lines("pay.py", lines, added={3})
        self.assertEqual(kinds(found), [(3, "ref")])
        found = comment_check.scan_lines("pay.c", ["/*", " * Charge once.", " * Changed from the old loop.", " */"], added={3})
        self.assertEqual(kinds(found), [(3, "history")])

    def test_comments_on_lines_not_added_are_ignored(self):
        self.assertEqual(comment_check.scan_lines("a.ts", ["// old note", "run();"], added={2}), [])

    def test_words_that_start_like_directives_are_still_comments(self):
        found = scan_file("a.ts", "// Regional tax rules, per the spec", "", "// Webpack needs this shim, added in round 2")
        self.assertEqual(kinds(found), [(1, "ref"), (3, "ref")])
        self.assertEqual(scan_file("a.ts", "// #region helpers", "// webpackChunkName: \"x\""), [])

    def test_history_and_issue_references_mid_sentence(self):
        found = scan_file("a.ts", "// New: retries are capped", "", "// This now uses the cache", "", "// see #123",
                          "", "// as requested in the acceptance criteria")
        self.assertEqual([k for _, k in kinds(found)], ["history", "history", "ref", "ref"])

    def test_more_file_types_and_rust_lifetimes(self):
        for name in ("b.mts", "c.scss", "build.gradle"):
            self.assertEqual(kinds(scan_file(name, "// per the plan, step 3")), [(1, "ref")], name)
        found = scan_file("d.rs", "fn parse<'a>(input: &'a str) -> u8 { // per the plan")
        self.assertEqual(kinds(found), [(1, "ref")])


class ParsesDiffs(unittest.TestCase):
    def test_line_numbers_and_a_line_that_looks_like_a_header(self):
        diff = "\n".join([
            "diff --git a/a.ts b/a.ts",
            "--- a/a.ts",
            "+++ b/a.ts",
            "@@ -1,0 +2,2 @@",
            "+one",
            "+++ not a header",
            "@@ -9 +11 @@",
            "-old",
            "+new",
        ])
        self.assertEqual(comment_check.parse_diff(diff), {"a.ts": {2, 3, 11}})

    def test_deleted_file_is_ignored(self):
        diff = "\n".join(["diff --git a/a.ts b/a.ts", "--- a/a.ts", "+++ /dev/null", "@@ -1 +0,0 @@", "-x"])
        self.assertEqual(comment_check.parse_diff(diff), {})


class RunsOnARepository(unittest.TestCase):
    def run_main(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = comment_check.main(list(args))
        return code, out.getvalue()

    def test_branch_uncommitted_and_untracked_changes(self):
        holder, repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(repo, "app.ts", "// Base comment, not part of the change\nrun();\n")
        git(repo, "checkout", "-q", "-b", "feature")
        commit_file(repo, "app.ts", "// Base comment, not part of the change\nrun();\n// Step 3 of the plan\n")
        (repo / "app.ts").write_text((repo / "app.ts").read_text() + "stop(); // Now stops cleanly\n")
        (repo / "new.py").write_text("x = 1\n# Retries are capped by the vendor at five\n")

        code, out = self.run_main("--repo", str(repo), "--json")
        found = sorted((c["path"], c["line"], c["kind"]) for c in json.loads(out))
        self.assertEqual(code, 0)
        self.assertEqual(found, [("app.ts", 3, "ref"), ("app.ts", 4, "history"), ("new.py", 2, "note")])

        code, out = self.run_main("--repo", str(repo), "--strict")
        self.assertEqual(code, 1)
        self.assertIn("merge base with main", out)

    def test_user_diff_settings_names_with_spaces_and_renames(self):
        holder, repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(repo, "my app.py", "x = 1\n")
        commit_file(repo, "old.py", "y = 2\n")
        git(repo, "config", "diff.noprefix", "true")
        git(repo, "config", "diff.mnemonicPrefix", "true")
        (repo / "my app.py").write_text("x = 1\n# per the plan, step 3\n")
        git(repo, "mv", "old.py", "new.py")
        (repo / "new.py").write_text("y = 2\n# changed to fix review round 2\n")
        git(repo, "add", "-A")

        code, out = self.run_main("--repo", str(repo), "--base", "HEAD", "--json")
        found = sorted((c["path"], c["line"]) for c in json.loads(out))
        self.assertEqual(found, [("my app.py", 2), ("new.py", 2)])

    def test_tracked_file_that_is_not_utf8(self):
        holder, repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(repo, "app.py", "x = 1\n")
        (repo / "app.py").write_bytes(b"x = 1\n# caf\xe9 per the plan\n")
        code, out = self.run_main("--repo", str(repo), "--base", "HEAD", "--json")
        self.assertEqual([c["kind"] for c in json.loads(out)], ["ref"])

    def test_committed_work_on_main_is_not_a_clean_report(self):
        holder, repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(repo, "app.py", "# Slice 2 of the plan\n")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code, _ = self.run_main("--repo", str(repo))
        self.assertEqual(code, 2)
        self.assertIn("Nothing to compare", err.getvalue())
        code, out = self.run_main("--repo", str(repo), "--base", "HEAD~0", "--json")
        self.assertEqual(code, 0)

    def test_runs_from_a_subfolder_and_lists_unknown_types(self):
        holder, repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(repo, "web/src/app.py", "x = 1\n")
        git(repo, "checkout", "-q", "-b", "feature")
        commit_file(repo, "web/src/app.py", "x = 1\n# per the plan\n")
        (repo / "top.py").write_text("# Slice 3\n")
        (repo / "web" / "notes.weird").write_text("// per the plan\n")
        code, out = self.run_main("--repo", str(repo / "web"))
        self.assertIn("web/src/app.py:2", out)
        self.assertIn("top.py:1", out)
        self.assertIn("Not scanned, unknown file type: web/notes.weird", out)

    def test_repository_without_commits(self):
        holder, repo = new_repo()
        self.addCleanup(holder.cleanup)
        (repo / "a.ts").write_text("// per the brief\n")
        code, out = self.run_main("--repo", str(repo), "--json")
        self.assertEqual(code, 0)
        self.assertEqual([c["kind"] for c in json.loads(out)], ["ref"])

    def test_bad_base_is_an_error(self):
        holder, repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(repo, "a.ts", "x\n")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code, _ = self.run_main("--repo", str(repo), "--base", "no-such-ref")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
