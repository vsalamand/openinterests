"""Refusing to act on stale data — the reference's DataTooOld, ported.

The tests that matter assert the refusal is real and NAMED: an empty
cache is the most stale a cache can be, a skip says why, and one dead
instrument never stops the others.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.intraday import freshness as fr   # noqa: E402

NOW = 1_786_650_000


def _rows(*ages_s):
    return [{"t": NOW - a} for a in ages_s]


def test_fresh_data_passes():
    assert fr.is_stale(_rows(60, 300), NOW) is False
    assert fr.reason("BTC", _rows(60), NOW) is None


def test_an_empty_cache_is_the_most_stale_a_cache_can_be():
    """The HYPE defect: an absent cache looked like nothing at all and
    emitted nothing for two days while the system reported health."""
    assert fr.is_stale([], NOW) is True
    assert fr.age_of([], NOW) is None
    assert "aucune donnée" in fr.reason("HYPE", [], NOW)


def test_stale_data_is_refused_and_says_how_stale():
    """A skip that says nothing is indistinguishable from a quiet
    market, which is the difference between "the feed died" and "there
    were no setups"."""
    text = fr.reason("BTC", _rows(3 * 3600), NOW)
    assert text and "périmé" in text and "180 min" in text


def test_positioning_gets_a_wider_window_than_candles():
    """The reference's split: its liquidity data carries a two-day
    window because it is "not as critical as candle data". Open interest
    polls hourly and funding settles every eight hours, so the candle
    window would reject them permanently — and they only ever CONDITION
    a setup the candles already produced."""
    hour_old = _rows(3600)
    assert fr.is_stale(hour_old, NOW, fr.CANDLES_MAX_AGE_S) is True
    assert fr.is_stale(hour_old, NOW, fr.POSITIONING_MAX_AGE_S) is False


def test_the_age_is_the_most_recent_row_not_the_first():
    assert fr.age_of(_rows(9000, 60, 4000), NOW) == 60


def test_a_stale_instrument_is_skipped_and_counted_never_raised(
        tmp_path, monkeypatch):
    """One instrument's silence must not stop the other twelve — the
    rule the asset loop already follows. What must never happen is the
    third option we had: emitting anyway."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "scan_fresh", REPO / "scripts" / "intraday_scan.py")
    scan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scan)
    monkeypatch.setattr(scan, "ASSETS", ("BTC",))
    monkeypatch.setattr(scan, "CACHE_DIR", tmp_path)
    said = []
    summary = scan.scan_once(
        NOW, cards_path=tmp_path / "c.jsonl",
        filtered_path=tmp_path / "f.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [],      # nothing ever arrives
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=said.append)
    assert summary["cards"] == 0
    assert summary.get("stale") == 1
    assert any("aucune donnée" in s for s in said)
