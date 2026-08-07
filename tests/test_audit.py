from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from openinterests.read import load_read
from openinterests.renderers.audit import render_coverage, render_full_data
from openinterests.renderers.long_form import render_long_form

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"
LINT = REPO / "scripts" / "brief_lint.py"

# A realistic state dict using the *current* compute-module field names
# (see src/openinterests/data/compute/{options,flow,context}.py and
# src/openinterests/data/levels.py) -- note this differs from the legacy
# tests/fixtures/2026-07-16-1228Z-state.json, which predates that naming.
STATE = {
    "ts": "2026-07-16T12:28Z",
    "structure": {
        "spot_usd": 64146,
        "pdh": 65590,
        "pdl": 64451,
        "vp_week": {"poc": 64100, "val": 63400, "vah": 65400, "hvn": 66200, "lvn": 63900},
        "day_low": 63843,
        "day_high": 64750,
        "last_4h_closes": [64200, 64227, 64121],
        "ema_1d": {"20": 63337, "50": 65082, "200": 75455},
        "pwh": 66500,
        "pwl": 61200,
        "pmh": 70200,
        "pml": 58900,
        "ema_4h": {"20": 64510, "50": 64890, "200": 66120},
        "vp_session": {"poc": 64150, "val": 63900, "vah": 64400},
        "vp_comp30": {"poc": 63700, "val": 61800, "vah": 65600, "hvn": 60900, "lvn": 63200},
    },
    "perps": {
        "oi_btc": 102094,
        "oi_d24h_pct": -3.1,
        "funding_8h_pct": 0.0044,
        "funding_8h_pct_hl": 0.0012,
        "funding_divergence_pts": -0.0032,
        "oi_btc_hl": 36800,
        "oi_btc_total": 138894,
        "taker_4h": 0.96,
        "cohort_7d": {"btc": 27519},
        # pdl deliberately present in structure; "cohort_7d.entry" omitted here to
        # exercise the "skip absent field" path (only .btc is in READINGS anyway).
    },
    "spot": {
        "cvd_24h_btc": -1115,
        "coinbase_premium_pct": -0.072,
    },
    "options": {
        "max_pain": 63000,
        "flip_display": 61400,
        "gex_musd_1pct": 148.6,
        "oi_front_btc": 19508,
        "iv_front_pct": 37.4,
        "iv_30d_pct": 34.3,
        "breakeven_1d_pct": 1.96,
        "skew_7d_pts": 2.9,
        "skew_30d_pts": 4.1,
    },
    "macro": {
        "corr_nq": -0.02,
        "corr_dxy": -0.08,
        "events": "Jul 16 12:30 UTC retail sales (cons +0.2%, prior +0.9%)",
    },
    "stablecoins": {
        "total_usd": 306300000000,
        "change_7d_pct": 0.4,
        "change_30d_pct": 2.1,
    },
    "levels": {
        "bull_trigger_usd": 65450,
        "bear_trigger_usd": 63700,
        "best_4h_candle_close": 65392,
    },
    "positioning": {
        "ls_account": 1.21,
        "ls_position": 1.46,
        "ls_global": 1.07,
        "ls_divergence": False,
        "basis_annualized_pct": 4.43,
        "basis_days": 64,
        "basis_symbol": "BTCUSDT_260925",
    },
    "liquidations": {
        "estimate": True,
        "spot": 64146,
        "long_clusters": [{"price": 62500, "btc": 410}],
        "short_clusters": [{"price": 65750, "btc": 260}],
        "top_long_price": 62500,
        "top_long_btc": 410,
        "top_short_price": 65750,
        "top_short_btc": 260,
    },
    "orderbook": {
        "mid": 64146,
        "samples": 5,
        "bid_walls": [{"price": 63900, "btc": 42.0, "seen": 5, "stable": True}],
        "ask_walls": [{"price": 64400, "btc": 18.0, "seen": 2, "stable": False}],
        "top_bid_wall_price": 63900,
        "top_bid_wall_btc": 42.0,
        "top_bid_wall_stable": True,
        "top_ask_wall_price": 64400,
        "top_ask_wall_btc": 18.0,
        "top_ask_wall_stable": False,
    },
}


