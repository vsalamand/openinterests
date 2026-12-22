"""THE LIST FOLLOWS YOUR RECORD, PART A (epic agent-watchlist, story 8.2; AW-REQ-05 to AW-REQ-23, AW-REQ-32 to AW-REQ-51,
AW-REQ-55): the pass's pure decision on Vincent's real figures (108-agent-watchlist/S2-STATES.md, read 2026-12-22), its
one write, the keep and the undo through the star's route, the night that runs it last, and, the agent off, a night that
rehearses and moves nothing."""
from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal as D

import pytest

from openinterests.account import files as af
from openinterests.app import watchlist as wl, watchlist_pass as wp
from openinterests.coach import night
from openinterests.market import capture, kept_series
from openinterests.spotting import limits as lm, live as lv

NET = "testnet"
OP, OTHER = "0x" + "2e" * 20, "0x" + "8e" * 20
MIN, H, DAY = 60_000, 3_600_000, 86_400_000


def _ms(*args) -> int:
    return int(dt.datetime(*args, tzinfo=dt.timezone.utc).timestamp() * 1000)


V0, NIGHT = 1_797_331_089_000, _ms(2026, 12, 23, 0, 20)
STARS = ["xyz:MSTR", "xyz:SPCX", "xyz:GOLD", "BTC", "xyz:CRCL", "xyz:MINIMAX"]
FOUR = ["ENA", "PUMP", "AAVE", "xyz:SOXL"]
VOLUMES = {"ENA": 16_560_000, "BNB": 3_240_000, "PUMP": 9_150_000, "AAVE": 5_260_000, "xyz:SOXL": 152_340_000,
           "xyz:CL": 60_370_000, **{c: 50_000_000 for c in STARS}}


def _trades(coin, net, n=1, *, r=None, closed=_ms(2026, 12, 18, 9), opened=None) -> list:
    """`n` closed trades on `coin` summing to `net`; `r` the R of each (None: its stop not known), summed on the first."""
    rs = r if isinstance(r, list) else [r] + [None if r is None else "0.00"] * (n - 1)
    return [{"coin": coin, "opened_ms": (opened or closed - H), "closed_ms": closed, "net": net if i == 0 else "0.00",
             "r": rs[i], "stop": "stop not known" if rs[i] is None else "stop known"} for i in range(n)]


def _record() -> list:
    return [*_trades("ENA", "144.68", r="7.08"), *_trades("BNB", "47.23"),
            *_trades("PUMP", "20.43", 2, r="1.84", closed=_ms(2026, 12, 2, 20, 26)), *_trades("AAVE", "13.96", 2, r="1.91"),
            *_trades("xyz:SOXL", "7.53", r="1.07"), *_trades("xyz:CL", "5.39"), *_trades("xyz:MSTR", "-17.09", 4),
            *_trades("xyz:GOLD", "-3.00")]


def _pick(coin, criterion="results", at_ms=NIGHT - DAY) -> dict:
    return {"coin": coin, "criterion": criterion, "at_ms": at_ms, "reason": {"net_usd": "1.00", "trades": 1}}


def _x(*, trades=None, agent=(), stars=STARS, entries=(), medians=None, positions=(), live=(), judged=tuple(VOLUMES), now_ms=NIGHT,
       **over):
    """The pure decision's inputs: S2's scene unless said."""
    return {"kept": wl._given(list(stars), [_pick(c) for c in agent], V0), "entries": list(entries),
            "trades": _record() if trades is None else trades, "now_ms": now_ms, "positions": set(positions),
            "live": set(live), "judged": set(judged), "medians": {**{c: D(v) for c, v in VOLUMES.items()}, **(medians or {})}, **over}


def _named(got, change) -> list:
    return [c["coin"] for c in got["changes"] if c["change"] == change]


# -- the decision --------------------------------------------------------------------------------------------------------

def test_the_first_pass_on_his_record_adds_the_four_best_above_the_floor_and_removes_nothing():
    """AW-REQ-08, 09, 15, 17, 20, 21, 33: real figures."""
    got = wp.decide(_x())
    assert [(c["coin"], c["change"], c["criterion"], c["reason"]) for c in got["changes"]] == [
        ("ENA", "add", "results", {"net_usd": "144.68", "trades": 1, "r": "7.08", "r_trades": 1}),
        ("PUMP", "add", "results", {"net_usd": "20.43", "trades": 2, "r": "1.84", "r_trades": 2}),
        ("AAVE", "add", "results", {"net_usd": "13.96", "trades": 2, "r": "1.91", "r_trades": 2}),
        ("xyz:SOXL", "add", "results", {"net_usd": "7.53", "trades": 1, "r": "1.07", "r_trades": 1})]
    assert [(c["coin"], c["median_usd"], c["fate"]) for c in got["candidates"]] == [
        ("ENA", "16560000", "added"), ("BNB", "3240000", "under the floor"), ("PUMP", "9150000", "added"),
        ("AAVE", "5260000", "added"), ("xyz:SOXL", "152340000", "added"), ("xyz:CL", "60370000", "no free slot")]
    assert got["skipped"] == []


@pytest.mark.parametrize("median, added", [(D(4_900_000), ["ENA", "PUMP", "xyz:SOXL", "xyz:CL"]), (D(5_000_000), FOUR),
                                           (None, ["ENA", "PUMP", "xyz:SOXL", "xyz:CL"])])
