"""THE WEEK'S QUESTION SENT (99-pre-order-review-s5, screen 3 « Screen 3 redrawn on Telegram », Vincent 2026-12-20:
« Oui je valide », with « Open journal » and « Change answer » until the next question; technical design 2.6.0,
AD-107 to AD-109; Story S5.8): the captures' messages exact, every line of every (fact, horizon, kind, colour) within
36 characters and without a direction word, the keyboard, the callback data; spotting's Monday send, its register,
its resend rules, `--ask-now`; the Trade journal's « Open journal » filter."""
from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal as D

import pytest

from openinterests.coach import decisions as dc
from openinterests.coach import question as q
from openinterests.preorder import catalogue as cm
from openinterests.spotting import texts as tx

DAY = 86_400_000


def _ms(*a) -> int:
    return int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp() * 1000)


#: THE CAPTURES' MONDAY (`99-pre-order-review-s5/scripts/make_session_tg.py`): 1 March 2027, since Dec 18
MONDAY = _ms(2027, 3, 1, 8, 4, 30)
PRESS = _ms(2027, 3, 1, 8, 4, 50)
SINCE = _ms(2026, 12, 18, 15)
#: `--ask-now` OUTSIDE THE HOURLY RUN'S WINDOW (:03:30 to :15): the next day at 08:19:30
ASK_NOW = MONDAY + DAY + 15 * 60_000
BASE = "https://app.openinterests.trade"
T5I = {"kind": "trace costs", "unit": "T5@intraday", "kept": "-0.35", "n1": 103, "n0": 17, "w1": 40, "w0": 9,
       "diff": "-0.70", "since_ms": SINCE}
G10 = {"kind": "to trace", "unit": "G10@swing", "kept": "0.18", "n1": 34, "n0": 31, "w1": 18, "w0": 13,
       "diff": "0.35", "since_ms": SINCE}

#: THE CAPTURES' TEXTS, as `make_session_tg.text` draws them (shots/session-tg-*)
ASK_T5 = ("<b>Review · Target past today&#x27;s range</b>\n\nNeeds more than a usual day has left\n"
          "0.35R worse per order with it\nWon 40/103 with it, 9/17 without\nYour intraday orders since Dec 18\n"
          "Seen 0.70R, reduced for sample size\n\n<b>Show in orange on intraday orders?</b>")
ASK_G10 = ("<b>Review · BTC against you</b>\n\nStrong daily BTC trend against you\n0.18R better per order with it\n"
           "Won 18/34 with it, 13/31 without\nYour swing orders since Dec 18\nSeen 0.35R, reduced for sample size\n\n"
           "<b>Hide on swing orders?</b>")


def _answered(ask: str, line: str) -> str:
    return ask.rsplit("\n", 1)[0] + f"\n{line}\nMay ask again after 30 more orders"


def test_the_captures_messages_are_drawn_exactly():
    assert q.text(T5I, "trace") == ASK_T5 and q.text(G10, "amber") == ASK_G10
    assert q.text(T5I, "trace", answer="y", at_ms=PRESS) == _answered(ASK_T5, "✓ Intraday: orange from Mar 2")
    assert q.text(T5I, "trace", answer="n", at_ms=PRESS) == _answered(ASK_T5, "✓ Intraday: still hidden")
    assert q.text(G10, "amber", answer="y", at_ms=PRESS) == _answered(ASK_G10, "✓ Swing: hidden from Mar 2")
    assert q.text(G10, "amber", answer="n", at_ms=PRESS) == _answered(ASK_G10, "✓ Swing: still orange")
    assert q.text(T5I, "trace", answer="y", at_ms=PRESS, applied=True) == _answered(
        ASK_T5, "✓ Intraday: orange since Mar 2")
    assert q.buttons(T5I, "trace") == ("Show", "Keep hidden") and q.buttons(G10, "amber") == ("Hide", "Keep orange")
    assert q.buttons(G10, "red") == ("Hide", "Keep red")


