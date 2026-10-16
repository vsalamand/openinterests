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


# -- ONE COMMON LIST PER CLOSE (Vincent, 2026-10-16: « une liste par stratégie par clôture → beaucoup de messages ») --

FADE = {"id": "fade", "name": "Divergence fade · Short", "version": 1, "sha256": "ab" * 32}


def a_short(coin, worst, stop, target, size, loss):
    return rec(coin, worst, stop, target, size, loss, id=f"fade--{coin}-1791633600000", strategy=FADE,
               direction="short")


def test_one_common_list_per_close_for_every_strategy_with_one_open_button_per_proposition(tmp_path):
    """ONE list per 4h close for every strategy, each line a proposition — strategy · market · side · RR — each
    with its own Open button to its card; each proposal under its own strategy's key, all naming that one list."""
    eth = a_short("ETH", "2521.4", "2551.2", "2461.8", "0.1678", "5.00")
    sol = a_short("SOL", "110.93", "112.52", "107.75", "3.14", "4.99")
    s = Scene(tmp_path, SOL, ETH, eth, sol, scan=False)
    out = s.run()
    [(mid, msg)] = s.double.envoyes.items()
    assert len(out["lists"]) == 1 and len(out["proposed"]) == 4
    props = s.proposals()
    assert {p["strategy_id"] for p in props} == {"rec:ttttt", "rec:fade"} and {p["message_id"] for p in props} == {mid}
    head, fade, ttttt = msg["text"].split("\n\n")[:3]
    assert head.splitlines()[0] == "<b>4h close · 14:00 Paris</b>"
    #: NO REPETITION (Vincent, 2026-10-16): ONE subheader per strategy and side, its markets under it
    assert fade.splitlines() == ["<b>Divergence fade · Short</b>", "<b>ETH</b>", "<b>SOL</b>"]
    assert ttttt.splitlines() == ["<b>Ttttt · Long</b>", "<b>ETH</b>", "<b>SOL</b>"]
    nonce = {(p["strategy_id"], p["coin"]): p["nonce"] for p in props}
    buttons = [b for line in msg["reply_markup"]["inline_keyboard"] for b in line]
    assert [b["callback_data"] for b in buttons] == [f"o:{nonce[k]}" for k in (
        ("rec:fade", "ETH"), ("rec:fade", "SOL"), ("rec:ttttt", "ETH"), ("rec:ttttt", "SOL"))]
    #: never two buttons named alike: a market listed twice is named by its side
    assert [b["text"] for b in buttons] == ["Open ETH · Short", "Open SOL · Short", "Open ETH · Long", "Open SOL · Long"]
    assert s.run()["lists"] == [] and len(s.double.envoyes) == 1                  # sent once
    s.open("ETH")
    assert len(s.double.envoyes) == 2                                             # its card, on demand


def test_the_list_says_each_proposition_s_own_reason_when_they_differ():
    """« Recommendations only: no order can be sent (… not listed on Testnet) » kept per line, compact, when the
    list's propositions do not share one reason — a Testnet order's line says none; one shared reason stays the
    list's own line, as validated."""
    from decimal import Decimal as D
    group = {"moment": "4h close · 14:00 Paris", "at_ms": NOW_S * 1000}
    eth = a_short("ETH", "2521.4", "2551.2", "2461.8", "0.1678", "5.00")
    rows = [{"r": SOL, "state": "to decide", "rr": None, "off": None},
            {"r": eth, "state": "to decide", "rr": D("2.1"), "off": "not listed on Testnet"}]
    text = rt.list_text(group, rows, now_ms=NOW_S * 1000)
    assert "Recommendations only" not in text
    assert text.split("\n\n")[1:] == ["<b>Ttttt · Long</b>\n<b>SOL</b>",
                                      "<b>Divergence fade · Short</b>\n<b>ETH</b> · RR 2.1 · ⛔ not listed on Testnet"]
    same = [dict(x, off="Testnet orders are off") for x in rows]
    text = rt.list_text(group, same, now_ms=NOW_S * 1000)
    assert "<b>⛔ Recommendations only: no order can be sent (Testnet orders are off).</b>" in text
    assert "⛔" not in "\n".join(text.split("\n\n")[1:])


