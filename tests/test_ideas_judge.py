"""TRADE IDEAS, LOT B (`docs/machine/IDEAS-MANDATE.md` §4.3, §6.3, §7): the judge of the ideas — born at the close
where Context, Setup and trigger pass, their plan the composer's arithmetic, their values kept, their ends — run by the
hourly facts pass, outside the order path; the starting strategies switched on once; never a proposal."""
from __future__ import annotations

import copy
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research import ideas
from openinterests.research.momentum_breakout import campaign
from openinterests.research.strategies import composer, document as doc, engine, evaluate as ev
from openinterests.research.strategies import markets_facts as mf, starting, store

H, H4 = 3_600_000, 4 * 3_600_000
C = 1_762_948_800_000                                  # a 4h close, 12:00 UTC
NOW = "2026-11-12T12:00:00.000Z"


def _k(t, o, h, l, c):
    return {"t": t, "o": str(o), "h": str(h), "l": str(l), "c": str(c), "v": "1000"}


def _four(last=(100, 103.5, 99.8, 103.2), close=C):
    """59 flat 4h candles, then the candle closing at `close`: a close of 103.2 above the 20-candle high of 101."""
    return [_k(close - (60 - i) * H4, 100, 101, 99, 100) for i in range(59)] + [_k(close - H4, *last)]


def _ones(*rows, start=C):
    return [_k(start + i * H, *x) for i, x in enumerate(rows)]


def _reading(four=None, ones=None, at=C + 20 * 60_000, coin="X"):
    return ev.Reading(coin=coin, signal_candle_ms=at // H4 * H4 - H4, at_ms=at, four_hours=four or _four(),
                      candles={"1h": ones if ones is not None else []}, closed_at_ms=at // H * H,
                      ctx={"day_notional": "9000000", "mark": "103", "funding": "0", "oi_now": "1"})


def _spot_bid(**k):
    """A row of Markets' facts where Spot bid holds over 24h and the price rose: Spot bid · Breakout's Context and Setup."""
    row = {"volume": D("9000000"), "spot_cvd_pct": {"24h": D("3.9")}, "cvd_perps": {"24h": D("-8800000")},
           "volume_spot": {"24h": D("27100000")}, "price_change": {"24h": D("2.1")}}
    row.update(k)
    return row


def _doc(i=0, version=1):
    ident, name, rules = starting.STARTING[i]
    return dict(copy.deepcopy(rules), schema=doc.SCHEMA, id=ident, name=name, version=version, from_version=None,
                created_at=NOW, rules_text="")


def test_an_idea_s_plan_is_the_composer_s_for_the_same_signal():
    v2 = _doc(0)
    v2["result"]["composition"] = {k: v for k, v in v2["result"]["composition"].items() if k != "form"}
    v2["selection"]["criteria"] = [c for c in v2["selection"]["criteria"] if c["role"] == "setup"]
    v2["risk"] = {"capital_base": "reference", "risk_per_plan": "0.01", "stop_max": "0.5", "r_at_limit": None,
                  "validity_hours": 24, "exposure": {"per_instrument": "1", "book": "1", "mode": "alert"}}
    assert doc.validate(v2) == []
    r = _reading()
    want = composer.plan(v2, r, sz=2, capital_usd=D(1000), daily_full=[])
    idea, why = ideas.judge(_doc(0), r, _spot_bid(), sz=2)
    assert why == ""
    assert idea["plan"] == {"entry": want["worst_entry"], "stop": want["initial_stop"], "target": want["target"]["price"],
                            "r": "2", "target_kind": "2 R"} == {"entry": "104.23", "stop": "99.790", "target": "113.11",
                                                                 "r": "2", "target_kind": "2 R"}
    assert idea["valid_until_ms"] == want["valid_until_ms"] == C + 6 * H4


