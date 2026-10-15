"""A NEW STRATEGY FROM ONE OF THE INITIAL CONFIGURATIONS (Vincent, 2026-10-15): « + New strategy » offers the eleven
files of docs/strategies/configs/ by name and side beside the blank start. Choosing one creates a DRAFT only —
`store.create`, the file's rules exactly — that opens in the Builder; no version is written, nothing is observed or
activated: Save, Observe and Activate stay Vincent's gestures."""
from __future__ import annotations

import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.research.strategies import configs, pages, store
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from tests.test_strategies_initial_configurations import CONFIGS, EXPECTED

T0 = 1791400000.0


@pytest.fixture
def editor(tmp_path):
    store.seed(tmp_path)
    return ed.Editor(tmp_path, clock=lambda: T0)


def _file(stem):
    return json.loads((CONFIGS / f"{stem}.json").read_text())


def test_the_eleven_are_listed_by_name_and_side():
    got = configs.listing()
    assert [x["config"] for x in got] == sorted(EXPECTED)
    for x in got:
        assert x["name"] == _file(x["config"])["name"]
        assert x["direction"] in ("long", "short") and f"· {x['direction'].capitalize()}" in x["name"]


def _untouched(root, ident):
    assert store.versions(root, ident) == []                         # no version written
    assert ident not in store.running(root) and ident not in store.observed(root)
    assert not store._register_path(root).exists()                   # no activation, no observation recorded


@pytest.mark.parametrize("stem", sorted(EXPECTED))
def test_choosing_one_creates_its_draft_only_equal_to_the_file(editor, stem):
    f = _file(stem)
    d = editor.create("", "", config=stem)["draft"]
    assert d["id"] == f["id"] and d["name"] == f["name"] and d["version"] == 1
    assert doc.fingerprint(d) == doc.fingerprint(f) and doc.rules(d) == doc.rules(f)
    assert store.draft(editor.root, f["id"]) == d
    _untouched(editor.root, f["id"])


def test_twice_gives_a_second_draft_the_first_untouched(editor):
    first = editor.create("", "", config="4-long-rejected-breakout")["draft"]
    second = editor.create("", "", config="4-long-rejected-breakout")["draft"]
    assert (first["id"], second["id"]) == ("rejected-breakout-long", "rejected-breakout-long-2")
    assert store.draft(editor.root, first["id"]) == first and doc.rules(second) == doc.rules(first)


@pytest.mark.parametrize("bad", ["nope", "../README", "../../../etc/passwd", "1-long-breakout-after-consolidation.json"])
def test_an_unknown_configuration_is_refused_nothing_written(editor, bad):
    before = store.strategies(editor.root)
    with pytest.raises(ed.Refused):
        editor.create("", "", config=bad)
    assert store.strategies(editor.root) == before


def test_the_blank_start_is_unchanged(editor):
    d = editor.create("my-test", "My test")["draft"]
    assert doc.rules(d) == doc.rules(dict(ed.NEW_RULES, selection=ed.NEW_RULES["selection"]))


def _call(port, body):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("POST", "/api/strategies/new", body=json.dumps(body).encode(),
              headers={"Content-Type": "application/json", ed.HEADER: "1"})
    r = c.getresponse()
    return r.status, json.loads(r.read())


def test_the_route_takes_a_configuration(editor):
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(editor))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        status, got = _call(server.server_address[1], {"config": "6b-short-deleveraging-sweep"})
        assert status == 200 and got["draft"]["id"] == "deleveraging-short-b"
        assert _call(server.server_address[1], {"config": "../x"})[0] == 422
    finally:
        server.shutdown()
    _untouched(editor.root, "deleveraging-short-b")


def test_the_list_page_offers_them_beside_the_blank_start(tmp_path):
    store.seed(tmp_path)
    html = pages.catalogue(tmp_path)
    assert "+ New strategy" in html and 'id="oiname"' in html
    for x in configs.listing():
        assert f'data-cfg="{x["config"]}"' in html and x["name"] in html
