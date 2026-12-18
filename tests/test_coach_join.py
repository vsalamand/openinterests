"""EACH REVIEWED ENTRY ON ITS TRADE'S ROW (epic-pre-order-review PO-REQ-87; coach spine AD-54, AD-58; technical design
2.2.0, AD-76; `coach.join`): joined at every insights pass from the account's files — its journaled entries, its review
records, the kept order history —, by cloid then oid, to the trade the entry opens or grows; « not read » kept apart
from « not reviewed »."""
from __future__ import annotations

import json

from openinterests.account import files as af, insights as I
from openinterests.coach import join as J
from tests.test_history_insights import A, H, NET, NOW, T, Hyperliquid, entry_order, fill, long_trade, run

M = 60_000


def drawn(t_ms, coin="BTC", side="long", fired=("I1",), ran=("I3",), shown=None, horizon="swing", alert=None):
    facts = [{"id": f, "applicable": True, "read": True, "fired": True, "colour": "amber"} for f in fired]
    facts += [{"id": f, "applicable": True, "read": True, "fired": False, "colour": None} for f in ran]
    facts += [{"id": "G1", "applicable": False, "read": True, "fired": False, "colour": None}]
    rows = shown if shown is not None else [{"id": f, "left": "x", "right": "y", "colour": "amber"} for f in fired]
    return {"kind": "drawn", "v": 1, "t_ms": t_ms, "coin": coin, "alert_id": alert, "catalogue": "v0002",
            "horizon": {"value": horizon, "reason": "default"}, "ticket": {"side": side, "type": "market"},
            "facts": facts, "shown": rows, "session": None, "hash": "h"}


def records(folder, lines) -> None:
    for x in lines:
        p = folder / "preorder" / f"reviews-{J.month(x['t_ms'])}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a") as f:
            f.write(json.dumps(x) + "\n")


def journaled(path, entries) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"journal": {f"{e['coin']}@{e['at']}": e for e in entries}}))


def entry(at, cloid, coin="BTC", long=True):
    return {"coin": coin, "at": at, "long": long, "cloid": cloid}


def with_cloid(rows, cloid):
    return [dict(r, order=dict(r["order"], cloid=cloid)) for r in rows]


def trades_rows(fills):
    trades = I.trades_of(fills, [])
    return trades, I.kept_trades(trades)


def joined(tmp_path, fills, entries, lines, orders, *, previous=None, kept=None, now_ms=NOW, read_ms=None):
    folder, trading = tmp_path / "acct", tmp_path / "acct" / "trading.json"
    records(folder, lines)
    journaled(trading, entries)
    trades, rows = trades_rows(fills)
    return J.run(folder, trading, orders, trades, rows, previous, kept or {}, now_ms,
                 orders_read_ms=read_ms if read_ms is not None else now_ms)


# -- a reviewed entry, an add, a reversal ----------------------------------------------------------------------------

def test_a_reviewed_entry_lands_on_the_trade_its_order_opened_with_its_press_state(tmp_path):
    """The entry's state at the press (the last drawn line before its send, on its side) on the trade whose fill
    carries the oid the kept union gives its cloid; the facts fired, shown, ran, the horizon and the alert kept."""
    fills = long_trade(T, oid=11)
    lines = [drawn(T - 20_000, fired=("I2",)), drawn(T - 5_000, fired=("I1", "D7"), alert="ab" * 8)]
    rows, kept, said = joined(tmp_path, fills, [entry(T - 1_000, "c1")], lines, with_cloid(entry_order(11, T - 900), "c1"))
    assert [r["review"] for r in rows] == [J.REVIEWED]
    (it,) = rows[0]["reviews"]
    assert (it["cloid"], it["oids"], it["drawn_t_ms"], it["fired"], it["shown"], it["ran"]) == (
        "c1", [11], T - 5_000, ["D7", "I1"], ["I1", "D7"], ["I3"])
    assert (it["horizon"], it["alert_id"], it["catalogue"]) == ("swing", "ab" * 8, "v0002")
    assert J.dimensions(rows[0]) == {"flags": ["D7", "I1"], "planned": "swing", "alert": J.ALERT}
    assert said["reviewed"] == 1 and kept["c1"]["item"]["oids"] == [11]


