# attic-guest

A chat page over the [Attic](https://github.com/lmmendes/attic) inventory. A visitor types a question on the main screen. The answer streams on `/conversations/<id>`, with every MCP tool call and result visible. Anyone with a conversation URL can open it.

The model is OpenAI `gpt-6.2-sol` through the Responses API. Tools come from the Attic MCP server. Every run is traced to Langfuse with the conversation id as the session id.

## Configuration

Put these variables in `.env`:

| Variable | Use |
|---|---|
| `OPENAI_KEY` | OpenAI API key |
| `ATTIC_URL` | Attic base URL without a path; the app calls `<ATTIC_URL>/mcp` |
| `ATTIC_KEY` | Attic API key, sent as a bearer token |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | Langfuse tracing |

The web service stops at startup if one of them is missing.

Optional: `TRUSTED_PROXY`, the IP address or CIDR of the reverse proxy. Without it, no proxy is trusted and the peer address is the visitor IP.

## Assistant behavior

The model gets only six Attic tools: `list_assets`, `search_assets`, `get_asset`, `list_categories`, `get_category`, and `get_category_asset_counts`. The app drops every other tool from the list, so the model never sees one. Use a read-only `ATTIC_KEY` anyway.

The app removes `location` and `location_id` from every tool result. The model and the tool rows never see where an item is stored.

The model instructions live in `attic_guest/instructions.md`. `{attic_url}` in that file is replaced with `ATTIC_URL`. The instructions keep the model on the topic of the attic, make it search in Russian and reply in the user's language, and make it link items and show their photos. Item links open Attic pages, which need an Attic login. Photos show without a login.

Limits: a message holds at most 1,000 characters, and a run stops after 8 tool rounds.

## Visitor IP and request limit

The app takes the visitor IP from the `X-Real-IP` header when the request comes from `TRUSTED_PROXY`. Other requests use the peer address. A proxy on the Docker host reaches the container through the bridge gateway, so a network such as `172.16.0.0/12` is the safe value. Only `X-Real-IP` is read.

One IP may start 100 assistant runs in any 24 hours. A run starts with each message, new conversation or follow-up. Over the limit, the message is stored and no run starts. The conversation shows "Too many requests from your address. Please try again in 23 hours 6 minutes." instead of an answer. Refused messages do not count.

Every Langfuse trace carries the visitor IP as the user id.

## Start

```sh
docker compose up -d --build
```

Open <http://<host>:8765/>. `compose.override.yaml` publishes this port on all host interfaces (`0.0.0.0`). `compose.yaml` publishes no ports.

The `migrate` service applies database migrations before `web` starts. Conversations live in SQLite on the `data` volume. `docker compose down -v` deletes them.

## Styles

Pages use [Tailwind CSS](https://tailwindcss.com) v4 and [daisyUI](https://daisyui.com) v5. The `css` stage of the `Dockerfile` downloads the standalone Tailwind binary and the daisyUI plugin. It builds `attic_guest/styles/app.css` into `static/app.css` of the image. No Node is needed on the host or in the image. The source tree holds no generated CSS.

Tailwind scans `attic_guest/templates/` and `attic_guest/rendering.py` for class names. Put new class names in one of those places.

To update Tailwind or daisyUI:

1. Change the version in the release URL in the `css` stage.
2. Replace the `--checksum` value with the `digest` that GitHub shows for the new release asset.
3. Rebuild with `docker compose build`.

## Tests

Unit tests run against a fakes service that plays OpenAI, the Attic MCP server, and Langfuse:

```sh
docker compose --profile test build
docker compose --profile test run --rm test
docker compose --profile test run --rm check
docker compose --profile test rm -sf fakes
```

`check` runs ruff and mypy.

End-to-end tests drive Chromium with Playwright against the full stack. The stack runs on an internal Docker network with no internet access, under its own Compose project name:

```sh
docker compose -f compose.yaml -f compose.e2e.yaml --profile e2e build
docker compose -f compose.yaml -f compose.e2e.yaml --profile e2e run --rm e2e
docker compose -f compose.yaml -f compose.e2e.yaml --profile e2e down -v
```
