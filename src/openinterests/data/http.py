from __future__ import annotations

import json
import urllib.error
import urllib.request


class HttpError(Exception):
    pass


def _body_detail(e: Exception) -> str:
    """First bytes of an HTTP error response — vendor APIs put the actual
    reason (invalid model, quota) in the JSON body, not the status line."""
    if isinstance(e, urllib.error.HTTPError):
        try:
            return " — " + e.read(300).decode("utf-8", "replace").strip()
        except Exception:  # noqa: BLE001 — detail is best-effort
            pass
    return ""


def get_json(url: str, headers: "dict | None" = None, timeout: float = 25) -> dict:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise HttpError(f"GET {url} failed: {e}{_body_detail(e)}") from e


def post_json(url: str, body: dict, headers: "dict | None" = None, timeout: float = 25) -> dict:
    data = json.dumps(body).encode()
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise HttpError(f"POST {url} failed: {e}{_body_detail(e)}") from e
