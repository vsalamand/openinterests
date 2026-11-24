"""MARKETS' TAILS SERVED FROM THE COLLECTOR — framing 68, step A, the effective replacement (Vincent 2026-11-24:
« Distingue clairement le collecteur de comparaison du remplacement effectif des lectures, qui seul réduira leur
coût »). Every interval the facts pass reads — 1h, 4h, 12h, the Daily — is composed from the collector's closed hours
(one subscription a market); behind its switch (`OI_MARKETS_WS_<IV>_SERVE`, off), a tail the collector holds whole
is served and spends nothing; anything else — a gap, a quiet or corrected hour, a market not held, an hour not closed
yet, a history, the switch off — is read by REST exactly as before. The shadow compares every interval, and says per
interval its agreement with REST over the closes it saw."""
from __future__ import annotations

import gzip
import json
import shutil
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


# -- one market's hours, and what REST answers for every interval: their composition ---------------------------------

def hour(coin, t):
    k = t // H + sum(map(ord, coin))
    o, c = D(100 + k % 13), D(100 + k % 17)
    return {"t": t, "o": o, "h": max(o, c) + 1 + k % 3, "l": min(o, c) - 1, "c": c, "v": D(10 + k % 7) / 4}


def compose(rows):
    return {"t": rows[0]["t"], "o": rows[0]["o"], "h": max(r["h"] for r in rows), "l": min(r["l"] for r in rows),
            "c": rows[-1]["c"], "v": sum((r["v"] for r in rows), D(0))}