def test_a_limit_modified_under_its_cloid_joins_the_trade_its_new_oid_filled(tmp_path):
    """Hyperliquid gives a modified order a new oid under the same cloid (`batchModify`): every oid the cloid named is
    kept, brought up at each pass that reads the union — never the first one frozen."""
    fills = long_trade(T + 2 * H, oid=101)
    first, kept, _s = joined(tmp_path, fills[:0], [entry(T - 1_000, "c1")], [drawn(T - 5_000)],
                             with_cloid(entry_order(100, T - 900), "c1"))
    assert kept["c1"]["item"]["oids"] == [100]
    orders = with_cloid(entry_order(100, T - 900) + entry_order(101, T + H), "c1")
    rows, kept, _s = joined(tmp_path, fills, [entry(T - 1_000, "c1")], [], orders, previous=first, kept=kept)
    assert rows[0]["review"] == J.REVIEWED and kept["c1"]["item"]["oids"] == [100, 101]
    #: the union unread at the pass after its fill: « not read », never « not reviewed » — the old oid filled nothing
    rows, _k, _s = joined(tmp_path, fills, [entry(T - 1_000, "c1")], [], None, previous=first,
                          kept={"c1": dict(kept["c1"], item=dict(kept["c1"]["item"], oids=[100]))})
    assert rows[0]["review"] == J.NOT_READ


def test_a_press_state_more_than_two_days_old_is_another_ticket_s_a_ticket_left_open_70_minutes_its_own(tmp_path):
    fills = long_trade(T, oid=11)
    rows, kept, _s = joined(tmp_path, fills, [entry(T - 1_000, "c1")], [drawn(T - 3 * 86_400_000)],
                            with_cloid(entry_order(11, T - 900), "c1"))
    assert rows[0]["review"] == J.NOT_REVIEWED and kept["c1"]["item"] is None
    rows, _k, _s = joined(tmp_path / "b", fills, [entry(T - 1_000, "c1")], [drawn(T - 70 * 60_000)],
                          with_cloid(entry_order(11, T - 900), "c1"))
    assert rows[0]["review"] == J.REVIEWED


def test_an_entry_looked_at_long_ago_keeps_its_review_on_its_row(tmp_path):
    fills = long_trade(T, oid=11)
    first, kept, _s = joined(tmp_path, fills, [entry(T - 1_000, "c1")], [drawn(T - 5_000)],
                             with_cloid(entry_order(11, T - 900), "c1"))
    rows, kept, _s = joined(tmp_path, fills, [], [], with_cloid(entry_order(11, T - 900), "c1"), previous=first,
                            kept=kept, now_ms=T + 500 * 86_400_000)
    assert rows[0]["review"] == J.REVIEWED and "c1" in kept


def test_a_review_drawn_the_minute_before_the_month_turned_is_read_with_the_entry_after_it(tmp_path):
    from datetime import datetime, timezone
    turn = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp() * 1000)
    fills = long_trade(turn + 60_000, oid=11)
    rows, _k, _s = joined(tmp_path, fills, [entry(turn + 30_000, "c1")], [drawn(turn - 120_000)],
                          with_cloid(entry_order(11, turn + 31_000), "c1"), now_ms=turn + 2 * H)
    assert rows[0]["review"] == J.REVIEWED and rows[0]["reviews"][0]["drawn_t_ms"] == turn - 120_000


def test_the_journaled_entries_unreadable_every_trade_no_kept_item_joins_is_not_read_never_not_reviewed(tmp_path):
    fills = long_trade(T, oid=11) + long_trade(T + 5 * H, oid=21)
    first, kept, _s = joined(tmp_path, fills, [entry(T - 1_000, "c1")], [drawn(T - 5_000)],
                             with_cloid(entry_order(11, T - 900), "c1"))
    (tmp_path / "acct" / "trading.json").write_text("{")
    trades, rows = trades_rows(fills)
    got, _k, said = J.run(tmp_path / "acct", tmp_path / "acct" / "trading.json", [], trades, rows, first, kept, NOW)
    assert [r["review"] for r in got] == [J.REVIEWED, J.NOT_READ] and said["entries"] is None


def test_i2_s_band_is_kept_never_its_displayed_colour(tmp_path):
    line = drawn(T - 5_000, fired=())
    line["facts"].append({"id": "I2", "applicable": True, "read": True, "fired": True, "colour": "red",
                          "values": {"band": "amber"}})
    rows, _k, _s = joined(tmp_path, long_trade(T, oid=11), [entry(T - 1_000, "c1")], [line],
                          with_cloid(entry_order(11, T - 900), "c1"))
    assert rows[0]["reviews"][0]["colours"] == {"I2": "amber"}


