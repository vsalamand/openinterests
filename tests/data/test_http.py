from __future__ import annotations
import io
import json
from unittest import mock

import pytest

from openinterests.data.http import get_json, HttpError


def test_get_json_parses_body_and_sends_headers():
    payload = {"data": [{"t": 1}], "points": 1}
    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["hdr"] = req.headers
        return io.BytesIO(json.dumps(payload).encode())

    with mock.patch("openinterests.data.http.urllib.request.urlopen", fake_urlopen):
        out = get_json("https://x/api", headers={"X-API-Key": "k"})
    assert out == payload
    assert captured["url"] == "https://x/api"
    # urllib title-cases header keys
    assert captured["hdr"].get("X-api-key") == "k"


def test_get_json_wraps_errors():
    def boom(req, timeout=None):
        raise OSError("network down")

    with mock.patch("openinterests.data.http.urllib.request.urlopen", boom):
        with pytest.raises(HttpError):
            get_json("https://x/api")
