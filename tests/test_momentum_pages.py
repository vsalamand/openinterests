"""The Screener and the read-only rules page — mandate §7, early UX review v4.

Written before the module. The pages are judged on what a reader sees:
the scan's label with its market's local time then Paris time; one
sentence for an empty scan; ranked candidates with their risk-free values
(no plan is issued at this step); exclusions and sources collapsed; a
banner only on a problem; the exact TradingView chart link, never another
market; the rules page read-only, with "the score ranks setups; it is not a
probability"; the Screener tab added to the dashboard only once the page
exists.
"""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.research.momentum_breakout import pages
from openinterests.research.paper import dashboard

T = 1_790_924_400_000                   # 2026-10-02 07:00 UTC, London open


def scan(candidates=(), excluded=None, **reads):
    excluded = excluded if excluded is not None else {"LOWV": "24 h volume ≤ $5 M",
                                                      "ADA": "identity not established"}
    counts = {}
    for r in excluded.values():
        counts[r] = counts.get(r, 0) + 1
    return {"scan_id": "london-2026-10-02", "session": "london",
            "label": "London open · Fri 2 Oct, 08:00 London (09:00 Paris)",
            "decision_ms": T, "universe": len(candidates) + len(excluded),
            "candidates": list(candidates), "excluded": excluded, "counts": counts,
            "reads": {"asset_contexts_ms": T, "identity_rechecked": True,
                      "market_caps": "read", "weight_spent": 1196, **reads},
            "plans_issued": 0}


def candidate(coin="COINA", rank=1):
    return {"coin": coin, "rank": rank, "state": "plan", "asset_id": "coin-a",
            "day_notional": "41200000", "market_cap": "612000000", "price_gap": "-0.0012",
            "mark": "3.49", "funding": "0.00004",
            "daily": {"close": "3.49", "change_24h": "0.124", "change_7d": "0.279",
                      "high_20": "3.36", "breakout": True, "body": "0.71", "upper_wick": "0.12",
                      "ema_50": "2.9", "rsi_14": "66", "adx_14": "29"},
            "oi_now": "1061", "oi_d3": "1000", "oi_d3_at_ms": T - 3 * 86_400_000 + 60_000,
            "volume_bounds": ["2.2", "2.4"],
            "score": {"total": "54.1", "total_unrounded": "54.05", "comparator": "BTC",
                      "factors": {"relative_volume": "10.4167", "cleanliness": "8.75",
                                  "outperformance": "20", "adx": "5.8333",
                                  "open_interest": "3.05", "funding": "6"},
                      "relative_volume_estimate": {"value": "2.3", "kind": "estimate",
                                                   "low": "2.2", "high": "2.4"}}}


def render(*scans):
    return pages.render(list(scans), rendered_ms=T + 300_000)


def test_an_empty_scan_says_no_candidate_with_its_local_and_paris_time():
    html = render(scan())["screener.html"]
    assert ">London open<" in html and "08:00 London · 09:00 Paris" in html
    assert "No candidate" in html and "None of 2 perpetuals passed every filter." in html
    assert "<table" not in html and "<ul" not in html


def test_exclusions_are_counted_by_reason_behind_their_tab():
    html = render(scan())["screener.html"]
    assert 'data-filter="excluded"' in html and 'data-kind="excluded"' in html
    assert "24 h volume ≤ $5 M" in html and "identity not established" in html
    assert "LOWV" in html and "ADA" in html


def test_candidates_are_ranked_rows_that_open_their_page_and_no_plan_is_claimed():
    files = render(scan([candidate("COINA", 1), candidate("COINB", 2)]))
    html = files["screener.html"]
    assert html.index("COINA") < html.index("COINB")
    assert "54.1" in html and "<b>2</b><span>candidates</span>" in html
    assert 'href="candidate-london-2026-10-02-COINA.html"' in html
    assert "candidate-london-2026-10-02-COINB.html" in files
    # No plan is issued at this step: no risk, no stop, no plan state shown.
    for word in ("Risk at stop", "Stop", "To approve", "Approve"):
        assert word not in html
    assert "<b>0</b><span>plans</span>" in html


def test_a_candidate_page_checks_every_criterion_against_its_threshold():
    html = render(scan([candidate()]))["candidate-london-2026-10-02-COINA.html"]
    assert "all 12 passed" in html and html.count("✓") >= 12
    assert "Market cap" not in html
    assert "+12.4%" in html and "+27.9%" in html
    assert "2.20–2.40×" in html and "≥ 1.8×" in html and "estimate" in html
    assert "66" in html and "55–75" in html and "29" in html and "&gt; 22" in html
    assert "10.4 / 25" in html and "not a probability" in html


def test_a_withheld_candidate_says_why_it_is_not_a_plan():
    r = scan([candidate()])
    r["withheld"] = {"COINA": "stop beyond 10%"}
    files = render(r)
    assert "not a plan: stop beyond 10%" in files["screener.html"]
    assert "Not a plan" in files["candidate-london-2026-10-02-COINA.html"]


