import contextlib
import io
import os
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from helpers import SCRIPTS, commit_file, git, new_repo

import second_opinion as so


def which_of(*installed):
    return lambda name: f"/bin/{name}" if name in installed else None


class ChoosesACli(unittest.TestCase):
    def test_claude_by_default_even_with_other_clis_installed(self):
        self.assertEqual(so.choose_cli(None, which_of("codex", "gemini", "claude", "opencode")), "claude")

    def test_another_vendor_only_when_named(self):
        self.assertEqual(so.choose_cli("Codex-CLI", which_of("codex", "claude")), "codex")

    def test_no_claude_is_exit_3(self):
        with self.assertRaises(so.Failure) as caught:
            so.choose_cli(None, which_of("codex", "gemini"))
        self.assertEqual(caught.exception.code, 3)

    def test_requested_cli_must_be_installed(self):
        with self.assertRaises(so.Failure):
            so.choose_cli("codex", which_of("gemini"))
        self.assertEqual(so.choose_cli("claude-code", which_of("claude")), "claude")


class ChoosesAnEffort(unittest.TestCase):
    def test_claude_reviews_at_high_effort_by_default(self):
        self.assertEqual(so.choose_effort("claude", None, {}), "high")

    def test_flag_beats_environment_beats_default(self):
        self.assertEqual(so.choose_effort("claude", None, {"KEEL_SECOND_OPINION_EFFORT": "xhigh"}), "xhigh")
        self.assertEqual(so.choose_effort("claude", "max", {"KEEL_SECOND_OPINION_EFFORT": "xhigh"}), "max")

    def test_unknown_level_is_refused(self):
        with self.assertRaises(so.Failure):
            so.choose_effort("claude", "huge", {})

    def test_other_clis_take_no_effort(self):
        self.assertIsNone(so.choose_effort("codex", None, {"KEEL_SECOND_OPINION_EFFORT": "max"}))
        with self.assertRaises(so.Failure):
            so.choose_effort("codex", "high", {})


class BuildsInvocations(unittest.TestCase):
    def test_codex_reads_stdin_and_writes_its_answer_to_a_file(self):
        inv = so.invocation("codex", "PROMPT", "gpt-x", None, Path("/s/repo"))
        self.assertIn("--skip-git-repo-check", inv.argv)
        self.assertEqual(inv.argv[-1], "-")
        self.assertEqual(inv.stdin, "PROMPT")
        self.assertEqual(inv.answer_file, Path("/s/answer.md"))
        self.assertIn("workspace-write", inv.argv)
        self.assertEqual(inv.argv[inv.argv.index("-m") + 1], "gpt-x")

    def test_opencode_gets_a_long_prompt_as_a_file(self):
        scratch = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(scratch))
        inv = so.invocation("opencode", "P" * 300_000, None, None, scratch / "repo")
        prompt_file = Path(inv.argv[inv.argv.index("--file") + 1])
        self.assertEqual(prompt_file.read_text(), "P" * 300_000)
        self.assertLess(sum(len(a) for a in inv.argv), 1000)

    def test_claude_model_and_effort_come_before_the_tool_list(self):
        inv = so.invocation("claude", "PROMPT", "fable", "high", Path("/s/repo"))
        self.assertLess(inv.argv.index("--model"), inv.argv.index("--allowedTools"))
        self.assertEqual(inv.argv[inv.argv.index("--effort") + 1], "high")
        self.assertLess(inv.argv.index("--effort"), inv.argv.index("--allowedTools"))


class WithRepo(unittest.TestCase):
    """A repo with a committed file, an uncommitted change and an untracked file."""

    def setUp(self):
        holder, self.repo = new_repo()
        self.addCleanup(holder.cleanup)
        self.base = Path(holder.name)
        commit_file(self.repo, "app.txt", "base\n")
        (self.repo / "app.txt").write_text("base\nchanged\n")
        (self.repo / "sub").mkdir()
        (self.repo / "sub" / "new.txt").write_text("untracked\n")
        self.status_before = git(self.repo, "status", "--porcelain")
        self.tmp = self.base / "tmp"
        self.tmp.mkdir()
        patcher = mock.patch.object(tempfile, "tempdir", str(self.tmp))
        patcher.start()
        self.addCleanup(patcher.stop)

    def assert_repo_untouched(self):
        self.assertEqual(git(self.repo, "status", "--porcelain"), self.status_before)
        self.assertEqual(git(self.repo, "stash", "list"), "")
        self.assertEqual(git(self.repo, "tag"), "")
        self.assertEqual(len(git(self.repo, "worktree", "list").splitlines()), 1)
        self.assertEqual(list(self.tmp.iterdir()), [], "scratch folder left behind")


