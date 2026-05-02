from __future__ import annotations

from pathlib import PurePosixPath
from typing import Sequence


def _normalize_path(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def detect_non_code_impacts(changed_files: Sequence[str]) -> list[dict[str, str]]:
    """Detect docs/config/schema/migration impacts from changed paths."""
    flags: list[dict[str, str]] = []

    for raw_path in changed_files:
        path = _normalize_path(raw_path)
        lower_path = path.lower()
        name = PurePosixPath(path).name.lower()

        if name.startswith("readme"):
            flags.append(
                {
                    "file": path,
                    "category": "docs",
                    "reason": "README change can alter developer or user guidance.",
                }
            )
        elif lower_path.startswith("docs/") or lower_path.endswith((".md", ".rst", ".adoc")):
            flags.append(
                {
                    "file": path,
                    "category": "docs",
                    "reason": "Documentation file changed.",
                }
            )

        if lower_path.endswith((".yml", ".yaml", ".toml", ".json", ".ini", ".cfg", ".conf")):
            flags.append(
                {
                    "file": path,
                    "category": "config",
                    "reason": "Configuration format file changed.",
                }
            )
        elif name in {"pyproject.toml", "setup.cfg", "tox.ini", "pylintrc", "ruff.toml"}:
            flags.append(
                {
                    "file": path,
                    "category": "config",
                    "reason": "Tooling/project configuration changed.",
                }
            )

        if "schema" in lower_path or "openapi" in lower_path or "swagger" in lower_path:
            flags.append(
                {
                    "file": path,
                    "category": "schema",
                    "reason": "Schema or API contract artifact changed.",
                }
            )
        elif lower_path.endswith((".proto", ".avsc", ".graphql")):
            flags.append(
                {
                    "file": path,
                    "category": "schema",
                    "reason": "Interface/schema definition file changed.",
                }
            )

        normalized_for_match = f"/{lower_path}/"
        if (
            "/migrations/" in normalized_for_match
            or "/alembic/" in normalized_for_match
            or "/db/migrate/" in normalized_for_match
        ):
            flags.append(
                {
                    "file": path,
                    "category": "migration",
                    "reason": "Database migration directory changed.",
                }
            )
        elif name.startswith("v") and "__" in name and name.endswith(".sql"):
            flags.append(
                {
                    "file": path,
                    "category": "migration",
                    "reason": "Versioned SQL migration filename detected.",
                }
            )

    return flags