@pytest.mark.parametrize("stop,target", [
    ({"kind": "extreme_n", "n": "10"}, {"kind": "r_multiple", "r": "3"}),
    ({"kind": "share", "share": "0.04"}, {"kind": "r_multiple", "r": "1.5"}),
    ({"kind": "level", "level": "prev_low", "period": "4H"}, {"kind": "r_multiple", "r": "2"}),
    ({"kind": "signal_extreme"}, {"kind": "level", "level": "prev_high", "period": "4H"}),
])
def test_every_stop_and_target_of_the_plan_is_the_composer_s(stop, target):
    """§6.4 (Vincent's GO: « l'aperçu doit utiliser les mêmes règles de calcul que les idées réellement produites »): the
    stop beyond N candles or a share away, the Target in R or at a key level — the idea's plan is the composer's own, for
    the same signal, the preview reading the same `judge`."""
    simple, v2 = _doc(0), _doc(0)
    for d in (simple, v2):
        d["result"]["composition"].update(stop=stop, target=target)
    assert doc.validate(simple) == []
    v2["result"]["composition"] = {k: v for k, v in v2["result"]["composition"].items() if k != "form"}
    v2["selection"]["criteria"] = [c for c in v2["selection"]["criteria"] if c["role"] == "setup"]
    v2["risk"] = {"capital_base": "reference", "risk_per_plan": "0.01", "stop_max": "0.5", "r_at_limit": None,
                  "validity_hours": 24, "exposure": {"per_instrument": "1", "book": "1", "mode": "alert"}}
    r = _reading(four=[{k: (D(v) if k in "ohlcv" else v) for k, v in x.items()} for x in _four()])   # as kept: Decimals
    want = composer.plan(v2, r, sz=2, capital_usd=D(1000), daily_full=[])
    idea, why = ideas.judge(simple, r, _spot_bid(), sz=2)
    if isinstance(want, str):                           # a level the plan cannot use: refused alike, for its reason
        assert idea is None and why.split(" is not")[0] == want.split(" is not")[0], (want, why)   # « the Target 101 »
        return
    assert why == "", why
    assert (idea["plan"]["entry"], idea["plan"]["stop"], idea["plan"]["target"]) == (
        want["worst_entry"], want["initial_stop"], want["target"]["price"])


def test_an_idea_keeps_its_trigger_and_the_values_it_judged():
    idea, _ = ideas.judge(_doc(0), _reading(), _spot_bid(), sz=2)
    assert idea["id"] == f"spot-bid-breakout-X-{C}" and idea["close_ms"] == C and idea["direction"] == "long"
    assert idea["trigger"]["level"] == "101" and idea["trigger"]["close"] == "103.2"
    assert [(v["role"], v["value"]) for v in idea["values"]] == [("context", "Spot bid"), ("precondition", "2.1"),
                                                                  ("setup", idea["values"][2]["value"])]
    assert idea["name"] == "Spot bid · Breakout" and idea["sha256"] == doc.fingerprint(_doc(0))
    assert idea["values"][0]["measures"] == [{"metric": "spot_cvd_pct", "window": "24h", "value": "3.9"},
                                             {"metric": "cvd_perps", "window": "24h", "value": "-8800000"},
                                             {"metric": "volume_spot", "window": "24h", "value": "27100000"}]


@pytest.mark.parametrize("row,four,starts", [
    (_spot_bid(cvd_perps={"24h": D("1000")}), None, "m.reading"),                 # Context fails: a final « no »
    (_spot_bid(price_change={"24h": D("-0.1")}), None, "m.data"),                 # Setup fails
    (_spot_bid(), _four(last=(100, 100.9, 99.8, 100.8)), "m.breakout_high"),      # no close above the 20-candle high
    (_spot_bid(volume=D("4999999")), None, "under its volume floor"),
])
def test_no_idea_when_a_part_fails(row, four, starts):
    idea, why = ideas.judge(_doc(0), _reading(four=four), row, sz=2)
    assert idea is None and why.startswith(starts), why


@pytest.mark.parametrize("row,sz", [
    ({k: v for k, v in _spot_bid().items() if k != "cvd_perps"}, 2),             # a measure not read
    (_spot_bid(), None),                                                           # the price grid not read
])
def test_unread_is_undecided_never_a_pass(row, sz):
    idea, why = ideas.judge(_doc(0), _reading(), row, sz=sz)
    assert idea is None and why.startswith(ideas.UNDECIDED), why


