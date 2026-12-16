import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("install", ROOT / "install.py")
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)


class Installs(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        base = Path(holder.name)
        self.skills = base / "skills"
        for name in ("keel", "keel-fix"):
            (self.skills / name).mkdir(parents=True)
            (self.skills / name / "SKILL.md").write_text("---\nname: x\n---\n")
        (self.skills / "not-a-skill").mkdir()
        self.target = base / "home" / "skills"

    def run_main(self, *args: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return install.main(["--dir", str(self.target), *args], skills=self.skills)

    def links(self):
        return sorted(p.name for p in self.target.iterdir()) if self.target.exists() else []

    def test_links_every_skill_and_is_idempotent(self):
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.links(), ["keel", "keel-fix"])
        self.assertEqual((self.target / "keel").resolve(), (self.skills / "keel").resolve())

    def test_never_replaces_something_it_did_not_make(self):
        (self.target / "keel").mkdir(parents=True)
        self.assertEqual(self.run_main(), 1)
        self.assertFalse((self.target / "keel").is_symlink())
        self.assertTrue((self.target / "keel-fix").is_symlink())

    def test_uninstall_removes_only_its_own_links(self):
        self.run_main()
        (self.target / "other").mkdir()
        self.assertEqual(self.run_main("--uninstall"), 0)
        self.assertEqual(self.links(), ["other"])

    def test_leaves_links_it_did_not_make_even_into_this_repo(self):
        self.target.mkdir(parents=True)
        (self.target / "my-rules").symlink_to(self.skills / "keel")
        (self.target / "keel").symlink_to(self.skills / "keel-fix")
        self.assertEqual(self.run_main(), 1)
        self.assertEqual(self.run_main("--uninstall"), 0)
        self.assertEqual(self.links(), ["keel", "my-rules"])
        self.assertEqual((self.target / "keel").resolve(), (self.skills / "keel-fix").resolve())

    def test_replaces_its_dangling_links_after_the_repo_moved(self):
        self.target.mkdir(parents=True)
        (self.target / "keel").symlink_to(self.skills.parent / "old-checkout" / "skills" / "keel")
        self.assertEqual(self.run_main(), 0)
        self.assertEqual((self.target / "keel").resolve(), (self.skills / "keel").resolve())

    def test_uninstall_leaves_another_projects_dangling_link(self):
        self.run_main()
        (self.target / "deploy").symlink_to(self.skills.parent / "other-repo" / "skills" / "deploy")
        self.assertEqual(self.run_main("--uninstall"), 0)
        self.assertEqual(self.links(), ["deploy"])

    def test_dry_run_changes_nothing(self):
        self.assertEqual(self.run_main("--dry-run"), 0)
        self.assertEqual(self.links(), [])


if __name__ == "__main__":
    unittest.main()
