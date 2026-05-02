from __future__ import annotations

import ast
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Sequence

import networkx as nx

_EXCLUDED_DIR_NAMES = {".git", ".venv", "venv", "__pycache__", "build", "dist"}


@dataclass(slots=True)
class ImpactMap:
    repo_root: Path
    changed_files: list[str]
    python_changed_files: list[str]
    non_python_changed_files: list[str]
    impacted_modules: list[str]
    impacted_functions: list[str]
    dependency_graph: nx.DiGraph
    call_graph: nx.DiGraph
    module_to_file: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "repo_root": self.repo_root.as_posix(),
            "changed_files": list(self.changed_files),
            "python_changed_files": list(self.python_changed_files),
            "non_python_changed_files": list(self.non_python_changed_files),
            "impacted_modules": list(self.impacted_modules),
            "impacted_functions": list(self.impacted_functions),
            "module_to_file": dict(sorted(self.module_to_file.items())),
            "dependency_graph": {
                "nodes": sorted(str(node) for node in self.dependency_graph.nodes),
                "edges": sorted(
                    (str(source), str(target)) for source, target in self.dependency_graph.edges
                ),
            },
            "call_graph": {
                "nodes": sorted(str(node) for node in self.call_graph.nodes),
                "edges": sorted((str(source), str(target)) for source, target in self.call_graph.edges),
            },
        }


def resolve_changed_files(
    repo_root: Path,
    *,
    base: str | None = None,
    head: str | None = None,
    changed_files: Sequence[str] | None = None,
) -> list[str]:
    repo_root = _validate_repo_root(repo_root)
    using_refs = base is not None or head is not None
    using_list = changed_files is not None

    if using_list and using_refs:
        raise ValueError("Provide either changed_files or both base/head, not both.")

    if using_refs and (base is None or head is None):
        raise ValueError("Both base and head must be provided together.")

    if not using_list and not using_refs:
        raise ValueError("Provide changed_files or both base and head.")

    if using_list:
        if not changed_files:
            raise ValueError("changed_files must contain at least one path.")
        normalized = [_normalize_repo_relative_path(repo_root, path) for path in changed_files]
        return _dedupe_preserve_order(normalized)

    command = ["git", "-C", str(repo_root), "diff", "--name-only", str(base), str(head)]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown git error"
        raise ValueError(f"Failed to resolve changed files from git diff: {detail}")

    names = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    normalized = [_normalize_repo_relative_path(repo_root, name) for name in names]
    return _dedupe_preserve_order(normalized)


def build_impact_map(repo_root: Path, changed_files: Sequence[str]) -> ImpactMap:
    repo_root = _validate_repo_root(repo_root)
    if not changed_files:
        raise ValueError("changed_files must contain at least one path.")

    normalized_changed_files = _dedupe_preserve_order(
        [_normalize_repo_relative_path(repo_root, path) for path in changed_files]
    )
    python_changed_files = sorted(path for path in normalized_changed_files if path.endswith(".py"))
    non_python_changed_files = sorted(
        path for path in normalized_changed_files if not path.endswith(".py")
    )

    dependency_graph, call_graph, module_to_file, module_to_functions = _analyze_repository(repo_root)
    file_to_module = {file_path: module for module, file_path in module_to_file.items()}

    changed_modules: set[str] = set()
    for path in python_changed_files:
        module = file_to_module.get(path)
        if module is None:
            module = _infer_module_name(repo_root, repo_root / Path(path))
        changed_modules.add(module)
        dependency_graph.add_node(module)

    impacted_modules: set[str] = set(changed_modules)
    reverse_dependency_graph = dependency_graph.reverse(copy=False)
    for module in changed_modules:
        if module in reverse_dependency_graph:
            impacted_modules.update(nx.descendants(reverse_dependency_graph, module))

    impacted_functions: set[str] = set()
    for module in impacted_modules:
        impacted_functions.update(module_to_functions.get(module, set()))

    seed_functions = list(impacted_functions)
    for function in seed_functions:
        if function in call_graph:
            impacted_functions.update(call_graph.successors(function))
            impacted_functions.update(call_graph.predecessors(function))

    return ImpactMap(
        repo_root=repo_root,
        changed_files=normalized_changed_files,
        python_changed_files=python_changed_files,
        non_python_changed_files=non_python_changed_files,
        impacted_modules=sorted(impacted_modules),
        impacted_functions=sorted(impacted_functions),
        dependency_graph=dependency_graph,
        call_graph=call_graph,
        module_to_file=dict(sorted(module_to_file.items())),
    )


