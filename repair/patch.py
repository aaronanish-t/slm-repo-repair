"""Read and replace one function in a source file, and pull code out of model replies."""

from __future__ import annotations

import ast
import re
import textwrap

FENCE = re.compile(r"```[ \t]*(?:python|py)?[ \t]*\n(.*?)```", re.DOTALL | re.IGNORECASE)


class PatchError(ValueError):
    """The reply could not be turned into a valid edit."""


def _find(tree: ast.Module, qualname: str):
    parts = qualname.split(".")
    scope = tree.body
    node = None
    for i, name in enumerate(parts):
        wanted = (ast.ClassDef,) if i < len(parts) - 1 else (ast.FunctionDef, ast.AsyncFunctionDef)
        node = next((n for n in scope if isinstance(n, wanted) and n.name == name), None)
        if node is None:
            raise KeyError(qualname)
        scope = node.body
    return node


def _span(node) -> tuple[int, int]:
    """First and last line (1-based, inclusive) of a function, decorators included."""
    first = min([node.lineno] + [d.lineno for d in node.decorator_list])
    return first, node.end_lineno


def function_source(source: str, qualname: str) -> str:
    """The function's text exactly as in the file (with its indentation)."""
    first, last = _span(_find(ast.parse(source), qualname))
    return "".join(source.splitlines(keepends=True)[first - 1:last])


def extract_function(reply: str, name: str) -> str:
    """The definition of `name` from a model reply, dedented. Raises PatchError."""
    blocks = FENCE.findall(reply) or [reply]
    for block in blocks:
        try:
            tree = ast.parse(textwrap.dedent(block))
        except SyntaxError:
            continue
        code = textwrap.dedent(block)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
                first, last = _span(node)
                lines = code.splitlines(keepends=True)[first - 1:last]
                return textwrap.dedent("".join(lines))
    raise PatchError(f"no valid definition of `{name}` found in the reply")


def replace_function(source: str, qualname: str, new_function: str) -> str:
    """Swap the function `qualname` in `source` for `new_function`, keeping the original indentation."""
    tree = ast.parse(source)
    node = _find(tree, qualname)
    first, last = _span(node)
    lines = source.splitlines(keepends=True)
    indent = re.match(r"[ \t]*", lines[first - 1]).group(0)
    body = textwrap.indent(textwrap.dedent(new_function).rstrip() + "\n", indent, lambda line: line.strip() != "")
    out = "".join(lines[:first - 1]) + body + "".join(lines[last:])
    try:
        new_tree = ast.parse(out)
    except SyntaxError as e:
        raise PatchError(f"the patched file does not parse: {e}") from None
    try:
        _find(new_tree, qualname)
    except KeyError:
        raise PatchError(f"the patch removed `{qualname}`") from None
    return out


def same_code(a: str, b: str) -> bool:
    """True if two function sources have the same AST (formatting and comments ignored)."""
    try:
        return ast.dump(ast.parse(textwrap.dedent(a))) == ast.dump(ast.parse(textwrap.dedent(b)))
    except SyntaxError:
        return False
