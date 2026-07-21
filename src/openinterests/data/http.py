from __future__ import annotations

import json
import urllib.error
import urllib.request


class HttpError(Exception):
    pass


def get_json(url: str, headers: "dict | None" = None, timeout: float = 25) -> dict:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise HttpError(f"GET {url} failed: {e}") from e