def test_the_chart_link_is_the_exact_hyperliquid_perpetual_on_tradingview():
    html = render(scan([candidate()]))["candidate-london-2026-10-02-COINA.html"]
    assert "https://www.tradingview.com/chart/?symbol=HYPERLIQUID:COINAUSDC.P" in html
    assert "BINANCE" not in html


def test_a_problem_shows_a_banner_and_only_then():
    assert 'class="banner' not in render(scan())["screener.html"]
    html = render(scan(unread_markets=["xyz"]))["screener.html"]
    assert 'class="banner' in html and "could not be read" in html and "xyz" in html


def test_previous_scans_are_listed_and_each_has_its_page():
    old = dict(scan(), scan_id="us-2026-10-01", session="us", decision_ms=T - 86_400_000)
    files = render(old, scan())
    assert "scan-london-2026-10-02.html" in files and "scan-us-2026-10-01.html" in files
    listing = files["scans.html"]
    assert listing.index("London open") < listing.index("US open")      # newest first
    assert "London open" in files["screener.html"]                      # the latest


def test_no_scan_yet_says_so():
    html = pages.render([], rendered_ms=T)["screener.html"]
    assert "No scan yet" in html


def test_the_rules_page_is_read_only_and_complete():
    html = render(scan())["strategy.html"]
    for text in ("Rules v2", "09:00 Tokyo", "08:00 London", "09:30 New York",
                 "&gt; $5 M", "+8% to +30%", "+15% to +60%", "1.8×",
                 "every Hyperliquid market", "no guarantee of quality",
                 "The score ranks setups; it is not a probability", "0.75%", "+2R",
                 "14 days", "Hyperliquid", "not a maximum net loss"):
        assert text in html, text
    assert "&gt; $50 M" not in html and "CoinGecko" not in html
    assert "<form" not in html and "<input" not in html


def test_the_screener_links_to_the_rules():
    assert 'href="strategy.html"' in render(scan())["screener.html"]


def test_pages_are_json_free_and_escape_what_they_show():
    evil = candidate(coin="<b>X</b>")
    html = render(scan([evil]))["screener.html"]
    assert "<b>X</b>" not in html and "&lt;b&gt;X&lt;/b&gt;" in html


def test_the_dashboard_shows_the_screener_tab_only_once_the_page_exists():
    assert "screener.html" not in dashboard.shell("Journal", "Journal", "", {
        "status": {"system": "online"}}, dashboard.context(rendered=T / 1000, driver_sha="x"))
    ctx = dashboard.context(rendered=T / 1000, driver_sha="x", screener=True)
    assert 'href="screener.html"' in dashboard.shell("Journal", "Journal", "", {
        "status": {"system": "online"}}, ctx)


def test_write_renders_the_kept_scans_and_removes_rolled_out_scan_pages(tmp_path):
    root, site = tmp_path / "m", tmp_path / "site"
    site.mkdir()
    (site / "scan-asia-2026-08-01.html").write_text("old")
    (site / "index.html").write_text("pilot page, untouched")
    #: A scan as the retired detection recorded it (`scans/scan-<id>.json`).
    record = scan()
    (root / "scans").mkdir(parents=True)
    (root / "scans" / f"scan-{record['scan_id']}.json").write_text(json.dumps(record, default=str))
    names = pages.write(root, site, rendered_ms=T)
    assert "screener.html" in names and (site / "scan-london-2026-10-02.html").exists()
    assert not (site / "scan-asia-2026-08-01.html").exists()
    assert (site / "index.html").read_text() == "pilot page, untouched"



def test_each_scan_names_the_rules_version_that_produced_it():
    old = dict(scan(), scan_id="us-2026-09-29", session="us", decision_ms=T - 2 * 86_400_000)
    new = dict(scan(), rules_version=2)
    files = render(old, new)
    assert "Rules v2" in files["screener.html"]
    assert "Rules v1" in files["scan-us-2026-09-29.html"]      # recorded before v2


def test_a_contract_of_another_market_has_no_tradingview_chart():
    c = candidate("xyz:TSLA", 1)
    html = render(scan([c]))["candidate-london-2026-10-02-xyz:TSLA.html"]
    assert "No TradingView chart for this contract" in html
    assert "tradingview.com/chart" not in html


def test_telegram_s_screener_link_opens_the_screener_of_today():
    """Vincent, 2026-10-07: « le lien Screener sur Telegram ouvre toujours l'ancienne
    version du Screener ». The detection's card links `scan-<id>.html`: a rules-v3 scan's
    page sends on to the Screener, every minute as after each scan; an older scan keeps
    its page (its rules are not today's)."""
    from openinterests.research.momentum_breakout import ui
    old = dict(scan(), scan_id="us-2026-09-29", session="us", decision_ms=T - 2 * 86_400_000)
    v3 = dict(scan(), rules_version=3)
    files = render(old, v3)
    assert files["scan-london-2026-10-02.html"] == ui.redirect("/")
    assert "Rules v1" in files["scan-us-2026-09-29.html"]
