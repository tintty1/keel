import contextlib
import io
import os
import sqlite3
import unittest
from pathlib import Path
from unittest import mock

from helpers import commit_file, git, new_repo

import codegraph_sync

FAKE = """#!/bin/sh
echo "$*" >> "$KEEL_TEST_LOG"
exit ${KEEL_TEST_EXIT:-0}
"""


def write_index(worktree: Path, marker: str) -> None:
    (worktree / ".codegraph").mkdir()
    db = sqlite3.connect(worktree / codegraph_sync.DB)
    db.execute("create table t (marker text)")
    db.execute("insert into t values (?)", (marker,))
    db.commit()
    db.close()


def marker(worktree: Path) -> str:
    db = sqlite3.connect(worktree / codegraph_sync.DB)
    try:
        return db.execute("select marker from t").fetchone()[0]
    finally:
        db.close()


class CodegraphSync(unittest.TestCase):
    def setUp(self):
        holder, self.repo = new_repo()
        self.addCleanup(holder.cleanup)
        commit_file(self.repo, "a.py", "a\n")
        self.wt = self.repo.parent / "wt"
        git(self.repo, "worktree", "add", "-q", "-b", "feature", str(self.wt))
        tools = Path(holder.name) / "bin"
        tools.mkdir()
        (tools / "codegraph").write_text(FAKE)
        (tools / "codegraph").chmod(0o755)
        self.log = Path(holder.name) / "log"
        self.env = {"PATH": f"{tools}{os.pathsep}{os.environ['PATH']}", "KEEL_TEST_LOG": str(self.log)}

    def run_in(self, folder: Path, **env):
        before = os.getcwd()
        os.chdir(folder)
        err = io.StringIO()
        try:
            with mock.patch.dict(os.environ, {**self.env, **env}):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                    return codegraph_sync.main([]), err.getvalue()
        finally:
            os.chdir(before)

    def calls(self) -> list[str]:
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_copies_the_main_index_then_syncs_and_stays_out_of_git(self):
        write_index(self.repo, "main")
        self.assertEqual(self.run_in(self.wt)[0], 0)
        self.assertEqual(marker(self.wt), "main")
        self.assertEqual(self.calls(), ["sync"])
        self.assertEqual(git(self.wt, "status", "--short"), "")

    def test_prefers_the_worktree_on_the_trunk_over_the_main_worktree(self):
        git(self.repo, "checkout", "-q", "-b", "other")
        trunk = self.repo.parent / "trunk"
        git(self.repo, "worktree", "add", "-q", str(trunk), "main")
        write_index(self.repo, "other")
        write_index(trunk, "trunk")
        self.assertEqual(self.run_in(self.wt)[0], 0)
        self.assertEqual(marker(self.wt), "trunk")

    def test_an_existing_index_is_synced_not_replaced(self):
        write_index(self.repo, "main")
        write_index(self.wt, "mine")
        self.assertEqual(self.run_in(self.wt)[0], 0)
        self.assertEqual(marker(self.wt), "mine")
        self.assertEqual(self.calls(), ["sync"])

    def test_nothing_to_copy_points_to_init(self):
        code, err = self.run_in(self.wt)
        self.assertEqual(code, 3)
        self.assertIn("codegraph init", err)
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.wt / ".codegraph").exists())

    def test_a_failed_sync_removes_the_stale_copy(self):
        write_index(self.repo, "main")
        code, err = self.run_in(self.wt, KEEL_TEST_EXIT="137")
        self.assertEqual(code, 1)
        self.assertIn("137", err)
        self.assertFalse((self.wt / ".codegraph").exists())
        self.assertEqual(marker(self.repo), "main")

    def test_a_failed_sync_keeps_an_index_that_was_already_there(self):
        write_index(self.wt, "mine")
        self.assertEqual(self.run_in(self.wt, KEEL_TEST_EXIT="1")[0], 1)
        self.assertEqual(marker(self.wt), "mine")

    def test_no_codegraph_command(self):
        with mock.patch.object(codegraph_sync.shutil, "which", return_value=None):
            self.assertEqual(self.run_in(self.wt)[0], 3)


if __name__ == "__main__":
    unittest.main()
