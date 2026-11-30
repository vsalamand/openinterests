"""LOT A0'S OTHER COLLECTION (framing `openinterests-reviews/77-trade-like-a-machine/v2/build/D1/KPI.md`, « La collecte
minimale »): one line an hourly pass (`passes.jsonl`), one line a heartbeat with its expected period (`health.jsonl`,
Vincent's O45: a missing beat is down or unknown, never skipped), the incident register in the backup with a runbook field
per unit — and the usage events' key only in Mainnet's sealed archive."""
from __future__ import annotations

import importlib.util
import json
import re
import tarfile
from pathlib import Path

import pytest

from openinterests.account import usage as U

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "machine" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _lines(path: Path) -> list:
    raw = path.read_bytes()
    raw.decode("ascii")
    return [json.loads(x) for x in raw.splitlines() if x]


# -- the heartbeat's beats ---------------------------------------------------------------------------------------------

URL = "https://hc-ping.com/0b7a6c1e-0000-4000-8000-000000000000"


def availability(beats: list, start_ms: int, end_ms: int) -> tuple:
    """WHAT A READER COMPUTES (O45), here to prove the lines allow it: the expected slots of `every_s` over the period,
    each up only if a beat in it says ok — a slot without a beat is down or unknown, never left out."""
    every = beats[0]["every_s"] * 1000
    slots = range(start_ms // every, -(-end_ms // every))
    ok = {b["t"] // every for b in beats if b["ok"]}
    seen = {b["t"] // every for b in beats}
    return sum(1 for s in slots if s in ok), len(slots), [s * every for s in slots if s not in seen]


def test_each_beat_is_a_line_with_its_expected_period_and_a_gap_is_visible(tmp_path):
    m = _load("heartbeat")
    log = tmp_path / "health.jsonl"
    t0 = 1_800_000_000
    pings = []
    for i, down in ((0, []), (1, ["openinterests-paper.service"]), (3, [])):          # the beat at i = 2 never came
        assert m.main({"OI_HEARTBEAT_URL": URL, "OI_HEALTH_LOG": str(log)}, ping=lambda u, b: pings.append(u),
                      failed=lambda: down, clock=lambda: t0 + 300 * i + 4) == 0
    beats = _lines(log)
    assert beats[1] == {"t": (t0 + 304) * 1000, "ok": False, "failed_units": ["openinterests-paper.service"],
                        "every_s": 300}
    up, expected, missing = availability(beats, t0 * 1000, (t0 + 1200) * 1000)
    assert (up, expected, missing) == (2, 4, [(t0 + 600) * 1000])
    assert len(pings) == 3


def test_the_period_is_the_timer_s_and_a_beat_is_recorded_without_a_url(tmp_path, capsys):
    m = _load("heartbeat")
    timer = (DEPLOY / "openinterests-heartbeat.timer").read_text()
    assert "OnCalendar=*-*-* *:04/5:00 UTC" in timer and m.EVERY_S == 300
    log = tmp_path / "health.jsonl"
    assert m.main({"OI_HEALTH_LOG": str(log)}, ping=lambda u, b: 1 / 0, failed=lambda: []) == 0
    assert [b["ok"] for b in _lines(log)] == [True] and "disabled" in capsys.readouterr().out


def test_a_beat_it_cannot_record_never_stops_the_ping(tmp_path, capsys):
    m = _load("heartbeat")
    pings = []
    assert m.main({"OI_HEARTBEAT_URL": URL, "OI_HEALTH_LOG": str(tmp_path)}, ping=lambda u, b: pings.append(u),
                  failed=lambda: []) == 0
    assert pings == [URL] and "health not recorded" in capsys.readouterr().err


@pytest.mark.parametrize("leaves", (True, False))
def test_the_ping_goes_before_the_line_so_a_hung_disk_never_holds_it(tmp_path, leaves):
    """Adversarial review of lot A0: a write that hangs would have held the ping past the unit's limit."""
    m = _load("heartbeat")
    log = tmp_path / "health.jsonl"
    seen = []

    def ping(u, b):
        seen.append(log.exists())
        if not leaves:
            raise OSError("down")
    assert m.main({"OI_HEARTBEAT_URL": URL, "OI_HEALTH_LOG": str(log)}, ping=ping, failed=lambda: []) == (
        0 if leaves else 1)
    assert seen == [False] and len(_lines(log)) == 1


def test_testnet_records_its_beats_in_its_state_mainnet_not_yet():
    """Testnet's heartbeat runs as root: its state's `health.jsonl`. Mainnet's runs as a transient user who reaches no
    folder its backup's user reads: none rendered — said in the PR, not established there."""
    unit = (DEPLOY / "openinterests-heartbeat.service").read_text()
    assert "Environment=OI_HEALTH_LOG=/var/lib/openinterests/health.jsonl" in unit.splitlines()
    spec = importlib.util.spec_from_file_location("mainnet_units", DEPLOY / "mainnet" / "units.py")
    units = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(units)
    rendered = units.render("openinterests-heartbeat.service", unit)
    assert "OI_HEALTH_LOG" not in rendered and "DynamicUser=yes" in rendered


# -- the hourly pass's line ----------------------------------------------------------------------------------------------

class Judge:
    born, ended = ["a", "b"], ["c"]


class Pacer:
    total = 7_600


@pytest.mark.parametrize("ends", ("judged", "no capture", "raises"))
def test_each_pass_writes_one_line_however_it_ends(tmp_path, monkeypatch, ends):
    m = _load("markets_facts")

    def judged(root, cd, capture, mf, daily_cache, seen):
        if ends == "no capture":
            return 1
        seen.update(valued=["BTC", "ETH"], pacer=Pacer(), judge=Judge())
        if ends == "raises":
            raise RuntimeError("down")
        seen["doc"] = {"universe": 356, "complete": False, "late": ["X", "Y"]}
        return 1
    monkeypatch.setattr(m, "_judged", judged)
    if ends == "raises":
        with pytest.raises(RuntimeError):
            m._pass(tmp_path, None, None, None, None)
    else:
        assert m._pass(tmp_path, None, None, None, None) == 1
    [got] = _lines(tmp_path / "passes.jsonl")
    assert set(got) == {"start", "end", "valued", "universe", "complete", "late", "born", "ended", "weight", "exit"}
    assert got["start"] <= got["end"]
    if ends == "judged":
        assert {k: got[k] for k in ("valued", "universe", "complete", "late", "born", "ended", "weight", "exit")} == {
            "valued": 2, "universe": 356, "complete": False, "late": 2, "born": 2, "ended": 1, "weight": 7_600, "exit": 1}
    elif ends == "raises":
        assert got["exit"] is None and got["valued"] == 2 and got["universe"] is None
    else:
        assert got["exit"] == 1 and got["valued"] == 0 and got["born"] is None


def test_a_line_it_cannot_write_never_changes_the_pass(tmp_path, monkeypatch):
    m = _load("markets_facts")
    monkeypatch.setattr(m, "_judged", lambda *a: 0)
    (tmp_path / "passes.jsonl").mkdir()
    assert m._pass(tmp_path, None, None, None, None) == 0


def test_the_real_pass_hands_its_facts_to_its_line():
    src = (ROOT / "scripts" / "machine" / "markets_facts.py").read_text()
    body = src.split("def _judged(", 1)[1].split("\ndef ", 1)[0]
    for said in ('seen.update(valued=valued, pacer=pacer)', 'seen["judge"] = judge', 'seen["doc"] = doc'):
        assert said in body, said


# -- the backup ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rel", ["momentum-breakout/testnet/events/2026-11-30.jsonl",
                                 "momentum-breakout/mainnet/events/2026-11-30.jsonl", "momentum-breakout/passes.jsonl",
                                 "health.jsonl", "alerts/incidents.jsonl"])
def test_the_collection_is_inside_the_backup(rel):
    m = _load("state_backup")
    assert m.excluded(rel) is None and m.excluded(rel, sealed=True) is None


def test_the_alert_stamps_stay_out_and_the_key_is_only_in_the_sealed_archive(tmp_path):
    m = _load("state_backup")
    assert m.excluded("alerts/openinterests-paper.service.said") == "cache"
    key = "momentum-breakout/" + U.KEY_FILE
    assert m.SEALED_ONLY == (key,) and m.excluded(key) == "secret" and m.excluded(key, sealed=True) is None
    state = tmp_path / "state"
    for rel in (key, "momentum-breakout/testnet/events/2026-11-30.jsonl", "alerts/incidents.jsonl", "health.jsonl"):
        (state / rel).parent.mkdir(parents=True, exist_ok=True)
        (state / rel).write_text("x\n")
    clear, sealed = tmp_path / "clear.tar.gz", tmp_path / "sealed.tar.gz"
    m.build_archive(state, clear, now_s=1_800_000_000)
    m.build_archive(state, sealed, now_s=1_800_000_000, sealed=True)
    with tarfile.open(clear) as t:
        assert f"state/{key}" not in t.getnames() and "state/health.jsonl" in t.getnames()
    with tarfile.open(sealed) as t:
        assert f"state/{key}" in t.getnames()


def test_the_seal_archives_with_the_key(tmp_path, monkeypatch):
    m = _load("state_backup")
    asked = []
    monkeypatch.setattr(m, "build_archive", lambda *a, **k: asked.append(k) or {"files": {}})
    monkeypatch.setattr(m, "restore_archive", lambda *a, **k: None)
    recipient = tmp_path / "r.asc"
    recipient.write_text("k")

    class Run:
        returncode, stdout, stderr = 0, b"sealed", b""
    import io
    m.seal(tmp_path, recipient, io.BytesIO(), now_s=1, run=lambda *a, **k: Run())
    assert asked and asked[0]["sealed"] is True


def test_mainnet_s_register_is_archived_from_its_alert_s_folder_and_never_fails_the_backup(tmp_path, capsys):
    m = _load("state_backup")
    spec = importlib.util.spec_from_file_location("mainnet_units", DEPLOY / "mainnet" / "units.py")
    units = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(units)
    #: THE CONSTANT IS THE RENDERED UNITS' OWN
    assert m.ELSEWHERE == {units.DATA: {"alert-state/incidents.jsonl": f"{units.ALERT_STATE}/incidents.jsonl"}}
    state, alerts = tmp_path / "data", tmp_path / "alerts"
    state.mkdir()
    alerts.mkdir()
    (alerts / "incidents.jsonl").write_text('{"unit": "x"}\n')
    (alerts / "x.service.said").write_text("1\n")
    where = {str(state): {"alert-state/incidents.jsonl": str(alerts / "incidents.jsonl")}}
    out = tmp_path / "a.tar.gz"
    manifest = m.build_archive(state, out, now_s=1_800_000_000, sealed=True, elsewhere=where)
    assert list(manifest["files"]) == ["alert-state/incidents.jsonl"]
    m.restore_archive(out, tmp_path / "back")
    assert (tmp_path / "back" / "alert-state" / "incidents.jsonl").read_text() == '{"unit": "x"}\n'
    #: A LINK THERE IS NEVER FOLLOWED; AN UNREADABLE ONE IS SAID AND LEFT OUT
    (alerts / "incidents.jsonl").unlink()
    (alerts / "incidents.jsonl").symlink_to(alerts / "x.service.said")
    assert m.build_archive(state, tmp_path / "b.tar.gz", now_s=1, elsewhere=where)["files"] == {}
    assert "not archived" in capsys.readouterr().err


def test_after_a_restore_the_live_register_is_archived_never_the_restored_copy(tmp_path):
    """Adversarial review of lot A0: a restore leaves `alert-state/incidents.jsonl` under the data root, frozen; the next
    backups archive the live register in its place, never the copy."""
    m = _load("state_backup")
    state, alerts = tmp_path / "data", tmp_path / "alerts"
    (state / "alert-state").mkdir(parents=True)
    alerts.mkdir()
    (state / "alert-state" / "incidents.jsonl").write_text('{"unit": "restored"}\n')
    (alerts / "incidents.jsonl").write_text('{"unit": "restored"}\n{"unit": "later"}\n')
    where = {str(state): {"alert-state/incidents.jsonl": str(alerts / "incidents.jsonl")}}
    m.build_archive(state, tmp_path / "a.tar.gz", now_s=1_800_000_000, sealed=True, elsewhere=where)
    m.restore_archive(tmp_path / "a.tar.gz", tmp_path / "back")
    assert (tmp_path / "back" / "alert-state" / "incidents.jsonl").read_text().count("later") == 1


def test_a_clear_archive_keeps_the_incidents_without_their_words_the_sealed_one_whole(tmp_path):
    """Adversarial review of lot A0: a journal's tail may print what no file name says is a secret — out of the clear
    (Testnet's, at GitHub) archive; its unit, instant, result and runbook kept; the sealed one keeps every byte."""
    m = _load("state_backup")
    state = tmp_path / "state"
    (state / "alerts").mkdir(parents=True)
    row = {"at_ms": 1, "unit": "openinterests-paper.service", "result": "exit-code", "runbook": None,
           "error": "token=abc", "text": "x failed · token=abc", "journal": ["https://api.example/botSECRET/send"]}
    whole = json.dumps(row) + "\nnot json\n" + json.dumps({"unit": "openinterests-paper.service", "analysis": "ok"}) + "\n"
    (state / "alerts" / "incidents.jsonl").write_text(whole)
    for sealed in (False, True):
        out = tmp_path / f"{sealed}.tar.gz"
        m.build_archive(state, out, now_s=1_800_000_000, sealed=sealed)
        into = tmp_path / f"back-{sealed}"
        m.restore_archive(out, into)
        got = (into / "alerts" / "incidents.jsonl").read_text()
        if sealed:
            assert got == whole
        else:
            assert "SECRET" not in got and "abc" not in got and "not json" not in got
            assert [json.loads(x) for x in got.splitlines()] == [
                {"at_ms": 1, "unit": "openinterests-paper.service", "result": "exit-code", "runbook": None},
                {"unit": "openinterests-paper.service", "analysis": "ok"}]


# -- the runbook field --------------------------------------------------------------------------------------------------

def test_an_incident_carries_its_unit_s_runbook_when_it_names_one(tmp_path):
    m = _load("momentum_unit_alert")
    show = {"Result": "exit-code", "Description": "OpenInterests - x"}
    for documentation, expected in (("", None), ("man:x(1) https://runbooks.example/paper", "https://runbooks.example/paper")):
        state = tmp_path / documentation[:3].replace(":", "")
        assert m.main(["openinterests-paper.service"], {"OI_ALERT_STATE": str(state)},
                      show=lambda u: dict(show, Documentation=documentation), journal=lambda u: [],
                      network_of=lambda e: "testnet") == 0
        [row] = [json.loads(x) for x in (state / "incidents.jsonl").read_text().splitlines()]
        assert row["runbook"] == expected
    assert re.search(r'"-p", "Documentation"', (ROOT / "scripts" / "machine" / "momentum_unit_alert.py").read_text())