def test_the_floor_tips_at_5m_and_an_unread_median_adds_nothing(median, added):
    """AW-REQ-21."""
    got = wp.decide(_x(medians={"AAVE": median}))
    assert _named(got, "add") == added
    assert got["skipped"] == ([] if median else [{"criterion": "liquidity", "coin": "AAVE",
                                                  "why": "fewer than 7 daily volumes kept"}])


def test_r_is_kept_only_past_half_of_the_stops_known_and_never_decides():
    """AW-REQ-20: R −9 on a market up in dollars, added all the same."""
    got = wp.decide(_x(trades=[*_trades("ENA", "10.00", 2, r=["1.00", None]), *_trades("PUMP", "5.00", r="-9.00")]))
    assert [c["reason"] for c in got["changes"]] == [{"net_usd": "10.00", "trades": 2},
                                                     {"net_usd": "5.00", "trades": 1, "r": "-9.00", "r_trades": 1}]


def test_a_negative_market_leaves_past_its_sample_only():
    """AW-REQ-18."""
    got = wp.decide(_x(trades=_trades("AAVE", "-22.40", 6), agent=["AAVE"]))
    assert got["changes"] == [{"coin": "AAVE", "change": "remove", "criterion": "results",
                               "reason": {"net_usd": "-22.40", "trades": 6}}]
    assert wp.decide(_x(trades=_trades("AAVE", "-22.40", 4), agent=["AAVE"]))["changes"] == []


def test_a_starred_market_never_leaves_whatever_its_record_and_its_volume():
    """AW-REQ-32, AW-REQ-33."""
    for n in (4, 6):
        got = wp.decide(_x(trades=_trades("xyz:MSTR", "-17.09", n), medians={"xyz:MSTR": D(1)}))
        assert got["changes"] == []
    assert not wl.may_remove("BTC", ["BTC", "ENA"], ["BTC"]) and wl.may_remove("ENA", ["BTC", "ENA"], ["BTC"])


def test_a_market_untraded_for_90_days_leaves():
    """AW-REQ-19: PUMP's last close, 2026-12-02 20:26 UTC."""
    pump = _trades("PUMP", "20.43", 2, closed=_ms(2026, 12, 2, 20, 26))
    at = lambda *day: wp.decide(_x(trades=pump, agent=["PUMP"], now_ms=_ms(*day, 0, 20)))["changes"]     # noqa: E731
    assert at(2027, 3, 2) == []
    assert at(2027, 3, 3) == [{"coin": "PUMP", "change": "remove", "criterion": "untraded",
                               "reason": {"last_closed_ms": _ms(2026, 12, 2, 20, 26)}}]


def test_a_thin_market_leaves_even_on_a_night_without_a_complete_record():
    """AW-REQ-22, and AW-REQ-14's partial record: nothing by results, the thin one removed."""
    thin = {"AAVE": D(4_900_000)}
    out = {"coin": "AAVE", "change": "remove", "criterion": "liquidity", "reason": {"median_usd": "4900000"}}
    assert wp.decide(_x(trades=_trades("AAVE", "3.00"), agent=["AAVE"], medians=thin))["changes"] == [out]
    x = _x(agent=["AAVE", "PUMP"], medians=thin)
    got = wp.decide({**x, "trades": None})
    assert got["changes"] == [out]
    assert got["skipped"] == [{"criterion": "results", "why": "this night's history is not complete"}]


def test_an_open_position_or_a_live_event_keeps_a_market_due_to_leave():
    """AW-REQ-10, AW-REQ-11."""
    due = {"trades": _trades("AAVE", "-22.40", 6), "agent": ["AAVE"]}
    for hold, why in (({"positions": ["AAVE"]}, "open position"), ({"live": ["AAVE"]}, "live event")):
        got = wp.decide(_x(**due, **hold))
        assert got["changes"] == [] and got["skipped"] == [{"criterion": "results", "coin": "AAVE", "why": why}]
    assert _named(wp.decide(_x(**due)), "remove") == ["AAVE"]


def test_positions_or_events_not_read_remove_nothing_and_still_add():
    """AW-REQ-10, AW-REQ-11: UNKNOWN is never FLAT."""
    trades = [*_trades("AAVE", "-22.40", 6), *_trades("ENA", "144.68")]
    for what, why in (("positions", "open positions not read"), ("live", "live events not known")):
        got = wp.decide({**_x(trades=trades, agent=["AAVE"]), what: None})
        assert _named(got, "add") == ["ENA"] and _named(got, "remove") == []
        assert got["skipped"] == [{"criterion": "removals", "why": why}]


@pytest.mark.parametrize("criterion, trades, medians", [
    ("results", _trades("AAVE", "-22.40", 6), {}), ("liquidity", _trades("AAVE", "3.00"), {"AAVE": D(1)}),
    ("untraded", _trades("AAVE", "3.00", closed=NIGHT - 91 * DAY), {})])
def test_a_market_spotting_did_not_judge_at_its_close_is_not_removed_and_the_skip_is_said(criterion, trades, medians):
    """AW-REQ-11: no live entry is no proof of no event. The same market, judged, leaves."""
    due = {"trades": trades, "agent": ["AAVE"], "medians": medians}
    got = wp.decide(_x(**due, judged=[c for c in VOLUMES if c != "AAVE"]))
    assert got["changes"] == [] and got["skipped"] == [
        {"criterion": criterion, "coin": "AAVE", "why": "not judged by spotting at its last close"}]
    assert _named(wp.decide(_x(**due)), "remove") == ["AAVE"]