def test_render_full_data_groups_by_block_and_renders_known_field():
    md = render_full_data(STATE)
    assert "### Full data" in md
    assert "#### Structure" in md
    assert "#### Perps" in md
    assert "#### Options" in md
    # known field: perps.funding_8h_pct at 0.0044 -> "mild" rich reading (0 < v < 0.01)
    assert "Funding 8h (Binance)" in md
    assert "| Funding 8h (Binance) | 0.0044% | longs paying, mild |" in md


def test_render_full_data_includes_multi_tf_structure_rows():
    md = render_full_data(STATE)
    assert "Prior-week high" in md
    assert "| Prior-week high | $66,500 |" in md
    assert "Prior-week low" in md
    assert "| Prior-week low | $61,200 |" in md
    assert "Prior-month high" in md
    assert "| Prior-month high | $70,200 |" in md
    assert "Prior-month low" in md
    assert "| Prior-month low | $58,900 |" in md
    assert "EMA20 4h" in md
    assert "| EMA20 4h | $64,510 |" in md
    assert "EMA50 4h" in md
    assert "EMA200 4h" in md
    assert "Session POC" in md
    assert "| Session POC | $64,150 |" in md
    assert "Session VAL" in md
    assert "Session VAH" in md
    assert "30d-composite POC" in md
    assert "| 30d-composite POC | $63,700 |" in md
    assert "30d-composite VAL" in md
    assert "30d-composite VAH" in md


def test_render_full_data_includes_volume_node_rows():
    md = render_full_data(STATE)
    assert "Weekly HVN shelf" in md
    assert "| Weekly HVN shelf | $66,200 |" in md
    assert "Weekly LVN gap" in md
    assert "| Weekly LVN gap | $63,900 |" in md
    assert "30d HVN shelf" in md
    assert "| 30d HVN shelf | $60,900 |" in md
    assert "30d LVN gap" in md
    assert "| 30d LVN gap | $63,200 |" in md


def test_render_full_data_skips_absent_field():
    state = json.loads(json.dumps(STATE))
    del state["options"]  # drop an entire block
    md = render_full_data(state)
    assert "#### Options" not in md
    assert "Max pain" not in md
    # other blocks still present
    assert "#### Structure" in md


def test_render_full_data_no_dxy_acronym():
    md = render_full_data(STATE)
    assert "DXY" not in md
    assert "dollar-index" in md.lower() or "Corr dollar-index" in md


def test_render_coverage_lists_present_blocks():
    line = render_coverage(STATE)
    assert line.startswith("Coverage:")
    for block in ("structure", "perps", "spot", "options", "macro", "stablecoins"):
        assert block in line
    assert "all present" in line


def test_render_coverage_includes_gaps():
    state = dict(STATE)
    state["_gaps"] = ["options: HttpError: timeout"]
    line = render_coverage(state)
    assert "Gaps:" in line
    assert "options: HttpError: timeout" in line


def test_render_coverage_missing_block_no_gaps_key():
    state = {k: v for k, v in STATE.items() if k != "options"}
    line = render_coverage(state)
    assert "Gaps:" not in line
    assert "options" not in line.split("—")[0]  # not listed as present


def test_directional_reading_funding_rich_mild_shorts():
    rich = render_full_data({"perps": {"funding_8h_pct": 0.02}})
    mild = render_full_data({"perps": {"funding_8h_pct": 0.005}})
    shorts = render_full_data({"perps": {"funding_8h_pct": -0.001}})
    assert "longs paying up, rich" in rich
    assert "longs paying, mild" in mild
    assert "shorts paying" in shorts


def test_directional_reading_gex_positive_negative():
    long_gamma = render_full_data({"options": {"gex_musd_1pct": 148.6}})
    short_gamma = render_full_data({"options": {"gex_musd_1pct": -40.0}})
    assert "dealers long gamma, pinning" in long_gamma
    assert "short gamma, amplifying" in short_gamma


def test_directional_reading_skew_puts_bid_vs_neutral():
    puts_bid = render_full_data({"options": {"skew_7d_pts": 2.9}})
    neutral = render_full_data({"options": {"skew_7d_pts": 0.1}})
    assert "puts bid" in puts_bid
    assert "neutral" in neutral


