"""WHAT MAINNET RECEIVES OF THE OI LEVELS (study 102-oi-levels, slice 1): one file, the collector's public bundle, pulled
over HTTPS by `scripts/machine/oi_levels_pull.py`. Aggregates only: a file carrying an account's address is refused
whole and nothing is replaced; a source away leaves the documents to age, never an error."""
from __future__ import annotations

import gzip
import importlib.util
import json
from pathlib import Path

from openinterests.market import oi_levels as L

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("oi_levels_pull", ROOT / "scripts" / "machine" / "oi_levels_pull.py")
pull = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pull)
NOW = 1_800_000_000_000
SRC = "https://collector.example/public/oi-levels/"


def doc(coin="BTC", at=NOW):
    return L.aggregate(coin, [(1.0, 100.0, 80.0, at), (-1.0, 101.0, 120.0, at)], mark=100.0, oi=2.0, now_ms=at)


def bundle(docs, published=NOW):
    lines = [L.summary_line(d) for d in docs.values()]
    return gzip.compress(json.dumps({"as_of_ms": NOW, "published_ms": published, "collector": {"accounts": 2}, "markets": lines,
                                     "docs": docs}).encode())


def serve(files):
    def get(url):
        if url not in files:
            raise OSError("404")
        return files[url]
    return get


def test_the_one_file_is_written_per_market_with_its_summary(tmp_path):
    files = {SRC + "latest.json.gz": bundle({"BTC": doc(), "xyz:GOLD": doc("xyz:GOLD")})}
    said = pull.pull(tmp_path, source=SRC, get=serve(files), now_ms=NOW)
    out = tmp_path / "oi-levels"
    assert said["ok"] and said["markets"] == 2 and said["why"] is None
    kept = json.loads((out / "BTC.json").read_text())
    assert {k: v for k, v in kept.items() if k != "levels"} == doc() and kept["levels"] == L.levels(doc())
    assert json.loads((out / "xyz_GOLD.json").read_text())["coin"] == "xyz:GOLD"
    summary = json.loads((out / "summary.json").read_text())
    assert [m["coin"] for m in summary["markets"]] == ["BTC", "xyz:GOLD"] and "docs" not in summary
    assert L.nearest(summary["markets"][0], "long_liq", NOW) not in (L.STALE, L.NOT_READ)


def test_the_side_each_group_holds_is_said_once_for_every_market_from_figures_understood(tmp_path):
    docs = {"BTC": doc(), "ETH": doc("ETH"), "SOL": doc("SOL")}
    docs["BTC"]["groups"] = {"top": [30, 70, 5, 6, 9, 20], "whales": [1, 1, 1, 1, 1, 1], "retail": [2, 1, 9, 9, 1, 1], "known": 1}
    docs["ETH"]["groups"] = {"top": "0"}
    got = json.loads(gzip.decompress(bundle(docs)))
    got["markets"] = [dict(x, held={"top": {"long": 9}}, as_of_ms=NOW + 9, share="0.9") for x in got["markets"]] + ["x", {"held": 1}, {"coin": []}]        # never the file's own
    assert pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": gzip.compress(json.dumps(got).encode())}), now_ms=NOW)["ok"]
    lines = L.lines(tmp_path)
    assert lines["BTC"]["held"]["top"]["long"] == 0.3 and lines["BTC"]["held"]["whales"] is None
    assert lines["BTC"]["as_of_ms"] == NOW and set(lines) == {"BTC"} and L.lines(tmp_path / "none") == {}
    #: A LINE NOT UNDERSTOOD IS LEFT OUT ALONE: every page's render reads this file
    good, path = lines["BTC"], tmp_path / L.SUMMARY
    bad = [dict(good, coin="A", share="0.9"), dict(good, coin="B", held="x"), dict(good, coin="C", held={"top": {"long": None}}),
           dict(good, coin="D", as_of_ms="1"), {"coin": []}, {}, 3]
    path.write_text(json.dumps({"markets": [*bad, good, dict(good, coin="E", share=1.02)]}))      # read a little over the open interest
    assert L.lines(tmp_path) == {"BTC": good, "E": dict(good, coin="E", share=1.02)}


