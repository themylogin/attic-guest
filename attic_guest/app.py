from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from langfuse import Langfuse
import langfuse.openai  # noqa: F401  # the import patches the OpenAI SDK so every completion is traced
from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import async_sessionmaker

from attic_guest.db import create_engine
from attic_guest.events import EventLog
from attic_guest.limits import RequestLimiter
from attic_guest.rendering import markdown, pretty_json, tool_summary
from attic_guest.runs import Runner
from attic_guest.settings import load_settings
from attic_guest.web import MAX_MESSAGE_LENGTH, Services, router


def create_app() -> FastAPI:
    settings = load_settings()
    engine = create_engine(settings.database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    events = EventLog(sessions)
    langfuse = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.langfuse_base_url,
    )
    runner = Runner(
        events=events,
        openai=AsyncOpenAI(api_key=settings.openai_key),
        attic_url=settings.attic_url,
        attic_key=settings.attic_key,
        instructions=(Path(__file__).parent / "instructions.md").read_text().format(attic_url=settings.attic_url),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await events.fail_interrupted_runs()
        yield
        await runner.stop()
        langfuse.flush()
        await engine.dispose()

    app = FastAPI(lifespan=lifespan)
    templates = Jinja2Templates(Path(__file__).parent / "templates")
    templates.env.filters.update(markdown=markdown, pretty_json=pretty_json, tool_summary=tool_summary)
    templates.env.globals["max_message_length"] = MAX_MESSAGE_LENGTH
    app.state.services = Services(
        events=events,
        runner=runner,
        limiter=RequestLimiter(sessions),
        trusted_proxy=settings.trusted_proxy,
        templates=templates,
    )
    app.include_router(router)
    app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
    return app
