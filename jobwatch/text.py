import html
import re

_TAG = re.compile(r"<[^>]+>")
_BREAK = re.compile(r"<\s*(?:br|/?li|/?p|/?div|/?h\d|/?ul|/?ol|/?tr)\b[^>]*>", re.I)
_WS = re.compile(r"\s+")


def strip_html(s: str | None) -> str:
    if not s:
        return ""
    s = html.unescape(s)
    s = _BREAK.sub(" • ", s)      # keep list items and paragraphs apart
    s = _TAG.sub(" ", s)
    s = _WS.sub(" ", html.unescape(s)).strip()
    return re.sub(r"(?:\s*•\s*)+", " • ", s).strip(" •")


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())
