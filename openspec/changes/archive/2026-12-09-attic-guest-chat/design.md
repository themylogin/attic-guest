# Design

## Context

Greenfield project in `/root/work/attic-guest`. The directory holds only `.env` and the OpenSpec scaffold. `.env` already has the six variables. `ATTIC_URL` is the Attic base URL without a path; the app appends `/mcp`. Docker Compose v5.7 is available on the host.

The Attic MCP server speaks stateless Streamable HTTP and expects `Authorization: Bearer <key>` on every request. See proposal.md for motivation and `specs/` for behavior.

## Goals / Non-Goals

**Goals:**
- One Python service, one container image, no Node build step.
- Live page updates with plain browser features (SSE) and htmx.
- Every external call traced in Langfuse.
- E2E tests that run offline in Docker.

**Non-Goals:**
- Authentication, user accounts, conversation deletion, or listing.
- Multiple web workers or horizontal scaling.
- Streaming per-token text to Langfuse (the finished generation is enough).

## Decisions

### D1. FastAPI + Jinja2 + htmx + SSE
Chosen with the user. FastAPI is asyncio-native and pairs with `sse-starlette`. Jinja2 renders the pages and the HTML fragments that SSE pushes. htmx (vendored `htmx.min.js` and its `sse` extension in `static/`) swaps those fragments into the page.
Alternatives: React SPA (two toolchains, CORS, slower tests), Litestar (same shape, smaller ecosystem).

### D2. Project layout
One Python project `attic-guest`, package `attic_guest`, managed by `uv`. Python 3.13. `ruff` (line length 120; lint E, F, ASYNC, TID, I) and `mypy --strict` in `pyproject.toml`.

```
attic_guest/
  app.py          FastAPI factory, lifespan (startup cleanup, Langfuse flush)
  settings.py     dataclass read from the environment; fails on a missing variable
  db.py           SQLAlchemy async engine and ORM models
  web.py          HTTP routes: /, POST /conversations, GET /conversations/{id},
                  POST /conversations/{id}/messages, GET /conversations/{id}/events
  runs.py         assistant run: model loop, MCP tools, event recording, tracing
  events.py       in-process broadcaster per conversation
  templates/      index.html, conversation.html, _event.html (macros per kind)
  static/         htmx.min.js, sse.js, style.css
migrations/       Alembic env and versions (%Y-%m-%d_%H-%M-{slug}.py)
tests/fakes/      fakes service (OpenAI Responses, Attic MCP, Langfuse sink), shared by unit and e2e tests
tests/unit/       pytest, asyncio; run-loop tests call the fakes service over the Compose network
tests/e2e/        Playwright tests
compose.yaml, compose.override.yaml, compose.e2e.yaml, Dockerfile
```

### D3. Data model
Two tables.
- `conversations(id TEXT PK uuid4, created_at, run_state TEXT)` with `run_state` in `idle` or `running`.
- `events(id INTEGER PK, conversation_id FK, seq INTEGER, kind TEXT, payload JSON, created_at)` with a unique index on `(conversation_id, seq)`.

Event kinds: `user_message`, `run_started`, `tool_call`, `tool_result`, `assistant_message`, `run_finished`, `run_failed`. Payload shapes are TypedDicts in `events.py`. Text deltas are not events; see D5.

Why not store deltas: thousands of rows per answer, and reload only needs finished text.

### D4. Run execution
`POST /conversations` and `POST /conversations/{id}/messages` insert the user message, set `run_state=running` in the same transaction (reject with 409 when already `running`), then `asyncio.create_task(run_turn(...))`. The lifespan keeps the task set and awaits it on shutdown with a short timeout. One uvicorn worker, so in-process state is enough.

On startup the lifespan sets every `running` conversation to `idle` and appends `run_failed` with reason "interrupted by restart".

### D5. Live updates over SSE
`GET /conversations/{id}/events` is an `EventSourceResponse`. On connect it reads `Last-Event-ID` (the browser sends it on reconnect), replays stored events with `seq > Last-Event-ID`, then subscribes to the broadcaster. Every stored event goes out with `id: <seq>` and `event: append`; the data is the rendered `_event.html` fragment. htmx appends it to the event list.

Text deltas go out as `event: draft` without an id. The data is the full draft text so far, and `#draft` swaps it with `innerHTML`. Sending the full text makes a reconnect safe: a new subscriber gets one `draft` with the current text. When `assistant_message`, `run_finished`, or `run_failed` arrives, the fragment empties `#draft` by out-of-band swap.

The htmx SSE extension opens a new `EventSource` after a hard close, and that replays from the page cursor. A small page script cancels any `append` whose `event-<seq>` element already exists.

`run_started` and `run_finished`/`run_failed` fragments also carry an out-of-band swap of the follow-up form (disabled or enabled) and the processing indicator.

Why SSE over WebSocket: one direction, native reconnect with `Last-Event-ID`, no extra protocol in tests.

