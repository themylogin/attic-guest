from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from attic_guest.db import Conversation, Event


async def test_events_read_back_in_seq_order(engine: AsyncEngine) -> None:
    async with AsyncSession(engine) as session:
        session.add(Conversation(id="c1", run_state="idle"))
        session.add_all(
            [
                Event(conversation_id="c1", seq=2, kind="tool_call", payload={"name": "search_assets"}),
                Event(conversation_id="c1", seq=3, kind="assistant_message", payload={"text": "Done."}),
                Event(conversation_id="c1", seq=1, kind="user_message", payload={"text": "Hi"}),
            ]
        )
        await session.commit()

    async with AsyncSession(engine) as session:
        events = (await session.scalars(select(Event).where(Event.conversation_id == "c1").order_by(Event.seq))).all()

    assert [(e.seq, e.kind) for e in events] == [(1, "user_message"), (2, "tool_call"), (3, "assistant_message")]
