"""THE MARGIN REFUSAL IN ONE SHORT LINE BESIDE APPROVE (Vincent, 2026-10-13, reviews 17-designer-review v3): when
the margin rule refuses the order the size rule gives now, the page says it before the press, with the rule's own
figures — « Free margin $5.37 · $19.24 needed at 3× » (the margin needed is what the free margin must be: the notional
over the rule's leverage and over the 2 % it keeps, rounded up — grouped validation, 2026-10-15) — and Approve is not
pressable. The rule, its sentence in the trader's log and on Telegram are unchanged."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import margin as mg
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.test_momentum_margin import WITHIN


def test_the_rule_s_refusal_in_one_short_line():
    _lev, why = mg.choose(notional="56.55", limit="0.16493", stop="0.17951", short=True, free="5.37", bounds=WITHIN, max_leverage=3)
    assert why.startswith("the $5.37 available to trade does not cover the $56.55 position even at 3× isolated")
    assert mg.short_line(why) == "Available to trade $5.37 · $19.24 needed at 3×"
    assert mg.short_line("the Testnet ask $1.0 is above the buy limit $0.9") is None
    assert mg.short_line(None) is None


def test_the_page_says_it_before_the_press_and_approve_waits(tmp_path, sdk_types):
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    assert s.desk().state(r["id"])["refusal"] is None                     # 1,000 free: the order fits
    s.tn.sc.t += 60                                                         # past the display reads' reuse
    s.tn.book.withdrawable = D("5.37")
    st = s.desk().state(r["id"])
    assert st["panel"] == "to_decide" and re.fullmatch(r"Available to trade \$5\.37 · \$\d+\.\d\d needed at 7×", st["refusal"])


def test_an_order_that_cannot_leave_shows_its_reason_beside_a_neutral_disabled_approve():
    from openinterests.research.momentum_breakout import market, web
    js = web.DECIDE_JS
    assert "esc(s.short || s.say)" in js and 'buttons(["approve", "Review order", true])' in js
    assert ".bact .decide .go:disabled" in market.CSS and "#1F1F23" in market.CSS
    #: after the state's other rules: the grey wins over the opacity of every disabled button
    assert market.CSS.index(market.OFF_CSS) > market.CSS.index(".bact .decide button:disabled{opacity:.35")


def test_the_decision_header_s_status_words_and_leverage(tmp_path, sdk_types):
    from tests.test_parcours_common import Path_
    from openinterests.research.momentum_breakout import web
    assert mg.status_words("the $5.37 available to trade does not cover the $194.20 position even at 5× isolated, 2 % kept") \
        == "available to trade $5.37, $39.64 needed"
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    st = s.desk().state(r["id"])
    assert st["block"] is None and st["lev"] == 7                          # the quote's leverage, nothing blocks
    s.tn.sc.t += 60
    s.tn.book.withdrawable = D("5.37")
    st = s.desk().state(r["id"])
    assert re.fullmatch(r"available to trade \$5\.37, \$\d+\.\d\d needed", st["block"]) and st["lev"] == 7
    js = web.DECIDE_JS
    assert 'getElementById("oistatus")' in js and '"Not takeable · " + why' in js
    assert "s.refusal && !st" in js                                       # no second message beside the button
