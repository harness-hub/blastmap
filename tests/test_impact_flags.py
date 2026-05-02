from __future__ import annotations

from blastmap.impact_flags import detect_non_code_impacts


def test_detect_non_code_impacts_covers_docs_config_schema_and_migrations() -> None:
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
        assert flag["reason"]

    assert "docs" in categories_by_file["README.md"]
    assert "docs" in categories_by_file["docs/guide.rst"]
    assert "config" in categories_by_file["pyproject.toml"]
    assert "config" in categories_by_file["config/settings.yaml"]
    assert "schema" in categories_by_file["api/openapi.yaml"]
    assert "migration" in categories_by_file["db/migrate/001_init.sql"]
    assert "migration" in categories_by_file["sql/V2__add_users.sql"]

    categories = {flag["category"] for flag in flags}
    assert {"docs", "config", "schema", "migration"}.issubset(categories)
