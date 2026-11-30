"""MCP client: spawns the stdio server and calls tools.

Two modes:
  - subprocess mode: real stdio JSON-RPC to `python -m mcp_gateway.server`
  - in-process mode: pass a handle() function for tests
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Optional

SERVER_MODULE = "mcp_gateway.server"
SRC = Path(__file__).resolve().parent.parent


class McpClient:
    def __init__(self, server_cmd: Optional[list[str]] = None,
                 handler: Optional[Callable[[dict], dict]] = None):
        self._handler = handler
        self._proc: Optional[subprocess.Popen] = None
        self._id = 0
        if handler is None:
            cmd = server_cmd or [sys.executable, "-m", SERVER_MODULE]
            env = {"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}
            self._proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True, env=env)

    def _next_id(self) -> int:
        self._id += 1
        return self._id

    def _request(self, method: str, params: dict = None) -> dict:
        if self._handler is not None:
            return self._handler({"jsonrpc": "2.0", "id": self._next_id(),
                                  "method": method, "params": params or {}})
        req = {"jsonrpc": "2.0", "id": self._next_id(),
               "method": method, "params": params or {}}
        self._proc.stdin.write(json.dumps(req) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        if not line:
            raise RuntimeError("server closed stdout")
        return json.loads(line)

    def _notify(self, method: str, params: dict = None) -> None:
        note = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if self._handler is not None:
            self._handler(note)
        else:
            self._proc.stdin.write(json.dumps(note) + "\n")
            self._proc.stdin.flush()

    # -- MCP lifecycle ------------------------------------------------------
    def initialize(self) -> dict:
        return self._request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "demo-client", "version": "0.1.0"}})

    def connect(self) -> dict:
        init = self.initialize()
        self._notify("notifications/initialized")
        return init

    def list_tools(self) -> list[dict]:
        return self._request("tools/list")["result"]["tools"]

    def call_tool(self, name: str, arguments: dict = None) -> dict:
        return self._request("tools/call",
                             {"name": name, "arguments": arguments or {}})

    def tool_text(self, name: str, arguments: dict = None) -> str:
        res = self.call_tool(name, arguments)["result"]
        return "\n".join(c.get("text", "") for c in res.get("content", []))

    def list_resources(self) -> list[dict]:
        return self._request("resources/list")["result"]["resources"]

    def read_resource(self, uri: str) -> dict:
        return self._request("resources/read", {"uri": uri})["result"]

    def list_prompts(self) -> list[dict]:
        return self._request("prompts/list")["result"]["prompts"]

    def get_prompt(self, name: str, arguments: dict = None) -> dict:
        return self._request("prompts/get",
                             {"name": name, "arguments": arguments or {}})["result"]

    def close(self) -> None:
        if self._proc:
            self._proc.terminate()
            self._proc.wait(timeout=5)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def demo() -> int:
    "`python -m mcp_gateway.client` — end-to-end demo over real stdio."""
    with McpClient() as c:
        init = c.connect()
        print(f"connected: {init['result']['serverInfo']}")
        tools = c.list_tools()
        print(f"tools: {[t['name'] for t in tools]}")
        print(f"calc(2+3*4) = {c.tool_text('calculator', {'expression': '2+3*4'})}")
        print(f"time = {c.tool_text('get_time')}")
        print(f"stats = {c.tool_text('data_stats')}")
        try:
            c.call_tool("read_file", {"path": "../../../etc/passwd"})
        except Exception as e:
            print(f"sandbox test: {e}")
        bad = c.call_tool("calculator", {"expression": "__import__('os').system('id')"})
        print(f"unsafe expr → isError={bad['result']['isError']}: "
              f"{bad['result']['content'][0]['text'][:60]}")
        print(f"resources: {[r['uri'] for r in c.list_resources()]}")
        doc = c.read_resource("docs://tools/overview")["contents"][0]["text"]
        print(f"resource read: {doc.splitlines()[0]}")
        prompts = c.list_prompts()
        print(f"prompts: {[p['name'] for p in prompts]}")
        msgs = c.get_prompt("triage-log",
                            {"log_excerpt": "ERROR db - connection refused",
                             "focus": "db"})["messages"]
        print(f"prompt → {msgs[0]['role']}: {msgs[0]['content']['text'][:60]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(demo())
