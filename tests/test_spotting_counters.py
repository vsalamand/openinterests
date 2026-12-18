"""THE DAY COUNTERS AND THE TWO LIMITS (epic-spotting-notifications, S3, « Quiet at the limits »; technical design AD-12,
AD-13): the day's P&L by the mark-to-market identity, to the cent, from the 23:00 closes; spot left out; every dex read,
one unread failing the read; a trade opened from zero or carried through it; the limits' dated history, a lowered limit
at once, a raised one and a raised capital from the next 00:00; a daily loss limit refused without a capital."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal as D

import pytest

from openinterests.account import files as af
from openinterests.account import profile
from openinterests.app import history_figures as hf
from openinterests.spotting import counters as ct
from openinterests.spotting import limits as lm

H, MIN = 3_600_000, 60_000
DAY = int(datetime(2026, 12, 17, tzinfo=timezone.utc).timestamp() * 1000)
ADDR = "0x" + "2e" * 20


def fill(coin, side, sz, px, t, start="0", *, fee="0", d=None, tid=None, builder=None):
    signed = D(sz) if side == "B" else -D(sz)
    direction = d or ("Buy" if coin.startswith("@") else
                      ("Open Long" if signed > 0 else "Open Short") if D(start) == 0 else
                      ("Close Short" if D(start) < 0 else "Open Long") if signed > 0 else
                      ("Close Long" if D(start) > 0 else "Open Short"))
    out = {"coin": coin, "side": side, "sz": sz, "px": px, "time": t, "startPosition": start, "dir": direction,
           "fee": fee, "tid": tid or f"{coin}-{t}-{sz}"}
    if builder:
        out["builderFee"] = builder
    return out


def funding(coin, usdc, t):
    return {"time": t, "delta": {"type": "funding", "coin": coin, "usdc": usdc}}


#: THE FIXTURE DAY: BTC long 0.1 since yesterday (23:00 close $100,000, now $99,050); AVAX bought and sold today with
#: fees and its funding; a spot buy; an `xyz` position opened today
FILLS = [fill("AVAX", "B", "10", "40", DAY + 2 * H, fee="0.2"),
         fill("xyz:XYZ100", "B", "1", "25000", DAY + 3 * H, fee="0"),
         #: ITS FEE THE TOTAL, ITS BUILDER FEE INCLUDED (Hyperliquid's info docs): 0.20, never 0.25
         fill("AVAX", "A", "10", "28.2", DAY + 5 * H, "10", fee="0.2", builder="0.05"),
         fill("@107", "B", "100", "1.5", DAY + 6 * H, fee="0.1")]
POSITIONS = {"BTC": (D("0.1"), D("99050")), "xyz:XYZ100": (D("1"), D("25010"))}
FUNDING = [funding("AVAX", "-1.6", DAY + 4 * H), funding("BTC", "0", DAY + 4 * H),
           funding("BTC", "-9", DAY - H)]


def test_the_day_pnl_is_the_mark_to_market_identity_from_the_23_00_closes_to_the_cent():
    got = ct.day_pnl(FILLS, POSITIONS, {"BTC": D("100000")}, FUNDING, day_ms=DAY + 11 * H)
    #: BTC −95 from its 00:00 mark; AVAX −118 − fees 0.40 − funding 1.60 = −120; xyz +10; yesterday's funding not counted
    assert got["pnl"] == D("-205")
    line, realized, opened = ct.parts(got)
    assert (line, realized, opened) == (D("-205.00"), D("-120.00"), D("-85.00"))
    #: THE SPOT BUY COUNTS NOTHING: neither a dollar nor a trade
    assert hf.trades_opened_today(FILLS, DAY + 11 * H) == 2


def test_a_coin_held_at_00_00_without_its_23_00_close_fails_the_read_never_a_flat_mark():
    with pytest.raises(ct.Unread):
        ct.day_pnl(FILLS, POSITIONS, {}, FUNDING, day_ms=DAY + 11 * H)


def test_two_trades_the_open_from_zero_and_the_flip():
    fills = [fill("SOL", "B", "2", "100", DAY + H, "0"),           # opens from zero: a trade
             fill("SOL", "B", "1", "101", DAY + 2 * H, "2"),       # adds
             fill("SOL", "A", "1", "102", DAY + 3 * H, "3"),       # reduces
             fill("SOL", "A", "5", "103", DAY + 4 * H, "2", d="Long > Short")]   # carries through zero: a trade
    assert hf.trades_opened_today(fills, DAY + 5 * H) == 2


def test_the_card_line_and_its_info_add_up_to_the_cent_sp_uj_3():
    """SP-UJ-3: $10,000 of capital, 2 %; AVAX closed −$120, BTC open −$95: 2.15 %, « −$215.00 · 2.15% »."""
    fills = [fill("AVAX", "B", "10", "40", DAY + 2 * H, fee="0.2"),
             fill("AVAX", "A", "10", "28.2", DAY + 5 * H, "10", fee="0.2")]
    got = ct.day_pnl(fills, {"BTC": (D("0.1"), D("99050"))}, {"BTC": D("100000")}, [funding("AVAX", "-1.6", DAY + 4 * H)],
                     day_ms=DAY + 11 * H)
    line, realized, opened = ct.parts(got)
    assert (line, realized, opened) == (D("-215.00"), D("-120.00"), D("-95.00"))
    assert ct.loss_pct(got["pnl"], D("10000")) == D("2.15")
    assert ct.judge(D("2.15"), 1, {"day_loss_pct": D("2")}) == ct.DAY_LOSS


class Info:
    """Hyperliquid's `info`, strict: each body answered from the scene, every call counted with its weight."""

    def __init__(self, *, dexes=None, fills=(), funding=(), broken=()):
        self.calls, self.dexes = [], dexes if dexes is not None else {
            "": {"assetPositions": [{"position": {"coin": "BTC", "szi": "0.1", "positionValue": "9905"}}],
                 "marginSummary": {"accountValue": "9969.50"}, "withdrawable": "8789.50"},
            "xyz": {"assetPositions": [], "marginSummary": {"accountValue": "0"}}}
        self.fills, self.funding, self.broken, self.listed = list(fills), list(funding), set(broken), set()

    def __call__(self, body, weight):
        self.calls.append((body["type"], body.get("dex"), weight))
        if body["type"] == "perpDexs":
            return [None] + [{"name": d} for d in sorted(set(self.dexes) | self.broken | self.listed) if d]
        if body["type"] == "clearinghouseState":
            if body["dex"] in self.broken:
                raise OSError("dex unreachable")
            return self.dexes.get(body["dex"], {"assetPositions": [], "marginSummary": {"accountValue": "0"}})
        if body["type"] == "userFillsByTime":
            return [f for f in self.fills if f["time"] >= body["startTime"]]
        if body["type"] == "userFunding":
            return list(self.funding)
        raise AssertionError(body)


