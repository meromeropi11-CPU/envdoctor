import tempfile
import unittest
from pathlib import Path

import envdoctor as ed


class EnvDoctorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        (self.root / name).write_text(text)

    def kinds(self, problems):
        return {p["kind"] for p in problems}

    def test_healthy_env(self):
        self.write(".env", "API_KEY=realvalue123\nDEBUG=false\n")
        self.write(".env.example", "API_KEY=\nDEBUG=\n")
        self.assertEqual(ed.check(self.root), [])
        self.assertEqual(ed.main([str(self.root)]), 0)

    def test_missing_and_placeholder(self):
        self.write(".env", "API_KEY=your-key-here\n")
        self.write(".env.example", "API_KEY=\nDATABASE_URL=\n")
        problems = ed.check(self.root)
        self.assertIn("missing", self.kinds(problems))
        self.assertIn("placeholder", self.kinds(problems))
        self.assertEqual(ed.main([str(self.root)]), 1)

    def test_values_never_printed(self):
        self.write(".env", "API_KEY=supersecretvalue\n")
        self.write(".env.example", "OTHER=\n")
        for problem in ed.check(self.root):
            self.assertNotIn("supersecretvalue", problem["message"])

    def test_not_gitignored_is_error(self):
        (self.root / ".git").mkdir()
        self.write(".env", "API_KEY=realvalue123\n")
        self.write(".env.example", "API_KEY=\n")
        self.assertIn("not-gitignored", self.kinds(ed.check(self.root)))
        self.write(".gitignore", ".env\n")
        self.assertNotIn("not-gitignored", self.kinds(ed.check(self.root)))

    def test_duplicate_empty_malformed(self):
        self.write(".env", "A=1\nA=2\nB=\nnot a line\n")
        self.write(".env.example", "A=\nB=\n")
        kinds = self.kinds(ed.check(self.root))
        self.assertIn("duplicate", kinds)
        self.assertIn("empty", kinds)
        self.assertIn("malformed", kinds)

    def test_missing_env_file(self):
        problems = ed.check(self.root)
        self.assertEqual(problems[0]["kind"], "missing-file")

    def test_strict_requires_pro(self):
        self.write(".env", "A=1\n")
        self.assertEqual(ed.main([str(self.root), "--strict"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