def test_a_market_s_validity_only_when_it_differs_from_the_list_s():
    """The list's validity once — the one most of its markets share —, a market's own only when it differs; one all
    the markets of a subheader share, said once on that subheader."""
    group = {"moment": "4h close · 14:00 Paris", "at_ms": NOW_S * 1000}
    sooner = VALID_MS - 12 * 3_600_000
    eth = a_short("ETH", "2521.4", "2551.2", "2461.8", "0.1678", "5.00")
    sol = a_short("SOL", "110.93", "112.52", "107.75", "3.14", "4.99")
    rows = [{"r": SOL, "state": "to decide", "rr": None, "off": None},
            {"r": dict(ETH, valid_until_ms=sooner), "state": "to decide", "rr": None, "off": None},
            {"r": dict(eth, valid_until_ms=sooner), "state": "to decide", "rr": None, "off": None},
            {"r": dict(sol, valid_until_ms=sooner), "state": "to decide", "rr": None, "off": None},
            {"r": dict(SOL, id="ttttt--BTC", instrument="BTC"), "state": "to decide", "rr": None, "off": None}]
    text = rt.list_text(group, rows, now_ms=NOW_S * 1000)
    assert text.splitlines()[1] == "⏰ Valid until <b>Sun 11 Oct, 02:00</b>"
    assert text.split("\n\n")[1:] == ["<b>Ttttt · Long</b>\n<b>SOL</b> · until Sun 14:00\n<b>ETH</b>\n<b>BTC</b> · until Sun 14:00",
                                      "<b>Divergence fade · Short</b>\n<b>ETH</b>\n<b>SOL</b>"]
    rows[1] = dict(rows[1], r=dict(rows[1]["r"], valid_until_ms=VALID_MS))          # Ttttt's three share the list's
    text = rt.list_text(group, rows, now_ms=NOW_S * 1000)
    assert text.splitlines()[1] == "⏰ Valid until <b>Sun 11 Oct, 14:00</b>"
    assert text.split("\n\n")[1:] == ["<b>Ttttt · Long</b>\n<b>SOL</b>\n<b>ETH</b>\n<b>BTC</b>",
                                      "<b>Divergence fade · Short</b> · until Sun 02:00\n<b>ETH</b>\n<b>SOL</b>"]


def test_a_proposition_s_own_reason_is_its_proposal_s_compact():
    paper = {"network": "paper", "coin": "xyz:HOOD", "order_type": "none — xyz:HOOD is not listed on Testnet"}
    assert rt.row_off(paper) == "not listed on Testnet"
    assert rt.row_off({**paper, "order_type": "none — the Testnet campaign is not open"}) == "the Testnet campaign is not open"
    assert rt.row_off({"network": "testnet", "coin": "BTC", "order_type": "limit IOC …"}) is None


# -- A CLOSE'S LIST WITHIN TELEGRAM'S LIMITS, WITHOUT ANY FILTER OR CAP (review of #989, finding I-1; Vincent: « aucun
#    nouveau filtre ni plafond »): one message while it fits, else consecutive messages of the same grammar --

TEXT_UNITS, BUTTONS = 4096, 100                       # Telegram's own limits: a message's text, a keyboard's buttons


def many(n):
    """`n` propositions of one close, alternately a long of Ttttt and a short of Divergence fade, never two of one
    strategy on one market."""
    out = []
    for i in range(n):
        coin = f"K{i // 2:03d}"
        out.append(rec(coin, "110.93", "109.34", "114.11", "3.14", "4.99", id=f"ttttt--{coin}-1") if i % 2 == 0
                   else a_short(coin, "110.93", "112.52", "107.75", "3.14", "4.99"))
    return out


def visible_units(html_text):
    """The length Telegram counts: the text after its HTML entities, in UTF-16 code units."""
    import html
    import re
    return len(html.unescape(re.sub(r"<[^>]+>", "", html_text)).encode("utf-16-le")) // 2


