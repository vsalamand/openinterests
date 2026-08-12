"""The P3 reopening quota (docs/RESEARCH-INTEGRITY.md, P3).

The rule was declared "fixe et public" on 2026-08-11 and counted
nowhere. These tests are the counting — and the one that matters is the
one asserting a third grant in a quarter is impossible to record
silently.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

import p3_quota  # noqa: E402


def test_the_quarter_is_derived_from_the_date():
    assert p3_quota.quarter_of("2026-08-11") == "2026Q3"
    assert p3_quota.quarter_of("2026-01-02") == "2026Q1"
    assert p3_quota.quarter_of("2026-12-31") == "2026Q4"


def test_only_granted_requests_spend_a_token():
    """A refusal costs nothing — but it is still recorded, because a
    refusal that leaves no trace cannot be told from a request never
    made."""
    granted = [r for r in p3_quota.REQUESTS if r[3] == "granted"]
    assert p3_quota.spent("2026Q3") == len(granted)


def test_an_outcome_row_records_what_a_token_bought_without_spending_one():
    """A spent token with no recorded result is a token nobody can audit.
    The outcome rides the register and must not read as a second
    reopening."""
    outcomes = [r for r in p3_quota.REQUESTS if r[3] == "outcome"]
    assert len(outcomes) == 1
    assert "worse" in outcomes[0][4].lower()
    assert p3_quota.spent("2026Q3") == p3_quota.TOKENS_PER_QUARTER


def test_the_quarter_is_now_exhausted():
    """Both tokens are spent: T1 sweep-reclaim, then the V1-V5
    re-measurement granted on 2026-08-11. Nothing can be reopened before
    October, whatever the re-measurement finds — which is the point of a
    fixed quota rather than a discretionary one."""
    assert p3_quota.spent("2026Q3") == p3_quota.TOKENS_PER_QUARTER
    assert p3_quota.remaining("2026Q3") == 0
    assert p3_quota.pending("2026Q3") == ()


def test_the_quota_cannot_go_negative_but_the_ledger_can_exceed_it():
    """`remaining` clamps at zero so the display stays sane; the LEDGER
    does not, so an over-spend is visible as data rather than absorbed
    by the counter. A quota that hides its own breach is worthless."""
    q = "2026Q9"
    extra = tuple([(f"2026-08-{d:02d}", q, f"fam{d}", "granted", "x")
                   for d in (1, 2, 3)])
    original = p3_quota.REQUESTS
    try:
        p3_quota.REQUESTS = original + extra
        assert p3_quota.spent(q) == 3           # the truth
        assert p3_quota.remaining(q) == 0       # the display
    finally:
        p3_quota.REQUESTS = original


def test_every_request_names_what_was_demonstrated():
    """P3's whole content: a reopening needs a cited defect, never an
    invoked doubt. A row with an empty justification is a row that would
    let a doubt through."""
    for date, quarter, family, verdict, why in p3_quota.REQUESTS:
        assert verdict in ("granted", "refused", "pending",
                           "outcome"), verdict
        assert len(why) > 80, family
        assert p3_quota.quarter_of(date) == quarter


def test_the_dashboard_line_states_spent_and_remaining():
    """The plan requires the dashboard to carry "jetons P3
    consommés/restants". This is that line."""
    text = p3_quota.line("2026Q3")
    assert "2/2 jetons" in text and "0 restant" in text
    assert "en attente" not in text
