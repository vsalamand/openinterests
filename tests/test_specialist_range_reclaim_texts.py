"""No Value Pullback text in Range Reclaim's path (mandate MVP 2 T2, Result 1.3).

One test per rendering: the card, the admin preview, the progress and end
messages for both sides with every exit cause, and the dashboard. The card
follows the reviewed message rules: Why now in three parts, the plan block
with the loss marked ≈, the card's validity apart from the trade's
invalidation and from the stop.
"""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.research.paper import dashboard
from openinterests.research.paper import derive as dv
from openinterests.research.paper import telegram_text as tt
from openinterests.research.paper.model import fmt_int, local_time
from openinterests.specialists import range_reclaim as RR
from openinterests.specialists import store
from openinterests.specialists.admin import Admin
from openinterests.specialists.family import example_candles

#: Words only Value Pullback says.
VP = ("yesterday's value", "day's average", "reading", "take profit", "pullback",
      "accepted", "back inside")
DEFAUTS = {p.name: p.default for p in RR.PARAMS}
EX = RR.EXAMPLES["card"]
DRIVER = {"strategy": "range-btc", "version": 1, "display": "Range Reclaim · BTC",
          "family": RR.FAMILY, "l4": "paper:range-btc"}


def _sans_vp(texte):
    bas = re.sub(r"<[^>]+>", "", texte).lower()
    return [mot for mot in VP if mot in bas]


def _signal(side_mirror=False):
    b, v = example_candles(EX)
    if side_mirror:
        b = {t: (150000 - o, 150000 - l, 150000 - h, 150000 - c) for t, (o, h, l, c) in b.items()}
    verdict = RR.evaluate(b, v, EX["decision_ts"], DEFAUTS)
    assert verdict["status"] == "setup"
    return {"n": 1, "label": "#1", "source": "live", "side": verdict["side"],
            "plan": verdict["plan"], "facts": verdict["facts"],
            "close_ref": verdict["plan"]["close_ref"], "expires": verdict["plan"]["expires"],
            "driver": DRIVER, "t_signal": EX["decision_ts"]}


def test_the_card_says_why_now_the_plan_and_its_validity_with_no_value_pullback_word():
    sig = _signal()
    fiche = dv._fiche_agent(sig, now_ts=EX["decision_ts"] + 70, fees=None)
    carte = tt.card(fiche)
    assert _sans_vp(carte) == [], _sans_vp(carte)
    assert "<b>Why now</b>" in carte and "traded below yesterday's low" in carte
    assert "can continue up to yesterday's high" in carte
    assert "Invalidated after entry by an hourly close back below" in carte
    assert "<pre>" in carte and "≈ −$" in carte and "Ratio     1.52" in carte
    assert re.search(r"<i>Card valid until \d\d:\d\d while BTC stays between [\d ]+ and [\d ]+\.</i>", carte)
    assert "specialist" not in carte.lower()


@pytest.mark.parametrize("mirror", [False, True])
@pytest.mark.parametrize("kind, mot", [("stop", "Stop"), ("take profit", "Target"),
                                       ("time stop", "Time stop"), ("exit rule", None)])
def test_progress_and_end_messages_name_range_reclaims_own_exits(mirror, kind, mot):
    sig = _signal(mirror)
    rec = {"fill": "74635.84", "stop": sig["plan"]["stop"], "target": sig["plan"]["target"],
           "stop_loss_gross": "10", "target_gain_gross": "15.2", "size": "0.00977",
           "notional": "729", "exit": sig["plan"]["target"], "exit_kind": kind,
           "exit_ts": EX["decision_ts"] + 7200, "held_s": 7200, "net": "-11.28", "r": "-1.13",
           "status": "closed"}
    sig = {**sig, "recorded": rec, "decided_at": EX["decision_ts"] + 300, "result": "lost"}
    en_cours, fin = tt.followed(sig), tt.ended(sig)
    assert _sans_vp(en_cours) == [] and _sans_vp(fin) == []
    assert en_cours.startswith("<b>IN PROGRESS · #1")
    attendu = mot or ("Back above yesterday's high" if mirror else "Back below yesterday's low")
    assert fin.startswith(f"<b>ENDED · {attendu} · #1")
    assert "🟢" not in fin and "🔴" not in fin
    page = dashboard._cause(sig, kind)
    assert page == attendu[0].lower() + attendu[1:]


def test_the_admin_preview_of_a_range_reclaim_agent(tmp_path):
    class Lecteur:
        def candles(self, now, lookback):
            return {"closed": EX["candles"], "current_open": None, "t_read": now,
                    "source": "fixture"}
    admin = Admin(agents_dir=tmp_path / "a", paper_dir=tmp_path / "p", market=Lecteur(),
                  clock=lambda: EX["decision_ts"] + 1800)
    store.create(tmp_path / "a", agent_id="range-btc", name="Range Reclaim · BTC",
                 family=RR.FAMILY, universe=["BTC"], params=DEFAUTS, now=1)
    page = admin.get("/agent/range-btc", {})[1]
    assert _sans_vp(page) == [], _sans_vp(page)
    assert "A setup now:" in page and "Ratio     1.52" in page
    #: only 4h decisions: no hourly silence counted as a failed setup
    assert "Last 14 days:" in page
    assert "not activated" not in page
