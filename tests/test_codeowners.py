from __future__ import annotations

from pathlib import Path

import pytest

from blastmap.codeowners import load_codeowners, match_owners, suggest_reviewers


STANDARD_CODEOWNERS_LOCATIONS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.mark.parametrize("location", STANDARD_CODEOWNERS_LOCATIONS)
def test_load_codeowners_discovers_each_standard_location(tmp_path: Path, location: str) -> None:
    _write(tmp_path / location, "src/* @team\n")

    assert load_codeowners(tmp_path) == [("src/*", ["@team"])]


def test_load_codeowners_prefers_first_standard_location(tmp_path: Path) -> None:
    _write(tmp_path / ".github" / "CODEOWNERS", "src/* @from-dotgithub\n")
    _write(tmp_path / "CODEOWNERS", "src/* @from-root\n")
    _write(tmp_path / "docs" / "CODEOWNERS", "src/* @from-docs\n")

    assert load_codeowners(tmp_path) == [("src/*", ["@from-dotgithub"])]


def test_match_owners_uses_last_match_wins() -> None:
    rules = [
        ("*.py", ["@global"]),
        ("src/*.py", ["@src"]),
        ("src/app.py", ["@exact"]),
    ]

    assert match_owners("src/app.py", rules) == ["@exact"]


def test_unmatched_files_return_empty_owners_and_no_reviewer_matches(tmp_path: Path) -> None:
    _write(tmp_path / "CODEOWNERS", "src/*.py @backend\n")

    assert match_owners("docs/guide.md", [("src/*.py", ["@backend"])]) == []

    result = suggest_reviewers(["docs/guide.md"], tmp_path)
    assert result["rules_loaded"] == 1
    assert result["per_file"] == {"docs/guide.md": []}
    assert result["reviewers"] == []
    assert "no changed files matched" in result["message"].lower()


def test_suggest_reviewers_aggregates_reviewers_from_temp_repo(tmp_path: Path) -> None:
    _write(
        tmp_path / "CODEOWNERS",
        "\n".join(
            [
                "src/core/* @alice @team-core",
                "src/ui/* @bob",
                "*.md @docs",
            ]
        )
        + "\n",
    )

    changed = ["./src/core/a.py", "src/core/b.py", "src/ui/home.py", "README.md", "notes.txt"]
    result = suggest_reviewers(changed, tmp_path)

    assert result["per_file"]["src/core/a.py"] == ["@alice", "@team-core"]
    assert result["per_file"]["src/core/b.py"] == ["@alice", "@team-core"]
    assert result["per_file"]["src/ui/home.py"] == ["@bob"]
    assert result["per_file"]["README.md"] == ["@docs"]
    assert result["per_file"]["notes.txt"] == []

    assert result["reviewers"] == [
        {"owner": "@alice", "file_count": 2},
        {"owner": "@team-core", "file_count": 2},
        {"owner": "@bob", "file_count": 1},
        {"owner": "@docs", "file_count": 1},
    ]
    assert "4 of 5" in result["message"]