def test_the_keyboard_asked_answered_and_open_journal_in_every_state():
    """The two validated additions: « Open journal » under the answers in every state; « Change answer », no date."""
    url = f"{BASE}/portfolio/journal/?f=q-t5-intraday"
    assert q.keyboard(T5I, "trace", answered=False, base=BASE) == {"inline_keyboard": [
        [{"text": "Show", "callback_data": "q:t:T5@intraday:y"}, {"text": "Keep hidden", "callback_data": "q:t:T5@intraday:n"}],
        [{"text": "Open journal", "url": url}]]}
    assert q.keyboard(T5I, "trace", answered=True, base=BASE + "/") == {"inline_keyboard": [
        [{"text": "Change answer", "callback_data": "q:t:T5@intraday:u"}], [{"text": "Open journal", "url": url}]]}
    assert q.parse("q:s:G10@swing:n") == ("to trace", "G10@swing", "n")
    for bad in ("q:x:G10@swing:n", "q:s:G10@swing:z", "q:s:G10:n", "c:1", None, "q:s:" + "A" * 70 + "@swing:y"):
        assert q.parse(bad) is None


def _proposal(fid, h, kind):
    """THE WIDEST FIGURES (a limit: four-digit counts, a thousand orders in a group, pass 36 characters)."""
    return {"kind": kind, "unit": f"{fid}@{h}", "kept": "-12.34" if kind == "trace costs" else "12.34", "n1": 999,
            "n0": 999, "w1": 999, "w0": 999, "diff": "-12.34", "since_ms": _ms(2026, 12, 18)}


def test_every_fact_horizon_kind_and_colour_fits_36_characters_with_no_direction_word():
    rows = {(r["id"], h): r for r in cm.load(cm.PACKAGED).doc["rows"] for h in r["horizons"]}
    assert set(q.TABLE) <= set(rows) and ("T5", "intraday") in q.TABLE and ("G10", "swing") in q.TABLE
    for (fid, h) in q.TABLE:
        title = q.title(fid, h)
        assert "{" not in title, (fid, h)
        #: THE TITLE IS EXEMPT ONLY WHEN IT IS THE REVIEW'S OWN LABEL, the same for both sides
        if tx.direction_words(title):
            assert rows[(fid, h)]["left"] == {"long": title, "short": title}, (fid, h)
        #: A LABEL OF ONE SIDE (« Shorts piling in ») NEVER TITLES A QUESTION COUNTING BOTH SIDES
        assert title == rows[(fid, h)]["left"]["short"] or (fid, h) in q.TITLES, (fid, h)
        for kind in ("trace costs", "to trace"):
            for colour in ("trace", "amber", "red"):
                p = _proposal(fid, h, kind)
                assert len(q.data(p, "u").encode()) <= 64
                for answer in (None, "y", "n"):
                    plain = q.plain(q.text(p, colour, answer=answer, at_ms=PRESS))
                    for i, line in enumerate(plain.split("\n")):
                        #: THE BOLD TITLE IS NO LINE THE BOUND COUNTS (2026-12-21: the capture's own holds 37)
                        assert i == 0 or len(line) <= q.MAX_LINE, (fid, h, line)
                        assert "—" not in line and "≈" not in line
                    for line in plain.split("\n")[1:]:
                        assert not tx.direction_words(line), (fid, h, line)
                for b in q.buttons(p, colour):
                    assert len(b) <= 16


def test_a_proposal_without_its_line_or_a_figure_is_never_asked():
    assert q.askable(T5I) and not q.askable(dict(T5I, unit="NOTHING@swing"))
    assert not q.askable(dict(T5I, w1=None)) and not q.askable(dict(T5I, kind="other"))


# -- the send ----------------------------------------------------------------------------------------------------------

class Bot:
    def __init__(self, fates=()):
        self.sent, self.removed, self.fates = [], [], list(fates)

    def send(self, body):
        self.sent.append(body)
        if self.fates:
            return self.fates.pop(0)
        return q.SENT, None, 100 + len(self.sent)

    def remove(self, message_id):
        self.removed.append(message_id)


def _week(person_dir, now_ms, proposals):
    from openinterests.coach import week
    name, _s, _e = week.week_before(now_ms)
    week.write(person_dir, f"week-{name}", {"proposals": proposals})


def _ask(person_dir, bot, now_ms, **k):
    return q.ask(person_dir, now_ms=now_ms, chat=4242, base=BASE, colour_of=lambda u: "trace" if "T5" in u else "amber",
                 send=bot.send, remove=bot.remove, **k)