def _account(tmp_path, *, limits=({"at_ms": DAY - 3 * H, "day_loss_pct": "2", "trades_per_day": 3},), capital="10000"):
    folder = af.account_root(tmp_path, ADDR)
    folder.mkdir(parents=True, exist_ok=True)
    doc = {"spotting": {"limits": list(limits)}}
    if capital:
        doc.update(allocated_usd=capital, allocated_history=[{"at_ms": DAY - 10 * 24 * H, "usd": capital}])
    (folder / "profile.json").write_text(json.dumps(doc))
    return folder


def test_a_read_writes_one_line_with_the_day_loss_and_records_the_limit_reached(tmp_path):
    folder = _account(tmp_path)
    fills = [fill("AVAX", "B", "10", "40", DAY + 2 * H, fee="0.2"),
             fill("AVAX", "A", "10", "28.2", DAY + 5 * H, "10", fee="0.2")]
    info = Info(fills=fills, funding=[funding("AVAX", "-1.6", DAY + 4 * H)])
    line = ct.read(folder, ADDR, now_ms=DAY + 11 * H + 20 * MIN, info=info, mark_00=lambda c, s: D("100000"))
    assert line["ok"] and line["day_pnl_usd"] == "-215.00" and line["day_loss_pct"] == "2.15"
    assert line["realized_usd"] == "-120.00" and line["open_usd"] == "-95.00" and line["trades"] == 1
    assert line["reached"] == ct.DAY_LOSS and line["limits_effective"] == {"day_loss_pct": "2", "trades_per_day": 3}
    assert line["account_value_usd"] == "9969.50" and line["available_usd"] == "8789.50"
    assert ct.lines(folder, "2026-12-17") == [line]
    #: THE NEXT READ, NOTHING MOVED: positions only — no fills nor funding read again (AD-12's budget)
    info.calls.clear()
    ct.read(folder, ADDR, now_ms=DAY + 11 * H + 25 * MIN, info=info, mark_00=lambda c, s: D("100000"))
    assert [c[0] for c in info.calls] == ["clearinghouseState", "clearinghouseState"]


