"""SCAN NOW (Vincent, 2026-10-10): an admin's test from the strategy's Builder, on the markets he
chooses (1 to 10, never everything) — the editor writes a request only, the engine's unit
scans that strategy alone on those markets, records it « manual », never as the close's pass;
one recommendation per signal still; a market outside its universe is named, not judged;
refused for an inactive strategy or Momentum's v6 (its own engine)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import engine, momentum, store
from tests.test_strategies_engine import T, copy_of_momentum, root  # noqa: F401 — the fixture
from tests.test_strategies_preview import NOW, contexts, oi_at, read

ROOT = Path(__file__).resolve().parents[1]


def script():
    spec = importlib.util.spec_from_file_location("se_scan", ROOT / "scripts" / "machine" / "strategies_engine.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def scan(root, ident="copy", at=NOW, coins=("AVAX",)):
    return engine.scan_now(root, ident, list(coins), now_ms=at, read=read, contexts=contexts, oi_at=oi_at, requested_at=T)


def test_scan_now_recommends_and_is_never_the_close_s_pass(root):
    copy_of_momentum(root)
    out = scan(root)
    assert (out["status"], out["strategy"], out["issued"]) == ("manual", "copy", 1)
    assert engine.last_scan(root, "copy")["issued"] == 1
    auto = engine.pass_close(root, now_ms=NOW, read=read, contexts=contexts, oi_at=oi_at)
    assert (auto["status"], auto["issued"]) == ("done", 0)                 # the close's pass still runs, no second one
    assert len(engine.recommendations(root)) == 1
    assert scan(root)["issued"] == 0                                       # one recommendation per signal


def test_only_the_requested_strategy_is_scanned(root):
    copy_of_momentum(root)
    copy_of_momentum(root, "other")
    scan(root)
    assert {r["strategy"]["id"] for r in engine.recommendations(root)} == {"copy"}


def test_an_inactive_strategy_is_refused_momentum_scanned_like_any(root):
    copy_of_momentum(root)
    store.deactivate(root, "copy", now=T)
    with pytest.raises(ed.Refused):
        ed.Editor(root).scan("copy", {"coins": ["AVAX"]})
    with pytest.raises(ed.Refused):                                        # inactive in this scene
        ed.Editor(root).scan(momentum.ID, {"coins": ["AVAX"]})
    store.activate(root, momentum.ID, now=T)
    assert ed.Editor(root).scan(momentum.ID, {"coins": ["AVAX"]})["pending"]["strategy"] == momentum.ID
    assert scan(root)["refused"] == "not active" and engine.recommendations(root) == []


def test_the_editor_writes_a_request_only_and_the_script_takes_it_once(root):
    copy_of_momentum(root)
    state = ed.Editor(root).scan("copy", {"coins": ["AVAX", "avax ", "AVAX"]})
    assert state["pending"]["coins"] == ["AVAX", "avax"] and state["last"] is None
    assert engine.recommendations(root) == []                              # the editor judged nothing
    se = script()
    assert se.main(["--requests"], {"OI_MOMENTUM_DIR": str(root)}, clock=lambda: NOW / 1000, read=read,
                   contexts=contexts, oi_at=oi_at, pacer=None) == 0
    state = ed.Editor(root).scan_state("copy")
    assert state["pending"] is None and state["last"]["issued"] == 1
    assert se.main(["--requests"], {"OI_MOMENTUM_DIR": str(root)}, clock=lambda: NOW / 1000, read=read,
                   contexts=contexts, oi_at=oi_at, pacer=None) == 0
    assert len([c for c in engine.closes(root) if c["status"] == "manual"]) == 1


def test_the_script_refuses_another_argument_and_any_key(root):
    se = script()
    assert se.main(["--now"], {"OI_MOMENTUM_DIR": str(root)}) == 2
    assert se.main(["--requests"], {"OI_MOMENTUM_DIR": str(root), "HL_SECRET_KEY": "x"}) == 2


def test_the_api_routes_scan_and_the_builder_shows_it():
    assert ed.ROUTE.match("/api/strategies/copy/scan")["verb"] == "scan"
    from openinterests.research.strategies import builder_page
    page = builder_page.builder_page("copy", "Copy")
    assert 'id="bscan"' in page and "Scanning…" in page


def test_the_scan_units_read_no_key_and_take_each_request():
    unit = (ROOT / "deploy" / "openinterests-strategies-scan.service").read_text()
    path = (ROOT / "deploy" / "openinterests-strategies-scan.path").read_text()
    lines = [x for x in unit.splitlines() if x and not x.startswith("#")]
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/strategies_engine.py --requests" in lines
    assert not [x for x in lines if x.startswith("EnvironmentFile")]
    assert "PathExistsGlob=/var/lib/openinterests/momentum-breakout/recommendations/scan-requests/*.json" in path
    install = (ROOT / "deploy" / "install-strategies-engine.sh").read_text()
    assert "systemctl enable --now openinterests-strategies-scan.path" in install


@pytest.mark.parametrize("coins", [[], None, [" "], [f"C{i}" for i in range(11)]])
def test_never_a_scan_of_everything_one_to_ten_markets(root, coins):
    copy_of_momentum(root)
    with pytest.raises(ed.Refused):
        ed.Editor(root).scan("copy", {"coins": coins})
    assert engine.pending(root, "copy") is None


def test_only_the_chosen_markets_are_judged_the_others_named(root):
    copy_of_momentum(root)
    out = scan(root, coins=("SOL",))                                       # AVAX would have been recommended
    assert out["issued"] == 0 and engine.recommendations(root) == []
    out = scan(root, coins=("AVAX", "NOPE"))
    assert out["issued"] == 1 and out["outside"] == ["NOPE"] and out["coins"] == ["AVAX", "NOPE"]


def test_a_scan_without_telegram_sends_no_card_with_telegram_one(root):
    from openinterests.research import recommendations_notify as rn
    copy_of_momentum(root)
    ed.Editor(root).scan("copy", {"coins": ["AVAX"], "telegram": False})
    assert engine.pending(root, "copy")["telegram"] is False
    se = script()
    se.main(["--requests"], {"OI_MOMENTUM_DIR": str(root)}, clock=lambda: NOW / 1000, read=read,
            contexts=contexts, oi_at=oi_at, pacer=None)
    assert engine.last_scan(root, "copy")["telegram"] is False
    [r] = engine.recommendations(root)
    assert r["telegram"] is False
    sent = []
    assert rn.send_new(root, token="t", chat=1, now_ms=NOW, sender=lambda *a, **k: sent.append(a)) == [] and sent == []
    assert ed.Editor(root).scan("copy", {"coins": ["AVAX"]})["pending"]["telegram"] is True      # the default: sent


def test_an_automatic_pass_at_the_same_time_never_overwrites_a_scan_s_dont_send(root, monkeypatch):
    """Review 2026-10-10: the pass reads the known records at its start; a scan written in
    between must survive — the first record written of a signal is the one kept."""
    copy_of_momentum(root)
    scan(root)                                                             # telegram on: the scan writes first…
    [first] = engine.recommendations(root)
    path = root / "recommendations" / f"{first['id']}.json"
    data = path.read_text().replace('"status": "open"', '"status": "open",\n "telegram": false')
    path.write_text(data)                                                  # …as a « Don't send » scan
    real = engine.recommendations
    monkeypatch.setattr(engine, "recommendations", lambda r: [] if r == root else real(r))   # the pass's stale view
    out = engine.pass_close(root, now_ms=NOW, read=read, contexts=contexts, oi_at=oi_at)
    assert out["issued"] == 0 and path.read_text() == data                 # never overwritten, not counted


def test_a_record_is_written_whole_or_not_at_all():
    import inspect
    src = inspect.getsource(engine._write_new)
    assert "os.link" in src and "FileExistsError" in src


def test_no_scan_button_where_the_server_refuses_it(root):
    from openinterests.research.strategies import builder_page
    assert ed.Editor(root).draft(momentum.ID)["scannable"] is False        # inactive in this scene
    copy_of_momentum(root)
    assert ed.Editor(root).draft("copy")["scannable"] is True
    store.deactivate(root, "copy", now=T)
    assert ed.Editor(root).draft("copy")["scannable"] is False
    assert "S.running && S.scannable && !S.archived" in builder_page.builder_page("copy", "Copy")


def test_a_request_appears_whole_or_not_at_all(root, monkeypatch):
    """Review 2026-10-10: the request was written in place — the path unit could start the
    service on half a file. Written to a temporary name the unit does not watch, then renamed."""
    import os
    copy_of_momentum(root)

    def broken(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(OSError):
        ed.Editor(root).scan("copy", {"coins": ["AVAX"]})
    d = root / "recommendations" / engine.REQUESTS
    assert list(d.glob("*.json")) == [] and list(d.glob("*")) == []          # nothing watched, no leftover


def test_an_unreadable_request_is_set_aside_and_said_never_dropped(root):
    copy_of_momentum(root)
    d = root / "recommendations" / engine.REQUESTS
    d.mkdir(parents=True)
    (d / "copy.json").write_text('{"strategy": "copy", "coi')                # half a file
    assert engine.claim_requests(root) == []
    assert not (d / "copy.json").exists() and len(list((d / "rejected").glob("copy*"))) == 1
    last = engine.last_scan(root, "copy")
    assert last["refused"] == "unreadable request" and last["issued"] == 0
    assert ed.Editor(root).scan_state("copy")["last"]["refused"] == "unreadable request"


def test_a_request_is_taken_by_one_run_only(root):
    copy_of_momentum(root)
    ed.Editor(root).scan("copy", {"coins": ["AVAX"]})
    first, second = engine.claim_requests(root), engine.claim_requests(root)
    assert [r["strategy"] for r in first] == ["copy"] and second == []
