import asyncio
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, TypedDict
import uuid

from sqlalchemy import func, insert, literal, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from attic_guest.db import Conversation, Event


class TextPayload(TypedDict):
    text: str


class ToolCallPayload(TypedDict):
    call_id: str
    name: str
    arguments: str


class ToolResultPayload(TypedDict):
    call_id: str
    name: str
    content: str
    is_error: bool


class RunFailedPayload(TypedDict):
    reason: str


@dataclass(frozen=True)
class StoredEvent:
    seq: int
    kind: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class Draft:
    text: str


class EventLog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions
        self._subscribers: defaultdict[str, set[asyncio.Queue[StoredEvent | Draft]]] = defaultdict(set)
        self._drafts: dict[str, str] = {}

    async def create_conversation(self, text: str) -> str:
        conversation_id = str(uuid.uuid4())
        async with self._sessions.begin() as session:
            session.add(Conversation(id=conversation_id, run_state="running"))
            await session.flush()
            event = await self._append(session, conversation_id, "user_message", TextPayload(text=text))
        self._publish(conversation_id, event)
        return conversation_id

    async def add_user_message(self, conversation_id: str, text: str) -> bool:
        async with self._sessions.begin() as session:
            claimed = await session.scalar(
                update(Conversation)
                .where(Conversation.id == conversation_id, Conversation.run_state == "idle")
                .values(run_state="running")
                .returning(Conversation.id)
            )
            if claimed is None:
                return False
            event = await self._append(session, conversation_id, "user_message", TextPayload(text=text))
        self._publish(conversation_id, event)
        return True

    async def record(
        self, conversation_id: str, kind: str, payload: Any, *, run_state: str | None = None
    ) -> StoredEvent:
        async with self._sessions.begin() as session:
            if run_state is not None:
                await session.execute(
                    update(Conversation).where(Conversation.id == conversation_id).values(run_state=run_state)
                )
            event = await self._append(session, conversation_id, kind, payload)
        if kind in ("assistant_message", "run_finished", "run_failed", "rate_limited"):
            self._drafts.pop(conversation_id, None)
        self._publish(conversation_id, event)
        return event

    async def fail_interrupted_runs(self) -> None:
        async with self._sessions() as session:
            running = (await session.scalars(select(Conversation.id).where(Conversation.run_state == "running"))).all()
        for conversation_id in running:
            await self.record(
                conversation_id, "run_failed", RunFailedPayload(reason="interrupted by restart"), run_state="idle"
            )

    async def get_run_state(self, conversation_id: str) -> str | None:
        async with self._sessions() as session:
            return await session.scalar(select(Conversation.run_state).where(Conversation.id == conversation_id))

    async def read(self, conversation_id: str, *, after: int = 0) -> list[StoredEvent]:
        async with self._sessions() as session:
            rows = await session.scalars(
                select(Event).where(Event.conversation_id == conversation_id, Event.seq > after).order_by(Event.seq)
            )
            return [StoredEvent(seq=row.seq, kind=row.kind, payload=row.payload) for row in rows]

    def set_draft(self, conversation_id: str, text: str) -> None:
        self._drafts[conversation_id] = text
        self._publish(conversation_id, Draft(text=text))

    @contextmanager
    def subscribe(self, conversation_id: str) -> Iterator[asyncio.Queue[StoredEvent | Draft]]:
        queue: asyncio.Queue[StoredEvent | Draft] = asyncio.Queue()
        if conversation_id in self._drafts:
            queue.put_nowait(Draft(text=self._drafts[conversation_id]))
        self._subscribers[conversation_id].add(queue)
        try:
            yield queue
        finally:
            self._subscribers[conversation_id].discard(queue)
            if not self._subscribers[conversation_id]:
                del self._subscribers[conversation_id]

    async def _append(self, session: AsyncSession, conversation_id: str, kind: str, payload: Any) -> StoredEvent:
        next_seq = select(
            literal(conversation_id),
            func.coalesce(func.max(Event.seq), 0) + 1,
            literal(kind),
            literal(payload, Event.payload.type),
            func.now(),
        ).where(Event.conversation_id == conversation_id)
        seq = await session.scalar(
            insert(Event)
            .from_select(["conversation_id", "seq", "kind", "payload", "created_at"], next_seq)
            .returning(Event.seq)
        )
        assert seq is not None
        return StoredEvent(seq=seq, kind=kind, payload=dict(payload))

    def _publish(self, conversation_id: str, item: StoredEvent | Draft) -> None:
        for queue in self._subscribers.get(conversation_id, ()):
            queue.put_nowait(item)
