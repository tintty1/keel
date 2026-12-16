import contextlib
import io
import json
import unittest

from helpers import commit_file, git, new_repo

import size_check


def lines(n: int, prefix: str = "x") -> str:
    return "".join(f"{prefix}{i}\n" for i in range(n))


class FlagsGrowth(unittest.TestCase):
    def setUp(self):
        holder, self.repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(self.repo, "big.py", lines(480))
        commit_file(self.repo, "small.py", lines(10))
        commit_file(self.repo, "shrinks.py", lines(900))
        commit_file(self.repo, "old name.py", lines(600))

    def run_main(self, *args: str) -> tuple[int, list[dict]]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = size_check.main(["--repo", str(self.repo), "--base", "HEAD", "--json", *args])
        return code, json.loads(out.getvalue())

    def flagged(self, *args: str) -> dict[str, str]:
        return {g["path"]: g["reason"] for g in self.run_main(*args)[1]}

    def test_a_file_pushed_past_the_limit(self):
        (self.repo / "big.py").write_text(lines(530))
        self.assertEqual(self.flagged(), {"big.py": "now 530 lines"})

    def test_one_change_adding_too_much_to_a_small_file(self):
        (self.repo / "small.py").write_text(lines(260))
        self.assertEqual(self.flagged(), {"small.py": "grew by 250 lines"})

    def test_a_new_module_under_the_limit_is_fine(self):
        (self.repo / "fresh.py").write_text(lines(300))
        commit_file(self.repo, "fresh_committed.py", lines(300))
        self.assertEqual(self.run_main("--repo", str(self.repo), "--base", "HEAD~1")[1], [])

    def test_a_large_file_that_shrinks_is_fine(self):
        (self.repo / "shrinks.py").write_text(lines(700))
        self.assertEqual(self.flagged(), {})

    def test_untracked_and_renamed_files(self):
        (self.repo / "new.py").write_text(lines(510))
        git(self.repo, "mv", "old name.py", "new name.py")
        (self.repo / "new name.py").write_text(lines(610))
        self.assertEqual(self.flagged(), {"new.py": "now 510 lines", "new name.py": "now 610 lines"})

    def test_lockfiles_and_binaries_are_skipped(self):
        (self.repo / "package-lock.json").write_text(lines(900))
        (self.repo / "blob.bin").write_bytes(b"\0" * 10 + b"\n" * 900)
        self.assertEqual(self.flagged(), {})

    def test_limits_and_strict(self):
        (self.repo / "small.py").write_text(lines(40))
        self.assertEqual(self.flagged("--max-lines", "30"), {"small.py": "now 40 lines"})
        self.assertEqual(self.run_main("--max-lines", "30", "--strict")[0], 1)
        self.assertEqual(self.run_main("--strict")[0], 0)


if __name__ == "__main__":
    unittest.main()
