"""Exercise the installer from an unrelated project, without network access."""

import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name) / "new project"
        self.project.mkdir()

    def run_install(self, destination):
        return subprocess.run(
            [sys.executable, "-I", ROOT / "install.py", destination],
            cwd=self.project, capture_output=True, text=True, encoding="utf-8",
        )

    def test_chat_guide_includes_all_three_skills(self):
        guide = (ROOT / "SECOND-READ.txt").read_text(encoding="utf-8")
        deep_tech = ROOT / "skills" / "second-read" / "references" / "deep-tech.md"
        self.assertIn(deep_tech.read_text(encoding="utf-8").strip(), guide)
        rubric = deep_tech.with_name("pre-seed.md").read_text(encoding="utf-8").strip()
        self.assertIn(rubric, guide)
        self.assertIn(rubric, (ROOT / "README.md").read_text(encoding="utf-8"))
        round_guide = deep_tech.with_name("round.md").read_text(encoding="utf-8").strip()
        self.assertIn(round_guide, guide)
        self.assertIn(round_guide, (ROOT / "README.md").read_text(encoding="utf-8"))
        sectors = deep_tech.with_name("sectors.md").read_text(encoding="utf-8").strip()
        self.assertIn(sectors, guide)
        self.assertIn(sectors, (ROOT / "README.md").read_text(encoding="utf-8"))
        for skill in ("check-claim", "trace-provenance", "risk-inversion"):
            with self.subTest(skill=skill):
                source = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(source.split("---\n", 2)[2].strip(), guide)

    def test_project_install_and_rerun(self):
        for folder in (".agents/skills", ".claude/skills"):
            with self.subTest(folder=folder):
                result = self.run_install(folder)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("3/3 files passed", result.stdout)
                self.assertIn("Range 40", result.stdout)
                self.assertIn("deep-tech-answer.json | contradicted", result.stdout)
                self.assertIn("Potential defensibility | 3/10", result.stdout)
                dest = self.project / folder
                self.assertEqual((dest / "second-read/references/round.md").read_bytes(),
                                 (ROOT / "skills/second-read/references/round.md").read_bytes())
                self.assertEqual((dest / "second-read/references/sectors.md").read_bytes(),
                                 (ROOT / "skills/second-read/references/sectors.md").read_bytes())
                self.assertEqual({f.parent.name for f in dest.glob("*/SKILL.md")},
                                 {"check-claim", "trace-provenance", "risk-inversion", "second-read"})
                prompt = subprocess.check_output(
                    [sys.executable, "-I", "scripts/review.py", "examples/case.json"],
                    cwd=dest / "second-read",
                )
                self.assertEqual(prompt, subprocess.check_output(
                    [sys.executable, "-I", "review.py", "examples/case.json"], cwd=ROOT))
                deep_prompt = subprocess.check_output(
                    [sys.executable, "-I", "scripts/review.py", "examples/deep-tech.json"],
                    cwd=dest / "second-read",
                )
                self.assertEqual(deep_prompt, subprocess.check_output(
                    [sys.executable, "-I", "review.py", "examples/deep-tech.json"], cwd=ROOT))
                again = self.run_install(folder)
                self.assertEqual(again.returncode, 0, again.stderr)
                self.assertIn("0 new files", again.stdout)

    def test_conflict_stops_before_any_copy(self):
        dest = self.project / ".agents" / "skills"
        existing = dest / "risk-inversion" / "SKILL.md"
        existing.parent.mkdir(parents=True)
        existing.write_text("my local skill", encoding="utf-8")
        result = self.run_install(dest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Different file", result.stderr)
        self.assertEqual(existing.read_text(encoding="utf-8"), "my local skill")
        self.assertEqual(list(dest.iterdir()), [existing.parent])

    def test_blocked_directory_does_not_leave_a_partial_install(self):
        dest = self.project / ".agents" / "skills"
        dest.mkdir(parents=True)
        blocked = dest / "second-read"
        blocked.write_text("unrelated", encoding="utf-8")
        result = self.run_install(dest)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(dest.iterdir()), [blocked])
