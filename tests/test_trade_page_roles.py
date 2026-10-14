"""CRITERION ROLES ON THE PAGE AND THE CARD (swing product mandate, lot 6a): a version with roles shows its Conditions
in two groups, « Context » then « Abstains when » — the trigger stays WHY's event card — and its Telegram card three
lines, « Context », « Trigger », « Abstains when »; an abstention reads as what makes the strategy abstain. A version
without roles reads exactly as before, on the page and on the card."""
from __future__ import annotations

import copy
import html as _h
import re
from decimal import Decimal as D

from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import trade_view
from openinterests.research.strategies import trade_top
from tests.test_recommendations_surfaces import rec
from tests.test_strategies_criterion_roles import V6_ROLES
from tests.test_strategies_engine import copy_of_momentum, root, run  # noqa: F401 — the fixture
from tests.test_trade_page_signal import H4, MOMENTUM, NOW, zro

ROLED = copy.deepcopy(MOMENTUM)
for _c, _r in zip(ROLED["selection"]["criteria"], ("context", "trigger", "context", "abstain")):
    _c["role"] = _r


#: the record's groups: the words travel with it, the card reads no strategy code
GROUPS = [["Context", ["Trend D close > EMA 50", "OI vs 72h rising"]], ["Trigger", ["A-B-C confirmed · 4h"]],
          ["Abstains when", ["Funding ≥ 0.01 %/h"]]]


def text(page):
    return [_h.unescape(t.strip()) for t in re.sub(r"<[^>]+>", "|", page).split("|") if t.strip()]


def _check(doc, funding="-0.000016"):
    capture = {"t_ms": NOW, "ctx": {"ZRO": ["37000000", "2.0248", "2.03", funding, "43200000"]}}
    now_doc = {"close_ms": NOW // H4 * H4, "recs": {zro()["plan_id"]: [
        {"element": "daily.close_vs_ema", "state": "pass", "value": "2.0248 vs 1.5"}]}}
    return trade_top.checklist(zro(), doc, capture=capture, now_doc=now_doc, oi_72h={"ZRO": D("38342693")},
                               detection_volume=D("42800000"), now_ms=NOW)


def test_without_roles_the_conditions_read_as_before():
    check = _check(MOMENTUM)
    assert "grouped" not in check and not any("role" in x for x in check["rows"])
    t = text(trade_view.conditions(check))
    assert "Context" not in t and "Abstains when" not in t and t[0] == "Conditions"


def test_with_roles_the_conditions_show_context_then_abstains_when():
    check = _check(ROLED)
    assert check["grouped"] is True
    assert [(x["role"], x["label"], x["rule"], x["now"], x["state"]) for x in check["rows"]] == [
        ("context", "Trend", "D close > EMA 50", "+35.0 %", "pass"),               # no universe volume row (lot 1)
        ("context", "OI vs 72h", "rising", "−3.5 %", "fail"),
        ("abstain", "Funding", "≥ 0.01 %/h", "−0.0016 %/h", "pass")]                 # not abstaining: white
    t = text(trade_view.conditions(check))
    assert t[:4] == ["Conditions", "Detection", "Now · 15:40", "Context"] and "Vol 24h" not in " ".join(t)
    assert t[t.index("Abstains when"):] == ["Abstains when", "Funding · ≥ 0.01 %/h", "—", "−0.0016 %/h"]
    #: the trigger is WHY's event card: no « Trigger » group, no event row on the page
    assert "A-B-C" not in " ".join(t) and "Trigger" not in t
    #: the funding at 0.02 %/h: the strategy abstains now — the row red
    page = trade_view.conditions(_check(ROLED, funding="0.0002"))
    assert page.split("Abstains when")[1].count('class="v now fail"') == 1


def test_a_version_s_three_groups_in_short_words():
    assert trade_top.groups(MOMENTUM) is None
    assert trade_top.groups(ROLED) == GROUPS


def test_the_engine_records_the_groups_of_a_version_with_roles_only(root):  # noqa: F811
    def roled(rules):
        for c, r in zip(rules["selection"]["criteria"], V6_ROLES):
            c["role"] = r
    copy_of_momentum(root, "plain")
    copy_of_momentum(root, "roled", mutate=roled)
    run(root)
    from openinterests.research.strategies import engine
    got = {r["strategy"]["id"]: r for r in engine.recommendations(root)}
    assert "roles" not in got["plain"]
    assert got["roled"]["roles"] == [
        ["Context", ["Trend D close > EMA 50", "RSI D 55–75", "ADX D > 22", "Strength 7d > BTC or ETH", "OI vs 72h rising"]],
        ["Trigger", ["A-B-C confirmed · 4h"]], ["Abstains when", ["Δ 24h > +30 %", "Δ 7d > +60 %", "Funding ≥ 0.01 %/h"]]]


def test_the_card_of_a_version_without_roles_is_unchanged_and_with_roles_says_its_three_lines():
    for side in ("long", "short"):
        r = rec("ZRO", side=side, valid_until_ms=NOW + H4)
        plain = rt.card(r, 7, off="Testnet orders are off", page_url="https://x/t")
        assert "Abstains when" not in plain
        got = rt.card(dict(r, roles=GROUPS), 7, off="Testnet orders are off", page_url="https://x/t")
        before, link = plain.rsplit("\n\n", 1)
        assert got == "\n".join([before, "", "<b>Context</b> Trend D close &gt; EMA 50 · OI vs 72h rising",
                                 "<b>Trigger</b> A-B-C confirmed · 4h", "<b>Abstains when</b> Funding ≥ 0.01 %/h",
                                 "", link])
