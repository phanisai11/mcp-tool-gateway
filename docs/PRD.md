# PRD — MCP Tool Gateway

## 1. Overview

A self-contained MCP implementation: a **server** exposing tools over stdio JSON-RPC, and a **client** that spawns and calls it. Both sides of the protocol, plus the security engineering that makes tool-use safe.

## 2. Architecture

```
client.py ──stdio JSON-RPC──► server.py ──► tools.py
   McpClient                    handle()      TOOLS registry
   (subprocess or               _result/_error  calculator (AST whitelist)
    in-process)                 _tool_list     get_time
                               _tool_call     read_file (sandboxed)
                                             data_stats
```

### Modules

| Module | Responsibility |
|---|---|
| `tools.py` | Tool registry: `{name: {fn, description, inputSchema}}`; implementations + `ToolError` |
| `server.py` | JSON-RPC dispatch (`handle`), MCP method routing, `serve()` stdio loop |
| `client.py` | `McpClient` — subprocess stdio OR injected handler; `connect/list_tools/call_tool/tool_text`; `demo()` |

## 3. Protocol surface

| Method | Type | Response |
|---|---|---|
| `initialize` | request | `{protocolVersion, capabilities:{tools:{},resources:{},prompts:{}}, serverInfo}` |
| `notifications/initialized` | notification | none |
| `ping` | request | `{}` |
| `tools/list` | request | `{tools:[{name,description,inputSchema}]}` |
| `tools/call` | request | `{content:[{type:"text",text}], isError}` |
| `resources/list` | request | `{resources:[{uri,name,description,mimeType}]}` |
| `resources/read` | request | `{contents:[{uri,mimeType,text}]}` |
| `prompts/list` | request | `{prompts:[{name,description,arguments}]}` |
| `prompts/get` | request | `{description, messages:[{role,content}]}` |
| unknown | request | JSON-RPC error -32601 |
| parse failure | — | JSON-RPC error -32700 |

Transport: newline-delimited JSON-RPC 2.0 on stdin/stdout (MCP stdio).

## 4. Resources & prompts

| Resource URI | Content |
|---|---|
| `config://server/info` | JSON server config + tool list |
| `docs://tools/overview` | Markdown tool catalog with limits |

| Prompt | Arguments | Produces |
|---|---|---|
| `triage-log` | `log_excerpt`*, `focus?` | user message instructing tool-assisted triage |
| `code-review` | `diff`* | user message requesting structured review |

## 5. Tools

| Tool | Args | Behavior |
|---|---|---|
| `calculator` | `expression` | AST-whitelist arithmetic only — rejects calls, imports, comprehensions, lambdas |
| `get_time` | `tz?` | UTC ISO-8601 timestamp |
| `read_file` | `path`, `max_bytes?` | Reads only inside `data/` sandbox; path traversal blocked |
| `data_stats` | — | Lists sandbox files |

## 6. Security model

- **calculator**: `ast.parse` + whitelist of `BinOp/UnaryOp/Constant` — anything else raises `ToolError`. No `eval`.
- **read_file**: resolves path and verifies it stays under `data/` (`_ALLOWED_ROOT`); rejects absolute paths and `..` escapes.
- **errors**: tool failures return `{isError: true, content:[{text}]}` — never stack traces or internals.
- **missing args**: validated against `inputSchema.required` before dispatch.

## 7. Functional Requirements

| ID | Requirement |
|---|---|
| FR-1 | `handle()` returns response dicts; notifications return None |
| FR-2 | `tools/call` validates required args; unknown tools → isError result (not protocol error) |
| FR-3 | Client `connect()` performs initialize + initialized notification |
| FR-4 | Subprocess client works with only PYTHONPATH set |
| FR-5 | All tool errors surface as MCP `isError` content, not crashes |

## 8. Non-Functional

- stdlib only; Python 3.9+
- Server handles one request per line, stateless between calls
- <10ms per tool call