def test_etf_row_renders_when_scored():
    md = render_full_data({"etf": {"net_musd": 181.0, "date": "2026-07-22",
                                   "source": "Farside", "status": "confirmed"}})
    assert "#### ETF" in md
    assert "| ETF net flow | $181M | net inflow — institutional demand |" in md
    assert "| ETF status | confirmed | scored |" in md


def test_etf_row_renders_outflow_when_negative():
    md = render_full_data({"etf": {"net_musd": -259.0, "status": "confirmed"}})
    assert "net outflow — institutional supply" in md


def test_etf_row_renders_when_not_scored_no_fake_number():
    md = render_full_data({"etf": {"status": "unavailable", "source": None,
                                   "net_musd": None, "note": "no verified free source"}})
    assert "#### ETF" in md
    assert "| ETF status | unavailable | not scored — unavailable |" in md
    # no fabricated flow number when not scored
    assert "ETF net flow" not in md


def test_render_long_form_with_state_includes_full_data_section():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read, STATE)
    assert "### Full data" in md
    assert "Coverage:" in md


def test_render_long_form_without_state_does_not_falsely_claim_table():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    assert "audit table" not in md.lower()
    assert "### Full data" not in md


def test_full_brief_with_state_passes_lint():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read, STATE)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(md)
        tmp = f.name
    # Lint against the SAME state the brief was rendered with (in production
    # they are always the same object): the ladder now surfaces state prices
    # (bid wall, gamma flip) that only exist in this test's richer STATE.
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump({**json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")), **STATE}, f)
        state_tmp = f.name
    res = subprocess.run(
        [sys.executable, str(LINT), tmp, "--state", state_tmp],
        capture_output=True, text=True,
    )
    Path(tmp).unlink()
    Path(state_tmp).unlink()
    assert res.returncode == 0, res.stdout + res.stderr


# Boundary and reading threshold tests
def test_taker_4h_buyers_lifting():
    md = render_full_data({"perps": {"taker_4h": 1.5}})
    assert "buyers lifting the offer" in md


def test_taker_4h_sellers_hitting():
    md = render_full_data({"perps": {"taker_4h": 0.5}})
    assert "sellers hitting the bid" in md


def test_taker_4h_balanced():
    md = render_full_data({"perps": {"taker_4h": 1.0}})
    assert "balanced" in md


def test_oi_d24h_pct_building():
    md = render_full_data({"perps": {"oi_d24h_pct": 2.5}})
    assert "positions building" in md


def test_oi_d24h_pct_closing():
    md = render_full_data({"perps": {"oi_d24h_pct": -1.2}})
    assert "positions closing" in md


def test_cvd_24h_btc_buying():
    md = render_full_data({"spot": {"cvd_24h_btc": 500}})
    assert "spot buying" in md


def test_cvd_24h_btc_selling():
    md = render_full_data({"spot": {"cvd_24h_btc": -800}})
    assert "spot selling" in md


def test_coinbase_premium_us_bid():
    md = render_full_data({"spot": {"coinbase_premium_pct": 0.15}})
    assert "US bid" in md


def test_coinbase_premium_us_discount():
    md = render_full_data({"spot": {"coinbase_premium_pct": -0.25}})
    assert "US discount" in md


def test_corr_nq_decorrelated():
    md = render_full_data({"macro": {"corr_nq": 0.05}})
    assert "decorrelated from equities" in md


def test_corr_nq_correlated():
    md = render_full_data({"macro": {"corr_nq": 0.6}})
    assert "moving with equities" in md


def test_corr_nq_inverse_sign_aware():
    # -0.27 must never read "correlated to equities" (panel catch 2026-08-01).
    md = render_full_data({"macro": {"corr_nq": -0.27}})
    assert "moving inverse to equities" in md


def test_corr_dxy_decorrelated():
    md = render_full_data({"macro": {"corr_dxy": -0.15}})
    assert "decorrelated from the dollar" in md


def test_corr_dxy_correlated():
    md = render_full_data({"macro": {"corr_dxy": 0.85}})
    assert "tracking the dollar" in md


def test_supply_delta_building():
    md = render_full_data({"stablecoins": {"change_7d_pct": 1.2}})
    assert "dry powder building" in md


def test_supply_delta_shrinking():
    md = render_full_data({"stablecoins": {"change_7d_pct": -0.8}})
    assert "dry powder shrinking" in md


def test_skew_calls_bid_negative_boundary():
    md = render_full_data({"options": {"skew_7d_pts": -0.6}})
    assert "calls bid" in md


def test_skew_puts_bid_positive_boundary():
    md = render_full_data({"options": {"skew_7d_pts": 0.8}})
    assert "puts bid" in md


def test_render_full_data_skips_none_field_in_block():
    """Test that a None-valued field in an otherwise-present block is skipped."""
    state = json.loads(json.dumps(STATE))
    state["options"]["gex_musd_1pct"] = None  # One field is None
    md = render_full_data(state)
    # GEX row should not appear
    assert "GEX" not in md
    # But other options rows should still render
    assert "Max pain" in md
    assert "#### Options" in md


def test_render_full_data_includes_positioning_block():
    md = render_full_data(STATE)
    assert "#### Positioning" in md
    assert "Top L/S (accounts)" in md
    assert "| Top L/S (accounts) | 1.21 | net long |" in md
    assert "Top L/S (positions)" in md
    assert "| Top L/S (positions) | 1.46 | net long |" in md
    assert "Global L/S" in md
    assert "| Global L/S | 1.07 | net long |" in md
    assert "L/S divergence" in md
    assert "Quarterly basis" in md
    assert "| Quarterly basis | 4.43% | contango, carry positive |" in md


def test_positioning_ls_net_short_reading():
    md = render_full_data({"positioning": {"ls_account": 0.8}})
    assert "| Top L/S (accounts) | 0.8 | net short |" in md


def test_positioning_divergence_true_reading():
    md = render_full_data({"positioning": {"ls_divergence": True}})
    assert "accounts vs big capital split" in md


def test_positioning_divergence_false_still_renders_row():
    md = render_full_data({"positioning": {"ls_divergence": False}})
    assert "L/S divergence" in md
    assert "| L/S divergence | False |" in md


def test_positioning_basis_backwardation_reading():
    md = render_full_data({"positioning": {"basis_annualized_pct": -2.1}})
    assert "backwardation" in md


def test_render_full_data_skips_positioning_when_absent():
    state = json.loads(json.dumps(STATE))
    del state["positioning"]
    md = render_full_data(state)
    assert "#### Positioning" not in md
    assert "#### Structure" in md


def test_render_full_data_includes_liquidations_block():
    md = render_full_data(STATE)
    assert "#### Liquidations" in md
    assert "| Largest long-liq cluster (est) | $62,500 |" in md
    assert "~size (est BTC)" in md
    assert "| Largest short-liq cluster (est) | $65,750 |" in md


def test_liquidations_readings_all_say_estimate():
    """CRITICAL HONESTY CONSTRAINT: this is an estimate, not observed
    liquidations. Every rendered liquidation reading must say so."""
    md = render_full_data(STATE)
    lines = md.splitlines()
    start = next(i for i, l in enumerate(lines) if l == "#### Liquidations")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("####")), len(lines))
    block_lines = lines[start:end]
    row_lines = [l for l in block_lines if l.startswith("| ")][1:]  # skip header row
    assert row_lines, "expected at least one liquidations row"
    for row in row_lines:
        reading = row.split("|")[3]
        assert "estimate" in reading.lower(), f"reading missing 'estimate': {row}"


