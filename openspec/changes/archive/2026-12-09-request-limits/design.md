# Design

## Context

Two routes start a run: `create_conversation` and `add_message` in `attic_guest/web.py`. Both call `Runner.start(conversation_id)`, which opens the Langfuse observation in `run_turn` with `propagate_attributes(session_id=conversation_id)`. The app knows nothing about the visitor. Settings are a frozen dataclass read from `os.environ` with `KeyError` on a missing name. The schema lives in Alembic migrations named `%Y-%m-%d_%H-%M-{slug}.py`.

In unit tests `httpx.ASGITransport` reports the peer as `127.0.0.1`. The fakes service logs every request body, including the gzip OTLP posts of the Langfuse SDK, at `/_requests`. `test_run_is_traced_with_conversation_as_session` already reads them after `get_client().flush()`.

See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- One place that decides the visitor IP. One place that counts and refuses.
- The limit survives a restart: counts live in the database, not in memory.
- The notice is a stored event, so a reload and a shared link show it the same way.

**Non-Goals:**
- Limits per conversation, per key, or on tokens.
- Pruning old request rows. 100 rows per IP per day is small.
- Reading `X-Forwarded-For` or a chain of proxies.

## Decisions

### D1. `TRUSTED_PROXY` is an `ipaddress` network
`Settings.trusted_proxy` holds `ipaddress.ip_network(os.environ["TRUSTED_PROXY"])`. A plain address parses as a `/32` or `/128` network, so one setting covers both forms without extra code. An invalid value raises `ValueError` at startup, which stops the service like a missing name does.

Why a network: the proxy on the Docker host reaches the container through the bridge gateway. That address is stable per network but not per host, so a CIDR such as `172.16.0.0/12` is the robust value.

### D2. Visitor IP in `web.py`
`visitor_ip(request, trusted_proxy)` returns `request.headers["x-real-ip"]` when `ip_address(request.client.host)` is in `trusted_proxy` and the header is present. Otherwise it returns `request.client.host`. `Services` gains `trusted_proxy`.

Alternative: Uvicorn `--proxy-headers` with `--forwarded-allow-ips`. It reads `X-Forwarded-For`, not `X-Real-IP`, so it does not match the user's proxy setup.

### D3. Counting in a table
New table `requests` with `id`, `ip`, `created_at`, and an index on `(ip, created_at)`. New module `attic_guest/limits.py` with `RequestLimiter(sessions)` and one method `reserve(ip) -> timedelta | None`:

1. `SELECT created_at FROM requests WHERE ip = :ip AND created_at > now - 24h ORDER BY created_at LIMIT 1`.
2. If the count of such rows is below 100: insert a row for `ip`, return `None`.
3. Otherwise return `oldest + 24h - now`.

Both statements run in one `sessions.begin()` block. SQLite serializes writers, so two parallel requests from one IP cannot both pass at 99. The count and oldest row come from one query: `SELECT COUNT(*), MIN(created_at)`.

Alternatives: in-memory counter (lost on restart; the proposal wants the refused visitor to wait, not to retry after a redeploy); a column on `conversations` (does not count follow-ups).

### D4. Refusal flow in the routes
Both POST routes:

1. Resolve `ip`.
2. Store the message as today. `create_conversation` sets `run_state="running"`; `add_user_message` claims it. This keeps the one-run-at-a-time rule unchanged.
3. `wait = await limiter.reserve(ip)`.
4. `wait is None`: `runner.start(conversation_id, ip)`.
5. Otherwise `events.record(conversation_id, "rate_limited", TextPayload(text=notice(wait)), run_state="idle")`.
6. Redirect to the conversation page as today.

The order "store, then reserve" keeps the message in the conversation, as the user asked. The `rate_limited` event with `run_state="idle"` returns the conversation to the idle state, so the page renders an enabled prompt box and no thinking indicator without new template logic for state.

`notice(wait)` in `limits.py` rounds the wait up to whole minutes and formats "N hours M minutes", "N hours", or "M minutes". Zero minutes after rounding becomes "1 minute" only when the wait is positive; with the window math above, wait is always positive when a refusal happens.

### D5. Event kind `rate_limited`
A new event kind, not an `assistant_message`. `to_input` in `runs.py` turns assistant messages into model context; the notice must never reach the model. `to_input` ignores unknown kinds already, so no change there. `EventLog.record` clears the draft for `assistant_message`, `run_finished`, `run_failed`; `rate_limited` joins that tuple so a stale draft cannot linger.

`_event.html` renders `rate_limited` as `<div role="status" class="alert alert-warning alert-soft break-words"><span>{{ p.text }}</span></div>`. A warning box, not the assistant prose style, so a notice from the app never looks like a model answer. The live branch of the template treats it like `run_failed` for the draft reset and the controls refresh.

### D6. IP to Langfuse as `user_id`
`Runner.start(conversation_id, ip)` and `run_turn(conversation_id, ip)` pass the IP to `propagate_attributes(session_id=conversation_id, user_id=ip)`. Langfuse then lists runs per visitor on its Users page and filters traces by user. `fail_interrupted_runs` records no trace and needs no IP.

Alternative: `metadata={"ip": ip}`. Searchable only through metadata filters; `user_id` is the built-in field for "who".

### D7. Environments
- `compose.yaml` test env and `compose.e2e.yaml` web env: `TRUSTED_PROXY: 127.0.0.1`. Unit tests then set the visitor IP with `X-Real-IP`. The e2e browser arrives from another container without the header, so its IP is the peer address, and the suite stays far below 100 runs.
- `README.md`: new row in the configuration table and one paragraph on the limit and the notice.

### D8. Tests
Unit tests in `tests/unit/test_limits.py` and `tests/unit/test_web.py`:
- `reserve` allows 100 rows and refuses the 101st with the wait computed from an inserted row 23 h 5 min 30 s old (rows inserted directly through the engine).
- `notice` formats "54 minutes", "22 hours 30 minutes", "23 hours".
- `visitor_ip` for the three header scenarios; untrusted peer uses `request.client.host`.
- Over the limit, `POST /conversations` redirects, the page holds the user message and the notice, no model request appears in `/_requests`, and the conversation accepts a follow-up.
- `test_settings.py`: a missing `TRUSTED_PROXY` raises `KeyError('TRUSTED_PROXY')`; `172.18.0.0/16` parses.
- `test_runs.py`: the OTLP body of a run started with IP `203.0.113.7` contains that string.

## Risks / Trade-offs

- [A wrong `TRUSTED_PROXY` makes every visitor share the proxy address and hit the limit together] → the README names the Docker bridge case and recommends a CIDR; the limit notice makes the symptom visible at once.
- [A visitor behind a shared NAT shares the budget with others] → accepted; 100 runs per day is generous for a household or office.
- [Clock jumps on the host move the window] → accepted; the window is 24 hours and a one-off jump heals itself.