def test_a_file_carrying_an_address_is_refused_whole_and_nothing_replaced(tmp_path):
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc()})}), now_ms=NOW)
    before = (tmp_path / "oi-levels" / "BTC.json").read_bytes()
    leaked = doc(at=NOW + 300_000)
    leaked["coverage"]["largest"] = "0x" + "ab" * 20
    said = pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": leaked})}),
                     now_ms=NOW + 300_000)
    assert not said["ok"] and "address" in said["why"]
    assert (tmp_path / "oi-levels" / "BTC.json").read_bytes() == before


def test_a_source_away_replaces_nothing_and_the_documents_age_to_not_read(tmp_path):
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc()})}), now_ms=NOW)
    said = pull.pull(tmp_path, source=SRC, get=serve({}), now_ms=NOW + 2 * L.NOT_READ_MS)
    assert not said["ok"] and "OSError" in said["why"]
    line = json.loads((tmp_path / "oi-levels" / "summary.json").read_text())["markets"][0]
    assert L.nearest(line, "long_liq", NOW + 2 * L.NOT_READ_MS) == L.NOT_READ
    assert json.loads((tmp_path / "oi-levels" / "pull.json").read_text())["ok"] is False
    assert pull.main([], {"OI_MOMENTUM_DIR": str(tmp_path), "OI_LEVELS_SOURCE": "http://127.0.0.1:9/"}) == 0


def test_a_hostile_file_is_refused_whole_and_never_fails_the_run(tmp_path):
    """ADVERSARIAL REVIEW OF #1808: ten megabytes of compressed zeros, a coin name no market carries, more markets than
    any listing, a date ahead of the clock — each refused before anything is written; a disk refusing the writes said,
    never raised; a run stopped mid-write leaves nothing the next one keeps."""
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc()})}), now_ms=NOW)
    out = tmp_path / "oi-levels"
    before = (out / "BTC.json").read_bytes()
    bomb = gzip.compress(b"0" * (pull.MAX_UNZIPPED + 1))
    many = {f"C{i}": doc(f"C{i}") for i in range(pull.MAX_MARKETS + 1)}
    ahead = doc(at=NOW + 2 * L.AHEAD_MS)
    for data, why in ((bomb, "decompressed"), (bundle({"x" * 300: doc("x" * 300)}), "not understood"),
                      (bundle({"a\x00b": doc("a\x00b")}), "not understood"), (bundle(many), "markets"),
                      (bundle({"BTC": ahead}), "ahead"), (gzip.compress(b"{}")[:-4], "truncated")):
        said = pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": data}), now_ms=NOW)
        assert not said["ok"] and why in said["why"], said
        assert (out / "BTC.json").read_bytes() == before and sorted(p.name for p in out.glob("*.json")) == [
            "BTC.json", "pull.json", "summary.json"]
    (out / ".ETH.json.123.tmp").write_text("{")
    real = pull._write

    def full(path, data):
        if path.name != "pull.json":
            raise OSError(28, "No space left on device")
        real(path, data)
    pull._write = full
    try:
        said = pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc()})}), now_ms=NOW)
    finally:
        pull._write = real
    assert not said["ok"] and "not written" in said["why"] and not (out / ".ETH.json.123.tmp").exists()
    assert L.state({"as_of_ms": NOW + 2 * L.AHEAD_MS}, NOW)[0] == L.NOT_READ


def test_a_level_shown_stays_from_one_pull_to_the_next_while_the_price_is_at_it(tmp_path):
    def at(mark, now):
        held = [(20.0, 95.0, None, now), (10.0, 90.0, None, now)]
        pull.pull(tmp_path, source=SRC, now_ms=now, get=serve({SRC + "latest.json.gz": bundle(
            {"BTC": L.aggregate("BTC", held, mark=mark, oi=50.0, now_ms=now)})}))
        return L.load(tmp_path, "BTC")["levels"]["wall_below"]["price"]
    assert at(100.0, NOW) == 95.0 and at(95.5, NOW + 300_000) == 95.0


def test_a_row_not_understood_refuses_the_file_whole(tmp_path):
    for bad in ([1.0, 2.0], [1.0, 2.0, 0, 0, 1, 0, 1.5], [1.0, 2.0, "3", 0, 1, 3, 1.5]):
        d = doc()
        d["rows"]["entries"] = [bad]
        assert not pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": d})}), now_ms=NOW)["ok"]


