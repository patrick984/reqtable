from __future__ import annotations

import shutil
import subprocess
import unittest

from reqtable import html_report

REPORT_JS = "\n".join(
    [html_report.JS]
    + [value for name, value in vars(html_report).items() if name.endswith("_JS")]
)

NEEDS_NODE = unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)


def js_function(name: str, source: str = REPORT_JS) -> str:
    """Return one top-level `function name(...)` declaration from report JS."""
    start = source.index(f"function {name}(")
    depth, index, seen = 0, source.index("){", start) + 1, False
    while True:
        char = source[index]
        if char == "{":
            depth, seen = depth + 1, True
        elif char == "}":
            depth -= 1
            if seen and depth == 0:
                return source[start : index + 1]
        index += 1


def run_node(code: str, env: dict[str, str] | None = None) -> str:
    import os

    result = subprocess.run(
        ["node"],
        input='const assert=require("node:assert/strict");\n' + code,
        text=True,
        capture_output=True,
        env={**os.environ, **(env or {})},
    )
    if result.returncode:
        raise AssertionError(result.stderr or result.stdout)
    return result.stdout
