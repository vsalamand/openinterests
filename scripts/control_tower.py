#!/usr/bin/env python3
"""REGENERATE (or check) the Control Tower view from `REGISTRY.jsonl`.

    PYTHONPATH=src python3 scripts/control_tower.py --check
    PYTHONPATH=src python3 scripts/control_tower.py --context ctx.json -o -

Spec: `docs/MACHINE-V2.md` §4.2. The JSONL is the truth, this page is a
view — so the view has to be REGENERABLE, and something has to be able to
say when it has drifted. That is `--check`: it renders and diffs, exit 1 on
any difference, and it never writes.

THE REGISTRY IS VALIDATED FIRST, ALWAYS
---------------------------------------
A tower rendered from a registry with an illegal transition in it is a
picture of a machine that does not exist. `--check` and rendering both
refuse on a registry that does not validate, rather than drawing it
anyway.

WHAT `--context` IS FOR
-----------------------
Three facts on the page are not in the registry — the five §1.0 KPIs, the
selection denominator including pre-V2 frozen candidates, and the
programmes' S1 budgets (see `control_tower.Context`). They are supplied,
never inferred; without them the render prints a loud marker instead of a
plausible-looking number.
"""
from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research.machine import control_tower as CT   # noqa: E402
from openinterests.research.machine import registry as R         # noqa: E402

TOWER = REPO / "docs" / "machine" / "CONTROL-TOWER.md"


def build(registry_path, context_path=None) -> str:
    problems = R.validate(registry_path)
    if problems:
        raise SystemExit("REGISTRE INVALIDE — la vue n'est pas rendue :\n  "
                         + "\n  ".join(problems))
    ctx = CT.Context()
    if context_path:
        raw = json.loads(Path(context_path).read_text(encoding="utf-8"))
        raw["kpi"] = tuple(raw.get("kpi", CT.Context().kpi))
        raw["programs"] = tuple(tuple(r) for r in raw.get("programs", ()))
        ctx = CT.Context(**raw)
    return CT.render(R.load(registry_path), ctx)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--registry", default=str(R.DEFAULT_PATH))
    ap.add_argument("--context", default=None,
                    help="JSON with the facts the registry does not hold")
    ap.add_argument("--check", action="store_true",
                    help="diff against the committed page; never writes")
    ap.add_argument("-o", "--out", default=None,
                    help="write here ('-' = stdout); default: stdout")
    a = ap.parse_args(argv)
    text = build(a.registry, a.context)
    if a.check:
        have = TOWER.read_text(encoding="utf-8") if TOWER.exists() else ""
        if have == text:
            print(f"OK — {TOWER.relative_to(REPO)} est exactement la vue "
                  "régénérée")
            return 0
        sys.stdout.writelines(difflib.unified_diff(
            have.splitlines(True), text.splitlines(True),
            fromfile="committed", tofile="generated"))
        # NOT a silent overwrite. A generator that rewrites the committed
        # page to match itself proves only that it can write a file.
        print("\nÉCART — la page committée n'est pas la sortie du "
              "générateur. Rapporter et proposer ; ne pas réécrire "
              "silencieusement (mandat E1).")
        return 1
    if a.out in (None, "-"):
        sys.stdout.write(text)
    else:
        Path(a.out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
