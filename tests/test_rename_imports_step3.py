"""THE RENAMING SCRIPT OF STEP 3, HANDED TO THE OPEN BRANCHES (beta Mainnet mandate, rev. 3, §10.3: « fournit le script
de renommage aux branches ouvertes »; the moves: `docs/machine/ORG-STEP-3.md`): each moved page found under its new
name, a moved file's relative import read against the folder it left — two folders now hold a `pages` —, the
surfaces' registry's keys rewritten with the code, and `main` holding none left to rewrite."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("rename_step3", ROOT / "scripts" / "rename_imports_step3.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)

APP = ROOT / "src" / "openinterests" / "app"
MB = ROOT / "src" / "openinterests" / "research" / "momentum_breakout"


def test_every_moved_module_exists_under_its_new_name_and_no_longer_under_its_old():
    for old, new in R.MOVES.items():
        assert (ROOT / "src" / Path(*new.split("."))).with_suffix(".py").is_file(), new
        assert not (ROOT / "src" / Path(*old.split("."))).with_suffix(".py").exists(), old


def test_a_moved_file_reads_its_relative_imports_against_the_folder_it_left():
    # the strategies' Builder, written in `strategies/`: its `pages` is the strategies' — not `app/pages.py`
    assert R.rewrite_text(APP / "builder_page.py", "from . import pages, store\n") == (
        "from openinterests.app import strategy_pages as pages\n"
        "from openinterests.research.strategies import store\n")
    # a Momentum page, written in `momentum_breakout/`: `ui` moved with it, kept; `chart` stayed
    assert R.rewrite_text(APP / "asset_page.py", "from . import chart, ui\n") == (
        "from openinterests.research.momentum_breakout import chart\n"
        "from openinterests.app import ui\n")
    # written since the move, naming only what is in `app/`: kept as written
    assert R.rewrite_text(APP / "builder_page.py", "from . import strategy_pages\n") == "from . import strategy_pages\n"


def test_a_page_s_import_from_a_module_that_stayed():
    assert R.rewrite_text(MB / "x.py", "from . import market, trades as tr, chart\n") == (
        "from openinterests.app import market_page as market, trades as tr\n"
        "from openinterests.research.momentum_breakout import chart\n")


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
