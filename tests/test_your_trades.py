"""YOUR TRADES (epic history report, S3; `app.your_trades`): the account's history record drawn on Portfolio, the asset
page and the Trade journal as the validated mock-ups of round 12 draw it. One test per row of the story's I/O matrix,
on synthetic records built as the pass builds them (`account.profiles.report`, `account.insights.kept_trades`); the
browser's side in `test_your_trades_browser`."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from decimal import Decimal as D
from html.parser import HTMLParser
from types import SimpleNamespace

import pytest

from openinterests.account import files as af, history as AH, insights as I, profiles as P
from openinterests.app import portfolio_page as pf, ui, web_decide, your_trades as Y
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam, the asset page's scene

A = "0x" + "c3" * 20
NET = "testnet"
H = 3_600_000


def ms(y, m, d, h=12):
    return int(datetime(y, m, d, h, tzinfo=timezone.utc).timestamp() * 1000)


#: « NOW », JANUARY 2027: the last full month is December 2026
NOW = ms(2027, 1, 5)


def trade(coin, side, closed, net, *, stop=I.NOT_KNOWN, r=None, hold="Under 1h", hour="Opened 08–13 UTC",
          daily="No 1D trend", prior="Away from levels", funding="No funding paid", h4=None):
    opened = closed - H
    values = {"market": coin, "side": "Longs" if side == "Long" else "Shorts", "hold": hold, "hour": hour,
              "weekend": "Weekday", "size": None, "added": "No adds to losers", "daily": daily, "h4": h4,
              "prior": prior, "funding": funding}
    return {"k": f"{coin}@{opened}-{closed}", "coin": coin, "side": side, "closed_ms": closed, "net": D(net),
            "stop": stop, "r": None if r is None else D(r), "values": values}


def record(ts, *, profiles=True, gone=(), covered=0, status=I.COMPLETE, complete_from_ms=None, r_read=True):
    """A RECORD AS THE PASS WRITES IT, through JSON: S1's trades and results, S2's profiles (`profiles.report`)."""
    ts = sorted(ts, key=lambda t: t["closed_ms"])
    rows = [{"key": t["k"], "values": t["values"], "net": t["net"], "closed_ms": t["closed_ms"], "r": t["r"]}
            for t in ts]
    rec = {"last": {"status": status, "results": {"all": {
        "dollars": str(sum((t["net"] for t in ts), D(0))), "trades": len(ts), "won": sum(1 for t in ts if t["net"] > 0),
        "r": str(sum((t["r"] for t in ts if t["stop"] == I.STOP_KNOWN and t["r"] is not None), D(0))),
        "r_trades": sum(1 for t in ts if t["stop"] == I.STOP_KNOWN and t["r"] is not None)},
        "complete_from_ms": complete_from_ms}},
        "trades": [{"k": t["k"], "coin": t["coin"], "side": t["side"], "closed_ms": t["closed_ms"], "net": str(t["net"]),
                    "stop": t["stop"], "r": None if t["r"] is None else str(t["r"])} for t in ts]}
    if profiles:
        rep = P.report(rows, r_read=r_read)

        def kept(p):
            return dict(p, dollars=str(p["dollars"]), r=None if p["r"] is None else str(p["r"]))
        lost = [t for t in ts if t["k"] in gone]
        rec["profiles"] = {
            "tried": rep["tried"], "r_shown": rep["r_shown"], "costs": [kept(p) for p in rep["costs"]],
            "pays": [kept(p) for p in rep["pays"]],
            "per_trade": {t["k"]: {"values": t["values"], "names": P.names(t["values"]), "two": P.two(t["values"])}
                          for t in ts},
            "one_percent": {"losing": sum(1 for t in ts if t["net"] < 0), "covered": covered, "gone": len(lost),
                            "dollars": str(sum((t["net"] for t in lost), D(0))), "trades": [t["k"] for t in lost],
                            "pending": 0}}
    return json.loads(json.dumps(rec, default=str))


def karim(n=4):
    """HR-UJ-2: Karim's trades, oldest first."""
    return [trade("ETH", "Long", ms(2026, 12, 8), "-64.00", daily="Against 1D trend", funding="Paying funding"),
            trade("SOL", "Long", ms(2026, 12, 10), "-186.00", daily="With 1D trend", prior="Near prior high",
                  hour="Opened 00–08 UTC"),
            trade("BTC", "Long", ms(2026, 12, 11), "38.00", daily="With 1D trend", prior="Near prior low"),
            trade("ETH", "Short", ms(2026, 12, 14), "80.00", hold="1–24h")][:n]


def many(n=12, *, month=(2026, 12), stop=I.NOT_KNOWN, r=None, start=(2026, 10, 1)):
    """`n` trades a day apart, alternately lost and won, those from the 10th in `month`."""
    out = []
    for i in range(n):
        at = ms(*start) + i * 24 * H if i < 9 else ms(*month, 1 + i - 9)
        out.append(trade("AVAX" if i % 4 == 0 else "BTC", "Long" if i % 3 else "Short", at,
                         "-30.00" if i % 2 else "45.50", stop=stop, r=r if stop == I.STOP_KNOWN else None,
                         hold="Under 1h" if i % 2 else "1–24h", hour="Opened 13–21 UTC" if i % 3 else "Opened 08–13 UTC"))
    return out


