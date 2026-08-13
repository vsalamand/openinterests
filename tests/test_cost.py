"""Pricing every call — and saying which ones we cannot price.

The tests that matter assert the accounting cannot under-report: no
model falls back to a cheaper one silently, and a row we cannot price is
counted and named rather than dropped.
"""
from openinterests import cost


def test_fable_is_not_priced_as_opus():
    """The defect this file had for a month. `_RATES_BY_MODEL.get(model,
    default)` priced every claude-fable-5 call at Opus rates — half of
    what Fable bills — and a fallback that looks like a hit cannot be
    audited."""
    fable = cost.price_tokens("claude-fable-5", 1_000_000, 0)
    opus = cost.price_tokens("claude-opus-5", 1_000_000, 0)
    assert fable == 10.0 and opus == 5.0
    assert fable == 2 * opus


def test_an_unknown_model_is_unpriced_not_defaulted():
    """A defaulted number reads as a measurement — the same discipline
    the fill census uses for a missing candle."""
    assert cost.price_tokens("some-model-we-never-saw", 1_000, 1_000) is None
    assert cost.rate("some-model-we-never-saw") is None


def test_every_vendor_the_panel_calls_has_a_rate():
    """The panel's four voices were the biggest unpriced bucket in the
    30-day census: 42 calls carrying tokens and no cost."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "panel", Path(__file__).resolve().parent.parent / "analysis"
        / "panel.py")
    panel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(panel)
    for model in (panel.OPENAI_MODEL, panel.XAI_MODEL, panel.GEMINI_MODEL,
                  *panel.ANTHROPIC_MODELS, *panel.FRONTIER_ANTHROPIC_MODELS,
                  *panel.CHART_VISION_MODELS):
        assert cost.rate(model) is not None, f"{model} has no rate"


def test_the_summary_reports_the_hole_beside_the_total():
    """A budget line that silently omits what it cannot price is a floor
    presented as a total."""
    out = cost.summarise([
        {"product": "swing", "cost_usd": 1.5},
        {"product": "panel", "models": ["claude-sonnet-5"],
         "tokens_in": 1_000_000, "tokens_out": 0},
        {"product": "panel", "models": ["mystery-model"],
         "tokens_in": 1_000_000, "tokens_out": 0},
    ])
    assert out["total_usd"] == 4.5          # 1.5 + 3.0, the third unpriced
    assert out["priced"] == 2 and out["unpriced"] == 1
    assert out["unpriced_models"] == {"mystery-model": 1}
    assert out["by_product"]["swing"] == 1.5


def test_a_row_with_no_tokens_at_all_is_not_counted_as_unpriced():
    """A metrics row that never billed anything is not a hole — calling
    it one would inflate the reported gap and hide the real ones."""
    out = cost.summarise([{"product": "checkin", "models": ["x"]}])
    assert out["unpriced"] == 0 and out["total_usd"] == 0.0


def test_a_multi_model_round_splits_its_tokens_evenly_and_says_so():
    """Several voices serve one panel round and the journal keeps no
    per-model counts. An even split is a declared convention; an
    invented split would be an invented number."""
    out = cost.summarise([{"product": "panel",
                           "models": ["claude-sonnet-5", "claude-fable-5"],
                           "tokens_in": 2_000_000, "tokens_out": 0}])
    assert out["total_usd"] == 13.0          # 1M at 3.0 + 1M at 10.0


def test_the_table_is_dated():
    """Vendor prices moved twice this month. A rate table with no date
    is one nobody can audit."""
    assert cost.AS_OF == "2026-08-13"