def _validate_repo_root(repo_root: Path) -> Path:
    resolved = repo_root.expanduser().resolve()
    if not resolved.exists() or not resolved.is_dir():
        raise ValueError(f"repo_root must be an existing directory: {repo_root}")
    return resolved


def _normalize_repo_relative_path(repo_root: Path, path: str) -> str:
    if not path or not path.strip():
        raise ValueError("Changed file paths must be non-empty strings.")

    cleaned = path.strip().replace("\\", "/")
    candidate = Path(cleaned)
    if candidate.is_absolute():
        absolute = candidate.resolve()
    else:
        absolute = (repo_root / candidate).resolve()

    try:
        relative = absolute.relative_to(repo_root)
    except ValueError as exc:
        raise ValueError(f"Path '{path}' is outside repository root '{repo_root}'.") from exc

    return PurePosixPath(relative.as_posix()).as_posix()


def _dedupe_preserve_order(values: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        deduped.append(value)
    return deduped


def _iter_python_files(repo_root: Path) -> list[Path]:
    python_files: list[Path] = []
    for current_root, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = [
            name
            for name in dirnames
            if name not in _EXCLUDED_DIR_NAMES and not name.endswith(".egg-info")
        ]
        for filename in filenames:
            if filename.endswith(".py"):
                python_files.append(Path(current_root) / filename)
    return sorted(python_files)


def _infer_module_name(repo_root: Path, file_path: Path) -> str:
    relative = file_path.relative_to(repo_root)
    parts = list(relative.parts)
    if parts and parts[0] == "src" and len(parts) > 1:
        parts = parts[1:]

    if not parts:
        return file_path.stem

    if parts[-1] == "__init__.py":
        module_parts = parts[:-1]
    else:
        module_parts = [*parts[:-1], Path(parts[-1]).stem]

    sanitized = [part for part in module_parts if part]
    if not sanitized:
        return file_path.stem
    return ".".join(sanitized)


def _analyze_repository(
    repo_root: Path,
) -> tuple[nx.DiGraph, nx.DiGraph, dict[str, str], dict[str, set[str]]]:
    dependency_graph = nx.DiGraph()
    call_graph = nx.DiGraph()
    module_to_file: dict[str, str] = {}
    module_to_functions: dict[str, set[str]] = {}

    for file_path in _iter_python_files(repo_root):
        module = _infer_module_name(repo_root, file_path)
        relative_path = file_path.relative_to(repo_root).as_posix()

        module_to_file[module] = relative_path
        dependency_graph.add_node(module)

        try:
            source = file_path.read_text(encoding="utf-8")
            syntax_tree = ast.parse(source, filename=relative_path)
        except (UnicodeDecodeError, OSError, SyntaxError) as exc:
            raise ValueError(f"Failed to parse Python file '{relative_path}': {exc}") from exc

        for imported_module in _extract_imports(module, file_path, syntax_tree):
            if imported_module and imported_module != module:
                dependency_graph.add_edge(module, imported_module)

        visitor = _CallVisitor(module)
        visitor.visit(syntax_tree)

        local_lookup = _build_local_function_lookup(module, visitor.function_defs)
        module_to_functions[module] = set(visitor.function_defs)
        call_graph.add_nodes_from(visitor.function_defs)

        for caller, raw_callee in visitor.raw_edges:
            callee = _normalize_callee_symbol(module, caller, raw_callee, local_lookup)
            call_graph.add_edge(caller, callee)

    return dependency_graph, call_graph, module_to_file, module_to_functions


def _extract_imports(module: str, file_path: Path, tree: ast.AST) -> set[str]:
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module is not None:
                base_target = _resolve_from_import(module, file_path, node, None)
                if base_target:
                    imports.add(base_target)
                    for alias in node.names:
                        if alias.name != "*":
                            imports.add(f"{base_target}.{alias.name}")
            else:
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    target = _resolve_from_import(module, file_path, node, alias.name)
                    if target:
                        imports.add(target)
    return imports


def _resolve_from_import(
    current_module: str,
    file_path: Path,
    node: ast.ImportFrom,
    alias_name: str | None,
) -> str | None:
    module_parts = current_module.split(".") if current_module else []
    is_package = file_path.name == "__init__.py"
    package_parts = module_parts if is_package else module_parts[:-1]

    if node.level > 0:
        keep_count = max(0, len(package_parts) - (node.level - 1))
        base_parts = package_parts[:keep_count]
    else:
        base_parts = []

    if node.module:
        suffix = [part for part in node.module.split(".") if part]
        parts = [*base_parts, *suffix] if node.level > 0 else suffix
        return ".".join(parts)

    if alias_name is None:
        return ".".join(base_parts) if base_parts else None

    suffix = [part for part in alias_name.split(".") if part]
    return ".".join([*base_parts, *suffix]) if base_parts or suffix else None


def _extract_callable_symbol(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _extract_callable_symbol(node.value)
        if base:
            return f"{base}.{node.attr}"
        return node.attr
    return None


class _CallVisitor(ast.NodeVisitor):
    def __init__(self, module_name: str) -> None:
        self.module_name = module_name
        self.qualifier_stack: list[str] = []
        self.function_stack: list[str] = []
        self.function_defs: set[str] = set()
        self.raw_edges: list[tuple[str, str]] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.qualifier_stack.append(node.name)
        self.generic_visit(node)
        self.qualifier_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function_like(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function_like(node)

    def visit_Call(self, node: ast.Call) -> None:
        if self.function_stack:
            callee = _extract_callable_symbol(node.func)
            if callee:
                self.raw_edges.append((self.function_stack[-1], callee))
        self.generic_visit(node)

    def _visit_function_like(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualified_name = ".".join([*self.qualifier_stack, node.name])
        function_symbol = (
            f"{self.module_name}.{qualified_name}" if self.module_name else qualified_name
        )

        self.function_defs.add(function_symbol)
        self.qualifier_stack.append(node.name)
        self.function_stack.append(function_symbol)
        self.generic_visit(node)
        self.function_stack.pop()
        self.qualifier_stack.pop()


def _build_local_function_lookup(module: str, function_defs: set[str]) -> dict[str, str]:
    lookup: dict[str, str] = {}
    prefix = f"{module}." if module else ""

    for function_symbol in function_defs:
        local_name = (
            function_symbol[len(prefix) :]
            if prefix and function_symbol.startswith(prefix)
            else function_symbol
        )
        lookup.setdefault(local_name, function_symbol)
        lookup.setdefault(local_name.split(".")[-1], function_symbol)

    return lookup


def _strip_module_prefix(symbol: str, module: str) -> str:
    prefix = f"{module}." if module else ""
    if prefix and symbol.startswith(prefix):
        return symbol[len(prefix) :]
    return symbol


def _normalize_callee_symbol(
    module: str,
    caller_symbol: str,
    raw_callee: str,
    local_lookup: dict[str, str],
) -> str:
    if raw_callee in local_lookup:
        return local_lookup[raw_callee]

    if raw_callee.startswith("self.") or raw_callee.startswith("cls."):
        method_name = raw_callee.split(".", 1)[1]
        caller_local = _strip_module_prefix(caller_symbol, module)
        caller_parts = caller_local.split(".")
        if len(caller_parts) >= 2:
            class_scope = ".".join(caller_parts[:-1])
            candidate = f"{class_scope}.{method_name}" if class_scope else method_name
            if candidate in local_lookup:
                return local_lookup[candidate]
            if method_name in local_lookup:
                return local_lookup[method_name]

    if "." not in raw_callee and raw_callee in local_lookup:
        return local_lookup[raw_callee]

    return raw_callee


__all__ = ["ImpactMap", "build_impact_map", "resolve_changed_files"]
