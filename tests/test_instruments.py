"""What each instrument IS — the class, declared and never inferred.

The tests that matter assert the taxonomy cannot lie: no instrument
reaches the scan unclassified, the class never becomes a cohort key,
and nothing is classified by matching substrings of its name.
"""
import ast
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.intraday import instruments as I   # noqa: E402


def _declared(name):
    tree = ast.parse((REPO / "scripts" / "intraday_scan.py").read_text())
    return next(ast.literal_eval(n.value) for n in ast.walk(tree)
                if isinstance(n, ast.Assign)
                and getattr(n.targets[0], "id", "") == name)


def test_every_scanned_instrument_is_classified():
    """An unclassified instrument lands in `unknown` and pools with
    everything else in exactly the aggregate this file exists to split.
    Adding one to ASSETS without listing it here has to fail here."""
    for asset in _declared("ASSETS"):
        assert I.asset_class(asset) != "unknown", f"{asset} unclassified"
        assert I.asset_class(asset) in I.CLASSES


def test_nothing_is_classified_by_matching_its_name():
    """The failure this file was written for: a probe classed FARTCOIN
    as a real-world asset because its name contains COIN, PENGU and
    MOODENG because of NG, and HMSTR because of MSTR. MSTR is an equity
    and HMSTR is a hamster meme coin, and no rule over strings tells
    them apart."""
    for trap in ("FARTCOIN", "PENGU", "MOODENG", "HMSTR"):
        assert I.asset_class(trap) == "unknown"
        assert not I.is_rwa(trap)


def test_the_deployer_prefix_is_part_of_the_identity():
    """SILVER exists on five HIP-3 books with wildly different
    liquidity. Dropping the prefix would pool two markets into one row."""
    assert I.asset_class("xyz:SILVER") == "commodity"
    assert I.asset_class("SILVER") == "unknown"
    assert I.VENUE_OF["xyz:SILVER"] == "hyperliquid"


def test_the_rwa_instruments_are_split_by_kind_not_lumped_together():
    """"RWA" is not a class: an index and a barrel of oil behave
    differently, and a single bucket would hide exactly the comparison
    the instruments were added for."""
    classes = {I.asset_class(a) for a in _declared("ASSETS")}
    assert {"crypto", "equity_index", "commodity"} <= classes


def test_a_hyperliquid_instrument_has_no_taker_split():
    """Same constraint as HYPE, one book over: HL serves OHLCV with no
    buy/sell breakdown on ANY of its books, so the flow families cannot
    run on the RWA either."""
    assert "hyperliquid" not in I.TAKER_SPLIT_VENUES
    scan = _scan()
    for asset in _declared("ASSETS"):
        expected = I.VENUE_OF.get(asset, "binance") == "binance"
        assert scan.has_taker_flow(asset) is expected


def test_the_class_is_a_slice_and_never_a_cohort():
    """The design decision that matters, and it runs against intuition.
    Cohorting by class would divide N by the number of classes — the
    exact constraint the instrument programme exists to relieve."""
    sys.path.insert(0, str(REPO / "analysis"))
    import r_attribution as ra
    rows = [{"arm": "raw", "ruleset": "intraday-2.7", "asset": "BTC",
             "asset_class": "crypto", "day": "2026-08-13", "r": 1.0},
            {"arm": "raw", "ruleset": "intraday-2.7", "asset": "xyz:GOLD",
             "asset_class": "commodity", "day": "2026-08-13", "r": -1.0}]
    assert set(ra.cohorts(rows)) == {"intraday-2.7"}     # ONE cohort
    text = ra.render({"rows": rows,
                      "cohorts": {"intraday-2.7": ra.analyse(rows)}})
    assert "asset_class" in text and "commodity" in text  # but reported


def _scan():
    spec = importlib.util.spec_from_file_location(
        "scan_inst", REPO / "scripts" / "intraday_scan.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_colon_never_reaches_a_filename():
    """`xyz:SP500` is legal on ext4 and a trap in every shell glob and
    log grep this project already relies on."""
    scan = _scan()
    for asset in _declared("ASSETS"):
        assert ":" not in str(scan.cache_path(asset))
    assert scan.slug("xyz:SP500") == "xyz-SP500"


def test_the_flow_gate_opens_on_DATA_not_on_a_venue_name():
    """The collector is worthless if the gate stays keyed on the venue:
    the split would be collected and never read. It opens by itself as
    coverage improves, with no constant to flip."""
    scan = _scan()
    assert scan.has_taker_flow("BTC") is True            # venue serves it
    assert scan.has_taker_flow("xyz:GOLD") is False      # nothing collected
    covered = [{"t": 1, "tb": 1.0}, {"t": 2, "tb": 2.0}]
    assert scan.has_taker_flow("xyz:GOLD", covered) is True


def test_one_uncovered_bar_closes_the_gate_for_the_whole_day():
    """`detect22` reads taker volume as `float(tb or 0)`, so a single
    missing bar computes delta = -volume and injects ONE fabricated
    capitulation into a percentile drawn from real ones. A partial split
    is worse than none."""
    scan = _scan()
    mixed = [{"t": 1, "tb": 1.0}, {"t": 2}, {"t": 3, "tb": 3.0}]
    assert scan.has_taker_flow("xyz:GOLD", mixed) is False