class Text(HTMLParser):
    """Every text node and every ⓘ's text of a piece of HTML."""

    def __init__(self):
        super().__init__()
        self.texts = []

    def handle_starttag(self, tag, attrs):
        tip = dict(attrs).get("data-tip")
        if tip:
            self.texts.append(tip)

    def handle_data(self, data):
        if data.strip():
            self.texts.append(data.strip())


def texts(html: str) -> list:
    p = Text()
    p.feed(html)
    return p.texts


def line(html: str) -> str:
    """What a piece of HTML says, its parts a space apart."""
    return " ".join(re.sub(r"<[^>]+>", "", html).split())


def tiles(html: str) -> dict:
    """`{data-t: the tile's HTML}`."""
    return dict(re.findall(r'<a class="ytc" href="[^"]*" data-t="([^"]+)">(.*?)</a>', html, re.S))


# -- HR-REQ-90: the first read running ---------------------------------------------------------------------------------

def test_no_record_or_one_without_its_trades_two_tiles_loading_at_their_final_height_no_figure():
    for rec in (None, {"last": {"status": I.COMPLETE, "results": {}}}, {"last": {"status": I.PARTIAL}}):
        got = Y.block(rec, now_ms=NOW)
        assert got.count('class="ytc" aria-busy="true"') == 2 and "oi-sk" in got and "$" not in got
        assert texts(got) == ["Your trades"]
        assert Y.asset_tile(rec, "AVAX") == "" and Y.filters_html(rec, now_ms=NOW) == ""


def test_the_trader_s_minute_render_which_starts_no_pass_shows_no_loading_block(tmp_path):
    with af.account(A):
        assert pf.yours(tmp_path, A, now_ms=NOW, due=False, net=NET) == ("", "")
        assert "oi-sk" in pf.yours(tmp_path, A, now_ms=NOW, due=True, net=NET)[0]
    assert pf.yours(tmp_path, A, now_ms=NOW, due=True, net=NET) == ("", "")     # no account named: none


# -- HR-REQ-117: the tiles before the lists ------------------------------------------------------------------------------

def test_trades_recorded_profiles_pending_the_account_tiles_and_the_period_line_no_list_yet():
    got = Y.block(record(karim(), profiles=False), now_ms=NOW)
    assert "All trades" in got and line(got).endswith("8 Dec 2026 to 14 Dec 2026 3 markets")
    assert "What costs" not in got and "What pays" not in got and "<h2>Trades" not in got


def test_no_stop_under_ten_trades_is_said_before_the_profiles_are_written():
    ts = karim()
    ts[0]["stop"] = ts[1]["stop"] = I.WITHOUT_STOP
    for profiles in (True, False):
        got = Y.block(record(ts, profiles=profiles), now_ms=NOW)
        assert '<section class="yl yap"' in got and "−$250.00" in got[got.index('<section class="yl yap"'):], profiles


def test_a_phone_s_trade_says_its_day_its_entry_and_exit_and_its_r():
    ts = karim(3)
    ts[0].update(stop=I.WITHOUT_STOP)
    ts[1].update(stop=I.STOP_KNOWN, r=D("-1.02"))
    closed = [{"coin": t["coin"], "closed_ms": t["closed_ms"], "entry": D("2000"), "exit": D("1950.5")} for t in ts[:2]]
    got = Y.block(record(ts), now_ms=NOW, closed=closed)
    rows = re.findall(r'<a class="yr tr".*?</a>', got)
    assert [re.search(r'class="ee">(.*?)</span>', x).group(1) for x in rows] == [
        '<i class="na">N/A</i>', "$2,000.0 → $1,950.5", "$2,000.0 → $1,950.5"]
    assert [re.search(r'class="tr2">(.*?)</span>', x).group(1) for x in rows] == [
        '<i class="na">N/A</i>', '<i class="neg">−1.02R</i>', "No stop"]


# -- HR-REQ-78, HR-REQ-77: an empty wallet, then a trade closes ----------------------------------------------------------

def test_no_trade_no_block_then_the_block_once_a_trade_is_recorded():
    rec = record([])
    assert Y.block(rec, now_ms=NOW) == "" and Y.filters(rec, now_ms=NOW) == {} and Y.asset_tile(rec, "ETH") == ""
    assert "Your trades" in Y.block(record(karim(1)), now_ms=NOW)


# -- HR-REQ-80: the history not read ------------------------------------------------------------------------------------

def test_the_history_not_read_no_block_no_asset_tile_no_journal_filter_whatever_an_older_pass_kept():
    rec = record(karim())
    rec["last"] = {"status": I.NOT_READ, "reads": {"fills": {"ok": False, "reason": "OSError: down"}}}
    assert Y.block(rec, now_ms=NOW) == "" and Y.asset_tile(rec, "ETH") == ""
    assert Y.filters(rec, now_ms=NOW) == {} and Y.filters_html(rec, now_ms=NOW) == ""


# -- HR-REQ-92: one trade --------------------------------------------------------------------------------------------------

def test_one_trade_its_row_alone_then_one_trade_and_its_date():
    got = Y.block(record(karim(1)), now_ms=NOW)
    assert texts(got) == ["Your trades", "ETH", "Long", "Against 1D trend, away from levels", "8 Dec", "N/A", "−$64.00", "N/A",
                          "1 trade", "8 Dec 2026"]
    assert "All trades" not in got and "What costs" not in got and 'href="portfolio/journal/"' in got


