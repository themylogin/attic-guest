import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
import gzip
import json
import struct
from typing import Any
import zlib

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

requests_seen: list[dict[str, Any]] = []

mcp = MCPServer("fake-attic")


@mcp.tool()
async def search_assets(query: str, wait: float = 0) -> str:
    """Search assets by text."""
    await asyncio.sleep(wait)
    return json.dumps(
        {
            "body": {
                "assets": [
                    {"id": "a1", "name": "Red drill", "location": {"id": "l1", "name": "Garage"}, "location_id": "l1"},
                    {"id": "a2", "name": "Blue drill", "location": {"id": "l2", "name": "Shed"}, "location_id": "l2"},
                ]
            },
            "status": 200,
        }
    )


@mcp.tool()
def get_asset(id: str) -> str:
    """Get one asset."""
    raise ToolError(f"asset {id} is not in the attic")


@mcp.tool()
def delete_asset(id: str) -> str:
    """Delete one asset."""
    raise ToolError("the model must never see this tool")


mcp_app = mcp.streamable_http_app(
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with mcp.session_manager.run():
        yield


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def record_and_authorize(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    body = await request.body()
    if request.headers.get("content-encoding") == "gzip":
        body = gzip.decompress(body)
    requests_seen.append(
        {
            "method": request.method,
            "path": request.url.path,
            "authorization": request.headers.get("authorization"),
            "body": body.decode("utf-8", errors="replace"),
        }
    )
    if request.url.path.startswith("/mcp") and request.headers.get("authorization") != "Bearer e2e-key":
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    return await call_next(request)


@app.get("/_requests")
async def list_requests() -> list[dict[str, Any]]:
    return requests_seen


@app.get("/files/drill.png")
async def drill_photo() -> Response:
    width, height = 600, 900
    rows = b"".join(b"\x00" + b"\xc0\x30\x30" * width for _ in range(height))

    def png_chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    image = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header) + png_chunk(b"IDAT", zlib.compress(rows))
    return Response(image + png_chunk(b"IEND", b""), media_type="image/png")


@app.post("/api/public/{path:path}")
async def langfuse_sink(path: str) -> dict[str, str]:
    return {}


prompts_by_response_id: dict[str, str] = {}
tool_calls_made: list[str] = []


def sse(payload: dict[str, Any]) -> str:
    return f"event: {payload['type']}\ndata: {json.dumps(payload)}\n\n"


def response(response_id: str, status: str, output: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "id": response_id,
        "object": "response",
        "created_at": 0,
        "model": "gpt-6.2-sol",
        "status": status,
        "output": output,
        "tools": [],
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
    }


def tool_call_events(response_id: str, name: str, arguments: str) -> list[dict[str, Any]]:
    tool_calls_made.append(name)
    item = {
        "type": "function_call",
        "id": f"fc_{name}_{len(tool_calls_made)}",
        "call_id": f"call_{name}_{len(tool_calls_made)}",
        "name": name,
        "arguments": arguments,
        "status": "completed",
    }
    return [
        {"type": "response.output_item.added", "output_index": 0, "item": {**item, "arguments": ""}},
        {
            "type": "response.function_call_arguments.delta",
            "output_index": 0,
            "item_id": item["id"],
            "delta": arguments,
        },
        {"type": "response.output_item.done", "output_index": 0, "item": item},
        {"type": "response.completed", "response": response(response_id, "completed", [item])},
    ]


def text_events(response_id: str, text: str) -> list[dict[str, Any]]:
    words = text.split(" ")
    pieces = [word + " " for word in words[:-1]] + [words[-1]]
    message = {
        "type": "message",
        "id": "msg_fake",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }
    deltas = [
        {
            "type": "response.output_text.delta",
            "item_id": "msg_fake",
            "output_index": 0,
            "content_index": 0,
            "delta": piece,
            "logprobs": [],
        }
        for piece in pieces
    ]
    return deltas + [{"type": "response.completed", "response": response(response_id, "completed", [message])}]


def script(response_id: str, prompt: str, tool_output: str | None) -> list[dict[str, Any]]:
    if "LOOP" in prompt:
        return tool_call_events(response_id, "search_assets", '{"query": "loop"}')
    if "HELLO" in prompt:
        return text_events(response_id, "Hello there!")
    if "MARKDOWN" in prompt:
        return text_events(response_id, "Found:\n\n- **Red drill**\n- Blue drill")
    if "CARD" in prompt:
        return text_events(
            response_id,
            "Found one:\n\n> ![Red drill](http://fakes:8000/files/drill.png)\n>\n"
            "> **[Red drill](http://fakes:8000/assets/a1)**\n>\n> A cordless drill with two batteries.",
        )
    if "IMAGE" in prompt:
        return text_events(response_id, "Here it is:\n\n![Red drill](http://fakes:8000/files/drill.png)")
    if "HTML" in prompt:
        return text_events(response_id, "<script>alert(1)</script>")
    if "LONG" in prompt:
        return text_events(response_id, "\n\n".join(f"Line {n} of the long answer." for n in range(1, 41)))
    if "BROKEN" in prompt:
        if tool_output is not None:
            return text_events(response_id, f"Tool said: {tool_output}")
        return tool_call_events(response_id, "get_asset", '{"id": "missing"}')
    if tool_output is not None:
        return text_events(response_id, "You own 2 drills.")
    if "TOOLWAIT" in prompt:
        return tool_call_events(response_id, "search_assets", '{"query": "drill", "wait": 1.5}')
    return tool_call_events(response_id, "search_assets", '{"query": "drill"}')


@app.post("/v1/responses")
async def responses(request: Request) -> Response:
    if request.headers.get("authorization") != "Bearer test-openai-key":
        return JSONResponse({"error": {"message": "bad key"}}, status_code=401)
    body = await request.json()
    items = body["input"]
    if body.get("previous_response_id"):
        prompt = prompts_by_response_id[body["previous_response_id"]]
    else:
        prompt = [item["content"] for item in items if item.get("role") == "user"][-1]
    if "FAIL" in prompt:
        return JSONResponse({"error": {"message": "model exploded", "type": "server_error"}}, status_code=500)
    outputs = [item["output"] for item in items if item.get("type") == "function_call_output"]
    tool_output = None
    if body.get("previous_response_id") and outputs:
        tool_output = outputs[-1]
    response_id = f"resp_{len(prompts_by_response_id)}"
    prompts_by_response_id[response_id] = prompt
    delay = 0.0
    if "SLOW" in prompt:
        delay = 0.4
    if "LONG" in prompt:
        delay = 0.03
    events = [{"type": "response.created", "response": response(response_id, "in_progress", [])}]
    events += script(response_id, prompt, tool_output)

    async def stream() -> AsyncIterator[str]:
        for number, event in enumerate(events):
            await asyncio.sleep(delay)
            yield sse({**event, "sequence_number": number})

    return StreamingResponse(stream(), media_type="text/event-stream")


app.mount("/", mcp_app)
