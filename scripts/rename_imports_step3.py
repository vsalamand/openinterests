#!/usr/bin/env python3
"""REWRITE THE IMPORTS OF A BRANCH FOR STEP 3 OF THE CODE ORGANISATION (beta Mainnet mandate, rev. 3, §10.3 step 3;
the moves and their reasons: `docs/machine/ORG-STEP-3.md`).

Step 3 moves the pages — every module holding a key of the visible surfaces' registry
(`tests/fixtures/ux/SURFACES.json`), with the web service — into `openinterests.app`, and the paper pilot into
`openinterests.simulation`, without changing them; their keys are re-pinned in the same commit. The mandate asks each
move to hand a renaming script to the branches open when it lands: after merging `main`, run this from the branch's
root, with Python 3.12.

    python3.12 scripts/rename_imports_step3.py            # rewrites the tracked code in place, says what it changed
    python3.12 scripts/rename_imports_step3.py --check    # writes nothing; exits 1 if anything would change

It rewrites what step 4's script rewrites (`scripts/rename_imports_step4.py`, whose machinery it reuses with this
step's `MOVES` and no split): the import statements naming a moved module, absolute or relative — a moved file's
relative import read against the folder it left, unless it names what is in its new one —, and every other mention of
its dotted name or of its file path, `SURFACES.json`'s keys included when the branch touches them (`src/…::function`).
It moves no file: git carries the moves when the branch merges `main`.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("_rename_step4_for_step3", ROOT / "scripts" / "rename_imports_step4.py")
step4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step4)

MB = "openinterests.research.momentum_breakout"
ST = "openinterests.research.strategies"
#: OLD DOTTED MODULE → NEW DOTTED MODULE
MOVES = {
    f"{MB}.asset_page": "openinterests.app.asset_page",
    f"{MB}.market": "openinterests.app.market_page",
    f"{MB}.pages": "openinterests.app.pages",
    f"{MB}.portfolio_page": "openinterests.app.portfolio_page",
    f"{MB}.profile_page": "openinterests.app.profile_page",
    f"{MB}.trades": "openinterests.app.trades",
    f"{MB}.ui": "openinterests.app.ui",
    f"{MB}.web": "openinterests.app.web",
    f"{MB}.web_decide": "openinterests.app.web_decide",
    "openinterests.research.paper.dashboard": "openinterests.app.dashboard",
    f"{ST}.builder_page": "openinterests.app.builder_page",
    f"{ST}.edit_page": "openinterests.app.edit_page",
    f"{ST}.notifications_page": "openinterests.app.notifications_page",
    f"{ST}.pages": "openinterests.app.strategy_pages",
    f"{ST}.playbook": "openinterests.app.playbook",
    f"{ST}.preview_page": "openinterests.app.preview_page",
    "openinterests.research.paper.pilot": "openinterests.simulation.pilot",
}
#: THESE SCRIPTS AND THEIR TESTS name the old modules on purpose: never rewritten
EXEMPT = ("scripts/rename_imports_step3.py", "tests/test_rename_imports_step3.py",
          "scripts/rename_imports_step4.py", "tests/test_rename_imports_step4.py",
          "scripts/rename_imports_step2.py", "tests/test_rename_imports_step2.py")

step4.MOVES = MOVES
step4.SPLITS = {}
step4.EXEMPT = EXEMPT
step4.base.MOVES = MOVES
step4.base.DATA_MOVES = {}
step4.base.EXEMPT = EXEMPT
#: `SURFACES.json` keys name a page's file (`src/openinterests/…/pages.py::render`): rewritten with the code
FIXTURES = ("tests/fixtures/ux/SURFACES.json",)

rewrite, rewrite_text, tracked = step4.rewrite, step4.rewrite_text, step4.tracked


def main(argv=None) -> int:
    code = step4.main(argv)
    check = "--check" in (argv if argv is not None else sys.argv[1:])
    for rel in FIXTURES:
        p = ROOT / rel
        if not p.is_file():
            continue
        src = p.read_text(encoding="utf-8")
        out = step4.base.text_moves(src)
        if out != src:
            print(("would rewrite " if check else "rewrote ") + rel)
            if check:
                code = 1
            else:
                p.write_text(out, encoding="utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main())
