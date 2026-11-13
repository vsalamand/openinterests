#!/usr/bin/env python3
"""ONE PUSH FOR A VALIDATION (Vincent, 2026-11-13: « regroupe réépinglage et nommage des références en un seul push, en
conservant les contrôles et la CI sur la tête finale »; rule: docs/LIVRAISON.md, « Merger » and « La chaîne de
qualité »).

After Vincent's validation of screens or texts, in ONE commit:
    OI_UX_GOLDENS=write <the fast suite>                       # re-pin the pages
    python3 scripts/name_validation.py --entry <key> --words "« his words »" --head <validated head> --from "<what>"
then one push: the CI judges that final head.

Every manifest (`tests/fixtures/**/VALIDATED.json`) whose pinned pages changed gets their new hashes and one entry with
Vincent's words. Exit 0 when something was named; 1 when no pinned page changed (nothing to name); 2 when pages were
added or removed — a new surface is registered by hand (`tests/fixtures/ux/SURFACES.json`), never named silently."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--fixtures", default=str(Path(__file__).resolve().parents[1] / "tests" / "fixtures"))
    p.add_argument("--entry", required=True, help="the manifests' key for this validation")
    p.add_argument("--words", required=True, help="Vincent's words, quoted")
    p.add_argument("--head", required=True, help="the head he validated")
    p.add_argument("--from", dest="frm", required=True, help="what was validated: the PR, the screens")
    p.add_argument("--by", default="Vincent")
    p.add_argument("--at", default=datetime.now(timezone.utc).date().isoformat())
    a = p.parse_args(argv)
    named, odd = [], []
    for path in sorted(Path(a.fixtures).glob("*/*/VALIDATED.json")):
        d = json.loads(path.read_text())
        if "states" not in d:
            continue
        got = {f.stem: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(path.parent.glob("*.html"))}
        if got == d["states"]:
            continue
        if set(got) != set(d["states"]):
            odd.append(f"{path.parent.relative_to(a.fixtures)}: {sorted(set(got) ^ set(d['states']))}")
            continue
        changed = sorted(k for k in got if got[k] != d["states"][k])
        d["states"] = got
        d[a.entry] = {"at": a.at, "by": a.by, "words": a.words, "pages": changed, "from": a.frm, "head": a.head,
                      "status": f"validated by {a.by}, {a.at}"}
        path.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        named.append(f"{path.parent.relative_to(a.fixtures)}: {changed}")
    for line in named:
        print("named", line)
    if odd:
        for line in odd:
            print("pages added or removed, not named:", line)
        return 2
    if not named:
        print("no pinned page changed: nothing to name")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
