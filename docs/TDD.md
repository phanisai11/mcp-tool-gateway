# TDD — MCP Tool Gateway

## 1. Test Strategy

- **Protocol unit tests**: `handle()` directly — no subprocess needed
- **Tool unit tests**: calculator AST whitelist, file sandbox
- **Integration**: real subprocess stdio roundtrip (`python -m mcp_gateway.server`)
- **Adversarial**: injection attempts, path traversal, missing args

## 2. Test Cases

### Protocol (`server.handle`)

| ID | Request | Expected |
|---|---|---|
| TC-1 | `initialize` | result.serverInfo.name == "mcp-tool-gateway", capabilities.tools present |
| TC-2 | `notifications/initialized` (no id) | returns None |
| TC-3 | `ping` | `{}` result |
| TC-4 | `bogus/method` | error code -32601 |
| TC-5 | `tools/list` | ≥4 tools, each with inputSchema+description |

### resources & prompts

| ID | Scenario | Expected |
|---|---|---|
| TC-RES1 | `resources/list` | ≥2 URIs incl. config://server/info; each has uri/name/mimeType |
| TC-RES2 | `resources/read config://server/info` | contents[0].text parses as JSON, server name correct |
| TC-RES3 | `resources/read file:///etc/passwd` | empty contents (no host FS exposure) |
| TC-PRM1 | `prompts/list` | triage-log + code-review with argument schemas |
| TC-PRM2 | `prompts/get triage-log` with args | user message embeds log_excerpt + focus |
| TC-PRM3 | `prompts/get` missing required arg / unknown name | empty messages |

### tools/call

| ID | Call | Expected |
|---|---|---|
| TC-6 | calculator `2+3*4` | isError=false, text="14" |
| TC-7 | unknown tool name | isError=true, "unknown tool" |
| TC-8 | read_file with no args | isError=true, "missing required" |
| TC-9 | calculator `1/0` | isError=true, "division by zero" |

### Calculator security

| ID | Expression | Expected |
|---|---|---|
| TC-10 | `__import__('os').system('id')` | ToolError |
| TC-11 | `open('/etc/passwd').read()` | ToolError |
| TC-12 | `[x for x in range(10)]` | ToolError |
| TC-13 | `lambda: 1` | ToolError |
| TC-14 | `2+3*4`, `(2+3)*4`, `10//3`, `2**8` | 14, 20, 3, 256 |

### File sandbox

| ID | Path | Expected |
|---|---|---|
| TC-15 | `notes.txt` (in data/) | returns content |
| TC-16 | `../../../etc/passwd` | ToolError "sandbox" |
| TC-17 | `/etc/passwd` | ToolError "sandbox" |
| TC-18 | `nope.txt` | ToolError "not found" |

### Stdio integration

| ID | Scenario | Expected |
|---|---|---|
| TC-19 | subprocess: tools/call calculator `6*7` | response text "42" |

## 3. Input → Output Examples

### JSON-RPC session (what `python -m mcp_gateway.client` does)

**Request:**
```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"demo-client","version":"0.1.0"}}}
```

**Response:**
```json
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"mcp-tool-gateway","version":"0.1.0"}}}
```

**Request:**
```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"calculator","arguments":{"expression":"2+3*4"}}}
```

**Response:**
```json
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"14"}],"isError":false}}
```

**Attack:** `tools/call calculator {"expression":"__import__('os').system('id')"}`

**Response:**
```json
{"result":{"content":[{"type":"text","text":"tool error: disallowed construct: Call(...)"}],"isError":true}}
```

### Demo output

```
connected: {'name': 'mcp-tool-gateway', 'version': '0.1.0'}
tools: ['calculator', 'get_time', 'read_file', 'data_stats']
calc(2+3*4) = 14
stats = 1 files: notes.txt
unsafe expr → isError=True: tool error: disallowed construct: Call(...)
```

## 4. Coverage Targets

| Module | Target |
|---|---|
| tools.py | 100% — all tools + both rejection paths |
| server.py | all methods + error paths + notification |
| client.py | demo path + in-process handler path |

## 5. Execution

```bash
PYTHONPATH=src pytest tests/ -v          # 18 tests
PYTHONPATH=src python3 -m mcp_gateway.client   # live stdio demo
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
  | PYTHONPATH=src python3 -m mcp_gateway.server   # raw server
```
