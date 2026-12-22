# Incident Desk: an AI agent system for IT incident triage

A progressive, test-driven build of an enterprise AI agent system. It starts with a hand-written agent loop and grows, phase by phase, into a multi-agent, RAG-backed workflow with human approval, tracing and evaluation.

**Status (December 2026):** Phase 0 in progress. A hand-written triage agent with three tools, input validation (the same Pydantic model also generates the tool schema), a loop trace log and an automated test suite. Everything beyond Phase 0 is a plan, not a claim; see the [roadmap](#roadmap) and [current limitations](#current-limitations).

---

## Overview

Incident Desk simulates the IT incident desk of a large company. Users report problems in natural language ("The VPN has been failing since this morning"). The system triages the report, looks up known fixes in a knowledge base, checks existing tickets and, only with human approval, creates new ones.

The project is built in layers on purpose:

1. **Phase 0 writes the agent loop by hand, with no framework**, to understand what frameworks hide: message history, tool schemas, tool-call IDs, stop conditions and error handling.
2. Later phases wrap the agent in an API, give it a real database and knowledge base, rebuild it on the Microsoft Agent Framework (MAF), and grow it into several cooperating agents.
3. Every phase ends with a working, tested deliverable that feeds the next one.

## Use cases

| Scenario | What the system does | Status |
|---|---|---|
| Report of a known incident ("VPN fails", "cannot access payroll") | Looks up a known fix in the knowledge base and answers with it | Loop and tool wiring done; knowledge base is a placeholder until Phase 2 |
| Ticket lookup by ID | Returns the ticket, or a clear message if the ID does not exist or there are no tickets | Done |
| Ticket creation | Validates the input, creates the ticket and returns its ID; invalid input is rejected with field-level errors and nothing is written | Done |
| Classification and priority | A Triage agent classifies the incident and sets a priority | Planned (Phase 3) |
| Human approval before any write | An approval step before a ticket is created | Planned (Phase 4) |
| Failure handling | Tool exceptions, unknown tools and runaway loops end in a controlled answer instead of a crash | Done |

## Architecture

**Current (Phase 0):**

```
user input
    |
run_agent(user_input, client)        hand-written loop, max 5 iterations
    |-- client.chat.completions.create(messages, tools)   -> LLM
    |-- tool calls?  yes -> run the tool -> append a tool message -> next iteration
    |                no  -> return the final answer
    |
tools: search_kb | get_ticket | create_ticket (validated with Pydantic)
create_ticket schema: generated from the Pydantic model
trace: one log line per cycle (tool requested, result, final answer)
```

**Target (final state):**

```
Browser (Next.js + CopilotKit)              Phase 5 (short version first)
        |  AG-UI events (HTTP + SSE)
Node.js gateway (auth, streaming proxy)     Phase 6 (later)
        |
FastAPI service (AG-UI endpoint)            Phase 1
        |
MAF workflow                                Phases 3-4
  Supervisor
   |- Triage agent     classify, set priority
   |- Knowledge agent  RAG over the knowledge base
   '- Action agent     create/update tickets, needs approval
        |
MCP server (ticket tools)                   Phase 4
        |
PostgreSQL + pgvector                       Phase 2

Packaging: Docker (7) -> Azure (8) -> Kubernetes, kind then AKS (9)
```

| Agent | Role | Tools | Permission |
|---|---|---|---|
| Triage | Classify the incident, set priority | `get_ticket`, `search_kb` | read-only |
| Knowledge | Retrieve known fixes | `search_kb` (vector search) | read-only |
| Action | Create and update tickets | `create_ticket`, `update_ticket` | write, human approval required |
| Supervisor | Route work between agents, compose the final answer | agents as tools | none directly |

Target data model: `conversations`, `messages`, `tickets`, `tool_calls`, `kb_documents` (with embeddings).

## Agent tools (current)

| Tool | Behavior today | Next step |
|---|---|---|
| `search_kb(query)` | Placeholder: returns a fixed text | Real vector search over PostgreSQL + pgvector (Phase 2) |
| `get_ticket(ticket_id_requested)` | Returns the ticket text; explicit messages for an unknown ID or an empty store | Reads from PostgreSQL (Phase 2) |
| `create_ticket(title, description, priority, status)` | Validated with a Pydantic model: title of at least 3 characters, description of at least 10, `priority` in `low / medium / high`, `status` in `pendiente / en proceso / finalizado / en revisión`, surrounding whitespace stripped. The tool schema sent to the LLM is generated from that same model. Returns the new ID, or field-level errors with the store unchanged | Approval step and MCP server (Phase 4) |

## Technology stack

**In use now**

| Area | Technology |
|---|---|
| Language and tooling | Python (version pinned in `.python-version`), `uv` (environment and dependencies) |
| LLM access | OpenAI Python SDK, Chat Completions with function calling |
| Validation and schemas | Pydantic v2 (input validation and JSON Schema for tools) |
| Configuration | `python-dotenv`, `.env` kept out of Git |
| Observability (basic) | Python `logging` to `trace.log` |
| Testing | `pytest`, `monkeypatch`, fake LLM client |
| Version control | Git and GitHub |

**Planned**

| Area | Technology | Phase |
|---|---|---|
| API | FastAPI: routers, dependency injection, SSE streaming, OpenAPI; `async` / `asyncio` | 1 |
| Persistence and RAG | PostgreSQL, pgvector, async SQLAlchemy, Alembic | 2 |
| Agent framework | Microsoft Agent Framework (MAF): single agent, sessions, middleware, observability | 3 |
| Multi-agent and protocols | MAF workflows (sequential, concurrent, handoff, agents as tools), human-in-the-loop approvals, MCP | 4 |
| User interface | Next.js, CopilotKit, AG-UI | 5 |
| Gateway | Node.js, TypeScript, Fastify/Express | 6 |
| Packaging | Docker, Docker Compose | 7 |
| Cloud | Azure: Container Registry, Container Apps, managed PostgreSQL, Key Vault, Application Insights, managed identity, Azure OpenAI/Foundry, GitHub Actions | 8 |
| Orchestration | Kubernetes: kind locally, then AKS; manifests or Helm | 9 |

## Roadmap

Target windows as of December 2026. Phases 0 to 4 get the most depth.

| Phase | Deliverable | Target | Status |
|---|---|---|---|
| 0. Agent fundamentals (Python, no framework) | Single-file agent, 3 tools, Pydantic validation and tool schema, pytest suite, loop trace log, `asyncio` basics | Dec 2026 | In progress |
| 1. FastAPI | Streaming `/chat` endpoint with OpenAPI docs and tests | Late Dec to early Jan | Planned |
| 2. PostgreSQL + pgvector | Migrated schema, persisted conversations, tickets and tool-call logs, working RAG tool | January | Planned |
| 3. MAF, single agent | Triage agent on MAF plus an evaluation set (about 20 prompts) measuring tool-selection accuracy | Late Jan to mid Feb | Planned |
| 4. MAF, multi-agent + MCP | Knowledge, Action and Supervisor agents; approval before ticket creation; ticket tools served over MCP and used from two clients | Mid to late Feb | Planned |
| 5. CopilotKit + AG-UI | Short version: a small app showing the agent's steps live and one approval card | Early March | Planned |
| 6 to 9. Node, Docker, Azure, Kubernetes | Gateway, `docker compose up`, public Azure deployment with CI/CD, Kubernetes manifests | After March, or minimal versions | Planned |
| Capstone | Incident Desk with 3+ agents on AKS, with tests, evals and observability | After the phases above | Planned |

A phase closes only when its project runs and a self-check quiz scores 80% or higher.

## Engineering decisions (Phase 0)

- **Hand-written loop first.** The loop sends the history and the tool schemas to the model, runs the requested tools, appends each result as a tool message with the matching `tool_call_id`, and repeats until the model answers in plain text.
- **Bounded execution.** The loop stops after a fixed number of iterations and returns a controlled message instead of calling the model forever.
- **Tool errors are data, not crashes.** Any exception inside a tool, including a request for a tool that does not exist, becomes an `Error: ...` tool message. The model always gets a result for every call and can explain the problem to the user.
- **Validation at the tool boundary.** `create_ticket` validates its input with a Pydantic model. Invalid input never reaches storage, and the error names the field that failed.
- **One source of truth for rules and schema.** The `create_ticket` tool schema is generated from the Pydantic model, so the validation rules and what the LLM is told cannot drift apart.
- **Injectable LLM client.** `run_agent` receives the client as a parameter, and the API client is created only in the entry point. Tests can swap in a fake client with no network, no cost and no randomness.
- **Traceability.** Each cycle logs the tool requested, its result and the final answer. Persisting this in a `tool_calls` table and in Application Insights is planned.

## Testing

The suite runs without calling any real model. A scripted fake client returns prepared responses in order and records a copy of the messages it received on each call, so each loop path can be asserted exactly.

Covered paths:

- direct text answer with no tool call
- one tool call followed by a final answer, including the exact tool message the model receives on the second call (role, `tool_call_id` and content)
- a tool that raises an exception
- a request for a tool that does not exist
- the iteration limit
- `get_ticket`: existing ID, unknown ID, empty store
- `create_ticket`: valid ticket, empty store (first ID), whitespace-only fields, invalid priority, invalid status, and both invalid at once. The invalid cases also assert that the store did not change.

Planned: an evaluation set measuring tool-selection accuracy (Phase 3) and agent-level checks for the approval flow (Phase 4).

## Getting started

```bash
uv sync                      # install dependencies
# create a .env file with: OPENAI_API_KEY=<your key>
uv run agent.py              # run the CLI agent once
uv run pytest -v             # run the test suite
```

`.env` and `trace.log` are not committed.

## Why this project: focus areas for AI engineering

The project is organised around the skills an AI engineering team relies on:

| Focus area | Where it shows up |
|---|---|
| LLM concepts | Function calling, message history, tool-call IDs, stop conditions, model errors and limits (Phase 0) |
| RAG | pgvector knowledge base and retrieval tool (Phase 2) |
| Agent design | Single agent, then Supervisor, handoff and agents-as-tools patterns, MCP (Phases 3 and 4) |
| Hands-on Python | Typing, Pydantic, async, pytest, `uv`, clean project structure |
| Reliability and testing | Deterministic tests with a fake LLM, evaluation set for tool selection |
| Traceability and auditability | Per-cycle trace today, persisted tool-call log and Application Insights later |
| Controlled actions | Validated inputs and a human approval step before any write |

These properties matter wherever model output feeds consequential work, as in financial risk and credit analytics: results must be reproducible, actions controlled and decisions traceable. The incident-desk scenario is a deliberately simple domain for practising them.

## Current limitations

- `search_kb` is a placeholder that returns fixed text; real retrieval arrives in Phase 2.
- Tickets live in an in-memory dictionary and are lost when the process ends; PostgreSQL arrives in Phase 2.
- The agent is synchronous and runs from the command line. `asyncio` has been practised in isolation (concurrent calls with `asyncio.gather`), and moves into the agent with the API in Phase 1.
- There is no authentication or approval step yet.

## How it is built

This is a structured learning project. I write and test the code; an AI assistant (Claude) acts as coach and reviewer, giving hints and review notes rather than solutions.

## Author

Jorge Villalobos Herrera · Software Engineering student · www.linkedin.com/in/jorge-villalobos-herrera-87b28a126 · jorgevihe@gmail.com