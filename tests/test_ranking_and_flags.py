from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from blastmap.impact_flags import detect_non_code_impacts
from blastmap.ranking import rank_impacted_tests_and_packages


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class RankingAndFlagsTests(unittest.TestCase):
    def test_ranking_prefers_related_tests_and_packages(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            _write(repo / "tests" / "test_service.py", "def test_service():\n    assert True\n")
            _write(repo / "tests" / "test_misc.py", "def test_misc():\n    assert True\n")
            _write(repo / "src" / "pkg" / "__init__.py", "")
            _write(repo / "src" / "pkg" / "service.py", "def run():\n    return 1\n")

            impact = {
                "changed_files": ["src/pkg/service.py"],
                "impacted_modules": ["pkg.service"],
                "module_to_file": {"pkg.service": "src/pkg/service.py"},
            }
            ranking = rank_impacted_tests_and_packages(repo, impact)

            test_scores = {row["path"]: row["score"] for row in ranking["tests"]}
            self.assertIn("tests/test_service.py", test_scores)
            self.assertIn("tests/test_misc.py", test_scores)
            self.assertGreater(test_scores["tests/test_service.py"], test_scores["tests/test_misc.py"])

            package_rows = {row["package"]: row["score"] for row in ranking["packages"]}
            self.assertIn("pkg", package_rows)
            self.assertIn("pkg.service", package_rows)

    def test_detect_non_code_impacts_covers_all_categories(self) -> None:
        changed = [
            "README.md",
            "pyproject.toml",
            "docs/guide.md",
            "api/openapi.yaml",
            "db/migrate/001_init.sql",
        ]
        flags = detect_non_code_impacts(changed)

        categories = {row["category"] for row in flags}
        self.assertTrue({"docs", "config", "schema", "migration"}.issubset(categories))
        for row in flags:
            self.assertTrue(row["reason"])


if __name__ == "__main__":
    unittest.main()
