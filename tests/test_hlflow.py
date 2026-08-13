"""Hyperliquid taker flow — and the coverage that decides if it counts.

The tests that matter assert the collector cannot pass off a sample as
a census: an unmeasured coverage is never a full one, a thin bucket
writes no split at all, and overlapping polls deduplicate exactly.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.intraday import hlflow as hf   # noqa: E402

T0 = 1_786_641_300          # a 5m boundary, in seconds


def _t(tid, side="B", sz=1.0, offset=0):
    return {"tid": tid, "side": side, "sz": str(sz),
            "time": (T0 + offset) * 1000}


def test_overlapping_polls_deduplicate_on_the_trade_id():
    """Two calls seconds apart return the same recent trades. Without
    tid dedupe the volume would double and the delta with it — and no
    clock reasoning is needed, which is the point of using the id."""
    acc = hf.fold([_t(1), _t(2), _t(3)])
    hf.fold([_t(2), _t(3), _t(4)], into=acc)
    assert acc[T0]["seen"] == 4
    assert acc[T0]["v"] == 4.0


def test_the_buy_side_is_the_aggressor_side():
    """"B" means the BUYER was the taker — the same convention Binance's
    `vb` carries, which is what makes the two comparable at all."""
    acc = hf.fold([_t(1, "B", 3.0), _t(2, "A", 1.0)])
    assert acc[T0]["v"] == 4.0 and acc[T0]["tb"] == 3.0


def test_trades_land_in_their_own_five_minute_bucket():
    acc = hf.fold([_t(1, offset=0), _t(2, offset=299), _t(3, offset=300)])
    assert sorted(acc) == [T0, T0 + 300]
    assert acc[T0]["seen"] == 2 and acc[T0 + 300]["seen"] == 1


def test_an_unmeasured_coverage_is_not_a_full_one():
    """The single change that would turn this module into a lie:
    defaulting an unknown venue trade count to full coverage."""
    acc = hf.fold([_t(1)])
    assert hf.coverage(acc[T0], None) is None
    assert hf.coverage(acc[T0], 0) is None
    row = hf.row_for(T0, acc[T0], None)
    assert "tb" not in row and row["coverage"] is None


def test_a_thin_bucket_writes_no_split_at_all():
    """A delta from 7% of the tape is not a weak signal, it is a
    different quantity wearing the same name — R-01. And a ZERO would be
    worse still: detect22 reads `float(tb or 0)`, so it would compute
    delta = -volume and put the instrument in permanent fabricated
    selling."""
    acc = hf.fold([_t(i) for i in range(10)])
    row = hf.row_for(T0, acc[T0], 145)          # 10 of 145 seen
    assert "tb" not in row
    assert row["coverage"] < 0.1
    assert row["v"] > 0                         # volume is still recorded


def test_a_covered_bucket_writes_its_split():
    acc = hf.fold([_t(i, "B" if i % 2 else "A") for i in range(18)])
    row = hf.row_for(T0, acc[T0], 20)           # 18 of 20 = 90%
    assert row["tb"] == 9.0 and row["coverage"] == 0.9


def test_usable_returns_only_the_trustworthy_buckets():
    rows = [{"t": 1, "tb": 5.0}, {"t": 2, "v": 3.0}, {"t": 3, "tb": 1.0}]
    assert hf.usable(rows) == {1: 5.0, 3: 1.0}


def test_the_report_leads_with_coverage():
    """A collector that printed volumes and hid its coverage would be
    reporting confidence it has not earned."""
    rows = [hf.row_for(T0, hf.fold([_t(i) for i in range(10)])[T0], 145)]
    text = hf.report(rows)
    assert "couverture" in text and "0 exploitable" in text
    assert hf.report([]).startswith("Aucun bucket")


# ------------------------------------------------- the store

def test_an_impossible_bucket_never_reaches_the_disk(tmp_path):
    """A taker split larger than the volume it is drawn from is not a
    weak measurement, it is an impossible one — and it would enter a
    percentile without ever announcing itself. The reference validates
    THEN writes, and the order is the whole point."""
    store = hf.FlowStore(tmp_path / "f.jsonl")
    bad = {"t": T0, "v": 10.0, "seen": 5, "coverage": 1.0, "tb": 11.0}
    try:
        store.append([bad])
        raise AssertionError("an impossible bucket was accepted")
    except hf.InvalidBucket as e:
        assert "> volume" in str(e)
    assert store.is_pristine()          # nothing was written at all


def test_a_misaligned_bucket_is_refused(tmp_path):
    store = hf.FlowStore(tmp_path / "f.jsonl")
    try:
        store.append([{"t": T0 + 7, "v": 1.0, "seen": 1}])
        raise AssertionError("a misaligned bucket was accepted")
    except hf.InvalidBucket as e:
        assert "aligné" in str(e)


def test_a_split_below_the_coverage_bar_is_refused_at_the_store(tmp_path):
    """Defence in depth: `row_for` already withholds it, and the store
    refuses it again. The two guards are not redundant — one protects
    the collector's path, the other protects every future writer."""
    store = hf.FlowStore(tmp_path / "f.jsonl")
    try:
        store.append([{"t": T0, "v": 10.0, "seen": 1, "coverage": 0.1,
                       "tb": 5.0}])
        raise AssertionError("an under-covered split was accepted")
    except hf.InvalidBucket as e:
        assert "couverture" in str(e)