def test_monday_08_04_30_sends_each_proposal_once_with_its_keyboard_and_writes_the_register(tmp_path):
    _week(tmp_path, MONDAY, [T5I, G10, dict(T5I, unit="NOTHING@swing")])
    bot = Bot()
    for early in (MONDAY - 1000, MONDAY - H_, MONDAY + DAY):
        assert _ask(tmp_path, bot, early) == {"asked": "not monday 08:04:30"}
    assert _ask(tmp_path, bot, MONDAY) == {"asked": 2, "sent": 2, "dropped": [], "refused": []}
    assert [b["text"] for b in bot.sent] == [ASK_T5, ASK_G10]
    assert bot.sent[0]["chat_id"] == 4242 and bot.sent[0]["parse_mode"] == "HTML"
    assert bot.sent[0]["reply_markup"] == q.keyboard(T5I, "trace", answered=False, base=BASE)
    lines = q.asked(tmp_path)
    assert [(x["unit"], x["fate"], x.get("message_id")) for x in lines] == [
        ("T5@intraday", "sending", None), ("T5@intraday", "sent", 101), ("G10@swing", "sending", None),
        ("G10@swing", "sent", 102)]
    assert lines[1]["proposal"] == T5I and lines[1]["colour"] == "trace" and lines[1]["week"] == "2027-W09"
    #: A SECOND RUN THE SAME MONDAY: nothing
    assert _ask(tmp_path, bot, MONDAY + 3_600_000)["asked"] == 0 and len(bot.sent) == 2
    assert q.asked_units(tmp_path) == ["G10@swing", "T5@intraday"]


H_ = 3_600_000


def test_an_unanswered_question_is_never_sent_again_an_answered_one_is_with_its_old_keyboard_removed(tmp_path):
    _week(tmp_path, MONDAY, [T5I, G10])
    bot = Bot()
    _ask(tmp_path, bot, MONDAY)
    #: HE ANSWERED T5 ONLY; the night proposes both again the next week
    dc.write(tmp_path, dc.answer(dc.read(tmp_path), "T5@intraday", kind="trace costs", answer="y", at_ms=PRESS,
                                 message_id=101))
    later = MONDAY + 7 * DAY
    _week(tmp_path, later, [dict(T5I, kind="to trace"), G10])
    #: THE NEW QUESTION REFUSED: the old one keeps « Change answer » (review of d78c39e0), due the next Monday
    refused = Bot([(q.REFUSED, "telegram 403", None)])
    assert _ask(tmp_path, refused, later)["refused"] == ["T5@intraday"] and refused.removed == []
    later += 7 * DAY
    _week(tmp_path, later, [dict(T5I, kind="to trace"), G10])
    assert _ask(tmp_path, bot, later)["sent"] == 1
    assert bot.removed == [101] and bot.sent[-1]["text"].endswith("<b>Hide on intraday orders?</b>")


def test_a_unit_answered_since_monday_00_00_is_not_asked_again_that_morning(tmp_path):
    """Adversarial review of d78c39e0: the night proposed it at 00:20, he answered at 07:30 on the old message."""
    first = MONDAY - 7 * DAY
    _week(tmp_path, first, [T5I])
    bot = Bot()
    _ask(tmp_path, bot, first)
    dc.write(tmp_path, dc.answer(dc.read(tmp_path), "T5@intraday", kind="trace costs", answer="y",
                                 at_ms=MONDAY - 3_600_000, message_id=101))
    _week(tmp_path, MONDAY, [dict(T5I, kind="to trace")])
    assert _ask(tmp_path, bot, MONDAY)["asked"] == 0 and bot.removed == []


def test_a_question_dropped_or_refused_is_due_again_the_next_monday(tmp_path):
    _week(tmp_path, MONDAY, [T5I, G10])
    bot = Bot([(q.DROPPED, "uncertain: timeout", None), (q.REFUSED, "telegram 400", None)])
    assert _ask(tmp_path, bot, MONDAY) == {"asked": 2, "sent": 0, "dropped": ["T5@intraday"],
                                           "refused": ["G10@swing"]}
    assert _ask(tmp_path, bot, MONDAY + H_)["asked"] == 0
    later = MONDAY + 7 * DAY
    _week(tmp_path, later, [T5I, G10])
    assert _ask(tmp_path, bot, later)["sent"] == 2 and bot.removed == []


def test_an_unreadable_decisions_file_or_no_week_file_asks_nothing(tmp_path):
    bot = Bot()
    assert _ask(tmp_path, bot, MONDAY)["asked"] == 0
    _week(tmp_path, MONDAY, [T5I])
    (tmp_path / dc.FILE).write_text("{")
    assert _ask(tmp_path, bot, MONDAY)["asked"].startswith("decisions unreadable") and bot.sent == []


