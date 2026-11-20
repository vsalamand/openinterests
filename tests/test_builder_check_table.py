"""THE BUILDER'S CHECK FILTERS A TABLE THE HOURLY PASS KEPT (Vincent, 2026-11-18: « on n'est pas obligé d'utiliser les
données les plus fraîches pour un check » — « il faut transformer ça en sorte de filtre d'un jeu de données existant, pas
en process de calcul »): the facts pass writes each market's row of Markets' facts at its instant, and its Trigger at
each unit's close then, into one table; the Check applies the volume floor and the Conditions to its rows and reads the
Trigger from it — the same answer as when it read the captures and the candles again, never a torn table, the table
read once between two passes."""
from __future__ import annotations

import json
import types
from decimal import Decimal as D

import pytest

from openinterests.research import ideas
from openinterests.research.strategies import evaluate as ev
from tests.test_ideas_judge import C, PREVIEW, _preview_root

H = 3_600_000
AT = C + 20 * 60_000


def _fields(**k):
    return dict(PREVIEW, **k)


#: THE DRAFTS COMPARED: Long and Short, 4H and Daily (no Daily candle kept: its Trigger no data), 20 and 55 candles, a
#: price against a level (not in the rows: no data), a Condition switched off
DRAFTS = (
    PREVIEW,
    _fields(direction="short"),
    _fields(unit="Daily"),
    _fields(n="55"),
    _fields(context=[{"level": "EMA 20 · 1D", "op": "above", "value": "0"}]),
    _fields(context=[{"reading": "Spot bid", "window": "24h", "on": False}]),
    _fields(setup=[{"metric": "price_change", "window": "24h", "op": "below", "value": "0"}]),
)


def _rows(root):
    from openinterests.market import capture
    from openinterests.research.momentum_breakout import columns
    return ideas.Rows(latest=lambda t: capture.latest(root, now_ms=t),
                      bases_at=lambda t: {w: capture.ctx_at(root, t - ms) for w, ms in columns.WINDOW_MS.items()})