def test_a_close_is_judged_once_a_no_is_final_and_unread_is_judged_again():
    book = {"ideas": {}, "judged": {}}
    no = _spot_bid(price_change={"24h": D("-1")})
    out = ideas.update(book, [_doc(0)], _reading(), no, sz=2, now_ms=C + H)
    assert out["born"] == [] and book["judged"] == {"spot-bid-breakout|X": C}
    assert ideas.update(book, [_doc(0)], _reading(), _spot_bid(), sz=2, now_ms=C + 2 * H)["born"] == []
    book = {"ideas": {}, "judged": {}}
    assert ideas.update(book, [_doc(0)], _reading(), _spot_bid(), sz=None, now_ms=C + H)["born"] == []
    assert book["judged"] == {}
    assert ideas.update(book, [_doc(0)], _reading(), _spot_bid(), sz=2, now_ms=C + 2 * H)["born"] == [f"spot-bid-breakout-X-{C}"]


def test_one_live_idea_per_strategy_and_market():
    book = {"ideas": {}, "judged": {}}
    ideas.update(book, [_doc(0)], _reading(), _spot_bid(), sz=2, now_ms=C + H)
    later = C + H4
    out = ideas.update(book, [_doc(0)], _reading(four=_four(last=(103, 106, 102.9, 105.9), close=later),
                                                  at=later + 20 * 60_000), _spot_bid(), sz=2, now_ms=later + H)
    assert out["born"] == [] and len(ideas.live(book)) == 1


def _born(book=None):
    book = book or {"ideas": {}, "judged": {}}
    ideas.update(book, [_doc(0)], _reading(), _spot_bid(), sz=2, now_ms=C + 20 * 60_000)
    return book


@pytest.mark.parametrize("ones,reason", [
    ([(103, 104, 99.79, 100)], ideas.STOP),                  # the stop touched
    ([(103, 113.11, 102, 112)], ideas.TARGET),               # the Target touched
    ([(103, 114, 99, 100)], ideas.STOP),                     # both in one candle: the stop, cautiously
])
def test_an_idea_ends_at_its_stop_or_its_target(ones, reason):
    book = _born()
    at = C + 2 * H + 20 * 60_000
    out = ideas.update(book, [_doc(0)], _reading(ones=_ones(*ones), at=at), _spot_bid(), sz=2, now_ms=at)
    idea = book["ideas"][f"spot-bid-breakout-X-{C}"]
    assert out["ended"] == [idea["id"]] and idea["end"] == {"reason": reason, "at_ms": C + H}
    assert ideas.live(book) == []


def test_a_candle_before_the_close_or_still_open_never_ends_an_idea():
    book = _born()
    ones = _ones((103, 104, 50, 100), start=C - H) + _ones((103, 104, 50, 100), start=C + H)
    at = C + H + 20 * 60_000                                 # the 1h of 13:00 still open
    ideas.update(book, [_doc(0)], _reading(ones=ones, at=at), _spot_bid(), sz=2, now_ms=at)
    assert len(ideas.live(book)) == 1


def test_an_idea_ends_at_its_validity_and_when_its_strategy_is_switched_off():
    book = _born()
    end = C + 6 * H4
    ideas.update(book, [_doc(0)], _reading(at=end + 60_000), _spot_bid(), sz=2, now_ms=end + 60_000)
    assert next(iter(book["ideas"].values()))["end"]["reason"] == ideas.EXPIRED
    book = _born()
    ideas.update(book, [], _reading(at=C + H), _spot_bid(), sz=2, now_ms=C + H)
    assert next(iter(book["ideas"].values()))["end"]["reason"] == ideas.OFF


def test_a_new_version_keeps_the_born_idea_until_its_end():
    book = _born()
    ideas.update(book, [_doc(0, version=2)], _reading(at=C + H), _spot_bid(), sz=2, now_ms=C + H)
    assert len(ideas.live(book)) == 1 and ideas.live(book)[0]["version"] == 1


