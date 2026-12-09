"""THE WATCHLIST KEPT IN THE ACCOUNT (framing 90, lot 2; Vincent, 2026-12-09: « quand j'arrive sur une page asset, je vais
pouvoir avoir un petit bouton étoile […] ce qui permet de la retrouver facilement, directement dans la page home »;
mock-ups validated: « OK, pour moi, c'est bon, je valide les maquettes »).

The star left of the asset's logo adds it to the account's list or takes it out; the list lives in the account's own
`profile.json` with its version, refused when another page or device changed it since; a visitor's star asks to
Connect, never writes; the Home reads the list (lot 4)."""
from __future__ import annotations

import json

import pytest

from openinterests.app import columns, watchlist
from tests.account_scene import mine


def test_a_star_is_kept_in_the_account_s_profile_the_rest_of_it_kept(tmp_path):
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"risk": {"mode": "pct", "value": "1"}}))
    got = watchlist.star(tmp_path, "BTC", True, base=None, at_ms=5)
    got = watchlist.star(tmp_path, "xyz:NVDA", True, base=got["v"], at_ms=6)
    assert got == {"coins": ["BTC", "xyz:NVDA"], "v": 6}
    doc = json.loads((mine(tmp_path) / "profile.json").read_text())
    assert doc["risk"] == {"mode": "pct", "value": "1"} and doc["watchlist"]["coins"] == ["BTC", "xyz:NVDA"]
    got = watchlist.star(tmp_path, "BTC", False, base=6, at_ms=6)
    assert got == {"coins": ["xyz:NVDA"], "v": 7} and watchlist.load(tmp_path) == got


def test_a_markets_column_saved_keeps_the_watchlist_and_the_star_keeps_markets(tmp_path):
    v = watchlist.star(tmp_path, "BTC", True, base=None, at_ms=5)["v"]
    columns.save(tmp_path, {"view": "overview", "custom": {"overview": {"columns": [columns.DEFAULT[0]]}}}, at_ms=6)
    assert watchlist.load(tmp_path) == {"coins": ["BTC"], "v": v}
    watchlist.star(tmp_path, "ETH", True, base=v, at_ms=7)
    assert len(columns.view_columns(columns.load(tmp_path))) == 1


def test_a_star_built_on_an_older_list_is_refused_never_written(tmp_path):
    seen = watchlist.star(tmp_path, "BTC", True, base=None, at_ms=10)["v"]
    watchlist.star(tmp_path, "ETH", True, base=seen, at_ms=11)                 # the computer
    with pytest.raises(columns.Stale):
        watchlist.star(tmp_path, "SOL", True, base=seen, at_ms=12)             # the phone, on the list before
    with pytest.raises(columns.Stale):
        watchlist.star(tmp_path, "SOL", True, base=None, at_ms=13)             # nor naming no version over one kept
    assert watchlist.load(tmp_path)["coins"] == ["BTC", "ETH"]


def test_an_unreadable_list_is_set_aside_never_overwritten_silently(tmp_path):
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"watchlist": {"coins": "BTC"}}))
    assert watchlist.load(tmp_path) == {"coins": [], "v": None}
    watchlist.star(tmp_path, "ETH", True, base=None, at_ms=3)
    doc = json.loads((mine(tmp_path) / "profile.json").read_text())
    assert doc["watchlist_unreadable"] == {"coins": "BTC"} and doc["watchlist"]["coins"] == ["ETH"]


def _profile_set(tmp_path) -> tuple:
    p = mine(tmp_path) / "profile.json"
    p.write_text(json.dumps({"allocated_usd": "1000", "risk": {"mode": "pct", "value": "1"}, "max_drawdown_pct": "10",
                             "markets": {"columns": [], "set_at_ms": 1}}))
    return p, p.read_text()


def _read_fails(monkeypatch, p):
    from pathlib import Path
    real = Path.read_text

    def read_text(self, *a, **k):
        if str(self) == str(p):
            raise OSError("EIO")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", read_text)


def test_a_profile_not_read_under_the_lock_is_never_written_over_by_a_star(tmp_path, monkeypatch):
    """The adversarial review of 7c1d3e70, finding A: one failed read of a sound profile.json would have written the
    watchlist alone over the capital, the risk, the drawdown and Markets. Refused, nothing written."""
    p, before = _profile_set(tmp_path)
    _read_fails(monkeypatch, p)
    with pytest.raises(OSError):
        watchlist.star(tmp_path, "BTC", True, base=None, at_ms=5)
    monkeypatch.undo()
    assert p.read_text() == before


def test_a_profile_that_does_not_read_is_never_written_over_by_a_star(tmp_path):
    p = mine(tmp_path) / "profile.json"
    p.write_text("{not json")
    with pytest.raises(OSError):
        watchlist.star(tmp_path, "BTC", True, base=None, at_ms=5)
    assert p.read_text() == "{not json"


