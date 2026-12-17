#!/usr/bin/env python3
"""EVERY TEST THE PROOF REQUIRES, PLAYED — the proof spread over several GitHub machines (discovery 79, 2026-11-30:
« la preuve que tous les tests requis, SDK inclus, ont été joués et que le vérificateur refuse toute partie manquante »).

    python3 scripts/proof_coverage.py <folder> <workflow.yml>      exit 0: complete; 1: refused (each reason said)

`<folder>` holds what the proof's jobs wrote: `expected-tests.txt` and `expected-sdk.txt` (the node ids its `plan` job
collected: every test but the SDK form contract, and that contract in its own environment), and one
`outcomes-<part>.tsv` per part (`<node id>\\t<outcome>`, written by `tests/proof_plugin.py`, `--outcomes`). The parts are read
from the workflow itself: every job but `plan` and `verify`, once per value of its `matrix.shard` when it has one
(`browser-2`), else once (`sdk`). Refused: a part absent or empty; an expected test played in no part; a test failed or
in error; a test skipped outside the `fast` lane (as the proof before it: its browser, heavy and SDK lanes fail on a
skip, its fast lane lists them); an SDK contract test absent from the `sdk` part. Never a part assumed, never a count
trusted: the node ids are compared one by one. And, when the `plan` job wrote it, `expected-<lane>.txt` for a
strict lane: each test it lists played in a part of that lane."""
from __future__ import annotations

import sys
from pathlib import Path

LENIENT = {"fast"}                     # the lanes whose skips are listed, not refused (the fast suite's, as before)
PLAYED = {"passed", "xfailed"}


def parts_of(workflow: Path) -> list:
    """`[(part, lane)]` — every job of the workflow but `due` (the daily run's gate, which plays no test), `plan` and
    `verify`, one part per shard."""
    import yaml
    jobs = (yaml.safe_load(workflow.read_text(encoding="utf-8")) or {}).get("jobs") or {}
    out = []
    for key, job in jobs.items():
        if key in ("due", "plan", "verify"):
            continue
        shards = (((job or {}).get("strategy") or {}).get("matrix") or {}).get("shard")
        out += [(f"{key}-{s}", key) for s in shards] if shards else [(key, key)]
    return out


def _lines(path: Path) -> list:
    return [x for x in path.read_text(encoding="utf-8").split("\n") if x.strip()]