def test_out_of_order_buckets_are_caught(tmp_path):
    """Grok's Risk seat named this hole: nothing tested retrograde ids
    or clock skew, so an out-of-order write would have been accepted and
    every later read would have silently mixed two orderings."""
    store = hf.FlowStore(tmp_path / "f.jsonl")
    try:
        store.sync([{"t": T0 + 300, "v": 1.0, "seen": 1},
                    {"t": T0 + 300, "v": 1.0, "seen": 1}])
        raise AssertionError("duplicate timestamps were accepted")
    except hf.InvalidBucket as e:
        assert "monotones" in str(e)


def test_a_torn_line_costs_one_row_not_the_file(tmp_path):
    """What non-atomic appends produce. Refusing the whole file would
    throw away weeks of collection that cannot be recovered, over one
    bad tail."""
    path = tmp_path / "f.jsonl"
    path.write_text('{"t": 1786641300, "v": 1.0, "seen": 1}\n{"t": 178664',
                    encoding="utf-8")
    assert len(hf.FlowStore(path).load()) == 1


def test_the_rewrite_is_atomic_and_leaves_no_temp_behind(tmp_path):
    store = hf.FlowStore(tmp_path / "f.jsonl")
    store.sync([{"t": T0, "v": 1.0, "seen": 1},
                {"t": T0 + 300, "v": 2.0, "seen": 2}])
    assert len(store.load()) == 2
    leftovers = [p for p in tmp_path.iterdir() if p.name != "f.jsonl"]
    assert leftovers == []


def test_pruning_bounds_the_journal(tmp_path):
    """Gemini's CTO named the failure this prevents: "le disque saturé
    par un WAL non borné". BTC alone prints ~415k trades a day, and on a
    961 MB box an unbounded journal is a silent death."""
    store = hf.FlowStore(tmp_path / "f.jsonl")
    store.sync([{"t": T0 + i * 300, "v": 1.0, "seen": 1} for i in range(10)])
    assert store.prune(T0 + 5 * 300) == 5
    assert [r["t"] for r in store.load()] == [T0 + i * 300 for i in range(5, 10)]


def test_appending_the_same_bucket_twice_writes_once(tmp_path):
    store = hf.FlowStore(tmp_path / "f.jsonl")
    row = {"t": T0, "v": 1.0, "seen": 1}
    assert store.append([row]) == 1
    assert store.append([row]) == 0