@pytest.mark.parametrize("net, closed, added", [
    ("5.00", NIGHT - 90 * DAY + 1, ["ENA"]), ("5.00", NIGHT - 90 * DAY, []), ("-5.00", NIGHT - DAY, []),
    ("0.00", NIGHT - DAY, [])])
def test_a_market_off_the_list_is_added_only_above_zero_and_traded_within_90_days(net, closed, added):
    """AW-REQ-17: four slots free, liquid, never taken out."""
    got = wp.decide(_x(trades=_trades("ENA", net, closed=closed)))
    assert _named(got, "add") == added and [c["coin"] for c in got["candidates"]] == added


def test_an_agent_market_whose_median_is_unknown_is_not_removed_by_liquidity():
    """AW-REQ-21."""
    x = {"trades": _trades("AAVE", "3.00"), "agent": ["AAVE"]}
    got = wp.decide(_x(**x, medians={"AAVE": None}))
    assert got["changes"] == [] and got["skipped"] == [
        {"criterion": "liquidity", "coin": "AAVE", "why": "fewer than 7 daily volumes kept"}]
    assert _named(wp.decide(_x(**x, medians={"AAVE": D(4_999_999)})), "remove") == ["AAVE"]


def test_a_market_taken_out_is_held_30_days():
    """AW-REQ-12: SOXL's add undone on Dec 23."""
    undone = [{"by": "user", "change": "remove", "coin": "xyz:SOXL", "t_ms": _ms(2026, 12, 23, 8), "undoes": "x"}]
    x = {"trades": _trades("xyz:SOXL", "7.53"), "entries": undone}
    assert wp.decide(_x(**x, now_ms=_ms(2027, 1, 21, 0, 20)))["changes"] == []
    assert _named(wp.decide(_x(**x, now_ms=_ms(2027, 1, 23, 0, 20))), "add") == ["xyz:SOXL"]


def test_the_slots_and_the_list_s_100_bound_the_adds():
    """AW-REQ-08: a slot freed tonight is filled tonight; a list at 100 gets none."""
    got = wp.decide(_x(agent=["PUMP", "AAVE", "xyz:SOXL", "BNB"]))
    assert _named(got, "remove") == ["BNB"] and _named(got, "add") == ["ENA"]
    assert wp.decide(_x(stars=[f"C{i}" for i in range(wl.MAX)]))["changes"] == []


# -- the scene on disk ---------------------------------------------------------------------------------------------------

def _folder(root, address=OP):
    d = af.account_root(root, address, NET)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _captures(root, now_ms, volumes=VOLUMES, short=()):
    """Seven daily captures at the pass's hour; a market of `short` is absent from the oldest."""
    for k in range(6, -1, -1):
        capture.append(root, {"t_ms": now_ms - k * DAY - MIN, "ctx": {
            c: ["1", "1", "1", "0", str(v)] for c, v in volumes.items() if not (k == 6 and c in short)}})


@pytest.fixture
def scene(tmp_path):
    """The operator's six stars, no log, S2's volumes, spotting following him, its 00:00 close judged with no event."""
    root = tmp_path / "root"
    (_folder(root) / "profile.json").write_text(json.dumps(
        {"allocated_usd": "700", "watchlist": {"coins": STARS, "set_at_ms": V0}}))
    (tmp_path / "person.json").write_text(json.dumps({"person": "vincent", "accounts": [OP, OTHER]}))
    lm.note_followed(root, OP)
    _captures(root, NIGHT)
    _judged(root, NIGHT)
    return root


