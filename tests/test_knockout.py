import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from helpers import commit_file, git, new_repo

import knockout

LIB = """def total(xs):
    result = 0
    for x in xs:
        result += x
    return result


def unused():
    return 42
"""
CHECK = ["--", "python3", "-c", "import lib; assert lib.total([1, 2]) == 3"]


class Knockout(unittest.TestCase):
    def setUp(self):
        holder, self.repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(self.repo, "lib.py", LIB)
        before = os.getcwd()
        os.chdir(self.repo)
        self.addCleanup(os.chdir, before)

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = knockout.main(list(args))
        return code, out.getvalue()

    def test_a_needed_line_turns_the_check_red(self):
        code, out = self.run_main("lib.py:4", "--replace", "pass", *CHECK)
        self.assertEqual((code, "Red" in out, "AssertionError" in out), (0, True, True), out)
        self.assertRegex(out, r"-\s+result \+= x\n\s+\+ pass")

    def test_a_same_length_edit_is_seen_by_a_cache_outside_the_tree(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        os.environ["PYTHONPYCACHEPREFIX"] = cache.name
        self.addCleanup(os.environ.pop, "PYTHONPYCACHEPREFIX")
        code, out = self.run_main("lib.py:4", "--replace", "result -= x", *CHECK)
        self.assertEqual(code, 0, out)

    def test_dead_code_is_reported_as_unnoticed(self):
        code, out = self.run_main("lib.py:9", "--replace", "return 0", *CHECK)
        self.assertEqual(code, 1, out)
        self.assertIn("Nothing noticed", out)

    def test_a_check_that_never_reads_the_file_gives_no_evidence(self):
        for check in (["--", "true"], ["--", f"cd {self.repo} && python3 -c 'import lib; assert lib.total([1, 2]) == 3'"],
                      ["--", "python3 -c 'import lib; assert lib.total([1, 2]) == 3' 2>&1 | tail -2"]):
            code, out = self.run_main("lib.py:4", "--replace", "pass", *check)
            self.assertEqual(code, 3, out)
            self.assertIn("No evidence", out)

    def test_a_failing_repro_that_goes_green_names_the_cause(self):
        code, out = self.run_main("lib.py:9", "--replace", "return 0", "--", "python3", "-c",
                                  "import lib; assert lib.unused() == 0")
        self.assertEqual((code, "Green" in out), (0, True), out)

    def test_a_check_that_fails_both_ways_is_rejected(self):
        code, out = self.run_main("lib.py:4", "--", "false")
        self.assertEqual(code, 2)
        self.assertIn("fails with and without", out)

    def test_a_range_removes_each_line(self):
        code, out = self.run_main("lib.py:8-9", *CHECK)
        self.assertIn("- def unused():", out)
        self.assertIn("-     return 42", out)

    def test_the_repository_is_untouched_and_the_copy_removed(self):
        before = set(Path(tempfile.gettempdir()).glob("keel-knockout-*"))
        self.run_main("lib.py:1-5", *CHECK)
        self.assertEqual((self.repo / "lib.py").read_text(), LIB)
        self.assertEqual(set(Path(tempfile.gettempdir()).glob("keel-knockout-*")), before)

    def test_a_check_cannot_empty_the_real_node_modules(self):
        (self.repo / ".gitignore").write_text("node_modules/\n")
        (self.repo / "node_modules" / "@scope" / "pkg").mkdir(parents=True)
        (self.repo / "node_modules" / "left-pad").mkdir()
        (self.repo / "node_modules" / "left-pad" / "index.js").write_text("x")
        check = "test -f node_modules/left-pad/index.js && test -d node_modules/@scope/pkg && rm -rf node_modules/ && python3 -c 'import lib; assert lib.total([1, 2]) == 3'"
        code, out = self.run_main("lib.py:4", "--replace", "pass", "--", check)
        self.assertEqual(code, 0, out)
        self.assertTrue((self.repo / "node_modules" / "left-pad" / "index.js").is_file())
        self.assertTrue((self.repo / "node_modules" / "@scope" / "pkg").is_dir())

    def test_files_a_run_leaves_behind_do_not_leak_into_the_next(self):
        code, out = self.run_main("lib.py:9", "--replace", "return 0", "--",
                                  "mkdir build && python3 -c 'import lib; assert lib.total([1, 2]) == 3'")
        self.assertEqual(code, 1, out)

    def test_uncommitted_work_is_there(self):
        (self.repo / "lib.py").write_text(LIB.replace("    return result", "    result *= 1\n    return result"))
        code, out = self.run_main("lib.py:5", "--replace", "result *= 0", *CHECK)
        self.assertEqual(code, 0, out)

    def test_crlf_and_form_feeds_keep_their_bytes_and_numbering(self):
        lib = LIB.replace("    result = 0\n", "    result = 0  # \x0c page\n").replace("\n", "\r\n")
        (self.repo / "lib.py").write_bytes(lib.encode())
        check = ["--", "python3", "-c", "import lib; assert b'\\r\\n' in open('lib.py', 'rb').read(); assert lib.total([1, 2]) == 3"]
        self.assertEqual(self.run_main("lib.py:9", "--replace", "return 0", *check)[0], 1)
        self.assertEqual(self.run_main("lib.py:4", "--replace", "pass", *check)[0], 0)

    def test_a_replacement_takes_the_indent_of_the_first_non_blank_line(self):
        (self.repo / "lib.py").write_text(LIB.replace("    result = 0\n", "\n    result = 0\n"))
        code, out = self.run_main("lib.py:2-3", "--replace", "result = 1", *CHECK)
        self.assertNotIn("IndentationError", out)
        self.assertEqual(code, 0, out)

    def test_runs_from_a_subfolder_and_saves_a_report(self):
        commit_file(self.repo, "pkg/mod.py", "VALUE = 1\n")
        os.chdir(self.repo / "pkg")
        report = self.repo.parent / "k.txt"
        code, _ = self.run_main("mod.py:1", "--out", str(report), "--", "python3", "-c", "import mod; mod.VALUE")
        self.assertEqual(code, 0)
        self.assertIn("after the knockout, exit 1", report.read_text())

    def test_bad_input_exits_2(self):
        self.assertEqual(self.run_main("lib.py", *CHECK)[0], 2)
        self.assertEqual(self.run_main("lib.py:50", *CHECK)[0], 2)
        self.assertEqual(self.run_main("lib.py:3", "python3")[0], 2)
        self.assertEqual(self.run_main("../outside.py:1", *CHECK)[0], 2)
        self.assertEqual(self.run_main("lib.py:4", "--out", "/proc/nope/k.txt", "--replace", "pass", *CHECK)[0], 2)

    def test_help_without_a_check(self):
        with self.assertRaises(SystemExit) as done, contextlib.redirect_stdout(io.StringIO()) as out:
            knockout.main(["--help"])
        self.assertEqual(done.exception.code, 0)
        self.assertIn("Exit codes", out.getvalue())


if __name__ == "__main__":
    unittest.main()
