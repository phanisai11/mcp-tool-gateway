import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from mcp_gateway.server import handle
from mcp_gateway.tools import calculator, read_file, ToolError


def rpc(method, params=None, id_=1):
    return handle({"jsonrpc": "2.0", "id": id_, "method": method,
                   "params": params or {}})


# -- protocol ---------------------------------------------------------------
def test_initialize():
    r = rpc("initialize", {"protocolVersion": "2024-11-05",
                           "capabilities": {}, "clientInfo": {}})
    assert r["result"]["serverInfo"]["name"] == "mcp-tool-gateway"
    caps = r["result"]["capabilities"]
    assert {"tools", "resources", "prompts"} <= set(caps)


def test_notification_no_response():
    assert handle({"jsonrpc": "2.0",
                   "method": "notifications/initialized"}) is None


def test_ping():
    assert rpc("ping") == {"jsonrpc": "2.0", "id": 1, "result": {}}


def test_unknown_method():
    r = rpc("bogus/method")
    assert r["error"]["code"] == -32601


def test_tools_list():
    r = rpc("tools/list")
    names = {t["name"] for t in r["result"]["tools"]}
    assert {"calculator", "get_time", "read_file", "data_stats"} <= names
    for t in r["result"]["tools"]:
        assert "inputSchema" in t and "description" in t


# -- tools/call ---------------------------------------------------------------
def test_calculator_call():
    r = rpc("tools/call", {"name": "calculator",
                           "arguments": {"expression": "2+3*4"}})
    res = r["result"]
    assert res["isError"] is False
    assert res["content"][0]["text"] == "14"


def test_unknown_tool_is_error_result():
    r = rpc("tools/call", {"name": "nope", "arguments": {}})
    assert r["result"]["isError"] is True
    assert "unknown tool" in r["result"]["content"][0]["text"]


def test_missing_required_arg():
    r = rpc("tools/call", {"name": "read_file", "arguments": {}})
    assert r["result"]["isError"] is True
    assert "missing required" in r["result"]["content"][0]["text"]


def test_tool_error_is_structured():
    r = rpc("tools/call", {"name": "calculator",
                           "arguments": {"expression": "1/0"}})
    assert r["result"]["isError"] is True
    assert "division by zero" in r["result"]["content"][0]["text"]


# -- calculator security ------------------------------------------------------
@pytest.mark.parametrize("expr", [
    "__import__('os').system('id')",
    "open('/etc/passwd').read()",
    "[x for x in range(10)]",
    "lambda: 1",
])
def test_calculator_rejects_non_arithmetic(expr):
    with pytest.raises(ToolError):
        calculator(expr)


def test_calculator_precedence():
    assert calculator("2+3*4") == "14"
    assert calculator("(2+3)*4") == "20"
    assert calculator("10//3") == "3"
    assert calculator("2**8") == "256"


# -- read_file sandbox ---------------------------------------------------------
def test_read_file_sandbox_allows_data_dir():
    out = read_file("notes.txt")
    assert "demo data file" in out


def test_read_file_blocks_escape():
    with pytest.raises(ToolError, match="sandbox"):
        read_file("../../../etc/passwd")
    with pytest.raises(ToolError, match="sandbox"):
        read_file("/etc/passwd")


def test_read_file_missing():
    with pytest.raises(ToolError, match="not found"):
        read_file("nope.txt")


# -- resources -----------------------------------------------------------------
def test_resources_list():
    r = rpc("resources/list")
    uris = {x["uri"] for x in r["result"]["resources"]}
    assert "config://server/info" in uris
    assert "docs://tools/overview" in uris
    for x in r["result"]["resources"]:
        assert {"uri", "name", "mimeType"} <= set(x)


def test_resources_read():
    r = rpc("resources/read", {"uri": "config://server/info"})
    contents = r["result"]["contents"]
    assert contents[0]["mimeType"] == "application/json"
    cfg = json.loads(contents[0]["text"])
    assert cfg["server"] == "mcp-tool-gateway"


def test_resources_read_unknown_uri():
    r = rpc("resources/read", {"uri": "file:///etc/passwd"})
    assert r["result"]["contents"] == []


# -- prompts -------------------------------------------------------------------
def test_prompts_list():
    r = rpc("prompts/list")
    names = {p["name"] for p in r["result"]["prompts"]}
    assert {"triage-log", "code-review"} <= names


def test_prompts_get_renders_arguments():
    r = rpc("prompts/get", {"name": "triage-log",
                            "arguments": {"log_excerpt": "boom",
                                          "focus": "crashes"}})
    msgs = r["result"]["messages"]
    assert msgs[0]["role"] == "user"
    assert "boom" in msgs[0]["content"]["text"]
    assert "crashes" in msgs[0]["content"]["text"]


def test_prompts_get_missing_required_arg():
    r = rpc("prompts/get", {"name": "triage-log", "arguments": {}})
    assert r["result"]["messages"] == []


def test_prompts_get_unknown():
    r = rpc("prompts/get", {"name": "nope"})
    assert r["result"]["messages"] == []


# -- stdio server smoke ---------------------------------------------------------
def test_stdio_roundtrip():
    """Real subprocess: server over stdio pipes."""
    import subprocess, sys, os
    env = dict(os.environ, PYTHONPATH=str(
        Path(__file__).parent.parent / "src"))
    proc = subprocess.Popen(
        [sys.executable, "-m", "mcp_gateway.server"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, env=env)
    try:
        proc.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
             "params": {"name": "calculator",
                        "arguments": {"expression": "6*7"}}}) + "\n")
        proc.stdin.flush()
        resp = json.loads(proc.stdout.readline())
        assert resp["result"]["content"][0]["text"] == "42"
    finally:
        proc.terminate()