class Rest:
    """Hyperliquid's `candleSnapshot` as `candles.read` returns it — the closed candles from the one opening on
    `start`'s period — each interval the composition of the hours; the weight each read would spend, counted."""

    def __init__(self, *, quiet=(), differ=None):
        self.calls, self.weight, self.quiet, self.differ = [], 0, set(quiet), differ

    def __call__(self, coin, interval, start, now, **_k):
        step = cd.INTERVAL_MS[interval]
        self.calls.append((coin, interval, start))
        self.weight += cd.weight(max(0, (now - start) // step + 1))
        out = []
        for t in range(start // step * step, now - step + 1, step):
            hours = [hour(coin, h) for h in range(t, t + step, H) if (coin, h) not in self.quiet]
            if hours:
                k = compose(hours)
                if self.differ and self.differ(coin, interval, t):
                    k = dict(k, v=k["v"] + 1)
                out.append(k)
        return out


def held(root, coins, start, end, *, skip=(), quiet=(), late=(), stamp=(), clocked=(), early=()):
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
            k = hour(coin, t)
            line = {"k": "c", "coin": coin, "t": t, "T": t + H - 1 + (1 if (coin, t) in stamp else 0),
                    **{f: str(k[f]) for f in "ohlcv"}, "n": 1, "s": "s",
                    "at": t + 10 * M if (coin, t) in early else t + H - 2_000,
                    "by": "clock" if (coin, t) in clocked else "next"}
            lines.append(line)
            if (coin, t) in late:
                lines.append(dict(line, k="late", at=t + H + 9))
    ct.Store(root).hours(lines)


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
    assert per["12h"]["verdicts"] == {"equal": 1, "differs": 1} and per["12h"]["fields"] == {"v": 1}
    assert per["1d"]["verdicts"] == {"equal": 2, "unknown": 1}
    assert {iv: per[iv]["closes"] for iv in ALL} == {"1h": 2, "4h": 2, "12h": 2, "1d": 3}
    #: THE 12H TAIL HELD WHOLE BUT NOT REST'S: it would have been served wrong — said, the criterion's zero not met
    assert {iv: per[iv]["reads"].get("wrong", 0) for iv in ALL} == {"1h": 0, "4h": 0, "12h": 1, "1d": 0}
    text = "\n".join(ct.lines(r))
    for iv in ALL:
        assert f"  {iv}: " in text
    assert "served different from REST: 1" in text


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
def test_the_pass_s_weight_with_every_tail_fresh_fits_the_background_ceiling(tmp_path, monkeypatch, at):
    cold = tmp_path / "cold"
    cold.mkdir()
    _pass(cold, at - H + 20 * M, serve=(), renew=0)                   # the series kept, the hour before
    #: EVERY SERIES A WEEK OLD: the weekly renewals at their most (`RENEW_PER_PASS`), histories, REST's
    for coin in COINS:
        for iv in ("1h", "4h", "12h"):
            doc = mf._load(cold, coin, iv)
            mf._save(cold, coin, iv, doc["rows"], doc["full_ms"] - 8 * DAY)
    weights = {}
    #: THE CONFIGURATION QUALIFIED IS THE ONE ENABLED (Vincent 2026-11-24): the four switches set « on » in the
    #: environment, as the unit would set them, the pass's `read` taking them as it does (`shadowed`, no `serve`)
    for name, on in (("rest", False), ("served", True)):
        for iv, var in ct.SERVE_ENV.items():
            monkeypatch.setenv(var, "on") if on else monkeypatch.delenv(var, raising=False)
        assert ct.serving() == (frozenset(ALL) if on else frozenset())
        root = tmp_path / name
        shutil.copytree(cold, root)
        held(root, COINS, at - 5 * DAY, at)
        weights[name] = _pass(root, at + 20 * M, serve=None, renew=mf.RENEW_PER_PASS).weight
    #: SERVED, THE PASS WRITES WHAT IT WROTE BY REST, byte for byte
    assert _tree(tmp_path / "rest") == _tree(tmp_path / "served")
    renewals = mf.RENEW_PER_PASS * (3 * cd.weight(mf.KEEP + 3) + cd.weight(mf.LONG_DAYS + 1))
    assert renewals == 868
    #: SERVED, THE RENEWALS AND THE SAMPLED CHECKS ALONE (`SAMPLE_EVERY`: the first served tail of each interval, then
    #: one in so many), each a tail's weight
    sampled = [json.loads(x) for p in (tmp_path / "served" / ct.FOLDER).glob("compare-*.jsonl")
               for x in p.read_text().splitlines() if '"sampled"' in x]
    intervals = {x["iv"] for x in sampled}
    assert weights["served"] == renewals + sum(x["w"] for x in sampled)
    assert intervals == ({"1h", "4h"} if at == FOUR else set(ALL))
    per_market = (weights["rest"] - renewals) // (len(COINS) - mf.RENEW_PER_PASS)
    #: THE UNIVERSE (346 markets): served, the renewals and its samples; by REST, every tail
    tails = 346 - mf.RENEW_PER_PASS
    samples = len(intervals) * -(-tails // ct.SAMPLE_EVERY) * cd.weight(4)
    universe = {"served": renewals + samples, "rest": renewals + tails * per_market}
    print(f"{'4h' if at == FOUR else '1D'} close: the pass's weight by REST {universe['rest']}, served "
          f"{universe['served']} ({renewals} renewals, {samples} sampled checks; ceiling 200 × 60 = 12 000)")
    assert universe["served"] <= 12_000 * 0.2
    assert universe["rest"] > 12_000


# -- while served: a sampled REST check ------------------------------------------------------------------------------

def test_while_served_one_tail_in_so_many_is_read_by_rest_too_and_a_difference_stops_its_interval(tmp_path):
    """The long comparison while served (Vincent 2026-11-24, « pendant que la comparaison longue continue »): every
    `SAMPLE_EVERY`-th tail served of an interval — its first among them — is read by REST as well; equal, served; a
    difference answers REST's candles and switches that interval's serving off for good (`serve-off-<iv>.json`, removed
    by hand once understood), the other intervals served still."""
    held(tmp_path, ["BTC"], FOUR - 5 * DAY, FOUR)
    now = FOUR + 20 * M
    rest = Rest()
    read = ct.shadowed(tmp_path, rest, serve=ALL)
    for _ in range(ct.SAMPLE_EVERY):
        read("BTC", "1h", FOUR - 2 * H, now)
    assert len(rest.calls) == 1                                       # the first sampled, equal: served
    off = Rest(differ=lambda coin, iv, t: iv == "4h")
    read = ct.shadowed(tmp_path, off, serve=ALL)
    got = read("BTC", "4h", FOUR - 8 * H, now)
    assert got == off("BTC", "4h", FOUR - 8 * H, now) and got != Rest()("BTC", "4h", FOUR - 8 * H, now)
    assert (tmp_path / ct.FOLDER / "serve-off-4h.json").exists()
    #: OFF FOR GOOD, A NEW PASS TOO: its 4h read by REST; its 1h served (its first sampled: REST read, equal)
    again = Rest()
    read = ct.shadowed(tmp_path, again, serve=ALL)
    assert read.serve == frozenset(ALL) - {"4h"}
    read("BTC", "4h", FOUR - 8 * H, now)
    assert read("BTC", "1h", FOUR - 2 * H, now) == Rest()("BTC", "1h", FOUR - 2 * H, now)
    assert [c[1] for c in again.calls] == ["4h", "1h"]
    r = ct.report(tmp_path, days=1, now_ms=now)
    assert r["intervals"]["4h"]["reads"]["sample_wrong"] == 1 and r["intervals"]["1h"]["reads"]["sampled"] == 2
    assert "SERVING OFF: 4h" in "\n".join(ct.lines(r))


def test_the_numbers_are_compared_as_they_are_written_trailing_zeros_included(tmp_path):
    """Codex's review of cd4e28a1: Decimal equality ignores trailing zeros, the caches write `str(Decimal)` — a
    composed 2700.60110 against REST's 2700.6011 is a difference, for the shadow and for the sampled check alike."""
    t = FOUR - H
    line = {"k": "c", "coin": "BTC", "t": t, "T": t + H - 1, "o": "1.0", "h": "2.0", "l": "1.0", "c": "2.0",
            "v": "2700.60110", "n": 1, "at": t + H - 2_000, "s": "s", "by": "next"}
    ct.Store(tmp_path).hours([line, dict(line, t=t - H, T=t - 1, at=t - 2_000)])
    theirs = [{"t": x, "o": D("1.0"), "h": D("2.0"), "l": D("1.0"), "c": D("2.0"), "v": D("2700.6011")}
              for x in (t - H, t)]
    held_ = ct.Held(tmp_path / ct.FOLDER)
    held_.load(t - H, FOUR + 20 * M)
    candle, state, _ = ct.composed(held_, "BTC", "1h", t)
    assert ct.verdict(candle, state, theirs[1]) == ("differs", ["v"])
    read = ct.shadowed(tmp_path, lambda *a, **k: theirs, serve=ALL)
    assert read("BTC", "1h", t - H, FOUR + 20 * M) == theirs                  # sampled: REST's, and serving off
    assert (tmp_path / ct.FOLDER / "serve-off-1h.json").exists()
