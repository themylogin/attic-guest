# Design

## Context

The app renders pages on the server with Jinja2 and updates them with htmx over SSE (see the archived change `2026-12-09-attic-guest-chat`, design D5). Current markup: `index.html`, `conversation.html`, `_event.html`, `_controls.html`, and a hand-written 15-line `style.css`. Static files are vendored in `attic_guest/static/`. Everything builds and runs in Docker; the host has no Node and no uv.

Live updates depend on these ids: `#events` (append target), `#draft` (draft text), `#controls` (out-of-band swap on run start and end), and `event-<seq>` (duplicate guard on reconnect). This change keeps that protocol and changes only markup, styles, and client scripts. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- One generated CSS file from Tailwind CSS v4 and daisyUI v5, built inside Docker.
- No CDN at runtime; all assets come from the app.
- Keep the SSE event names, URLs, and form fields unchanged.

**Non-Goals:**
- A theme toggle. Colors follow the system setting only.
- Client-side Markdown rendering or a JavaScript framework.
- Editing or deleting messages.

## Decisions

### D1. CSS build in a Docker stage
New first stage `css` in `Dockerfile`, based on `debian:bookworm-slim`:
- `ADD --checksum=sha256:<pinned>` the Tailwind standalone binary `tailwindcss-linux-x64` v4.3.5 and `daisyui.mjs` plus `daisyui-theme.mjs` v5.8.3 from their GitHub releases.
- Input file `attic_guest/styles/app.css`:
  `@import "tailwindcss"; @source "../templates"; @source "../rendering.py"; @plugin "@tailwindcss/typography"; @plugin "./daisyui.mjs" { themes: light --default, dark --prefersdark; }`
- Output `app.css`, minified, copied into `attic_guest/static/` of the `app` stage. The generated file is not stored in the source tree.

The standalone binary bundles the first-party typography plugin, so `prose` styles Markdown without Node.
Alternatives: the Tailwind browser build (compiles in the browser on every load, not meant for production), Node in the build stage (more moving parts for the same output).

### D2. Markdown on the server
`markdown-it-py` with the `commonmark` preset, `html=False`, and the `table` rule on. `validateLink` is replaced so only `http:`, `https:`, and `mailto:` URLs become links. Raw HTML is escaped by the parser, so no extra sanitizer is needed. A Jinja filter `markdown` renders assistant messages. The SSE `draft` event sends the rendered HTML of the full draft so far, so the answer does not jump when the final message replaces it.
Alternatives: `mistune` (similar), parsing plus `nh3` (a second dependency for no gain while HTML is off).

### D3. Rendering helpers
New module `attic_guest/rendering.py` holds the Jinja filters: `markdown`, `pretty_json` (JSON indented with `ensure_ascii=False`, raw text when the input is not JSON), and `tool_summary` (top-level `key: value` pairs, nested values as compact JSON, cut at 80 characters with "…"). `app.py` registers them on the template environment.

### D4. Tool rows with status
A tool call renders one daisyUI `collapse` row with id `tool-<call_id>`. The row holds a status badge `#tool-<call_id>-status` (`data-status` running, done, or error) and a result block `#tool-<call_id>-result`. On the page, the route passes a `results` map by `call_id`, so a stored call renders with its result. Live, the `tool_result` fragment keeps its hidden `event-<seq>` marker and swaps the badge and the result block out of band.

Call ids from OpenAI are unique. The fakes return fixed ids today (`call_search_assets`), so they change to `call_<name>_<n>` with a counter.

### D5. Page layout and components
- Main screen: daisyUI `hero` with a centered `card` that holds the prompt form.
- Conversation page: `h-dvh flex flex-col`. The message list `#scroller` is `flex-1 overflow-y-auto`; the composer sits below it.
- User message: `chat chat-end` with `chat-bubble`. Assistant message: full-width `prose` block. Failure: daisyUI `alert alert-error`.
- Composer: rounded `textarea` and a circular send button with an arrow icon (inline SVG). While a run is active, the fieldset is disabled and the button shows `loading loading-spinner`.
- Thinking indicator `#thinking`: `loading loading-dots` placed right after `#draft`. It is part of the run-state out-of-band swap, so it shows only while a run is active. The CSS rule `#draft:not(:empty) + #thinking { display: none }` hides it while text streams.
- Long words and tool output use `break-words`; `pre` blocks scroll inside with `max-h-80 overflow-auto`.

### D6. One client script
`static/app.js` replaces the inline script. It uses event delegation on `document`, because `#controls` is replaced on every run change:
- `keydown` in a prompt textarea: Enter without Shift and without `event.isComposing` calls `form.requestSubmit()` when the text is not blank; otherwise Enter does nothing.
- `input`: set the height from `scrollHeight`, with CSS `max-h-48` as the cap.
- `htmx:sseBeforeMessage`: keep the duplicate guard and record whether `#scroller` is at the bottom (within 40 px).
- `htmx:sseMessage`: scroll `#scroller` to the bottom if it was at the bottom before.

### D7. Tests
- Unit tests in `tests/unit/test_rendering.py` pin the filters: Markdown list, escaped `<script>`, rejected `javascript:` link, `tool_summary`, and `pretty_json`.
- `tests/unit/test_web.py` assertions follow the new markup.
- The fakes get prompt words: `MARKDOWN` (answer with a bold list), `HTML` (answer with a script tag), `LONG` (40 slow lines).
- New e2e tests: Enter and Shift+Enter, Markdown list, escaped HTML, tool row status running then done, expanded JSON, thinking indicator, auto-scroll and kept position, dark color scheme, 375 px viewport, and a check that every page request goes to the app host.
- E2E tests select by ids, `data-status`, and roles, not by Tailwind classes.

## Risks / Trade-offs

- [Tailwind misses classes that only appear in Python or JavaScript] → `@source` lists `rendering.py`; `app.js` adds no classes.
- [Release downloads break the build when an asset changes] → `ADD --checksum` fails loudly; bumping a version means updating one line and one checksum.
- [Partial Markdown renders oddly while streaming, for example an open code fence] → accepted; the final message renders the full text.
- [`h-dvh` support in old browsers] → falls back to normal page scroll; the composer stays reachable.

## Migration Plan

Rebuild and restart: `docker compose up -d --build`. Stored events do not change. Rollback is the previous image.
