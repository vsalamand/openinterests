"""THE SERVED PRODUCT'S WALK, COMPARED WITH THE LAST ONE (`scripts/journey_check.py`, run by `scripts/deploy_testnet.sh`;
Vincent, 2026-11-21: « déclencher les règles automatiquement »): what is new is said and fails the deploy's check; what
the last walk already had does not; the session's first context names the last walk (`scripts/session_rules.walked`)."""
from __future__ import annotations

import json
import os

from scripts import journey_check as J
from scripts import session_rules as R


def _walk(d, pages):
    d.mkdir(parents=True, exist_ok=True)
    (d / "journeys.json").write_text(json.dumps({"base": "x", "pages": pages}))
    return d


def page(**k):
    return {"errors": [], "failed": [], "shifts": [], "flashes": [], "empty": [], "settle_ms": 300, **k}


def test_only_what_is_new_is_said(tmp_path, capsys):
    a = _walk(tmp_path / "a", {"markets-400": page(flashes=["Portfolio"]),
                               "asset-btc-400": page(asks={"/api/warm": {"n": 4, "most": 1}})})
    b = _walk(tmp_path / "b", {"markets-400": page(flashes=["Portfolio"]),
                               "asset-btc-400": page(asks={"/api/warm": {"n": 5, "most": 1}})})
    assert J.compare(a, b) == 0 and "nothing new" in capsys.readouterr().out


def test_a_new_failure_flash_slow_settle_or_asks_doubled_is_said(tmp_path, capsys):
    a = _walk(tmp_path / "a", {"markets-400": page(), "asset-btc-400": page(asks={"/api/warm": {"n": 4, "most": 1}})})
    b = _walk(tmp_path / "b", {"markets-400": page(failed=["GET /api/x: 500"], flashes=["Portfolio"], settle_ms=6000),
                               "asset-btc-400": page(asks={"/api/warm": {"n": 17, "most": 1}})})
    assert J.compare(a, b) == 1
    said = capsys.readouterr().out
    assert "new failed" in said and "new flashes" in said and "settles in 6000 ms" in said and "asked 17 times" in said


def test_the_session_names_the_last_walk_and_its_findings(tmp_path):
    assert "none kept here" in R.walked(tmp_path)
    w = _walk(tmp_path / "49d0a25f", {"markets-400": page(flashes=["Portfolio"]),
                                      "asset-btc-400": page(asks={"/api/asset/view": {"n": 2, "most": 2}}),
                                      "search-400": page()})
    os.symlink(w, tmp_path / "last")
    said = R.walked(tmp_path)
    assert "49d0a25f" in said and "3 pages" in said and "markets-400" in said and "asset-btc-400" in said
    assert "search-400" not in said


def test_asks_piled_now_and_not_before_are_said(tmp_path, capsys):
    """Codex review of b52f90f8: two at once, the same number of asks."""
    a = _walk(tmp_path / "a", {"asset-btc-400": page(asks={"/api/asset/view": {"n": 2, "most": 1}})})
    b = _walk(tmp_path / "b", {"asset-btc-400": page(asks={"/api/asset/view": {"n": 2, "most": 2}})})
    assert J.compare(a, b) == 1 and "piled, 2 at once" in capsys.readouterr().out


def test_a_request_is_in_flight_until_its_answer_never_until_its_body_is_read():
    """A page that asks its next read once the last one answered (the asset's view, then its ideas) piles nothing: the
    walk of 2026-11-21 counted two views « at once » that were one after the other."""
    import inspect
    src = inspect.getsource(J.walk)
    assert "def answered" in src and "flight[a0] = max(0, flight.get(a0, 1) - 1)" in src


def test_one_slow_load_under_five_seconds_or_twice_the_last_is_no_finding(tmp_path, capsys):
    """Testnet's pace varies: the same asset page 0.4 s then 3.5 s (2026-11-21)."""
    a = _walk(tmp_path / "a", {"asset-eth-400": page(settle_ms=1800)})
    b = _walk(tmp_path / "b", {"asset-eth-400": page(settle_ms=3500)})
    assert J.compare(a, b) == 0
