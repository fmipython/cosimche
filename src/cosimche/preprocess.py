"""Strip shared boilerplate and extract --focus definitions."""

from __future__ import annotations

import ast
from collections.abc import Collection


def strip_boilerplate(source: str, ignore_classes: Collection[str]) -> tuple[str, ast.Module | None, str | None]:
    """Drop imports, __main__ blocks and ignored classes. Returns (source, tree, parse_error)."""
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        # Newer syntax than the running interpreter, or a genuinely broken file.
        return source, None, f"{error.msg} (line {error.lineno})"

    kept = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.If) and "__main__" in ast.unparse(node.test):
            continue
        if isinstance(node, ast.ClassDef) and node.name in ignore_classes:
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue  # module docstring / commented-out code in a string
        kept.append(node)
    tree.body = kept
    # ast.unparse normalises formatting (quotes, spacing, line breaks) and drops comments.
    return ast.unparse(tree), tree, None


def focus_source(tree: ast.Module | None, names: Collection[str]) -> str | None:
    if tree is None or not names:
        return None
    nodes = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
    return ast.unparse(nodes) if nodes else None
