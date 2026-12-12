"""Count application source lines, excluding comments and docstrings."""

import ast
import tokenize
from pathlib import Path


def count(path):
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    docstrings = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                value = node.body[0].value
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    docstrings.update(range(value.lineno, value.end_lineno + 1))
    with path.open("rb") as handle:
        comments = {
            token.start[0]
            for token in tokenize.tokenize(handle.readline)
            if token.type == tokenize.COMMENT
        }
    effective = sum(
        bool(line.strip())
        and index not in docstrings
        and not (index in comments and line.lstrip().startswith("#"))
        for index, line in enumerate(lines, 1)
    )
    return len(lines), effective


def main():
    totals = [0, 0]
    for path in sorted(Path("hezhang").glob("*.py")):
        physical, effective = count(path)
        totals[0] += physical
        totals[1] += effective
        print(f"{path}: physical={physical}, effective={effective}")
    print(f"TOTAL: physical={totals[0]}, effective={totals[1]}")
    print("Scope: hezhang/*.py only; tests, tools, UI generators excluded.")
    print("SQL schema and multiline SQL/CLI strings count as application source.")
    if totals[1] <= 1500:
        raise SystemExit("Effective source must exceed 1500 lines")


if __name__ == "__main__":
    main()
