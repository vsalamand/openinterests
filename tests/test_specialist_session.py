"""ONE CONVERSATION, ITS LEDGER AND ITS BUDGETS (mandate MVP 2 T3 §7, §10, §11).

The data perimeter holds by construction: a computation only receives the
mandate's extracts, so an instrument outside the mandate fails for absence
of data. The thirteenth computation and an exhausted CPU budget are refused
with their reason; a sheet whose figures cite no computation is refused;
the cost of the session is counted from the API's usage fields; the
transcript is on disk, the only memory."""
from __future__ import annotations

import gzip
import json
import types

import pytest

from openinterests.specialists import perimeter, sandbox
from openinterests.specialists import session as S
from tests.draft_scene import local_sandbox

__all__ = ["local_sandbox"]
H = 3600
NOW = 1_790_600_000


class Marche:
    def __init__(self, coin):
        self.coin = coin

    def candles(self, now, lookback):
        base = {"BTC": 100, "ETH": 10, "SOL": 1}[self.coin]
        return {"closed": [[t, str(base), str(base + 1), str(base - 1), str(base), "5"]
                           for t in range(NOW - NOW % H - 48 * H, NOW - NOW % H, H)],
                "current_open": None, "t_read": now, "source": "x"}

    def funding(self, depuis):
        return {"rates": [[h, "0.00001"] for h in range(depuis - depuis % H + H, NOW, H)][:500],
                "t_read": NOW, "source": "x"}


def _archive(tmp_path):
    a = tmp_path / "hl"
    a.mkdir()
    with gzip.open(a / "candles_4h.jsonl.gz", "wt") as f:
        for coin in ("BTC", "ETH", "DOGE"):
            f.write(json.dumps({"coin": coin, "t": 1_700_000_000, "o": "1", "h": "2",
                                "l": "0.5", "c": "1.5", "v": "3"}) + "\n")
    with gzip.open(a / "funding.jsonl.gz", "wt") as f:
        f.write(json.dumps({"coin": "BTC", "t": 1_700_002_800, "rate": "0.0001"}) + "\n")
    return a


def _session(tmp_path, instruments=("BTC", "ETH"), entry="leads"):
    racine = tmp_path / "agents"
    s = S.start(racine, entry=entry, text="Look for crowded longs.", now=NOW,
                mandate={"instruments": list(instruments), "horizon": "a day"})
    return racine, s["sid"]


def test_one_conversation_at_a_time_and_its_entry_named_first(tmp_path):
    racine, sid = _session(tmp_path)
    with pytest.raises(S.SessionRefused, match="another conversation is open"):
        S.start(racine, entry="idea", text="x", now=NOW + 1)
    lignes = S.transcript(racine, sid)
    assert lignes[0] == {"at": NOW, "role": "state", "content": "Propose me leads"}
    assert lignes[1]["content"] == "Look for crowded longs."
    S.close(racine, sid, now=NOW + 2)
    assert S.active(racine) is None
    S.start(racine, entry="idea", text="x", now=NOW + 3)


def test_a_mandate_names_one_to_three_instruments(tmp_path):
    with pytest.raises(perimeter.OutsidePerimeter, match="one to 3"):
        S.start(tmp_path / "a", entry="leads", text="x", now=NOW,
                mandate={"instruments": ["BTC", "ETH", "SOL", "DOGE"]})


def test_the_catalogue_names_what_is_not_integrated_with_its_venue():
    cat = perimeter.catalogue(["BTC"])
    oi = next(x for x in cat["not_integrated"] if x["series"] == "open interest history")
    assert "Binance publishes its own open-interest history, which describes Binance" in oi["where"]
    assert "Neither is integrated in this delivery" in oi["where"]
    assert set(cat["held"]) == {"candles_1h", "funding_1h", "candles_4h_archive", "funding_archive"}


def test_the_extracts_hold_the_mandate_only_and_the_ledger_records_them(tmp_path):
    racine, sid = _session(tmp_path)
    lu = S.extract(racine, sid, Marche, now=NOW)
    assert sorted(lu) == ["BTC", "ETH"]
    x1 = S.ledger(racine, sid)[0]
    assert x1["id"] == "X1" and x1["series"]["BTC"]["candles_1h"]["rows"] == 48
    assert S.extract(racine, sid, Marche, now=NOW + 5) == lu     # read once
    assert len(S.ledger(racine, sid)) == 1


def test_the_archive_extract_is_the_coins_rows_only(tmp_path, monkeypatch):
    lu = perimeter.extract(Marche, ["BTC"], NOW, archive=_archive(tmp_path))
    assert lu["BTC"]["candles_4h_archive"]["rows"] == [[1_700_000_000, "1", "2", "0.5", "1.5", "3"]]
    assert lu["BTC"]["funding_archive"]["rows"] == [[1_700_002_800, "0.0001"]]


PROG = ("import json\nrows = json.load(open('data/BTC/funding_1h.json'))\n"
        "print(json.dumps({'hours': len(rows), 'mean': sum(float(r) for _h, r in rows) / len(rows)}))\n")


def test_a_computation_runs_in_the_sandbox_on_the_mandates_data_and_is_recorded(tmp_path, local_sandbox):
    racine, sid = _session(tmp_path)
    S.extract(racine, sid, Marche, now=NOW)
    e = S.examine(racine, sid, question="How high is funding?", code=PROG,
                  series={"BTC": ["funding_1h"]}, now=NOW + 1, runner=local_sandbox)
    assert e["id"] == "E1" and e["ok"] and e["output"]["hours"] > 0
    assert e["inputs"] == {"data/BTC/funding_1h.json":
                           S.extracts(racine, sid)["BTC"]["funding_1h"]["sha256"]}
    assert S.ledger(racine, sid)[-1] == e


