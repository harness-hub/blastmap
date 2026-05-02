from __future__ import annotations

from collections import Counter
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath
from typing import Any, Sequence

_CODEOWNERS_LOCATIONS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")


def _normalize_path(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def _find_codeowners_file(repo_root: Path) -> Path | None:
    for location in _CODEOWNERS_LOCATIONS:
        candidate = repo_root / location
        if candidate.is_file():
            return candidate
    return None


def load_codeowners(repo_root: Path) -> list[tuple[str, list[str]]]:
    """Load CODEOWNERS rules from standard repository locations."""
    codeowners_file = _find_codeowners_file(repo_root)
    if codeowners_file is None:
        return []

    rules: list[tuple[str, list[str]]] = []
    with codeowners_file.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            tokens: list[str] = []
            for token in line.split():
                if token.startswith("#"):
                    break
                tokens.append(token)

            if len(tokens) < 2:
                continue

            pattern = tokens[0]
            owners = [owner for owner in tokens[1:] if owner]
            if owners:
                rules.append((pattern, owners))

    return rules


def _pattern_matches(path: str, pattern: str) -> bool:
    normalized_path = _normalize_path(path)
    candidate = pattern.strip()

    if not candidate or candidate.startswith("#") or candidate.startswith("!"):
        return False

    anchored = candidate.startswith("/")
    if anchored:
        candidate = candidate[1:]

    if candidate.endswith("/"):
        candidate = f"{candidate}**"

    if anchored:
        return fnmatch(normalized_path, candidate)

    if "/" in candidate:
        return fnmatch(normalized_path, candidate) or fnmatch(normalized_path, f"**/{candidate}")

    file_name = PurePosixPath(normalized_path).name
    return (
        fnmatch(file_name, candidate)
        or fnmatch(normalized_path, candidate)
        or fnmatch(normalized_path, f"**/{candidate}")
    )


def match_owners(path: str, rules: Sequence[tuple[str, list[str]]]) -> list[str]:
    """Match owners for a path using CODEOWNERS last-match-wins semantics."""
    owners: list[str] = []
    for pattern, rule_owners in rules:
        if _pattern_matches(path, pattern):
            owners = list(rule_owners)
    return owners


def suggest_reviewers(changed_files: Sequence[str], repo_root: Path) -> dict[str, Any]:
    """Suggest reviewers for changed files using CODEOWNERS mappings."""
    rules = load_codeowners(repo_root)
    if not rules:
        return {
            "rules_loaded": 0,
            "reviewers": [],
            "per_file": {},
            "message": "No CODEOWNERS file found in .github/CODEOWNERS, CODEOWNERS, or docs/CODEOWNERS.",
        }

    per_file: dict[str, list[str]] = {}
    owner_counts: Counter[str] = Counter()

    for changed_file in changed_files:
        normalized = _normalize_path(changed_file)
        owners = match_owners(normalized, rules)
        per_file[normalized] = owners
        owner_counts.update(owners)

    reviewers = [
        {"owner": owner, "file_count": count}
        for owner, count in sorted(owner_counts.items(), key=lambda item: (-item[1], item[0]))
    ]

    matched_files = sum(1 for owners in per_file.values() if owners)
    if reviewers:
        message = f"Matched CODEOWNERS for {matched_files} of {len(per_file)} changed files."
    else:
        message = "CODEOWNERS loaded, but no changed files matched the configured patterns."

    return {
        "rules_loaded": len(rules),
        "reviewers": reviewers,
        "per_file": per_file,
        "message": message,
    }