def test_render_full_data_skips_liquidations_when_absent():
    state = json.loads(json.dumps(STATE))
    del state["liquidations"]
    md = render_full_data(state)
    assert "#### Liquidations" not in md
    assert "#### Structure" in md


def test_render_full_data_includes_orderbook_block():
    md = render_full_data(STATE)
    assert "#### Order book" in md
    assert "Largest bid wall (support)" in md
    assert "| Largest bid wall (support) | $63,900 |" in md
    assert "~size (BTC, time-weighted)" in md
    assert "Largest ask wall (resistance)" in md
    assert "| Largest ask wall (resistance) | $64,400 |" in md


def test_orderbook_stable_reading_says_stable():
    md = render_full_data({"orderbook": {"top_bid_wall_stable": True}})
    assert "stable across snapshots" in md


def test_bid_wall_above_spot_not_labeled_support():
    # Panel catch 2026-08-05: a bid wall printed ABOVE spot ("64,300" vs
    # spot 64,286) labeled "(support)" reads wrong — spot crossed the
    # level between snapshots. The parenthetical resolves against spot.
    state = json.loads(json.dumps(STATE))
    state["orderbook"]["top_bid_wall_price"] = 64300
    state["structure"]["spot_usd"] = 64286
    md = render_full_data(state)
    assert "Largest bid wall (support)" not in md
    assert "| Largest bid wall | $64,300 | prints through spot" in md
    # the ask wall (64,400, above spot) keeps its role
    assert "Largest ask wall (resistance)" in md