def check(folder: Path, parts: list, *, lenient=LENIENT, sdk=True, allow_empty=False) -> tuple:
    """`(refusals, summary)` — the reasons the proof is not complete (none: complete), and what was played. A PR's
    verdicts (lot 2 of discovery 79) name their own lenient lanes, may hold no SDK contract (`sdk=False`: the journeys)
    and accept a part a small selection leaves empty (`allow_empty`): the tests required are still held one by one."""
    LENIENT = set(lenient)  # noqa: N806 — the lanes whose skips are listed for THIS verdict
    want_sdk = sdk
    refused, played, lanes_of, outcomes_in = [], {}, {}, {}
    for name in ("expected-tests.txt", "expected-sdk.txt") if want_sdk else ("expected-tests.txt",):
        if not (folder / name).is_file() or not _lines(folder / name):
            refused.append(f"{name} absent or empty: the tests required are not known")
    expected = set(_lines(folder / "expected-tests.txt")) if (folder / "expected-tests.txt").is_file() else set()
    sdk = set(_lines(folder / "expected-sdk.txt")) if want_sdk and (folder / "expected-sdk.txt").is_file() else set()
    for part, lane in parts:
        f = folder / f"outcomes-{part}.tsv"
        if not f.is_file():
            refused.append(f"part {part} missing: no outcomes-{part}.tsv")
            continue
        rows = [x.split("\t") for x in _lines(f)]
        if not rows:
            if not allow_empty:
                refused.append(f"part {part} played no test")
            continue
        for row in rows:
            if len(row) != 2:
                refused.append(f"part {part}: unreadable line {row!r}")
                continue
            nodeid, got = row
            if got in ("failed", "error"):
                refused.append(f"{nodeid}: {got} ({part})")
            elif got == "skipped":
                if lane not in LENIENT:
                    refused.append(f"{nodeid}: skipped ({part})")
            elif got not in PLAYED:
                refused.append(f"{nodeid}: unknown outcome {got!r} ({part})")
            if played.get(nodeid) not in PLAYED:
                played[nodeid] = got
            lanes_of.setdefault(nodeid, set()).add(lane)
            outcomes_in.setdefault((nodeid, lane), []).append(got)
    never = sorted(t for t in expected if t not in played)
    refused += [f"{t}: required, played in no part" for t in never[:50]]
    if len(never) > 50:
        refused.append(f"… and {len(never) - 50} more required tests played in no part")
    #: EACH STRICT LANE'S OWN INVENTORY (`expected-<lane>.txt`, collected by `plan` with that lane's selection): every
    #: test it lists played in a part OF THAT LANE — a browser test also selected by the fast lane and skipped there is
    #: never counted played by that skip (fresh-context review of 10471dcc)
    for lane in sorted({ln for _p, ln in parts} - LENIENT - {"sdk"}):
        f = folder / f"expected-{lane}.txt"
        if not f.is_file():
            continue
        missing = sorted(t for t in _lines(f) if not any(o in PLAYED for o in outcomes_in.get((t, lane), ())))
        refused += [f"{t}: required in the {lane} lane, not played there" for t in missing[:50]]
        if len(missing) > 50:
            refused.append(f"… and {len(missing) - 50} more tests of the {lane} lane not played there")
    sdk_missing = sorted(t for t in sdk if "sdk" not in lanes_of.get(t, set()))
    refused += [f"{t}: SDK form contract, not played in the sdk part" for t in sdk_missing]
    #: A TEST SKIPPED IN EVERY PART IS SAID APART, NEVER COUNTED PLAYED (run 46433540558: 45 such tests — Testnet-only
    #: paths, PGPy kept out of GitHub — were in « 11219 played »). Skipped in the fast lane only, as `browser-nightly`
    #: lists them; a fast-lane skip of a test another lane played is no skip of the proof.
    nowhere = sorted(t for t, got in played.items() if got not in PLAYED)
    summary = (f"{len(expected)} tests and {len(sdk)} SDK contract tests required; {len(played) - len(nowhere)} played "
               f"over {len(parts)} parts; {len(nowhere)} skipped in every part by their own condition (fast lane, "
               f"listed as browser-nightly lists them)")
    return refused, summary, nowhere


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    #: A PR'S VERDICT (lot 2 of discovery 79): `<folder> --parts p:lane,… [--lenient a,b] [--no-sdk]
    #: [--allow-empty-parts]` — its parts named by the workflow's own outputs, never read from a file it runs
    if len(argv) >= 3 and argv[1] == "--parts":
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument("folder")
        ap.add_argument("--parts", required=True)
        ap.add_argument("--lenient", default="fast")
        ap.add_argument("--no-sdk", action="store_true")
        ap.add_argument("--allow-empty-parts", action="store_true")
        a = ap.parse_args(argv)
        parts = [tuple(x.split(":", 1)) for x in a.parts.split(",") if x]
        if not parts or any(len(p) != 2 or not all(p) for p in parts):
            print(f"unreadable --parts {a.parts!r}")
            return 2
        refused, summary, skipped = check(Path(a.folder), parts, lenient={x for x in a.lenient.split(",") if x},
                                          sdk=not a.no_sdk, allow_empty=a.allow_empty_parts)
        return _said(refused, summary, skipped)
    if len(argv) != 2:
        print(__doc__)
        return 2
    folder, workflow = Path(argv[0]), Path(argv[1])
    refused, summary, skipped = check(folder, parts_of(workflow))
    return _said(refused, summary, skipped)


def _said(refused, summary, skipped) -> int:
    print(summary)
    for t in skipped:
        print(f"  skipped in every part: {t}")
    if refused:
        print(f"REFUSED — {len(refused)} reason(s):")
        for r in refused:
            print(f"  {r}")
        return 1
    print("COMPLETE: every required test played, or skipped in every part by its own condition (listed above); the SDK "
          "form contract in its own part")
    return 0


if __name__ == "__main__":
    sys.exit(main())
