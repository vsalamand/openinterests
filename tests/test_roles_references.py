"""CRITERION ROLES, PINNED (Vincent, 2026-10-14: « La révision 2 du lot 6a me convient pour le reste », and the 24h
volume floor out of the Conditions — the universe's rule, not a criterion): Momentum Breakout Swing's v6 rules
re-expressed as a version WITH roles — its filters context, A-B-C the trigger, its 24h and 7-day ceilings and its
funding abstentions — on the ZRO scene of the Conditions reference. The trade page's Conditions read « Context » then
« Abstains when », the strength in its two rows in Context, no volume row, no Trigger group (WHY's event card); the
Telegram card says « Context », « Trigger », « Abstains when » before « Plan › »."""
from __future__ import annotations

import copy
import json

from openinterests.research.strategies import trade_top
from tests import test_trade_page_conditions_reference as ref
from tests.test_parcours_common import pinned
from tests.test_recommendations_telegram import ETH, SOL, Scene
from tests.test_recommendations_telegram import pinned as pinned_tg
from tests.test_strategies_criterion_roles import V6_ROLES
from tests.test_trade_page_v6 import text

V7 = copy.deepcopy(ref.V6)
for _c, _r in zip(V7["selection"]["criteria"], V6_ROLES):
    _c["role"] = _r


def test_the_conditions_of_a_version_with_roles(tmp_path, monkeypatch):
    monkeypatch.setattr(ref, "V6", V7)
    page = ref._scene(tmp_path)
    t = text(page)
    cond = t[t.index("Conditions"):]
    assert cond[:4] == ["Conditions", "Detection", "Now · 15:40", "Context"]
    ctx, abst = cond[cond.index("Context"):cond.index("Abstains when")], cond[cond.index("Abstains when"):]
    assert "Strength 7d · vs BTC" in ctx and "Strength 7d · vs ETH" in ctx                 # the strength: Context
    assert [x for x in abst if " · " in x] == ["Δ 24h · > +30 %", "Δ 7d · > +60 %", "Funding · ≥ 0.01 %/h"]
    assert "Vol 24h" not in " ".join(cond) and "Trigger" not in cond
    pinned("rec-trade-page-conditions-roles.html", page, "web")


def test_the_card_of_a_version_with_roles(tmp_path):
    groups = trade_top.groups(V7)
    assert [g for g, _ in groups] == ["Context", "Trigger", "Abstains when"]
    s = Scene(tmp_path, dict(SOL, roles=groups), ETH)
    s.run()
    s.open("SOL")
    card = list(s.double.envoyes.values())[-1]["text"]
    assert "<b>Trigger</b> A-B-C confirmed · 4h" in card and "Vol 24h" not in card
    assert card.index("<b>Context</b>") < card.index("<b>Abstains when</b>") < card.index("Plan ›")
    pinned_tg("rec-card-roles.html", card)
    assert json.dumps(groups, ensure_ascii=False).count("Strength") == 1
