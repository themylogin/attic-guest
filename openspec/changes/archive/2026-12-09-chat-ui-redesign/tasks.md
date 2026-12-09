# Tasks

## 1. CSS toolchain

- [x] 1.1 Add the `css` stage to `Dockerfile` (D1) with pinned `ADD --checksum` for Tailwind v4.3.5 and daisyUI v5.8.3, and `attic_guest/styles/app.css`; copy the output into the `app` stage; verify `docker compose build` succeeds and the image holds a minified `attic_guest/static/app.css` that contains daisyUI and `prose` rules.
- [x] 1.2 Load `app.css` in `base.html` instead of `style.css`, delete `style.css`, and set `<meta name="color-scheme" content="light dark">`; verify the unit test for served assets checks `/static/app.css` with HTTP 200.

## 2. Rendering helpers

- [x] 2.1 Add `markdown-it-py`, write `attic_guest/rendering.py` with `markdown`, `pretty_json`, and `tool_summary` (D2, D3), and register the filters in `app.py`; verify `tests/unit/test_rendering.py` covers a bold list, an escaped `<script>`, a rejected `javascript:` link, a kept `https:` link, a table, summary cut at 80 characters, and non-JSON input.
- [x] 2.2 Render the `draft` SSE event through the `markdown` filter; verify the SSE unit test sees `<p>You own</p>` in the draft data.

## 3. Templates

- [x] 3.1 Rewrite `index.html` as a hero with a centered prompt card (D5); verify the main-screen unit test still finds one textarea and one submit button.
- [x] 3.2 Rewrite `conversation.html`, `_event.html`, and `_controls.html` with the chat layout, bubbles, Markdown answers, failure alert, composer with spinner, and `#thinking` (D5); verify unit tests render each event kind and the running state.
- [x] 3.3 Implement tool rows with status badge and result block, the `results` map in the page route, and out-of-band swaps from `tool_result` (D4); verify unit tests for a running row, a done row, an error row, and the `tool_result` fragment's out-of-band ids.
- [x] 3.4 Make fake tool call ids unique as `call_<name>_<n>`; verify the run-loop unit tests pass with the new ids.

## 4. Client script

- [x] 4.1 Write `static/app.js` (D6) with Enter to send, auto-grow, the duplicate guard, and auto-scroll, and load it from `base.html`; verify the e2e tests in group 5 that cover these behaviors pass.

## 5. End-to-end tests

- [x] 5.1 Add fake prompt words `MARKDOWN`, `HTML`, and `LONG` (D7); verify a unit test against the fakes service sees each scripted answer.
- [x] 5.2 Update the existing e2e tests to the new selectors; verify all 7 pass.
- [x] 5.3 Add e2e tests for Enter sends, Shift+Enter newline, and Enter on whitespace; verify they pass.
- [x] 5.4 Add e2e tests for the Markdown list, escaped HTML, tool row running then done, and expanded pretty JSON; verify they pass.
- [x] 5.5 Add e2e tests for the thinking indicator, auto-scroll at the bottom, and kept position after scrolling up with `LONG`; verify they pass.
- [x] 5.6 Add e2e tests for dark color scheme, no horizontal scroll at 375 px, and all requests going to the app host; verify they pass.

## 6. Integration check

- [x] 6.1 Run `docker compose build`, the `test` and `check` services, and the e2e suite; verify all green.
- [x] 6.2 Start the real stack with `docker compose up -d --build`, run one real conversation, and ask the user to check the main screen and the conversation page in a browser, in light and dark mode and on a phone; verify the user confirms the look.
- [x] 6.3 Update `README.md` for the CSS build and the version bump steps; verify each documented command runs as written.