# -- HR-REQ-87, HR-REQ-79, HR-REQ-91, HR-REQ-114: 2 to 9 trades --------------------------------------------------------

def test_four_trades_all_trades_the_lists_few_trades_then_the_trades_newest_first_no_last_month():
    got = Y.block(record(karim()), now_ms=ms(2027, 1, 5))
    t = tiles(got)
    assert list(t) == ["all"] and texts(t["all"]) == ["All trades", "−$132.00", "4 trades", "2 wins"]
    assert got.index("What costs") < got.index("What pays") < got.index("<h2>Trades") < got.index("8 Dec 2026 to")
    trades_part = got[got.index("<h2>Trades"):]
    assert [x for x in texts(trades_part) if re.fullmatch(r"\d+ Dec", x)] == ["14 Dec", "11 Dec", "10 Dec", "8 Dec"]
    assert "No 1D trend, away from levels" in trades_part         # HR-REQ-114: 1D trend, then the prior level
    rows = re.findall(r'<a class="yr[^"]*" href="[^"]*f=p-.*?</a>', got, re.S)
    assert rows and all("few trades" in x for x in rows)
    assert "month" not in tiles(got)


# -- HR-REQ-88, HR-REQ-99: ten trades and the last full month -------------------------------------------------------------

def test_from_ten_trades_last_month_the_last_full_utc_month_opening_the_journal_on_it_none_when_it_is_empty():
    ts = many(12)
    got = Y.block(record(ts), now_ms=NOW)
    t = tiles(got)
    assert list(t) == ["month", "all"]
    #: SAID BY WHAT IT IS (pre-order review PRD, revision 4, slice 0): the trades closed in December, never « Last month »
    #: beside the month end's last 30 trades
    assert texts(t["month"]) == ["December", "−$14.50", "3 trades", "1 win"]
    assert 'href="portfolio/journal/?f=m-2026-12"' in got
    assert "month" not in tiles(Y.block(record(ts), now_ms=ms(2027, 3, 5)))      # February 2027 holds no trade


def test_all_trades_shows_the_recorded_total_never_the_sum_of_the_rounded_nets():
    rec = record(karim())
    rec["last"]["results"]["all"]["dollars"] = "-132.01"             # S1's figure, a cent from the rows' sum
    assert texts(tiles(Y.block(rec, now_ms=NOW))["all"])[1] == "−$132.01"


def test_all_trades_r_is_the_recorded_r_never_the_sum_of_the_rounded_r():
    ts = [trade("AVAX", "Long", ms(2026, 12, 1 + i), "10.00", stop=I.STOP_KNOWN, r="0.34") for i in range(3)]
    rec = record(ts)
    rec["last"]["results"]["all"].update(r="1.00", r_trades=3)        # 3 × 0.335 summed exactly, rounded once
    got = tiles(Y.block(rec, now_ms=NOW))["all"]
    assert "+1.00R 3 with stop" in line(got) and "1.02" not in got


# -- HR-REQ-55, HR-REQ-116: list lengths -----------------------------------------------------------------------------------

def _profiles(n, sign):
    return [{"key": [["market", f"C{i}"]], "values": {"market": f"C{i}"}, "name": f"C{i}", "trades": [], "n": 2,
             "won": 0 if sign < 0 else 2, "dollars": str(sign * (100 - i)), "r": None, "r_trades": None,
             "mark": "few trades"} for i in range(n)]


def test_five_rows_by_dollars_then_show_all_n_none_under_an_empty_list():
    rec = record(karim())
    #: WHATEVER THEIR ORDER IN THE RECORD (framing 107): the largest first
    rec["profiles"].update(costs=_profiles(7, -1)[::-1], pays=[])
    got = Y.block(rec, now_ms=NOW)
    costs = got[got.index("What costs"):got.index("What pays")]
    assert re.findall(r'class="rn">(C\d)<', costs) == [f"C{i}" for i in range(7)]
    assert costs.count('class="yr"') == 5 and costs.count('class="yr x"') == 2
    assert 'data-all="costs" data-n="7" aria-expanded="false">Show all 7</button>' in costs
    pays = got[got.index("What pays"):got.index("<h2>Trades")]
    assert '<div class="pfnone">None</div>' in pays and "<button" not in pays.split("None")[1]


# -- HR-REQ-89, HR-REQ-110, HR-REQ-111: curves -----------------------------------------------------------------------------

def test_a_curve_from_five_trades_on_tiles_and_rows_none_under_five_none_on_stops_and_exits():
    assert Y.curve([{"closed_ms": i, "net": D(1)} for i in range(4)]) == ""
    five = Y.curve([{"closed_ms": i, "net": D(i - 2)} for i in range(5)])
    assert five.startswith('<svg class="mds icv') and five.count(",") == 6           # zero, then each close
    four = Y.block(record(karim()), now_ms=NOW)
    assert "<svg" not in four.replace(ui.ICON_INFO, "")
    ts = many(12)
    for t in ts[:10]:
        t["stop"] = I.WITHOUT_STOP
    got = Y.block(record(ts, gone=[t["k"] for t in ts if t["net"] < 0][:6]), now_ms=NOW)
    assert "<svg" in tiles(got)["all"]
    apart = got[got.index('<section class="yl yap"'):got.index("What costs")]
    assert "No stop" in apart and "<polyline" not in apart