### D6. Model calls
`openai.AsyncOpenAI(api_key=OPENAI_KEY)`. The SDK reads `OPENAI_BASE_URL` itself, which the tests use. Importing `langfuse.openai` patches the SDK so every call is traced. The run uses the Responses API with `stream=True` and function tools (`strict=False`, because Attic schemas are not strict-compatible). The first call of a turn sends the history rebuilt from events. Each later tool round sends only `function_call_output` items with `previous_response_id`, so the server keeps the reasoning items. Text deltas update the draft. `response.completed` gives the function calls. The model id `gpt-6.2-sol` is a literal at the call site.

Why Responses over Chat Completions: `gpt-6.2-sol` rejects function tools on Chat Completions unless reasoning is off. A live probe confirmed tools work with reasoning on the Responses API.

### D7. MCP client
`mcp` 2.x: `Client(streamable_http_client(f"{ATTIC_URL}/mcp", http_client=create_mcp_http_client(headers={"Authorization": f"Bearer {ATTIC_KEY}"})))`. One session per run: `list_tools()` with cursor paging at the start, `call_tool()` per request. MCP `input_schema` becomes the function `parameters` unchanged. Tool result content blocks are joined to text, which goes to the model and into the `tool_result` payload. `is_error` results and exceptions in a call become error results that go back to the model.

### D8. Tracing
Langfuse Python SDK 5.x. The app factory creates `Langfuse(public_key, secret_key, base_url)` from settings. `run_turn` opens `start_as_current_observation(as_type="agent", name="assistant-run")` inside `propagate_attributes(session_id=conversation_id)`. Each tool call runs inside `start_as_current_observation(as_type="tool", name=tool_name)` with input and output set. Lifespan shutdown calls `flush()`.

### D9. Compose
- `compose.yaml`: `migrate` (same image, `alembic upgrade head`, volume `data`), `web` (`uvicorn attic_guest.app:create_app --factory --host 0.0.0.0 --port 8000`, `depends_on: migrate: condition: service_completed_successfully`, volume `data` at `/data`, `env_file: .env`). No `ports`.
- `compose.override.yaml`: `web.ports: ["0.0.0.0:8765:8000"]`.
- Profile `test`: service `fakes` (`uvicorn tests.fakes.app:app`, also in profile `e2e`), service `test` runs `pytest tests/unit` with env pointed at the fakes, service `check` runs ruff and mypy.
- `compose.e2e.yaml`: project name `attic-guest-e2e`, so the e2e run gets its own containers and volume. `web` gets env pointed at the fakes and a healthcheck. All services join one `internal: true` network, so nothing can reach the real OpenAI or Attic. Service `e2e` builds from `mcr.microsoft.com/playwright/python:v1.65.3-noble` with the `e2e` dependency group installed by uv, and runs `pytest tests/e2e`.
- `DATABASE_URL` is `sqlite+aiosqlite:////data/attic_guest.db` inside the image; not a user setting.

Images bake the code, so `docker compose build` precedes test runs.

### D10. Fakes for e2e
One FastAPI app in `tests/fakes/app.py`, scripted by words in the prompt:
- `POST /v1/responses`: checks `Authorization` and streams Responses events. It remembers the prompt per response id for `previous_response_id` calls. Default: a `search_assets` call with `{"query": "drill"}`, then "You own 2 drills.". `HELLO` answers with text only. `LOOP` always calls a tool. `BROKEN` calls a failing tool and echoes its error. `FAIL` answers HTTP 500. `SLOW` adds 0.4 s per event for the live-update tests.
- `/mcp`: stateless `MCPServer` app with `search_assets(query)` and `broken_tool()` (raises `ToolError`). A missing or wrong bearer key gets 401.
- `POST /api/public/{path}`: Langfuse sink. Gzip bodies are decompressed.
- `GET /_requests`: every request with path, authorization, and body, for assertions.

Why fakes over the real services: tests spend no credits, run offline, and the scripted tool call makes the UI assertions exact.

### D11. Settings failure
`settings.py` reads each variable with `os.environ[name]`. A `KeyError` at import of the factory ends the process with a traceback that names the variable. No custom validation layer.

## Risks / Trade-offs

- [SQLite with one writer, writes from the request path and the run task] → single worker, short transactions, WAL mode set in the engine `connect` event.
- [Draft text lost if the process dies mid-answer] → `run_failed` on restart tells the user; follow-up is possible.
- [Attic tool list may be large; all tools go to the model each turn] → acceptable for a guest chat; revisit if token cost matters.
- [The fakes emulate the Responses stream format by hand] → the real-stack check in tasks 7.1 covers drift.
- [htmx `sse` extension and `hx-swap-oob` interplay] → covered by the e2e test that watches the draft and the final message.
- [Langfuse SDK blocks on flush at shutdown] → flush with the SDK default timeout inside the lifespan; the container stop grace period covers it.

## Migration Plan

Fresh project: `docker compose build && docker compose up -d`. Rollback is `docker compose down`; drop the `data` volume to reset.
