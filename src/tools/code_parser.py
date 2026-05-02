"""Code parsing and AST analysis tools."""

import ast
import re
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class CodeMetrics:
    filepath: str
    lines: int = 0
    functions: int = 0
    classes: int = 0
    complexity: int = 0
    imports: list[str] = field(default_factory=list)
    docstring_coverage: float = 0.0


def parse_file(filepath: str | Path) -> CodeMetrics | None:
    """Parse a source file and extract code metrics."""
    path = Path(filepath)
    if not path.exists() or path.suffix != ".py":
        return None

    content = path.read_text(encoding="utf-8", errors="ignore")
    lines = content.splitlines()

    metrics = CodeMetrics(
        filepath=str(path),
        lines=len(lines),
    )

    try:
        tree = ast.parse(content)
    except SyntaxError:
        return metrics

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            metrics.functions += 1
            if ast.get_docstring(node):
                metrics.docstring_coverage += 1
            metrics.complexity += _cyclomatic_complexity(node)
        elif isinstance(node, ast.ClassDef):
            metrics.classes += 1
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                metrics.imports.extend(alias.name for alias in node.names)
            elif node.module:
                metrics.imports.append(node.module)

    if metrics.functions > 0:
        metrics.docstring_coverage = round(
            metrics.docstring_coverage / metrics.functions * 100, 1
        )

    return metrics


def _cyclomatic_complexity(func_node: ast.FunctionDef) -> int:
    """Calculate cyclomatic complexity for a function."""
    complexity = 1
    for node in ast.walk(func_node):
        if isinstance(node, (ast.If, ast.While, ast.For, ast.ExceptHandler)):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += len(node.values) - 1
    return complexity


def find_files(target_dir: str | Path, patterns: list[str] | None = None) -> list[Path]:
    """Recursively find source files matching patterns."""
    if patterns is None:
        patterns = [".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java"]

    exclude_dirs = {"__pycache__", "node_modules", ".git", "venv", ".venv", "dist", "build", ".tox"}
    target = Path(target_dir)
    files = []

    for pattern in patterns:
        for f in target.rglob(f"*{pattern}"):
            if not any(ex in f.parts for ex in exclude_dirs):
                files.append(f)

    return sorted(files)


def build_code_map(files: list[Path]) -> dict:
    """Build a codebase map with file-level metadata."""
    code_map = {}
    for f in files:
        metrics = parse_file(f)
        if metrics:
            code_map[str(f)] = {
                "lines": metrics.lines,
                "functions": metrics.functions,
                "classes": metrics.classes,
                "complexity": metrics.complexity,
                "imports": metrics.imports[:30],
            }
    return code_map
