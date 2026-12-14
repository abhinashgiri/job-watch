"""Tiny stdlib HTTP helper with timeouts, retries off and a polite UA."""
from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.request

UA = os.environ.get(
    "JOBWATCH_UA",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36 jobwatch/0.1",
)
TIMEOUT = float(os.environ.get("JOBWATCH_TIMEOUT", "25"))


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
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=_ctx()) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        raise FetchError(f"HTTP {e.code} for {url}") from e
    except Exception as e:  # URLError, timeouts, TLS
        raise FetchError(f"{type(e).__name__}: {e} for {url}") from e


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
