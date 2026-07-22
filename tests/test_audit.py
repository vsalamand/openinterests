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
        "vp_week": {"poc": 64100, "val": 63400, "vah": 65400},
        "day_low": 63843,
        "day_high": 64750,
        "last_4h_closes": [64200, 64227, 64121],
        "ema_1d": {"20": 63337, "50": 65082, "200": 75455},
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
    state_path = FIX / "2026-07-16-1228Z-state.json"
    res = subprocess.run(
        [sys.executable, str(LINT), tmp, "--state", str(state_path)],
        capture_output=True, text=True,
    )
    Path(tmp).unlink()
    assert res.returncode == 0, res.stdout + res.stderr
