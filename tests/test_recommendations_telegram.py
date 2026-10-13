"""THE RECOMMENDATIONS ON MOMENTUM'S VALIDATED TELEGRAM PATH (Vincent, 2026-10-10: « tous les
parcours de Momentum sont standardisés pour toutes les stratégies »): one list per pass in the
validated grammar with « Open <coin> » buttons, each recommendation proposed under its
strategy's key, its card opened on demand by the approval service in the validated card
grammar, with no button while no order can be sent; sent once; a « Don't send » scan never
listed; an expired one loses its button. The visible texts are pinned (Vincent validates them)."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest

from openinterests.research import recommendations_telegram as rt
from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import rendering as REND
from openinterests.research.machine.l4 import service as S
from openinterests.research.paper.model import utc
from tests.l4_telegram_double import TelegramDouble

JETON, CHAT = "jeton-rec", 424242
HERE = Path(__file__).parent / "fixtures" / "strategies" / "telegram"
ISSUED = "2026-10-10T14:57:12.000Z"
NOW_S = int(datetime(2026, 10, 10, 14, 58, tzinfo=timezone.utc).timestamp())
VALID = "2026-10-11T12:00:00.000Z"
VALID_MS = int(datetime(2026, 10, 11, 12, tzinfo=timezone.utc).timestamp() * 1000)
URL = "http://127.0.0.1:8787"


def rec(coin, worst, stop, target, size, loss, **over):
    r = {"schema": "strategy-recommendation/1", "id": f"ttttt--{coin}-1791633600000", "issued_at": ISSUED,
         "close": "2026-10-10T12:00:00.000Z",
         "strategy": {"id": "ttttt", "name": "Ttttt", "version": 3, "sha256": "61ee660cc61325d3" + "0" * 48},
         "network": "mainnet", "instrument": coin, "direction": "long",
         "entry": {"reference_price": worst, "worst_entry": worst, "how": "the signal close"},
         "stop": stop, "target": {"price": target, "kind": "2 R"}, "valid_until": VALID, "valid_until_ms": VALID_MS,
         "risk": {"base": "reference", "base_amount": "500", "base_set_at": "2026-09-29T10:00:00.000Z",
                  "estimate": True, "per_plan": "0.01", "size": size, "loss": loss},
         "beyond_limits": [], "verdicts": [{"element": "m.rsi", "value": "28.4", "at_ms": 0}],
         "status": "open", "events": []}
    r.update(over)
    return r


SOL = rec("SOL", "110.93", "109.34", "114.11", "3.14", "4.99")
ETH = rec("ETH", "2521.4", "2491.6", "2581.0", "0.1678", "5.00")


class Scene:
    def __init__(self, tmp_path, *rs, scan=True):
        self.t = NOW_S
        self.root, self.approval = tmp_path / "momentum", tmp_path / "approval"
        self.approval.mkdir(parents=True)
        d = self.root / "recommendations"
        d.mkdir(parents=True)
        from tests.profile_scene import set_profile
        set_profile(self.root, "500")
        for r in rs:
            (d / f"{r['id']}.json").write_text(json.dumps(r))
        if scan:                                            # a scan, as the engine records it
            (d / "closes.jsonl").write_text(json.dumps({"status": "manual", "strategy": "ttttt", "at": ISSUED,
                                                        "close_ms": 0, "issued": len(rs)}) + "\n")
        self.double = TelegramDouble(jeton=JETON, chat=CHAT)
        self.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT, "repertoire": str(self.approval),
                                  "momentum": str(self.root)}, transport=self.double, now=lambda: utc(self.t))

    def run(self):
        return rt.Notifier(root=self.root, approval_dir=self.approval, transport=self.double, jeton=JETON,
                           chat=CHAT, now_ms=self.t * 1000, url=URL).run()

    def proposals(self):
        return [l for l in registry.read(self.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]

    def open(self, coin):
        p = next(l for l in self.proposals() if l["coin"] == coin)
        appui = {"id": f"appui-{coin}", "from": {"id": CHAT},
                 "message": {"message_id": p["message_id"], "chat": {"id": CHAT}}, "data": f"o:{p['nonce']}"}
        return self.service.traiter({"update_id": 1, "callback_query": appui})


def pinned(name, text):
    path = HERE / name
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.write_text(text, encoding="utf-8")
    assert text == path.read_text(encoding="utf-8"), f"« {name} » changed — Vincent's validation"


def test_one_list_per_scan_in_the_validated_grammar_with_open_buttons(tmp_path):
    s = Scene(tmp_path, SOL, ETH)
    out = s.run()
    assert len(out["lists"]) == 1 and sorted(out["proposed"]) == [ETH["id"], SOL["id"]]
    [msg] = s.double.envoyes.values()
    pinned("rec-list.html", msg["text"])
    assert msg["reply_markup"] == {"inline_keyboard": [[
        {"text": "Open ETH", "callback_data": f"o:{next(p['nonce'] for p in s.proposals() if p['coin'] == 'ETH')}"},
        {"text": "Open SOL", "callback_data": f"o:{next(p['nonce'] for p in s.proposals() if p['coin'] == 'SOL')}"}]]}
    assert {p["strategy_id"] for p in s.proposals()} == {"rec:ttttt"}
    assert s.run()["lists"] == [] and len(s.double.envoyes) == 1                  # sent once


def test_the_card_opens_on_demand_in_the_validated_grammar_without_a_button(tmp_path):
    s = Scene(tmp_path, SOL, ETH)
    s.run()
    s.open("SOL")
    card = list(s.double.envoyes.values())[-1]
    pinned("rec-card.html", card["text"])
    assert card["reply_markup"] is None and card["html"] is True
    assert "No order can be sent" in card["text"] and "Approve" not in json.dumps(card)


def test_a_dont_send_scan_is_never_listed(tmp_path):
    s = Scene(tmp_path, {**SOL, "telegram": False})
    assert s.run()["lists"] == [] and s.double.envoyes == {} and s.proposals() == []


def test_an_expired_recommendation_loses_its_button(tmp_path):
    s = Scene(tmp_path, SOL)
    s.run()
    s.t = VALID_MS // 1000 + 60
    s.run()
    [msg] = s.double.envoyes.values()
    assert msg["reply_markup"] in (None, {"inline_keyboard": []}) and "expired" in msg["text"]


def test_a_recommendation_proposal_is_shown_never_decided():
    p = {**rt.proposal(SOL, 7, NOW_S, off="the Testnet campaign is not open", url=URL), "strategy_id": "rec:ttttt"}
    assert REND.carte_recommandation(p) and REND.carte_a_la_demande(p) and REND.recommandation_seule(p)
    assert REND.refus_d_entree(p).startswith("Recommendation only")
    assert rt.rec_id_of(p) == SOL["id"] and rt.page_of(p) == f"{URL}/trade/7"
    assert p["order_type"] == "none — the Testnet campaign is not open" and p["side"] == "buy"


def test_the_card_says_the_strategy_s_own_risk_and_a_short_s_side():
    short = rec("BTC", "62000", "63200", "59600", "0.004", "4.80", direction="short")
    short["risk"]["per_plan"] = "0.0075"
    text = rt.card(short, 9, price=None, off="the Testnet campaign is not open")
    assert "BTC · 🔴 Short" in text and "Entry <b>≥ 62,000</b>" in text and "from the sell limit 62,000" in text
    assert "Risk " not in text and "buy back all" not in text


def test_no_other_file_beside_the_records_is_ever_read_as_one(tmp_path):
    from openinterests.research import recommendations as recs
    from openinterests.research.strategies import engine
    d = tmp_path / "recommendations"
    d.mkdir()
    (d / "telegram-lists.json").write_text(json.dumps({"x": {"message_id": 1}}))
    (d / "half.json").write_text('{"schema": "strategy-rec')
    (d / f"{SOL['id']}.json").write_text(json.dumps(SOL))
    assert [r["id"] for r in recs.read(tmp_path)] == [SOL["id"]] == [r["id"] for r in engine.recommendations(tmp_path)]


def test_the_list_s_no_order_line_only_when_no_recommendation_of_it_is_an_order():
    """Vincent, 2026-10-11: the lists said « no order can be sent » while their cards were Testnet orders."""
    paper = {"network": "paper", "order_type": "none — the Testnet campaign is not open"}
    order = {"network": "testnet", "order_type": "limit IOC 0.2 % over the Testnet ask …"}
    assert rt._list_off([paper, paper]) == "the Testnet campaign is not open"
    assert rt._list_off([paper, order]) is None and rt._list_off([order]) is None and rt._list_off([]) is None


def test_a_criterion_s_value_reads_without_a_float_s_tail():
    from openinterests.research.recommendations import readable
    assert readable("68.029470215305613") == "68.0295" and readable("-0.0546757712") == "-0.05468"
    assert readable("2085700.540000 vs 1616793.42") == "2,085,701 vs 1,616,793"
    assert readable("A 1.6457 · B 2.1726") == "A 1.6457 · B 2.1726"
