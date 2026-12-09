# Tasks

## 1. Project skeleton and Compose

- [x] 1.1 Create `pyproject.toml` (uv, Python 3.13, deps from design D2, ruff and mypy strict config), `attic_guest/__init__.py`, and `uv.lock`; verify `docker compose build` succeeds.
- [x] 1.2 Write `Dockerfile` (uv multi-stage, copies `attic_guest/`, `migrations/`, `alembic.ini`, `tests/`); verify the image runs `python -c "import attic_guest"`.
- [x] 1.3 Write `attic_guest/settings.py` with a dataclass read from the environment (D11); verify a unit test shows `KeyError: 'ATTIC_KEY'` when that variable is absent.
- [x] 1.4 Write `compose.yaml` (`migrate`, `web`, volume `data`, no ports, `env_file: .env`) and `compose.override.yaml` (`0.0.0.0:8765:8000`); verify `docker compose config` shows the port only with the override.
- [x] 1.5 Add profile `test` with a `test` service running `pytest tests/unit`; verify `docker compose --profile test run --rm test` runs a trivial test green.

## 2. Database and migrations

- [x] 2.1 Write `attic_guest/db.py` with the async engine (WAL on connect) and ORM models `Conversation` and `Event` (D3); verify mypy strict passes.
- [x] 2.2 Set up Alembic (`alembic.ini` with `file_template = %%(year)d-%%(month).2d-%%(day).2d_%%(hour).2d-%%(minute).2d-%%(slug)s`, async `env.py`) and the first revision creating both tables; verify `docker compose run --rm migrate` exits 0 and `sqlite3` lists both tables.
- [x] 2.3 Unit test: insert a conversation and three events, read them back ordered by `seq`; verify the test passes in the `test` profile.

## 3. Event broadcaster and run state

- [x] 3.1 Write `attic_guest/events.py`: TypedDict payloads per kind, `record_event()` that assigns the next `seq` and publishes, and a per-conversation subscriber queue broadcaster with draft-text snapshot; verify unit tests cover ordering, late subscriber replay from a cursor, and draft snapshot.
- [x] 3.2 Implement the startup cleanup that fails `running` conversations with "interrupted by restart" (D4); verify a unit test seeds a `running` row, starts the app lifespan, and reads the `run_failed` event.

## 4. Assistant run

- [x] 4.1 Write the MCP client part of `attic_guest/runs.py`: open a `streamablehttp_client` session to `<ATTIC_URL>/mcp` with the bearer header, list tools, convert to OpenAI tool definitions, call tools and join content to text; verify a unit test against an in-process FastMCP server asserts the header and the conversion.
- [x] 4.2 Write the model loop in `runs.py`: streaming Responses API through `langfuse.openai`, publish text deltas, chain tool rounds with `previous_response_id`, run tools, loop with the 20-round limit (D6); verify unit tests with a scripted fake completions server cover one tool round, a text-only answer, the round limit, and a tool error fed back to the model.
- [x] 4.3 Record events for every step and set `run_state` back to `idle` on finish or failure, with `run_failed` on model or MCP exceptions; verify a unit test asserts the exact kind sequence `run_started, tool_call, tool_result, assistant_message, run_finished`.
- [x] 4.4 Add Langfuse tracing: `@observe()` on the run, `session_id=conversation_id`, one span per tool call, flush at shutdown (D8); verify a unit test with a fake ingestion endpoint receives a trace with the session id.

## 5. Web routes and templates

- [x] 5.1 Write `attic_guest/app.py` (factory, lifespan) and `attic_guest/web.py` route `GET /` with `templates/index.html` (one textarea, one submit button); verify a unit test with `httpx.AsyncClient` gets 200 and both elements.
- [x] 5.2 Implement `POST /conversations`: reject whitespace with a redirect back to `/`, else create the conversation, record `user_message`, start the run, redirect 303 to `/conversations/{id}`; verify unit tests cover both paths and distinct ids.
- [x] 5.3 Implement `GET /conversations/{id}` with `templates/conversation.html` and `_event.html` macros per kind, 404 on unknown id, disabled form while `running`; verify unit tests render each event kind and the 404.
- [x] 5.4 Implement `POST /conversations/{id}/messages` with 409 when `running`; verify unit tests for 409 and for the normal path.
- [x] 5.5 Implement `GET /conversations/{id}/events` as SSE with `Last-Event-ID` replay, `append` and `delta` events, out-of-band swaps for the form and indicator (D5); verify a unit test reads the stream with `httpx` and sees replayed events exactly once.
- [x] 5.6 Vendor `htmx.min.js` and the `sse` extension into `attic_guest/static/`, wire `sse-connect` and `sse-swap` in the templates, add `style.css`; verify the page loads both scripts with HTTP 200 and the manual run in `docker compose up` shows live updates.

## 6. End-to-end tests

- [x] 6.1 Write `tests/fakes/app.py` (D10: scripted Responses API, FastMCP `search_assets` with bearer check, Langfuse sink); verify `curl` against the fakes service returns the scripted tool call and the MCP tool list.
- [x] 6.2 Write `compose.e2e.yaml` with `fakes`, `web` overrides, and `e2e` (Playwright Python image, `pytest tests/e2e`); verify `docker compose -f compose.yaml -f compose.e2e.yaml --profile e2e run --rm e2e` starts the stack and runs.
- [x] 6.3 E2E test: submit a prompt on `/`, assert the URL is `/conversations/<id>`, see the user message, the `search_assets` call with arguments, the result, and "You own 2 drills." without reload; verify it passes.
- [x] 6.4 E2E test: open the same URL in a fresh browser context and see the full history; reload mid-run and see the processing indicator; verify both pass.
- [x] 6.5 E2E test: follow-up message after the run finishes starts a new run; a prompt containing "FAIL" shows a failure event and re-enables the form; verify both pass.
- [x] 6.6 E2E test: the fakes record every request host; assert no request left for the real OpenAI or Attic hosts; verify it passes.

## 7. Integration check

- [x] 7.1 Run `docker compose build`, the `test` profile, and the e2e command from a clean checkout; verify all green, then `docker compose up -d`, create a conversation, `docker compose down && docker compose up -d`, and verify the conversation page still loads.
- [x] 7.2 Write `README.md`: start, port, env variables, how to run unit and e2e tests; verify each documented command runs as written.