class TakesASnapshot(WithRepo):
    def test_copy_holds_uncommitted_and_untracked_work(self):
        space = so.make_snapshot(self.repo, Path(tempfile.mkdtemp()))
        self.assertEqual((space.path / "app.txt").read_text(), "base\nchanged\n")
        self.assertEqual((space.path / "sub" / "new.txt").read_text(), "untracked\n")
        self.assertEqual(git(space.path, "rev-parse", "HEAD~1").strip(), space.head)
        self.assertEqual(git(space.path, "status", "--porcelain"), "")
        self.assertEqual(git(space.path, "remote"), "")

    def test_clean_tree_uses_head_itself(self):
        git(self.repo, "checkout", "-q", "--", "app.txt")
        (self.repo / "sub" / "new.txt").unlink()
        space = so.make_snapshot(self.repo, Path(tempfile.mkdtemp()))
        self.assertEqual(space.snapshot, space.head)

    def test_user_diff_prefix_settings_do_not_break_it(self):
        git(self.repo, "config", "diff.noprefix", "true")
        space = so.make_snapshot(self.repo, Path(tempfile.mkdtemp()))
        self.assertEqual((space.path / "app.txt").read_text(), "base\nchanged\n")

    def test_branches_and_the_keel_folder_come_along(self):
        git(self.repo, "branch", "feature")
        (self.repo / ".keel" / "x").mkdir(parents=True)
        (self.repo / ".keel" / "x" / "brief.md").write_text("intent")
        (self.repo / ".git" / "info" / "exclude").write_text(".keel/\n")
        space = so.make_snapshot(self.repo, Path(tempfile.mkdtemp()))
        self.assertIn("feature", git(space.path, "branch", "--format=%(refname:short)").split())
        self.assertIn("main", git(space.path, "branch", "--format=%(refname:short)").split())
        self.assertEqual(git(space.path, "diff", "--stat", "main...HEAD").count("|"), 2)
        self.assertEqual((space.path / ".keel" / "x" / "brief.md").read_text(), "intent")

    def test_textconv_and_remote_name_settings_do_not_change_the_copy(self):
        (self.repo / ".gitattributes").write_text("*.dat diff=upper\n")
        git(self.repo, "config", "diff.upper.textconv", "tr a-z A-Z <")
        git(self.repo, "config", "clone.defaultRemoteName", "upstream")
        (self.repo / "new.dat").write_text("secret config\n")
        git(self.repo, "add", "new.dat")
        space = so.make_snapshot(self.repo, Path(tempfile.mkdtemp()))
        self.assertEqual((space.path / "new.dat").read_text(), "secret config\n")

    def test_untracked_name_that_is_not_utf8(self):
        name = os.fsdecode(b"caf\xe9.txt")
        (self.repo / name).write_text("x")
        space = so.make_snapshot(self.repo, Path(tempfile.mkdtemp()))
        self.assertTrue((space.path / name).exists())

    def test_unreadable_untracked_file_is_skipped_not_fatal(self):
        secret = self.repo / "secret.txt"
        secret.write_text("x")
        secret.chmod(0)
        self.addCleanup(secret.chmod, 0o600)
        space = so.make_snapshot(self.repo, Path(tempfile.mkdtemp()))
        self.assertEqual(space.skipped, ("secret.txt",))


