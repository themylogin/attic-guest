import asyncio
import re
import socket

from fastapi import FastAPI
import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
import uvicorn

from attic_guest.db import Conversation
from attic_guest.events import EventLog, StoredEvent


async def test_main_screen_has_one_prompt_and_button(app: FastAPI) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        response = await client.get("/")

    assert response.status_code == 200
    assert response.text.count("<textarea") == 1
    assert response.text.count("<button") == 1


async def test_whitespace_prompt_redirects_home_without_conversation(app: FastAPI, engine: AsyncEngine) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        response = await client.post("/conversations", data={"text": "   "})

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    async with async_sessionmaker(engine)() as session:
        assert await session.scalar(select(func.count()).select_from(Conversation)) == 0


async def test_prompt_creates_conversation_and_redirects(app: FastAPI) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        first = await client.post("/conversations", data={"text": "HELLO one"})
        second = await client.post("/conversations", data={"text": "HELLO two"})
        page = await client.get(first.headers["location"])

    assert first.status_code == 303
    assert re.fullmatch(r"/conversations/[0-9a-f-]{36}", first.headers["location"])
    assert first.headers["location"] != second.headers["location"]
    assert "HELLO one" in page.text


async def test_conversation_page_renders_every_event_kind(app: FastAPI, engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Where are the <drills>?")
    await events.record(conversation_id, "run_started", {})
    await events.record(
        conversation_id, "tool_call", {"call_id": "c1", "name": "list_assets", "arguments": '{"query": "drill"}'}
    )
    await events.record(conversation_id, "tool_call", {"call_id": "c2", "name": "get_asset", "arguments": '{"id": 7}'})
    await events.record(
        conversation_id,
        "tool_result",
        {"call_id": "c1", "name": "list_assets", "content": "Red drill in Garage", "is_error": False},
    )
    await events.record(
        conversation_id, "tool_result", {"call_id": "c2", "name": "get_asset", "content": "not found", "is_error": True}
    )
    await events.record(conversation_id, "assistant_message", {"text": "One drill, in the *garage*."})
    await events.record(conversation_id, "run_failed", {"reason": "model exploded"}, run_state="idle")

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        page = (await client.get(f"/conversations/{conversation_id}")).text

    assert "Where are the &lt;drills&gt;?" in page
    assert '<div id="tool-c1" data-tool="list_assets" class="collapse' in page
    assert "query: drill" in page
    assert "{\n  &#34;query&#34;: &#34;drill&#34;\n}" in page
    assert re.search(r'id="tool-c1-status" data-status="done"', page)
    assert "Red drill in Garage" in page
    assert re.search(r'id="tool-c2-status" data-status="error"', page)
    assert "not found" in page
    assert "<p>One drill, in the <em>garage</em>.</p>" in page
    assert "Run failed: model exploded" in page
    assert page.index("Where are the") < page.index("list_assets") < page.index("One drill") < page.index("Run failed")
    assert 'data-state="idle"' in page
    assert re.search(r'<div id="thinking"\s+hidden', page)
    assert f'sse-connect="/conversations/{conversation_id}/events?after=8"' in page


async def test_running_conversation_shows_processing_and_disabled_form(app: FastAPI, engine: AsyncEngine) -> None:
    conversation_id = await EventLog(async_sessionmaker(engine)).create_conversation("Hi")

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        page = (await client.get(f"/conversations/{conversation_id}")).text

    assert 'data-state="running"' in page
    assert "<fieldset disabled" in page
    assert '<span class="loading loading-spinner"></span>' in page
    assert re.search(r'<div id="thinking"\s+class=', page)


async def test_unknown_conversation_is_404(app: FastAPI) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        page = await client.get("/conversations/does-not-exist")
        message = await client.post("/conversations/does-not-exist/messages", data={"text": "Hi"})
        stream = await client.get("/conversations/does-not-exist/events")

    assert (page.status_code, message.status_code, stream.status_code) == (404, 404, 404)


async def test_follow_up_rejected_while_running(app: FastAPI, engine: AsyncEngine) -> None:
    conversation_id = await EventLog(async_sessionmaker(engine)).create_conversation("Hi")

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        response = await client.post(f"/conversations/{conversation_id}/messages", data={"text": "Again"})

    assert response.status_code == 409
    assert response.text == "A run is already active in this conversation."


async def test_follow_up_starts_new_run(app: FastAPI, engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Hi")
    await events.record(conversation_id, "run_finished", {}, run_state="idle")

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        response = await client.post(f"/conversations/{conversation_id}/messages", data={"text": "HELLO again"})

    assert response.status_code == 303
    assert response.headers["location"] == f"/conversations/{conversation_id}"
    recorded = await events.read(conversation_id)
    assert (recorded[2].kind, recorded[2].payload) == ("user_message", {"text": "HELLO again"})


async def test_event_stream_replays_after_cursor_then_streams_live(app: FastAPI, engine: AsyncEngine) -> None:
    events: EventLog = app.state.services.events
    conversation_id = await events.create_conversation("Hi")
    await events.record(conversation_id, "run_started", {})
    await events.record(conversation_id, "tool_call", {"call_id": "c1", "name": "list_assets", "arguments": "{}"})
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_level="warning"))
    serving = asyncio.create_task(server.serve(sockets=[listener]))

    received: list[str] = []
    async with httpx.AsyncClient() as client:
        async with client.stream(
            "GET",
            f"http://127.0.0.1:{port}/conversations/{conversation_id}/events?after=1",
            headers={"Last-Event-ID": "2"},
        ) as response:
            lines = response.aiter_lines()
            while len([line for line in received if line.startswith("id:")]) < 1:
                received.append(await anext(lines))
            events.set_draft(conversation_id, "You own")
            await events.record(conversation_id, "assistant_message", {"text": "You own 2 drills."})
            while len([line for line in received if line.startswith("id:")]) < 2 or received[-1] != "":
                received.append(await anext(lines))
    server.should_exit = True
    await serving

    assert [line for line in received if line.startswith(("id:", "event:"))] == [
        "id: 3",
        "event: append",
        "event: draft",
        "id: 4",
        "event: append",
    ]
    assert "data: <p>You own</p>" in received
    assert any("You own 2 drills." in line for line in received)


