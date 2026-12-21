"""NO NAME READ THAT NOTHING DEFINES (2026-10-16, ZEC's page: `web_decide.Desk._recommendation_reason` read `tg`,
imported only in its sibling methods, since #729 on 2026-10-05; the page said « State unreadable (NameError) »).
A function reading a module-level name that the module neither assigns nor imports, and that no builtin is, fails
only when that line runs — eleven days here, on a branch no test reached. This reads every module of `src` with
Python's own symbol tables (no linter in the project): no such name anywhere."""
from __future__ import annotations

import builtins
import symtable
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
KNOWN = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__spec__", "__package__", "__loader__",
                              "__builtins__", "__path__"}


def undefined(text: str, name: str) -> list:
    """`[(line of the function, its name, the name read)]` for every name a function reads as a global that the
    module never defines; [] for a module with a star import (its names cannot be known here)."""
    top = symtable.symtable(text, name, "exec")
    if "import *" in text:
        return []
    defined = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    out = []

    def walk(t):
        if t.get_type() != "module":
            #: NEVER A NAME THE FUNCTION BINDS ITSELF (`is_local`): `symtable` reads every bound name of a function
            #: called `top`, its module table's own name, as a global too
            out.extend((t.get_lineno(), t.get_name(), s.get_name()) for s in t.get_symbols()
                       if s.is_global() and not s.is_local() and s.is_referenced() and s.get_name() not in defined
                       and s.get_name() not in KNOWN)
        for c in t.get_children():
            walk(c)
    walk(top)
    return out


def test_the_check_sees_a_name_imported_only_in_a_sibling_method():
    """The defect's own shape: an import inside one method does not serve another."""
    text = ("class Desk:\n"
            "    def a(self):\n        from . import telegram as tg\n        return tg.x\n"
            "    def b(self):\n        return tg.no_order_reason(1)\n")
    assert undefined(text, "web_decide.py") == [(5, "b", "tg")]
    assert undefined("import json\ndef f():\n    return json.dumps(len([]))\n", "ok.py") == []


def test_a_parameter_of_a_function_named_top_is_never_read_as_a_global():
    """FULL PROOF OF ca66f832 (run 50842925283): `coach.question._Read.top(share)` was reported as reading `share`.
    Python's `symtable` names the module's own table « top » and takes every bound name of a function called `top` for
    a module-level one (3.12: `Symbol.is_global` true for its parameter). A parameter is always defined."""
    text = "class R:\n    @staticmethod\n    def top(share):\n        return share\n"
    assert undefined(text, "q.py") == []
    assert undefined("def top():\n    return share\n", "q.py") == [(1, "top", "share")]


def test_no_function_in_src_reads_a_name_nothing_defines():
    found = [f"{p.relative_to(SRC)}:{line} {fn}() reads {n}" for p in sorted(SRC.rglob("*.py"))
             for line, fn, n in undefined(p.read_text(encoding="utf-8"), str(p))]
    assert found == []