def buttons_of(msg):
    return [b for line in (msg["reply_markup"] or {}).get("inline_keyboard", []) for b in line]


def test_ten_propositions_are_one_message_as_validated(tmp_path):
    """Under the limits nothing changes: ONE message, byte for byte the list the validated grammar gave before."""
    s = Scene(tmp_path, *many(10), scan=False)
    s.run()
    s.run()
    [(mid, msg)] = s.double.envoyes.items()
    rows = "\n".join(f"<b>K{i:03d}</b>" for i in range(5))
    assert msg["text"] == ("<b>4h close · 14:00 Paris</b>\n⏰ Valid until <b>Sun 11 Oct, 14:00</b>\n"
                           "<b>⛔ Recommendations only: no order can be sent (Testnet orders are off).</b>\n\n"
                           f"<b>Divergence fade · Short</b>\n{rows}\n\n<b>Ttttt · Long</b>\n{rows}\n\n"
                           '<a href="http://127.0.0.1:8787/">Markets ›</a>')
    nonce = {(p["strategy_id"], p["coin"]): p["nonce"] for p in s.proposals()}
    order = [("rec:fade", f"K{i:03d}") for i in range(5)] + [("rec:ttttt", f"K{i:03d}") for i in range(5)]
    assert [b["callback_data"] for b in buttons_of(msg)] == [f"o:{nonce[k]}" for k in order]
    assert [len(line) for line in msg["reply_markup"]["inline_keyboard"]] == [2] * 5
    assert {p["message_id"] for p in s.proposals()} == {mid}


def test_a_hundred_and_fifty_propositions_are_consecutive_messages_each_within_telegram_s_limits(tmp_path):
    """150 propositions: several messages — the close's header on the first, the strategy · side subheader again where
    its markets continue, Markets › on the last —, each within Telegram's limits; every proposition listed once, with
    its Open button in the very message its proposal names, which opens its card; later edits edit that message."""
    s = Scene(tmp_path, *many(150), scan=False)
    s.run()
    s.run()
    msgs = list(s.double.envoyes.items())
    assert len(msgs) >= 2
    props = s.proposals()
    assert len(props) == 150 and len({p["nonce"] for p in props}) == 150
    for i, (mid, msg) in enumerate(msgs):
        assert visible_units(msg["text"]) <= TEXT_UNITS and len(buttons_of(msg)) <= BUTTONS
        first = msg["text"].split("\n")[0]
        assert (first == "<b>4h close · 14:00 Paris</b>") == (i == 0)
        if i:
            assert first in ("<b>Divergence fade · Short</b>", "<b>Ttttt · Long</b>")
        assert ("Markets ›" in msg["text"]) == (i == len(msgs) - 1)
        mine = [p for p in props if p["message_id"] == mid]
        assert sorted(b["callback_data"] for b in buttons_of(msg)) == sorted(f"o:{p['nonce']}" for p in mine)
        rows = [l for l in msg["text"].split("\n") if l.startswith("<b>K")]
        assert len(rows) == len(mine) > 0
    assert sum(len(buttons_of(m)) for _, m in msgs) == 150
    #: the card of a proposition of the last message opens, its click checked against that very message
    late = next(p for p in props if p["message_id"] == msgs[-1][0])
    before = len(s.double.envoyes)
    appui = {"id": "appui-late", "from": {"id": CHAT}, "data": f"o:{late['nonce']}",
             "message": {"message_id": late["message_id"], "chat": {"id": CHAT}}}
    s.service.traiter({"update_id": 2, "callback_query": appui})
    assert len(s.double.envoyes) == before + 1
    #: expired: each message edited in place, still within the limits, without any button
    s.t = VALID_MS // 1000 + 60
    s.run()
    for mid, _ in msgs:
        msg = s.double.envoyes[mid]
        assert "expired" in msg["text"] and buttons_of(msg) == []
        assert visible_units(msg["text"]) <= TEXT_UNITS