def test_an_add_joins_the_same_trade_one_item_per_reviewed_entry(tmp_path):
    fills = [fill(T, "B", "1", "0", "100", oid=11, tid=1), fill(T + H, "B", "1", "1", "102", oid=13, tid=2),
             fill(T + 2 * H, "A", "2", "2", "110", oid=15, pnl="18", tid=3)]
    lines = [drawn(T - 5_000, fired=("I1",)), drawn(T + H - 5_000, fired=("Y1",), horizon="intraday")]
    orders = with_cloid(entry_order(11, T - 900), "c1") + with_cloid(entry_order(13, T + H - 900), "c2")
    rows, _k, _s = joined(tmp_path, fills, [entry(T - 1_000, "c1"), entry(T + H - 1_000, "c2")], lines, orders)
    assert [it["cloid"] for it in rows[0]["reviews"]] == ["c1", "c2"] and rows[0]["entries"] == 2
    assert J.dimensions(rows[0]) == {"flags": ["I1", "Y1"], "planned": "swing", "alert": J.NO_ALERT}


def test_a_reversal_s_review_goes_to_the_trade_it_opens_never_the_one_it_closes(tmp_path):
    """A short sold through a long: its fill closes the long and opens the short (two trades); its review is the
    short's only."""
    fills = [fill(T, "B", "1", "0", "100", oid=11, tid=1), fill(T + H, "A", "2", "1", "110", oid=13, pnl="10", tid=2),
             fill(T + 2 * H, "B", "1", "-1", "105", oid=15, pnl="5", tid=3)]
    lines = [drawn(T + H - 5_000, side="short", fired=("D7",))]
    orders = with_cloid(entry_order(13, T + H - 900, side="A"), "c3")
    rows, _k, _s = joined(tmp_path, fills, [entry(T + H - 1_000, "c3", long=False)], lines, orders)
    by_side = {r["side"]: r for r in rows}
    assert by_side["Short"]["review"] == J.REVIEWED and [it["cloid"] for it in by_side["Short"]["reviews"]] == ["c3"]
    assert by_side["Long"]["review"] == J.NOT_REVIEWED and by_side["Long"]["reviews"] == []


# -- not reviewed, not read ------------------------------------------------------------------------------------------

def test_an_entry_without_a_drawn_line_and_a_trade_opened_outside_the_app_are_not_reviewed_never_nothing_flagged(tmp_path):
    fills = long_trade(T, oid=11) + long_trade(T + 5 * H, oid=21)
    orders = with_cloid(entry_order(11, T - 900), "c1")
    rows, kept, _s = joined(tmp_path, fills, [entry(T - 1_000, "c1")], [], orders, now_ms=NOW)
    assert [r["review"] for r in rows] == [J.NOT_REVIEWED, J.NOT_REVIEWED] and kept["c1"]["item"] is None
    assert all(J.dimensions(r) is None for r in rows)


def test_the_union_unread_the_trades_a_reviewed_entry_may_be_are_not_read_and_keep_their_previous_items(tmp_path):
    fills = long_trade(T, oid=11) + long_trade(T + 30 * H, oid=21) + long_trade(T, oid=31, coin="ETH")
    lines = [drawn(T - 5_000)]
    tmp = tmp_path
    first, kept, _s = joined(tmp, fills, [entry(T - 1_000, "c1")], lines, with_cloid(entry_order(11, T - 900), "c1"))
    #: the item lost its oid (a pass before the union held it): the BTC trades from the entry's week « not read »
    kept["c1"]["item"]["oids"] = []
    rows, _k, said = joined(tmp, fills, [entry(T - 1_000, "c1")], [], None, previous=first, kept=kept)
    state = {(r["coin"], r["closed_ms"]): r for r in rows}
    btc = state[("BTC", T + H)]
    assert btc["review"] == J.NOT_READ and [it["cloid"] for it in btc["reviews"]] == ["c1"]
    assert state[("BTC", T + 31 * H)]["review"] == J.NOT_READ and J.dimensions(btc) is None
    assert state[("ETH", T + H)]["review"] == J.NOT_REVIEWED
    assert said["not_read"] == 2 and said["orders"] is False


def test_a_cloid_the_union_still_lacks_ten_minutes_on_placed_no_order_and_reads_nothing(tmp_path):
    fills = long_trade(T, oid=11)
    rows, kept, _s = joined(tmp_path, fills, [entry(T - 1_000, "c9")], [drawn(T - 5_000)], [], read_ms=T)
    assert rows[0]["review"] == J.NOT_READ                                  # read too soon: it may be on its way
    rows, kept, _s = joined(tmp_path / "later", fills, [entry(T - 1_000, "c9")], [drawn(T - 5_000)], [],
                            read_ms=T + 11 * M)
    assert rows[0]["review"] == J.NOT_REVIEWED and kept["c9"]["item"]["absent"] is True


