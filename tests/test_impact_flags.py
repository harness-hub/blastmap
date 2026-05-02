from __future__ import annotations

import unittest

from blastmap.impact_flags import detect_non_code_impacts


class ImpactFlagsTests(unittest.TestCase):
    def test_detect_non_code_impacts_covers_docs_config_schema_and_migrations(self) -> None:
        changed = [
            "README.md",
            "docs/guide.rst",
            "pyproject.toml",
            "config/settings.yaml",
            "api/openapi.yaml",
            "db/migrate/001_init.sql",
            "sql/V2__add_users.sql",
        ]

        flags = detect_non_code_impacts(changed)

        categories_by_file: dict[str, set[str]] = {}
        for flag in flags:
            categories_by_file.setdefault(flag["file"], set()).add(flag["category"])
            self.assertTrue(flag["reason"])

        self.assertIn("docs", categories_by_file["README.md"])
        self.assertIn("docs", categories_by_file["docs/guide.rst"])
        self.assertIn("config", categories_by_file["pyproject.toml"])
        self.assertIn("config", categories_by_file["config/settings.yaml"])
        self.assertIn("schema", categories_by_file["api/openapi.yaml"])
        self.assertIn("migration", categories_by_file["db/migrate/001_init.sql"])
        self.assertIn("migration", categories_by_file["sql/V2__add_users.sql"])

        categories = {flag["category"] for flag in flags}
        self.assertTrue({"docs", "config", "schema", "migration"}.issubset(categories))


if __name__ == "__main__":
    unittest.main()
