from __future__ import annotations

import json
from pathlib import Path

from blastmap.__main__ import main


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _seed_repo(repo: Path) -> None:
    _write(repo / "src" / "pkg" / "__init__.py", "")
    _write(repo / "src" / "pkg" / "service.py", "def run():\n    return 1\n")
    _write(repo / "tests" / "test_service.py", "def test_run():\n    assert True\n")
    _write(repo / "README.md", "# Sample\n")
    _write(repo / "CODEOWNERS", "src/pkg/* @team-core\n")


def test_analyze_command_json_output(tmp_path: Path, capsys) -> None:
    _seed_repo(tmp_path)
    code = main(
        [
            "analyze",
            "--repo",
            str(tmp_path),
            "--changed-file",
            "src/pkg/service.py",
            "--changed-file",
            "README.md",
            "--json",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    payload = json.loads(captured.out)
    assert {"impact", "ranking", "flags", "reviewers"}.issubset(payload)
    assert payload["impact"]["changed_files"] == ["src/pkg/service.py", "README.md"]


def test_report_command_markdown_and_pr_comment_output(tmp_path: Path, capsys) -> None:
    _seed_repo(tmp_path)
    markdown_code = main(
        [
            "report",
            "--repo",
            str(tmp_path),
            "--changed-file",
            "src/pkg/service.py",
            "--format",
            "markdown",
        ]
    )
    markdown_output = capsys.readouterr()
    assert markdown_code == 0, markdown_output.err
    assert "# Blastmap Report" in markdown_output.out
    assert "Reviewer Suggestions" in markdown_output.out

    comment_code = main(
        [
            "report",
            "--repo",
            str(tmp_path),
            "--changed-file",
            "src/pkg/service.py",
            "--format",
            "pr-comment",
        ]
    )
    comment_output = capsys.readouterr()
    assert comment_code == 0, comment_output.err
    assert "### Blastmap impact summary" in comment_output.out
    assert "**Suggested reviewers**" in comment_output.out


def test_invalid_input_returns_nonzero_and_error_text(capsys) -> None:
    code = main(["analyze", "--base", "main"])
    captured = capsys.readouterr()
    assert code != 0
    assert "error:" in captured.err
    assert "Both --base and --head" in captured.err