def test_an_entry_gone_from_the_journal_s_last_64_keeps_its_item_and_its_months_are_not_read_again(tmp_path, monkeypatch):
    fills = long_trade(T, oid=11)
    tmp = tmp_path
    first, kept, _s = joined(tmp, fills, [entry(T - 1_000, "c1")], [drawn(T - 5_000)],
                             with_cloid(entry_order(11, T - 900), "c1"))
    monkeypatch.setattr(J, "read_lines", lambda *a: (_ for _ in ()).throw(AssertionError("read again")))
    rows, kept2, _s = joined(tmp, fills, [], [], with_cloid(entry_order(11, T - 900), "c1"), previous=first, kept=kept)
    assert rows[0]["review"] == J.REVIEWED and rows[0]["reviews"] == first[0]["reviews"] and kept2 == kept


def test_an_entry_looked_at_within_five_minutes_of_its_send_is_looked_at_again(tmp_path):
    fills = long_trade(T, oid=11)
    tmp = tmp_path
    orders = with_cloid(entry_order(11, T - 900), "c1")
    _r, kept, _s = joined(tmp, fills, [entry(T - 1_000, "c1")], [], orders, now_ms=T + M)
    assert kept["c1"]["item"] is None
    rows, kept, _s = joined(tmp, fills, [entry(T - 1_000, "c1")], [drawn(T - 5_000)], orders, kept=kept,
                            now_ms=T + 10 * M)
    assert rows[0]["review"] == J.REVIEWED


def test_journaled_entries_read_as_the_relay_keeps_them_unreadable_never_none(tmp_path):
    p = tmp_path / "trading.json"
    assert J.read_entries(p) == []
    p.write_text(json.dumps({"journal": {"BTC@5": {"at": 5, "long": True, "cloid": "c1", "coin": "BTC"}},
                             "opened": {"ETH": {"at": 9, "long": False, "cloid": "c2"}}}))
    assert [(e["coin"], e["cloid"]) for e in J.read_entries(p)] == [("BTC", "c1"), ("ETH", "c2")]
    p.write_text("{")
    assert J.read_entries(p) is None


# -- through the history's pass ----------------------------------------------------------------------------------------

def test_every_insights_pass_joins_the_reviews_its_s1_figures_unchanged(tmp_path):
    """The pass's rows carry `reviews` and `review`; their S1 keys and figures are those of a pass without any record."""
    fills = long_trade(T, oid=11)
    hl = Hyperliquid()
    hl.fills[A] = fills
    hl.orders[A] = with_cloid(entry_order(11, T - 900), "c1")
    bare = run(tmp_path / "bare", hl)
    with af.account(A):
        folder = I.AH.folder(tmp_path / "with", NET)
        records(folder, [drawn(T - 5_000)])
        journaled(af.account_root(tmp_path / "with", A, NET) / J.TRADING_FILE, [entry(T - 1_000, "c1")])
    got = run(tmp_path / "with", hl)
    (row,) = got["trades"]
    assert row["review"] == J.REVIEWED and row["reviews"][0]["fired"] == ["I1"]
    assert {k: v for k, v in row.items() if k not in ("reviews", "review")} == {
        k: v for k, v in bare["trades"][0].items() if k not in ("reviews", "review")}
    assert got["latest"] == {**bare["latest"]} and got["last"]["reviews"]["reviewed"] == 1
    assert bare["trades"][0]["review"] == J.NOT_REVIEWED


def test_a_join_that_fails_keeps_the_previous_items_every_row_not_read(tmp_path, monkeypatch):
    fills = long_trade(T, oid=11)
    hl = Hyperliquid()
    hl.fills[A] = fills
    hl.orders[A] = with_cloid(entry_order(11, T - 900), "c1")
    with af.account(A):
        records(I.AH.folder(tmp_path, NET), [drawn(T - 5_000)])
        journaled(af.account_root(tmp_path, A, NET) / J.TRADING_FILE, [entry(T - 1_000, "c1")])
    first = run(tmp_path, hl)
    monkeypatch.setattr(J, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
    hl.fills[A] = fills + long_trade(T + 10 * H, oid=21)
    got = run(tmp_path, hl, now_ms=NOW + 2 * M)
    assert [r["review"] for r in got["trades"]] == [J.NOT_READ, J.NOT_READ]
    assert got["trades"][0]["reviews"] == first["trades"][0]["reviews"] and "error" in got["last"]["reviews"]
    assert got["latest"]["all"]["trades"] == 2

