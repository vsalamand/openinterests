from __future__ import annotations
import io
import json
import urllib.error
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


def test_post_json_sends_post_body_and_parses():
    from openinterests.data.http import post_json
    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["method"] = req.get_method()
        captured["url"] = req.full_url
        captured["body"] = req.data
        captured["ctype"] = req.headers.get("Content-type")
        return io.BytesIO(json.dumps({"ok": 1}).encode())

    with mock.patch("openinterests.data.http.urllib.request.urlopen", fake_urlopen):
        out = post_json("https://x/info", {"type": "z"})
    assert out == {"ok": 1}
    assert captured["method"] == "POST"
    assert json.loads(captured["body"]) == {"type": "z"}
    assert captured["ctype"] == "application/json"


def test_post_json_wraps_errors():
    from openinterests.data.http import post_json

    def boom(req, timeout=None):
        raise urllib.error.URLError("down")

    with mock.patch("openinterests.data.http.urllib.request.urlopen", boom):
        with pytest.raises(HttpError):
            post_json("https://x/info", {"a": 1})


def test_no_test_in_this_suite_can_reach_the_network():
    """LE SCEAU EST GLOBAL, et cette garde vit LOIN du scan pour le
    prouver : si elle ne tenait que dans le fichier qui a payé le
    problème, elle ne dirait rien de la population.

    L'oracle porte sur le MESSAGE, pas sur le fait qu'une exception
    sorte. Sans le sceau ce test est rouge ici (l'appel aboutit) ET
    rouge en CI (le géo-blocage lève une `HTTPError`, qui EST une
    `OSError`, mais dont le message n'est pas le nôtre). Un test vert
    pour deux raisons différentes selon la machine ne prouve rien —
    c'est la classe de défaut que le sceau ferme.
    """
    import urllib.request
    with pytest.raises(OSError, match="network sealed in tests"):
        urllib.request.urlopen("https://api.binance.com/api/v3/ping")
