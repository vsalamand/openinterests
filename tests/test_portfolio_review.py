"""PORTFOLIO'S « REVIEW · NOVEMBER » (pre-order review S3.6; technical design 2.3.0, AD-83; the validated mock-ups of
`98-pre-order-review-s3`, Vincent 2026-12-18 « oui », and the team review's words, 2026-12-20 « Oui ok »): under the
two tiles, « Avoided » (« Missed » below zero) from the person's outcomes register summed by `coach.measure.sums` over
the last full UTC month, each outcome at its end; « From alerts », his trades opened from an alert and closed that
month, opening the Trade journal on them; the ⓘ the validated words. Nothing to say: no block."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html import unescape

from openinterests.app import your_trades as yt

A, B = "0x2e50000000000000000000000000000000006ba7", "0x8e99000000000000000000000000000000000cdd9"
NOW = int(datetime(2026, 12, 14, 20, tzinfo=timezone.utc).timestamp() * 1000)


def ms(*a) -> int:
    return int(datetime(*a, tzinfo=timezone.utc).timestamp() * 1000)


def outcome(session, end, *, net=None, effect=None, account=A, shown=("I2",)):
    x = {"v": 1, "session": session, "account": account, "end_ms": end, "shown": list(shown), "original_t_ms": end - 1}
    if net is not None:
        x.update(outcome="abandoned", replayed={"exit": "stop", "net": net, "r": None}, one_r="7.30")
    else:
        x.update(outcome="changed", replayed={"exit": "stop", "net": "-1", "r": None}, effect=effect)
    return x


def register(root, lines, net="main", person=A.lower()):
    folder = root / net / "coach" / person
    folder.mkdir(parents=True, exist_ok=True)
    by = {}
    for x in lines:
        by.setdefault(datetime.fromtimestamp(x["end_ms"] / 1000, timezone.utc).strftime("%Y-%m"), []).append(x)
    for m, xs in by.items():
        (folder / f"outcomes-{m}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in xs))


#: NOVEMBER: three orders dropped (two would have lost $6.00 and $8.60, one would have won $2.60) and one changed
#: (+$0.40): avoided +$12.40; in December and on the other account, others that never count here
NOVEMBER = [outcome("s1", ms(2026, 11, 3, 10), net="-6.00"), outcome("s2", ms(2026, 11, 12, 9), net="-8.60"),
            outcome("s3", ms(2026, 11, 20, 15), net="2.60"),
            outcome("s4", ms(2026, 11, 28, 18), effect={"usd": "0.40", "r": "0.05"}),
            outcome("s5", ms(2026, 12, 3, 8), net="-50.00"), outcome("s6", ms(2026, 11, 5, 8), net="-9.00", account=B)]


def record(alerts=((ms(2026, 11, 10, 12), "8.00"), (ms(2026, 11, 24, 12), "-1.40"))):
    """Twelve trades closed in November, two of them opened from an alert, and one from an alert closed in October."""
    trades = [{"k": f"t{i}", "coin": "ETH", "side": "Long", "closed_ms": ms(2026, 11, 2 + i, 9), "net": "1.00",
               "stop": "stop known", "r": "0.10", "reviews": [], "review": "not reviewed"} for i in range(10)]
    trades += [{"k": f"a{i}", "coin": "SOL", "side": "Long", "closed_ms": at, "net": net, "stop": "stop known",
                "r": "0.50", "review": "reviewed",
                "reviews": [{"cloid": f"0x{i}", "at": at - 3_600_000, "alert_id": "0123456789abcdef"}]}
               for i, (at, net) in enumerate(alerts)]
    trades.append({"k": "old", "coin": "SOL", "side": "Long", "closed_ms": ms(2026, 10, 30, 9), "net": "3.00",
                   "stop": "stop known", "r": "0.40", "review": "reviewed",
                   "reviews": [{"cloid": "0xo", "at": ms(2026, 10, 30, 8), "alert_id": "0123456789abcdef"}]})
    return {"last": {"status": "complete"}, "trades": trades, "profiles": {"costs": [], "pays": []}}


def section(html: str) -> list:
    got = re.search(r'<section class="rsec ilist irv">(.*?)</section>', html)
    if not got:
        return []
    body = re.sub(r"<span class=\"oii.*?</span></span>|<button.*?</button>", "", got.group(1))
    return [" ".join(unescape(re.sub(r"<[^>]+>", " ", x)).split())
            for x in re.findall(r'<h5.*?</h5>|<(?:a|div) class="row hold jrow irow".*?</(?:a|div)></div></(?:a|div)>',
                                body)]


def test_the_month_s_review_under_the_tiles_avoided_and_from_alerts(tmp_path):
    register(tmp_path, NOVEMBER)
    m = yt.review_of(tmp_path, "main", A, NOW)
    assert (m["dropped"], m["changed"], m["net_usd"]) == (3, 1, "12.40")
    html = yt.block(record(), now_ms=NOW, review=m)
    #: ROUND 9 OF THE VALUE MEASURE (story 2.2): « Your trades » without « · », its parts apart by the 12 px space
    assert section(html)[1:] == ["Avoided 3 dropped 1 changed +$12.40", "From alerts 2 trades 1 win +$6.60"]
    assert "Review November" in section(html)[0] and '1 dropped<span class="vgap"> </span>' not in html
    assert '3 dropped<span class="vgap"> </span>1 changed' in html and " · " not in html
    #: UNDER THE TWO TILES, BEFORE WHAT COSTS; « FROM ALERTS » OPENS THE JOURNAL ON THEM, « AVOIDED » ON NOTHING
    assert html.index('data-t="all"') < html.index('class="rsec ilist irv"') < html.index('<div class="irep">')
    assert '<a class="row hold jrow irow" href="portfolio/journal/?f=alert">' in html
    assert '<div class="row hold jrow irow"><div class="mid"><div class="name"><span class="rn">Avoided' in html
    #: THE ⓘ, THE VALIDATED WORDS, apart by commas (round 9 of the value measure, story 2.2)
    assert ("Closed in November, Dropped or changed after a flag, as if sent, Trades opened from an alert, "
            "not in your balance") in unescape(html)


def test_a_month_below_zero_says_missed():
    m = {"dropped": 2, "changed": 1, "changed_then_added": 0, "net_usd": "-4.50"}
    assert section(yt.block(record(alerts=()), now_ms=NOW, review=m))[1:] == ["Missed 2 dropped 1 changed −$4.50"]


def test_a_change_then_an_add_has_no_figure_so_it_is_not_counted():
    only = {"dropped": 0, "changed": 0, "changed_then_added": 1, "net_usd": "0.00"}
    assert section(yt.block(record(alerts=()), now_ms=NOW, review=only)) == []
    mixed = {"dropped": 1, "changed": 1, "changed_then_added": 2, "net_usd": "3.00"}
    assert section(yt.block(record(alerts=()), now_ms=NOW, review=mixed))[1:] == ["Avoided 1 dropped 1 changed +$3.00"]


def test_nothing_to_say_no_block(tmp_path):
    #: NO REGISTER YET (the night not run), NO TRADE FROM AN ALERT THIS MONTH: none, never a zero
    assert yt.review_of(tmp_path, "main", A, NOW) is None
    assert "irv" not in yt.block(record(alerts=()), now_ms=NOW, review=None)
    #: THE OTHER ACCOUNT'S AND DECEMBER'S OUTCOMES NEVER COUNT IN THIS ACCOUNT'S NOVEMBER
    register(tmp_path, NOVEMBER[4:])
    assert yt.review_of(tmp_path, "main", A, NOW) is None


def test_the_journal_s_alert_filter_lists_the_row_s_trades():
    got = yt.filters(record(), now_ms=NOW)["alert"]
    assert got["name"] == "From alerts" and len(got["hrefs"]) == 2
    from openinterests.app.portfolio_page import trade_href
    held = [t for t in yt.trades(record()) if trade_href(t) in got["hrefs"]]
    assert yt.stats(held)[:2] == (2, 1) and str(yt.stats(held)[2]) == "6.60"       # the row's own wins and net
    assert "alert" not in yt.filters(record(alerts=()), now_ms=NOW)
