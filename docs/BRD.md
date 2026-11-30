# BRD — MCP Tool Gateway

## 1. Business Problem

LLM applications need controlled access to tools — calculators, file readers, APIs, databases. Exposing raw shell or unrestricted functions to a model is unsafe; wrapping every tool in a bespoke integration doesn't scale. The **Model Context Protocol (MCP)** standardizes this: servers declare tools with JSON Schemas, clients discover and invoke them over a standard transport.

For FDE/ML roles, demonstrating MCP fluency matters: it's the emerging standard for connecting agents to tools (used by Claude, Cursor, Windsurf, Devin).

## 2. Business Objectives

| ID | Objective | Measure |
|---|---|---|
| BO-1 | Implement a spec-faithful MCP server (JSON-RPC 2.0, stdio transport) | initialize/tools-list/tools-call roundtrip works |
| BO-2 | Demonstrate BOTH sides of the protocol | Working client that spawns and calls the server |
| BO-3 | Prove tool safety engineering | AST-whitelist calculator rejects code execution; file reader is sandboxed |
| BO-4 | Zero dependencies | stdlib only, runs on any Python 3.9+ |

## 3. Stakeholders

| Stakeholder | Interest |
|---|---|
| AI engineers | Reference MCP server/client implementation |
| Security engineers | Evidence of sandboxing, input validation, error hygiene |
| FDE interviewers | Protocol literacy + systems thinking |

## 4. Scope

**In scope:**
- JSON-RPC 2.0 dispatch (initialize, ping, tools/list, tools/call, notifications)
- Stdio transport (newline-delimited JSON)
- 4 tools: calculator (safe AST eval), get_time, read_file (sandboxed), data_stats
- MCP client with subprocess + in-process modes
- Sandbox + injection-resistance as first-class features

**Out of scope:**
- SSE/HTTP transports, OAuth, resources/prompts primitives (noted as extensions)
- Real LLM client integration
- Production authn/authz

## 5. Success Criteria

1. `python -m mcp_gateway.client` → connects, lists 4 tools, calls calculator/time/stats, demonstrates 2 blocked attacks.
2. All 18 tests pass including a real subprocess stdio roundtrip.
3. `__import__('os')`, path traversal, and non-arithmetic expressions all rejected with structured errors.

## 6. Risks

| Risk | Mitigation |
|---|---|
| MCP spec evolves | Protocol version declared; core methods stable |
| "Just a toy calculator" perception | Sandbox + client + protocol correctness is the point; documented production mapping |
