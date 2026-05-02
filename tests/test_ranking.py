from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from blastmap.ranking import rank_impacted_tests_and_packages


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class RankingTests(unittest.TestCase):
    def test_rank_impacted_tests_and_packages_prefers_related_items(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            _write(repo / "tests" / "test_service.py", "def test_service():\n    assert True\n")
            _write(repo / "tests" / "test_helpers.py", "def test_helpers():\n    assert True\n")
            _write(repo / "src" / "pkg" / "__init__.py", "")
            _write(repo / "src" / "pkg" / "service.py", "def run():\n    return 1\n")
            _write(repo / "src" / "otherpkg" / "__init__.py", "")

            impact = {
                "changed_files": ["src/pkg/service.py"],
                "impacted_modules": ["pkg.service", "otherpkg"],
                "module_to_file": {
                    "pkg.service": "src/pkg/service.py",
                    "otherpkg": "src/otherpkg/__init__.py",
                },
            }

            ranking = rank_impacted_tests_and_packages(repo, impact)

            test_scores = {row["path"]: row["score"] for row in ranking["tests"]}
            self.assertIn("tests/test_service.py", test_scores)
            self.assertIn("tests/test_helpers.py", test_scores)
            self.assertGreater(test_scores["tests/test_service.py"], test_scores["tests/test_helpers.py"])
            self.assertEqual(ranking["tests"][0]["path"], "tests/test_service.py")

            package_scores = {row["package"]: row["score"] for row in ranking["packages"]}
            self.assertIn("pkg", package_scores)
            self.assertIn("otherpkg", package_scores)
            self.assertGreater(package_scores["pkg"], package_scores["otherpkg"])
            self.assertEqual(ranking["packages"][0]["package"], "pkg")


if __name__ == "__main__":
    unittest.main()
