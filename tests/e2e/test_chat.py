import re
import uuid

import httpx
from playwright.sync_api import Browser, Page, expect
import pytest


def test_prompt_streams_tool_call_and_answer_without_reload(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "SLOW How many drills do we own?")
    page.click("button")

    expect(page).to_have_url(re.compile(r"/conversations/[0-9a-f-]{36}$"))
    page.evaluate("window.loadedOnce = true")
    expect(page.locator(".chat-bubble")).to_have_text("SLOW How many drills do we own?")
    expect(page.locator("#controls")).to_have_attribute("data-state", "running")
    expect(page.locator("#controls textarea")).to_be_disabled()
    expect(page.locator("[data-tool=search_assets]")).to_contain_text("query: drill")
    expect(page.locator("#events .assistant")).to_have_text("You own 2 drills.")
    expect(page.locator("#controls")).to_have_attribute("data-state", "idle")
    expect(page.locator("#controls textarea")).to_be_enabled()
    assert page.evaluate("window.loadedOnce") is True
    expect(page.locator("[data-tool]")).to_have_count(1)
    expect(page.locator("#draft")).to_be_empty()


def test_whitespace_prompt_stays_on_main_screen(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "   ")
    page.click("button")

    expect(page).to_have_url(re.compile(r"/$"))


def test_fresh_browser_sees_full_history(page: Page, browser: Browser, base_url: str) -> None:
    page.goto("/")
    page.fill("textarea", "How many drills do we own?")
    page.click("button")
    expect(page.locator("#events .assistant")).to_have_text("You own 2 drills.")

    stranger = browser.new_context(base_url=base_url).new_page()
    stranger.goto(page.url)

    expect(stranger.locator(".chat-bubble")).to_have_text("How many drills do we own?")
    expect(stranger.locator("[data-tool=search_assets] [data-status]")).to_have_attribute("data-status", "done")
    expect(stranger.locator("[data-tool=search_assets]")).to_contain_text("Red drill")
    expect(stranger.locator("#events .assistant")).to_have_text("You own 2 drills.")


def test_reload_mid_run_shows_processing_then_answer(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "SLOW reload while running")
    page.click("button")
    expect(page.locator("[data-tool]")).to_have_count(1)

    page.reload()

    expect(page.locator("#controls")).to_have_attribute("data-state", "running")
    expect(page.locator("#events .assistant")).to_have_text("You own 2 drills.")
    expect(page.locator("#controls")).to_have_attribute("data-state", "idle")
    expect(page.locator("[data-tool]")).to_have_count(1)


def test_follow_up_starts_new_run(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "HELLO first")
    page.click("button")
    expect(page.locator("#events .assistant")).to_have_text("Hello there!")

    page.fill("#controls textarea", "SLOW HELLO second")
    page.click("#controls button")

    expect(page.locator(".chat-bubble")).to_have_text(["HELLO first", "SLOW HELLO second"])
    expect(page.locator("#controls")).to_have_attribute("data-state", "running")
    expect(page.locator("#events .assistant")).to_have_text(["Hello there!", "Hello there!"])
    expect(page.locator("#controls")).to_have_attribute("data-state", "idle")


def test_model_failure_is_shown_and_form_reenabled(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "FAIL please")
    page.click("button")

    expect(page.get_by_role("alert")).to_contain_text("Run failed:")
    expect(page.get_by_role("alert")).to_contain_text("model exploded")
    expect(page.locator("#controls")).to_have_attribute("data-state", "idle")
    expect(page.locator("#controls textarea")).to_be_enabled()


def test_model_and_tool_calls_reach_only_the_fakes(page: Page) -> None:
    page.goto("/")
    marker = uuid.uuid4().hex
    page.fill("textarea", f"How many drills, marker {marker}?")
    page.click("button")
    expect(page.locator("#events .assistant")).to_have_text("You own 2 drills.")

    seen = httpx.get("http://fakes:8000/_requests").json()

    model_requests = [r for r in seen if r["path"] == "/v1/responses" and f"marker {marker}" in r["body"]]
    assert len(model_requests) == 1
    assert model_requests[0]["authorization"] == "Bearer test-openai-key"
    assert any(r["path"] == "/mcp" and "search_assets" in r["body"] for r in seen)
    with pytest.raises(httpx.ConnectError):
        httpx.get("https://api.openai.com/v1/models", timeout=3)


def test_enter_sends_prompt(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "HELLO via Enter")
    page.press("textarea", "Enter")

    expect(page).to_have_url(re.compile(r"/conversations/[0-9a-f-]{36}$"))
    expect(page.locator(".chat-bubble")).to_have_text("HELLO via Enter")


def test_shift_enter_adds_line(page: Page) -> None:
    page.goto("/")
    page.click("textarea")
    page.keyboard.type("Line one")
    page.keyboard.press("Shift+Enter")
    page.keyboard.type("Line two")

    expect(page.locator("textarea")).to_have_value("Line one\nLine two")
    expect(page).to_have_url(re.compile(r"/$"))


def test_enter_on_whitespace_does_nothing(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "   ")
    page.press("textarea", "Enter")

    expect(page).to_have_url(re.compile(r"/$"))
    expect(page.locator("textarea")).to_have_value("   ")


def test_prompt_box_grows_with_text(page: Page) -> None:
    page.goto("/")
    one_line = page.locator("textarea").bounding_box()
    page.click("textarea")
    for _ in range(9):
        page.keyboard.type("line")
        page.keyboard.press("Shift+Enter")
    page.keyboard.type("line")

    grown = page.locator("textarea").bounding_box()
    assert one_line is not None and grown is not None
    assert grown["height"] > one_line["height"]
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_answer_renders_markdown(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "MARKDOWN please")
    page.click("button")

    expect(page.locator("#events .assistant li")).to_have_text(["Red drill", "Blue drill"])
    expect(page.locator("#events .assistant li strong")).to_have_text("Red drill")


