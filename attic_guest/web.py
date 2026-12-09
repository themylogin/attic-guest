from collections.abc import AsyncIterator
from dataclasses import dataclass
import ipaddress
from typing import Annotated

from fastapi import APIRouter, Form, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sse_starlette import EventSourceResponse, ServerSentEvent

from attic_guest.events import Draft, EventLog, TextPayload
from attic_guest.limits import RequestLimiter, notice
from attic_guest.rendering import markdown
from attic_guest.runs import Runner


@dataclass(frozen=True)
class Services:
    events: EventLog
    runner: Runner
    limiter: RequestLimiter
    trusted_proxy: ipaddress.IPv4Network | ipaddress.IPv6Network | None
    templates: Jinja2Templates


router = APIRouter()

MAX_MESSAGE_LENGTH = 1000


def services(request: Request) -> Services:
    found: Services = request.app.state.services
    return found


def visitor_ip(request: Request, trusted_proxy: ipaddress.IPv4Network | ipaddress.IPv6Network | None) -> str:
    assert request.client is not None
    peer = request.client.host
    header = request.headers.get("x-real-ip")
    if header and trusted_proxy is not None and ipaddress.ip_address(peer) in trusted_proxy:
        return header
    return peer


async def start_or_refuse(found: Services, conversation_id: str, ip: str) -> None:
    wait = await found.limiter.reserve(ip)
    if wait is None:
        found.runner.start(conversation_id, ip)
        return
    await found.events.record(conversation_id, "rate_limited", TextPayload(text=notice(wait)), run_state="idle")


@router.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return services(request).templates.TemplateResponse(request, "index.html")


@router.post("/conversations", response_model=None)
async def create_conversation(request: Request, text: Annotated[str, Form()] = "") -> RedirectResponse | HTMLResponse:
    text = text.replace("\r\n", "\n")
    if len(text) > MAX_MESSAGE_LENGTH:
        return HTMLResponse(f"Message is too long: at most {MAX_MESSAGE_LENGTH} characters.", status_code=400)
    if not text.strip():
        return RedirectResponse("/", status_code=303)
    found = services(request)
    conversation_id = await found.events.create_conversation(text)
    await start_or_refuse(found, conversation_id, visitor_ip(request, found.trusted_proxy))
    return RedirectResponse(f"/conversations/{conversation_id}", status_code=303)


@router.get("/conversations/{conversation_id}", response_class=HTMLResponse)
async def show_conversation(request: Request, conversation_id: str) -> HTMLResponse:
    found = services(request)
    run_state = await found.events.get_run_state(conversation_id)
    if run_state is None:
        raise HTTPException(404, "Conversation not found")
    events = await found.events.read(conversation_id)
    return found.templates.TemplateResponse(
        request,
        "conversation.html",
        {
            "conversation_id": conversation_id,
            "events": events,
            "running": run_state == "running",
            "last_seq": events[-1].seq,
            "results": {e.payload["call_id"]: e.payload for e in events if e.kind == "tool_result"},
        },
    )


@router.post("/conversations/{conversation_id}/messages", response_model=None)
async def add_message(
    request: Request, conversation_id: str, text: Annotated[str, Form()] = ""
) -> RedirectResponse | HTMLResponse:
    found = services(request)
    if await found.events.get_run_state(conversation_id) is None:
        raise HTTPException(404, "Conversation not found")
    text = text.replace("\r\n", "\n")
    if len(text) > MAX_MESSAGE_LENGTH:
        return HTMLResponse(f"Message is too long: at most {MAX_MESSAGE_LENGTH} characters.", status_code=400)
    if text.strip():
        if not await found.events.add_user_message(conversation_id, text):
            return HTMLResponse("A run is already active in this conversation.", status_code=409)
        await start_or_refuse(found, conversation_id, visitor_ip(request, found.trusted_proxy))
    return RedirectResponse(f"/conversations/{conversation_id}", status_code=303)


@router.get("/conversations/{conversation_id}/events")
async def stream_events(
    request: Request,
    conversation_id: str,
    after: int = 0,
    last_event_id: Annotated[int | None, Header()] = None,
) -> EventSourceResponse:
    found = services(request)
    if await found.events.get_run_state(conversation_id) is None:
        raise HTTPException(404, "Conversation not found")
    template = found.templates.get_template("_event.html")
    context = {"live": True, "conversation_id": conversation_id, "results": {}, "running": True}

    async def generate() -> AsyncIterator[ServerSentEvent]:
        last_sent = max(after, last_event_id or 0)
        with found.events.subscribe(conversation_id) as queue:
            for event in await found.events.read(conversation_id, after=last_sent):
                yield ServerSentEvent(
                    id=str(event.seq),
                    event="append",
                    data=template.render(**context, event=event),
                )
                last_sent = event.seq
            while True:
                item = await queue.get()
                if isinstance(item, Draft):
                    yield ServerSentEvent(event="draft", data=str(markdown(item.text)))
                elif item.seq > last_sent:
                    yield ServerSentEvent(
                        id=str(item.seq),
                        event="append",
                        data=template.render(**context, event=item),
                    )
                    last_sent = item.seq

    return EventSourceResponse(generate())
