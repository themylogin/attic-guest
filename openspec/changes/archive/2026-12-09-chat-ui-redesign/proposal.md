# Proposal

## Why

The web UI works but looks unfinished: browser-default controls, a narrow column, raw JSON tool output, and plain-text answers. A guest chat page needs to look and feel like a familiar chatbot, so this change moves the UI onto a common toolkit.

## What Changes

- Style every page with Tailwind CSS and daisyUI. The standalone Tailwind CLI builds one CSS file in a Docker build stage. The host and the runtime image get no Node.
- Main screen: a centered prompt card in a chatbot style.
- Conversation page: full-height layout, a scrolling message list, and the prompt pinned to the bottom of the screen.
- Prompt box on both screens: grows with its text, Enter sends, Shift+Enter adds a new line. During a run it is disabled and shows a spinner.
- User messages show as chat bubbles. Assistant answers render as Markdown on the server, with raw HTML disabled.
- Each tool call shows as one compact row: tool name, short argument summary, and status (running, done, error). The row expands to pretty-printed arguments and result, with a height limit.
- The message list scrolls to the bottom while new content streams in, unless the visitor has scrolled up.
- A "thinking" indicator shows while the model works and no text has arrived yet.
- Colors follow the operating system light or dark setting.
- Pages work on phone-width screens without horizontal scrolling.
- URLs, form fields, HTTP behavior, and the event stream protocol stay the same. E2E selectors change with the new markup.

## Capabilities

### New Capabilities

- `prompt-composer`: keyboard and sizing behavior of the prompt box on the main screen and the conversation page.
- `page-appearance`: color scheme, narrow-screen layout, and locally served styles shared by all pages.

### Modified Capabilities

- `conversation-view`: tool calls become compact expandable rows with a status. New requirements cover Markdown answers, auto-scroll, and the thinking indicator.

## Impact

- Templates and static files in `attic_guest/templates/` and `attic_guest/static/`. The hand-written `style.css` goes away.
- `Dockerfile`: new CSS build stage with the Tailwind standalone binary and the vendored `daisyui.mjs`.
- New Python dependency: `markdown-it-py`.
- `tests/fakes/app.py`: unique tool call ids per call, as the real API returns.
- Unit tests for rendered HTML and all e2e tests: selectors and assertions follow the new markup.
