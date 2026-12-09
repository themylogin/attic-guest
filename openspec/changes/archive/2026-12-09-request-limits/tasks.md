# Tasks

## 1. Settings and storage

- [x] 1.1 Add `trusted_proxy` to `Settings` as `ipaddress.ip_network(os.environ["TRUSTED_PROXY"])` (D1); add `TRUSTED_PROXY: 127.0.0.1` to the test env in `compose.yaml` and the web env in `compose.e2e.yaml` (D7); verify `test_settings.py` shows `KeyError('TRUSTED_PROXY')` when missing and a parsed `/16` network for `172.18.0.0/16`.
- [x] 1.2 Add the `Request` model to `db.py` and the migration `2026-12-09_<HH-MM>-requests.py` with the table and the `(ip, created_at)` index (D3); verify `alembic upgrade head` in the test fixture creates the table and `downgrade -1` drops it.
- [x] 1.3 Add `attic_guest/limits.py` with `RequestLimiter.reserve` and `notice` (D3, D4); verify `tests/unit/test_limits.py`: 100 reservations pass, the 101st returns the wait from a row 23 h 5 min 30 s old, a row 24 h 1 s old is ignored, another IP passes, and `notice` gives "54 minutes", "22 hours 30 minutes", "23 hours".

## 2. Routes and events

- [x] 2.1 Add `visitor_ip` and `trusted_proxy` on `Services` in `web.py` (D2); verify unit tests for a trusted peer with the header, an untrusted peer with the header, and a trusted peer without the header.
- [x] 2.2 Add the `rate_limited` event kind: draft reset in `EventLog.record`, warning box and live branch in `_event.html` (D5); verify a unit test renders the stored notice as `alert alert-warning` after the user message with `data-state="idle"` and an enabled prompt box.
- [x] 2.3 Wire both POST routes: store the message, call `reserve`, start the run or record the notice (D4); verify unit tests where the 101st `POST /conversations` and a follow-up over the limit redirect, the page shows the notice text with the computed wait, `/_requests` holds no model call for it, and a later follow-up is accepted; verify page views and `/events` do not add rows.

## 3. Langfuse

- [x] 3.1 Pass the IP through `Runner.start` and `run_turn` into `propagate_attributes(user_id=ip)` (D6); verify `test_runs.py` finds `203.0.113.7` in the OTLP trace body of a run started with that IP, and the session id check still passes.

## 4. Integration check

- [x] 4.1 Add `TRUSTED_PROXY` to the README configuration table with the Docker bridge CIDR advice, and a paragraph on the 100-per-day limit and the notice (D7); verify the README matches the code and the spec text.
- [x] 4.2 Run `test`, `check`, and the e2e profile from a clean build; verify all pass.

## Workflow follow-up

- Live check dropped by the owner: `.env` had no `TRUSTED_PROXY` at implementation time. Set it before `docker compose up`; the web service stops without it.
