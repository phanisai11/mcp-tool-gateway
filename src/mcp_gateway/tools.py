"""MCP tool implementations — deterministic, sandboxed, testable.

Each tool: (arguments: dict) -> str result or raises ToolError.
inputSchema uses JSON Schema subset per MCP spec.
"""
from __future__ import annotations

import ast
import operator
import time
from datetime import datetime, timezone
from pathlib import Path


class ToolError(Exception):
    pass


# -- calculator: safe arithmetic via AST whitelist --------------------------
_ALLOWED_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def calculator(expression: str) -> str:
    """Evaluate arithmetic: + - * / // % ** parentheses, numbers."""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as e:
        raise ToolError(f"parse error: {e}")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPS:
            # guard against exponent DoS (e.g. 9**9**9)
            if isinstance(node.op, ast.Pow):
                right = ev(node.right)
                if isinstance(right, (int, float)) and abs(right) > 1024:
                    raise ToolError("exponent too large")
                return _ALLOWED_OPS[type(node.op)](ev(node.left), right)
            return _ALLOWED_OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPS:
            return _ALLOWED_OPS[type(node.op)](ev(node.operand))
        raise ToolError(f"disallowed construct: {ast.dump(node)[:80]}")

    try:
        return str(ev(tree))
    except ZeroDivisionError:
        raise ToolError("division by zero")


# -- clock -------------------------------------------------------------------
def get_time(tz: str = "UTC") -> str:
    now = datetime.now(timezone.utc)
    return now.isoformat(timespec="seconds") + "Z"


# -- sandboxed file reader ----------------------------------------------------
_ALLOWED_ROOT = Path(__file__).resolve().parent.parent.parent / "data"
_ALLOWED_ROOT.mkdir(exist_ok=True)


def read_file(path: str, max_bytes: int = 4096) -> str:
    """Read a file inside the sandboxed data/ directory only."""
    p = (_ALLOWED_ROOT / path).resolve()
    if not str(p).startswith(str(_ALLOWED_ROOT.resolve())):
        raise ToolError("path escapes sandbox")
    if not p.exists():
        raise ToolError(f"not found: {path}")
    if not p.is_file():
        raise ToolError(f"not a file: {path}")
    data = p.read_bytes()[:max_bytes]
    return data.decode("utf-8", errors="replace")


# -- stats --------------------------------------------------------------------
def data_stats() -> str:
    files = sorted(p.name for p in _ALLOWED_ROOT.iterdir() if p.is_file())
    return f"{len(files)} files: {', '.join(files) or '(empty)'}"


# -- registry -----------------------------------------------------------------
TOOLS = {
    "calculator": {
        "fn": calculator,
        "description": "Evaluate an arithmetic expression safely "
                       "(numbers + - * / // % ** parentheses only).",
        "inputSchema": {
            "type": "object",
            "properties": {"expression": {"type": "string"}},
            "required": ["expression"]}},
    "get_time": {
        "fn": get_time,
        "description": "Return current UTC time in ISO-8601.",
        "inputSchema": {
            "type": "object",
            "properties": {"tz": {"type": "string"}},
            "required": []}},
    "read_file": {
        "fn": read_file,
        "description": "Read a file from the sandboxed data/ directory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "max_bytes": {"type": "integer"}},
            "required": ["path"]}},
    "data_stats": {
        "fn": data_stats,
        "description": "List files in the data directory.",
        "inputSchema": {"type": "object", "properties": {}}},
}
