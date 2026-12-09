# Proposal

## Why

The chat is open to anyone with the URL, and every message costs a model run. Today nothing stops one visitor from sending thousands of messages a day, and a trace in Langfuse does not say which visitor sent it.

## What Changes

- The app learns the visitor's IP address. A new required setting `TRUSTED_PROXY` holds the address or network of the reverse proxy. When a request comes from that proxy, the app takes the IP from the `X-Real-IP` header. Otherwise it uses the peer address.
- Each IP may start at most 100 assistant runs in any rolling 24-hour window. A run starts when a visitor sends a message: a new conversation or a follow-up. Page views and event streams do not count.
- Over the limit, the app still stores the visitor's message, but starts no run. In place of the assistant answer, the conversation shows a notice: too many requests, try again in N hours M minutes. The wait is the time until the oldest counted request leaves the window. Refused messages do not count toward the limit.
- The Langfuse trace of every run carries the visitor's IP as the user id.
- `.env`, the test environments, and the README gain `TRUSTED_PROXY`.

Assumptions recorded here:
- The notice is in English. The model is not called, so no translation happens.
- `TRUSTED_PROXY` names one proxy as an IP address or a CIDR network. Only `X-Real-IP` is read; `X-Forwarded-For` is ignored.

## Capabilities

### New Capabilities

- `request-limits`: how the app finds the visitor's IP, how it counts assistant runs per IP, and what the visitor sees when the limit is reached.

### Modified Capabilities

- `assistant-run`: the Langfuse trace carries the visitor's IP as user id.
- `conversation-view`: the page shows the limit notice as an event in the conversation.
- `local-deployment`: `TRUSTED_PROXY` joins the required configuration.

## Impact

- `attic_guest/settings.py`: `TRUSTED_PROXY`.
- `attic_guest/web.py`: client IP, limit check before each run start, notice event.
- New `attic_guest/limits.py` and a new table with one row per counted request, plus an Alembic migration.
- `attic_guest/runs.py`: the run receives the IP and sets it as Langfuse user id.
- `attic_guest/events.py`: new event kind `rate_limited`.
- `attic_guest/templates/_event.html`: renders the notice.
- `compose.yaml`, `compose.e2e.yaml`, `README.md`: `TRUSTED_PROXY`.
- Unit tests for IP resolution, the limit, the notice text, and the trace user id.
