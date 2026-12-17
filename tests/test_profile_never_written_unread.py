"""A PROFILE NOT READ IS NEVER WRITTEN OVER (framing 90, lot 2; second adversarial pass on bfdb43a3, residual R1).

Every writer of `profile.json` reads the whole document under its lock through one strict read: none is `{}`. Before,
one failed read under the lock wrote back a profile holding only the setting saved — the capital gone, read as « no
capital », and the « Max $x » bound of a resting limit's move lifted in silence (`relay._profile_bounds`).

- A read that failed (OSError, transient) refuses for every writer, nothing written; the desk says « Not saved » (503).
- A content that is not a JSON object (bytes that are not UTF-8, text that is not JSON, JSON that is not an object) is
  set aside (`profile.json.unreadable-<ms>`, kept, never deleted) ONLY by the capital the user types — the account never
  blocked for good, the capital written with it; every other writer refuses, so none turns « unreadable » (the relay
  refuses) into « no capital » (a cap lifted)."""
from __future__ import annotations

from pathlib import Path

import pytest

from openinterests.account import profile
from openinterests.app import columns, watchlist
from openinterests.ideas import recaps
from tests.account_scene import mine

SOUND = (b'{"allocated_usd": "1000", "risk": {"mode": "usd", "value": "10"}, "max_drawdown_pct": "10", '
         b'"markets": {"columns": [], "set_at_ms": 1}, "notifications": {"mode": "close"}}')

WRITERS = {
    "capital": lambda r: profile.write_profile(r, "2000", at_ms=5),
    "risk": lambda r: profile.write_risk(r, "pct", "1", at_ms=5),
    "drawdown": lambda r: profile.write_max_drawdown(r, "20", at_ms=5),
    "columns": lambda r: columns.save(r, {"columns": [columns.DEFAULT[0]]}, at_ms=5),
    "views": lambda r: columns.save(r, {"view": "movers", "custom": {}}, at_ms=5),
    "view": lambda r: columns.save_view(r, "flows"),
    "scope": lambda r: columns.save_scope(r, {"tf": "24h", "types": [], "where": []}, at_ms=5),
    "notifications": lambda r: recaps.write(r, dict(recaps.DEFAULT), at_ms=5),
    "watchlist": lambda r: watchlist.star(r, "BTC", True, base=None, at_ms=5),
    #: THE TWO DAY LIMITS (epic-spotting-notifications, S3)
    "limits": lambda r: profile.write_limit(r, "trades", "5", at_ms=5),
}


def _path(root) -> Path:
    return mine(root) / "profile.json"


@pytest.mark.parametrize("writer", sorted(WRITERS))
def test_each_writer_writes_a_profile_that_does_not_exist_yet(tmp_path, writer):
    WRITERS[writer](tmp_path)
    assert _path(tmp_path).exists()


@pytest.mark.parametrize("writer", sorted(WRITERS))
def test_a_failed_read_under_the_lock_leaves_the_profile_byte_for_byte(tmp_path, monkeypatch, writer):
    p = _path(tmp_path)
    p.write_bytes(SOUND)
    real = Path.read_text

    def read_text(self, *a, **k):
        if str(self) == str(p):
            raise OSError("EIO")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", read_text)
    with pytest.raises(profile.Unread):
        WRITERS[writer](tmp_path)
    monkeypatch.undo()
    assert p.read_bytes() == SOUND


BROKEN = [b"{not json", b'\xff\xfe{"allocated_usd": "1000"}', b'["a list"]']
BROKEN_IDS = ["not-json", "not-utf8", "not-an-object"]


@pytest.mark.parametrize("bad", BROKEN, ids=BROKEN_IDS)
@pytest.mark.parametrize("writer", sorted(set(WRITERS) - {"capital"}))
def test_a_broken_profile_is_never_written_over_but_by_the_capital_typed(tmp_path, writer, bad):
    p = _path(tmp_path)
    p.write_bytes(bad)
    with pytest.raises(profile.Unread):
        WRITERS[writer](tmp_path)
    assert p.read_bytes() == bad and [f.name for f in p.parent.iterdir() if "unreadable" in f.name] == []


@pytest.mark.parametrize("bad", BROKEN, ids=BROKEN_IDS)
def test_the_capital_typed_sets_a_broken_profile_aside_and_is_written(tmp_path, bad):
    p = _path(tmp_path)
    p.write_bytes(bad)
    profile.write_profile(tmp_path, "2000", at_ms=5)
    assert (p.parent / "profile.json.unreadable-5").read_bytes() == bad
    assert profile.read_profile(tmp_path)["allocated_usd"] == "2000"
    p.write_bytes(bad)                                     # broken again in the same millisecond: both kept
    profile.write_profile(tmp_path, "3000", at_ms=5)
    assert (p.parent / "profile.json.unreadable-5-1").read_bytes() == bad
    assert (p.parent / "profile.json.unreadable-5").read_bytes() == bad
    assert profile.read_profile(tmp_path)["allocated_usd"] == "3000"


def _desk(root):
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": root})()
    desk.clock = lambda: 7
    desk.listed = lambda c: True
    return desk


GESTURES = {
    "capital": lambda d: d.set_allocated("2000"),
    "risk": lambda d: d.set_risk("pct", "1"),
    "drawdown": lambda d: d.set_drawdown("20"),
    "notifications": lambda d: d.set_notifications(dict(recaps.DEFAULT)),
    "columns": lambda d: d.set_columns({"columns": [columns.DEFAULT[0]]}),
    "views": lambda d: d.set_columns({"view": "movers", "custom": {}}),
    "view": lambda d: d.set_columns({"view": "flows"}),
    "scope": lambda d: d.set_scope({"tf": "24h", "types": [], "where": []}),
    "watchlist": lambda d: d.set_watchlist({"coin": "BTC", "on": True, "v": None}),
    "limits": lambda d: d.set_limit("trades", "5"),
}


@pytest.mark.parametrize("gesture", sorted(set(GESTURES) - {"capital"}))
def test_the_desk_says_not_saved_never_the_codec_s_words(tmp_path, gesture):
    p = _path(tmp_path)
    p.write_bytes(b'\xff\xfe{"allocated_usd": "1000"}')
    assert GESTURES[gesture](_desk(tmp_path)) == (503, {"ok": False, "say": "Not saved"})
    assert p.read_bytes() == b'\xff\xfe{"allocated_usd": "1000"}'


def test_the_desk_s_capital_sets_a_broken_profile_aside_and_a_failed_read_says_not_saved(tmp_path, monkeypatch):
    p = _path(tmp_path)
    p.write_bytes(b"{not json")
    code, out = GESTURES["capital"](_desk(tmp_path))
    assert code == 200 and out["allocated_usd"] == "2000"
    assert [f.read_bytes() for f in p.parent.iterdir() if f.name.startswith("profile.json.unreadable-")] == [b"{not json"]
    before = p.read_bytes()
    real = Path.read_text

    def read_text(self, *a, **k):
        if str(self) == str(p):
            raise OSError("EIO")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", read_text)
    assert GESTURES["capital"](_desk(tmp_path)) == (503, {"ok": False, "say": "Not saved"})
    monkeypatch.undo()
    assert p.read_bytes() == before