def test_spotting_s_run_asks_after_its_alerts_and_its_review_until_12_past_and_a_failure_never_fails_it(tmp_path):
    """Adversarial review of d78c39e0: the close's events, state and alerts first; adversarial review of #1792
    (c7225082), issue 4: the typical orders' review before the questions, which never eat its window; none sent at or
    after :12."""
    from tests.test_spotting_run import CLOSE, MIN, _inputs
    from openinterests.spotting import run as sr
    said = []
    x, tg, _c = _inputs(tmp_path, at=CLOSE + 5 * MIN, say=said.append, review=lambda events: [])
    seen = {}

    def question(until_ms):
        seen.update(alerts=len(tg.calls), until=until_ms)
        return {"asked": 1, "sent": 1, "dropped": [], "refused": []}
    x.question = question
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["question"]["sent"] == 1 and line["sent"] == seen["alerts"] == 1
    assert seen["until"] == CLOSE + 12 * MIN
    assert said[-3:] == ["sends", "review of 1 events", "the week's questions"]
    x, _tg, _c = _inputs(tmp_path, at=CLOSE + 65 * MIN)
    x.question = lambda until_ms: (_ for _ in ()).throw(KeyError("proposals"))
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert "question" not in line and any(n.startswith("question failed: KeyError") for n in line["notes"])


def test_a_review_that_ends_past_12_leaves_the_questions_to_the_next_hour(tmp_path):
    from tests.test_spotting_run import CLOSE, MIN, _inputs
    from openinterests.spotting import run as sr
    x, _tg, clock = _inputs(tmp_path, at=CLOSE + 5 * MIN)
    asked = []

    def review(events):
        clock["now"] = CLOSE + 12 * MIN
        return []
    x.review = review
    x.question = lambda until_ms: asked.append(until_ms)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert asked == [] and "question" not in line
    assert "the week's questions left for the next hour" in line["notes"]


def test_ask_now_is_refused_inside_the_hourly_run_s_window_and_stops_before_the_next(tmp_path, capsys):
    """Adversarial review of #1792 (c7225082), issue 4: `--ask-now` holding the run's lock at :04:30 made the hourly run
    stop at once (« another run in progress »), its alerts skipped. Refused from :03:30 to :15; outside, its questions
    stop a minute before the next run."""
    from openinterests.coach import person
    from openinterests.spotting import send as sd
    folder = tmp_path / "testnet" / "coach" / person.read()["person"]
    _week(folder, MONDAY, [T5I, G10])
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "testnet", sd.OPERATOR_ENV: "0x" + "ab" * 20,
           sd.TOKEN_ENV: "123:abc", sd.CHAT_ENV: "4242"}
    hour = (MONDAY + DAY) // H_ * H_
    script, tg = _script(), Telegram()
    for at in (hour + 3 * 60_000 + 30_000, hour + 4 * 60_000 + 30_000, hour + 14 * 60_000 + 59_000):
        assert script.main(env, ["--ask-now"], clock=lambda: at / 1000, call=tg) == 2 and tg.calls == []
    assert "the hourly spotting run's window" in capsys.readouterr().err
    #: AT :03:29.2, ONE QUESTION A SECOND: the first leaves, the second would leave at :03:30.2, left
    clock = {"ms": hour + 3 * 60_000 + 29_200}

    def sleep(s):
        clock["ms"] += int(s * 1000)
    assert script.main(env, ["--ask-now"], clock=lambda: clock["ms"] / 1000, sleep=sleep, call=tg) == 0
    assert len(tg.calls) == 1 and '"left": 1' in capsys.readouterr().out


def test_the_questions_stop_at_their_deadline_one_a_second(tmp_path):
    _week(tmp_path, MONDAY, [T5I, G10])
    bot, clock, slept = Bot(), {"ms": MONDAY}, []

    def sleep(s):
        slept.append(s)
        clock["ms"] += int(s * 1000)
    got = _ask(tmp_path, bot, MONDAY, until_ms=MONDAY + 500, clock=lambda: clock["ms"], sleep=sleep)
    assert got == {"asked": 1, "sent": 1, "dropped": [], "refused": [], "left": 1} and slept == [q.PAUSE_S]
    got = _ask(tmp_path, bot, MONDAY + H_, until_ms=MONDAY + 2 * H_, clock=lambda: clock["ms"], sleep=sleep)
    assert got["sent"] == 1 and [b["text"] for b in bot.sent] == [ASK_T5, ASK_G10]
    _week(tmp_path / "b", MONDAY, [T5I, G10])
    _ask(tmp_path / "b", Bot(), MONDAY, sleep=sleep)
    assert slept == [q.PAUSE_S] * 2


