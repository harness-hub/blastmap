from __future__ import annotations

from blastmap.reporting import render_markdown_report, render_pr_comment



def _payloads() -> tuple[dict, dict, list[dict[str, str]], dict]:
    impact = {
        "changed_files": ["src/pkg/service.py", "README.md"],
        "impacted_modules": ["pkg.service", "pkg.api"],
    }
    ranking = {
        "tests": [
            {"path": "tests/test_service.py", "score": 10, "reasons": ["module overlap", "file path"]},
            {"path": "tests/test_api.py", "score": 8, "reasons": ["module overlap"]},
            {"path": "tests/test_misc.py", "score": 3, "reasons": []},
        ],
        "packages": [
            {"package": "pkg", "score": 9, "reasons": ["contains change", "import chain"]},
            {"package": "pkg.service", "score": 7, "reasons": ["direct impact"]},
        ],
    }
    flags = [
        {"file": "README.md", "category": "docs", "reason": "Documentation changed"},
    ]
    reviewers = {
        "reviewers": [
            {"owner": "@alice", "file_count": 2},
            {"owner": "@team-core", "file_count": 1},
        ],
        "message": "Matched CODEOWNERS for 2 of 2 changed files.",
    }
    return impact, ranking, flags, reviewers


def test_render_markdown_report_contains_expected_sections_and_content() -> None:
    impact, ranking, flags, reviewers = _payloads()

    rendered = render_markdown_report(impact=impact, ranking=ranking, flags=flags, reviewers=reviewers)

    assert "# Blastmap Report" in rendered
    assert "## Changed Files" in rendered
    assert "## Impacted Modules" in rendered
    assert "## Top Test Targets" in rendered
    assert "## Top Package Targets" in rendered
    assert "## Non-code Impact Flags" in rendered
    assert "## Reviewer Suggestions" in rendered
    assert "`src/pkg/service.py`" in rendered
    assert "- `tests/test_service.py` (score 10) — module overlap; file path" in rendered
    assert "- `pkg` (score 9) — contains change; import chain" in rendered
    assert "- `README.md` **docs** — Documentation changed" in rendered
    assert "- @alice (2 files)" in rendered
    assert "> Matched CODEOWNERS for 2 of 2 changed files." in rendered


def test_render_pr_comment_contains_expected_sections_and_content() -> None:
    impact, ranking, flags, reviewers = _payloads()

    rendered = render_pr_comment(impact=impact, ranking=ranking, flags=flags, reviewers=reviewers)

    assert "### Blastmap impact summary" in rendered
    assert "- Changed files: 2" in rendered
    assert "- Impacted modules: 2" in rendered
    assert "**Top tests**" in rendered
    assert "**Top packages**" in rendered
    assert "**Non-code flags**" in rendered
    assert "**Suggested reviewers**" in rendered
    assert "- `tests/test_service.py` (score 10)" in rendered
    assert "- `pkg` (score 9)" in rendered
    assert "- `README.md` **docs** — Documentation changed" in rendered
    assert "- @alice (2 files)" in rendered
    assert "_Matched CODEOWNERS for 2 of 2 changed files._" in rendered
