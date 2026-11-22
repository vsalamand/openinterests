"""THE RENAMING SCRIPT OF STEP 4, HANDED TO THE OPEN BRANCHES (beta Mainnet mandate, rev. 3, §10.3: « fournit le script
de renommage aux branches ouvertes »; the moves: `docs/machine/ORG-STEP-4.md`) rewrites each form a branch can hold —
a moved module's import, a name split out of `testnet.py` used through the module or imported by name —, and `main`
itself holds none left to rewrite."""
from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("rename_step4", ROOT / "scripts" / "rename_imports_step4.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)
_spec5 = importlib.util.spec_from_file_location("rename_step5_for_step4", ROOT / "scripts" / "rename_imports_step5.py")
_STEP5 = importlib.util.module_from_spec(_spec5)
_spec5.loader.exec_module(_STEP5)

MB = ROOT / "src" / "openinterests" / "research" / "momentum_breakout"
ORDERS = ROOT / "src" / "openinterests" / "orders"


def _rewrite(path: Path, text: str) -> str:
    return R.rewrite_text(path, text)


def test_every_moved_module_exists_under_its_new_name_and_no_longer_under_its_old():
    for old, new in R.MOVES.items():
        assert (ROOT / "src" / Path(*new.split("."))).with_suffix(".py").is_file(), new
        assert not (ROOT / "src" / Path(*old.split("."))).with_suffix(".py").exists(), old
    for old, (new, names) in R.SPLITS.items():
        #: the module that kept the rest is where step 5 put it since (docs/machine/ORG-STEP-5.md)
        kept, moved = importlib.import_module(_STEP5.step4.base.new_name(old) or old), importlib.import_module(new)
        assert all(hasattr(moved, n) for n in names), sorted(n for n in names if not hasattr(moved, n))
        #: none defined twice: the old module holds at most the new one's, imported for its own use
        twice = sorted(n for n in names if n in vars(kept) and vars(kept)[n] is not getattr(moved, n))
        assert twice == [], twice


def test_a_name_split_out_used_through_its_module():
    src = ("from . import testnet as tn, trades\n\n\n"
           "def f(plan):\n"
           "    from . import testnet\n"
           "    return testnet.size_at(plan, 1, 2), tn.cycle(1), f\"{tn.MIN_NOTIONAL_USD:,.0f}\"\n\n\n"
           "def g(plan):\n"
           "    return tn.is_short(plan)\n")
    got = _rewrite(MB / "x.py", src)
    assert got == ("from . import testnet as tn, trades\n"
                   "from openinterests.orders import sizing\n\n\n"
                   "def f(plan):\n"
                   "    from openinterests.orders import sizing\n"
                   "    return sizing.size_at(plan, 1, 2), tn.cycle(1), f\"{sizing.MIN_NOTIONAL_USD:,.0f}\"\n\n\n"
                   "def g(plan):\n"
                   "    return sizing.is_short(plan)\n"), got


def test_a_module_bound_only_for_a_moved_name_is_dropped():
    src = ("def f(plan):\n"
           "    from openinterests.research.momentum_breakout import margin, testnet as tn\n"
           "    return tn.floor_size(plan, 2), margin\n")
    assert _rewrite(MB / "x.py", src) == (
        "def f(plan):\n"
        "    from openinterests.research.momentum_breakout import margin\n"
        "    from openinterests.orders import sizing\n"
        "    return sizing.floor_size(plan, 2), margin\n")


def test_names_imported_from_the_split_module_and_a_moved_module():
    src = "from openinterests.research.momentum_breakout.testnet import cycle, stop_price\nfrom . import quotes, ui\n"
    assert _rewrite(MB / "x.py", src) == (
        "from openinterests.research.momentum_breakout.testnet import cycle\n"
        "from openinterests.orders.sizing import stop_price\n"
        "from openinterests.orders import quotes\n"
        "from openinterests.research.momentum_breakout import ui\n")


def test_a_moved_file_keeps_its_imports_right_from_its_new_folder():
    # written before the move, against the folder it left
    src = "from . import testnet as tn, margin as mg\n\n\ndef f(p):\n    return tn.is_short(p), mg\n"
    assert _rewrite(ORDERS / "quotes.py", src) == (
        "from openinterests.research.momentum_breakout import margin as mg\n"
        "from openinterests.orders import sizing\n\n\ndef f(p):\n    return sizing.is_short(p), mg\n")
    # written since: kept as written
    assert _rewrite(ORDERS / "quotes.py", "from . import entry_rr, sizing\n") == "from . import entry_rr, sizing\n"


def test_mentions_in_strings_and_comments():
    text = ('monkeypatch.setattr("openinterests.research.momentum_breakout.testnet.size_at", f)  # `testnet.size_at`\n'
            '"src/openinterests/research/momentum_breakout/quotes.py" `testnet.cycle`\n')
    assert R.base.text_moves(R.split_text(text)) == (
        'monkeypatch.setattr("openinterests.orders.sizing.size_at", f)  # `sizing.size_at`\n'
        '"src/openinterests/orders/quotes.py" `testnet.cycle`\n')


def test_a_setattr_on_a_moved_name_is_listed():
    assert R.stray_setattrs(MB / "x.py", 'monkeypatch.setattr(tn, "size_at", f)\n') == [
        'src/openinterests/research/momentum_breakout/x.py:1: setattr(tn, "size_at"']


def test_main_holds_nothing_left_to_rewrite():
    assert [str(f.relative_to(ROOT)) for f in R.tracked() if R.rewrite(f) is not None] == []
    assert R.base.stranded() == []
