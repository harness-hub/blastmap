from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from blastmap.__main__ import main


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class CliTests(unittest.TestCase):
    def test_analyze_json_and_report_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            _write(repo / "src" / "pkg" / "__init__.py", "")
            _write(repo / "src" / "pkg" / "service.py", "def run():\n    return 1\n")
            _write(repo / "tests" / "test_service.py", "def test_run():\n    assert True\n")
            _write(repo / "README.md", "# Sample\n")
            _write(repo / "CODEOWNERS", "src/pkg/* @team-core\n")

            out = io.StringIO()
            err = io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main(
                    [
                        "analyze",
                        "--repo",
                        str(repo),
                        "--changed-file",
                        "src/pkg/service.py",
                        "--changed-file",
                        "README.md",
                        "--json",
                    ]
                )
            self.assertEqual(code, 0, msg=err.getvalue())
            payload = json.loads(out.getvalue())
            self.assertIn("impact", payload)
            self.assertIn("ranking", payload)
            self.assertIn("flags", payload)
            self.assertIn("reviewers", payload)

            report_out = io.StringIO()
            report_err = io.StringIO()
            with redirect_stdout(report_out), redirect_stderr(report_err):
                code = main(
                    [
                        "report",
                        "--repo",
                        str(repo),
                        "--changed-file",
                        "src/pkg/service.py",
                        "--format",
                        "markdown",
                    ]
                )
            self.assertEqual(code, 0, msg=report_err.getvalue())
            rendered = report_out.getvalue()
            self.assertIn("# Blastmap Report", rendered)
            self.assertIn("Reviewer Suggestions", rendered)

    def test_invalid_input_combination_returns_error(self) -> None:
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["analyze", "--base", "main"])
        self.assertEqual(code, 2)
        self.assertIn("Both --base and --head", err.getvalue())


if __name__ == "__main__":
    unittest.main()
