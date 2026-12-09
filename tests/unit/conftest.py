import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from attic_guest.app import create_app
from attic_guest.db import create_engine


@pytest.fixture
async def engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncEngine]:
    url = f"sqlite+aiosqlite:///{tmp_path}/test.db"
    monkeypatch.setenv("DATABASE_URL", url)
    migrate = await asyncio.create_subprocess_exec("alembic", "upgrade", "head", stderr=asyncio.subprocess.DEVNULL)
    assert await migrate.wait() == 0
    engine = create_engine(url)
    yield engine
    await engine.dispose()


@pytest.fixture
async def app(engine: AsyncEngine) -> AsyncIterator[FastAPI]:
    app = create_app()
    async with app.router.lifespan_context(app):
        yield app