def test_hook_renders_above_decision_box_and_gates():
    # Tension opener (CDO decision 2026-08-06): optional hook Block renders
    # bold above the Decision Box; its atoms gate like any block's; reads
    # without a hook render unchanged.
    from openinterests.read import load_read, read_to_dict, read_from_dict
    from openinterests.renderers.long_form import render_long_form
    from pathlib import Path
    ex = Path(__file__).resolve().parent.parent / "exemplars" / "BTC-swing-2026-07-16-1228Z.read.json"
    read = load_read(ex)
    assert read.hook is not None and "64,146" in read.hook.prose
    md = render_long_form(read)
    body = md.split("<details")[0]
    assert "**Spot 64,146 sits pinned" in body
    # (rendered without state, so the box opens on its Action row)
    assert body.index("Spot 64,146 sits pinned") < body.index("Action  Flat")
    # round-trip keeps the hook; absent hook stays absent
    assert "hook" in read_to_dict(read)
    d = read_to_dict(read); d.pop("hook")
    assert read_from_dict(d).hook is None
    assert "hook" not in read_to_dict(read_from_dict(d))


def test_cvd_per_4h_list_row_renders():
    # Panel catch 2026-08-05: flatten_state indexes list leaves
    # (spot.cvd_4h_delta_last3.0 …) so the exact pointer never matched and
    # the row silently never rendered — the narrative's per-candle deltas
    # looked like orphan numbers.
    state = json.loads(json.dumps(STATE))
    state["spot"]["cvd_4h_delta_last3"] = [100.0, -818.0, -65.0]
    md = render_full_data(state)
    assert "CVD per 4h (last 3)" in md
    assert "+100 → -818 → -65" in md


def test_orderbook_unstable_reading_flags_possible_spoofing():
    md = render_full_data({"orderbook": {"top_ask_wall_stable": False}})
    assert "unstable — possible spoofing" in md


def test_render_full_data_skips_orderbook_when_absent():
    state = json.loads(json.dumps(STATE))
    del state["orderbook"]
    md = render_full_data(state)
    assert "#### Order book" not in md
    assert "#### Structure" in md


def test_render_full_data_all_none_block_no_header():
    """Test that a block with all None fields does not emit the block header."""
    state = {
        "options": {
            "max_pain": None,
            "flip_display": None,
            "gex_musd_1pct": None,
            "oi_front_btc": None,
            "iv_front_pct": None,
            "iv_30d_pct": None,
            "breakeven_1d_pct": None,
            "skew_7d_pts": None,
            "skew_30d_pts": None,
        }
    }
    md = render_full_data(state)
    # Should not crash
    assert "### Full data" in md
    # Should not emit Options header or any options rows
    assert "#### Options" not in md
    assert "Max pain" not in md


def test_num_caps_computed_float_noise():
    """Computed float sums (liq/wall BTC totals) must not leak 12-digit
    float-representation noise into the audit table, while legitimate
    precision (funding rates) is preserved and trailing zeros trimmed."""
    from openinterests.renderers.audit import _num
    assert _num(1048.530399999996) == "1,048.5304"   # noise capped at 6 decimals
    assert _num(940.4868999999948) == "940.4869"
    assert _num(0.005448) == "0.005448"              # funding precision kept
    assert _num(0.13) == "0.13"                       # clean value unchanged
    assert _num(66000.0) == "66,000"                  # integer-valued float
    assert _num(63.5) == "63.5"                        # short decimal unchanged
    assert _num(-442.0) == "-442"