def test_the_desk_says_not_saved_when_the_profile_is_not_read(tmp_path, monkeypatch):
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": tmp_path})()
    desk.clock = lambda: 7
    desk.listed = lambda c: True
    p, before = _profile_set(tmp_path)
    _read_fails(monkeypatch, p)
    code, out = desk.set_watchlist({"coin": "BTC", "on": True, "v": None})
    monkeypatch.undo()
    assert code == 503 and out == {"ok": False, "say": "Not saved"} and p.read_text() == before


def test_the_desk_keeps_a_star_and_refuses_an_older_one_or_a_market_it_does_not_list(tmp_path):
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": tmp_path})()
    desk.clock = lambda: 7
    desk.listed = lambda c: c in ("BTC", "ETH")
    code, out = desk.set_watchlist({"coin": "BTC", "on": True, "v": None})
    assert code == 200 and out["ok"] and out["coins"] == ["BTC"]
    v = out["v"]
    assert desk.set_watchlist({"coin": "ETH", "on": True, "v": v})[0] == 200
    code, out = desk.set_watchlist({"coin": "BTC", "on": False, "v": v})
    assert code == 409 and out["stale"] and out["coins"] == ["BTC", "ETH"]
    assert desk.set_watchlist({"coin": "NOPE", "on": True, "v": out["v"]})[0] == 400


def test_the_watchlist_s_period_is_kept_with_the_list_and_a_star_never_resets_it(tmp_path):
    """Framing 90, lot 4 (Vincent: « il en faut un pour chacun. Pour Watchlist et un pour Market »): its own period,
    24h until chosen; choosing it is no change of the list (the version stays, a star built on it is never refused)."""
    assert watchlist.period(tmp_path) == "24h"
    v = watchlist.star(tmp_path, "BTC", True, base=None, at_ms=5)["v"]
    assert watchlist.set_tf(tmp_path, "4h") == {"coins": ["BTC"], "v": v, "tf": "4h"}
    got = watchlist.star(tmp_path, "ETH", True, base=v, at_ms=6)
    assert got["coins"] == ["BTC", "ETH"] and watchlist.period(tmp_path) == "4h"
    with pytest.raises(ValueError):
        watchlist.set_tf(tmp_path, "2h")
    assert watchlist.period(tmp_path) == "4h"
    #: A PERIOD CHOSEN BEFORE ANY STAR: the list empty, never set aside
    other = tmp_path / "other"
    assert watchlist.set_tf(other, "7d") == {"coins": [], "v": None, "tf": "7d"}
    assert watchlist.star(other, "BTC", True, base=None, at_ms=9)["coins"] == ["BTC"] and watchlist.period(other) == "7d"


def test_a_period_is_never_written_over_a_profile_not_read_and_keeps_an_unreadable_list(tmp_path, monkeypatch):
    """Adversarial review of 40fbaabd: the period's write is the star's path (`profile.to_write` under the lock) — a
    profile whose read fails or that is not a JSON object refuses, 503 « Not saved », nothing written; a list that no
    longer reads is kept as written, never replaced by the period."""
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": tmp_path})()
    desk.clock = lambda: 7
    p, before = _profile_set(tmp_path)
    with monkeypatch.context() as m:
        _read_fails(m, p)
        assert desk.set_watchlist({"tf": "4h"}) == (503, {"ok": False, "say": "Not saved"})
    assert p.read_text() == before
    p.write_text("{not json")
    assert desk.set_watchlist({"tf": "4h"}) == (503, {"ok": False, "say": "Not saved"}) and p.read_text() == "{not json"
    p.write_text(json.dumps({"risk": {"mode": "pct", "value": "1"}, "watchlist": {"coins": "BTC", "set_at_ms": 3}}))
    assert desk.set_watchlist({"tf": "4h"})[0] == 200
    doc = json.loads(p.read_text())
    assert doc["watchlist"] == {"coins": "BTC", "set_at_ms": 3, "tf": "4h"} and doc["risk"] == {"mode": "pct", "value": "1"}


def test_the_desk_keeps_the_watchlist_s_period(tmp_path):
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": tmp_path})()
    desk.clock = lambda: 7
    desk.listed = lambda c: True
    assert desk.set_watchlist({"tf": "1h"}) == (200, {"ok": True, "coins": [], "v": None, "tf": "1h"})
    assert desk.set_watchlist({"tf": "5m"})[0] == 400 and watchlist.period(tmp_path) == "1h"


def test_the_watchlist_is_an_account_s_own_never_a_visitor_s():
    from openinterests.account.request import OWN
    from openinterests.app import web_decide
    routes = web_decide._routes()
    assert routes[("GET", web_decide.WATCHLIST_PATH)] == OWN and routes[("POST", web_decide.WATCHLIST_PATH)] == OWN


def test_the_star_sits_left_of_the_logo_and_says_whether_the_asset_is_starred():
    from openinterests.app import asset_page
    html = asset_page.head("BTC", None)
    star = html.index('class="wstar"')
    assert star < html.index('class="logo') and 'data-coin="BTC"' in html and 'aria-pressed="false"' in html
    assert 'aria-label="Add to watchlist"' in html
    assert "/api/watchlist" in asset_page.SCRIPT and "oiWalletLoad" in asset_page.SCRIPT
