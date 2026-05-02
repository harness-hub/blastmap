from __future__ import annotations

from collections import defaultdict
from pathlib import Path, PurePosixPath
import re
from typing import Any, Mapping

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _normalize_rel_path(path: str | Path) -> PurePosixPath:
    text = str(path).replace("\\", "/").strip()
    return PurePosixPath(text.lstrip("./"))


def _tokenize(text: str) -> set[str]:
    return {match.group(0).lower() for match in _TOKEN_RE.finditer(text)}


def _common_suffix_len(left: tuple[str, ...], right: tuple[str, ...]) -> int:
    matches = 0
    for a, b in zip(reversed(left), reversed(right)):
        if a != b:
            break
        matches += 1
    return matches


def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        ordered.append(item)
    return ordered


def _discover_test_candidates(repo_root: Path) -> list[Path]:
    """Discover tests under tests/ and test-like file names."""
    candidates: set[Path] = set()
    tests_root = repo_root / "tests"
    if tests_root.is_dir():
        for path in tests_root.rglob("*.py"):
            if path.is_file():
                candidates.add(path)

    for pattern in ("**/test_*.py", "**/*_test.py"):
        for path in repo_root.glob(pattern):
            if path.is_file():
                candidates.add(path)

    return sorted(candidates)


def _score_test_candidate(
    *,
    test_path: PurePosixPath,
    changed_paths: list[PurePosixPath],
    changed_tokens: set[str],
    impacted_tokens: set[str],
) -> tuple[float, list[str]]:
    score = 0.0
    reasons: list[str] = []

    test_stem_tokens = _tokenize(test_path.stem)
    test_path_tokens = _tokenize("/".join(test_path.parts))

    overlap = sorted(test_stem_tokens & changed_tokens)
    if overlap:
        points = float(4 * len(overlap))
        score += points
        reasons.append(f"filename overlaps changed code tokens: {', '.join(overlap)} (+{points:.1f})")

    module_overlap = sorted(test_path_tokens & impacted_tokens)
    if module_overlap:
        points = float(2 * len(module_overlap))
        score += points
        reasons.append(f"path overlaps impacted module tokens: {', '.join(module_overlap)} (+{points:.1f})")

    best_suffix = 0
    for changed_path in changed_paths:
        best_suffix = max(
            best_suffix,
            _common_suffix_len(
                tuple(part.lower() for part in test_path.parent.parts),
                tuple(part.lower() for part in changed_path.parent.parts),
            ),
        )
    if best_suffix:
        points = 1.5 * best_suffix
        score += points
        reasons.append(f"directory proximity to changed files (+{points:.1f})")

    shared_tokens = sorted(test_path_tokens & changed_tokens)
    if shared_tokens:
        points = min(6.0, 1.5 * len(shared_tokens))
        score += points
        reasons.append(f"shares path vocabulary with changed files: {', '.join(shared_tokens[:4])} (+{points:.1f})")

    if test_path.parts and test_path.parts[0] == "tests":
        score += 0.5
        reasons.append("test resides under tests/ (+0.5)")

    return score, reasons


def _add_package_score(
    scores: defaultdict[str, float],
    reasons: defaultdict[str, list[str]],
    *,
    package: str,
    points: float,
    reason: str,
) -> None:
    if not package:
        return
    scores[package] += points
    reasons[package].append(f"{reason} (+{points:.1f})")


def rank_impacted_tests_and_packages(
    repo_root: Path, impact: Mapping[str, Any]
) -> dict[str, list[dict[str, Any]]]:
    """Rank likely impacted tests and packages using path and token heuristics."""
    changed_files = [
        _normalize_rel_path(path)
        for path in impact.get("changed_files", [])
        if isinstance(path, (str, Path))
    ]
    impacted_modules = [
        module
        for module in impact.get("impacted_modules", [])
        if isinstance(module, str) and module
    ]
    module_to_file = {
        module: _normalize_rel_path(file_path)
        for module, file_path in dict(impact.get("module_to_file", {})).items()
        if isinstance(module, str) and isinstance(file_path, (str, Path))
    }

    changed_tokens: set[str] = set()
    for changed in changed_files:
        changed_tokens.update(_tokenize(changed.stem))
        changed_tokens.update(_tokenize("/".join(changed.parent.parts)))

    impacted_tokens: set[str] = set()
    for module in impacted_modules:
        impacted_tokens.update(_tokenize(module.replace(".", "/")))

    tests: list[dict[str, Any]] = []
    for candidate in _discover_test_candidates(repo_root):
        rel_path = _normalize_rel_path(candidate.relative_to(repo_root))
        score, reasons = _score_test_candidate(
            test_path=rel_path,
            changed_paths=changed_files,
            changed_tokens=changed_tokens,
            impacted_tokens=impacted_tokens,
        )
        if score <= 0:
            continue
        tests.append(
            {
                "path": rel_path.as_posix(),
                "score": round(score, 2),
                "reasons": _dedupe_keep_order(reasons),
            }
        )

    tests.sort(key=lambda item: (-float(item["score"]), str(item["path"])))

    package_scores: defaultdict[str, float] = defaultdict(float)
    package_reasons: defaultdict[str, list[str]] = defaultdict(list)

    for module in impacted_modules:
        parts = [part for part in module.split(".") if part]
        for index in range(1, len(parts) + 1):
            prefix = ".".join(parts[:index])
            points = float(2 * (len(parts) - index + 1))
            _add_package_score(
                package_scores,
                package_reasons,
                package=prefix,
                points=points,
                reason=f"prefix of impacted module `{module}`",
            )

    changed_set = {path.as_posix() for path in changed_files}
    for module, module_path in module_to_file.items():
        if module_path.as_posix() not in changed_set:
            continue
        package = module.rsplit(".", 1)[0] if "." in module else module
        _add_package_score(
            package_scores,
            package_reasons,
            package=package,
            points=5.0,
            reason=f"module `{module}` maps to changed file `{module_path.as_posix()}`",
        )

    for changed in changed_files:
        if changed.parts and changed.parts[0] == "src" and len(changed.parts) > 2:
            package_parts = [part for part in changed.parts[1:-1] if part]
            for index in range(1, len(package_parts) + 1):
                package = ".".join(package_parts[:index])
                points = 3.0 if index == len(package_parts) else 1.5
                _add_package_score(
                    package_scores,
                    package_reasons,
                    package=package,
                    points=points,
                    reason=f"near changed package directory `{changed.parent.as_posix()}`",
                )
        elif changed.suffix == ".py" and changed.parent.parts:
            package = ".".join(changed.parent.parts)
            _add_package_score(
                package_scores,
                package_reasons,
                package=package,
                points=2.0,
                reason=f"near changed Python directory `{changed.parent.as_posix()}`",
            )

    packages: list[dict[str, Any]] = []
    for package, score in package_scores.items():
        if score <= 0:
            continue
        packages.append(
            {
                "package": package,
                "score": round(score, 2),
                "reasons": _dedupe_keep_order(package_reasons[package]),
            }
        )

    packages.sort(key=lambda item: (-float(item["score"]), str(item["package"])))

    return {"tests": tests, "packages": packages}
