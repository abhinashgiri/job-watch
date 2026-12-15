"""Tiny stdlib HTTP helper with timeouts, a polite UA and gentle retries.

Workday hosts all sit behind one rate limiter, so requests to them go out a
couple at a time with a short gap, and a 429 is retried after a pause.
"""
from __future__ import annotations

import json
import os
import ssl
import threading
import time
import urllib.error
import urllib.request

UA = os.environ.get(
    "JOBWATCH_UA",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36 jobwatch/0.1",
)
TIMEOUT = float(os.environ.get("JOBWATCH_TIMEOUT", "25"))
RETRY_WAITS = [3, 8, 20]          # seconds to wait after a 429/503 before trying again
THROTTLED = ("myworkdayjobs.com", "myworkdaysite.com")
_slots = threading.BoundedSemaphore(int(os.environ.get("JOBWATCH_WORKDAY_PARALLEL", "2")))
_gap_lock = threading.Lock()
_last = [0.0]
GAP = 0.5


def _throttled(url: str) -> bool:
    host = url.split("/")[2] if "//" in url else ""
    return host.endswith(THROTTLED)


class FetchError(Exception):
    pass


def _ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    bundle = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    if bundle and os.path.exists(bundle):
        ctx.load_verify_locations(bundle)
    return ctx


def request(url: str, *, method: str = "GET", data: dict | None = None,
            headers: dict | None = None) -> bytes:
    hdrs = {"User-Agent": UA, "Accept": "application/json, text/plain, */*"}
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)
    slow = _throttled(url)
    for attempt in range(len(RETRY_WAITS) + 1):
        req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
        try:
            if slow:
                _slots.acquire()
                with _gap_lock:
                    wait = _last[0] + GAP - time.time()
                    if wait > 0:
                        time.sleep(wait)
                    _last[0] = time.time()
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT, context=_ctx()) as resp:
                    return resp.read()
            finally:
                if slow:
                    _slots.release()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < len(RETRY_WAITS):
                ra = e.headers.get("Retry-After", "") if e.headers else ""
                time.sleep(min(int(ra), 60) if ra.isdigit() else RETRY_WAITS[attempt])
                continue
            raise FetchError(f"HTTP {e.code} for {url}") from e
        except Exception as e:  # URLError, timeouts, TLS
            raise FetchError(f"{type(e).__name__}: {e} for {url}") from e
    raise FetchError(f"gave up on {url}")


def get_json(url: str, **kw):
    raw = request(url, **kw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise FetchError(f"not JSON from {url}") from e


def post_json(url: str, payload: dict, **kw):
    raw = request(url, method="POST", data=payload, **kw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise FetchError(f"not JSON from {url}") from e
