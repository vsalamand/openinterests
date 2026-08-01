"""Event-driven regeneration — post-close trigger check (no network)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def _load(name):
    path = Path(__file__).resolve().parent.parent.parent / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


NOW = 1784701800  # 2026-07-22 06:30 UTC (any post-close moment works)
FIX = Path(__file__).resolve().parent.parent / "fixtures"
GOLDEN = json.loads((FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8"))


def _swing_read(up=65450, dn=63700):
    d = json.loads(json.dumps(GOLDEN))
    d["meta"]["cadence"] = "swing-2x-week"
    d["levels"][0]["trigger"]["value"] = up
    d["levels"][1]["trigger"]["value"] = dn
    return d


def _day(day_start, close):
    return [{"t": day_start + i * 14400, "o": close, "h": close, "l": close,
             "c": close, "vb": 1.0, "vs": 1.0} for i in range(6)]


def _getter_for(close):
    # Binance klines URL -> raw kline rows the adapter parses.
    def getter(url, **kw):
        assert "klines" in url
        rows = []
        for c in _day(1784592000, close):  # Jul 21, complete UTC day
            rows.append([c["t"] * 1000, c["o"], c["h"], c["l"], c["c"], 2.0,
                         0, 0, 0, 1.0])
        return rows
    return getter


def test_no_standing_read_or_intact_bias_means_no_run(tmp_path):
    ec = _load("event_check")
    # Empty briefs dir -> nothing standing -> no break.
    assert ec.check(now_ts=NOW, briefs_dir=tmp_path, assets=("BTC",),
                    getter=_getter_for(64500)) == []
    # Standing read with closes INSIDE the triggers -> intact.
    (tmp_path / "2026-07-20-BTC.read.json").write_text(
        json.dumps(_swing_read()), encoding="utf-8")
    assert ec.check(now_ts=NOW, briefs_dir=tmp_path, assets=("BTC",),
                    getter=_getter_for(64500)) == []


def test_broken_close_fires_runner_for_that_asset_only(tmp_path):
    ec = _load("event_check")
    (tmp_path / "2026-07-20-BTC.read.json").write_text(
        json.dumps(_swing_read()), encoding="utf-8")
    # Close above the 65,450 up trigger -> BTC broken; no ETH read -> intact.
    broken = ec.check(now_ts=NOW, briefs_dir=tmp_path, assets=("BTC", "ETH"),
                      getter=_getter_for(65600))
    assert broken == ["BTC"]

    calls = []
    rc = ec.main(runner=lambda env: calls.append(env) or 0, now_ts=NOW,
                 env={"OI_ASSETS": "BTC,ETH"},
                 checker=lambda *, now_ts, assets: ["BTC"])
    assert rc == 0
    assert calls[0]["OI_ASSETS"] == "BTC"  # ETH untouched, not regenerated

    quiet = ec.main(runner=lambda env: calls.append(env) or 0, now_ts=NOW,
                    env={"OI_ASSETS": "BTC,ETH"},
                    checker=lambda *, now_ts, assets: [])
    assert quiet == 0 and len(calls) == 1  # no break -> runner never fires


def test_data_failure_is_safe_and_silent(tmp_path):
    ec = _load("event_check")
    (tmp_path / "2026-07-20-BTC.read.json").write_text(
        json.dumps(_swing_read()), encoding="utf-8")

    def boom(url, **kw):
        raise RuntimeError("boom")

    assert ec.check(now_ts=NOW, briefs_dir=tmp_path, assets=("BTC",),
                    getter=boom) == []


def test_morning_checkin_references_the_overnight_brief(tmp_path):
    # Event night: the 00:15 run wrote TODAY's read. The 06:30 check-in must
    # reference it (include_today) instead of falling through to a resend.
    from openinterests import levels_tracker
    (tmp_path / "2026-07-22-BTC.read.json").write_text(
        json.dumps(_swing_read()), encoding="utf-8")
    got = levels_tracker.latest_prior_read(tmp_path, "2026-07-22", asset="BTC",
                                           include_today=True)
    assert got is not None
    # The strict (default) variant still ignores today's read.
    assert levels_tracker.latest_prior_read(
        tmp_path, "2026-07-22", asset="BTC") is None
