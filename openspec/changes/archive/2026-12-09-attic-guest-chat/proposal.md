# Proposal

## Why

Attic holds the household inventory, but a guest has no simple way to ask it questions. This project gives anyone with the URL a chat page that answers through the Attic MCP server, with every model step and tool call visible.

## What Changes

- New Docker Compose project `attic-guest`: one asyncio Python web service, a SQLite database in a named volume, and a one-shot migration service.
- `compose.yaml` publishes no ports. `compose.override.yaml` publishes port 8765 on all host interfaces for this project alone.
- Main screen: one multiline prompt and one submit button. Submit creates a conversation and redirects to `/conversations/<id>`.
- Conversation page: shows the user messages, the assistant text, the processing state, and every MCP tool call with its arguments and result. New events stream in live. The page has a prompt for follow-up messages.
- Anyone who knows a conversation URL can open it. There is no login.
- Assistant runs use the OpenAI model GPT-6.2 Sol through `OPENAI_KEY`. Tools come from the Attic MCP server at `ATTIC_URL` with `ATTIC_KEY`.
- Every run is traced to Langfuse through `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`, and `LANGFUSE_BASE_URL`.
- End-to-end tests run Playwright in Docker against the real stack. Fake OpenAI and fake MCP services replace the paid external systems in tests.

## Capabilities

### New Capabilities

- `conversation-start`: the main screen, creating a conversation from the first prompt, and the redirect to the conversation page.
- `conversation-view`: the conversation page, the stored event history, the live event stream, and follow-up messages.
- `assistant-run`: one assistant turn: model calls, the MCP tool loop, event recording, interruption handling, and Langfuse tracing.
- `local-deployment`: the Compose stack, port publishing through the override file, configuration from `.env`, and the SQLite volume with migrations.

### Modified Capabilities

None. The project has no specs yet.

## Impact

- New code: Python package `attic_guest`, Alembic migrations, Jinja2 templates, Compose files, tests.
- New dependencies: FastAPI, Jinja2, htmx (vendored static file), sse-starlette, SQLAlchemy with aiosqlite, Alembic, openai, mcp, langfuse. Dev: pytest, Playwright, ruff, mypy.
- External systems: OpenAI API, Attic MCP server, Langfuse.
- Configuration: `.env` already holds the six variables. The app reads them directly.
