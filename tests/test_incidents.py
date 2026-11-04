"""TECHNICAL ERRORS DETECTED, ANALYSED AND FOLLOWED TO THEIR RESOLUTION (Vincent, 2026-11-03, manual trade mandate
§0septies.6: « Les erreurs techniques sont détectées, analysées et suivies jusqu'à résolution ; les enregistrer sans
les examiner ne suffit pas »). Telegram carries recommendations only: a failed unit and a trader that stopped
answering go to one register; `incidents.py` lists what is open, notes each analysis, and closes an incident only
with its resolution — a failure after it opens it again."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "machine" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _failure(reg: Path, unit: str, at_s: int, error="RuntimeError: x"):
    reg.parent.mkdir(parents=True, exist_ok=True)
    with reg.open("a") as f:
        f.write(json.dumps({"at_ms": at_s * 1000, "unit": unit, "name": unit, "result": "exit-code", "error": error,
                            "text": f"{unit} failed", "journal": []}) + "\n")


def test_the_trader_watch_records_an_incident_and_sends_nothing(tmp_path):
    m = _load("momentum_trader_watch")
    sent = []
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_ALERT_STATE": str(tmp_path / "alerts"), "OI_NETWORK": "testnet"}
    import openinterests.research.momentum_breakout.watch as W
    orig = W.run
    W.run = lambda root, *, read, send, now_ms: (send("⚠️ <b>Testnet trader not answering</b> · BTC held"), "x")[1]
    try:
        assert m.main([], env, transport=type("T", (), {"send_message": lambda *a, **k: sent.append(a)})(),
                      read=lambda body: {}, clock=lambda: 1_800_000_000) == 0
    finally:
        W.run = orig
    assert sent == []
    [row] = [json.loads(l) for l in (tmp_path / "alerts" / "incidents.jsonl").read_text().splitlines()]
    assert row["unit"] == "openinterests-momentum-watch.service" and row["text"] == "Testnet trader not answering · BTC held"


def test_an_incident_is_open_until_resolved_and_a_new_failure_opens_it_again(tmp_path, capsys):
    reg = tmp_path / "alerts" / "incidents.jsonl"
    m = _load("incidents")
    _failure(reg, "openinterests-paper.service", 1_800_000_000, "TimeoutError")
    _failure(reg, "openinterests-paper.service", 1_800_000_600, "TimeoutError")
    _failure(reg, "openinterests-heartbeat.service", 1_800_000_300)
    [a, b] = m.open_incidents(reg)
    assert (a["unit"], a["count"], a["last_error"]) == ("openinterests-paper.service", 2, "TimeoutError")
    assert b["unit"] == "openinterests-heartbeat.service" and not a["analysis"]
    m.main(["note", "openinterests-paper.service", "timeouts during the 19:05 overload (swap)"], reg=reg,
           clock=lambda: 1_800_001_000)
    assert m.open_incidents(reg)[0]["analysis"] == ["timeouts during the 19:05 overload (swap)"]
    m.main(["resolve", "openinterests-paper.service", "VPS at 4 GB"], reg=reg, clock=lambda: 1_800_002_000)
    assert [i["unit"] for i in m.open_incidents(reg)] == ["openinterests-heartbeat.service"]
    _failure(reg, "openinterests-paper.service", 1_800_003_000)
    assert {i["unit"] for i in m.open_incidents(reg)} == {"openinterests-paper.service", "openinterests-heartbeat.service"}
    assert m.main(["list"], reg=reg, clock=lambda: 1_800_003_100) == 0
    out = capsys.readouterr().out
    assert "openinterests-paper.service" in out and "1 failure" in out


def test_a_resolution_needs_its_words(tmp_path):
    reg = tmp_path / "incidents.jsonl"
    _failure(reg, "openinterests-paper.service", 1_800_000_000)
    m = _load("incidents")
    assert m.main(["resolve", "openinterests-paper.service"], reg=reg) == 2
    assert m.main(["resolve", "openinterests-unknown.service", "x"], reg=reg) == 2
    assert len(m.open_incidents(reg)) == 1


def test_on_mainnet_the_trader_watch_still_says_it_on_telegram(tmp_path):
    """Review of 726a5543: Mainnet's perimeter kept."""
    m = _load("momentum_trader_watch")
    sent = []
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "mainnet", "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1"}
    import openinterests.research.momentum_breakout.watch as W
    orig = W.run
    W.run = lambda root, *, read, send, now_ms: (send("⚠️ <b>Trader not answering</b>"), "x")[1]
    try:
        assert m.main([], env, transport=type("T", (), {"send_message": lambda self, *a, **k: sent.append(a)})(),
                      read=lambda body: {}, clock=lambda: 1_800_000_000) == 0
    finally:
        W.run = orig
    assert len(sent) == 1 and not (tmp_path / "alerts").exists()


def test_check_fails_while_an_incident_open_for_a_day_has_no_analysis(tmp_path, capsys):
    """Review of 726a5543: who examines the register, and when. `check` is run at each work session's opening and at
    each deployment (manual trade mandate §0septies.6); it fails while an incident open for more than a day has no
    analysis written, and names it."""
    reg = tmp_path / "incidents.jsonl"
    m = _load("incidents")
    _failure(reg, "openinterests-paper.service", 1_800_000_000)
    assert m.main(["check"], reg=reg, clock=lambda: 1_800_000_000 + 23 * 3600) == 0       # within the day: listed
    assert m.main(["check"], reg=reg, clock=lambda: 1_800_000_000 + 25 * 3600) == 1
    assert "openinterests-paper.service" in capsys.readouterr().out
    m.main(["note", "openinterests-paper.service", "timeouts during the swap of 2026-11-03"], reg=reg,
           clock=lambda: 1_800_000_000 + 25 * 3600)
    assert m.main(["check"], reg=reg, clock=lambda: 1_800_000_000 + 26 * 3600) == 0
