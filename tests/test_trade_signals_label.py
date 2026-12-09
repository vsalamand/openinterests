"""« TRADE SIGNALS » REPLACES « TRADE IDEAS » IN THE RETAIL (Vincent, 2026-11-30, 21 h UTC; framing
`openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md`, « Trois points à revoir avant la validation
définitive des interfaces »): the words shown only — titles, accessible names, links, navigation —, never the code's
names (modules, functions, JSON keys) nor the Admin."""
from __future__ import annotations

import re

import pytest

from openinterests.app import columns, ui
from tests import home_scene as S


@pytest.fixture(autouse=True)
def _network(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")


def _shown(html: str) -> str:
    """What a reader or a screen reader meets: the text, and every attribute a browser says (aria-label, title, alt)."""
    text = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", html)
    said = " ".join(re.findall(r'(?:aria-label|title|alt|data-tip)="([^"]*)"', text))
    return re.sub(r"<[^>]+>", " ", text) + " " + said


@pytest.mark.parametrize("state", S.STATES)
def test_the_home_never_says_trade_ideas(state):
    """The Home of framing 90 (lot 4) no longer shows Trade Signals (Vincent, 2026-12-09: « Oui, tout retirer »); the
    retired word never comes back."""
    html = S.page(state)
    assert "Trade Ideas" not in html and "Trade ideas" not in html and "Trade ideas" not in _shown(html)


def test_no_common_retail_page_says_trade_ideas():
    """Markets, Search and the Home: the pages everybody is served."""
    cap, bases, facts = S.real()
    files = ui.pages([], capture=cap, now_ms=cap["t_ms"] + 60_000, held={}, bases=bases, config=columns.default(),
                     extra=facts, common=True)
    files[ui.HOME_FILE] = S.page("several")
    for name, html in files.items():
        if name.endswith(".html"):
            shown = _shown(html)                                    # a script's comments name a mandate, never shown
            assert "Trade Ideas" not in shown and "Trade ideas" not in shown, name


def test_a_retired_ideas_column_kept_in_a_profile_is_named_trade_signals():
    """A profile saved with the retired column keeps it, set aside (`columns.view_columns`): its name, if ever shown,
    the Retail's word."""
    assert columns.TRADE_IDEAS == "Trade Signals"
