"""THE LISTS REFRESH IN PLACE (Vincent, 2026-10-13: « les espèces de sauts de page à chaque nouvelle info »).

Markets, Positions, the Journal, Performance and the Profile reloaded the whole page every minute — a flash, the
scroll lost. Each minute the page now reads its new version in the background and, only when it changed,
swaps its content in place; a page whose content holds its own script (the Profile's sheets) still reloads,
only when it changed. Nothing moves when nothing changed."""
from openinterests.research.momentum_breakout import ui

JS = ui.LIVE_JS


def _again():
    start = JS.index("function again")
    return JS[start:JS.index("\nif(", start)]


def test_a_list_page_never_reloads_unconditionally():
    again = _again()
    assert "fetch(location.href" in again and "no-store" in again and "DOMParser" in again
    #: the one reload left is the changed page that carries its own script
    assert again.count("location.reload()") == 1
    assert again.index("<script") < again.index("location.reload()")


def test_nothing_moves_when_nothing_changed():
    again = _again()
    assert "===served" in again.replace(" ", "")


def test_the_swap_keeps_the_live_figures_and_the_counters():
    again = _again()
    assert ".innerHTML=" in again.replace(" ", "")
    #: the last prices are applied again to the new rows, the counters read their element each tick
    assert "last[" in again and "upd(" in again
    assert 'getElementById("nextscan")' in JS[JS.index("function tick"):]
    assert 'querySelector("[data-funding]")' in JS[JS.index("function fund"):]


def test_a_trade_page_and_an_open_sheet_keep_their_rule():
    tail = JS[JS.index("function again"):]
    assert "[data-still]" in tail and "oidecide" in tail and "/^\\/trade\\//" in tail
