from attic_guest.rendering import markdown, pretty_json, tool_summary


def test_markdown_renders_bold_list() -> None:
    assert markdown("Found:\n\n- **Red drill**\n- Blue drill") == (
        "<p>Found:</p>\n<ul>\n<li><strong>Red drill</strong></li>\n<li>Blue drill</li>\n</ul>\n"
    )


def test_markdown_escapes_html() -> None:
    assert markdown("<script>alert(1)</script>") == "<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>\n"


def test_markdown_keeps_https_link() -> None:
    assert markdown("[Attic](https://example.com)") == '<p><a href="https://example.com">Attic</a></p>\n'


def test_markdown_rejects_javascript_link() -> None:
    assert markdown("[x](javascript:alert(1))") == "<p>[x](javascript:alert(1))</p>\n"


def test_markdown_renders_table() -> None:
    assert "<table>" in markdown("| Name | Place |\n|---|---|\n| Drill | Garage |")


def test_pretty_json_indents() -> None:
    assert pretty_json('{"name":"Красная дрель","tags":["a"]}') == (
        '{\n  "name": "Красная дрель",\n  "tags": [\n    "a"\n  ]\n}'
    )


def test_pretty_json_keeps_plain_text() -> None:
    assert pretty_json("attic is on fire") == "attic is on fire"


def test_tool_summary_lists_top_level_pairs() -> None:
    assert tool_summary('{"query": "drill", "limit": 5, "filter": {"room": "garage"}}') == (
        'query: drill, limit: 5, filter: {"room": "garage"}'
    )


def test_tool_summary_cuts_at_80_characters() -> None:
    summary = tool_summary('{"query": "' + "x" * 100 + '"}')

    assert len(summary) == 80
    assert summary == "query: " + "x" * 72 + "…"


def test_tool_summary_of_non_json() -> None:
    assert tool_summary("not json") == "not json"
    assert tool_summary("{}") == ""


def test_markdown_renders_image() -> None:
    assert markdown("![Red drill](https://attic.example/files/drill.jpg)") == (
        '<p><img src="https://attic.example/files/drill.jpg" alt="Red drill" /></p>\n'
    )


def test_markdown_drops_javascript_image() -> None:
    assert "<img" not in markdown("![x](javascript:alert(1))")
