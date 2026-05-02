from __future__ import annotations

from typing import Any, Mapping, Sequence


def _render_list(title: str, items: Sequence[str]) -> list[str]:
    lines = [f"## {title}"]
    if not items:
        lines.append("- None")
        return lines

    lines.extend(f"- {item}" for item in items)
    return lines


def render_markdown_report(
    *,
    impact: Mapping[str, Any],
    ranking: Mapping[str, Any],
    flags: Sequence[Mapping[str, str]],
    reviewers: Mapping[str, Any],
) -> str:
    """Render a concise markdown report from blast radius analysis outputs."""
    changed_files = [str(path) for path in impact.get("changed_files", [])]
    impacted_modules = [str(module) for module in impact.get("impacted_modules", [])]
    top_tests = [entry for entry in ranking.get("tests", [])[:5] if isinstance(entry, Mapping)]
    top_packages = [entry for entry in ranking.get("packages", [])[:5] if isinstance(entry, Mapping)]

    lines: list[str] = ["# Blastmap Report", ""]
    lines.extend(_render_list("Changed Files", [f"`{path}`" for path in changed_files]))
    lines.append("")
    lines.extend(_render_list("Impacted Modules", [f"`{module}`" for module in impacted_modules]))
    lines.append("")

    lines.append("## Top Test Targets")
    if top_tests:
        for test in top_tests:
            path = str(test.get("path", "<unknown>"))
            score = test.get("score", 0)
            reasons = "; ".join(str(reason) for reason in test.get("reasons", [])[:2])
            suffix = f" — {reasons}" if reasons else ""
            lines.append(f"- `{path}` (score {score}){suffix}")
    else:
        lines.append("- None")
    lines.append("")

    lines.append("## Top Package Targets")
    if top_packages:
        for package in top_packages:
            name = str(package.get("package", "<unknown>"))
            score = package.get("score", 0)
            reasons = "; ".join(str(reason) for reason in package.get("reasons", [])[:2])
            suffix = f" — {reasons}" if reasons else ""
            lines.append(f"- `{name}` (score {score}){suffix}")
    else:
        lines.append("- None")
    lines.append("")

    lines.append("## Non-code Impact Flags")
    if flags:
        for flag in flags:
            file_path = str(flag.get("file", "<unknown>"))
            category = str(flag.get("category", "unknown"))
            reason = str(flag.get("reason", ""))
            lines.append(f"- `{file_path}` **{category}** — {reason}")
    else:
        lines.append("- None")
    lines.append("")

    lines.append("## Reviewer Suggestions")
    reviewer_rows = reviewers.get("reviewers", [])
    if isinstance(reviewer_rows, Sequence) and reviewer_rows:
        for reviewer in reviewer_rows[:8]:
            if not isinstance(reviewer, Mapping):
                continue
            owner = str(reviewer.get("owner", "<unknown>"))
            count = reviewer.get("file_count", 0)
            lines.append(f"- {owner} ({count} files)")
    else:
        lines.append("- None")

    reviewer_message = str(reviewers.get("message", "")).strip()
    if reviewer_message:
        lines.extend(["", f"> {reviewer_message}"])

    return "\n".join(lines).rstrip() + "\n"


def render_pr_comment(
    *,
    impact: Mapping[str, Any],
    ranking: Mapping[str, Any],
    flags: Sequence[Mapping[str, str]],
    reviewers: Mapping[str, Any],
) -> str:
    """Render a compact PR comment with impact, ranking, flags, and reviewers."""
    changed_files = [str(path) for path in impact.get("changed_files", [])]
    impacted_modules = [str(module) for module in impact.get("impacted_modules", [])]
    top_tests = [entry for entry in ranking.get("tests", [])[:3] if isinstance(entry, Mapping)]
    top_packages = [entry for entry in ranking.get("packages", [])[:3] if isinstance(entry, Mapping)]
    reviewer_rows = [entry for entry in reviewers.get("reviewers", [])[:5] if isinstance(entry, Mapping)]

    lines = ["### Blastmap impact summary", ""]
    lines.append(f"- Changed files: {len(changed_files)}")
    lines.append(f"- Impacted modules: {len(impacted_modules)}")
    lines.append("")

    lines.append("**Top tests**")
    if top_tests:
        for test in top_tests:
            lines.append(f"- `{test.get('path', '<unknown>')}` (score {test.get('score', 0)})")
    else:
        lines.append("- None")

    lines.append("")
    lines.append("**Top packages**")
    if top_packages:
        for package in top_packages:
            lines.append(f"- `{package.get('package', '<unknown>')}` (score {package.get('score', 0)})")
    else:
        lines.append("- None")

    lines.append("")
    lines.append("**Non-code flags**")
    if flags:
        for flag in flags[:6]:
            lines.append(
                f"- `{flag.get('file', '<unknown>')}` **{flag.get('category', 'unknown')}** — {flag.get('reason', '')}"
            )
    else:
        lines.append("- None")

    lines.append("")
    lines.append("**Suggested reviewers**")
    if reviewer_rows:
        for reviewer in reviewer_rows:
            lines.append(f"- {reviewer.get('owner', '<unknown>')} ({reviewer.get('file_count', 0)} files)")
    else:
        lines.append("- None")

    message = str(reviewers.get("message", "")).strip()
    if message:
        lines.extend(["", f"_{message}_"])

    return "\n".join(lines).rstrip() + "\n"