def test_a_file_s_own_levels_are_never_kept_and_figures_that_are_not_refuse_it(tmp_path):
    d = doc()
    d["levels"] = {"wall_below": {"price": "<b>", "low": None}}
    assert pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": d})}), now_ms=NOW)["ok"]
    assert L.load(tmp_path, "BTC")["levels"] == L.levels(doc())
    for k, bad in (("mark", "9"), ("oi_usd", "9"), ("accounts", "<b>")):
        d = doc()
        (d if k == "mark" else d["coverage"])[k] = bad
        files = {SRC + "latest.json.gz": gzip.compress(json.dumps(
            {"as_of_ms": NOW, "collector": {}, "markets": [], "docs": {"BTC": d}}).encode())}
        assert not pull.pull(tmp_path, source=SRC, get=serve(files), now_ms=NOW)["ok"], k


def _hours(root):
    return [json.loads(x) for p in sorted((root / "oi-levels" / "hours").glob("*.jsonl.gz"))
            for x in gzip.decompress(p.read_bytes()).splitlines()]


def test_each_closed_hour_is_kept_once_with_who_holds_each_side_and_an_hour_missed_stays_missing(tmp_path):
    """THE HISTORY EVERY FEATURE READS (epic positioning, 2026-12-23): Mainnet overwrote its documents at each pull, so no
    change and no « unusual for this market » could be told. The first pull of an hour keeps the hour closed, every
    market in one line; the pulls after it add nothing; a source back at half past keeps no hour it did not see close."""
    H, start = 3_600_000, NOW // 3_600_000 * 3_600_000
    sides = [[10_000, 100, 0, 1, 0, 100, 0], [100_000, 0, 100, 0, 1, 0, 100], [1_000_000] + [0] * 6, [10_000_000] + [0] * 6]

    groups = {"top": [0, 100, 0, 1, 0, 100], "whales": [0] * 6, "retail": [100, 0, 1, 0, 100, 0], "known": 0.5}

    def at(t):
        docs = {"BTC": {**doc(at=t), "sides": sides, "groups": groups}, "xyz:GOLD": doc("xyz:GOLD", at=t)}
        return pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle(docs, published=t)}), now_ms=t)

    assert at(start + 60_000)["ok"] and at(start + 360_000)["ok"]
    line, = _hours(tmp_path)
    assert line["t_ms"] == start - H and set(line["markets"]) == {"BTC", "xyz:GOLD"}
    btc = line["markets"]["BTC"]
    assert btc["sides"] == sides and btc["groups"] == groups and btc["mark"] == 100.0 and btc["as_of_ms"] == start + 60_000
    assert btc["levels"] == json.loads((tmp_path / "oi-levels" / "BTC.json").read_text())["levels"]
    assert (btc["oi_usd"], btc["share"]) == tuple(doc()["coverage"][k] for k in ("oi_usd", "share"))
    at(start + H + 30 * 60_000)
    assert len(_hours(tmp_path)) == 1
    at(start + 2 * H + 60_000)
    assert [x["t_ms"] for x in _hours(tmp_path)] == [start - H, start + H]


def test_hours_added_to_a_day_as_the_collector_adds_its_own_are_kept(tmp_path):
    """A missing hour filled from the collecting machine is one more gzip member, as `positions.publish` writes them."""
    H, start = 3_600_000, NOW // 3_600_000 * 3_600_000 // 86_400_000 * 86_400_000 + 29 * 3_600_000
    for t in (start, start + 2 * H):
        if t > start:
            day, = (tmp_path / "oi-levels" / "hours").glob("*.jsonl.gz")
            day.write_bytes(day.read_bytes() + gzip.compress(json.dumps({"t_ms": start, "markets": {}}).encode() + b"\n"))
        pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc(at=t)}, published=t)}), now_ms=t)
    assert [x["t_ms"] for x in _hours(tmp_path)] == [start - H, start, start + H]


def test_an_unreadable_day_is_left_as_it_is_and_said_while_the_documents_are_replaced(tmp_path):
    start = NOW // 3_600_000 * 3_600_000
    files = {SRC + "latest.json.gz": bundle({"BTC": doc(at=start)}, published=start)}
    pull.pull(tmp_path, source=SRC, get=serve(files), now_ms=start)
    day, = (tmp_path / "oi-levels" / "hours").glob("*.jsonl.gz")
    for torn in (b"torn", b""):
        day.write_bytes(torn)
        said = pull.pull(tmp_path, source=SRC, get=serve(files), now_ms=start + 60_000)
        assert said["ok"] and "hour not kept" in said["why"] and day.read_bytes() == torn