async def test_page_scripts_are_served(app: FastAPI) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        page = (await client.get("/")).text
        htmx = await client.get("/static/htmx.min.js")
        sse = await client.get("/static/sse.min.js")
        script = await client.get("/static/app.js")
        styles = await client.get("/static/app.css")

    assert '<link rel="stylesheet" href="/static/app.css">' in page
    assert '<script src="/static/htmx.min.js"></script>' in page
    assert '<script src="/static/sse.min.js"></script>' in page
    assert '<script src="/static/app.js" defer></script>' in page
    assert (htmx.status_code, sse.status_code, script.status_code, styles.status_code) == (200, 200, 200, 200)
    assert 'htmx.defineExtension("sse"' in sse.text
    assert ".chat-bubble" in styles.text
    assert ".prose" in styles.text


async def test_tool_call_without_result_is_running_while_run_is_active(app: FastAPI, engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Hi")
    await events.record(conversation_id, "tool_call", {"call_id": "c1", "name": "list_assets", "arguments": "{}"})

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        page = (await client.get(f"/conversations/{conversation_id}")).text

    assert re.search(r'id="tool-c1-status" data-status="running"', page)


async def test_live_tool_result_swaps_status_and_result(app: FastAPI) -> None:
    template = app.state.services.templates.get_template("_event.html")
    result = StoredEvent(
        seq=5,
        kind="tool_result",
        payload={"call_id": "c1", "name": "list_assets", "content": '{"count": 3}', "is_error": False},
    )

    fragment = template.render(live=True, conversation_id="x", results={}, running=True, event=result)

    assert '<span id="event-5" hidden></span>' in fragment
    assert re.search(r'id="tool-c1-status" data-status="done" hx-swap-oob="true"', fragment)
    assert '<div id="tool-c1-result" hx-swap-oob="true">' in fragment
    assert "{\n  &#34;count&#34;: 3\n}" in fragment


async def test_long_message_is_rejected(app: FastAPI, engine: AsyncEngine) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        response = await client.post("/conversations", data={"text": "x" * 1001})

    assert response.status_code == 400
    assert response.text == "Message is too long: at most 1000 characters."
    async with async_sessionmaker(engine)() as session:
        assert await session.scalar(select(func.count()).select_from(Conversation)) == 0


async def test_message_at_limit_counts_newlines_once(app: FastAPI) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        response = await client.post("/conversations", data={"text": "HELLO\r\n" + "x" * 993})

    assert response.status_code == 303


async def test_long_follow_up_is_rejected(app: FastAPI, engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Hi")
    await events.record(conversation_id, "run_finished", {}, run_state="idle")

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        response = await client.post(f"/conversations/{conversation_id}/messages", data={"text": "x" * 1001})

    assert response.status_code == 400
    assert [e.kind for e in await events.read(conversation_id)] == ["user_message", "run_finished"]


async def test_composers_limit_length(app: FastAPI, engine: AsyncEngine) -> None:
    conversation_id = await EventLog(async_sessionmaker(engine)).create_conversation("Hi")

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        index = (await client.get("/")).text
        page = (await client.get(f"/conversations/{conversation_id}")).text

    assert 'maxlength="1000"' in index
    assert 'maxlength="1000"' in page
