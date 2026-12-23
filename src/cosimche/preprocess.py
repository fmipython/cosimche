"""Strip shared boilerplate and extract --focus definitions."""

from __future__ import annotations

import ast
from collections.abc import Collection


def strip_boilerplate(source: str, ignore_classes: Collection[str]) -> tuple[str, ast.Module]:
    """Drop the code every student shares: imports, __main__ blocks and ignored classes.

    Top-level strings, comments and formatting differences are removed as well.

    Args:
        source: The Python source of one file.
        ignore_classes: Names of top-level classes to drop.

    Returns:
        (stripped source, its syntax tree).

    Raises:
        SyntaxError: If `source` cannot be parsed.
    """
    tree = ast.parse(source)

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
    return ast.unparse(tree), tree


def focus_source(tree: ast.Module, names: Collection[str]) -> str | None:
    """Extract the source of selected top-level classes and functions.

    Args:
        tree: The syntax tree of one file.
        names: Names of the classes/functions to keep.

    Returns:
        The source of the matching definitions, or None if there are none.
    """
    nodes: list[ast.stmt] = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
    return ast.unparse(ast.Module(body=nodes, type_ignores=[])) if nodes != [] else None
