"""USAGE COUNTED PER ACCOUNT (framing 93-markets-levels, lot 5; Vincent, 2026-12-14: « Tu peux les suivre pour compter
l'usage réel dans le produit »): the themes opened and the Levels rows opened, per account and per UTC day."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.account import files as af
from openinterests.app import columns, ui, usage
from tests import home_scene as S

A, B = "0x" + "a" * 40, "0x" + "b" * 40
DAY = 1_765_713_600_000          # 2025-12-14 12:00 UTC


def test_each_use_counted_on_its_day_in_its_own_account_s_file(tmp_path):
    with af.account(A):
        usage.count(tmp_path, "theme", "levels", "markets", at_ms=DAY)
        usage.count(tmp_path, "theme", "levels", "markets", at_ms=DAY + 60_000)
        got = usage.count(tmp_path, "level", "day", "home", at_ms=DAY + 86_400_000)
        assert got == {"level|day|home": 1}
        assert usage.load(tmp_path) == {"2025-12-14": {"theme|levels|markets": 2}, "2025-12-15": {"level|day|home": 1}}
    with af.account(B):
        assert usage.load(tmp_path) == {}


@pytest.mark.parametrize("event", [("theme", "nope", "markets"), ("level", "levels", "home"), ("click", "x", "home"),
                                   ("theme", "levels", "asset"), (None, None, None)])
def test_an_event_not_named_is_refused_and_nothing_written(tmp_path, event):
    with af.account(A):
        with pytest.raises(ValueError):
            usage.count(tmp_path, *event, at_ms=DAY)
        assert not (af.mine(tmp_path) / usage.FILE).exists()


def test_a_file_that_no_longer_reads_is_set_aside_never_overwritten(tmp_path):
    with af.account(A):
        path = af.mine(tmp_path) / usage.FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{not json")
        usage.count(tmp_path, "theme", "movers", "markets", at_ms=DAY)
        aside = list(path.parent.glob(usage.FILE + ".unread-*"))
        assert [p.read_text() for p in aside] == ["{not json"]
        assert json.loads(path.read_text()) == {"days": {"2025-12-14": {"theme|movers|markets": 1}}}


def test_a_read_that_fails_for_another_cause_keeps_the_file(tmp_path, monkeypatch):
    """Adverse review of 5efcd6ef: a read failing (too many files open) never sets a sound file aside."""
    with af.account(A):
        usage.count(tmp_path, "theme", "movers", "markets", at_ms=DAY)
        path = af.mine(tmp_path) / usage.FILE
        kept = path.read_text()
        monkeypatch.setattr(usage, "_read", lambda p: (_ for _ in ()).throw(OSError(24, "Too many open files")))
        with pytest.raises(OSError):
            usage.count(tmp_path, "theme", "movers", "markets", at_ms=DAY)
        assert path.read_text() == kept and not list(path.parent.glob(usage.FILE + ".unread-*"))


def test_a_card_of_trending_opened_is_kept_with_its_market_and_time_in_its_own_account_s_file(tmp_path):
    with af.account(A):
        usage.count(tmp_path, "trending", "ZEC", "home", at_ms=DAY)
        usage.count(tmp_path, "trending", "xyz:SPCX", "home", at_ms=DAY + 5)
        for bad in ("a b", "../x", "x" * 40, 7, None):
            with pytest.raises(ValueError):
                usage.count(tmp_path, "trending", bad, "home", at_ms=DAY)
        lines = (af.mine(tmp_path) / usage.OPENS).read_text().splitlines()
        assert [json.loads(x) for x in lines] == [{"at_ms": DAY, "coin": "ZEC"}, {"at_ms": DAY + 5, "coin": "xyz:SPCX"}]
        assert usage.load(tmp_path) == {}
    with af.account(B):
        assert not (af.mine(tmp_path) / usage.OPENS).exists()


def test_every_theme_and_level_group_is_an_event():
    assert usage.events() == {"theme": tuple(v for v, _ in columns.VIEWS), "level": tuple(columns.LEVEL_GROUPS)}


def test_a_levels_row_names_its_group_and_every_page_sends_the_use():
    cap, bases, extra = S.real()
    page = columns.board(cap, bases=bases, extra=extra, now_ms=cap["t_ms"] + 60_000, config=columns.default())
    #: IN « ALL » A ROW NAMES THE LEVEL IT SPEAKS OF (framing 107), an asset's link each
    assert set(re.findall(r'<a class="lk" href="[^"]+" data-lv=(\w+)>', page)) >= {"day", "week"}
    #: ONLY A ROW THAT OPENS ITS ASSET (adverse review of 5efcd6ef: the asset's own row, a div, is no opening)
    assert 'closest("a[data-lv][href],' in ui.assets()[ui.SCRIPT_FILE]
    assert '"/api/usage"' in ui.assets()[ui.SCRIPT_FILE]
