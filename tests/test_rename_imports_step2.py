"""THE RENAMING SCRIPT HANDED TO THE OPEN BRANCHES (beta Mainnet mandate, rev. 3, §10.3: « fournit le script de
renommage aux branches ouvertes »; the moves: `docs/machine/ORG-STEP-2.md`) rewrites each form of import a branch can
hold, and `main` itself holds none left to rewrite."""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("rename_step2", ROOT / "scripts" / "rename_imports_step2.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)


def _one(code: str, package: str = "openinterests.research.momentum_breakout", new_package: str = "") -> "list | None":
    return R.rewrite_import(ast.parse(code).body[0], package, new_package or package)


def test_every_moved_module_exists_under_its_new_name_and_no_longer_under_its_old():
    for old, new in R.MOVES.items():
        at = ROOT / "src" / Path(*new.split("."))
        assert at.with_suffix(".py").is_file() or (at / "__init__.py").is_file(), new
        assert not (ROOT / "src" / Path(*old.split("."))).with_suffix(".py").exists(), old
        assert not (ROOT / "src" / Path(*old.split(".")) / "__init__.py").exists(), old


def test_the_forms_a_branch_can_hold():
    # absolute, a package's submodule, split from a name that stays, alias kept
    assert _one("from openinterests.research.momentum_breakout import candles as cd, capture") == [
        "from openinterests.research.momentum_breakout import candles as cd", "from openinterests.market import capture"]
    # a module renamed on its move keeps the name the code uses
    assert _one("from openinterests.research.paper import market") == ["from openinterests.market import hl_info as market"]
    assert _one("from openinterests.research.paper.market import Unavailable") == [
        "from openinterests.market.hl_info import Unavailable"]
    # inside a moved package
    assert _one("import openinterests.research.spot.lists as sl") == ["import openinterests.market.spot.lists as sl"]
    # relative, from a file that did not move
    assert _one("from . import capture as cap, chart") == [
        "from openinterests.market import capture as cap", "from openinterests.research.momentum_breakout import chart"]
    assert _one("from .capture import FIRST") == ["from openinterests.market.capture import FIRST"]
    # relative, nothing moved: kept as written
    assert _one("from . import chart, ui") is None
    # relative, from a moved file: still right from its new folder, kept; otherwise absolute
    assert _one("from . import engine", "openinterests.research.paper", "openinterests.simulation") is None
    assert _one("from .model import D", "openinterests.research.paper", "openinterests.simulation") == [
        "from openinterests.research.paper.model import D"]


def test_a_string_holding_code_and_a_path_are_rewritten():
    text = ('"from openinterests.research.momentum_breakout import capture as cap\\n"\n'
            '"src/openinterests/research/spot/lists.py" "openinterests.research.paper.engine.simulate"\n')
    assert R.text_moves(text) == ('"from openinterests.market import capture as cap\\n"\n'
                                  '"src/openinterests/market/spot/lists.py" "openinterests.simulation.engine.simulate"\n')


def test_main_holds_nothing_left_to_rewrite():
    assert [str(f.relative_to(ROOT)) for f in R.tracked() if R.rewrite(f) is not None] == []
    assert R.stranded() == []
