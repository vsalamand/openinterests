"""THE RENAMING SCRIPT OF STEP 5, HANDED TO THE OPEN BRANCHES (beta Mainnet mandate, rev. 3, §10.3: « fournit le script
de renommage aux branches ouvertes »; the moves: `docs/machine/ORG-STEP-5.md`): `research/` emptied, each module found
under its new name, a branch's imports of the former folders rewritten — the two `levels` kept apart —, the surfaces'
registry's keys with the code, and `main` holding none left to rewrite."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("rename_step5", ROOT / "scripts" / "rename_imports_step5.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)

PKG = ROOT / "src" / "openinterests"


def _at(mod: str) -> Path:
    return ROOT / "src" / Path(*mod.split("."))


def test_research_is_gone_and_every_moved_module_is_at_its_new_place():
    assert not (PKG / "research").exists()
    for old, new in R.MOVES.items():
        assert _at(new).with_suffix(".py").is_file() or (_at(new) / "__init__.py").is_file(), new
    for old, new in R.step4.base.DATA_MOVES.items():
        assert (PKG / new).is_file() and not (PKG / old).exists(), new


def test_a_package_s_module_comes_before_the_package_in_the_table():
    """The first match wins: a module named on its own must not be shadowed by an earlier package entry."""
    keys = list(R.MOVES)
    for i, k in enumerate(keys):
        assert not any(k.startswith(p + ".") for p in keys[:i]), k


def test_a_branch_s_imports_of_the_former_folders_are_rewritten():
    trader = PKG / "execution" / "trader.py"
    assert R.rewrite_text(trader, "from openinterests.research.momentum_breakout import trader, plans\n") == (
        "from openinterests.execution import trader\nfrom openinterests.ideas import plans\n")
    assert R.rewrite_text(trader, "from openinterests.research.machine.l4 import registry\n") == (
        "from openinterests.execution.l4 import registry\n")
    assert R.rewrite_text(trader, "from openinterests.research.strategies import engine\n") == (
        "from openinterests.ideas.strategies import engine\n")
    #: THE TWO `levels` KEPT APART: Momentum's plan levels, the strategies' levels
    assert R.rewrite_text(trader, "from openinterests.research.momentum_breakout import levels\n") == (
        "from openinterests.ideas import plan_levels as levels\n")
    assert R.rewrite_text(trader, "from openinterests.research.strategies import levels\n") == (
        "from openinterests.ideas.strategies import levels\n")


def test_the_surfaces_keys_name_files_that_exist():
    reg = json.loads((ROOT / "tests" / "fixtures" / "ux" / "SURFACES.json").read_text(encoding="utf-8"))
    for kind in ("pages", "messages"):
        for key in reg[kind]:
            assert (ROOT / key.split("::")[0]).is_file(), key
    text = (ROOT / "tests" / "fixtures" / "ux" / "SURFACES.json").read_text(encoding="utf-8")
    assert R.step4.base.text_moves(text) == text


def test_main_holds_nothing_left_to_rewrite():
    assert [str(f.relative_to(ROOT)) for f in R.tracked() if R.rewrite(f) is not None] == []
    assert R.step4.base.stranded() == []