def _pass(root, coins="XYZ", *, write=True):
    """The facts pass's hook, market after market at each one's instant, on the readings the pass gives it."""
    from openinterests.market import daily_cache, markets_facts as mf
    kept = mf.load(root)
    table = ideas.Table(root, list(coins), rows=_rows(root))
    for coin in coins:
        t = kept["at"][coin]
        four = (mf._load(root, coin, "4h") or {}).get("rows") or "4h candles not read"
        daily = (daily_cache._load(root, coin) or {}).get("rows") or "Daily candles not read"
        r = ev.Reading(coin=coin, signal_candle_ms=t // (4 * H) * (4 * H) - 4 * H, at_ms=t, daily=daily,
                       four_hours=four, candles={"1h": []}, closed_at_ms=t // H * H)
        table(coin, r, (kept.get("markets") or {}).get(coin) or {}, t)
    if write:
        table.write()
    return table


def _no_recomputation(monkeypatch):
    """Nothing but the table: a capture or a kept candle read now fails the Check."""
    from openinterests.market import capture, daily_cache, markets_facts as mf

    def refused(*a, **k):
        raise AssertionError("the Check read the captures or the candles again")
    for mod, name in ((capture, "latest"), (capture, "ctx_at"), (mf, "_load"), (daily_cache, "_load")):
        monkeypatch.setattr(mod, name, refused)


@pytest.fixture(autouse=True)
def _forget():
    ideas._TABLES.clear()
    yield
    ideas._TABLES.clear()


def test_the_check_on_the_pass_s_table_says_what_it_said_on_the_kept_data_for_every_draft(tmp_path, monkeypatch):
    _preview_root(tmp_path, monkeypatch, AT)
    before = {i: ideas.diagnose(tmp_path, d, now_ms=AT) for i, d in enumerate(DRAFTS)}
    assert before[0]["conditions"] == {"hold": 2, "no": 1, "no_data": 0}                  # the fixture's own answer
    assert before[0]["trigger"] == {"hold": 1, "no": 0, "no_data": 1}
    assert before[1]["trigger"] == {"hold": 0, "no": 1, "no_data": 1}                     # Short: X closed above
    assert before[2]["trigger"] == {"hold": 0, "no": 0, "no_data": 2}                     # Daily: no candle kept
    assert before[4]["conditions"] == {"hold": 0, "no": 1, "no_data": 2}                  # no level in the rows
    _pass(tmp_path)
    _no_recomputation(monkeypatch)
    for i, d in enumerate(DRAFTS):
        assert ideas.diagnose(tmp_path, d, now_ms=AT) == before[i], DRAFTS[i]


def test_two_checks_between_passes_read_the_table_once_and_a_new_pass_is_seen(tmp_path, monkeypatch):
    from openinterests.market import markets_facts as mf
    _preview_root(tmp_path, monkeypatch, AT)
    _pass(tmp_path)
    parsed = []
    real = ideas._parsed
    monkeypatch.setattr(ideas, "_parsed", lambda data: parsed.append(1) or real(data))
    first = ideas.diagnose(tmp_path, PREVIEW, now_ms=AT)
    assert ideas.diagnose(tmp_path, PREVIEW, now_ms=AT) == first and len(parsed) == 1
    #: THE NEXT PASS: X's spot buying turned to selling — its Conditions no longer hold
    doc = json.loads((tmp_path / mf.FILE).read_text())
    doc["markets"]["X"]["spot_cvd_pct"]["24h"] = "-3.9"
    (tmp_path / mf.FILE).write_text(json.dumps(doc))
    _pass(tmp_path)
    after = ideas.diagnose(tmp_path, PREVIEW, now_ms=AT)
    assert after["conditions"] == {"hold": 1, "no": 2, "no_data": 0} and len(parsed) == 2
    assert ideas.diagnose(tmp_path, PREVIEW, now_ms=AT) == after and len(parsed) == 2


def test_a_torn_table_is_never_served_and_a_write_that_fails_leaves_the_former_one(tmp_path, monkeypatch):
    import os
    _preview_root(tmp_path, monkeypatch, AT)
    expected = ideas.diagnose(tmp_path, PREVIEW, now_ms=AT)
    _pass(tmp_path)
    path = tmp_path / ideas.TABLE
    whole = path.read_bytes()
    path.write_bytes(whole[: len(whole) // 2])                       # cut: never served, the kept data read instead
    assert ideas.diagnose(tmp_path, PREVIEW, now_ms=AT) == expected
    assert not ideas._TABLES                                         # and never kept
    path.write_bytes(whole)
    assert ideas.diagnose(tmp_path, PREVIEW, now_ms=AT) == expected
    #: A WRITE REFUSED MIDWAY: the former table stays whole, nothing left half-written under its name
    table = _pass(tmp_path, write=False)
    table.lines.pop("X")
    monkeypatch.setattr(os, "replace", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        table.write()
    assert path.read_bytes() == whole


def test_facts_older_than_markets_freshness_are_no_data_in_the_table_too(tmp_path, monkeypatch):
    from openinterests.market import markets_facts as mf
    _preview_root(tmp_path, monkeypatch, AT)
    doc = json.loads((tmp_path / mf.FILE).read_text())
    doc["at"]["Z"] = C - 10 * 60_000                                 # read before the 12:00 close
    doc["at"]["Y"] = C - 48 * H                                      # two days old
    (tmp_path / mf.FILE).write_text(json.dumps(doc))
    expected = ideas.diagnose(tmp_path, PREVIEW, now_ms=AT)
    _pass(tmp_path)
    _no_recomputation(monkeypatch)
    out = ideas.diagnose(tmp_path, PREVIEW, now_ms=AT)
    assert out == expected
    assert out["conditions"]["no_data"] == 1 and dict((m["coin"], m["trigger"]) for m in out["list"])["Z"] == "no_data"


def test_the_table_keeps_the_universe_s_markets_and_their_last_line(tmp_path, monkeypatch):
    _preview_root(tmp_path, monkeypatch, AT)
    _pass(tmp_path)
    table = ideas.Table(tmp_path, ["X", "Y"], rows=_rows(tmp_path))  # Z left the universe
    assert sorted(table.lines) == ["X", "Y"] and sorted(table.at) == ["X", "Y"]
    r = ev.Reading(coin="Y", signal_candle_ms=0, at_ms=AT + H, closed_at_ms=AT + H)
    table("Y", r, {}, AT + H)                                        # valued, no fact: no line, its instant kept
    assert "Y" not in table.lines and table.at["Y"] == AT + H
    #: A LINE THAT FAILS: the market's former line and instant, together — never the former row at the new instant
    former = (table.lines["X"], table.at["X"])
    monkeypatch.setattr(ideas, "_line", lambda *a: (_ for _ in ()).throw(ArithmeticError("a candle unread")))
    with pytest.raises(ArithmeticError):
        table("X", ev.Reading(coin="X", signal_candle_ms=0, at_ms=AT + H, closed_at_ms=AT + H), {"x": 1}, AT + H)
    assert (table.lines["X"], table.at["X"]) == former


def test_a_market_s_row_reads_back_exactly_as_markets_built_it():
    from openinterests.research.momentum_breakout import columns
    from tests.test_markets_views import BASES, CAP, FACTS
    rows = columns.facts(CAP, BASES, FACTS, now_ms=CAP["t_ms"])
    for coin, row in rows.items():
        assert ideas._dec(json.loads(json.dumps(ideas._enc(row)))) == row, coin


def test_every_condition_the_builder_offers_is_judged_on_the_row_alone():
    from openinterests.research.strategies import starting
    d = starting.simple_rules(_fields(context=[{"reading": "Spot bid", "window": "24h"},
                                               {"level": "VWAP 7D", "op": "below", "value": "2"}]))
    conds = [c for c in d["selection"]["criteria"] if c.get("role") != "setup"]
    assert {c["element"] for c in conds} == {"m.reading", "m.level", "m.data"} <= ideas.ROW_ELEMENTS


def _script():
    from tests.test_ideas_book_writes import _script as script
    return script()


def test_the_facts_pass_writes_the_table_without_an_active_strategy_and_when_it_fails(tmp_path, monkeypatch):
    """No strategy switched on: the Builder still checks drafts — the table is the pass's, not the ideas'."""
    script = _script()
    monkeypatch.setattr(ideas, "active", lambda root: [])            # every strategy switched off

    def run(root, coins, *, on_valued, **_k):
        r = ev.Reading(coin="X", signal_candle_ms=0, at_ms=AT, closed_at_ms=AT // H * H)
        on_valued("X", r, {}, AT)
        raise RuntimeError("the pass broke")
    mf = types.SimpleNamespace(yielding=lambda f, **k: f, engine_reading=lambda *a, **k: False, run=run,
                               asked=lambda cols: {})
    cd = types.SimpleNamespace(pacer_for=lambda *a, **k: types.SimpleNamespace(total=0), PASS_SHARE=300)
    capture = types.SimpleNamespace(latest=lambda root, now_ms: {"ctx": {"X": []}})
    daily = types.SimpleNamespace(reader=lambda root, read: read)
    with pytest.raises(RuntimeError):
        script._pass(tmp_path, cd, capture, mf, daily)
    got = json.loads((tmp_path / ideas.TABLE).read_text())
    assert got["at"] == {"X": AT} and got["lines"] == {}