def test_html_in_answer_shows_as_text(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "HTML please")
    page.click("button")

    expect(page.locator("#events .assistant")).to_have_text("<script>alert(1)</script>")
    expect(page.locator("#events script")).to_have_count(0)


def test_tool_row_goes_from_running_to_done_and_expands(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "TOOLWAIT tool row status")
    page.click("button")

    status = page.locator("[data-tool=search_assets] [data-status]")
    expect(status).to_have_attribute("data-status", "running")
    expect(status).to_have_attribute("data-status", "done")
    details = page.locator("[data-tool=search_assets] pre")
    expect(details.first).not_to_be_visible()

    page.get_by_role("checkbox", name="Show details of search_assets").click()

    expect(details.first).to_be_visible()
    expect(details.first).to_have_text('{\n  "query": "drill",\n  "wait": 1.5\n}')
    expect(details.nth(1)).to_contain_text('"name": "Red drill"')


def test_thinking_indicator_shows_until_text_arrives(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "SLOW HELLO thinking")
    page.click("button")

    expect(page.locator("#thinking")).to_be_visible()
    expect(page.locator("#draft")).not_to_be_empty()
    expect(page.locator("#thinking")).not_to_be_visible()
    expect(page.locator("#events .assistant")).to_have_text("Hello there!")
    expect(page.locator("#thinking")).not_to_be_visible()


def test_streaming_follows_bottom(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "LONG at the bottom")
    page.click("button")

    expect(page.locator("#events .assistant p")).to_have_count(40, timeout=30000)
    distance = page.evaluate(
        "(s => s.scrollHeight - s.scrollTop - s.clientHeight)(document.getElementById('scroller'))"
    )
    assert distance < 2


def test_scrolled_up_view_keeps_position(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "LONG while reading")
    page.click("button")
    expect(page.locator("#draft")).to_contain_text("Line 12 ")
    page.evaluate("document.getElementById('scroller').scrollTop = 0")

    expect(page.locator("#events .assistant p")).to_have_count(40, timeout=30000)
    assert page.evaluate("document.getElementById('scroller').scrollTop") == 0


def test_dark_color_scheme(browser: Browser, base_url: str) -> None:
    brightness = (
        "() => { const c = document.createElement('canvas').getContext('2d');"
        " c.fillStyle = getComputedStyle(document.body).backgroundColor; c.fillRect(0, 0, 1, 1);"
        " const [r, g, b] = c.getImageData(0, 0, 1, 1).data; return (r + g + b) / 3; }"
    )
    dark = browser.new_context(base_url=base_url, color_scheme="dark").new_page()
    light = browser.new_context(base_url=base_url, color_scheme="light").new_page()
    dark.goto("/")
    light.goto("/")

    assert dark.evaluate(brightness) < 80
    assert light.evaluate(brightness) > 200


def test_phone_width_has_no_horizontal_scroll(browser: Browser, base_url: str) -> None:
    phone = browser.new_context(base_url=base_url, viewport={"width": 375, "height": 740}).new_page()
    phone.goto("/")
    phone.fill("textarea", "How many drills on a phone?")
    phone.click("button")
    expect(phone.locator("#events .assistant")).to_have_text("You own 2 drills.")
    phone.get_by_role("checkbox", name="Show details of search_assets").click()

    assert phone.evaluate("document.documentElement.scrollWidth") <= 375
    expect(phone.locator("#controls textarea")).to_be_in_viewport()


def test_pages_load_only_from_the_app(page: Page, base_url: str) -> None:
    requested: list[str] = []
    page.on("request", lambda request: requested.append(request.url))
    page.goto("/")
    page.fill("textarea", "HELLO assets")
    page.click("button")
    expect(page.locator("#events .assistant")).to_have_text("Hello there!")

    assert requested
    assert [url for url in requested if not url.startswith(base_url)] == []
    assert any(url.endswith("/static/app.css") for url in requested)


def test_prompt_box_stops_at_1000_characters(page: Page) -> None:
    page.goto("/")
    page.click("textarea")
    page.keyboard.insert_text("x" * 1200)

    assert len(page.locator("textarea").input_value()) == 1000


def test_photo_in_answer_is_shown_within_height_limit(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "IMAGE please")
    page.click("button")

    photo = page.get_by_role("img", name="Red drill")
    expect(photo).to_be_visible()
    page.wait_for_function("document.querySelector('#events .assistant img').naturalHeight === 900")
    box = photo.bounding_box()
    assert box is not None
    assert 0 < box["height"] <= 320


def test_blockquote_renders_as_item_card(page: Page) -> None:
    page.goto("/")
    page.fill("textarea", "CARD please")
    page.click("button")

    card = page.locator("#events .assistant blockquote")
    expect(card.get_by_role("link", name="Red drill")).to_have_attribute("href", "http://fakes:8000/assets/a1")
    expect(card).to_contain_text("A cordless drill with two batteries.")
    page.wait_for_function("document.querySelector('#events .assistant blockquote img').naturalHeight === 900")
    box = card.get_by_role("img", name="Red drill").bounding_box()
    assert box is not None
    assert 0 < box["height"] <= 192
    styles = card.evaluate(
        """card => {
            const paragraphs = card.querySelectorAll("p");
            const last = paragraphs[paragraphs.length - 1];
            return {
                fontStyle: getComputedStyle(last).fontStyle,
                before: getComputedStyle(paragraphs[0], "::before").content,
                after: getComputedStyle(last, "::after").content,
            };
        }"""
    )
    assert styles == {"fontStyle": "normal", "before": "none", "after": "none"}