def _script():
    from tests.test_spotting_run import _script as script
    return script()


class Telegram:
    def __init__(self):
        self.calls = []

    def __call__(self, token, payload, *, timeout=None, method="sendMessage"):
        self.calls.append((method, payload))
        return {"message_id": 7} if method == "sendMessage" else True


def test_ask_now_sends_the_week_s_questions_on_testnet_and_testnet_s_hourly_run_asks_nothing(tmp_path, capsys):
    from openinterests.coach import person
    from openinterests.spotting import send as sd
    name = person.read()["person"]
    folder = tmp_path / "testnet" / "coach" / name
    _week(folder, MONDAY, [T5I])
    op = "0x" + "ab" * 20
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "testnet", sd.OPERATOR_ENV: op}
    script, tg = _script(), Telegram()
    assert script.main(env, ["--ask-now"], clock=lambda: MONDAY / 1000, call=tg) == 2 and tg.calls == []
    env.update({sd.TOKEN_ENV: "123:abc", sd.CHAT_ENV: "4242"})
    #: UNDER THE RUN'S LOCK: refused while a run holds it
    from openinterests.spotting import store
    with store.run_lock(tmp_path) as mine:
        assert mine and script.main(env, ["--ask-now"], clock=lambda: ASK_NOW / 1000, call=tg) == 2
    assert tg.calls == []
    assert script.main(env, ["--ask-now"], clock=lambda: ASK_NOW / 1000, call=tg) == 0
    assert [(m, p["text"]) for m, p in tg.calls] == [("sendMessage", ASK_T5)]
    assert '"sent": 1' in capsys.readouterr().out
    #: TESTNET'S HOURLY RUN: no question (it sends nothing)
    x, _ = script._inputs(tmp_path, env, "testnet", clock=lambda: MONDAY / 1000, sleep=lambda s: None, call=tg)
    assert x.question is None
    x, _ = script._inputs(tmp_path, env, "mainnet", clock=lambda: MONDAY / 1000, sleep=lambda s: None, call=tg)
    assert x.question is not None


def test_markup_removes_a_keyboard_by_edit_message_reply_markup():
    from openinterests.spotting import send as sd
    tg = Telegram()
    sd.markup("123:abc", 4242, 101, None, call=tg)
    #: AN EMPTY KEYBOARD, NEVER THE FIELD LEFT OUT (adversarial review of #1792 c7225082): the Bot API documents
    #: `reply_markup` as optional without saying its absence removes one, and `TransportTelegram` found it changes nothing
    assert tg.calls == [("editMessageReplyMarkup", {"chat_id": 4242, "message_id": 101,
                                                    "reply_markup": {"inline_keyboard": []}})]


# -- the journal -------------------------------------------------------------------------------------------------------

def _trade(k, fired, *, r="1.2", net="10", ran=("T5", "G10"), h="intraday"):
    return {"k": k, "coin": "BTC", "side": "long", "closed_ms": _ms(2027, 2, 1) + int(k), "net": net, "stop": "x",
            "r": r, "review": "reviewed",
            "reviews": [{"horizon": h, "fired": list(fired), "ran": [f for f in ran if f not in fired]}]}


def test_open_journal_filters_the_account_s_trades_with_it_as_the_counts_take_them():
    from openinterests.app import your_trades as yt
    rec = {"trades": [_trade("1", ["T5"]), _trade("2", []), _trade("3", ["T5"], net="-4"),
                      _trade("4", ["T5"], h="swing"), _trade("5", ["D4", "D1"], ran=("D4", "D1"))]}
    got = yt.filters(rec, now_ms=_ms(2027, 3, 1), asked=["T5@intraday", "D4@intraday"])
    assert got["q-t5-intraday"]["name"] == "Target past today's range" and len(got["q-t5-intraday"]["hrefs"]) == 2
    from openinterests.app.portfolio_page import trade_href
    held = [t for t in yt.trades(rec) if trade_href(t) in got["q-t5-intraday"]["hrefs"]]
    assert yt.stats(held) == (2, 1, sum(D(str(t["net"])) for t in rec["trades"] if t["k"] in {x["k"] for x in held}))
    #: D4 UNDER D1 IN THE SAME REVIEW (AD-106): in neither group, as the counts
    assert got["q-d4-intraday"]["hrefs"] == [] and got["q-d4-intraday"]["name"] == "Into the other side's flow"
    assert "q-t5-intraday" not in yt.filters(rec, now_ms=_ms(2027, 3, 1))
