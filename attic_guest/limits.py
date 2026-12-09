from datetime import UTC, datetime, timedelta
import math

from sqlalchemy import DateTime, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from attic_guest.db import Request


class RequestLimiter:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def reserve(self, ip: str) -> timedelta | None:
        now = datetime.now(UTC).replace(tzinfo=None)
        window_start = now - timedelta(hours=24)
        async with self._sessions.begin() as session:
            row = (
                await session.execute(
                    select(func.count(), func.min(Request.created_at, type_=DateTime)).where(
                        Request.ip == ip, Request.created_at > window_start
                    )
                )
            ).one()
            count, oldest = row
            if count < 100:
                session.add(Request(ip=ip, created_at=now))
                return None
        oldest_leaves_window: datetime = oldest + timedelta(hours=24)
        return oldest_leaves_window - now


def notice(wait: timedelta) -> str:
    minutes = math.ceil(wait.total_seconds() / 60)
    hours, minutes = divmod(minutes, 60)
    parts: list[str] = []
    if hours:
        parts.append(f"{hours} hours")
    if minutes:
        parts.append(f"{minutes} minutes")
    return f"Too many requests from your address. Please try again in {' '.join(parts)}."