def test_a_dex_the_fills_name_unread_fails_the_read_and_judges_nothing(tmp_path):
    """SP-REQ-39 (AD-12): a position on a dex first named by today's fills is read in the same read; unread, the read
    is written failed — never its positions taken for flat."""
    folder = _account(tmp_path)
    info = Info(fills=[fill("flx:GOLD", "B", "1", "2000", DAY + H)], broken={"flx"})
    line = ct.read(folder, ADDR, now_ms=DAY + 2 * H, info=info, mark_00=lambda c, s: D("100000"))
    assert line["ok"] is False and line["reached"] is None and "flx" in line["why"]
    assert "day_pnl_usd" not in line
    #: NO SUCCESSFUL READ SINCE THE LIMIT WAS SET, 15 MINUTES AGO AND MORE: HELD (SP-REQ-48), never quiet
    assert ct.state(folder, DAY + 2 * H) == ct.HELD
    #: THE DEX READ AGAIN: ACTIVE ONCE MORE, BTC −$95 and the position on it +$5
    info.broken.clear()
    info.dexes["flx"] = {"assetPositions": [{"position": {"coin": "flx:GOLD", "szi": "1", "positionValue": "2005"}}],
                         "marginSummary": {"accountValue": "2005"}}
    again = ct.read(folder, ADDR, now_ms=DAY + 2 * H + MIN, info=info, mark_00=lambda c, s: D("100000"))
    assert again["ok"] and again["day_pnl_usd"] == "-90.00"
    assert ct.state(folder, DAY + 2 * H + MIN) == ct.ACTIVE


def test_the_trades_limit_is_reached_at_the_read_that_counts_the_third_trade(tmp_path):
    """SP-REQ-42: a 3 trades-per-day limit; the third trade's read reaches it."""
    folder = _account(tmp_path, limits=({"at_ms": DAY - H, "day_loss_pct": None, "trades_per_day": 3},))
    info = Info(dexes={"": {"assetPositions": [], "marginSummary": {"accountValue": "10000"}}},
                fills=[fill("ETH", "B", "1", "3000", DAY + H, fee="0"), fill("ETH", "A", "1", "3000", DAY + H + 1, "1"),
                       fill("SOL", "B", "1", "100", DAY + 2 * H), fill("SOL", "A", "1", "100", DAY + 2 * H + 1, "1")])
    first = ct.read(folder, ADDR, now_ms=DAY + 3 * H, info=info, mark_00=lambda c, s: None)
    assert first["trades"] == 2 and first["reached"] is None
    info.fills.append(fill("HYPE", "B", "1", "30", DAY + 4 * H))
    info.dexes[""] = {"assetPositions": [{"position": {"coin": "HYPE", "szi": "1", "positionValue": "30"}}],
                      "marginSummary": {"accountValue": "10000"}}
    third = ct.read(folder, ADDR, now_ms=DAY + 4 * H + MIN, info=info, mark_00=lambda c, s: None)
    assert third["trades"] == 3 and third["reached"] == ct.TRADES
    assert ct.state(folder, DAY + 23 * H) == ct.QUIET


# -- the limits ------------------------------------------------------------------------------------------------------

def test_a_lowered_limit_applies_at_once_a_raise_and_a_removal_from_the_next_00_00():
    """SP-REQ-46, SP-REQ-47 (AD-13): 2 % in force; lowered to 1 % at 14:00, at once; raised to 3 % at 17:00, from the
    next 00:00, its row « From 00:00 UTC » shown meanwhile; turned off, the same."""
    hist = [{"at_ms": DAY - H, "day_loss_pct": "2", "trades_per_day": None}]
    assert lm.effective(hist, DAY + 10 * H, DAY + 10 * H) == {"day_loss_pct": D("2")}
    hist.append({"at_ms": DAY + 14 * H, "day_loss_pct": "1", "trades_per_day": None})
    assert lm.effective(hist, DAY + 14 * H, DAY + 14 * H) == {"day_loss_pct": D("1")}
    hist.append({"at_ms": DAY + 17 * H, "day_loss_pct": "3", "trades_per_day": None})
    assert lm.effective(hist, DAY + 17 * H, DAY + 17 * H) == {"day_loss_pct": D("1")}
    assert lm.waiting(hist, DAY + 17 * H) == {"day_loss_pct": D("3")}
    nxt = DAY + 24 * H
    assert lm.effective(hist, nxt, nxt) == {"day_loss_pct": D("3")} and lm.waiting(hist, nxt) == {}
    hist.append({"at_ms": nxt + H, "day_loss_pct": None, "trades_per_day": None})
    assert lm.effective(hist, nxt + 2 * H, nxt + 2 * H) == {"day_loss_pct": D("3")}
    assert lm.waiting(hist, nxt + 2 * H) == {"day_loss_pct": None}
    assert lm.effective(hist, nxt + 24 * H, nxt + 24 * H) == {}


