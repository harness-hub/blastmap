from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from .codeowners import suggest_reviewers
from .impact_flags import detect_non_code_impacts
from .impact_map import build_impact_map, resolve_changed_files
from .ranking import rank_impacted_tests_and_packages
from .reporting import render_markdown_report, render_pr_comment


def _repo_dir(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.exists():
        raise argparse.ArgumentTypeError(f"Repository path does not exist: {value}")
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"Repository path must be a directory: {value}")
    return path.resolve()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="blastmap", description="Map blast radius from diffs.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_common_inputs(command_parser: argparse.ArgumentParser) -> None:
        command_parser.add_argument(
            "--repo",
            type=_repo_dir,
            default=Path(".").resolve(),
            help="Repository root (default: current directory).",
        )
        command_parser.add_argument("--base", help="Base git ref (used with --head).")
        command_parser.add_argument("--head", help="Head git ref (used with --base).")
        command_parser.add_argument(
            "--changed-file",
            dest="changed_files",
            action="append",
            default=[],
            help="Explicit changed file path (repeatable).",
        )

    analyze = subparsers.add_parser("analyze", help="Analyze impact and print summary.")
    add_common_inputs(analyze)
    analyze.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output instead of text summary.",
    )

    report = subparsers.add_parser("report", help="Generate markdown or PR comment report.")
    add_common_inputs(report)
    report.add_argument(
        "--format",
        choices=("markdown", "pr-comment"),
        default="markdown",
        help="Report output format.",
    )
    return parser


def _validate_input_mode(args: argparse.Namespace) -> None:
    has_base = bool(args.base)
    has_head = bool(args.head)
    has_changed_files = bool(args.changed_files)

    if has_base != has_head:
        raise ValueError("Both --base and --head must be provided together.")
    if has_base and has_changed_files:
        raise ValueError("Use either --base/--head or --changed-file values, not both.")
    if not has_base and not has_changed_files:
        raise ValueError("Provide either --base/--head or at least one --changed-file.")


def _collect_analysis(args: argparse.Namespace) -> dict[str, Any]:
    changed_files = resolve_changed_files(
        args.repo,
        base=args.base,
        head=args.head,
        changed_files=args.changed_files or None,
    )
    if not changed_files:
        raise ValueError("No changed files were resolved from provided inputs.")

    impact = build_impact_map(args.repo, changed_files)
    impact_dict = impact.to_dict()
    ranking = rank_impacted_tests_and_packages(args.repo, impact_dict)
    flags = detect_non_code_impacts(changed_files)
    reviewers = suggest_reviewers(changed_files, args.repo)
    return {
        "impact": impact_dict,
        "ranking": ranking,
        "flags": flags,
        "reviewers": reviewers,
    }


def _format_analyze_summary(analysis: dict[str, Any]) -> str:
    impact = analysis["impact"]
    ranking = analysis["ranking"]
    flags = analysis["flags"]
    reviewers = analysis["reviewers"]

    def top(items: Sequence[dict[str, Any]], key: str) -> str:
        if not items:
            return "none"
        return ", ".join(str(item.get(key, "<unknown>")) for item in items[:3])

    lines = [
        "Blastmap analysis",
        f"- Changed files: {len(impact.get('changed_files', []))}",
        f"- Impacted modules: {len(impact.get('impacted_modules', []))}",
        f"- Impacted functions: {len(impact.get('impacted_functions', []))}",
        f"- Top tests: {top(ranking.get('tests', []), 'path')}",
        f"- Top packages: {top(ranking.get('packages', []), 'package')}",
        f"- Non-code flags: {len(flags)}",
        f"- Suggested reviewers: {top(reviewers.get('reviewers', []), 'owner')}",
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        _validate_input_mode(args)
        analysis = _collect_analysis(args)

        if args.command == "analyze":
            if args.json:
                print(json.dumps(analysis, indent=2, sort_keys=True))
            else:
                print(_format_analyze_summary(analysis))
            return 0

        if args.command == "report":
            if args.format == "markdown":
                print(
                    render_markdown_report(
                        impact=analysis["impact"],
                        ranking=analysis["ranking"],
                        flags=analysis["flags"],
                        reviewers=analysis["reviewers"],
                    ),
                    end="",
                )
                return 0
            print(
                render_pr_comment(
                    impact=analysis["impact"],
                    ranking=analysis["ranking"],
                    flags=analysis["flags"],
                    reviewers=analysis["reviewers"],
                ),
                end="",
            )
            return 0
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print("error: unknown command", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
