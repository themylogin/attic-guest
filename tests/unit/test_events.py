from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from attic_guest.app import create_app
from attic_guest.db import Conversation
from attic_guest.events import Draft, EventLog, StoredEvent


async def test_record_assigns_increasing_seq(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Hi")

    await events.record(conversation_id, "run_started", {})
    await events.record(conversation_id, "assistant_message", {"text": "Hello"})

    assert await events.read(conversation_id) == [
        StoredEvent(seq=1, kind="user_message", payload={"text": "Hi"}),
        StoredEvent(seq=2, kind="run_started", payload={}),
        StoredEvent(seq=3, kind="assistant_message", payload={"text": "Hello"}),
    ]


async def test_seq_is_per_conversation(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    first = await events.create_conversation("One")
    second = await events.create_conversation("Two")

    assert [e.seq for e in await events.read(first)] == [1]
    assert [e.seq for e in await events.read(second)] == [1]


async def test_read_after_cursor_returns_only_newer_events(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Hi")
    await events.record(conversation_id, "run_started", {})
    await events.record(conversation_id, "run_finished", {})

    assert [e.kind for e in await events.read(conversation_id, after=1)] == ["run_started", "run_finished"]


async def test_subscriber_receives_published_events(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Hi")

    with events.subscribe(conversation_id) as queue:
        await events.record(conversation_id, "run_started", {})
        events.set_draft(conversation_id, "Hel")

        assert queue.get_nowait() == StoredEvent(seq=2, kind="run_started", payload={})
        assert queue.get_nowait() == Draft(text="Hel")


async def test_late_subscriber_gets_draft_snapshot_until_message_recorded(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Hi")
    events.set_draft(conversation_id, "Hello wor")

    with events.subscribe(conversation_id) as queue:
        assert queue.get_nowait() == Draft(text="Hello wor")

    await events.record(conversation_id, "assistant_message", {"text": "Hello world"})
    with events.subscribe(conversation_id) as queue:
        assert queue.empty()


async def test_user_message_rejected_while_running(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    conversation_id = await events.create_conversation("Hi")

    assert await events.add_user_message(conversation_id, "Again") is False

    await events.record(conversation_id, "run_finished", {}, run_state="idle")
    assert await events.add_user_message(conversation_id, "Again") is True
    assert await events.get_run_state(conversation_id) == "running"


async def test_startup_fails_interrupted_runs(engine: AsyncEngine) -> None:
    async with async_sessionmaker(engine).begin() as session:
        session.add(Conversation(id="c-running", run_state="running"))
        session.add(Conversation(id="c-idle", run_state="idle"))

    app: FastAPI = create_app()
    async with app.router.lifespan_context(app):
        pass

    events = EventLog(async_sessionmaker(engine))
    assert await events.read("c-running") == [
        StoredEvent(seq=1, kind="run_failed", payload={"reason": "interrupted by restart"})
    ]
    assert await events.get_run_state("c-running") == "idle"
    assert await events.read("c-idle") == []