# -- HR-REQ-113: R once stops are known ----------------------------------------------------------------------------------

def test_more_than_half_with_stop_known_the_r_with_its_count_under_the_dollars_on_tiles_rows_and_the_asset_tile():
    ts = many(12, stop=I.STOP_KNOWN, r="0.50")
    for t in ts[:5]:
        t.update(stop=I.NOT_KNOWN, r=None)
    rec = record(ts)
    got = Y.block(rec, now_ms=NOW)
    t = tiles(got)
    #: THE PANEL'S TILES COUNT THEM « WITH STOP » (framing 100-monthly-report, departure 6); the asset tile as served
    assert "+3.50R 7 with stop" in line(t["all"])
    assert "+1.50R 3 with stop" in line(t["month"])
    assert re.search(r'<span class="r (pos|neg)">[+−]\d+\.\d\dR</span> <span class="s">\d+<em> with stop</em></span>', got)
    assert '<span class="ir">+0.50R · 1 trade</span>' in Y.asset_tile(rec, "AVAX")
    for t in ts[5:7]:
        t.update(stop=I.NOT_KNOWN, r=None)                              # half, not more: no R anywhere
    few = record(ts)
    assert not re.search(r"\dR<", Y.block(few, now_ms=NOW)) and "R ·" not in Y.asset_tile(few, "AVAX")
    unread = record([dict(t, stop=I.NOT_READ, r=None) for t in many(12)], r_read=False)
    assert not re.search(r"\dR<", Y.block(unread, now_ms=NOW))


# -- HR-REQ-64, HR-REQ-93, HR-REQ-94: no stop ---------------------------------------------------------------------------

def test_no_stop_its_dollars_and_number_left_out_from_ten_trades_under_ten_the_title_after_what_it_holds():
    ts = karim() + [trade("XRP", "Long", ms(2026, 12, 15) + i * H, "-10.00") for i in range(4)]
    for t in ts[:2]:
        t["stop"] = I.WITHOUT_STOP
    got = Y.block(record(ts), now_ms=NOW)
    apart = got[got.index('<section class="yl yap"'):]
    assert texts(apart)[:5] == ["Stops", "Net", "No stop", "2 trades", "−$250.00"]
    assert 'href="portfolio/journal/?f=nostop"' in apart
    #: HR-REQ-63: Stops and exits after the lists and the trades, before the period line
    assert got.index("<h2>Trades") < got.index('class="yl yap"') < got.index('class="yspan"')
    big = many(12)
    for t in big[:3]:
        t["stop"] = I.WITHOUT_STOP
    assert "yl yap" not in Y.block(record(big), now_ms=NOW)
    gone = [t["k"] for t in big]
    held = Y.block(record(big, gone=gone[:10], covered=11), now_ms=NOW)
    assert ">Exits<" in held and "No stop" not in held
    for t in big[:10]:
        t["stop"] = I.WITHOUT_STOP
    assert ">Stops and exits<" in Y.block(record(big, gone=gone[:10], covered=11), now_ms=NOW)


# -- HR-REQ-66, HR-REQ-69: the 1 % tile ----------------------------------------------------------------------------------

def test_the_1_percent_tile_dollars_losing_trades_its_rule_and_the_covered_count_behind_its_info():
    ts = karim()
    got = Y.block(record(ts, gone=[ts[1]["k"]], covered=2), now_ms=NOW)
    gone = re.search(r'<a class="yr sm" href="[^"]*f=gone">.*?</a>', got, re.S).group(0)
    assert texts(gone) == ["Had gone 1 % their way", f"{Y.GONE}\n{Y.GONE_RULE}\n2 losing trades read.", "1 losing trade", "−$186.00"]
    assert 'href="portfolio/journal/?f=gone"' in got
    assert Y.filters(record(ts, gone=[ts[1]["k"]], covered=2), now_ms=NOW)["gone"]["hrefs"] == [
        pf.trade_href(ts[1])]


# -- HR-REQ-70, HR-REQ-71: the period line, a cut history ----------------------------------------------------------------

def test_the_period_line_first_and_last_close_and_markets_the_complete_from_date_kept_in_the_record_not_shown():
    cut = ms(2026, 2, 3)
    rec = record(karim(), complete_from_ms=cut)
    got = Y.block(rec, now_ms=NOW)
    assert texts(got)[-2:] == ["8 Dec 2026 to 14 Dec 2026", "3 markets"]
    assert rec["last"]["results"]["complete_from_ms"] == cut and "3 Feb" not in got and "Feb" not in got


# -- HR-REQ-95, HR-REQ-96: the asset tile -------------------------------------------------------------------------------

