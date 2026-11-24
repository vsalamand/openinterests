"""MARKETS' TAILS SERVED FROM THE COLLECTOR — framing 68, step A, the effective replacement (Vincent 2026-11-24:
« Distingue clairement le collecteur de comparaison du remplacement effectif des lectures, qui seul réduira leur
coût »). Every interval the facts pass reads — 1h, 4h, 12h, the Daily — is composed from the collector's closed hours
(one subscription a market) and compared with REST's, o, h, l, c to the digit, the volume's gap apart; behind its own
switch (`OI_MARKETS_WS_<IV>_SERVE`, off) a tail the collector holds whole, proven closed on its current live session,
is served and spends nothing; anything else — a gap, a quiet or corrected hour, a market not held, an hour not closed
yet or closed on a connection since lost, a history, the switch off — is read by REST exactly as before. Qualified
switches on (Vincent 2026-11-24: « les preuves doivent couvrir le comportement activé envisagé »)."""
from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import candle_tails as ct
from openinterests.market import candles as cd
from openinterests.market import daily_cache
from openinterests.market import markets_facts as mf

H, M, DAY = 3_600_000, 60_000, 86_400_000
#: A 4H CLOSE, 04:00 UTC, AND THE PASS AT :20
FOUR = 1_795_392_000_000 // DAY * DAY + 4 * H
ALL = ("1h", "4h", "12h", "1d")


@pytest.fixture(autouse=True)
def wall(monkeypatch):
    """THE WALL CLOCK THE COLLECTOR'S LIFE IS JUDGED ON (`candle_tails._wall_ms`, Codex's review of 865af75d): the
    pass's instant here, unless a test moves it."""
    at = {"ms": FOUR + 20 * M}
    monkeypatch.setattr(ct, "_wall_ms", lambda: at["ms"])
    return at


# -- one market's hours, and what REST answers for every interval: their composition ---------------------------------

def hour(coin, t):
    k = t // H + sum(map(ord, coin))
    o, c = D(100 + k % 13), D(100 + k % 17)
    return {"t": t, "o": o, "h": max(o, c) + 1 + k % 3, "l": min(o, c) - 1, "c": c, "v": D(10 + k % 7) / 4}


def compose(rows):
    #: HYPERLIQUID'S OWN RULE (probed 2026-11-24): an hour without a trade — its 1h candle flat at the close before, its
    #: volume 0.0 — counts for nothing in a longer candle
    t, rows = rows[0]["t"], [r for r in rows if r["v"]]
    return {"t": t, "o": rows[0]["o"], "h": max(r["h"] for r in rows), "l": min(r["l"] for r in rows),
            "c": rows[-1]["c"], "v": sum((r["v"] for r in rows), D(0))}


