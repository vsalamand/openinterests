"""A COMPACT AMOUNT NEVER READS « $1000.0K » (framing 61, small items noted by Vincent, 2026-11-13).

Every compact formatter chose its unit BEFORE rounding: 999 950 is under a million, so it was written in K, and its one
decimal rounded it to « 1000.0K ». The unit is now chosen on the ROUNDED value: what rounds to a thousand of a unit is
written in the next one (« 1.0M »). The whole family is held here — the Python formatters and the page scripts."""
from __future__ import annotations

import re
import shutil
import subprocess
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import chart, facts
from openinterests.app import market_page as market, ui

CASES = [(999_949, "999.9K"), (999_950, "1.0M"), (999_999, "1.0M"), (999_949_999, "999.9M"),
         (999_950_000, "1.0B"), (999, "999"), (1_000, "1.0K"), (950, "950")]


@pytest.mark.parametrize("x, want", CASES)
def test_the_python_formatters_choose_their_unit_after_rounding(x, want):
    assert ui.money_short(x) == "$" + want
    assert facts._usd(D(x)) == "$" + want
    assert market.money_signed(x) == ("+" if x else "") + "$" + want
    assert market.money_signed(-x) == "−$" + want


def _node(src: str, expr: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on this machine")
    return subprocess.run([node, "-e", src + ";console.log(JSON.stringify(" + expr + "))"],
                          capture_output=True, text=True, check=True).stdout.strip()


def _fn(text: str, name: str) -> str:
    """The source of one page function, from `function name(` to its closing brace at the line's start or its own
    one-line end."""
    i = text.index(f"function {name}(")
    depth, j = 0, text.index("{", i)
    for k in range(j, len(text)):
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        if depth == 0:
            return text[i:k + 1]
    raise AssertionError(name)


def test_the_page_scripts_choose_their_unit_after_rounding():
    sg = _fn(ui.LIVE_JS, "sg") if "function sg(" in ui.LIVE_JS else "function sg(x){return x<0?'−':x>0?'+':'';}"
    got = _node(sg + ";" + _fn(ui.LIVE_JS, "msig"), "[msig(999950), msig(999949), msig(-999950)]")
    assert got == '["+$1.0M","+$999.9K","−$1.0M"]'
    cvd = _fn(chart.CHART_JS if hasattr(chart, "CHART_JS") else _chart_text(), "oiCvdMoney")
    assert _node(cvd, "[oiCvdMoney(999950), oiCvdMoney(-999949)]") == '["$1.0M","−$999.9K"]'
    vol = _fn(_chart_text(), "vol")
    assert _node(vol, "[vol(999995), vol(999994)]") == '["1.00M","999.99K"]'


def _chart_text() -> str:
    """The chart module's scripts, as served."""
    return "\n".join(v for v in vars(chart).values() if isinstance(v, str) and "function " in v)


CHIPS = [(999_950, "$1M"), (999_949, "$999.9K"), (5_000_000, "$5M"), (1_500_000_000, "$1.5B"), (-999_950, "$−1M")]


@pytest.mark.parametrize("x, want", CHIPS)
def test_a_typed_amount_on_a_chip_chooses_its_unit_after_rounding(x, want):
    from openinterests.research.momentum_breakout import markets_filters as mf
    assert mf.money(str(x)) == want


def test_the_chip_scripts_choose_their_unit_after_rounding():
    from openinterests.research.momentum_breakout import columns, markets_filters as mf
    for script in (columns.SCRIPT, mf.SCRIPT):
        src = "function num(t){return t==null?null:+t;};" + (_fn(script, "trim") + ";" if "function trim(" in script else "") \
            + _fn(script, "money")
        assert _node(src, "[money(999950), money(999949), money(-999950)]") == '["$1M","$999.9K","$−1M"]'