class RunsEndToEnd(WithRepo):
    def setUp(self):
        super().setUp()
        self.prompt = self.base / "prompt.md"
        self.prompt.write_text("Review the change.")
        self.out = self.base / "out" / "r1.md"

    def run_main(self, *args: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return so.main(["--repo", str(self.repo), "--prompt", str(self.prompt), "--out", str(self.out), *args])

    def test_custom_command_sees_the_role_the_prompt_and_the_snapshot(self):
        code = self.run_main("--role", "reviewer", "--cmd", "cat; echo; ls sub")
        answer = self.out.read_text()
        self.assertEqual(code, 0)
        self.assertIn("exit 0", answer.splitlines()[0])
        self.assertIn("# Reviewer", answer)
        self.assertIn("Review the change.", answer)
        self.assertIn("new.txt", answer)
        self.assert_repo_untouched()

    def test_nothing_the_reviewer_does_reaches_the_repository(self):
        probe = ("echo probe >> app.txt; git stash -q; git tag reviewer-tag; git config user.name reviewer;"
                 " git commit -qam x; git push -q origin HEAD:main 2>/dev/null; echo done")
        self.assertEqual(self.run_main("--cmd", probe), 0)
        local_user = subprocess.run(["git", "config", "--local", "--get-regexp", "user"], cwd=self.repo)
        self.assertEqual(local_user.returncode, 1, "the reviewer changed the repo's config")
        self.assertEqual(git(self.repo, "log", "--oneline", "main").count("\n"), 1)
        self.assert_repo_untouched()

    def test_fake_codex_answer_comes_from_its_output_file(self):
        bin_dir = self.base / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "codex"
        fake.write_text(
            "#!/bin/sh\n"
            'while [ $# -gt 0 ]; do [ "$1" = "-o" ] && out="$2"; shift; done\n'
            'cat > /dev/null; echo "noise on stdout"; echo "FAKE ANSWER" > "$out"\n'
        )
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        with mock.patch.dict(os.environ, {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}):
            code = self.run_main("--cli", "codex")
        self.assertEqual(code, 0)
        self.assertIn("FAKE ANSWER", self.out.read_text())
        self.assertNotIn("noise", self.out.read_text())
        self.assertIn("noise", Path(str(self.out) + ".log").read_text())

    def test_the_cli_cannot_open_a_browser(self):
        self.assertEqual(self.run_main("--cmd", 'echo "browser=$BROWSER no_browser=$NO_BROWSER"'), 0)
        self.assertIn("browser=true no_browser=true", self.out.read_text())

    def test_a_detached_process_holding_the_output_cannot_stretch_the_run(self):
        started = time.monotonic()
        code = self.run_main("--cmd", "cat >/dev/null; echo answer; setsid sleep 15 & exit 0", "--timeout", "5")
        self.assertLess(time.monotonic() - started, 9)
        self.assertEqual(code, 0)
        self.assertIn("answer", self.out.read_text())
        subprocess.run(["pkill", "-f", "^sleep 15$"])

    def test_background_jobs_die_with_the_run(self):
        marker = self.base / "bg.pid"
        self.assertEqual(self.run_main("--cmd", f"cat >/dev/null; sleep 30 & echo $! > {marker}; echo done"), 0)
        with self.assertRaises(ProcessLookupError):
            os.kill(int(marker.read_text()), 0)

    def test_says_when_the_copy_is_made_before_the_answer(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = so.main(["--repo", str(self.repo), "--prompt", str(self.prompt), "--out", str(self.out),
                            "--cmd", "cat >/dev/null; echo ok"])
        lines = out.getvalue().splitlines()
        self.assertEqual(code, 0)
        self.assertTrue(lines[0].startswith("copy made, snapshot "), lines)
        self.assertIn("answered", lines[-1])

    def test_prepare_makes_a_copy_and_keeps_it(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = so.main(["--repo", str(self.repo), "--prepare"])
        copy = Path(out.getvalue().strip())
        self.assertEqual(code, 0)
        self.assertEqual((copy / "app.txt").read_text(), "base\nchanged\n")

    def test_timeout_kills_the_whole_command_and_cleans_up(self):
        started = time.monotonic()
        code = self.run_main("--cmd", "sleep 30 | cat", "--timeout", "1")
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual(code, 1)
        self.assertIn("timed out", self.out.read_text())
        self.assert_repo_untouched()

    def test_a_failing_cli_leaves_its_reason_in_the_answer(self):
        self.assertEqual(self.run_main("--cmd", "echo 401 Unauthorized >&2; exit 7"), 1)
        self.assertIn("exit 7", self.out.read_text())
        self.assertIn("401 Unauthorized", self.out.read_text())

    def test_an_empty_answer_is_a_failure(self):
        self.assertEqual(self.run_main("--cmd", "cat >/dev/null; echo quota exceeded >&2"), 1)
        self.assertIn("gave no answer", self.out.read_text())
        self.assertIn("quota exceeded", self.out.read_text())

    def test_output_that_is_not_utf8_is_kept(self):
        self.assertEqual(self.run_main("--cmd", "printf 'caf\\351\\n'"), 0)
        self.assertIn("caf", self.out.read_text())

    def test_bad_input_is_an_error_and_cleans_up(self):
        self.assertEqual(self.run_main("--role", "nobody", "--cmd", "cat"), 2)
        self.assert_repo_untouched()

    def test_no_repo_runs_in_an_empty_folder(self):
        outside = self.base / "not-a-repo"
        outside.mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            code = so.main(["--no-repo", "--repo", str(outside), "--prompt", str(self.prompt),
                            "--out", str(self.out), "--cmd", "cat >/dev/null; ls -A | wc -l"])
        self.assertEqual(code, 0)
        self.assertIn("no repo", self.out.read_text())
        self.assertEqual(self.out.read_text().split("\n\n", 1)[1].strip(), "0")


class SurvivesBeingKilled(WithRepo):
    def test_sigterm_kills_the_cli_and_removes_the_copy(self):
        prompt = self.base / "p.md"
        prompt.write_text("x")
        marker = self.base / "child.pid"
        process = subprocess.Popen(
            [sys.executable, str(SCRIPTS / "second_opinion.py"), "--repo", str(self.repo),
             "--prompt", str(prompt), "--out", str(self.base / "o.md"),
             "--cmd", f"echo $$ > {marker}; sleep 30"],
            env={**os.environ, "TMPDIR": str(self.tmp)},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 10
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        child = int(marker.read_text())
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=10), 128 + signal.SIGTERM)
        with self.assertRaises(ProcessLookupError):
            os.kill(child, 0)
        self.assert_repo_untouched()


if __name__ == "__main__":
    unittest.main()
