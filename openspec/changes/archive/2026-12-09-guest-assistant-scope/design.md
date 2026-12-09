# Design

## Context

`Runner._run_rounds` in `attic_guest/runs.py` lists every MCP tool, offers all of them to the model, and records tool output as the joined text of the content blocks. The Responses call sends no instructions. See proposal.md for motivation.

Facts from the real Attic and its source (lmmendes/attic, commit f8f2a5b):
- `list_assets` filters with `query.q`. Attic matches it as a word prefix on the asset name: `фонар` finds "Фонарик", `Фонарь` finds nothing.
- `search_assets` rejects criteria without `"version": 1` ("Unsupported filter version").
- Asset records carry `main_attachment_url`, a public photo URL; 188 of 394 assets have one.
- The item page is `<ATTIC_URL>/assets/<id>`. The Attic API answers 401 without a login.

## Goals / Non-Goals

**Goals:**
- Keep the guest on topic and the inventory search in Russian, with instructions checked by a live probe.
- Guarantee in code, not only in the prompt, that the model never sees locations or unlisted tools.

**Non-Goals:**
- Rate limits, access codes, or spending caps (the owner chose prompt scope and size limits only).
- A classifier or second model call to detect off-topic requests.
- Sending photos to the model.

## Decisions

### D1. Instructions in a Markdown file
`attic_guest/instructions.md` holds the instructions as plain text with one `{attic_url}` placeholder. `create_app` reads the file once, fills the placeholder with `ATTIC_URL`, and passes the text to `Runner` as `instructions`. `_respond` sends it as `instructions=` on every Responses call. With `previous_response_id`, instructions from the earlier response do not carry over, so every call must send them.

The text is the probed version:
- Scope: only items in the attic; one-sentence refusal and no tools otherwise.
- Searching: everything is in Russian. Translate, then try synonyms, singular forms, and word stems. `query.q` matches word starts. `search_assets` needs `"version": 1`.
- Answering: the language of the latest user message; never the storage place; a Markdown link `{attic_url}/assets/<id>` for each item; a Markdown image from `main_attachment_url` when present; a plain statement when nothing matches.

Why a file: the text is prose that changes on its own schedule, and the diff of a prompt edit stays readable.
Alternatives: a Python string literal (long and noisy in `runs.py`), a setting in `.env` (the owner does not need to tune it per deployment).

### D2. Tool allowlist in the run
`_run_rounds` keeps only tools whose name is in the literal set of six names. A model call for any other name never happens, because the model never sees one. The allowlist lives at its one use site.
Alternative: a restricted `ATTIC_KEY`. Attic keys do not scope tools today, and the code rule also holds if the key changes.

### D3. Location filter
`call_tool` parses the joined text as JSON. On success it removes `location` and `location_id` keys recursively and serializes the rest with `ensure_ascii=False`. On `ValueError` the text passes unchanged. Both the stored `tool_result` and the model input use the filtered text, so the expanded tool rows show no location either.

### D4. Limits
- Round limit: `range(8)` and the failure text "stopped after 8 tool rounds without a final answer".
- Message length: the constant `MAX_MESSAGE_LENGTH = 1000` in `web.py`, used by both POST routes and passed to the templates for the `maxlength` attribute. The constant exists because the number appears in four places. Over the limit, the routes answer 400 with the text "Message is too long: at most 1000 characters." and create nothing.

### D5. Images in answers
markdown-it already renders `![alt](url)` as `<img>`, and `validateLink` already limits URLs to http, https, and mailto. The assistant message gets `prose-img:max-h-80 prose-img:rounded-box prose-img:my-2` so photos fit the message and stay below 20 rem.

### D6. Fakes and tests
- Fake MCP tools: `search_assets` (now returns assets with `location` and `location_id`), `get_asset` (raises `ToolError` for an unknown id, which replaces `broken_tool` for the `BROKEN` script), and `delete_asset` (must never reach the model).
- New prompt word `IMAGE`: the answer holds a Markdown image of `http://fakes:8000/files/drill.png`, a 1×1 PNG served by the fakes.
- Unit tests pin the allowlist, the location filter, the 8-round limit, the instructions in the request body, and the 400 for a long message.
- E2E tests pin `maxlength` in the browser and the rendered image.
- Model behavior (language, refusal, Russian search) is not testable with fakes. A live check with real questions covers it.

## Risks / Trade-offs

- [The prompt scope is not a hard guarantee; a determined user can talk the model into off-topic answers] → accepted by the owner; the size and round limits cap the cost of each request.
- [A guest clicks an item link and meets the Attic login] → links are for the owner; photos show inline without a login.
- [Prefix search misses word forms the model does not try] → the instructions ask for stems and synonyms; the probe found items with one or two retries.
- [Attic renames fields so `location` keys change] → the filter matches key names; a renamed key would pass through. The unit test pins the current names.
