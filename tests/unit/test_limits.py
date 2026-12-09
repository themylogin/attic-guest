from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from attic_guest.db import Request
from attic_guest.limits import RequestLimiter, notice


async def test_hundred_reservations_pass_then_the_next_waits(engine: AsyncEngine) -> None:
    limiter = RequestLimiter(async_sessionmaker(engine))
    now = datetime.now(UTC).replace(tzinfo=None)
    async with AsyncSession(engine) as session:
        session.add(Request(ip="203.0.113.7", created_at=now - timedelta(hours=23, minutes=5, seconds=30)))
        session.add(Request(ip="203.0.113.7", created_at=now - timedelta(hours=24, seconds=1)))
        await session.commit()

    passed = [await limiter.reserve("203.0.113.7") for _ in range(99)]
    refused = await limiter.reserve("203.0.113.7")
    other = await limiter.reserve("198.51.100.9")

    assert passed == [None] * 99
    assert refused is not None
    assert timedelta(minutes=54) < refused <= timedelta(minutes=54, seconds=31)
    assert other is None
    async with AsyncSession(engine) as session:
        count = await session.scalar(select(func.count()).select_from(Request).where(Request.ip == "203.0.113.7"))
    assert count == 101


def test_notice_wording() -> None:
    assert notice(timedelta(minutes=53, seconds=30)) == (
        "Too many requests from your address. Please try again in 54 minutes."
    )
    assert notice(timedelta(hours=22, minutes=30)) == (
        "Too many requests from your address. Please try again in 22 hours 30 minutes."
    )
    assert notice(timedelta(hours=23)) == "Too many requests from your address. Please try again in 23 hours."