def test_the_book_is_written_whole_and_drops_old_ended_ideas(tmp_path):
    book = _born()
    ideas.save(tmp_path, book, now_ms=C)
    assert ideas.load(tmp_path) == book
    book["ideas"][f"spot-bid-breakout-X-{C}"]["end"] = {"reason": ideas.STOP, "at_ms": C}
    ideas.save(tmp_path, book, now_ms=C + ideas.KEEP_ENDED_MS + 1)
    assert ideas.load(tmp_path)["ideas"] == {}
    assert ideas.load(tmp_path / "none") == {"ideas": {}, "judged": {}, "how": {}}


def test_the_starting_strategies_are_switched_on_once_and_stay_off_once_switched_off(tmp_path):
    assert ideas.install(tmp_path, now_iso=NOW) == [i for i, _, _ in starting.STARTING]
    assert [d["id"] for d in ideas.active(tmp_path)] == sorted(i for i, _, _ in starting.STARTING)
    store.unobserve(tmp_path, "spot-bid-breakout", now=NOW)
    assert ideas.install(tmp_path, now_iso=NOW) == []
    assert "spot-bid-breakout" not in {d["id"] for d in ideas.active(tmp_path)}


def test_a_simple_strategy_never_reaches_the_engine_nor_its_proposals(tmp_path):
    ideas.install(tmp_path, now_iso=NOW)
    assert engine.observed_documents(tmp_path) == [] and engine.active_documents(tmp_path) == []
    store.unobserve(tmp_path, "spot-bid-breakout", now=NOW)
    with pytest.raises(store.StoreRefusal, match="never proposals"):
        store.activate(tmp_path, "spot-bid-breakout", now=NOW)