def test_the_asset_tile_first_of_market_data_its_trades_on_the_market_opening_the_journal_on_them(tmp_path):
    ts = [trade("AVAX", "Long", ms(2026, 12, 1), "-900.00"), trade("AVAX", "Short", ms(2026, 12, 2), "100.00"),
          trade("AVAX", "Long", ms(2026, 12, 3), "-151.39"), trade("ETH", "Long", ms(2026, 12, 4), "20.00")]
    rec = record(ts)
    got = Y.asset_tile(rec, "AVAX")
    assert texts(got) == ["Your AVAX trades", "−$951.39", "3 trades · 1 won"]
    assert got.startswith('<a class="mdc itile" href="portfolio/journal/?f=c-avax" data-t="mine">')
    assert Y.asset_tile(rec, "SOL") == ""
    #: THE ACCOUNT'S VIEW CARRIES IT (`Desk.history_tile`), the account's own record; nobody named, none
    desk = SimpleNamespace(service=SimpleNamespace(_momentum=tmp_path))
    with af.account(A):
        AH._keep(AH.folder(tmp_path, NET) / I.FILE, rec)
        import openinterests.execution.network as network
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(network, "current", lambda: NET)
            assert web_decide.Desk.history_tile(desk, "AVAX") == got
            assert web_decide.Desk.history_tile(desk, "SOL") == ""
            #: ANOTHER ACCOUNT NAMED, A'S RECORD ON THE DISK: never A's tile (adversarial review of 76b82639, finding 1)
            with af.account("0x" + "d4" * 20):
                assert web_decide.Desk.history_tile(desk, "AVAX") == ""
    assert web_decide.Desk.history_tile(desk, "AVAX") == ""                    # nobody named: no tile


def test_market_data_s_tile_as_a_link_its_output_unchanged_otherwise():
    from openinterests.app import market_data
    plain = market_data._card("x", "N", "<i>p</i>", "<b>1</b>", "", "f", "c")
    assert plain == ('<div class="mdc c" data-t="x"><div class="mdr"><span class="mdn">N</span><i>p</i></div>'
                     '<div class="mdb"><div class="mdf"><b>1</b></div></div><div class="mdl">f</div></div>')
    assert market_data._card("x", "N", "", "<b>1</b>", href="a?b=1&c").startswith('<a class="mdc" href="a?b=1&amp;c"')


# -- HR-REQ-56, HR-REQ-97, HR-REQ-98, HR-REQ-115: the journal filtered -----------------------------------------------------

def test_a_profile_row_opens_the_journal_on_its_trades_a_trade_row_unfiltered():
    ts = many(12)
    rec = record(ts)
    under = next(p for p in rec["profiles"]["costs"] + rec["profiles"]["pays"] if p["name"] == "Under 1h")
    ident = Y.profile_id(under)
    got = Y.block(rec, now_ms=NOW)
    assert f'href="portfolio/journal/?f={ident}"' in got
    f = Y.filters(rec, now_ms=NOW)[ident]
    assert (f["group"], f["name"], f["computed"]) == ("What costs", "Under 1h", "Under 1h") and f["key"] == I.definition(under)
    assert sorted(f["hrefs"]) == sorted(pf.trade_href(t) for t in ts if t["values"]["hold"] == "Under 1h")
    assert 'class="yr tr" href="portfolio/journal/"' in Y.block(record(karim()), now_ms=NOW)


def test_the_journal_carries_the_filters_only_with_the_record_s_trades():
    trips = [{"coin": "ETH", "side": "Long", "entry": D(1), "exit": D(2), "size": D(1), "closed_ms": ms(2026, 12, 8),
              "net": D(1), "fees": D("0.1")}]
    bare = pf.journal_body(trips)
    html = Y.filters_html(record(karim()), now_ms=NOW)
    with pf.given(FILTERS=html):
        assert pf.journal_body(trips) == bare.replace(pf.JOURNAL_JS, html + pf.JOURNAL_JS)
    assert Y.filters_html({"trades": []}, now_ms=NOW) == "" == Y.filters_html(None, now_ms=NOW)
    data = json.loads(html.split('id="oiyf">', 1)[1].split("</script>", 1)[0])
    assert data["f"] and len(set(data["t"])) == len(data["t"]) and "<" not in html.split('id="oiyf">', 1)[1].split("</script>")[0]


def test_portfolio_s_block_after_the_balances_row_without_a_record_portfolio_unchanged():
    bare = pf.frame("Portfolio", "<p>positions</p>")
    with pf.given(YOURS='<section id="iyou"></section>'):
        got = pf.frame("Portfolio", "<p>positions</p>")
    assert got == bare.replace('<aside class="pfside">', '<section id="iyou"></section><aside class="pfside">', 1)
    assert got.index("<p>positions</p>") < got.index('class="pbrow"') < got.index('id="iyou"') < got.index('class="pfside"')


# -- HR-REQ-59 to HR-REQ-62: rename -----------------------------------------------------------------------------------

