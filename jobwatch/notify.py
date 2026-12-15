"""Push alerts. ntfy (free phone push) and Telegram are supported; email is off.

Secrets come from environment variables, never from the repo:
  NTFY_TOPIC   e.g. jobs-7f3k2qx9w1m4    (pick a long random name; anyone who
               knows it can read the topic)
  NTFY_SERVER  default https://ntfy.sh
  NTFY_TOKEN   optional, for a protected topic
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID   optional second channel
"""
from __future__ import annotations

import os
import urllib.parse

from .http import request


def _ntfy(title: str, body: str, click: str | None) -> str | None:
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return None
    server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    headers = {"Title": title.encode("ascii", "ignore").decode(), "Tags": "briefcase",
               "Content-Type": "text/plain; charset=utf-8"}
    if click:
        headers["Click"] = click
        headers["Actions"] = f"view, Apply, {click}"
    if os.environ.get("NTFY_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["NTFY_TOKEN"]
    import urllib.request
    req = urllib.request.Request(f"{server}/{topic}", data=body.encode("utf-8"),
                                 headers=headers, method="POST")
    from .http import _ctx
    with urllib.request.urlopen(req, timeout=20, context=_ctx()):
        pass
    return "ntfy"


def _telegram(title: str, body: str, click: str | None = None) -> str | None:
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return None
    data = urllib.parse.urlencode({"chat_id": chat, "text": f"{title}\n{body}" + (f"\n{click}" if click else ""),
                                   "disable_web_page_preview": "true"}).encode()
    import urllib.request
    from .http import _ctx
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=data)
    with urllib.request.urlopen(req, timeout=20, context=_ctx()):
        pass
    return "telegram"


def send(title: str, body: str, click: str | None = None) -> list[str]:
    sent, errors = [], []
    for fn in (lambda: _ntfy(title, body, click), lambda: _telegram(title, body, click)):
        try:
            ch = fn()
            if ch:
                sent.append(ch)
        except Exception as e:  # keep going; report at the end
            errors.append(str(e))
    if errors:
        print("notify errors:", "; ".join(errors))
    return sent


def configured() -> bool:
    return bool(os.environ.get("NTFY_TOPIC") or
                (os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID")))
