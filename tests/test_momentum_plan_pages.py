"""The plan's detail and its Journal fiche — mandate §3, §5, §7, UX review v4.

Written before the code. The fiche is the shared example
(`tests/fixtures/momentum/plan_example.json`, the review's Coin A: entry
3.500, stop 3.180, 0.75 % of $10 000 → 1 R $75, +2 R 4.140, valid until
2026-10-04 00:00 UTC = 02:00 Paris). What a reader sees:

- the plan's first level: entry, stop, risk at stop in capital, +2 R, the
  trailing state, "Valid until"; never the stop distance in percent, never
  a target or a ratio;
- the OFFICIAL TradingView widget on the exact Hyperliquid perpetual, Daily
  and 4 h, the levels named as not drawn, a link to the exact chart; a
  contract on the versioned exclusion list shows no widget but why;
- in the Journal, each decision and execution state in its chip, the plan's
  reference outcome and "Your trade" kept apart, no final trade R before
  its data is complete, the count of incomplete reference outcomes;
- the pilot's pages unchanged when there is no Momentum Breakout data.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import pages, record
from openinterests.research.paper import dashboard
from openinterests.simulation import fixtures

FIX = Path(__file__).parent / "fixtures" / "momentum"
EXAMPLE = json.loads((FIX / "plan_example.json").read_text())
T = record.ms("2026-10-02T00:05:00.000Z")
PID = "mbs-asia-2026-10-02-COINA"


def fiche(**over):
    f = copy.deepcopy(EXAMPLE)
    for k, v in over.items():
        f[k] = v
    return f


def first_level(html: str) -> str:
    """Everything a reader sees before the first collapsed block."""
    return html.split("<details")[0]


# -- the plan detail ---------------------------------------------------------------

def plan_page(f=None) -> str:
    import tempfile
    from tests.profile_scene import set_profile
    root = tempfile.mkdtemp()                       # the profile the page reads: $10,000 allocated (2026-10-13)
    set_profile(root, "10000")
    return pages.render_plan(f or fiche(), rendered_ms=T, root=root)


def test_the_first_level_reads_the_plan_in_capital():
    top = first_level(plan_page())
    for text in ("Entry", "3.500", "Stop", "3.180",
                 "0.75% of allocated capital · 1R $75", "+2R", "4.140",
                 "Trailing", "not active", "Valid until", "Sun 4 Oct, 02:00"):
        assert text in top, text


def test_the_stop_distance_and_any_target_or_ratio_never_show():
    html = plan_page()
    assert "9.14" not in html                       # stop_distance_pct, internal only
    for word in ("Target", "target", "Take profit", "R:R", "ratio", "Gain at"):
        assert not re.search(rf"\b{re.escape(word)}\b", html), word


def test_an_active_trailing_stop_shows_its_level():
    f = fiche()
    f["trailing"] = dict(f["trailing"], active=True, level="3.980",
                         updated_at="2026-10-05T16:00:00.000Z")
    assert "active · 3.980" in first_level(plan_page(f))


def test_the_chart_is_the_official_tradingview_widget_on_the_exact_perpetual():
    html = plan_page()
    assert "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" in html
    assert '"HYPERLIQUID:COINAUSDC.P"' in html
    assert '"D"' in html and '"240"' in html            # Daily and 4 h
    assert "Entry, stop and +2R are in the plan above; they are not drawn on the chart" in html
    assert "https://www.tradingview.com/chart/?symbol=HYPERLIQUID:COINAUSDC.P" in html
    for other in ("BINANCE", "USDT", "<canvas", "<svg class=\"chart"):
        assert other not in html


def test_a_contract_on_the_exclusion_list_shows_no_widget_but_why(monkeypatch):
    monkeypatch.setitem(pages.NO_TRADINGVIEW, "COINA", "not listed on TradingView")
    html = plan_page()
    assert "No TradingView chart for this contract" in html
    assert "embed-widget-advanced-chart.js" not in html
    assert "not listed on TradingView" in html


def test_criteria_sources_size_and_time_limit_are_collapsed():
    html = plan_page()
    rest = html[html.index("<details"):]
    assert "Criteria and sources" in rest and "24 h volume" in rest
    assert "234.37" in rest and "Fri 16 Oct, 02:00" in rest


def test_the_plan_page_is_escaped():
    html = plan_page(fiche(instrument="<b>X</b>"))
    assert "<b>X</b>" not in html


# -- the Screener marks issued plans -------------------------------------------------

def scan_record():
    from tests.test_momentum_pages import candidate, scan
    r = scan([candidate("COINA", 1), candidate("COINB", 2)])
    r["scan_id"] = "asia-2026-10-02"
    return r


def test_the_screener_marks_an_issued_plan_and_links_its_page():
    html = pages.render([scan_record()], rendered_ms=T, fiches=[fiche()])["screener.html"]
    assert f'href="plan-{PID}.html"' in html
    assert "To approve" in html and "<b>1</b><span>plan</span>" in html
    assert 'href="candidate-asia-2026-10-02-COINB.html"' in html      # COINB stays a candidate
    assert 'href="candidate-asia-2026-10-02-COINA.html"' not in html


def test_render_writes_one_page_per_plan():
    files = pages.render([scan_record()], rendered_ms=T, fiches=[fiche()])
    assert f"plan-{PID}.html" in files


# -- the Journal --------------------------------------------------------------------

def journal_with(*fiches):
    snap = fixtures.snapshot(driver_bytes=b"x")
    ctx = dashboard.context(rendered=T / 1000, driver_sha="x", momentum=list(fiches))
    return snap, dashboard.render(snap, ctx)


def row_of(journal: str, plan_id: str) -> str:
    m = re.search(rf'<a class="item" href="fiche-{re.escape(plan_id)}\.html"[^>]*>.*?</a>',
                  journal, re.S)
    assert m, plan_id
    return m.group(0)


def decided(choice, **over):
    f = fiche(**over)
    f["decision"] = dict(f["decision"], choice=choice,
                         at=None if choice == "pending" else "2026-10-02T00:07:10.000Z")
    return f


def declared(trade_state="provisional", net_r="1.51", missing=("funding 2026-10-08 06:00",)):
    f = decided("approved")
    f["execution"] = dict(f["execution"], state="declared",
                          declared={"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                    "size": "250.00", "confirmed_at": "2026-10-02T00:31:00.000Z", "venue": "Hyperliquid Mainnet"},
                          risk_taken_usd="83.00", risk_taken_pct="0.83")
    f["trade_result"] = dict(f["result"], state=trade_state,
                             final_r_net=net_r if trade_state == "final" else None,
                             net_usd="125.40" if trade_state != "open" else None,
                             missing=list(missing) if trade_state == "provisional" else [])
    return f


@pytest.mark.parametrize("f,kind,state", [
    (decided("pending"), "waiting", "To approve"),
    (decided("approved"), "approved", "Approved · execution not entered"),
    (declared(), "taken", "Traded"),
    (decided("rejected"), "untaken", "Rejected"),
    (decided("expired"), "untaken", "Expired"),
])
def test_each_decision_and_execution_state_has_its_chip(f, kind, state):
    _snap, files = journal_with(f)
    row = row_of(files["journal.html"], PID)
    assert f'data-kind="{kind}"' in row
    assert state in row and "Momentum Breakout" in row and "COINA" in row


def test_approved_without_execution_counts_in_all_only_and_has_no_trade_r():
    snap, files = journal_with(decided("approved"))
    journal = files["journal.html"]
    base = snap["signals"]
    pris = len([s for s in base if dashboard.kind_of(s) == "taken"])
    laisses = len([s for s in base if dashboard.kind_of(s) == "untaken"])
    assert f"All {len(base) + 1}</button>" in journal
    assert f"Traded {pris}</button>" in journal and f"Skipped {laisses}</button>" in journal
    row = row_of(journal, PID)
    assert " R<" not in row and "R</span>" not in row


def test_the_journal_counts_incomplete_reference_outcomes():
    f = fiche(status="closed")
    f["result"] = dict(f["result"], state="incomplete",
                       incomplete_from="2026-10-03T10:00:00.000Z",
                       incomplete_reason="interruption 10:00:00 → 10:00:45, order of events unknown")
    _snap, files = journal_with(f, decided("pending", plan_id="mbs-asia-2026-10-02-COINB",
                                           instrument="COINB"))
    assert "1 reference outcome incomplete" in files["journal.html"]


def test_no_incomplete_line_when_none_is():
    _snap, files = journal_with(decided("pending"))
    assert "incomplete" not in files["journal.html"]


def test_the_fiche_keeps_the_reference_outcome_and_your_trade_apart():
    f = declared()
    f["status"] = "closed"
    f["result"] = dict(f["result"], state="final", final_r_net="1.60", net_usd="120.00",
                       exit={"reason": "trailing stop", "at": "2026-10-08T04:00:00.000Z",
                             "price": "4.020"})
    _snap, files = journal_with(f)
    page = files[f"fiche-{PID}.html"]
    ref, mine = page.split("YOUR TRADE")
    assert "+1.60 R" in ref and "Plan's reference outcome" in ref and "final" in ref
    assert "trailing stop" in ref and "Thu 8 Oct, 06:00" in ref
    assert "3.512" in mine and "250.00" in mine
    assert "0.83% of allocated capital · $83.00" in mine
    assert "provisional" in mine and "+1.51 R" not in mine    # no final trade R yet
    assert "funding 2026-10-08 06:00" in mine                 # the missing data, named


def test_a_final_trade_shows_its_r():
    _snap, files = journal_with(declared(trade_state="final", net_r="1.51"))
    assert "+1.51 R" in files[f"fiche-{PID}.html"].split("YOUR TRADE")[1]


def test_approved_without_execution_links_to_the_declaration():
    _snap, files = journal_with(decided("approved"))
    page = files[f"fiche-{PID}.html"]
    assert "Approved · execution not entered" in page
    assert "Declare execution ›" in page and f"/momentum/{PID}/declare" in page


def test_an_incomplete_reference_outcome_says_why_and_shows_no_r():
    f = fiche(status="closed")
    f["result"] = dict(f["result"], state="incomplete", incomplete_from="2026-10-03T10:00:00.000Z",
                       incomplete_reason="interruption, order of events unknown")
    _snap, files = journal_with(f)
    ref = files[f"fiche-{PID}.html"].split("YOUR TRADE")[0]
    assert "incomplete" in ref and "order of events unknown" in ref
    assert " R<" not in ref


def test_the_pilot_pages_are_unchanged_without_momentum_data():
    snap = fixtures.snapshot(driver_bytes=b"x")
    ctx = dashboard.context(rendered=T / 1000, driver_sha="x")
    sans = dashboard.render(snap, ctx)
    avec_rien = dashboard.render(snap, dashboard.context(rendered=T / 1000, driver_sha="x",
                                                         momentum=[]))
    assert sans == avec_rien
    assert not [k for k in sans if k.startswith("fiche-")]


def test_the_momentum_root_is_the_default_or_the_environment(tmp_path):
    assert pages.momentum_root({}, default=tmp_path) == tmp_path
    assert pages.momentum_root({}, default=tmp_path / "absent") is None
    assert pages.momentum_root({"OI_MOMENTUM_DIR": str(tmp_path)},
                               default=tmp_path / "absent") == tmp_path


def test_the_pilot_render_reads_fiches_and_survives_a_broken_one(tmp_path, monkeypatch):
    from scripts.machine import paper
    root = tmp_path / "m"
    record.Store(root).save(fiche())
    (root / "plans" / "broken.json").write_text("{not json")
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(root))
    assert [f["plan_id"] for f in paper.momentum_fiches()] == [PID]
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(tmp_path / "absent"))
    monkeypatch.setattr(pages, "DEFAULT_ROOT", tmp_path / "absent")
    assert paper.momentum_fiches() == []



def test_the_risk_at_stop_is_said_to_be_before_fees_funding_and_gaps():
    from openinterests.research.momentum_breakout import pages as pg
    import copy as _copy
    import json as _json
    from pathlib import Path as _Path
    f = _json.loads((_Path(__file__).parent / "fixtures" / "momentum" / "plan_example.json").read_text())
    html = pg.render_plan(_copy.deepcopy(f), rendered_ms=1_790_899_300_000)
    assert "before fees, funding and gaps" in html
    strategy = pg.render([], rendered_ms=1_790_899_300_000)["strategy.html"]
    assert "not a maximum net loss" in strategy


# -- indicative technical levels (Vincent's GO, 2026-10-01) ------------------------

def with_levels(observed, projected=None, days=666, since="2024-12-05T00:00:00.000Z"):
    return fiche(levels={"source": "Hyperliquid Daily candles", "history_days": days,
                         "history_from": since, "observed": observed,
                         "projected": projected,
                         "projected_why": None if projected else "no reliable technical objective"})


def level(price, kind, day):
    return {"price": price, "kind": kind, "at": f"{day}T00:00:00.000Z"}


def test_the_plan_page_shows_indicative_levels_nearest_the_entry_first():
    html = plan_page(with_levels(
        [level("3.910", "Hyperliquid all-time high", "2026-06-11"),
         level("3.620", "previous month high", "2026-09-02"),
         level("3.300", "previous week low", "2026-09-29"),
         level("3.050", "weekly swing low", "2026-08-17")],
        {"low": "2.900", "low_at": "2026-09-10T00:00:00.000Z", "high": "3.410",
         "high_at": "2026-09-30T00:00:00.000Z", "x1": "3.920", "x1618": "4.235"}))
    assert "Technical levels — indicative, nothing is sold there" in html
    # the next level observed above the entry (3.500; 1R = 0.32), its R and source
    assert ("3.620 · previous month high · 2 Sep 2026 · Hyperliquid · +0.4 R"
            " · very close to the entry") in html
    # the others in the detail, nearest first, in R
    detail = html.split("All technical levels")[1]
    assert detail.index("Previous month high") < detail.index("Hyperliquid all-time high")
    assert "3.910 · 11 Jun 2026 · +1.3 R" in detail and "3.300 · 29 Sep 2026 · −0.6 R" in detail
    assert "3.920 (× 1.0) · 4.235 (× 1.618)" in detail
    assert "no rule, exit or sale depends on these levels" in html
    assert "Projected ahead · 20-day base" in html


def test_no_level_above_the_entry_reads_price_discovery_with_its_history():
    html = plan_page(with_levels([level("3.300", "previous week low", "2026-09-29")]))
    assert ("none — price discovery on Hyperliquid (666 days of history since 5 Dec 2024)"
            in html)
    assert "First projected level ahead" in html
    assert "none — no reliable technical objective" in html


def test_in_price_discovery_the_first_projected_level_ahead_is_shown_apart():
    html = plan_page(with_levels([], projection("3.300", "3.624")))
    top = html.split("All technical levels")[0]
    assert "3.624 · 20-day base × 1.618 · +0.4 R" in top
    html = plan_page(with_levels([], projection("3.300", "3.424")))
    assert "none — both 20-day-base extensions are under the entry" in html


def test_a_level_further_than_half_a_r_is_not_called_close_and_none_is_called_best():
    html = plan_page(with_levels([level("3.910", "Hyperliquid all-time high", "2026-06-11")]))
    assert "3.910 · Hyperliquid all-time high · 11 Jun 2026 · Hyperliquid · +1.3 R" in html
    assert "very close" not in html
    for word in ("main", "best", "principal"):
        assert not re.search(rf"\b{word}\b", html.split("Technical levels")[1].split("Chart")[0],
                             re.I), word


def test_without_a_readable_history_the_levels_are_said_unavailable():
    assert "not available — the Daily history could not be read" in plan_page(fiche(levels=None))


def test_the_levels_section_names_no_target():
    html = plan_page(with_levels([level("3.910", "Hyperliquid all-time high", "2026-06-11")]))
    for word in ("Target", "target", "Take profit"):
        assert not re.search(rf"\b{re.escape(word)}\b", html), word


def projection(x1, x1618):
    return {"low": "2.900", "low_at": "2026-09-10T00:00:00.000Z", "high": "3.100",
            "high_at": "2026-09-30T00:00:00.000Z", "x1": x1, "x1618": x1618}


def test_a_projection_already_under_the_entry_is_never_shown_as_ahead():
    """Vincent, 2026-10-01: an extension at or under the entry (3.500) is not
    a level to come."""
    html = plan_page(with_levels([], projection("3.300", "3.424")))
    assert "Projected ahead" not in html
    assert ("none ahead — the 20-day-base extensions 3.300 (× 1.0) and 3.424 (× 1.618) "
            "are already under the entry") in html
    html = plan_page(with_levels([], projection("3.300", "3.624")))
    assert "Projected ahead · 20-day base" in html and "3.624 (× 1.618)" in html
    assert "3.300 (× 1.0) is already under the entry" in html


def test_both_extensions_ahead_read_as_two_projected_levels():
    html = plan_page(with_levels([], projection("3.920", "4.235")))
    assert "Projected ahead · 20-day base" in html and "3.920 (× 1.0) · 4.235 (× 1.618)" in html
