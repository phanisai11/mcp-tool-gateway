"""Minimal MCP (Model Context Protocol) server — JSON-RPC 2.0 over stdio.

Implements the core MCP surface:
  initialize · notifications/initialized · ping
  tools/list · tools/call
  resources/list · resources/read
  prompts/list · prompts/get
Framing: newline-delimited JSON (MCP stdio transport).
"""
from __future__ import annotations

import json
import sys
from typing import Any

from .content import PROMPTS, RESOURCES
from .tools import TOOLS, ToolError

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "mcp-tool-gateway", "version": "0.1.0"}


def _result(id_: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _error(id_: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": id_,
            "error": {"code": code, "message": message}}


def _tool_list() -> dict:
    return {"tools": [
        {"name": name, "description": spec["description"],
         "inputSchema": spec["inputSchema"]}
        for name, spec in TOOLS.items()]}


def _tool_call(params: dict) -> dict:
    name = params.get("name")
    args = params.get("arguments") or {}
    spec = TOOLS.get(name)
    if not spec:
        return {"content": [{"type": "text",
                             "text": f"unknown tool: {name}"}],
                "isError": True}
    # required-arg check
    required = spec["inputSchema"].get("required", [])
    missing = [r for r in required if r not in args]
    if missing:
        return {"content": [{"type": "text",
                             "text": f"missing required args: {missing}"}],
                "isError": True}
    try:
        out = spec["fn"](**args)
        return {"content": [{"type": "text", "text": str(out)}],
                "isError": False}
    except ToolError as e:
        return {"content": [{"type": "text", "text": f"tool error: {e}"}],
                "isError": True}
    except Exception as e:  # noqa: BLE001
        return {"content": [{"type": "text",
                             "text": f"internal error: {e}"}],
                "isError": True}


def _resource_list() -> dict:
    return {"resources": [
        {"uri": uri, "name": r["name"], "description": r["description"],
         "mimeType": r["mimeType"]}
        for uri, r in RESOURCES.items()]}


def _resource_read(params: dict) -> dict:
    uri = params.get("uri")
    r = RESOURCES.get(uri)
    if not r:
        return {"contents": [], "isError": True}
    return {"contents": [{"uri": uri, "mimeType": r["mimeType"],
                          "text": r["fn"]()}]}


def _prompt_list() -> dict:
    return {"prompts": [
        {"name": name, "description": p["description"],
         "arguments": p["arguments"]}
        for name, p in PROMPTS.items()]}


def _prompt_get(params: dict) -> dict:
    p = PROMPTS.get(params.get("name"))
    if not p:
        return {"description": "", "messages": []}
    args = params.get("arguments") or {}
    missing = [a["name"] for a in p["arguments"]
               if a.get("required") and a["name"] not in args]
    if missing:
        return {"description": p["description"], "messages": []}
    return {"description": p["description"], "messages": p["fn"](args)}


def handle(request: dict) -> dict | None:
    """Dispatch one JSON-RPC request. Returns response dict, or None for
    notifications (which get no response per JSON-RPC)."""
    method = request.get("method")
    id_ = request.get("id")
    params = request.get("params") or {}

    if method is None:
        return _error(id_, -32600, "invalid request: missing method")

    # notifications — no id, no response
    if id_ is None:
        return None

    if method == "initialize":
        return _result(id_, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
            "serverInfo": SERVER_INFO})
    if method == "ping":
        return _result(id_, {})
    if method == "tools/list":
        return _result(id_, _tool_list())
    if method == "tools/call":
        return _result(id_, _tool_call(params))
    if method == "resources/list":
        return _result(id_, _resource_list())
    if method == "resources/read":
        return _result(id_, _resource_read(params))
    if method == "prompts/list":
        return _result(id_, _prompt_list())
    if method == "prompts/get":
        return _result(id_, _prompt_get(params))
    return _error(id_, -32601, f"method not found: {method}")


def serve(inp=None, out=None) -> None:
    """stdio loop: read JSON-RPC lines, write responses."""
    inp = inp or sys.stdin
    out = out or sys.stdout
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            out.write(json.dumps(_error(None, -32700, "parse error")) + "\n")
            out.flush()
            continue
        resp = handle(req)
        if resp is not None:
            out.write(json.dumps(resp) + "\n")
            out.flush()


def main() -> int:
    serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