def _judged(root, now_ms, coins=None):
    """Spotting's last close before `now_ms`: every market judged, `coins` its live events."""
    lv.write(root, now_ms // H * H, coins or {}, judged=list(VOLUMES))


class Hyperliquid:
    """The positions' answers: `held` on every account; `fails` raised at the first ask, a refusal kept in `unread` as
    `night.paced` keeps it."""

    def __init__(self, held=(), fails=None):
        self.held, self.fails, self.asked, self.unread = held, fails, [], []

    def __call__(self, body):
        self.asked.append(body)
        assert body["type"] == "clearinghouseState"
        if self.fails:
            if isinstance(self.fails, night.Incomplete):
                self.unread.append(f"{body['type']} {body['user'][:10]}")
            raise self.fails
        return {"assetPositions": [{"position": {"coin": c, "szi": "-2", "positionValue": "10"}} for c in self.held
                                   if (c.split(":")[0] if ":" in c else "") == body["dex"]],
                "marginSummary": {"accountValue": "700"}}


def _night(root, now_ms=NIGHT, *, trades=None, status="complete", read=None, clock=None, fails=None,
           log=None):
    """One night, the insights pass doubled: `trades` a list (every account's) or `{address: list}`."""
    def insights(root_, net, address, **kw):
        if fails:
            raise fails
        mine = trades.get(address, []) if isinstance(trades, dict) else _record() if trades is None else trades
        (_folder(root_, address) / "history-insights.json").write_text(
            json.dumps({"last": {"status": status}, "trades": mine}))
    return night.run(root, NET, now_ms=now_ms, read=read or Hyperliquid(), person_path=root.parent / "person.json",
                     insights_run=insights, readers_of=lambda *a: (lambda c, at: [], lambda c: {}), log=log, clock=clock)


def _list(root, address=OP) -> dict:
    with af.account(address):
        return wl.load(root)


def _log(root, address=OP) -> list:
    with af.account(address):
        return wl.entries(root)


def _bytes(root, address=OP) -> dict:
    return {n: (_folder(root, address) / n).read_bytes() if (_folder(root, address) / n).exists() else None
            for n in ("profile.json", "watchlist/log.jsonl")}


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(wp, "ON", True)


# -- off ------------------------------------------------------------------------------------------------------------------

def test_with_the_agent_off_a_night_rehearses_for_the_followed_account_and_moves_nothing(scene):
    """AW-REQ-55, AW-REQ-51: the four adds with their medians and the wanted count in one file; profile and log byte for
    byte; no other account rehearsed."""
    (_folder(scene, OTHER) / "profile.json").write_text(json.dumps({"watchlist": {"coins": ["ETH"], "set_at_ms": V0}}))
    for c in ("BTC", "HYPE"):
        kept_series.want(scene, c, now_ms=NIGHT - H)
    kept_series.want(scene, "OLD", now_ms=NIGHT - 2 * DAY)
    before = {a: _bytes(scene, a) for a in (OP, OTHER)}
    got = _night(scene)
    assert wp.ON is False and night.failures(got) == []
    assert {a: _bytes(scene, a) for a in (OP, OTHER)} == before and _list(scene) == {"coins": STARS, "v": V0}
    doc = json.loads((_folder(scene) / "watchlist" / "rehearsal.json").read_text())
    assert [(c["change"], c["coin"]) for c in doc["changes"]] == [("add", c) for c in FOUR]
    assert {c["coin"]: c["median_usd"] for c in doc["candidates"]}["BNB"] == "3240000" and doc["skipped"] == []
    assert doc["at_ms"] == NIGHT and doc["list"] == STARS and doc["wanted"] == 2
    assert got["accounts"][OP]["watchlist"] == "rehearsed, 4 added, 0 removed"
    assert not (_folder(scene, OTHER) / "watchlist").exists() and "watchlist" not in got["accounts"][OTHER]


def test_the_wanted_count_unread_is_none_never_zero(tmp_path):
    assert wp.wanted(tmp_path, NIGHT) is None


def test_the_scope_is_no_account_off_and_the_operator_alone_on_even_with_spotting_on_every_account(scene, monkeypatch):
    """AW-REQ-55 (AD-12)."""
    lm.note_followed(scene, OP, every=True)
    assert lv.checked(scene, OTHER)
    assert not wp.kept_by_agent(scene, OP)
    monkeypatch.setattr(wp, "ON", True)
    assert wp.kept_by_agent(scene, OP.upper().replace("0X", "0x")) and not wp.kept_by_agent(scene, OTHER)
    assert not wp.kept_by_agent(scene, None)


# -- the pass, on ---------------------------------------------------------------------------------------------------------

def test_the_pass_writes_once_the_agent_s_markets_apart_and_logs_each_then_the_pass(scene, on, monkeypatch):
    """AW-REQ-01, 07, 14, 33, 36, AD-1."""
    from openinterests.account import profile
    writes, real = [], profile._atomic
    monkeypatch.setattr(profile, "_atomic", lambda *a: (writes.append(1), real(*a))[1])
    got = _night(scene)
    assert got["accounts"][OP]["watchlist"] == "4 added, 0 removed" and len(writes) == 1
    kept = _list(scene)
    assert kept["coins"] == STARS + FOUR and list(kept["agent"]) == FOUR and kept["v"] == NIGHT
    assert kept["agent"]["ENA"] == {"criterion": "results", "at_ms": NIGHT,
                                    "reason": {"net_usd": "144.68", "trades": 1, "r": "7.08", "r_trades": 1}}
    doc = json.loads((_folder(scene) / "profile.json").read_text())
    assert doc["allocated_usd"] == "700" and doc["watchlist"]["coins"] == STARS
    first, *adds, last = _log(scene)
    assert (first["change"], first["by"], first["since_ms"], first["coins"]) == ("kept", "user", V0, STARS)
    assert [(e["change"], e["by"], e["coin"], e["criterion"]) for e in adds] == [
        ("add", "agent", c, "results") for c in FOUR]
    assert adds[0]["reason"] == kept["agent"]["ENA"]["reason"] and adds[1]["coins"] == STARS + FOUR[:2]
    assert last == {"id": f"pass-{NIGHT}", "t_ms": NIGHT, "v": NIGHT, "change": "pass", "by": "agent",
                    "coins": STARS + FOUR, "skipped": []}


def test_a_second_night_the_same_day_runs_no_second_pass_and_a_missed_night_is_not_caught_up(scene, on):
    """AW-REQ-05, AW-REQ-06."""
    _night(scene)
    before = _bytes(scene)
    assert _night(scene, NIGHT + 9 * H)["accounts"][OP]["watchlist"] == "a pass already ran today"
    assert _bytes(scene) == before
    #: THE NEXT DAY'S NIGHT, STARTED AT 09:00 (the machine down at 00:20): none that day
    late = NIGHT + DAY + 9 * H
    _judged(scene, late)
    assert "missed" in _night(scene, late)["accounts"][OP]["watchlist"] and _bytes(scene) == before


@pytest.mark.parametrize("how", [{"fails": RuntimeError("fills")}, {"status": "partial"}])
def test_a_record_not_completed_tonight_changes_nothing_by_results_and_says_so(scene, on, how):
    """AW-REQ-14: the record of an earlier day, complete and full of winners, left by a pass that raised or was partial."""
    (_folder(scene) / "history-insights.json").write_text(json.dumps(
        {"last": {"status": "complete"}, "trades": _record()}))
    _night(scene, **how)
    assert _list(scene) == {"coins": STARS, "v": V0}
    assert [(e["change"], e.get("skipped")) for e in _log(scene)] == [
        ("kept", None), ("pass", [{"criterion": "results", "why": "this night's history is not complete"}])]


def test_a_refused_positions_read_stops_the_night_and_changes_nothing_after_every_other_part(scene, on):
    """AW-REQ-06, AW-REQ-14: #1825's stop, let through; the person's part already done; the night fails."""
    before = _bytes(scene)
    read = Hyperliquid(fails=night.Incomplete("no room"))
    got = _night(scene, read=read)
    assert len(read.asked) == 1 and _bytes(scene) == before and not (_folder(scene) / "watchlist").exists()
    assert got["persons"]["vincent"].get("files") and got["accounts"][OP]["insights"] == "complete"
    assert night.failures(got) == ["incomplete, not read: clearinghouseState 0x2e2e2e2e"]


def test_with_the_agent_off_a_refused_rehearsal_is_said_the_month_still_written_and_the_night_as_it_was(scene, capsys):
    """Adversarial review of 8a4d3538: the rehearsal is the night's last read, so its refusal alone fails nothing."""
    new_year = _ms(2027, 1, 1, 0, 20)
    _judged(scene, new_year)
    read = Hyperliquid(fails=night.Incomplete("no room before the night's end: clearinghouseState not read"))
    got = _night(scene, new_year, read=read, log=print)
    said = "not rehearsed: no room before the night's end: clearinghouseState not read"
    assert len(read.asked) == 1 and got["accounts"][OP]["watchlist"] == said and said in capsys.readouterr().out
    assert got["accounts"][OP]["watchlist_month"] == "2026-12"
    assert (_folder(scene) / "watchlist" / "report-2026-12.json").exists()
    assert not (_folder(scene) / "watchlist" / "rehearsal.json").exists()
    assert night.failures(got) == [] and "incomplete" not in got
    #: AN ACCOUNT THAT FAILED BEFORE STILL FAILS THE NIGHT
    got = _night(scene, new_year, read=read, fails=RuntimeError("fills"))
    assert {f.split(":")[0] for f in night.failures(got)} == {f"account {OP[:10]}"}


def test_another_account_s_unreadable_profile_skips_its_report_and_never_fails_the_night(scene, capsys):
    """Adversarial review of 8a4d3538. The operator's own fails it (below)."""
    new_year = _ms(2027, 1, 1, 0, 20)
    _judged(scene, new_year)
    (_folder(scene, OTHER) / "profile.json").write_text("{not json")
    got = _night(scene, new_year, log=print)
    assert night.failures(got) == [] and got["accounts"][OP]["watchlist_month"] == "2026-12"
    assert got["accounts"][OTHER]["watchlist_month"].startswith("not written, its list is not read: ")
    assert "not written, its list is not read" in capsys.readouterr().out
    assert not (_folder(scene, OTHER) / "watchlist").exists()


@pytest.mark.parametrize("agent_on", [False, True])
def test_the_operator_s_own_unreadable_profile_fails_the_night_on_or_off(scene, monkeypatch, agent_on):
    monkeypatch.setattr(wp, "ON", agent_on)
    (_folder(scene) / "profile.json").write_text("{not json")
    assert [f.split(":")[0] for f in night.failures(_night(scene))] == [f"watchlist {OP[:10]}"]


def _with_agent(root, *coins, trades=None):
    """`coins` added by the agent the night before."""
    with af.account(OP):
        wl.change(root, [{"coin": c, "change": "add", "criterion": "results", "reason": {"net_usd": "1.00", "trades": 1}}
                         for c in coins], by="agent", base=None, at_ms=NIGHT - DAY, read=wl.load(root))


def test_positions_failing_by_themselves_add_and_remove_nothing(scene, on):
    """AW-REQ-10: a network failure, not a refusal."""
    _with_agent(scene, "AAVE")
    trades = [*_trades("AAVE", "-22.40", 6), *_trades("ENA", "144.68")]
    _night(scene, trades=trades, read=Hyperliquid(fails=OSError("reset")))
    assert list(_list(scene)["agent"]) == ["AAVE", "ENA"]
    assert _log(scene)[-1]["skipped"] == [{"criterion": "removals", "why": "open positions not read"}]


def test_an_open_position_then_a_live_event_then_a_stale_live_set_hold_a_market_until_it_ends(scene, on):
    """AW-REQ-10, AW-REQ-11, night after night; the positions of each dex read once."""
    _with_agent(scene, "AAVE")
    lost = _trades("AAVE", "-22.40", 6)
    read = Hyperliquid(held=["AAVE", "xyz:GOLD"])
    _night(scene, trades=lost, read=read)
    assert [b["dex"] for b in read.asked] == ["", "xyz"] and "AAVE" in _list(scene)["agent"]

    def later(k, live):
        t = NIGHT + k * DAY
        capture.append(scene, {"t_ms": t - MIN, "ctx": {c: ["1", "1", "1", "0", str(v)] for c, v in VOLUMES.items()}})
        if live is not None:
            _judged(scene, t, live)
        _night(scene, t, trades=lost)
        return "AAVE" in _list(scene)["coins"]
    event = {"id": "e", "kind": "reclaim", "close_ms": NIGHT + DAY - 80 * MIN}         # 23:00 the day before
    assert later(1, {"AAVE": event})
    assert lv.known(scene, NIGHT + 2 * DAY) is None and later(2, None)
    assert not later(3, {})
    assert _log(scene)[-2]["reason"] == {"net_usd": "-22.40", "trades": 6}


@pytest.mark.parametrize("judged", [None, [], STARS])
def test_a_fresh_live_file_that_does_not_say_the_market_judged_keeps_it_and_logs_why(scene, on, judged):
    """AW-REQ-11, on disk: a file of an older release (no `judged`), a market spotting could not read, and one it does not
    watch at all (only the stars said): each unknown, so kept."""
    _with_agent(scene, "AAVE")
    lv.write(scene, NIGHT // H * H, {}, judged=judged)
    lost = _trades("AAVE", "-22.40", 6)
    _night(scene, trades=lost)
    assert "AAVE" in _list(scene)["agent"] and _log(scene)[-1]["skipped"] == [
        {"criterion": "results", "coin": "AAVE", "why": "not judged by spotting at its last close"}]


def test_a_market_the_user_changed_after_the_pass_read_the_list_stays_as_he_left_it(scene, on, monkeypatch):
    """AW-REQ-13: ENA starred, PUMP starred then unstarred, while the pass reads the positions."""
    def meanwhile(body):
        if body["dex"] == "":
            v = _star(scene, "ENA", True, V0, NIGHT + 1)
            v = _star(scene, "PUMP", True, v, NIGHT + 2)
            _star(scene, "PUMP", False, v, NIGHT + 3)
        return {"assetPositions": []}
    got = _night(scene, read=meanwhile, clock=lambda: (NIGHT + 5 * MIN) / 1000)
    kept = _list(scene)
    assert kept["coins"] == STARS + ["ENA", "AAVE", "xyz:SOXL"] and list(kept["agent"]) == ["AAVE", "xyz:SOXL"]
    assert got["accounts"][OP]["watchlist"] == "2 added, 0 removed" and _log(scene)[-1]["t_ms"] == NIGHT + 5 * MIN


def _star(root, coin, on, base, at_ms):
    with af.account(OP):
        return wl.star(root, coin, on, base=base, at_ms=at_ms)["v"]


def test_each_account_s_list_follows_its_own_trades_only(scene, on, monkeypatch):
    """AW-REQ-16: a test scope of both accounts; each folder changed by its own record."""
    monkeypatch.setattr(wp, "kept_by_agent", lambda root, address: True)
    (_folder(scene, OTHER) / "profile.json").write_text(json.dumps({"watchlist": {"coins": ["ETH"], "set_at_ms": V0}}))
    _night(scene, trades={OP: _trades("ENA", "5.00"), OTHER: _trades("PUMP", "5.00")})
    assert _list(scene)["coins"] == STARS + ["ENA"] and _list(scene, OTHER)["coins"] == ["ETH", "PUMP"]
    assert "PUMP" not in json.dumps(_log(scene)) and "ENA" not in json.dumps(_log(scene, OTHER))


def test_a_profile_that_does_not_read_fails_its_pass_alone_and_nothing_is_written(scene, on):
    p = _folder(scene) / "profile.json"
    p.write_text("{not json")
    got = _night(scene)
    assert p.read_text() == "{not json" and not (_folder(scene) / "watchlist").exists()
    assert [f.split(":")[0] for f in night.failures(got)] == [f"watchlist {OP[:10]}"]


def test_a_median_needs_seven_daily_volumes(tmp_path):
    """AW-REQ-21: six kept, not judged; the middle of seven, never their mean."""
    _captures(tmp_path, NIGHT, {"AAVE": 5_260_000, "ENA": 1}, short=["AAVE"])
    capture.append(tmp_path, {"t_ms": NIGHT, "ctx": {"ENA": ["1", "1", "1", "0", "900000000"]}})
    assert wp.medians(tmp_path, ["AAVE", "ENA", "NOPE"], NIGHT) == {"AAVE": None, "ENA": D(1), "NOPE": None}


# -- keep, undo, the digest: the star's route -------------------------------------------------------------------------------

@pytest.fixture
def desk(scene, on):
    """The desk after the first pass; `desk.at` its clock."""
    from openinterests.app.web_decide import Desk
    _night(scene)
    d = Desk.__new__(Desk)
    d.service = type("S", (), {"_momentum": scene})()
    d.at = NIGHT + 8 * H
    d.clock = lambda: d.at / 1000
    d.listed = lambda c: True
    with af.account(OP):
        yield d


def _said(desk) -> dict:
    return desk._agent_said(desk.service._momentum)


def _undo_of(desk) -> dict:
    return {x["coin"]: x["undo"] for x in _said(desk)["digest"]}


def test_the_part_gives_the_agent_s_markets_its_lines_and_the_unseen_count_until_the_digest_is_opened(desk):
    """AW-REQ-42, 43, 46, 48, AD-10."""
    got = _said(desk)
    assert list(got["agent"]) == FOUR and got["agent"]["PUMP"] == {
        "criterion": "results", "reason": {"net_usd": "20.43", "trades": 2, "r": "1.84", "r_trades": 2}}
    assert [x["coin"] for x in got["digest"]] == FOUR and got["unseen"] == 4
    assert got["digest"][0] == {"id": f"{NIGHT}-ENA", "t_ms": NIGHT, "coin": "ENA", "change": "add", "by": "agent",
                                "criterion": "results", "undo": True,
                                "reason": {"net_usd": "144.68", "trades": 1, "r": "7.08", "r_trades": 1}}
    status, said = desk.set_watchlist({"seen": True})
    assert status == 200 and said["v"] == NIGHT and _said(desk)["unseen"] == 0 and len(_said(desk)["digest"]) == 4
    #: A STAR AFTER IT KEEPS THE OPENING (the served write dropped what it did not know)
    assert desk.set_watchlist({"coin": "ETH", "on": True, "v": NIGHT})[0] == 200 and _said(desk)["unseen"] == 0
    desk.at = _ms(2026, 12, 31, 12)
    assert _said(desk)["digest"] == [] and _said(desk)["unseen"] == 0 and list(_said(desk)["agent"]) == FOUR


def test_a_star_on_the_agent_s_market_keeps_it_last_of_the_starred(desk, scene):
    """AW-REQ-34, AW-REQ-36, AW-REQ-46."""
    status, got = desk.set_watchlist({"coin": "ENA", "on": True, "v": NIGHT})
    assert status == 200 and got["coins"] == STARS + FOUR and list(got["agent"]) == FOUR[1:]
    assert json.loads((_folder(scene) / "profile.json").read_text())["watchlist"]["coins"] == STARS + ["ENA"]
    assert [(e["change"], e["by"], e["coin"]) for e in _log(scene) if e["t_ms"] == desk.at] == [("add", "user", "ENA")]
    assert _undo_of(desk) == {"ENA": False, "PUMP": True, "AAVE": True, "xyz:SOXL": True}      # the keep: no line
    #: UNSTARRED, GONE AT ONCE, THE AGENT'S UNCHANGED (AW-REQ-35)
    got = desk.set_watchlist({"coin": "ENA", "on": False, "v": got["v"]})[1]
    assert got["coins"] == STARS + FOUR[1:] and list(got["agent"]) == FOUR[1:]


def test_an_add_undone_leaves_at_once_is_named_and_is_undone_once(desk, scene):
    """AW-REQ-44, AW-REQ-46, AW-REQ-12."""
    line = f"{NIGHT}-xyz:SOXL"
    status, got = desk.set_watchlist({"undo": line, "v": NIGHT})
    assert status == 200 and got["coins"] == STARS + FOUR[:3]
    assert {k: _log(scene)[-1].get(k) for k in ("change", "by", "coin", "undoes")} == {
        "change": "remove", "by": "user", "coin": "xyz:SOXL", "undoes": line}
    assert _undo_of(desk)["xyz:SOXL"] is False and len(_said(desk)["digest"]) == 4
    before = _bytes(scene)
    assert desk.set_watchlist({"undo": line, "v": got["v"]}) == (200, {"ok": True, **got_without_ok(got)})
    assert _bytes(scene) == before
    assert "xyz:SOXL" in wp.held(_log(scene), NIGHT + DAY)


def got_without_ok(got: dict) -> dict:
    return {k: v for k, v in got.items() if k != "ok"}


def test_a_removal_undone_comes_back_starred_and_no_later_pass_removes_it(desk, scene):
    """AW-REQ-45."""
    lost = [t for t in _record() if t["coin"] != "AAVE"] + _trades("AAVE", "-22.40", 6)
    t = NIGHT + DAY
    _judged(scene, t)
    _night(scene, t, trades=lost)
    assert "AAVE" not in _list(scene)["coins"]
    desk.at = t + H
    status, got = desk.set_watchlist({"undo": f"{t}-AAVE", "v": t})
    assert status == 200 and got["coins"][:7] == STARS + ["AAVE"] and "AAVE" not in got["agent"]
    assert _undo_of(desk)["AAVE"] is False
    _judged(scene, t + DAY)
    _night(scene, t + DAY, trades=lost)
    assert "AAVE" in _list(scene)["coins"]


def test_his_own_removal_undone_comes_back_where_it_stood_after_the_nearest_one_still_his(desk, scene):
    """AW-REQ-45: GOLD (third) then SPCX (second) removed; GOLD back after MSTR, SPCX back between them; MSTR, first,
    back first."""
    def tap(body):
        desk.at += MIN
        status, got = desk.set_watchlist({**body, "v": _list(scene)["v"]})
        assert status == 200
        return got["coins"]

    def line(coin):
        return next(e["id"] for e in reversed(_log(scene)) if e["change"] == "remove" and e["coin"] == coin)
    tap({"coin": "xyz:GOLD", "on": False})
    tap({"coin": "xyz:SPCX", "on": False})
    assert tap({"undo": line("xyz:GOLD")}) == ["xyz:MSTR", "xyz:GOLD", *STARS[3:], *FOUR]
    assert tap({"undo": line("xyz:SPCX")}) == STARS + FOUR
    tap({"coin": "xyz:MSTR", "on": False})
    assert tap({"undo": line("xyz:MSTR")}) == STARS + FOUR


def test_a_market_s_reason_is_its_result_now_and_its_line_s_the_day_s(desk, scene):
    """A loss since the add: the row says it, the line keeps its day; the record not read, no figure."""
    path = _folder(scene) / "history-insights.json"
    path.write_text(json.dumps({"last": {"status": "complete"}, "trades": _record() + _trades("PUMP", "-28.63")}))
    got = _said(desk)
    assert got["agent"]["PUMP"] == {"criterion": "results", "reason": {"net_usd": "-8.20", "trades": 3, "r": "1.84",
                                                                       "r_trades": 2}}
    assert next(x for x in got["digest"] if x["coin"] == "PUMP")["reason"]["net_usd"] == "20.43"
    path.unlink()
    assert _said(desk)["agent"]["PUMP"] == {"criterion": "results", "reason": None} and len(_said(desk)["digest"]) == 4


def test_a_line_is_said_undone_only_by_the_log(desk):
    """An add undone says so; an add kept, or removed by his star, loses « Undo » without being said undone."""
    v = desk.set_watchlist({"undo": f"{NIGHT}-xyz:SOXL", "v": NIGHT})[1]["v"]
    v = desk.set_watchlist({"coin": "ENA", "on": True, "v": v})[1]["v"]
    desk.set_watchlist({"coin": "PUMP", "on": False, "v": v})
    adds = {x["coin"]: (x["undo"], x.get("undone")) for x in _said(desk)["digest"] if x["change"] == "add"}
    assert adds == {"ENA": (False, None), "PUMP": (False, None), "AAVE": (True, None), "xyz:SOXL": (False, True)}


def test_a_removal_of_a_market_no_longer_listed_is_not_undone(desk, scene):
    """Adversarial review of 8a4d3538: refused as its star is."""
    t = NIGHT + DAY
    _judged(scene, t)
    _night(scene, t, trades=[x for x in _record() if x["coin"] != "AAVE"] + _trades("AAVE", "-22.40", 6))
    before, desk.at, desk.listed = _bytes(scene), t + H, lambda c: c != "AAVE"
    assert desk.set_watchlist({"undo": f"{t}-AAVE", "v": t}) == (400, {"ok": False, "say": "Unknown market"})
    assert _bytes(scene) == before
    desk.listed = lambda c: True
    assert desk.set_watchlist({"undo": f"{t}-AAVE", "v": t})[0] == 200


def test_an_undo_on_an_older_version_is_refused_as_a_stale_star_and_an_unknown_one_too(desk, scene):
    """AW-REQ-46."""
    before = _bytes(scene)
    kept = _list(scene)
    assert desk.set_watchlist({"undo": f"{NIGHT}-ENA", "v": V0}) == (
        409, {"ok": False, "say": "Not saved", "stale": True, **kept})
    assert desk.set_watchlist({"undo": "nope", "v": NIGHT}) == (400, {"ok": False, "say": "Unknown change"})
    assert _bytes(scene) == before


def test_an_account_the_agent_never_kept_is_answered_as_before(scene):
    """AD-1: the list `{coins, v}` alone for the Home, the asset page and the star; the part without a key more, his own
    stars logged."""
    v = _star(scene, "ETH", True, V0, NIGHT)
    with af.account(OP):
        assert wl.load(scene) == {"coins": STARS + ["ETH"], "v": v} and wl.digest(scene, NIGHT) == {}


# -- spotting and Telegram -----------------------------------------------------------------------------------------------------

def test_an_agent_market_s_alert_is_a_starred_one_s_and_ends_once_it_left(tmp_path, monkeypatch):
    """AW-REQ-49, AW-REQ-50, AW-REQ-47: the same Telegram line; the add undone, none from the next close; no message for
    the changes themselves."""
    from openinterests.spotting import run as sr
    from tests import test_spotting_run as tr
    monkeypatch.setenv("OI_NETWORK", "mainnet")

    def one(name, agent):
        root = tmp_path / name
        with af.account(tr.OP):
            wl.star(root, "BTC", True, base=None, at_ms=1)
            if agent:
                wl.change(root, [{"coin": "SOL", "change": "add", "criterion": "results", "reason": {}}], by="agent",
                          base=None, at_ms=2, read=wl.load(root))
            else:
                wl.star(root, "SOL", True, base=1, at_ms=2)

        def lists(address):
            with af.account(address):
                return wl.load(root)["coins"]
        at = lambda ms, **k: tr._inputs(root, at=ms, watchlist=lists, **k)[:2]               # noqa: E731
        x, tg = at(tr.CLOSE + 5 * MIN)
        sr.run(root, x, net="mainnet", base=tr.BASE)
        with af.account(tr.OP):
            wl.star(root, "SOL", False, base=2, at_ms=3)
        #: THE NEXT CLOSE SWEEPS AGAIN: BTC's alone
        x, after = at(tr.CLOSE + H + 5 * MIN, candles=lambda coin: [dict(k, t=k["t"] + H) for k in tr._bars()])
        sr.run(root, x, net="mainnet", base=tr.BASE)
        return [m["text"] for m in tg.calls], [m["text"] for m in after.calls]
    theirs, his = one("agent", True), one("starred", False)
    assert theirs == his and any("SOL" in m for m in theirs[0]) and not any("SOL" in m for m in theirs[1])
