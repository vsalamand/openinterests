"""The shared multiple-comparison ledger (chantier C).

Five domains do not get five budgets. These tests hold the two things
that make the ledger a counter rather than a decoration: it counts
EVERYTHING, and its cap is derived rather than chosen.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

import denominator  # noqa: E402


def test_the_cap_is_derived_from_the_declared_error_budget():
    """Not a chosen number: `n <= log(1-target)/log(1-alpha)`. If someone
    widens the family-wise target, the cap must move with it rather than
    staying at a figure nobody can re-derive — the -0.15R veto line's
    exact failure."""
    expected = math.floor(math.log(1 - denominator.FAMILY_WISE_TARGET)
                          / math.log(1 - denominator.PER_TEST_ALPHA))
    assert denominator.cap() == expected
    assert denominator.cap() == 4


def test_the_ledger_spans_swing_and_intraday():
    """It lived in veto22.py and counted intraday only, so five dead
    swing families were free and every intraday verdict printed a
    denominator smaller than the truth."""
    domains = denominator.by_domain()
    assert "structure" in domains          # swing, backtest_structure V1-V3
    assert "orderflow" in domains          # intraday 2.1/2.2
    assert len(domains) >= 4


def test_a_death_still_counts():
    """The survivorship the denominator exists to price: counting only
    the hypotheses that produced something reportable is how a count
    flatters itself."""
    dead = [e for e in denominator.counted() if "dead" in e[3]]
    assert len(dead) >= 8


def test_a_faulty_instrument_does_not_buy_budget_back():
    """A forgiveness clause was drafted and removed. A faulty pass still
    consumed a look at this tape, and 'claim an instrument fault, reclaim
    budget' is the incentive P3 exists to close — reappearing inside the
    counter. Both T1 populations count: re-entering a family on a
    narrower population is another test, not a free do-over."""
    joined = " ".join(e[2] for e in denominator.counted())
    assert "pooled" in joined and "CVD-confirmed" in joined
    assert len(denominator.counted()) == len(denominator.LEDGER)


def test_the_family_wise_risk_grows_with_the_count():
    assert denominator.family_wise(1) < denominator.family_wise(10)
    assert denominator.family_wise(40) > 0.85
    assert math.isclose(denominator.family_wise(4), 1 - 0.95 ** 4)


def test_the_note_states_the_cap_and_the_current_risk():
    """Every verdict prints this line. It has to carry both numbers: the
    risk we are at, and the ceiling that risk is measured against."""
    note = denominator.note()
    assert f"{len(denominator.counted())} hypotheses" in note
    assert f"cap for a 20% family-wise error is {denominator.cap()}" in note


def test_veto22_prints_the_shared_ledger_not_its_own():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    import veto22
    assert veto22.multiple_comparison_note() == denominator.note()
    assert len(veto22.HYPOTHESES_TESTED) == len(denominator.counted())


def test_every_entry_carries_a_date_domain_and_outcome():
    """An entry missing its outcome is an entry nobody can audit."""
    for entry in denominator.LEDGER:
        date, domain, hypothesis, outcome = entry
        assert len(date) == 10 and date[4] == "-"
        assert domain and hypothesis and outcome


def test_the_coverage_map_and_the_ledger_agree_on_the_untested_domains():
    """docs/COVERAGE-MAP.md claims two whole schools have never received
    a single hypothesis. That claim is checkable against the ledger, so
    it is checked — a coverage map that drifts from the counter is the
    twin-drift defect wearing a document."""
    repo = Path(__file__).resolve().parent.parent
    text = (repo / "docs" / "COVERAGE-MAP.md").read_text(encoding="utf-8")
    domains = denominator.by_domain()
    for never in ("temporal", "cross_asset", "cross-asset"):
        assert never not in domains, (never, domains)
    assert "Temporel — non testé" in text
    assert "Cross-asset — non testé" in text
    # And the ones it calls covered must actually carry entries.
    for covered in ("orderflow", "auction", "positioning"):
        assert domains.get(covered, 0) >= 1, covered


def test_the_coverage_map_states_the_derived_cap():
    """The map's own argument against opening five domains at once rests
    on the cap; if the cap moves, the sentence must move with it."""
    repo = Path(__file__).resolve().parent.parent
    text = (repo / "docs" / "COVERAGE-MAP.md").read_text(encoding="utf-8")
    assert f"vaut {denominator.cap()} hypothèses" in text