def test_rename_shown_with_the_computed_name_first_on_its_foot_kept_after_a_new_pass_cleared_back(tmp_path):
    ts = many(12)
    rec = record(ts)
    under = next(p for p in rec["profiles"]["costs"] if p["name"] == "Under 1h")
    key = I.definition(under)
    desk = SimpleNamespace(service=SimpleNamespace(_momentum=tmp_path))
    import openinterests.execution.network as network
    with af.account(A), pytest.MonkeyPatch.context() as mp:
        mp.setattr(network, "current", lambda: NET)
        AH._keep(AH.folder(tmp_path, NET) / I.FILE, rec)
        assert web_decide.Desk.set_history_name(desk, {"key": key, "name": "  Scalps "}) == (
            200, {"ok": True, "key": key, "name": "Scalps", "renames": 1})
        names = I.names(tmp_path, NET)
        row = Y.block(rec, names, now_ms=NOW)
        assert "Scalps Under 1h" in line(row) and "<span class=own>Under 1h</span>" in row
        assert Y.filters(rec, names, now_ms=NOW)[Y.profile_id(under)]["name"] == "Scalps"
        #: A NEW PASS, MORE TRADES: the definition still listed, its name kept (HR-REQ-61)
        again = record(ts + [trade("BTC", "Long", ms(2026, 12, 20), "-12.00", hold="1–24h")])
        AH._keep(AH.folder(tmp_path, NET) / I.FILE, again)
        assert '<b class="rn">Scalps</b>' in Y.block(again, I.names(tmp_path, NET), now_ms=NOW)
        for bad in ({"key": "[[\"hold\",\"Held over 1d\"]]", "name": "x"}, {"key": key, "name": "x" * 41},
                    {"key": key, "name": "Sca\nlps"}, {"key": key, "name": 3}, {"name": "x"}):
            code, said = web_decide.Desk.set_history_name(desk, bad)
            assert code == 400 and said["ok"] is False
        assert I.names(tmp_path, NET) == {key: "Scalps"}
        kept = json.loads((AH.folder(tmp_path, NET) / I.NAMES_FILE).read_text())
        assert kept["renames"] == 1
        #: THE SAME NAME AGAIN: nothing written, the count unchanged
        before = (AH.folder(tmp_path, NET) / I.NAMES_FILE).stat().st_mtime_ns
        assert web_decide.Desk.set_history_name(desk, {"key": key, "name": "Scalps "})[1]["renames"] == 1
        assert (AH.folder(tmp_path, NET) / I.NAMES_FILE).stat().st_mtime_ns == before
        assert web_decide.Desk.set_history_name(desk, {"key": key, "name": ""})[1]["name"] is None
        assert I.names(tmp_path, NET) == {} and '<b class="rn">Under 1h</b>' in Y.block(
            again, I.names(tmp_path, NET), now_ms=NOW)
        assert json.loads((AH.folder(tmp_path, NET) / I.NAMES_FILE).read_text())["renames"] == 2
        #: AN UNNAMED PROFILE CLEARED: nothing written, the count unchanged
        assert web_decide.Desk.set_history_name(desk, {"key": key, "name": " "})[1] == {
            "ok": True, "key": key, "name": None, "renames": 2}
        assert json.loads((AH.folder(tmp_path, NET) / I.NAMES_FILE).read_text())["renames"] == 2
    assert web_decide.Desk.set_history_name(desk, {"key": key, "name": "x"})[0] == 401


def test_the_name_route_is_an_account_s_own_post():
    from openinterests.account.request import OWN
    assert web_decide.ROUTES[("POST", web_decide.HISTORY_NAME_PATH)] == OWN
    assert ("GET", web_decide.HISTORY_NAME_PATH) not in web_decide.ROUTES


# -- HR-REQ-58, INV-2: fixed labels, short names, figures and the user's names only ----------------------------------------

LABELS = {"Trades", "Wins", "R", "N/A", "With stop", "Net", "Closed", "Profiles", Y.GONE_RULE, "wins", "win", "trades", "trade", "with stop",
          "Your trades", "All trades", "What costs", "What pays", "Trades", "Stops and exits", "Stops",
          "Exits", "No stop", "Had gone 1 % their way", "None", "Show all", "Long", "Short", "by dollars",
          "Price 1 % past the entry their way on an hourly candle, then closed at a loss", "few trades", "steady",
          "mixed", "Price 1 % past the entry their way on an hourly candle", "then closed at a loss"}
FIGURE = re.compile(r"[+−]?\$[\d,]+\.\d\d|[+−]?\d+\.\d\dR|\d[\d,]* (trades?|won|wins?|with stop|markets?|listed|tried"
                    r"|losing trades?( read)?)"
                    r"|\d+ and \d+ listed|Show all \d+|by dollars\.|\d+ losing trades read\."
                    r"|\d{1,2} [A-Z][a-z]{2}( \d{4})?( to \d{1,2} [A-Z][a-z]{2} \d{4})?|[A-Z][a-z]{2}( \d{4})?"
                    r"|\d+ % from one trade|Your [A-Z0-9]+ trades|(January|February|March|April|May|June|July|August|September|October|November|December)|[A-Z0-9]*[A-Z][A-Z0-9]*|\d[\d,]*[A-Z]+")


def _allowed(text: str, mine=()) -> bool:
    """Each part of a line — apart by « · », the 12 px space (read as two spaces) or, in a tip or a short name, a comma
    (round 9) —, a chip's « (N) » aside."""
    vocabulary = {v for vs in P.VOCABULARY.values() if vs for v in vs}

    def ok(part):
        return any(x in LABELS or x in vocabulary or x in mine or FIGURE.fullmatch(x)
                   for x in (part, part[:1].upper() + part[1:]))
    parts = re.split(r" · |\n", re.sub(r" \(\d[\d,]*\)$", "", text))
    return all(ok(p) or all(ok(q) for q in p.split(", ")) for p in parts)


