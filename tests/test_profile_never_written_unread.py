"""A PROFILE NOT READ IS NEVER WRITTEN OVER (framing 90, lot 2; second adversarial pass on bfdb43a3, residual R1).

Every writer of `profile.json` reads the whole document under its lock through one strict read: none is `{}`; one that
exists and is not read (a read that failed, bytes that are not UTF-8, text that is not JSON, JSON that is not an object)
refuses, nothing written. Before, one failed read under the lock wrote back a profile holding only the setting saved —
the capital gone, read as « no capital », and the « Max $x » bound of a resting limit's move lifted in silence
(`relay._profile_bounds`). The desk answers a refusal « Not saved » (503), never a write."""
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
    "views": lambda r: columns.save(r, {"view": "overview", "custom": {}}, at_ms=5),
    "view": lambda r: columns.save_view(r, "flows"),
    "scope": lambda r: columns.save_scope(r, {"tf": "24h", "types": [], "where": []}, at_ms=5),
    "notifications": lambda r: recaps.write(r, dict(recaps.DEFAULT), at_ms=5),
    "watchlist": lambda r: watchlist.star(r, "BTC", True, base=None, at_ms=5),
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


@pytest.mark.parametrize("bad", [b"{not json", b'\xff\xfe{"allocated_usd": "1000"}', b'["a list"]'],
                         ids=["not-json", "not-utf8", "not-an-object"])
@pytest.mark.parametrize("writer", sorted(WRITERS))
def test_a_profile_that_does_not_read_is_never_written_over(tmp_path, writer, bad):
    p = _path(tmp_path)
    p.write_bytes(bad)
    with pytest.raises(profile.Unread):
        WRITERS[writer](tmp_path)
    assert p.read_bytes() == bad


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
    "views": lambda d: d.set_columns({"view": "overview", "custom": {}}),
    "view": lambda d: d.set_columns({"view": "flows"}),
    "scope": lambda d: d.set_scope({"tf": "24h", "types": [], "where": []}),
    "watchlist": lambda d: d.set_watchlist({"coin": "BTC", "on": True, "v": None}),
}


@pytest.mark.parametrize("gesture", sorted(GESTURES))
def test_the_desk_says_not_saved_never_the_codec_s_words(tmp_path, gesture):
    p = _path(tmp_path)
    p.write_bytes(b'\xff\xfe{"allocated_usd": "1000"}')
    assert GESTURES[gesture](_desk(tmp_path)) == (503, {"ok": False, "say": "Not saved"})
    assert p.read_bytes() == b'\xff\xfe{"allocated_usd": "1000"}'
