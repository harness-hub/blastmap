from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from blastmap.impact_map import build_impact_map, resolve_changed_files


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class ImpactMapTests(unittest.TestCase):
    def test_build_impact_map_tracks_reverse_dependencies(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            _write(repo / "src" / "app" / "__init__.py", "")
            _write(repo / "src" / "app" / "b.py", "def f():\n    return 1\n")
            _write(
                repo / "src" / "app" / "a.py",
                "from app.b import f\n\n\ndef g():\n    return f()\n",
            )
            _write(
                repo / "src" / "app" / "c.py",
                "from app import a\n\n\ndef h():\n    return a.g()\n",
            )

            impact = build_impact_map(repo, ["src/app/b.py"]).to_dict()

            impacted_modules = set(impact["impacted_modules"])
            self.assertIn("app.b", impacted_modules)
            self.assertIn("app.a", impacted_modules)
            self.assertIn("app.c", impacted_modules)

            impacted_functions = set(impact["impacted_functions"])
            self.assertIn("app.b.f", impacted_functions)
            self.assertIn("app.a.g", impacted_functions)

    def test_resolve_changed_files_validates_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)

            with self.assertRaisesRegex(ValueError, "Provide changed_files or both base and head"):
                resolve_changed_files(repo)

            with self.assertRaisesRegex(ValueError, "Both base and head"):
                resolve_changed_files(repo, base="main")

            with self.assertRaisesRegex(ValueError, "either changed_files or both base/head"):
                resolve_changed_files(repo, base="main", head="HEAD", changed_files=["x.py"])

    def test_resolve_changed_files_from_git_refs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True)

            _write(repo / "src" / "app.py", "print('v1')\n")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "v1", "--quiet"], check=True)

            _write(repo / "src" / "app.py", "print('v2')\n")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "v2", "--quiet"], check=True)

            changed = resolve_changed_files(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(changed, ["src/app.py"])


if __name__ == "__main__":
    unittest.main()
