import contextlib
import io
import json
import unittest

from helpers import commit_file, git, new_repo

import cochange


class Partners(unittest.TestCase):
    def setUp(self):
        holder, self.repo = new_repo()
        self.addCleanup(holder.cleanup)
        for i in range(3):
            (self.repo / "a.py").write_text(f"a{i}\n")
            (self.repo / "b.py").write_text(f"b{i}\n")
            git(self.repo, "add", "-A")
            git(self.repo, "commit", "-q", "-m", f"a and b {i}")
        commit_file(self.repo, "a.py", "a with c\n")
        commit_file(self.repo, "c.py", "c\n")
        for i in range(50):
            (self.repo / f"fmt{i}.py").write_text("x\n")
        (self.repo / "a.py").write_text("formatted\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "format everything")

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cochange.main(list(args))
        return code, out.getvalue()

    def test_ranks_partners_and_skips_huge_commits(self):
        code, out = self.run_main(str(self.repo / "a.py"), "--json")
        found = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual((found["commits"], found["skipped"]), (4, 1))
        self.assertEqual(found["partners"], [{"file": "b.py", "together": 3}])

    def test_file_never_committed_is_an_error(self):
        code, _ = self.run_main(str(self.repo / "nope.py"))
        self.assertEqual(code, 2)

    def test_text_output_counts_out_of_commits(self):
        code, out = self.run_main(str(self.repo / "a.py"))
        self.assertIn("3/4  b.py", out)
        self.assertIn("1 large ones skipped", out)


if __name__ == "__main__":
    unittest.main()
