import json

from markdown_it import MarkdownIt
from markupsafe import Markup


class SafeMarkdown(MarkdownIt):
    def validateLink(self, url: str) -> bool:
        return url.strip().lower().startswith(("http:", "https:", "mailto:"))


markdown_parser = SafeMarkdown("commonmark", {"html": False}).enable("table")


def markdown(text: str) -> Markup:
    return Markup(markdown_parser.render(text))


def pretty_json(text: str) -> str:
    try:
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        return text


def tool_summary(arguments: str) -> str:
    try:
        parsed = json.loads(arguments)
    except ValueError:
        summary = arguments
    else:
        if isinstance(parsed, dict):
            parts = []
            for key, value in parsed.items():
                if isinstance(value, str):
                    parts.append(f"{key}: {value}")
                else:
                    parts.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
            summary = ", ".join(parts)
        else:
            summary = json.dumps(parsed, ensure_ascii=False)
    if len(summary) > 80:
        return summary[:79] + "…"
    return summary