def test_no_module_of_the_order_path_imports_the_ideas_or_names_their_folder():
    """THE GUARD, as the observed records' (tests/test_strategies_observed_engine.py): the order path's whole import
    closure — what the Testnet GO's digest covers — neither imports the ideas' module nor names their folder."""
    import ast
    package = Path(campaign.__file__).resolve().parents[2]
    closure = campaign.order_path_closure()
    assert "research/strategies/engine.py" in closure and "research/ideas.py" not in closure
    naming = []
    for m in closure:
        for node in ast.walk(ast.parse((package / m).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and ideas.DIR in node.value.split("/"):
                naming.append(m)
            if isinstance(node, ast.ImportFrom) and (node.module and "ideas" in node.module.split(".")
                                                     or any(a.name == "ideas" for a in node.names)):
                naming.append(m)
    assert naming == []


def test_the_facts_pass_tells_the_judge_of_each_market_valued(tmp_path):
    seen = []

    def read(coin, iv, start, end, **_k):
        return []

    mf.run(tmp_path, ["X", "Y"], now_ms=C + 20 * 60_000, read=read, daily_read=read,
           spot_rows=lambda *a, **k: [], perps_rows=lambda *a, **k: {},
           on_valued=lambda coin, r, got, t: seen.append((coin, r.coin, t)))
    assert sorted(seen) == [("X", "X", C + 20 * 60_000), ("Y", "Y", C + 20 * 60_000)]


def test_the_judge_builds_the_market_s_row_as_markets_does():
    cap = {"t_ms": C + 19 * 60_000, "ctx": {"X": [10, 103, 0, "0.0001", 9_000_000]}, "prev_day": {}, "categories": {}}
    j = ideas.Judge(Path("/nonexistent"), [], sizes={}, latest=lambda t: cap,
                    bases_at=lambda t: {"24h": {"X": [8, 100, 0, "0", 1]}}, now_ms=C + 20 * 60_000)
    row = j.row("X", {"price_change": {"24h": "2.1"}}, C + 20 * 60_000)
    assert row["oi_change"]["24h"] == D(25) and row["price_change"]["24h"] == D("2.1") and row["volume"] == D(9_000_000)


def test_the_former_builder_never_opens_a_simple_strategy_and_its_pages_stay(tmp_path, monkeypatch):
    """A simple strategy opens in the Builder of its four parts (lot F) — never the former one, which refuses it with
    its reason; every page of before is unchanged but the Playbook and Notifications, which now list it."""
    from openinterests.research.momentum_breakout import ui
    from openinterests.research.strategies import editor, notifications_page, pages
    monkeypatch.setenv("OI_NETWORK", "testnet")
    empty, full = tmp_path / "empty", tmp_path / "full"
    empty.mkdir(), full.mkdir()
    before = pages.render(empty)
    ideas.install(full, now_iso=NOW)
    after = pages.render(full)
    listed = {ui.file_of(notifications_page.HREF), "portfolio/playbook/index.html"}
    assert {k: v for k, v in after.items() if k in before and k not in listed} == \
        {k: v for k, v in before.items() if k not in listed}
    e = editor.Editor(full)
    assert e.catalogue() == {"strategies": []}
    with pytest.raises(editor.Refused, match="four parts"):
        e.draft("spot-bid-breakout")


def test_a_close_is_never_judged_on_the_facts_of_hours_later():
    """Independent review of UX-I2: the pass that covers the close — a close found hours later is not judged."""
    book = {"ideas": {}, "judged": {}}
    late = C + 3 * H + 20 * 60_000
    out = ideas.update(book, [_doc(0)], _reading(at=late), _spot_bid(), sz=2, now_ms=late)
    assert out["born"] == [] and "past the pass" in out["why"]["spot-bid-breakout"]
    assert book["judged"] == {"spot-bid-breakout|X": C}                 # a final « no »: the book written once
    book = {"ideas": {}, "judged": {}}
    assert ideas.update(book, [_doc(0)], _reading(at=C + 74 * 60_000), _spot_bid(), sz=2, now_ms=C + H)["born"]
    assert not ideas.update({"ideas": {}, "judged": {}}, [_doc(0)], _reading(at=C + 76 * 60_000), _spot_bid(), sz=2,
                            now_ms=C + 2 * H)["born"]


def test_an_idea_already_judged_too_late_ends_its_late_values_never_shown():
    """GPT review of UX-I2: an idea born before the covering rule, judged 200 minutes after its close, ends at the
    market's next pass — reason « late » —, never kept with its late values as the values at its trigger."""
    book = _born()
    idea = next(iter(book["ideas"].values()))
    idea["judged_at_ms"] = C + 200 * 60_000
    out = ideas.update(book, [_doc(0)], _reading(at=C + 4 * H), _spot_bid(), sz=2, now_ms=C + 4 * H)
    assert out["ended"] == [idea["id"]] and idea["end"]["reason"] == ideas.LATE and ideas.live(book) == []


def test_the_builder_s_preview_judges_as_the_hourly_pass_on_what_it_kept_and_writes_nothing(tmp_path, monkeypatch):
    """Decision A (GPT review of UX-I2): the Builder's preview — the ideas these rules would give at their last close,
    on the facts and candles the hourly pass kept; no network, nothing saved, nothing switched on."""
    import json
    from openinterests.research.momentum_breakout import capture
    t = C + 20 * 60_000
    (tmp_path / mf.FILE).write_text(json.dumps({"markets": {"X": {"price_change": {"24h": "2.1"}, "spot_cvd_pct": {"24h": "3.9"},
                                                                  "cvd_perps": {"24h": "-8800000"}, "volume_spot": {"24h": "27100000"}},
                                                            "Y": {"price_change": {"24h": "-1"}}}, "at": {"X": t, "Y": t}}))
    mf._save(tmp_path, "X", "4h", [{k: (D(v) if k in "ohlcv" else v) for k, v in r.items()} for r in _four()], C)
    cap = {"t_ms": t - 60_000, "ctx": {"X": [10, 103, 0, "0", 9_000_000], "Y": [10, 50, 0, "0", 9_000_000]},
           "prev_day": {}, "categories": {}}
    monkeypatch.setattr(capture, "latest", lambda root, now_ms: cap)
    monkeypatch.setattr(capture, "ctx_at", lambda root, ms: {})
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    out = ideas.preview(tmp_path, {"direction": "long", "unit": "4h", "context": [{"reading": "Spot bid", "window": "24h"}],
                                   "setup": [{"metric": "price_change", "window": "24h", "op": "above", "value": "0"}],
                                   "n": "20", "entry_pct": "1", "r": "2", "candles": "6"}, now_ms=t)
    assert [(i["coin"], i["direction"], i["level"], i["close_ms"]) for i in out["ideas"]] == [("X", "long", "101", C)]
    assert out["markets"] == 2 and sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before
    assert "say" in ideas.preview(tmp_path, {"direction": "long", "unit": "4h", "context": []}, now_ms=t)


def test_an_idea_judged_too_late_is_never_shown_from_the_first_render_before_any_pass(tmp_path):
    """GPT review of UX-I2 (2): deployed before the next pass, an idea judged 200 minutes after its close is already out
    of every surface — `live` (Markets, the asset page, the desk, the recap) never has it; no pass needed."""
    book = _born()
    idea = next(iter(book["ideas"].values()))
    idea["judged_at_ms"] = C + 200 * 60_000
    assert ideas.live(book) == []
    idea["judged_at_ms"] = C + 20 * 60_000
    assert [i["id"] for i in ideas.live(book)] == [idea["id"]]


def _preview_root(tmp_path, monkeypatch, at):
    import json
    from openinterests.research.momentum_breakout import capture
    (tmp_path / mf.FILE).write_text(json.dumps({"markets": {
        "X": {"price_change": {"24h": "2.1"}, "spot_cvd_pct": {"24h": "3.9"}, "cvd_perps": {"24h": "-8800000"},
              "volume_spot": {"24h": "27100000"}},
        "Y": {"price_change": {"24h": "-1"}, "spot_cvd_pct": {"24h": "-2"}, "cvd_perps": {"24h": "100"},
              "volume_spot": {"24h": "10000000"}},
        "Z": {"price_change": {"24h": "2.1"}, "spot_cvd_pct": {"24h": "3.9"}, "cvd_perps": {"24h": "-8800000"},
              "volume_spot": {"24h": "27100000"}}}, "at": {"X": at, "Y": at, "Z": at}}))
    mf._save(tmp_path, "X", "4h", [{k: (D(v) if k in "ohlcv" else v) for k, v in r.items()} for r in _four()], C)
    cap = {"t_ms": at - 60_000, "ctx": {c: [10, 103, 0, "0", 9_000_000] for c in "XYZ"}, "prev_day": {}, "categories": {}}
    monkeypatch.setattr(capture, "latest", lambda root, now_ms: cap)
    monkeypatch.setattr(capture, "ctx_at", lambda root, ms: {})


PREVIEW = {"direction": "long", "unit": "4h", "context": [{"reading": "Spot bid", "window": "24h"}],
           "setup": [{"metric": "price_change", "window": "24h", "op": "above", "value": "0"}],
           "n": "20", "entry_pct": "1", "r": "2", "candles": "6"}


def test_the_preview_says_its_coverage_an_idea_no_signal_and_data_missing_apart(tmp_path, monkeypatch):
    """GPT review of UX-I2 (1): X triggers, Y has no signal, Z has no 4h candles kept — never counted as read alike."""
    _preview_root(tmp_path, monkeypatch, C + 20 * 60_000)
    out = ideas.preview(tmp_path, PREVIEW, now_ms=C + 20 * 60_000)
    assert [i["coin"] for i in out["ideas"]] == ["X"]
    assert (out["markets"], out["no_signal"], out["undecided"], out["late"]) == (3, 1, 1, 0)


def test_the_preview_never_shows_an_idea_the_real_pass_refuses_as_late(tmp_path, monkeypatch):
    """GPT review of UX-I2 (1): 200 minutes after the close, the real pass refuses the close as late — so does the
    preview, and it says so."""
    _preview_root(tmp_path, monkeypatch, C + 200 * 60_000)
    out = ideas.preview(tmp_path, PREVIEW, now_ms=C + 200 * 60_000)
    assert out["ideas"] == [] and (out["markets"], out["late"]) == (3, 3)