def test_every_text_of_the_block_tile_and_chip_is_a_fixed_label_a_short_name_a_figure_or_the_user_s_name():
    ts = many(14, stop=I.STOP_KNOWN, r="0.25")
    for t in ts[:10]:
        t["stop"] = I.WITHOUT_STOP
    rec = record(ts, gone=[t["k"] for t in ts if t["net"] < 0][:7] + [t["k"] for t in ts if t["net"] > 0][:3],
                 covered=9)
    names = {I.definition(rec["profiles"]["costs"][0]): "Scalps"}
    html = "".join([Y.block(rec, names, now_ms=NOW), Y.block(record(karim()), now_ms=NOW),
                    Y.block(record(karim(1)), now_ms=NOW), Y.block(None, now_ms=NOW), Y.asset_tile(rec, "AVAX")])
    #: A NUMBER ALONE only under a head that names it (`Trades`, `Wins`): anywhere else it says nothing
    html, counted = re.subn(r'(<span class="[tws]">)\d[\d,]*(?= |<)', r"\1", html)
    assert counted
    said = texts(html) + [v for f in Y.filters(rec, names, now_ms=NOW).values()
                          for v in (f["name"], f.get("computed", ""))]
    bad = [x for x in said if x and not _allowed(x, ("Scalps",))]
    assert bad == [], bad
    assert not re.search(r"≈|≤|—|not read|Not available", html)


# -- S1's record: the trades kept, an older record brought up -------------------------------------------------------------

def test_the_pass_keeps_each_trade_beside_s1_s_figures_and_an_older_record_without_them_is_due(tmp_path):
    from tests.test_history_insights import NOW as T_NOW, Hyperliquid, T, entry_order, long_trade, order, run
    hl = Hyperliquid()
    hl.fills[A] = long_trade(T, oid=5, exit="130") + long_trade(T + 5 * H, oid=9, exit="95")
    hl.orders[A] = (order(1, T - H, otype="Limit", side="B", status="filled", at=T - H) + entry_order(5, T)
                    + order(6, T + 1, px="90", status="canceled", at=T + H) + entry_order(9, T + 5 * H))
    got = run(tmp_path, hl, account=A)
    #: EACH ROW WITH ITS REVIEWS (pre-order review S3, PO-REQ-87): none here, both « not reviewed », one entry each;
    #: ITS TARGET AND HOW IT ENDED (AD-82, AD-84): no take-profit, the closing fills' orders (oid 6 is the stop order
    #: here, oid 10 not kept); « target under a day's move » not read (no Daily candles in this double)
    assert got["trades"] == [
        {"k": f"BTC@{T}-{T + H}", "coin": "BTC", "side": "Long", "opened_ms": T, "closed_ms": T + H, "net": "29.98",
         "stop": I.STOP_KNOWN, "r": "3.00", "target": None, "target_status": I.WITHOUT_TARGET,
         "exit": {"kind": I.EXIT_STOP, "ms": T + H}, "reviews": [], "review": "not reviewed", "entries": 1,
         "target_near": None},
        {"k": f"BTC@{T + 5 * H}-{T + 6 * H}", "coin": "BTC", "side": "Long", "opened_ms": T + 5 * H,
         "closed_ms": T + 6 * H, "net": "-5.02", "stop": I.WITHOUT_STOP, "r": None, "target": None,
         "target_status": I.WITHOUT_TARGET, "exit": {"kind": I.EXIT_CLOSED, "ms": T + 6 * H}, "reviews": [],
         "review": "not reviewed", "entries": 1, "target_near": None}]
    assert got["g1"] == {"keys": [], "n": 0, "r": "0.00"}
    with af.account(A):
        assert not I.due(tmp_path, NET, T_NOW + 1)
        old = dict(got)
        old.pop("trades")
        AH._keep(AH.folder(tmp_path, NET) / I.FILE, old)
        assert I.due(tmp_path, NET, T_NOW + 1)
    again = run(tmp_path, hl, account=A, now_ms=T_NOW + 2)
    assert again["trades"] == got["trades"] and again["baseline"] == got["baseline"] and "superseded" not in again


# -- THE DAYS SPLIT (pre-order review PRD, revision 4, slice 0; Vincent, 2026-12-18: « Les trades qui durent moins
# -- d'une heure sont des perdants. Les gagnants durent plusieurs jours. ») -------------------------------------------

