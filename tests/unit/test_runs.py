import json

from fastapi import FastAPI
import httpx
from langfuse import get_client
from openai import AsyncOpenAI
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from attic_guest.events import EventLog
from attic_guest.runs import Runner


async def test_tool_round_then_answer(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("How many drills do we own?")

    await runner.run_turn(conversation_id, "203.0.113.7")

    recorded = await events.read(conversation_id)
    assert [e.kind for e in recorded] == [
        "user_message",
        "run_started",
        "tool_call",
        "tool_result",
        "assistant_message",
        "run_finished",
    ]
    call_id = recorded[2].payload["call_id"]
    assert call_id.startswith("call_search_assets_")
    assert recorded[2].payload == {"call_id": call_id, "name": "search_assets", "arguments": '{"query": "drill"}'}
    assert recorded[3].payload["call_id"] == call_id
    assert recorded[3].payload["is_error"] is False
    assert "Red drill" in recorded[3].payload["content"]
    assert recorded[4].payload == {"text": "You own 2 drills."}
    assert await events.get_run_state(conversation_id) == "idle"


async def test_mcp_requests_carry_bearer_key_and_tools_reach_model(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("HELLO tools check 7f3a")

    await runner.run_turn(conversation_id, "203.0.113.7")

    async with httpx.AsyncClient() as client:
        seen = (await client.get("http://fakes:8000/_requests")).json()
    assert {r["authorization"] for r in seen if r["path"] == "/mcp"} == {"Bearer e2e-key"}
    request = next(json.loads(r["body"]) for r in seen if "HELLO tools check 7f3a" in r["body"])
    assert request["model"] == "gpt-6.2-sol"
    assert request["stream"] is True
    tools = {t["name"]: t for t in request["tools"]}
    assert tools["search_assets"]["strict"] is False
    assert tools["search_assets"]["description"] == "Search assets by text."
    assert tools["search_assets"]["parameters"]["properties"]["query"] == {"title": "Query", "type": "string"}
    assert set(tools) == {"search_assets", "get_asset"}


async def test_text_only_answer(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("HELLO")

    await runner.run_turn(conversation_id, "203.0.113.7")

    recorded = await events.read(conversation_id)
    assert [e.kind for e in recorded] == ["user_message", "run_started", "assistant_message", "run_finished"]
    assert recorded[2].payload == {"text": "Hello there!"}


async def test_round_limit_fails_run(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("LOOP forever")

    await runner.run_turn(conversation_id, "203.0.113.7")

    recorded = await events.read(conversation_id)
    assert [e.kind for e in recorded].count("tool_call") == 8
    assert recorded[-1].kind == "run_failed"
    assert recorded[-1].payload == {"reason": "stopped after 8 tool rounds without a final answer"}
    assert await events.get_run_state(conversation_id) == "idle"


async def test_tool_error_goes_back_to_model(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("BROKEN tool please")

    await runner.run_turn(conversation_id, "203.0.113.7")

    recorded = await events.read(conversation_id)
    assert [e.kind for e in recorded] == [
        "user_message",
        "run_started",
        "tool_call",
        "tool_result",
        "assistant_message",
        "run_finished",
    ]
    assert recorded[3].payload["is_error"] is True
    assert "asset missing is not in the attic" in recorded[3].payload["content"]
    assert recorded[4].payload["text"].startswith("Tool said: ")
    assert "asset missing is not in the attic" in recorded[4].payload["text"]


async def test_model_error_fails_run(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    openai = AsyncOpenAI(api_key="test-openai-key", max_retries=0)
    runner = Runner(events, openai, "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("FAIL now")

    await runner.run_turn(conversation_id, "203.0.113.7")

    recorded = await events.read(conversation_id)
    assert [e.kind for e in recorded] == ["user_message", "run_started", "run_failed"]
    assert "model exploded" in recorded[2].payload["reason"]
    assert await events.add_user_message(conversation_id, "HELLO again") is True


async def test_rejected_mcp_key_fails_run(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "wrong-key", "Help guests.")
    conversation_id = await events.create_conversation("How many drills?")

    await runner.run_turn(conversation_id, "203.0.113.7")

    recorded = await events.read(conversation_id)
    assert [e.kind for e in recorded] == ["user_message", "run_started", "run_failed"]
    assert recorded[2].payload == {"reason": "Server returned an error response"}


async def test_follow_up_sends_history(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("How many drills? 91c2")
    await runner.run_turn(conversation_id, "203.0.113.7")
    await events.add_user_message(conversation_id, "HELLO follow-up 91c2")

    await runner.run_turn(conversation_id, "203.0.113.7")

    async with httpx.AsyncClient() as client:
        seen = (await client.get("http://fakes:8000/_requests")).json()
    request = next(json.loads(r["body"]) for r in seen if "HELLO follow-up 91c2" in r["body"])
    call_id = request["input"][1]["call_id"]
    assert call_id.startswith("call_search_assets_")
    assert request["previous_response_id"] is None
    assert request["input"] == [
        {"role": "user", "content": "How many drills? 91c2"},
        {
            "type": "function_call",
            "call_id": call_id,
            "name": "search_assets",
            "arguments": '{"query": "drill"}',
        },
        {"type": "function_call_output", "call_id": call_id, "output": request["input"][2]["output"]},
        {"role": "assistant", "content": "You own 2 drills."},
        {"role": "user", "content": "HELLO follow-up 91c2"},
    ]
    assert "Red drill" in request["input"][2]["output"]


async def test_tool_round_continues_from_previous_response(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("How many drills? c40d")

    await runner.run_turn(conversation_id, "203.0.113.7")

    async with httpx.AsyncClient() as client:
        seen = (await client.get("http://fakes:8000/_requests")).json()
    bodies = [r["body"] for r in seen if r["path"] == "/v1/responses"]
    first = next(i for i, body in enumerate(bodies) if "c40d" in body)
    second = json.loads(bodies[first + 1])
    assert second["previous_response_id"].startswith("resp_")
    assert [item["type"] for item in second["input"]] == ["function_call_output"]
    first_request = json.loads(bodies[first])
    assert first_request["previous_response_id"] is None
    assert second["input"][0]["call_id"].startswith("call_search_assets_")


async def test_run_is_traced_with_conversation_as_session(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("How many drills?")

    await runner.run_turn(conversation_id, "203.0.113.7")
    get_client().flush()

    async with httpx.AsyncClient() as client:
        seen = (await client.get("http://fakes:8000/_requests")).json()
    traces = [r for r in seen if r["path"] == "/api/public/otel/v1/traces" and conversation_id in r["body"]]
    assert traces
    body = "".join(r["body"] for r in traces)
    assert "assistant-run" in body
    assert "search_assets" in body
    assert "gpt-6.2-sol" in body
    assert "203.0.113.7" in body


@pytest.mark.parametrize(
    ("prompt", "answer_start", "answer_end"),
    [
        ("MARKDOWN", "Found:\n\n- **Red drill**", "- Blue drill"),
        ("HTML", "<script>alert(1)</script>", "<script>alert(1)</script>"),
        ("LONG", "Line 1 of the long answer.", "Line 40 of the long answer."),
        (
            "CARD",
            "Found one:\n\n> ![Red drill](http://fakes:8000/files/drill.png)",
            "> A cordless drill with two batteries.",
        ),
    ],
)
async def test_fake_scripted_answers(engine: AsyncEngine, prompt: str, answer_start: str, answer_end: str) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation(prompt)

    await runner.run_turn(conversation_id, "203.0.113.7")

    answer = (await events.read(conversation_id))[2].payload["text"]
    assert answer.startswith(answer_start)
    assert answer.endswith(answer_end)


async def test_locations_are_removed_from_tool_results(engine: AsyncEngine) -> None:
    events = EventLog(async_sessionmaker(engine))
    runner = Runner(events, AsyncOpenAI(api_key="test-openai-key"), "http://fakes:8000", "e2e-key", "Help guests.")
    conversation_id = await events.create_conversation("How many drills? 5d0e")

    await runner.run_turn(conversation_id, "203.0.113.7")

    result = (await events.read(conversation_id))[3].payload["content"]
    assert json.loads(result) == {
        "body": {"assets": [{"id": "a1", "name": "Red drill"}, {"id": "a2", "name": "Blue drill"}]},
        "status": 200,
    }
    async with httpx.AsyncClient() as client:
        seen = (await client.get("http://fakes:8000/_requests")).json()
    bodies = [r["body"] for r in seen if r["path"] == "/v1/responses"]
    second = json.loads(bodies[next(i for i, body in enumerate(bodies) if "5d0e" in body) + 1])
    assert second["input"][0]["output"] == result
    assert "location" not in result
    assert "Garage" not in result


async def test_every_model_call_carries_the_instructions(app: FastAPI) -> None:
    runner: Runner = app.state.services.runner
    conversation_id = await runner.events.create_conversation("How many drills? 0a7c")

    await runner.run_turn(conversation_id, "203.0.113.7")

    async with httpx.AsyncClient() as client:
        seen = (await client.get("http://fakes:8000/_requests")).json()
    bodies = [json.loads(r["body"]) for r in seen if r["path"] == "/v1/responses"]
    first = next(i for i, body in enumerate(bodies) if "0a7c" in json.dumps(body, ensure_ascii=False))
    for body in bodies[first : first + 2]:
        assert body["instructions"].startswith(
            "You help guests find out whether an item is in the owner's attic, so they can ask the owner to bring it."
        )
        assert "> **[<item name>](http://fakes:8000/assets/<id>)**" in body["instructions"]
        assert 'both "блютуз" and "Bluetooth", both "лора" and "LoRa"' in body["instructions"]
        assert "copy the description from Attic word for word" in body["instructions"]
        assert "translate the full description into that language" in body["instructions"]