def test_trade_plan_execution_block_and_rr_flag():
    """Reader panel (2026-07-30): the plan opens with the no-trade zone and
    what each close activates; sub-1 R:R branches are flagged, never dressed."""
    from pathlib import Path
    from openinterests.read import load_read
    from openinterests.renderers.long_form import render_long_form
    md = render_long_form(load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json")))
    assert "Inside 63,700–65,450 → no swing trade, stay flat." in md
    assert "A daily candle close above 65,450: bullish plan." in md
    assert "A daily candle close below 63,700: bearish plan." in md
    # Guardrail audit 2026-08-06: the candle spec and the "neither prints"
    # restatement left this block — the Decision Box states the rule once,
    # at the top, and the Action line already says to stand aside.
    assert "Neither prints while this brief is valid" not in md
    assert "*The daily candle close = 00:00 UTC, Binance spot.*" not in md
    assert md.count("Daily candle close, 00:00 UTC") == 1
    # Long branch: reward 0.8% vs risk 2.1% -> flagged below the 2:1 minimum.
    assert ("R:R (0.4) · net (0.3) — **observation only: net R:R under the 2:1 minimum**" in md)
    # Short branch: healthy ratio, no flag on that line.
    assert "R:R (8.5) · net (8.4)" in md and "net (8.4) —" not in md


def test_setup_grade_renders_in_branch_head():
    from pathlib import Path
    from openinterests.read import load_read
    from openinterests.renderers.long_form import render_long_form
    md = render_long_form(load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json")))
    assert "· Setup C**" in md   # long branch, R:R 0.4
    assert "· Setup B**" in md   # short branch


def test_baseline_helpers():
    from openinterests.data.compute.flow import funding_pctile, oi_pctile
    from openinterests.data.compute.context import build_stablecoins

    funding = [{"t": i, "fr": 0.0001 * (i % 10)} for i in range(270)]
    funding[-1]["fr"] = 0.001  # above every other value -> 100th pctile
    assert funding_pctile(funding) == 100
    assert funding_pctile(funding[:50]) is None  # window too short

    oi = [{"t": i, "c": 100.0 + i} for i in range(30)]  # rising -> top pctile
    assert oi_pctile(oi) == 100
    oi[-1]["c"] = 100.0  # back at the low end
    assert oi_pctile(oi) <= 7

    hist = [{"totalCirculating": {"peggedUSD": 1000.0 + i * 0.1}} for i in range(120)]
    hist[-1]["totalCirculating"]["peggedUSD"] = 900.0  # sharp 7d drain
    st = build_stablecoins(hist)
    assert st["change_7d_z"] < -3  # far outside normal variance


def test_observation_branch_entry_cap_and_bottom_line():
    """Panel round 3: sub-2 branches say 'no swing entry' explicitly; tradable
    branches carry a computed entry cap; the narrative closes on a Bottom line."""
    from pathlib import Path
    from openinterests.read import load_read, effective_grade
    from openinterests.renderers.long_form import render_long_form
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    md = render_long_form(read)
    # Long branch (R:R 0.4): explicit non-trade sentence, no entry cap.
    # prose audit 2026-08-06: the dead second sentence is gone
    assert "No entry under current risk parameters" not in md
    # Short branch (R:R 8.5): NET entry cap (swing friction 0.1R) at
    # (60,300 + 2.1*64,100)/3.1 = 62,874.
    assert "Entry cap: a triggering candle close past 62,874" in md
    # Action verdict composed from the triggers + best effective grade (B).
    assert ("**Action: flat inside 63,700–65,450.** A daily candle close "
            "beyond a trigger activates its plan — until then, patience "
            "(best setup on offer: B, moderate).") in md


def test_effective_grade_demotes_thin_rr_to_c():
    from pathlib import Path
    from openinterests.read import load_read, effective_grade
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    by_dir = {lv.direction: lv for lv in read.levels}
    up = by_dir["up"]
    assert up.grade == "C" and effective_grade(up) == "C"
    # Force a declared B on the thin branch: the deterministic number wins.
    object.__setattr__(up, "grade", "B") if hasattr(up, "__dataclass_fields__") else None
    up.grade = "B"
    assert effective_grade(up) == "C"
    dn = by_dir["down"]
    assert dn.grade == "B" and effective_grade(dn) == "B"  # R:R 8.5 keeps B


def test_trigger_reading_names_the_actual_structure():
    # Reclaim scenario (spot below value): bull trigger IS the VAL — the old
    # fixed label called it "top of weekly value (VAH)" (panel 2026-08-01).
    md = render_full_data({
        "structure": {"spot_usd": 63000, "vp_week": {"vah": 65400, "val": 63400}},
        "levels": {"bull_trigger_usd": 63400, "bear_trigger_usd": 62500},
    })
    assert "weekly VAL reclaim — spot trades below value" in md
    assert "| Structure breakout (suggested) | $63,400 |" in md
    # The bear trigger matches no known structure -> generic, not a wrong name.
    assert "structural trigger" in md


def test_trigger_reading_inside_value_keeps_vah_val_labels():
    md = render_full_data({
        "structure": {"spot_usd": 64000, "vp_week": {"vah": 65400, "val": 63400}},
        "levels": {"bull_trigger_usd": 65400, "bear_trigger_usd": 63400},
    })
    assert "top of weekly value (VAH)" in md
    assert "bottom of weekly value (VAL)" in md


def test_liquidation_estimate_sizes_render_whole_coins():
    md = render_full_data({
        "liquidations": {"top_long_price": 61000, "top_long_btc": 198497.5447}})
    assert "198,498 BTC" in md
    assert "198,497.5447" not in md


def test_liquidations_hl_block_renders_observed_zones():
    md = render_full_data({
        "liquidations_hl": {
            "observed": True, "n_positions": 28,
            "long_zones": [{"px": 61000.0, "musd": 3018.0},
                           {"px": 60500.0, "musd": 120.5}],
            "short_zones": [{"px": 66000.0, "musd": 210.0}],
            "total_below_musd": 3138.5, "total_above_musd": 210.0,
            "whale_long_musd": 900.0, "whale_short_musd": 1400.0,
            "whale_net_musd": -500.0,
        }})
    assert "#### Whale liquidations (observed)" in md
    assert "| Top whale long-liq zone | $61,000 |" in md
    assert "$3,018M" in md            # the once-orphan zone size is visible
    assert "whales net short" in md
    assert "| Whale positions sampled | 28 |" in md


def test_baseline_ranks_render_in_appendix():
    md = render_full_data({
        "perps": {"funding_pctile_90d": 85, "oi_pctile_30d": 50},
        "positioning": {"ls_pctile_30d": 12},
        "stablecoins": {"change_7d_z": 0.4},
    })
    assert "| Funding rank (90d) | 85 | elevated vs baseline |" in md
    assert "| OI rank (30d) | 50 | mid-range — noise, not a signal |" in md
    assert "| Global L/S rank (30d) | 12 | depressed vs baseline |" in md
    assert "| Supply Δ7d z-score | 0.4 | within normal variation |" in md


def test_avwap_scalars_render_in_structure():
    md = render_full_data({
        "structure": {"avwap_low_usd": 1896.0, "avwap_high_usd": 1885.3}})
    assert "| AVWAP (swing low) | $1,896 |" in md
    assert "| AVWAP (swing high) | $1,885.3 |" in md


def test_every_order_book_wall_is_verifiable_not_only_the_largest():
    """Only the largest wall per side used to render, while the prose may
    cite any wall in the book — so a REAL wall read as an invented number
    ("ask wall 65,500 cited, absent from the table", twice in two days,
    panel 2026-08-06→07). It was never invented; it was unverifiable,
    which for a reader is worse."""
    from openinterests.renderers.audit import render_full_data
    md = render_full_data({
        "asset": "BTC", "structure": {"spot_usd": 64000},
        "orderbook": {
            "top_ask_wall_price": 64500.0, "top_ask_wall_btc": 9.0,
            "ask_walls": [{"price": 64500.0, "btc": 9.0},
                          {"price": 65500.0, "btc": 4.0}],
            "bid_walls": [{"price": 64000.0, "btc": 10.0},
                          {"price": 63900.0, "btc": 5.0}]},
    })
    assert "$65,500" in md and "$63,900" in md