def test_the_hours_are_one_class_1_to_24h_a_name_given_to_1_4h_or_4_24h_stays_on_its_archived_definition(tmp_path):
    """Vincent, 2026-12-18: « il manque une catégorie pour Over 4H et under 24h... A mon avis mets à jour le 1-4h pour
    faire 1-24h »: four holding times; « 1–4h » and « 4–24h » merged change their profiles' definitions
    (`insights.definition`): the user's names stay on the former, kept in his file and never listed; « 1–24h » is born
    unnamed (ARCHITECTURE-COACH 1.2.2, finding D: one name never designates two definitions)."""
    from openinterests.account import context
    assert P.VOCABULARY["hold"] == ("Under 1h", "1–24h", "1–3 days", "Over 3 days")
    held = lambda minutes: context._hold({"opened_ms": 0, "closed_ms": minutes * 60_000})  # noqa: E731
    assert [held(59), held(60), held(4 * 60), held(24 * 60 - 1), held(24 * 60)] == [
        "Under 1h", "1–24h", "1–24h", "1–24h", "1–3 days"]
    defn = lambda v: json.dumps([["hold", v]], ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    short, day = defn("Held 1–4h"), defn("Held 4–24h")
    ts = many(12)
    rec = record(ts)
    listed = {I.definition(p): p for p in rec["profiles"]["costs"] + rec["profiles"]["pays"]}
    hours = next(k for k, p in listed.items() if p["name"] == "1–24h")
    assert hours == defn("1–24h") and short not in listed and day not in listed
    with af.account(A):
        AH._keep(AH.folder(tmp_path, NET) / I.NAMES_FILE, {"names": {short: "Scalps", day: "Day trades"}, "renames": 2})
        AH._keep(AH.folder(tmp_path, NET) / I.FILE, rec)
        names = I.names(tmp_path, NET)
        assert names == {short: "Scalps", day: "Day trades"}
        html = Y.block(rec, names, now_ms=NOW)
        assert "Scalps" not in html and "Day trades" not in html and '<b class="rn">1–24h</b>' in html
        assert "Day trades" not in json.dumps(Y.filters(rec, names, now_ms=NOW), ensure_ascii=False)
        for old in (short, day):
            with pytest.raises(ValueError):
                I.rename(tmp_path, NET, old, "x")              # archived: never listed, never renamed
        I.rename(tmp_path, NET, hours, "Intraday")
        kept = json.loads((AH.folder(tmp_path, NET) / I.NAMES_FILE).read_text())
        assert kept["names"] == {short: "Scalps", day: "Day trades", hours: "Intraday"}
    assert not P.stale(rec["profiles"])
    one = next(iter(rec["profiles"]["per_trade"].values()))
    one["values"]["hold"] = "Held 4–24h"                       # a record formed before: formed again
    assert P.stale(rec["profiles"])


def test_a_trade_held_a_day_or_more_is_held_1_to_3_days_or_over_3_days():
    from openinterests.account import context
    day = 24 * H

    def held(ms_):
        return context._hold({"opened_ms": 0, "closed_ms": ms_})
    assert [held(day - 60_000), held(day), held(3 * day - 60_000), held(3 * day), held(9 * day)] == [
        "1–24h", "1–3 days", "1–3 days", "Over 3 days", "Over 3 days"]
    assert "Held over 1d" not in P.VOCABULARY["hold"]


def test_a_name_given_to_a_held_over_1d_profile_stays_on_its_archived_definition_its_successors_born_unnamed(tmp_path):
    """The split changes the profile's definition (`insights.definition`): the user's name stays on the former, kept in
    his file and never listed; « 1–3 days » and « Over 3 days » are born unnamed (ARCHITECTURE-COACH 1.2.2,
    finding D: one name never designates two definitions in What costs)."""
    old = json.dumps([["hold", "Held over 1d"]], ensure_ascii=False, separators=(",", ":"))
    ts = [trade("ETH", "Long", ms(2026, 12, d), "80.00", hold=h)
          for d, h in ((2, "1–3 days"), (4, "1–3 days"), (6, "Over 3 days"), (8, "Over 3 days"),
                       (10, "Under 1h"), (12, "Under 1h"))]
    rec = record(ts)
    listed = {I.definition(p): p for p in rec["profiles"]["costs"] + rec["profiles"]["pays"]}
    days = next(k for k, p in listed.items() if p["name"] == "1–3 days")
    assert old not in listed and any(p["name"] == "Over 3 days" for p in listed.values())
    with af.account(A):
        AH._keep(AH.folder(tmp_path, NET) / I.NAMES_FILE, {"names": {old: "Swing"}, "renames": 1})
        AH._keep(AH.folder(tmp_path, NET) / I.FILE, rec)
        names = I.names(tmp_path, NET)
        assert names == {old: "Swing"}
        html = Y.block(rec, names, now_ms=NOW)
        assert "Swing" not in html and '<b class="rn">1–3 days</b>' in html
        assert "Swing" not in json.dumps(Y.filters(rec, names, now_ms=NOW), ensure_ascii=False)
        with pytest.raises(ValueError):
            I.rename(tmp_path, NET, old, "x")                  # archived: never listed, never renamed
        I.rename(tmp_path, NET, days, "Days")
        kept = json.loads((AH.folder(tmp_path, NET) / I.NAMES_FILE).read_text())
        assert kept["names"] == {old: "Swing", days: "Days"}


def test_profiles_formed_with_held_over_1d_are_formed_again_a_minute_on(tmp_path):
    ts = many(12)
    rec = record(ts)
    assert not P.stale(rec["profiles"])
    first = next(iter(rec["profiles"]["per_trade"]))
    at = NOW - 10 * H
    rec["last"].update(at_ms=at, results={"version": I.VERSION}, context={"status": "complete"}, journal_sha=None,
                       last_fill_ms=at)
    from openinterests.account import month_ends
    with af.account(A), pytest.MonkeyPatch.context() as mp:
        mp.setattr(month_ends, "due", lambda *a: False)        # the month ends evaluated: not this test's
        folder = AH.folder(tmp_path, NET)
        AH._keep(folder / AH.FILLS_FILE, {"rows": [{"time": at}], "read_at_ms": at})
        AH._keep(folder / I.FILE, rec)
        never = I.due(tmp_path, NET, NOW)
        rec["profiles"]["per_trade"][first]["values"]["hold"] = "Held over 1d"
        assert P.stale(rec["profiles"])
        AH._keep(folder / I.FILE, rec)
        assert I.due(tmp_path, NET, NOW) and not I.due(tmp_path, NET, at + 1_000)
    assert not never


def test_under_ten_trades_and_no_kind_yet_the_trades_alone():
    rec = record(karim())
    rec["profiles"].update(costs=[], pays=[])
    got = Y.block(rec, now_ms=NOW)
    assert "What costs" not in got and "What pays" not in got and got.count('class="yr tr"') == 4
