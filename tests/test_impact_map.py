from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from blastmap.impact_map import build_impact_map, resolve_changed_files


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True)


def test_resolve_changed_files_explicit_paths_and_validation(tmp_path: Path) -> None:
    _write(tmp_path / "src" / "app.py", "print('ok')\n")
    changed = resolve_changed_files(
        tmp_path,
        changed_files=[
            "src/app.py",
            str((tmp_path / "src" / "app.py").resolve()),
            "./src/app.py",
        ],
    )
    assert changed == ["src/app.py"]

    with pytest.raises(ValueError, match="outside repository root"):
        resolve_changed_files(tmp_path, changed_files=["../outside.py"])


def test_resolve_changed_files_from_local_git_refs(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test User")

    _write(tmp_path / "src" / "app.py", "print('v1')\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "v1", "--quiet")

    _write(tmp_path / "src" / "app.py", "print('v2')\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "v2", "--quiet")

    changed = resolve_changed_files(tmp_path, base="HEAD~1", head="HEAD")
    assert changed == ["src/app.py"]


def test_build_impact_map_expands_reverse_dependencies(tmp_path: Path) -> None:
    _write(tmp_path / "src" / "app" / "__init__.py", "")
    _write(tmp_path / "src" / "app" / "b.py", "def f():\n    return 1\n")
    _write(
        tmp_path / "src" / "app" / "a.py",
        "from app.b import f\n\n\ndef g():\n    return f()\n",
    )
    _write(
        tmp_path / "src" / "app" / "c.py",
        "from app import a\n\n\ndef h():\n    return a.g()\n",
    )

    impact = build_impact_map(tmp_path, [str(tmp_path / "src" / "app" / "b.py")]).to_dict()
    assert impact["changed_files"] == ["src/app/b.py"]
    assert {"app.b", "app.a", "app.c"}.issubset(set(impact["impacted_modules"]))
    assert {"app.b.f", "app.a.g", "app.c.h"}.issubset(set(impact["impacted_functions"]))
