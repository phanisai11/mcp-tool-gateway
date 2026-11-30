# mcp-tool-gateway

A self-contained **Model Context Protocol (MCP)** implementation — a stdio JSON-RPC server exposing tools, plus a client that spawns and calls it. Both sides of the protocol, with security engineering built in.

Built as an FDE portfolio project demonstrating MCP fluency — the standard for connecting LLM agents to tools.

## What it implements

| MCP method | Status |
|---|---|
| `initialize` / `notifications/initialized` | ✅ |
| `ping` | ✅ |
| `tools/list` | ✅ |
| `tools/call` | ✅ |
| `resources/list` `resources/read` | ✅ |
| `prompts/list` `prompts/get` | ✅ |
| `resources/*`, `prompts/*`, SSE/HTTP | documented extension points |

## The 4 tools

- **calculator** — AST-whitelist arithmetic; rejects `__import__`, `open()`, comprehensions
- **get_time** — UTC timestamp
- **read_file** — sandboxed to `data/`; path traversal blocked
- **data_stats** — directory listing

## Quickstart

```bash
# live demo: client spawns server over real stdio
PYTHONPATH=src python3 -m mcp_gateway.client

# raw server (JSON-RPC lines on stdin)
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
  | PYTHONPATH=src python3 -m mcp_gateway.server

# tests
PYTHONPATH=src pytest tests/ -v    # 25 tests
```

## Why it's more than a toy

- **Protocol-correct**: JSON-RPC 2.0 framing, notification semantics (no response), error codes (-32700/-32601)
- **Client + server**: demonstrates both sides of MCP, not just one
- **Security-first tools**: calculator uses `ast` whitelist (no `eval`); file reader enforces sandbox root
- **Full MCP surface**: tools + resources + prompts — not just the tool path
- **Hermetic tests**: subprocess stdio roundtrip is a real integration test

## Repo layout

```
├── docs/  BRD.md · PRD.md · TDD.md
├── src/mcp_gateway/
│   ├── tools.py    registry + 4 tool impls + sandbox/AST guards
│   ├── server.py   JSON-RPC dispatch + stdio loop
│   └── client.py   McpClient (subprocess | in-process) + demo
├── tests/test_mcp.py   (25 tests)
├── data/notes.txt      sandbox fixture
└── examples/
```

## Production mapping

| Demo | Production |
|---|---|
| stdio transport | stdio / SSE / streamable-HTTP |
| 4 toy tools | real tools: DB query, HTTP APIs, k8s, Jira |
| no auth | OAuth 2.1 / bearer per MCP auth spec |
| sandboxed read_file | per-tool permission scopes + audit log |