def test_the_capital_raised_counts_from_the_next_00_00_lowered_at_once():
    """SP-REQ-47, SP-REQ-46 (AD-12): the day loss stays a share of the 00:00 capital after a raise."""
    caps = [{"at_ms": DAY - 5 * H, "usd": "10000"}, {"at_ms": DAY + 17 * H, "usd": "20000"}]
    assert lm.capital_of_day(caps, DAY, DAY + 18 * H) == D("10000")
    assert lm.capital_of_day(caps, DAY + 24 * H, DAY + 25 * H) == D("20000")
    caps.append({"at_ms": DAY + 26 * H, "usd": "5000"})
    assert lm.capital_of_day(caps, DAY + 24 * H, DAY + 27 * H) == D("5000")


def test_each_change_is_appended_dated_and_a_daily_loss_limit_refused_without_capital(tmp_path):
    """SP-REQ-37 (AD-12): no capital, no daily loss limit — refused, nothing appended; SP-REQ-46 (AD-13): each limit and
    each capital typed appended with its time, never rewriting an earlier one."""
    with af.account(ADDR):
        with pytest.raises(ValueError, match="Trading capital not set"):
            profile.write_limit(tmp_path, "day_loss", "2", at_ms=DAY)
        assert not profile.profile_path(tmp_path).exists()
        profile.write_limit(tmp_path, "trades", "5", at_ms=DAY)
        profile.write_profile(tmp_path, "10000", at_ms=DAY + H)
        profile.write_limit(tmp_path, "day_loss", "2", at_ms=DAY + 2 * H)
        profile.write_profile(tmp_path, "12000", at_ms=DAY + 3 * H)
        profile.write_limit(tmp_path, "trades", None, at_ms=DAY + 4 * H)
        doc = json.loads(profile.profile_path(tmp_path).read_text())
    assert doc["spotting"]["limits"] == [
        {"at_ms": DAY, "day_loss_pct": None, "trades_per_day": 5},
        {"at_ms": DAY + 2 * H, "day_loss_pct": "2", "trades_per_day": 5},
        {"at_ms": DAY + 4 * H, "day_loss_pct": "2", "trades_per_day": None}]
    assert doc["allocated_history"] == [{"at_ms": DAY + H, "usd": "10000"}, {"at_ms": DAY + 3 * H, "usd": "12000"}]
    assert doc["allocated_usd"] == "12000"
    with af.account(ADDR), pytest.raises(ValueError):
        profile.write_limit(tmp_path, "trades", "2.5", at_ms=DAY + 5 * H)
    with af.account(ADDR), pytest.raises(ValueError):
        profile.write_limit(tmp_path, "day_loss", "101", at_ms=DAY + 5 * H)


# -- the adversarial review of S3 -----------------------------------------------------------------------------------

def test_a_capital_typed_by_a_release_without_history_is_the_one_in_force():
    """Finding 1: S2 wrote 10,000 in its history, S1 (served again by a rollback) wrote 2,000 alone; 2,000 holds,
    lowered at once."""
    doc = {"allocated_usd": "2000", "allocated_at": "2026-12-17T10:00:00Z",
           "allocated_history": [{"at_ms": DAY - 30 * H, "usd": "10000"}]}
    assert lm.capital_of_day(lm.capital_entries(doc), DAY + 11 * H, DAY + 11 * H) == D("2000")
    same = dict(doc, allocated_usd="10000", allocated_at="2026-12-15T18:00:00Z")
    assert lm.capital_entries(same) == [{"at_ms": DAY - 30 * H, "usd": "10000"}]


