import asyncio
from dataclasses import dataclass, field
import json
from typing import Any

from langfuse import get_client, propagate_attributes
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from mcp.types import TextContent, Tool
from openai import AsyncOpenAI
from openai.types.responses import FunctionToolParam, ResponseFunctionToolCall, ResponseInputParam

from attic_guest.events import EventLog, RunFailedPayload, StoredEvent, TextPayload, ToolCallPayload, ToolResultPayload


@dataclass
class Runner:
    events: EventLog
    openai: AsyncOpenAI
    attic_url: str
    attic_key: str
    instructions: str
    tasks: set[asyncio.Task[None]] = field(default_factory=set)

    def start(self, conversation_id: str, ip: str) -> None:
        task = asyncio.create_task(self.run_turn(conversation_id, ip))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def stop(self) -> None:
        if self.tasks:
            await asyncio.wait(self.tasks, timeout=5)
        for task in self.tasks:
            task.cancel()

    async def run_turn(self, conversation_id: str, ip: str) -> None:
        await self.events.record(conversation_id, "run_started", {})
        try:
            with (
                get_client().start_as_current_observation(as_type="agent", name="assistant-run"),
                propagate_attributes(session_id=conversation_id, user_id=ip),
            ):
                await self._run_rounds(conversation_id)
        except Exception as error:
            cause: BaseException = error
            while isinstance(cause, BaseExceptionGroup) and len(cause.exceptions) == 1:
                cause = cause.exceptions[0]
            await self.events.record(
                conversation_id, "run_failed", RunFailedPayload(reason=str(cause) or repr(cause)), run_state="idle"
            )
            return
        await self.events.record(conversation_id, "run_finished", {}, run_state="idle")

    async def _run_rounds(self, conversation_id: str) -> None:
        headers = {"Authorization": f"Bearer {self.attic_key}"}
        async with (
            create_mcp_http_client(headers=headers) as http,
            Client(streamable_http_client(f"{self.attic_url}/mcp", http_client=http)) as attic,
        ):
            tools: list[Tool] = []
            cursor: str | None = None
            while True:
                page = await attic.list_tools(cursor=cursor)
                tools.extend(
                    tool
                    for tool in page.tools
                    if tool.name
                    in {
                        "list_assets",
                        "search_assets",
                        "get_asset",
                        "list_categories",
                        "get_category",
                        "get_category_asset_counts",
                    }
                )
                cursor = page.next_cursor
                if cursor is None:
                    break
            definitions = [
                FunctionToolParam(
                    type="function",
                    name=tool.name,
                    description=tool.description or "",
                    parameters=tool.input_schema,
                    strict=False,
                )
                for tool in tools
            ]
            pending_input = to_input(await self.events.read(conversation_id))
            previous_response_id: str | None = None

            for _ in range(8):
                text, calls, previous_response_id = await self._respond(
                    conversation_id, pending_input, previous_response_id, definitions
                )
                if text:
                    await self.events.record(conversation_id, "assistant_message", TextPayload(text=text))
                if not calls:
                    return
                for call in calls:
                    await self.events.record(
                        conversation_id,
                        "tool_call",
                        ToolCallPayload(call_id=call.call_id, name=call.name, arguments=call.arguments),
                    )
                pending_input = []
                for call in calls:
                    content, is_error = await call_tool(attic, call)
                    await self.events.record(
                        conversation_id,
                        "tool_result",
                        ToolResultPayload(call_id=call.call_id, name=call.name, content=content, is_error=is_error),
                    )
                    pending_input.append({"type": "function_call_output", "call_id": call.call_id, "output": content})
        raise RuntimeError("stopped after 8 tool rounds without a final answer")

    async def _respond(
        self,
        conversation_id: str,
        pending_input: ResponseInputParam,
        previous_response_id: str | None,
        definitions: list[FunctionToolParam],
    ) -> tuple[str, list[ResponseFunctionToolCall], str]:
        stream = await self.openai.responses.create(
            model="gpt-6.2-sol",
            instructions=self.instructions,
            input=pending_input,
            previous_response_id=previous_response_id,
            tools=definitions,
            stream=True,
        )
        text = ""
        async for event in stream:
            if event.type == "response.output_text.delta":
                text += event.delta
                self.events.set_draft(conversation_id, text)
            elif event.type == "response.completed":
                calls = [item for item in event.response.output if item.type == "function_call"]
                return text, calls, event.response.id
            elif event.type == "response.failed":
                raise RuntimeError(f"model response failed: {event.response.error}")
            elif event.type == "error":
                raise RuntimeError(event.message)
        raise RuntimeError("model stream ended before the response completed")


async def call_tool(attic: Client, call: ResponseFunctionToolCall) -> tuple[str, bool]:
    with get_client().start_as_current_observation(as_type="tool", name=call.name, input=call.arguments) as span:
        try:
            result = await attic.call_tool(call.name, json.loads(call.arguments or "{}"))
        except Exception as error:
            span.update(output=str(error), level="ERROR")
            return str(error), True
        parts: list[str] = []
        for block in result.content:
            if isinstance(block, TextContent):
                parts.append(block.text)
            else:
                parts.append(block.model_dump_json())
        content = "\n".join(parts)
        try:
            parsed = json.loads(content)
        except ValueError:
            pass
        else:
            content = json.dumps(without_location(parsed), ensure_ascii=False)
        span.update(output=content)
        if result.is_error:
            span.update(level="ERROR")
        return content, bool(result.is_error)


def to_input(events: list[StoredEvent]) -> ResponseInputParam:
    items: ResponseInputParam = []
    unanswered: list[str] = []
    for event in events:
        if event.kind in ("user_message", "assistant_message", "run_started") and unanswered:
            items.extend(
                {"type": "function_call_output", "call_id": call_id, "output": "No result."} for call_id in unanswered
            )
            unanswered = []
        if event.kind == "user_message":
            items.append({"role": "user", "content": event.payload["text"]})
        elif event.kind == "assistant_message":
            items.append({"role": "assistant", "content": event.payload["text"]})
        elif event.kind == "tool_call":
            items.append(
                {
                    "type": "function_call",
                    "call_id": event.payload["call_id"],
                    "name": event.payload["name"],
                    "arguments": event.payload["arguments"],
                }
            )
            unanswered.append(event.payload["call_id"])
        elif event.kind == "tool_result":
            items.append(
                {
                    "type": "function_call_output",
                    "call_id": event.payload["call_id"],
                    "output": event.payload["content"],
                }
            )
            unanswered.remove(event.payload["call_id"])
    return items


def without_location(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: without_location(item) for key, item in value.items() if key not in ("location", "location_id")}
    if isinstance(value, list):
        return [without_location(item) for item in value]
    return value