def test_an_instrument_outside_the_mandate_fails_for_absence_of_data(tmp_path, local_sandbox):
    racine, sid = _session(tmp_path)
    S.extract(racine, sid, Marche, now=NOW)
    with pytest.raises(perimeter.OutsidePerimeter, match="no data for SOL"):
        S.examine(racine, sid, question="?", code=PROG, series={"SOL": ["funding_1h"]},
                  now=NOW, runner=local_sandbox)
    #: EVEN A PROGRAM THAT TRIES TO READ IT: the file is not there.
    e = S.examine(racine, sid, question="?", code=PROG.replace("BTC", "SOL"),
                  series={"BTC": ["funding_1h"]}, now=NOW, runner=local_sandbox)
    assert not e["ok"] and "FileNotFoundError" in e["reason"]


def test_the_thirteenth_computation_and_the_spent_cpu_are_refused(tmp_path):
    racine, sid = _session(tmp_path)
    S.extract(racine, sid, Marche, now=NOW)
    rapide = lambda files: sandbox.Result(True, output={"x": 1}, cpu_s=0.5)
    for _ in range(12):
        S.examine(racine, sid, question="?", code="", series={"BTC": ["candles_1h"]},
                  now=NOW, runner=rapide)
    with pytest.raises(S.SessionRefused, match="budget exhausted · 12 computations"):
        S.examine(racine, sid, question="?", code="", series={"BTC": ["candles_1h"]},
                  now=NOW, runner=rapide)
    racine2, sid2 = _session(tmp_path / "b")
    S.extract(racine2, sid2, Marche, now=NOW)
    lourd = lambda files: sandbox.Result(False, reason="the run stopped: signal", cpu_s=30.2)
    for _ in range(6):
        S.examine(racine2, sid2, question="?", code="", series={"BTC": ["candles_1h"]},
                  now=NOW, runner=lourd)
    with pytest.raises(S.SessionRefused, match="budget exhausted · 180 s"):
        S.examine(racine2, sid2, question="?", code="", series={"BTC": ["candles_1h"]},
                  now=NOW, runner=lourd)


def _fiche(ledger_id):
    return {"title": "Crowded longs", "observation": "Funding stays high before pullbacks.",
            "figures": [{"value": "0.00001 mean", "ledger": ledger_id}],
            "mechanism": "Longs pay to hold.", "limits": "208 days only.",
            "invalidation": "No pullback after persistence.", "data": "Needed: OI; absent here."}


def test_a_sheet_whose_figures_cite_no_computation_is_refused(tmp_path, local_sandbox):
    racine, sid = _session(tmp_path)
    S.extract(racine, sid, Marche, now=NOW)
    S.examine(racine, sid, question="?", code=PROG, series={"BTC": ["funding_1h"]},
              now=NOW, runner=local_sandbox)
    with pytest.raises(S.SessionRefused, match="cites no computation of the ledger"):
        S.save_sheets(racine, sid, {"sheets": [_fiche("E1"), _fiche(None)]}, now=NOW)
    with pytest.raises(S.SessionRefused, match="two to four sheets"):
        S.save_sheets(racine, sid, {"sheets": [_fiche("E1")]}, now=NOW)
    assert S.save_sheets(racine, sid, {"sheets": [_fiche("E1"), _fiche("E1")]}, now=NOW)
    with pytest.raises(S.SessionRefused, match="cites the computations"):
        S.save_sheets(racine, sid, {"nothing_founded": True, "ledger": []}, now=NOW)
    assert S.save_sheets(racine, sid, {"nothing_founded": True, "ledger": ["E1"]},
                         now=NOW)["nothing_founded"]


def test_the_cost_is_counted_from_the_usage_fields_and_the_cap_holds(tmp_path):
    racine, sid = _session(tmp_path)
    u = types.SimpleNamespace(input_tokens=100_000, output_tokens=20_000,
                              cache_creation_input_tokens=50_000, cache_read_input_tokens=400_000)
    t = S.count_tokens(racine, sid, u)
    #: 0.1 M × 5 + 0.02 M × 25 + 0.05 M × 6.25 + 0.4 M × 0.5 = 1.5125 $
    assert t["cost_usd"] == "1.5125" and not S.over_cap(racine, sid)
    for _ in range(16):
        S.count_tokens(racine, sid, u)
    assert S.over_cap(racine, sid)


def test_the_transcript_survives_a_restart(tmp_path):
    racine, sid = _session(tmp_path)
    S.say(racine, sid, "assistant", "I read funding first.", now=NOW + 1)
    #: A NEW PROCESS reads the same files: nothing lived only in memory.
    import subprocess
    import sys
    code = ("import sys, json; from openinterests.specialists import session as S; "
            f"print(json.dumps([[l['role'] for l in S.transcript({str(racine)!r}, {sid!r})], "
            f"S.active({str(racine)!r})['sid']]))")
    from pathlib import Path
    src = str(Path(S.__file__).resolve().parents[2])
    lu = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                        check=True, env={"PYTHONPATH": src})
    assert json.loads(lu.stdout) == [["state", "admin", "assistant"], sid]
