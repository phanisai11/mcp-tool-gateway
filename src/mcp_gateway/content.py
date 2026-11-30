"""MCP resources and prompt templates — the non-tool primitives.

Resources: read-only data the client can subscribe to (config, docs).
Prompts: parameterized message templates the server offers the LLM.
"""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent.parent / "data"

# -- resources ---------------------------------------------------------------
RESOURCES = {
    "config://server/info": {
        "name": "server-info",
        "description": "Gateway configuration and capabilities.",
        "mimeType": "application/json",
        "fn": lambda: json.dumps({
            "server": "mcp-tool-gateway",
            "protocolVersion": "2024-11-05",
            "sandboxRoot": str(DATA),
            "tools": ["calculator", "get_time", "read_file", "data_stats"],
        }, indent=2)},
    "docs://tools/overview": {
        "name": "tools-overview",
        "description": "Human-readable catalog of available tools and their "
                       "sandbox limits.",
        "mimeType": "text/markdown",
        "fn": lambda: """# Tool Gateway Overview

| Tool | Purpose | Limits |
|---|---|---|
| `calculator` | Arithmetic via AST whitelist | no names/attrs, exponent ≤ 1024 |
| `get_time` | UTC clock | — |
| `read_file` | Read sandboxed files | confined to `data/`, ≤ max_bytes |
| `data_stats` | List sandbox files | — |

All calls return MCP `content[]` blocks; failures set `isError: true`.
"""},
}

# -- prompts -----------------------------------------------------------------
PROMPTS = {
    "triage-log": {
        "description": "Ask the model to triage a log excerpt using the "
                       "gateway's tools.",
        "arguments": [
            {"name": "log_excerpt", "description": "Raw log lines to analyze",
             "required": True},
            {"name": "focus", "description": "Optional area to emphasize",
             "required": False}],
        "fn": lambda a: [
            {"role": "user", "content": {"type": "text", "text": (
                "Triage this log excerpt. Use the calculator for any rate "
                "math, get_time for time context, and read_file only for "
                f"paths inside the sandbox. Focus: {a.get('focus', 'errors')}.\n\n"
                f"```\n{a.get('log_excerpt', '')}\n```")}}]},
    "code-review": {
        "description": "Structured review of a diff or snippet.",
        "arguments": [
            {"name": "diff", "description": "Code diff or snippet to review",
             "required": True}],
        "fn": lambda a: [
            {"role": "user", "content": {"type": "text", "text": (
                "Review this change for correctness, security, and "
                "operability. Cite line-level issues.\n\n```diff\n"
                f"{a.get('diff', '')}\n```")}}]},
}
