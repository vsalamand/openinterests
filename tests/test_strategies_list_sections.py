"""THE STRATEGIES LIST IN TWO SECTIONS (Vincent, 2026-10-15): « Strategies » — every strategy with a saved version,
Active first, then Observed, then Inactive, each with its state pill — and « Drafts · N » — the strategies that are
only a draft. No folding, no filter; the rows unchanged; « + New strategy » after the list, Archived below it.

A strategy with a saved version AND unsaved changes is a strategy: listed under « Strategies » at its version's
state (Active, Observed or Inactive), its row as before — its draft's conditions and side, its state pill and
« Draft » beside it."""
from __future__ import annotations

import json
import re

from openinterests.research.strategies import momentum, pages, store
from tests.test_strategies_initial_configurations import CONFIGS

NOW = "2026-10-15T12:00:00.000Z"


def _cfg(stem):
    return json.loads((CONFIGS / f"{stem}.json").read_text())


def _saved(root, ident, stem, name=None):
    d = _cfg(stem)
    store.create(root, ident=ident, name=name or ident, rules=d, now=NOW)
    store.save(root, ident, now=NOW)


def _draft(root, ident, stem):
    store.create(root, ident=ident, name=ident, rules=_cfg(stem), now=NOW)


def scene(root):
    store.seed(root)                                                  # Momentum, active (v6)
    _saved(root, "ttttt", "4-short-rejected-breakout")
    store.activate(root, "ttttt", now=NOW)
    _saved(root, "watched", "3-long-pullback-in-a-trend")
    store.observe(root, "watched", now=NOW)
    _saved(root, "resting", "5-long-reversal-after-capitulation")
    _saved(root, "edited", "2-long-expansion-after-compression")       # a version, then unsaved changes
    store.edit(root, "edited", rules=dict(_cfg("2-long-expansion-after-compression"), clock="session-openings"), now=NOW)
    _saved(root, "edited-live", "1-long-breakout-after-consolidation")
    store.activate(root, "edited-live", now=NOW)                      # in each group, the store's order (by id)
    store.edit(root, "edited-live", rules=dict(_cfg("1-long-breakout-after-consolidation"), clock="session-openings"),
               now=NOW)
    for i, stem in enumerate(("6a-short-deleveraging-breakdown", "6b-short-deleveraging-sweep", "1-short-breakout-after-consolidation")):
        _draft(root, f"draft-{i}", stem)
    _saved(root, "shelved", "4-long-rejected-breakout")
    store.archive(root, "shelved", now=NOW)


def _sections(html):
    """[(heading, [(id, pills)])] in the page's order; « new » where « + New strategy » sits."""
    out, cur = [], None
    for m in re.finditer(r'<div class="(ptitle|sgroup)">([^<]*)</div>|<a class="row" data-sid="([^"]+)"[^>]*>(.*?)</a>|(id="oinew")', html):
        if m.group(1):
            cur = (m.group(2), [])
            out.append(cur)
        elif m.group(3):
            cur[1].append((m.group(3), re.findall(r'<span class="pill[^"]*">([^<]+)</span>', m.group(4))))
        else:
            out.append(("new", []))
    return out


def test_two_sections_active_then_observed_then_inactive_then_drafts_counted(tmp_path):
    scene(tmp_path)
    s = _sections(pages.catalogue(tmp_path))
    heads = [h for h, _ in s]
    assert heads == ["Strategies", "Drafts · 3", "new", "Archived"]
    strategies = dict(s)["Strategies"]
    assert [i for i, _ in strategies] == ["edited-live", momentum.ID, "ttttt", "watched", "edited", "resting"]
    assert dict(strategies) == {momentum.ID: ["Active"], "ttttt": ["Active"], "edited-live": ["Active", "Draft"],
                                "watched": ["Observed"], "resting": ["Saved"], "edited": ["Draft"]}
    assert [i for i, _ in dict(s)["Drafts · 3"]] == ["draft-0", "draft-1", "draft-2"]
    assert all(p == ["Draft"] for _, p in dict(s)["Drafts · 3"])


def test_the_rows_are_unchanged(tmp_path):
    scene(tmp_path)
    html = pages.catalogue(tmp_path)
    row = re.search(r'<a class="row" data-sid="draft-0".*?</a>', html).group(0)
    assert row == ('<a class="row" data-sid="draft-0" href="strategies/draft-0/edit/"><div class="mid"><div class="name">'
                   'draft-0</div><div class="sub">7 conditions · Short</div></div><div class="end">'
                   '<span class="pill draft">Draft</span></a>'.replace("</span></a>", "</span></div></a>"))


def test_no_draft_no_drafts_section(tmp_path):
    store.seed(tmp_path)
    heads = [h for h, _ in _sections(pages.catalogue(tmp_path))]
    assert heads == ["Strategies", "new"]