def test_a_position_on_a_dex_no_fill_names_is_read_never_flat(tmp_path):
    """Finding 2: held since yesterday on a dex today's fills never name; every listed dex is read."""
    folder = _account(tmp_path)
    info = Info()
    info.dexes["km"] = {"assetPositions": [{"position": {"coin": "km:US500", "szi": "1", "positionValue": "5900"}}],
                        "marginSummary": {"accountValue": "5900"}}
    line = ct.read(folder, ADDR, now_ms=DAY + H, info=info,
                   mark_00=lambda c, s: {"BTC": D("100000"), "km:US500": D("6000")}[c])
    assert line["ok"] and line["day_pnl_usd"] == "-195.00"                  # BTC −95, US500 −100
    info.broken.add("km")
    assert ct.read(folder, ADDR, now_ms=DAY + H + 5 * MIN, info=info, mark_00=lambda c, s: D(1))["ok"] is False


def test_changing_a_limit_already_set_never_lifts_a_hold(tmp_path):
    """Finding 3: reads failing for an hour, held; the limit lowered: still held, since when it was."""
    folder = _account(tmp_path)
    ct.read(folder, ADDR, now_ms=DAY + 13 * H, info=Info(dexes={"": {"assetPositions": [],
            "marginSummary": {"accountValue": "10000"}}}), mark_00=lambda c, s: None)
    doc = json.loads((folder / "profile.json").read_text())
    doc["spotting"]["limits"].append({"at_ms": DAY + 14 * H + 55 * MIN, "day_loss_pct": "1", "trades_per_day": 3})
    (folder / "profile.json").write_text(json.dumps(doc))
    v = ct.view(folder, DAY + 15 * H + 4 * MIN)
    assert v["state"] == ct.HELD and v["since"] == DAY + 13 * H + 15 * MIN
    #: A FIRST LIMIT, WHERE NONE WAS: waits for the job's first read
    fresh = _account(tmp_path / "b", limits=({"at_ms": DAY + 14 * H, "day_loss_pct": "2", "trades_per_day": None},))
    assert ct.state(fresh, DAY + 14 * H + 10 * MIN) == ct.ACTIVE
    assert ct.state(fresh, DAY + 14 * H + 16 * MIN) == ct.HELD


def test_a_fill_landing_during_the_read_fails_it_never_a_phantom_loss(tmp_path):
    """Review of S3, finding 1: flat at 00:00, 1 BTC bought between the positions' read and the fills'; never sized
    from 00:00 at the 23:00 close — the read fails, the next one counts it."""
    folder = _account(tmp_path)
    flat = {"assetPositions": [], "marginSummary": {"accountValue": "10000"}}
    long1 = {"assetPositions": [{"position": {"coin": "BTC", "szi": "1", "positionValue": "99700"}}],
             "marginSummary": {"accountValue": "10000"}}
    info = Info(dexes={"": flat})
    real = info.__call__

    def racing(body, weight):
        if body["type"] == "userFillsByTime":
            info.dexes[""] = long1
            info.fills.append(fill("BTC", "B", "1", "99700", DAY + 2 * H))
        return real(body, weight)
    line = ct.read(folder, ADDR, now_ms=DAY + 2 * H, info=racing, mark_00=lambda c, s: D("100000"))
    assert line["ok"] is False and "moved" in line["why"] and line["reached"] is None
    again = ct.read(folder, ADDR, now_ms=DAY + 2 * H + 5 * MIN, info=info, mark_00=lambda c, s: D("100000"))
    assert again["ok"] and again["day_pnl_usd"] == "0.00" and again["trades"] == 1


def test_an_auto_deleveraging_fill_is_a_perp_fill():
    """Finding 5: its direction says neither Long nor Short; its coin is a perp's."""
    adl = fill("BTC", "A", "0.05", "99000", DAY + H, "0.1", d="Auto-Deleveraging")
    assert ct.is_perp(adl) and not ct.is_perp(fill("@107", "B", "1", "1", DAY)) and not ct.is_perp(
        fill("PURR/USDC", "B", "1", "1", DAY)) and not ct.is_perp(fill("#90", "B", "10", "0.4", DAY, d="Buy"))
    got = ct.day_pnl([adl], {"BTC": (D("0.05"), D("99000"))}, {"BTC": D("100000")}, [], day_ms=DAY + 2 * H)
    assert got["pnl"] == D("-100")
