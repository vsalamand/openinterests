"""THE FIFTH TAB IS « PLAYBOOK » (Vincent, 2026-10-27: « Juste l'onglet »): its label only — the address, the page's
title and every « strategy » elsewhere stay."""
from openinterests.research.momentum_breakout import ui


def test_the_fifth_tab_is_named_playbook_at_the_same_address():
    assert ui.TABS[-1] == ("Playbook", "strategies/")
    assert "Strategies" not in [label for label, _ in ui.TABS]


def test_the_strategies_list_marks_the_playbook_tab_and_keeps_its_own_title():
    from openinterests.research.strategies import pages
    import inspect
    src = inspect.getsource(pages)
    assert 'ui.shell("Strategies", "Playbook", body)' in src
