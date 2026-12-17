import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from helpers import commit_file, new_repo

import knockout

LIB = """def total(xs):
    result = 0
    for x in xs:
        result += x
    return result


def unused():
    return 42
"""
CHECK = ["--", "python3", "-c", "'import lib; assert lib.total([1, 2]) == 3'"]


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
        self.assertEqual(code, 0)
        self.assertIn("Red", out)
        self.assertIn("AssertionError", out)
        self.assertRegex(out, r"-\s+result \+= x\n\s+\+ pass")

    def test_dead_code_is_reported_as_unnoticed(self):
        code, out = self.run_main("lib.py:9", "--replace", "return 0", *CHECK)
        self.assertEqual(code, 1)
        self.assertIn("Nothing noticed", out)

    def test_a_check_that_already_fails_is_rejected(self):
        code, out = self.run_main("lib.py:4", "--", "false")
        self.assertEqual(code, 2)
        self.assertIn("already fails", out)

    def test_the_repository_is_untouched_and_the_copy_removed(self):
        before = set(Path(tempfile.gettempdir()).glob("keel-knockout-*"))
        self.run_main("lib.py:1-5", *CHECK)
        self.assertEqual((self.repo / "lib.py").read_text(), LIB)
        self.assertEqual(set(Path(tempfile.gettempdir()).glob("keel-knockout-*")), before)

    def test_uncommitted_work_and_ignored_dependencies_are_there(self):
        (self.repo / "lib.py").write_text(LIB.replace("    return result", "    result *= 1\n    return result"))
        (self.repo / ".gitignore").write_text("node_modules/\n")
        (self.repo / "node_modules").mkdir()
        (self.repo / "node_modules" / "dep.txt").write_text("x")
        code, out = self.run_main("lib.py:5", "--replace", "result *= 0", "--", "test -f node_modules/dep.txt &&",
                                  *CHECK[1:])
        self.assertEqual(code, 0, out)

    def test_runs_from_a_subfolder_and_saves_a_report(self):
        commit_file(self.repo, "pkg/mod.py", "VALUE = 1\n")
        os.chdir(self.repo / "pkg")
        report = self.repo.parent / "k.txt"
        code, _ = self.run_main("mod.py:1", "--out", str(report), "--", "python3", "-c", "'import mod; mod.VALUE'")
        self.assertEqual(code, 0)
        self.assertIn("after the knockout, exit 1", report.read_text())

    def test_bad_targets(self):
        self.assertEqual(self.run_main("lib.py", *CHECK)[0], 2)
        self.assertEqual(self.run_main("lib.py:50", *CHECK)[0], 2)
        self.assertEqual(self.run_main("lib.py:3", "python3")[0], 2)
        self.assertEqual(self.run_main("../outside.py:1", *CHECK)[0], 2)


if __name__ == "__main__":
    unittest.main()
