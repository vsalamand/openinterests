"""G1'S AND PROFILE'S PROOF OPEN THE TRADE JOURNAL ON THEIR TRADES (pre-order review S3.6; technical design 2.3.0,
AD-80, AD-82; the validated mock-ups of `98-pre-order-review-s3`, Vincent 2026-12-18 « oui », 2026-12-20 « Oui ok »):
« Target too close  −4.5R on 8 trades » links to `?f=g1`, whose chip « Target too close · 8 » counts the same set;
PROFILE's « −35.5R on 70 trades » to What costs' own filter; the market proof links nowhere."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.app import your_trades
from openinterests.app.portfolio_page import trade_href
from openinterests.preorder import review
from openinterests.preorder.select import select
from tests.test_preorder_facts import CAT, E, account, fixture, profile_record, run, ticket

G1_TARGET = str(E + D("0.6") * D("8.6"))
EIGHT = [f"t{i}" for i in range(8)]


def g1_record() -> dict:
    """An account whose G1 set holds eight trades, −4.5R in all, among ten closed trades."""
    trades = [{"k": k, "coin": "ETH", "side": "Long", "closed_ms": 1_700_000_000_000 + i * 3_600_000,
               "net": "-4.10" if i % 4 else "2.00", "stop": "stop known", "r": "-0.56"}
              for i, k in enumerate(EIGHT + ["u0", "u1"])]
    return {"last": {"status": "complete"}, "trades": trades, "profiles": {"costs": [], "pays": []},
            "g1": {"keys": EIGHT, "n": 8, "r": "-4.48"}}


def shown(facts, side="long") -> list:
    return select(facts, CAT, side=side)["rows"]


def test_g1_s_r_proof_is_a_link_to_its_set_in_the_trade_journal():
    facts = run(ticket(target=G1_TARGET), acc=account(record=g1_record()))
    assert facts["G1"]["fired"] and facts["G1"]["link"] == "g1"
    [row] = [r for r in shown(list(facts.values())) if r["id"] == "G1"]
    assert (row["left"], row["right"], row["link"]) == ("Target too close", "−4.5R on 8 trades", "g1")
    html = review.rows_html([row])
    assert '<span class="rv-r"><a href="portfolio/journal/?f=g1">−4.5R on 8 trades</a></span>' in html
    #: THE LINK IS NEVER PART OF THE STATE: the same rows hash alike with or without it
    assert review.hash_of({}, [row]) == review.hash_of({}, [{k: v for k, v in row.items() if k != "link"}])


def test_g1_s_market_proof_links_nowhere():
    f = run(ticket(target=G1_TARGET))["G1"]
    assert f["fired"] and f["right_kind"] == "market" and "link" not in f
    [row] = [r for r in shown([f]) if r["id"] == "G1"]
    assert "link" not in row and "<a " not in review.rows_html([row])


def test_the_g1_filter_holds_the_proof_s_trades():
    rec = g1_record()
    got = your_trades.filters(rec, now_ms=1_800_000_000_000)["g1"]
    assert got["name"] == "Target too close" and len(got["hrefs"]) == 8
    #: THE −xR CLICKED: the R its trades sum to, as the journal's total sums them
    assert sum(D(str(t["r"])) for t in rec["trades"] if trade_href(t) in got["hrefs"]) == D(rec["g1"]["r"]) == D("-4.48")
    #: NO SET, NO FILTER: the journal unfiltered as for any unknown id
    assert "g1" not in your_trades.filters(dict(rec, g1={"keys": [], "n": 0, "r": "0.00"}), now_ms=1_800_000_000_000)
    assert "g1" not in your_trades.filters({k: v for k, v in rec.items() if k != "g1"}, now_ms=1_800_000_000_000)


def test_profile_s_proof_opens_what_costs_own_filter():
    o, m, acc = fixture("PROFILE", "swing", "long")
    f = run(o, m, acc)["PROFILE"]
    p = profile_record()["profiles"]["costs"][0]
    assert f["fired"] and f["link"] == your_trades.profile_id(p)
    [row] = [r for r in shown([f]) if r["id"] == "PROFILE"]
    assert f'<a href="portfolio/journal/?f={your_trades.profile_id(p)}">' in review.rows_html([row])
