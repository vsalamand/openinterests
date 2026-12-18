"""ONE COUNT, ONE DAY (epic-pre-order-review, technical design 2.0.0, AD-66, AT-10; coach spine AD-53; coherence audit,
incoherence 3): « entries today » and « trades opened today » are two named functions of the ledger on the UTC day.
The audit's META day: opened at 09:00, added at 11:00 by one order filled twice, an order typed at 14:00 — two
entries before it (the review's « 3rd order today »), one trade opened, and Risk's card counts it with the same
function."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.app import history_figures as hf
from openinterests.spotting import counters as ct
from tests.test_spotting_counters import ADDR, Info, _account

H, MIN = 3_600_000, 60_000
DAY = int(datetime(2026, 12, 17, tzinfo=timezone.utc).timestamp() * 1000)


def fill(coin, side, sz, t, start="0", *, oid, px="10", d=None):
    signed = D(sz) if side == "B" else -D(sz)
    end = D(start) + signed
    direction = d or ("Buy" if coin.startswith("@") else
                      "Open Long" if end > 0 and D(start) >= 0 and signed > 0 else
                      "Open Short" if end < 0 and D(start) <= 0 and signed < 0 else
                      "Close Long" if D(start) > 0 else "Close Short")
    return {"coin": coin, "side": side, "sz": sz, "px": px, "time": t, "startPosition": start, "dir": direction,
            "fee": "0", "oid": oid, "tid": f"{coin}-{t}-{sz}"}


#: THE AUDIT'S META DAY: opened 09:00; added 11:00 by one order filled in two parts; yesterday's SOL trade is not today's
META_DAY = [fill("SOL", "B", "1", DAY - 2 * H, oid=1),
            fill("META", "B", "10", DAY + 9 * H, oid=2),
            fill("META", "B", "3", DAY + 11 * H, "10", oid=3),
            fill("META", "B", "2", DAY + 11 * H + 1, "13", oid=3)]
AT_14 = DAY + 14 * H


def test_the_audit_s_meta_day_two_entries_one_trade_opened():
    assert hf.entries_today(META_DAY, "META", AT_14) == 2
    assert hf.trades_opened_today(META_DAY, AT_14) == 1


def test_an_entry_opens_or_grows_a_position_a_close_is_none_a_flip_opens_one():
    fills = [fill("ETH", "A", "2", DAY + H, oid=10),                      # opens a short: an entry, a trade
             fill("ETH", "A", "1", DAY + 2 * H, "-2", oid=11),            # grows it: an entry
             fill("ETH", "B", "1", DAY + 3 * H, "-3", oid=12),            # reduces: no entry
             fill("ETH", "B", "4", DAY + 4 * H, "-2", oid=13, d="Short > Long"),  # through zero: an entry, a trade
             fill("ETH", "A", "2", DAY + 5 * H, "2", oid=14),             # closes: nothing
             fill("BTC", "B", "1", DAY + 6 * H, oid=15),                  # another market: a trade, not an ETH entry
             fill("@107", "B", "100", DAY + 7 * H, oid=16)]               # spot: neither
    assert hf.entries_today(fills, "ETH", DAY + 8 * H) == 3
    assert hf.trades_opened_today(fills, DAY + 8 * H) == 3


def test_the_day_is_the_utc_day_of_the_instant_given():
    tomorrow = DAY + 24 * H + H
    assert hf.entries_today(META_DAY, "META", tomorrow) == 0
    assert hf.trades_opened_today(META_DAY, tomorrow) == 0
    assert hf.trades_opened_today(META_DAY, DAY - H) == 1               # yesterday: SOL's


def test_risk_s_card_counts_the_trades_opened_with_the_ledger_s_function(tmp_path, monkeypatch):
    """Risk's « Trades per day » (the day counters' line) is `history_figures.trades_opened_today`, not a second rule."""
    folder = _account(tmp_path, limits=({"at_ms": DAY - H, "day_loss_pct": None, "trades_per_day": 5},))
    today = [f for f in META_DAY if f["time"] >= DAY]
    info = Info(dexes={"": {"assetPositions": [{"position": {"coin": "META", "szi": "15", "positionValue": "150"}}],
                            "marginSummary": {"accountValue": "10000"}}}, fills=today)
    calls = []
    real = hf.trades_opened_today

    def spy(fills, day_ms):
        calls.append(day_ms)
        return real(fills, day_ms)
    monkeypatch.setattr(hf, "trades_opened_today", spy)
    line = ct.read(folder, ADDR, now_ms=AT_14, info=info, mark_00=lambda c, s: None)
    assert line["ok"] and line["trades"] == 1 and calls == [AT_14]
