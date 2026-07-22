from __future__ import annotations

from openinterests.data.adapters.etf import fetch_etf_flow
from openinterests.data.compute.etf import build_etf

# Fixed clock: 2026-07-22T00:00:00Z
NOW = 1784678400


def _ts(date):
    from datetime import datetime, timezone
    return int(datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


# --- build_etf ---------------------------------------------------------------

def test_manual_confirmed_passes_through():
    manual = {"date": "2026-07-22", "net_musd": 181.0, "source": "Farside", "status": "confirmed"}
    out = build_etf(manual, None, NOW)
    assert out == manual


def test_manual_without_status_defaults_to_manual_when_scored():
    manual = {"date": "2026-07-22", "net_musd": 90.0, "source": "manual"}
    out = build_etf(manual, None, NOW)
    assert out["status"] == "manual"
    assert out["net_musd"] == 90.0


def test_manual_stale_date_drops_number_and_marks_stale():
    manual = {"date": "2026-07-10", "net_musd": 500.0, "source": "Farside", "status": "confirmed",
              "note": "big day"}
    out = build_etf(manual, None, NOW)
    assert out["status"] == "stale"
    assert "net_musd" not in out
    assert out["note"].endswith("(stale)")
    assert out["date"] == "2026-07-10"


def test_manual_exactly_two_days_old_is_not_stale():
    # boundary: 2 days old exactly is NOT more-than-2-days -> still scored
    two_days_ago = "2026-07-20"
    manual = {"date": two_days_ago, "net_musd": 12.0, "status": "confirmed"}
    out = build_etf(manual, None, NOW)
    assert out["status"] == "confirmed"
    assert out["net_musd"] == 12.0


def test_conflicting_manual_no_number_passes_through():
    manual = {"date": "2026-07-22", "status": "conflicting",
              "note": "+181 CryptoBriefing vs -259 Bitbo"}
    out = build_etf(manual, None, NOW)
    assert out["status"] == "conflicting"
    assert "net_musd" not in out or out["net_musd"] is None


def test_no_manual_no_auto_is_unavailable():
    out = build_etf(None, None, NOW)
    assert out["status"] == "unavailable"
    assert out["net_musd"] is None
    assert out["source"] is None


def test_auto_used_when_no_manual():
    auto = {"date": "2026-07-22", "net_musd": 42.0, "source": "Farside", "status": "confirmed"}
    out = build_etf(None, auto, NOW)
    assert out == auto


def test_manual_preferred_over_auto():
    manual = {"date": "2026-07-22", "net_musd": 181.0, "status": "confirmed"}
    auto = {"date": "2026-07-22", "net_musd": 42.0, "status": "confirmed"}
    assert build_etf(manual, auto, NOW)["net_musd"] == 181.0


def test_always_returns_dict_with_status():
    for m, a in [(None, None), ({"date": "2026-07-22", "net_musd": 1.0}, None),
                 (None, {"status": "confirmed"})]:
        out = build_etf(m, a, NOW)
        assert isinstance(out, dict) and "status" in out


# --- fetch_etf_flow ----------------------------------------------------------

def test_fetch_returns_none_when_getter_raises():
    def boom(url, headers=None, timeout=25):
        raise RuntimeError("403 Forbidden")
    assert fetch_etf_flow(getter=boom) is None


def test_fetch_returns_none_on_empty_or_nonstring():
    assert fetch_etf_flow(getter=lambda *a, **k: None) is None
    assert fetch_etf_flow(getter=lambda *a, **k: "") is None
    assert fetch_etf_flow(getter=lambda *a, **k: {"not": "html"}) is None


def test_fetch_parses_farside_like_table():
    html = """
    <table>
      <thead><tr><th>Date</th><th>IBIT</th><th>Total</th></tr></thead>
      <tbody>
        <tr><td>21 Jul 2026</td><td>100.0</td><td>150.0</td></tr>
        <tr><td>22 Jul 2026</td><td>200.0</td><td>181.0</td></tr>
      </tbody>
    </table>
    """
    out = fetch_etf_flow(getter=lambda *a, **k: html)
    assert out == {"net_musd": 181.0, "date": "2026-07-22", "source": "Farside", "status": "confirmed"}


def test_fetch_parses_negative_total_in_parentheses():
    html = """
    <table>
      <tr><th>Date</th><th>Total</th></tr>
      <tr><td>22 Jul 2026</td><td>(259.0)</td></tr>
    </table>
    """
    out = fetch_etf_flow(getter=lambda *a, **k: html)
    assert out["net_musd"] == -259.0
    assert out["date"] == "2026-07-22"