def test_a_bundle_published_before_the_hour_closed_or_without_a_market_keeps_no_hour(tmp_path):
    """ADVERSARIAL REVIEW OF #1864: a collector stopped at 10:20 stays served, and its 10:20 was kept again at every hour of
    the outage: « nothing moved » where nothing was read. The fresh bundle five minutes later keeps the hour."""
    start = NOW // 3_600_000 * 3_600_000

    def at(t, published, docs):
        return pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle(docs, published)}), now_ms=t)

    assert at(start + 90_000, start - 300_000, {"BTC": doc(at=start - 300_000)})["ok"] and _hours(tmp_path) == []
    assert at(start + 100_000, start + 95_000, {})["ok"] and _hours(tmp_path) == []
    at(start + 390_000, start + 360_000, {"BTC": doc(at=start + 360_000)})
    assert [x["t_ms"] for x in _hours(tmp_path)] == [start - 3_600_000]


def test_sides_not_understood_are_left_out_and_the_levels_still_served(tmp_path):
    for bad in ("x", [[1, 2]], [[10_000, float("nan"), 0, 0, 0, 0, 0]], [[10_000, -1, 0, 0, 0, 0, 0]],
                [["10", 0, 0, 0, 0, 0, 0]], [[10**400, 0, 0, 0, 0, 0, 0]], [[10_000, 1, 1, 1, 1, 1, 1]] * 1000):
        said = pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": {**doc(), "sides": bad}})}), now_ms=NOW)
        kept = json.loads((tmp_path / "oi-levels" / "BTC.json").read_text())
        assert said["ok"] and "sides" not in kept and kept["levels"] == L.levels(doc()), bad


def test_groups_not_understood_are_left_out_and_the_levels_still_served(tmp_path):
    good = {"top": [0] * 6, "whales": [0] * 6, "retail": [0] * 6, "known": 1.0}
    for bad in ("x", {**good, "top": [0] * 5}, {**good, "known": 2}, {**good, "whales": [0, 0, 0, 0, 0, -1]}, {"known": 1.0},
                {**good, "other": [0] * 6}):
        said = pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": {**doc(), "groups": bad}})}), now_ms=NOW)
        kept = json.loads((tmp_path / "oi-levels" / "BTC.json").read_text())
        assert said["ok"] and "groups" not in kept and kept["levels"] == L.levels(doc()), bad


def test_a_market_no_longer_published_is_removed(tmp_path):
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc(), "ETH": doc("ETH")})}),
              now_ms=NOW)
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc()})}), now_ms=NOW)
    assert not (tmp_path / "oi-levels" / "ETH.json").exists() and (tmp_path / "oi-levels" / "BTC.json").exists()


def test_the_pull_reads_no_hyperliquid_and_its_unit_runs_on_mainnet_only_as_narrow_as_the_flow():
    text = (ROOT / "scripts" / "machine" / "oi_levels_pull.py").read_text()
    assert "api.hyperliquid" not in text and "hl_info" not in text
    #: LOADED UNDER ITS OWN NAME (full proof of cbd89834: `import units` found scripts/load/units.py first under xdist)
    spec = importlib.util.spec_from_file_location("mainnet_units_oi_pull", ROOT / "deploy" / "mainnet" / "units.py")
    U = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(U)
    assert "openinterests-oi-levels-pull.timer" in U.RENDERED and "openinterests-positions.service" in U.LEFT_OUT
    rendered = U.render("openinterests-oi-levels-pull.service",
                        (ROOT / "deploy" / "openinterests-oi-levels-pull.service").read_text())
    assert f"ReadWritePaths={U.ENGINE_WRITES}" in rendered.splitlines()
    assert "Environment=OI_NETWORK=mainnet" in rendered.splitlines()
    env = (ROOT / "deploy" / "mainnet-env.sh").read_text()
    #: started with the environment's timers, and a release without it still applied, whatever stands beside it there
    started, carried = env.split("STARTED=(")[1].split(")")[0], env.split("carried() {")[1].split("esac")[0]
    assert "oi-levels-pull.timer" in started.split() and "|oi-levels-pull.*" in carried


def test_the_closed_testnet_site_serves_the_public_aggregates_only():
    closed = (ROOT / "deploy" / "gate" / "testnet-closed.caddy").read_text()
    assert "handle_path /public/oi-levels/* {\n\t\troot * /var/lib/openinterests/positions/public/oi-levels" in closed
    assert "browse" not in closed and pull.SOURCE == "https://testnet.openinterests.trade/public/oi-levels/"