def test_long_lines_split_by_the_text_s_length_too():
    """The split counts the text as well as the buttons: long reasons on every line, each part within 4,096 units."""
    group = {"moment": "4h close · 14:00 Paris", "at_ms": NOW_S * 1000}
    rows = [{"r": r, "state": "to decide", "rr": None, "off": f"{r['instrument']} is not listed on Testnet {'·' * 40}"}
            for r in many(150)]
    parts = rt.list_parts(group, rows, now_ms=NOW_S * 1000, url=URL)
    assert len(parts) >= 3
    assert sorted(x["r"]["id"] for _, xs in parts for x in xs) == sorted(x["r"]["id"] for x in rows)
    for text, xs in parts:
        assert visible_units(text) <= TEXT_UNITS and len(xs) <= BUTTONS
    one = rt.list_parts(group, rows[:2], now_ms=NOW_S * 1000, url=URL)
    assert one == [(rt.list_text(group, rows[:2], now_ms=NOW_S * 1000, url=URL), rows[:2])]


class FailingDouble:
    """The strict double, its `n`-th sent message refused as Telegram refuses one (« message is too long »)."""

    def __init__(self, double, n):
        self.double, self.n, self.sends = double, n, 0

    def __getattr__(self, name):
        return getattr(self.double, name)

    def send_message(self, *a, **kw):
        self.sends += 1
        if self.sends == self.n:
            from tests.l4_telegram_double import PanneTelegram
            raise PanneTelegram("Bad Request: message is too long")
        return self.double.send_message(*a, **kw)


def test_a_list_telegram_refuses_is_logged_and_blocks_neither_the_next_list_nor_the_next_pass(tmp_path, caplog):
    """A refused message never stops the pass: the error is logged with the close and its count, the next close's list
    is sent, and the next pass sends what was refused; nothing is proposed without its message."""
    later = [dict(r, id=r["id"] + "-b", close="2026-10-10T16:00:00.000Z", issued_at="2026-10-10T16:57:12.000Z")
             for r in many(4)[2:]]
    s = Scene(tmp_path, *many(2), *later, scan=False)
    s.double = FailingDouble(s.double, 1)
    with caplog.at_level("ERROR"):
        out = s.run()
    assert [k for k, _ in out["errors"]] == ["close@2026-10-10T12:00:00.000Z"]
    assert any("close@2026-10-10T12:00:00.000Z" in m and "2 propositions" in m for m in caplog.messages)
    assert out["lists"] == ["close@2026-10-10T16:00:00.000Z"] and len(s.double.envoyes) == 1
    assert len(s.proposals()) == 2
    out = s.run()
    assert out["lists"] == ["close@2026-10-10T12:00:00.000Z"] and len(s.proposals()) == 4


def test_a_continuation_telegram_refuses_is_sent_on_the_next_pass(tmp_path, caplog):
    """The second message of a long list refused: the first stands, its propositions proposed on it; the next pass
    sends the rest as the list's next message — every proposition once, each on the message that lists it."""
    s = Scene(tmp_path, *many(150), scan=False)
    s.double = FailingDouble(s.double, 2)
    with caplog.at_level("ERROR"):
        out = s.run()
    assert out["errors"] and any("close@2026-10-10T12:00:00.000Z" in m for m in caplog.messages)
    [(first, _)] = s.double.envoyes.items()
    assert 0 < len(s.proposals()) < 150 and {p["message_id"] for p in s.proposals()} == {first}
    s.run()
    s.run()
    props = s.proposals()
    assert len(props) == 150 and len({p["nonce"] for p in props}) == 150
    msgs = s.double.envoyes
    assert len(msgs) >= 2 and not msgs[list(msgs)[1]]["text"].startswith("<b>4h close")
    for mid, msg in msgs.items():
        assert visible_units(msg["text"]) <= TEXT_UNITS and len(buttons_of(msg)) <= BUTTONS
        assert sorted(b["callback_data"] for b in buttons_of(msg)) == sorted(
            f"o:{p['nonce']}" for p in props if p["message_id"] == mid)