class Rest:
    """Hyperliquid's `candleSnapshot` as `candles.read` returns it — the closed candles from the one opening on
    `start`'s period — each interval the composition of the hours; the weight each read would spend, counted."""

    def __init__(self, *, quiet=(), differ=None, flat=()):
        self.calls, self.weight, self.quiet, self.differ, self.flat = [], 0, set(quiet), differ, set(flat)

    def __call__(self, coin, interval, start, now, **_k):
        step = cd.INTERVAL_MS[interval]
        self.calls.append((coin, interval, start))
        self.weight += cd.weight(max(0, (now - start) // step + 1))
        out = []
        for t in range(start // step * step, now - step + 1, step):
            hours = [flat(coin, h) if (coin, h) in self.flat else hour(coin, h)
                     for h in range(t, t + step, H) if (coin, h) not in self.quiet]
            if hours and (interval == "1h" or any(r["v"] for r in hours)):
                k = hours[0] if interval == "1h" else compose(hours)
                if self.differ and self.differ(coin, interval, t):
                    k = dict(k, v=k["v"] + 1)
                out.append(k)
        return out


def flat(coin, t):
    """An hour without a trade as Hyperliquid writes it: flat at the close before, its volume 0.0, `n` 0."""
    p = hour(coin, t - H)["c"]
    return {"t": t, "o": p, "h": p, "l": p, "c": p, "v": D("0.0")}


def held(root, coins, start, end, *, skip=(), quiet=(), late=(), stamp=(), clocked=(), early=(), flats=()):
    """The collector's lines for every closed hour of `[start, end)`: closed with its candle by the next hour's message
    (`c`, `next`), its last update two seconds before its close — except the hours skipped (not held), quiet (`none`),
    corrected after their close (`late`), off their close stamp, closed by the clock (`clocked`: no message after it on
    that subscription) or last updated ten minutes into the hour (`early`)."""
    lines = []
    for coin in coins:
        for t in range(start, end, H):
            if (coin, t) in skip:
                continue
            if (coin, t) in quiet:
                lines.append({"k": "none", "coin": coin, "t": t, "s": "s"})
                continue
            k = flat(coin, t) if (coin, t) in flats else hour(coin, t)
            line = {"k": "c", "coin": coin, "t": t, "T": t + H - 1 + (1 if (coin, t) in stamp else 0),
                    **{f: str(k[f]) for f in "ohlcv"}, "n": 1, "s": "s", "g": 1,
                    "at": t + 10 * M if (coin, t) in early else t + H - 2_000,
                    "by": "clock" if (coin, t) in clocked else "next"}
            lines.append(line)
            if (coin, t) in late:
                lines.append(dict(line, k="late", at=t + H + 9))
    store = ct.Store(root)
    store.hours(lines)
    #: THE COLLECTOR ALIVE ON THAT SESSION AT THE PASS'S INSTANT (`live_session`)
    store.status({"session": "s", "alive": True, "at": FOUR + 20 * M, "generations": {c: 1 for c in coins},
                  "pid": os.getpid(), "message_at": FOUR + 20 * M})


# -- (a) a served tail spends nothing ---------------------------------------------------------------------------------

@pytest.mark.parametrize("iv,start", [("1h", FOUR - 2 * H), ("4h", FOUR - 8 * H), ("12h", FOUR - 28 * H),
                                      ("1d", FOUR // DAY * DAY - 3 * DAY)])
def test_a_tail_held_whole_is_served_as_rest_would_and_spends_nothing(tmp_path, iv, start):
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR)
    rest, pacer = Rest(), cd.Pacer(1_000_000)

    def spending(coin, interval, s, now, **k):
        pacer.spend(cd.weight(max(0, (now - s) // cd.INTERVAL_MS[interval] + 1)))
        return rest(coin, interval, s, now)
    now = FOUR + 20 * M
    read = ct.shadowed(tmp_path, spending, serve=ALL)
    read("BTC", iv, start, now)                                   # the pass's first of the interval: sampled by REST
    rest.calls.clear()
    pacer = cd.Pacer(1_000_000)
    got = read("BTC", iv, start, now)
    assert rest.calls == [] and pacer.total == 0
    assert got == Rest()("BTC", iv, start, now) and got
    line = json.loads((tmp_path / ct.FOLDER / f"compare-{ct._day(now)}.jsonl").read_text().splitlines()[-1])
    assert line["served"] is True and line["iv"] == iv
    assert line["w"] == cd.weight((now - start) // cd.INTERVAL_MS[iv] + 1)


def test_an_hour_closed_on_a_connection_since_lost_or_a_collector_not_alive_falls_back_to_rest(tmp_path):
    """Codex's review of b568098f: an hour closed on connection A, the collector reconnected on B — a correction
    published during the outage never reached it; and a collector whose status is old or not alive. REST answers, and
    the kept series' overlap, read by REST, repairs what it must."""
    held(tmp_path / "a", ["BTC"], FOUR - 5 * DAY, FOUR)                               # held on « s », alive: served
    read = ct.shadowed(tmp_path / "a", Rest(), serve=ALL)
    read("BTC", "1h", FOUR - 2 * H, FOUR + 20 * M)                                    # (its first: sampled)
    line = json.loads((tmp_path / "a" / ct.FOLDER / f"compare-{ct._day(FOUR)}.jsonl").read_text().splitlines()[-1])
    assert line.get("sampled") is True and line["same"] is True
    for n, status in enumerate(({"session": "other", "alive": True, "at": FOUR + 20 * M},
                                {"session": "s", "alive": False, "at": FOUR + 20 * M},
                                {"session": "s", "alive": True, "at": FOUR + 20 * M - ct.LIVE_WITHIN_MS - 1},
                                #: CODEX'S REVIEW OF e60817d7: THE MARKET UNSUBSCRIBED AND SUBSCRIBED AGAIN on the same
                                #: connection — a correction during the gap missed: its hours of before, REST's
                                {"session": "s", "alive": True, "at": FOUR + 20 * M, "generations": {"BTC": 2}},
                                #: CODEX'S REVIEW OF 331734a4: A COLLECTOR HUNG (SIGSTOP), its process there, its status
                                #: 30 s old; or still writing its status, no message for 30 s
                                {"session": "s", "alive": True, "at": FOUR + 20 * M - 30_000},
                                {"session": "s", "alive": True, "at": FOUR + 20 * M,
                                 "message_at": FOUR + 20 * M - 30_000})):
        root = tmp_path / f"b{n}"
        held(root, ["BTC"], FOUR - 5 * DAY, FOUR)
        ct.Store(root).status({"generations": {"BTC": 1}, "pid": os.getpid(), "message_at": FOUR + 20 * M, **status})
        rest = Rest()
        assert ct.shadowed(root, rest, serve=ALL)("BTC", "1h", FOUR - 2 * H, FOUR + 20 * M) == Rest()(
            "BTC", "1h", FOUR - 2 * H, FOUR + 20 * M)
        #: READ BY REST BECAUSE THE GATE REFUSED IT — not a served tail's sampled check
        line = json.loads((root / ct.FOLDER / f"compare-{ct._day(FOUR)}.jsonl").read_text().splitlines()[-1])
        assert len(rest.calls) == 1 and "sampled" not in line and line["serve"] is False, status


def test_an_hour_without_a_trade_counts_for_nothing_in_a_composed_candle(tmp_path):
    """Probed 2026-11-24 (GRIFFAIN, HMSTR): Hyperliquid writes an hour without a trade as a flat 1h candle at the close
    before, volume 0.0; its 4h candle opens on the first trade. Composed with it, the open was the flat price: 953 of
    22 302 candles differed in the replay."""
    flats = {("BTC", FOUR - 4 * H), ("BTC", FOUR - 2 * H)}
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR, flats=flats)
    now = FOUR + 20 * M
    ct.shadowed(tmp_path, Rest(flat=flats))("BTC", "4h", FOUR - 8 * H, now)
    line = json.loads((tmp_path / ct.FOLDER / f"compare-{ct._day(now)}.jsonl").read_text().splitlines()[-1])
    assert [v for _t, v, *_ in line["h"]] == ["equal", "equal"]


# -- (b) anything less: REST, exactly as before ---------------------------------------------------------------------

def _fallback(tmp_path, iv, start, *, serve=ALL, coin="BTC", now=FOUR + 20 * M, refused=True, **holes):
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR, **holes)
    rest = Rest()
    got = ct.shadowed(tmp_path, rest, serve=serve)(coin, iv, start, now)
    assert len(rest.calls) == 1 and got == Rest()(coin, iv, start, now)
    #: READ BY REST BECAUSE THE GATE REFUSED (or the switch is off) — not a served tail's sampled check
    line = json.loads((tmp_path / ct.FOLDER / f"compare-{ct._day(now)}.jsonl").read_text().splitlines()[-1])
    assert "sampled" not in line and "served" not in line and line["serve"] is not refused, line
    return got


@pytest.mark.parametrize("iv,start,inside", [("1h", FOUR - 2 * H, FOUR - 2 * H), ("4h", FOUR - 8 * H, FOUR - 2 * H),
                                             ("12h", FOUR - 28 * H, FOUR - 20 * H),
                                             ("1d", FOUR // DAY * DAY - 3 * DAY, FOUR // DAY * DAY - 2 * H)])
def test_a_gap_a_quiet_hour_a_correction_or_a_stamp_off_falls_back_to_rest(tmp_path, iv, start, inside):
    #: `inside`: an hour of one of the tail's candles
    #: AND A SUBSCRIPTION SILENT WHILE THE PONGS FLOW (Codex's review of cd4e28a1): an hour closed by the clock, or
    #: whose last update came long before its close, is no proof the market's feed delivered to the close
    for n, holes in enumerate(({"skip": {("BTC", inside)}}, {"quiet": {("BTC", inside)}},
                               {"late": {("BTC", inside)}}, {"stamp": {("BTC", inside)}},
                               {"clocked": {("BTC", inside)}}, {"early": {("BTC", inside)}})):
        _fallback(tmp_path / str(n), iv, start, **holes)


def test_a_market_not_held_an_hour_not_closed_yet_a_history_or_the_switch_off_falls_back_to_rest(tmp_path):
    _fallback(tmp_path / "a", "1h", FOUR - 2 * H, coin="ETH")                       # not held: left out, a suspect
    #: THE COLLECTOR STOPPED AN HOUR AGO: the hour closed since is not held
    _fallback(tmp_path / "b", "1h", FOUR - 2 * H, now=FOUR + H + 20 * M)
    _fallback(tmp_path / "c", "1h", FOUR - 30 * H)                                  # a history: REST's
    _fallback(tmp_path / "d", "4h", FOUR - 8 * H, serve=("1h",), refused=False)     # its switch off
    _fallback(tmp_path / "e", "1h", FOUR - 2 * H, serve=(), refused=False)


def test_the_switches_are_off_unless_each_is_on():
    assert ct.serving({}) == frozenset()
    assert ct.serving({"OI_MARKETS_WS_1H_SERVE": "on", "OI_MARKETS_WS_1D_SERVE": "1",
                       "OI_MARKETS_WS_4H_SERVE": "on"}) == {"1h", "4h"}
    assert ct.SERVE_ENV == {"1h": "OI_MARKETS_WS_1H_SERVE", "4h": "OI_MARKETS_WS_4H_SERVE",
                            "12h": "OI_MARKETS_WS_12H_SERVE", "1d": "OI_MARKETS_WS_1D_SERVE"}


# -- the shadow, per interval ---------------------------------------------------------------------------------------

def test_the_shadow_compares_every_interval_and_reports_each_over_the_closes_it_saw(tmp_path):
    #: A GAP IN THE 4H CANDLE OF 00:00, ANOTHER IN THE DAY BEFORE YESTERDAY; REST'S 12H CANDLE OF YESTERDAY 12:00 OFF
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR, skip={("BTC", FOUR - 3 * H), ("BTC", FOUR // DAY * DAY - 30 * H)})
    now = FOUR + 20 * M
    rest = Rest(differ=lambda coin, iv, t: iv == "12h" and t == FOUR - 16 * H)
    read = ct.shadowed(tmp_path, rest)
    for iv, start in (("1h", FOUR - 2 * H), ("4h", FOUR - 8 * H), ("12h", FOUR - 28 * H),
                      ("1d", FOUR // DAY * DAY - 3 * DAY)):
        read("BTC", iv, start, now)
    r = ct.report(tmp_path, days=1, now_ms=now)
    per = r["intervals"]
    assert per["1h"]["verdicts"] == {"equal": 2}
    assert per["4h"]["verdicts"] == {"equal": 1, "unknown": 1}
    #: REST'S 12H VOLUME OFF BY ONE: o, h, l, c equal, the volume's gap said apart, the tail never « equal » as served
    assert per["12h"]["verdicts"] == {"equal": 2} and per["12h"]["fields"] == {}
    assert per["12h"]["volume"]["differs"] == 1 and D(per["12h"]["volume"]["max_gap"]) > ct.VOLUME_GAP
    assert per["1d"]["verdicts"] == {"equal": 2, "unknown": 1}
    assert {iv: per[iv]["closes"] for iv in ALL} == {"1h": 2, "4h": 2, "12h": 2, "1d": 3}
    #: THE 12H TAIL HELD WHOLE, ITS VOLUME PAST THE BOUND: it would have been served wrong — said
    assert {iv: per[iv]["reads"].get("wrong", 0) for iv in ALL} == {"1h": 0, "4h": 0, "12h": 1, "1d": 0}
    text = "\n".join(ct.lines(r))
    for iv in ALL:
        assert f"  {iv}: " in text
    assert "served different from REST: 1" in text and "volume apart: 1 of" in text


# -- (c) the pass's weight, every tail fresh ---------------------------------------------------------------------------

def _spot(coin, interval, start, end):
    return {t: (D(1), D(1000), D(50)) for t in range(start // H * H, end // H * H, H)}


def _perps(coin, interval, start, end):
    return {t: D(20) for t in range(start // H * H, end // H * H, H)}


def _tree(root: Path) -> dict:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and ct.FOLDER not in p.parts:
            data = p.read_bytes()
            out[str(p.relative_to(root))] = gzip.decompress(data) if p.suffix == ".gz" else data
    return out


def _pass(root, now, *, serve, renew):
    rest = Rest()
    read = ct.shadowed(root, rest, serve=serve)
    mf.run(root, COINS, now_ms=now, read=read, daily_read=daily_cache.reader(root, read), spot_rows=_spot,
           perps_rows=_perps, renew_per_pass=renew)
    return rest


COINS = [f"C{i:02d}" for i in range(24)]


@pytest.mark.parametrize("at", [FOUR, FOUR // DAY * DAY], ids=["4h close", "1D close"])
def test_the_pass_s_weight_with_every_tail_fresh_fits_the_background_ceiling(tmp_path, monkeypatch, wall, at):
    cold = tmp_path / "cold"
    cold.mkdir()
    _pass(cold, at - H + 20 * M, serve=(), renew=0)                   # the series kept, the hour before
    #: EVERY SERIES A WEEK OLD: the weekly renewals at their most (`RENEW_PER_PASS`), histories, REST's
    for coin in COINS:
        for iv in ("1h", "4h", "12h"):
            doc = mf._load(cold, coin, iv)
            mf._save(cold, coin, iv, doc["rows"], doc["full_ms"] - 8 * DAY)
    weights = {}
    #: THE CONFIGURATIONS QUALIFIED ARE THE ONES ENABLED (Vincent 2026-11-24): the switches set « on » in the
    #: environment, as the unit would set them, the pass's `read` taking them as it does (`shadowed`, no `serve`): none,
    #: the 1h alone (first on Testnet), all four (on Vincent's word)
    configs = {"rest": (), "1h": ("1h",), "all": ALL}
    wall["ms"] = at + 20 * M
    for name, on in configs.items():
        for iv, var in ct.SERVE_ENV.items():
            monkeypatch.setenv(var, "on") if iv in on else monkeypatch.delenv(var, raising=False)
        assert ct.serving() == frozenset(on)
        root = tmp_path / name
        shutil.copytree(cold, root)
        held(root, COINS, at - 5 * DAY, at)
        ct.Store(root).status({"session": "s", "alive": True, "at": at + 20 * M,
                               "generations": {c: 1 for c in COINS}, "pid": os.getpid(), "message_at": at + 20 * M})
        weights[name] = _pass(root, at + 20 * M, serve=None, renew=mf.RENEW_PER_PASS).weight
    #: SERVED, THE PASS WRITES WHAT IT WROTE BY REST, byte for byte (this fixture's REST is the composition itself)
    assert _tree(tmp_path / "rest") == _tree(tmp_path / "1h") == _tree(tmp_path / "all")
    renewals = mf.RENEW_PER_PASS * (3 * cd.weight(mf.KEEP + 3) + cd.weight(mf.LONG_DAYS + 1))
    assert renewals == mf.RENEW_PER_PASS * 124
    tails = len(COINS) - mf.RENEW_PER_PASS
    sampled = {}
    for name in ("1h", "all"):
        sampled[name] = [json.loads(x) for p in (tmp_path / name / ct.FOLDER).glob("compare-*.jsonl")
                         for x in p.read_text().splitlines() if '"sampled"' in x]
    assert {x["iv"] for x in sampled["1h"]} == {"1h"}
    assert {x["iv"] for x in sampled["all"]} == ({"1h", "4h"} if at == FOUR else set(ALL))
    #: ALL FOUR ON: THE RENEWALS AND THE SAMPLED CHECKS ALONE
    assert weights["all"] == renewals + sum(x["w"] for x in sampled["all"])
    per_market = (weights["rest"] - renewals) // tails                       # every tail by REST
    composed = (weights["1h"] - renewals - sum(x["w"] for x in sampled["1h"])) // tails
    assert per_market - composed == cd.weight(3)                            # the 1h alone on: its tail saved
    #: THE UNIVERSE (346 markets)
    tails = 346 - mf.RENEW_PER_PASS
    sample = -(-tails // ct.SAMPLE_EVERY) * cd.weight(3)
    n_on = len({x["iv"] for x in sampled["all"]})
    universe = {"rest": renewals + tails * per_market, "1h": renewals + sample + tails * composed,
                "all": renewals + n_on * sample}
    print(f"{'4h' if at == FOUR else '1D'} close (ceiling 200 × 60 = 12 000): by REST {universe['rest']}; the 1h alone "
          f"on {universe['1h']}; all four on {universe['all']} ({renewals} renewals, {n_on * sample} sampled checks)")
    assert universe["rest"] > 12_000 and universe["all"] <= 12_000 * 0.2
    assert (universe["1h"] <= 12_000) == (at == FOUR)                        # the 1h alone: the Daily close over


# -- while served: a sampled REST check ------------------------------------------------------------------------------

def test_while_served_one_tail_in_so_many_is_read_by_rest_too_and_a_difference_stops_its_interval(tmp_path):
    """The long comparison while served (Vincent 2026-11-24, « pendant que la comparaison longue continue »): every
    `SAMPLE_EVERY`-th tail served of an interval — its first among them — is read by REST as well; equal, served; a
    difference answers REST's candles and switches that interval's serving off for good (`serve-off-<iv>.json`, removed
    by hand once understood)."""
    held(tmp_path, ["BTC", "ETH"], FOUR - 5 * DAY, FOUR)
    now = FOUR + 20 * M
    rest = Rest()
    read = ct.shadowed(tmp_path, rest, serve=ALL)
    for _ in range(ct.SAMPLE_EVERY):
        read("BTC", "1h", FOUR - 2 * H, now)
    assert len(rest.calls) == 1                                       # the first sampled, equal: served
    off = Rest(differ=lambda coin, iv, t: coin == "ETH")
    read = ct.shadowed(tmp_path, off, serve=ALL)
    got = read("ETH", "1h", FOUR - 2 * H, now)
    assert got == off("ETH", "1h", FOUR - 2 * H, now) and got != Rest()("ETH", "1h", FOUR - 2 * H, now)
    assert (tmp_path / ct.FOLDER / "serve-off-1h.json").exists()
    #: OFF FOR GOOD, A NEW PASS TOO: its 1h read by REST
    again = Rest()
    read = ct.shadowed(tmp_path, again, serve=ALL)
    assert read.serve == frozenset(ALL) - {"1h"}
    assert read("BTC", "1h", FOUR - 2 * H, now) == Rest()("BTC", "1h", FOUR - 2 * H, now)
    assert [c[1] for c in again.calls] == ["1h"]
    r = ct.report(tmp_path, days=1, now_ms=now)
    assert r["intervals"]["1h"]["reads"]["sample_wrong"] == 1 and r["intervals"]["1h"]["reads"]["sampled"] == 2
    assert "SERVING OFF: 1h" in "\n".join(ct.lines(r))


def test_no_trade_on_both_sides_is_no_gap(tmp_path):
    """The collector saw no trade (`none`); REST writes that hour flat, volume 0.0: both absent, not a candle missing
    on the stream's side."""
    t = FOUR - H
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR, quiet={("BTC", t)})
    now = FOUR + 20 * M
    ct.shadowed(tmp_path, Rest(flat={("BTC", t)}))("BTC", "1h", t, now)
    line = json.loads((tmp_path / ct.FOLDER / f"compare-{ct._day(now)}.jsonl").read_text().splitlines()[-1])
    assert [v for _t, v, *_ in line["h"]] == ["both_absent"]


def test_o_h_l_c_are_compared_as_written_and_the_volume_within_its_bound(tmp_path):
    """Codex's review of cd4e28a1: Decimal equality ignores trailing zeros, the caches write `str(Decimal)`. o, h, l, c
    compared as written (« 1.0 » is not « 1.00 »): a difference, and a sampled one switches the interval off. The volume
    written otherwise (« 2700.60110 », REST's « 2700.6011 »): its gap 0, within `VOLUME_GAP`, served."""
    t = FOUR - H
    line = {"k": "c", "coin": "BTC", "t": t, "T": t + H - 1, "o": "1.0", "h": "2.0", "l": "1.0", "c": "2.0",
            "v": "2700.60110", "n": 1, "at": t + H - 2_000, "s": "s", "g": 1, "by": "next"}
    store = ct.Store(tmp_path)
    store.hours([line, dict(line, t=t - H, T=t - 1, at=t - 2_000)])
    store.status({"session": "s", "alive": True, "at": FOUR + 20 * M, "generations": {"BTC": 1}, "pid": os.getpid(),
                  "message_at": FOUR + 20 * M})

    def theirs(o):
        return [{"t": x, "o": D(o), "h": D("2.0"), "l": D("1.0"), "c": D("2.0"), "v": D("2700.6011")}
                for x in (t - H, t)]
    held_ = ct.Held(tmp_path / ct.FOLDER)
    held_.load(t - H, FOUR + 20 * M)
    candle, state, _ = ct.composed(held_, "BTC", "1h", t)
    assert ct.verdict(candle, state, theirs("1.0")[1]) == ("equal", [], 0)
    assert ct.verdict(candle, state, theirs("1.00")[1]) == ("differs", ["o"], 0)
    read = ct.shadowed(tmp_path, lambda *a, **k: theirs("1.0"), serve=ALL)
    assert read("BTC", "1h", t - H, FOUR + 20 * M)[1]["v"] == D("2700.60110")   # sampled, agreed: served
    assert not (tmp_path / ct.FOLDER / "serve-off-1h.json").exists()
    read = ct.shadowed(tmp_path, lambda *a, **k: theirs("1.00"), serve=ALL)
    assert read("BTC", "1h", t - H, FOUR + 20 * M) == theirs("1.00")            # sampled: REST's, and off
    assert (tmp_path / ct.FOLDER / "serve-off-1h.json").exists()


def test_a_read_delayed_past_the_collector_s_life_falls_back_to_rest(tmp_path, wall):
    """Codex's review of 865af75d: the collector's life judged on the request's cutoff, not on the read's own time — a
    read the pass delays (its yield to the engine; `daily_close_first` with the pass's first instant) would take an
    alive status written long ago for alive now. Judged on the wall clock: REST."""
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR)
    rest = Rest()
    read = ct.shadowed(tmp_path, rest, serve=ALL)
    read("BTC", "1h", FOUR - 2 * H, FOUR + 20 * M)                                    # sampled, agreed: serving on
    wall["ms"] = FOUR + 20 * M + ct.LIVE_WITHIN_MS + 1                                 # the read comes later
    rest.calls.clear()
    assert read("BTC", "1h", FOUR - 2 * H, FOUR + 20 * M) == Rest()("BTC", "1h", FOUR - 2 * H, FOUR + 20 * M)
    line = json.loads((tmp_path / ct.FOLDER / f"compare-{ct._day(FOUR)}.jsonl").read_text().splitlines()[-1])
    assert len(rest.calls) == 1 and "served" not in line and line["serve"] is False


def _replay():
    import importlib.util
    path = Path(__file__).resolve().parents[1] / "scripts" / "markets_ws_replay.py"
    spec = importlib.util.spec_from_file_location("markets_ws_replay", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_replay_accepts_what_the_service_would_serve_and_nothing_more():
    """Codex's review of 865af75d: the replay counted a served candle « equal » on o, h, l, c with a volume past
    `VOLUME_GAP`, and passed with markets unread. Its acceptance is the service's own (`agree`); an unread market fails
    it."""
    replay = _replay()
    from collections import Counter
    start = FOUR // DAY * DAY - DAY
    hours = [hour("BTC", t) for t in range(start, start + DAY, H)]
    out = {"counts": {"4h": Counter()}, "volume": {"4h": {"compared": 0, "differs": 0, "max_gap": "0"}},
           "differences": [], "unread": []}
    held_ = ct.Held(Path("/nonexistent"))
    replay.hold(held_, "BTC", hours, start, start + DAY)
    theirs = [dict(compose(hours[i:i + 4])) for i in range(0, 24, 4)]
    theirs[0]["v"] = theirs[0]["v"] * 25                                              # REST's volume far off
    replay.compare(held_, "BTC", "4h", theirs, start, start + DAY, out)
    assert [d["t"] for d in out["differences"]] == [start] and out["differences"][0]["served"] is True
    assert replay.failed(out)
    assert not replay.failed(dict(out, differences=[]))
    assert replay.failed(dict(out, differences=[], unread=["ETH 1h"]))


def test_a_collector_whose_process_is_gone_is_not_alive(tmp_path):
    """Codex's review of bf4026f0: a collector killed leaves a status alive for up to `LIVE_WITHIN_MS` — its process,
    on this machine, is asked too."""
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR)
    gone = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True, text=True)
    status = json.loads((tmp_path / ct.FOLDER / "status.json").read_text())
    assert ct.live_session(tmp_path / ct.FOLDER) is not None
    ct.Store(tmp_path).status(dict(status, pid=int(gone.stdout)))
    assert ct.live_session(tmp_path / ct.FOLDER) is None
    ct.Store(tmp_path).status({k: v for k, v in status.items() if k != "pid"})
    assert ct.live_session(tmp_path / ct.FOLDER) is None


def test_the_collector_s_life_is_judged_within_fifteen_seconds():
    """The framing's detection bound: a collector stalled, its process still there, is not alive after 15 s."""
    assert ct.LIVE_WITHIN_MS == 15_000


def test_from_the_stream_a_longer_candle_with_an_hour_without_a_trade_is_never_served(tmp_path):
    """The stream's path stays stricter than REST's (`markets_facts.composing` composes such a candle from REST-held
    hours): a flat hour seen on the stream counts as quiet — compared, never served."""
    _fallback(tmp_path, "4h", FOUR - 8 * H, flats={("BTC", FOUR - 2 * H)})


def test_from_the_stream_a_flat_hour_is_hyperliquid_s_own_1h_candle(tmp_path):
    """A 1h candle without a trade (volume 0.0) is Hyperliquid's own candle, carried as it is — never « none »."""
    t = FOUR - H
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR, flats={("BTC", t)})
    held_ = ct.Held(tmp_path / ct.FOLDER)
    held_.load(t, FOUR + 20 * M)
    candle, state, _ = ct.composed(held_, "BTC", "1h", t)
    assert state == "c" and candle["v"] == D("0.0") and candle["o"] == flat("BTC", t)["o"]
