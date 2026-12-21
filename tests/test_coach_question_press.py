"""THE WEEK'S QUESTION ANSWERED (99-pre-order-review-s5, screen 3, Vincent 2026-12-20: « Oui je valide », with
« Change answer » kept until the next question; technical design 2.6.0, AD-102; Story S5.9): the approval service, the
bot's one reader, handles a `q:` press itself, before its `no_trader` cut, under the presses' lock; it checks who
pressed and where, writes the person's `decisions.json` and edits the message, nothing else. AT-49 the press, AT-50
« since »."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from openinterests.account import request as RQ
from openinterests.coach import decisions as dc
from openinterests.coach import person
from openinterests.coach import question as q
from openinterests.execution.l4 import service as S
from tests.l4_telegram_double import PanneTelegram
from tests.test_coach_question import ASK_T5, BASE, G10, PRESS, T5I, _answered
from tests.test_l4_service import ENV, INCONNU, VINCENT, DoubleAvecLecture
from tests.test_l4_emission import CHAT, JETON

ORANGE_FROM = "✓ Intraday: orange from Mar 2"


def _utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Desk:
    """The approval service on a strict double, the week's questions sent through it (so it may edit them)."""

    def __init__(self, tmp_path, monkeypatch, *, pannes=None, at=PRESS):
        monkeypatch.setenv("OI_NETWORK", "testnet")
        self.clock = {"ms": at}
        self.double = DoubleAvecLecture(jeton=JETON, chat=CHAT, pannes=pannes)
        self.momentum = tmp_path / "momentum"
        self.folder = self.momentum / "testnet" / person.COACH / person.read()["person"]
        config = S.configuration({**ENV, S.REPERTOIRE: str(tmp_path / "approval"), S.MOMENTUM: str(self.momentum)})
        self.service = S.Service(config, transport=self.double, now=lambda: _utc(self.clock["ms"]))
        self.n = 0

    def ask(self, proposals, at=None):
        from openinterests.coach import week
        name, _s, _e = week.week_before(at or PRESS)
        week.write(self.folder, f"week-{name}", {"proposals": proposals})

        def send(body):
            got = self.double.send_message(JETON, body["chat_id"], body["text"], reply_markup=body["reply_markup"],
                                           html=True)
            return q.SENT, None, got["message_id"]
        return q.ask(self.folder, now_ms=at or PRESS, chat=CHAT, base=BASE, force=True, send=send,
                     colour_of=lambda u: "trace" if u.startswith("T5") else "amber",
                     remove=lambda mid: self.double.edit_message_reply_markup(JETON, CHAT, mid))

    def mid(self, unit):
        return q.last_sent(q.asked(self.folder), unit)["message_id"]

    def press(self, unit, a, *, kind="t", from_id=VINCENT, chat=CHAT, message_id=None, at=None):
        if at is not None:
            self.clock["ms"] = at
        self.n += 1
        return self.service.traiter({"update_id": self.n, "callback_query": {
            "id": f"cb-{self.n}", "from": {"id": from_id}, "data": f"q:{kind}:{unit}:{a}",
            "message": {"message_id": message_id or self.mid(unit), "chat": {"id": chat}}}})

    def message(self, unit):
        return self.double.envoyes[self.mid(unit)]

    def night(self, at):
        """The night at `at` APPLIED his answers: the served version holds them (`coach.versions.write`'s
        `current.json`)."""
        folder = self.folder / "catalogue"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "current.json").write_text(json.dumps({"decided": dc.applied(dc.read(self.folder), at)}))

    def tour_at(self, at):
        self.clock["ms"] = at
        return self.service.tour()

    def decisions(self):
        return dc.read(self.folder)["decisions"]


def _buttons(msg):
    return [[b["text"] for b in row] for row in msg["reply_markup"]["inline_keyboard"]]


def test_show_writes_the_decision_and_edits_the_message_with_change_answer_and_open_journal(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    assert _buttons(desk.message("T5@intraday")) == [["Show", "Keep hidden"], ["Open journal"]]
    assert desk.press("T5@intraday", "y")["verdict"] == "answered"
    d = desk.decisions()["T5@intraday"]
    assert (d["state"], d["at_ms"], d["message_id"]) == ("shown", PRESS, desk.mid("T5@intraday"))
    msg = desk.message("T5@intraday")
    assert msg["text"] == _answered(ASK_T5, ORANGE_FROM) and msg["html"] is True
    assert _buttons(msg) == [["Change answer"], ["Open journal"]]
    assert msg["reply_markup"]["inline_keyboard"][1][0]["url"] == f"{BASE}/portfolio/journal/?f=q-t5-intraday"
    #: NOTHING OF THE APPROVALS: no intention, no decision of a card
    for register in (S.DECISIONS, S.INTENTIONS):
        path = tmp_path / "approval" / register
        assert not path.exists() or not path.read_text().strip(), register


def test_keep_is_recorded_a_second_press_writes_nothing(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    desk.press("T5@intraday", "n")
    before = (desk.folder / dc.FILE).read_bytes()
    assert desk.decisions()["T5@intraday"]["state"] == "trace"
    assert desk.press("T5@intraday", "y", at=PRESS + 1000)["verdict"] == "already answered"
    assert (desk.folder / dc.FILE).read_bytes() == before
    assert desk.message("T5@intraday")["text"] == _answered(ASK_T5, "✓ Intraday: still hidden")


@pytest.mark.parametrize("later", [60_000, 2 * 86_400_000])
def test_change_answer_before_and_after_the_cut_off_erases_and_puts_the_question_back(tmp_path, monkeypatch, later):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    desk.press("T5@intraday", "y")
    assert desk.press("T5@intraday", "u", at=PRESS + later)["verdict"] == "changed"
    assert desk.decisions() == {}
    msg = desk.message("T5@intraday")
    assert msg["text"] == ASK_T5 and _buttons(msg) == [["Show", "Keep hidden"], ["Open journal"]]
    desk.press("T5@intraday", "n", at=PRESS + later + 1000)
    assert desk.decisions()["T5@intraday"]["state"] == "trace"


def test_an_old_button_another_user_and_another_chat_write_nothing(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    mid = desk.mid("T5@intraday")
    assert desk.press("T5@intraday", "y", from_id=INCONNU)["verdict"] == "not authorized"
    assert desk.press("T5@intraday", "y", chat=CHAT + 1)["verdict"] == "not in chat"
    assert desk.press("T5@intraday", "y", kind="s")["verdict"] == "no longer asked"
    assert not (desk.folder / dc.FILE).exists()
    #: A QUESTION ASKED AGAIN AFTER AN ANSWER: the old message answers « No longer asked. », its keyboard removed
    desk.press("T5@intraday", "y")
    later = PRESS + 7 * 86_400_000
    desk.ask([dict(T5I, kind="to trace")], at=later)
    assert desk.double.envoyes[mid]["reply_markup"] is None and desk.mid("T5@intraday") != mid
    assert desk.press("T5@intraday", "y", message_id=mid, at=later)["verdict"] == "no longer asked"
    assert desk.decisions()["T5@intraday"]["message_id"] == mid


def test_a_question_press_is_handled_under_no_trader_a_card_s_press_still_cut(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    #: MAINNET'S SETTINGS (deploy/mainnet/units.py): session mode, no trader
    monkeypatch.setenv(RQ.MODE_ENV, RQ.SESSION)
    monkeypatch.setenv(RQ.NO_TRADER_ENV, "1")
    assert RQ.no_trader()
    assert desk.press("T5@intraday", "y")["verdict"] == "answered"
    calls = len(desk.double.appels)
    assert desk.service.traiter({"update_id": 99, "callback_query": {
        "id": "cb-card", "from": {"id": VINCENT}, "data": "a:approve:x",
        "message": {"message_id": 1, "chat": {"id": CHAT}}}}) is None
    assert desk.double.appels[calls:] == ["answer_callback_query"]


def test_an_edit_failing_after_the_write_is_repaired_by_the_next_press(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch, pannes={"edit_message_text": "timeout"})
    desk.ask([T5I])
    got = desk.press("T5@intraday", "y")
    assert got["verdict"] == "answered" and got["edit"].startswith("failed")
    assert desk.decisions()["T5@intraday"]["state"] == "shown" and desk.message("T5@intraday")["text"] == ASK_T5
    assert desk.press("T5@intraday", "y", at=PRESS + 5000)["verdict"] == "already answered"
    assert desk.message("T5@intraday")["text"] == _answered(ASK_T5, ORANGE_FROM)
    assert _buttons(desk.message("T5@intraday")) == [["Change answer"], ["Open journal"]]


def test_a_question_registered_without_its_origin_is_answered_without_open_journal(tmp_path, monkeypatch):
    """Adversarial review of 83c0e558: a line written before S5.9 has no `base`; an edit with a URL Telegram refuses
    would leave the message unanswered while the decision is written."""
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    lines = [dict(x) for x in q.asked(desk.folder)]
    for x in lines:
        x.pop("base", None)
    (desk.folder / q.ASKED).write_text("".join(json.dumps(x) + "\n" for x in lines))
    assert desk.press("T5@intraday", "y")["verdict"] == "answered"
    assert _buttons(desk.message("T5@intraday")) == [["Change answer"]]


def test_an_edit_failing_on_a_second_press_still_says_already_answered(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    desk.press("T5@intraday", "y")
    desk.double._pannes["edit_message_text"] = "bad request"
    got = desk.press("T5@intraday", "y", at=PRESS + 5000)
    assert got["verdict"] == "already answered" and got["edit"].startswith("failed")
    #: THE CALLBACK'S ANSWER FAILING AFTER THE WRITE: said, never « question failed »
    desk.press("T5@intraday", "u", at=PRESS + 6000)
    monkeypatch.setattr(desk.double, "answer_callback_query",
                        lambda *a, **k: (_ for _ in ()).throw(PanneTelegram("query is too old")))
    got = desk.press("T5@intraday", "n", at=PRESS + 7000)
    assert got["verdict"] == "answered" and "reply failed" in got["edit"]
    assert desk.decisions()["T5@intraday"]["state"] == "trace"


def test_the_since_pass_holds_the_presses_lock_to_read_and_mark_never_across_its_edits(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    desk.press("T5@intraday", "y")
    held = []
    real = desk.double.edit_message_text

    def edit(*a, **k):
        #: ANOTHER THREAD (the web's) TAKES THE LOCK DURING THE EDIT: free (the lock is reentrant in this one)
        import threading

        def other():
            got = desk.service._verrou.acquire(blocking=False)
            held.append(got)
            if got:
                desk.service._verrou.release()
        t = threading.Thread(target=other)
        t.start()
        t.join()
        return real(*a, **k)
    monkeypatch.setattr(desk.double, "edit_message_text", edit)
    desk.night(PRESS + 86_400_000)
    desk.clock["ms"] = PRESS + 2 * 86_400_000
    desk.service.tour()
    assert held == [True] and desk.decisions()["T5@intraday"]["since"] is True


def test_an_unreadable_file_or_any_error_never_stops_the_service(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    (desk.folder / dc.FILE).write_text("{")
    assert desk.press("T5@intraday", "y")["verdict"] == "decisions unreadable"
    monkeypatch.setattr(q, "press", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    assert desk.press("T5@intraday", "y")["verdict"] == "question failed"
    #: THE ANSWER « Not recorded. » FAILING TOO, with an error that is no TelegramError: the service goes on
    monkeypatch.setattr(desk.double, "answer_callback_query",
                        lambda *a, **k: (_ for _ in ()).throw(ConnectionResetError("reset")))
    assert desk.press("T5@intraday", "y")["verdict"] == "question failed"


def test_a_question_asked_again_on_a_decided_unit_restores_the_earlier_answer_on_change(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    desk.press("T5@intraday", "y")
    later = PRESS + 40 * 86_400_000
    desk.ask([dict(T5I, kind="to trace")], at=later)
    desk.press("T5@intraday", "n", kind="s", at=later)
    d = desk.decisions()["T5@intraday"]
    assert (d["kind"], d["state"], d["before"]["state"]) == ("to trace", "shown", "shown")
    desk.press("T5@intraday", "u", kind="s", at=later + 1000)
    assert desk.decisions()["T5@intraday"]["kind"] == "trace costs"
    #: « KEEP ORANGE » AFTER AN EARLIER « SHOW » KEEPS THE ROW ORANGE: both « shown »
    assert dc.STATES[("to trace", "n")] == dc.STATES[("trace costs", "y")] == "shown"


def test_since_after_the_cut_off_one_edit_per_decided_message_none_twice_none_after(tmp_path, monkeypatch):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I, G10])
    desk.press("T5@intraday", "y")
    #: G10 ANSWERED AFTER THE CUT-OFF (00:25 on Mar 2): not « since » that night
    night = PRESS + 16 * 3_600_000 + 25 * 60_000
    desk.press("G10@swing", "y", kind="s", at=night)
    n = desk.double.appels.count("edit_message_text")
    #: THE KEYBOARD CLEARED FIRST (review of 83c0e558: the double keeps one a text edit does not name, the API does
    #: not): the pass must name « Change answer » itself
    desk.double.envoyes[desk.mid("T5@intraday")]["reply_markup"] = None
    desk.night(night)
    desk.clock["ms"] = night + 60_000
    desk.service.tour()
    assert desk.double.appels.count("edit_message_text") == n + 1
    assert desk.message("T5@intraday")["text"] == _answered(ASK_T5, "✓ Intraday: orange since Mar 2")
    assert _buttons(desk.message("T5@intraday")) == [["Change answer"], ["Open journal"]]
    assert desk.decisions()["T5@intraday"]["since"] is True and desk.decisions()["G10@swing"]["since"] is False
    desk.service.tour()
    desk.tour_at(night + 60 * 60_000)
    assert desk.double.appels.count("edit_message_text") == n + 1


def test_since_only_once_the_night_applied_the_answer_a_failed_night_keeps_from_and_is_retried(tmp_path,
                                                                                                monkeypatch):
    """ADVERSARIAL REVIEW OF #1792 (c7225082), issue 3: « since » was written at the cut-off's hour, whether the night
    ran or not. Now only once the served version holds his answer; until then « from », looked at again."""
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    desk.press("T5@intraday", "y")
    n = desk.double.appels.count("edit_message_text")
    after = PRESS + 2 * 86_400_000
    #: THE NIGHT FAILED (no version written): nothing edited, nothing marked
    assert desk.tour_at(after) == 0
    assert desk.double.appels.count("edit_message_text") == n and desk.decisions()["T5@intraday"]["since"] is False
    assert desk.message("T5@intraday")["text"] == _answered(ASK_T5, ORANGE_FROM)
    #: A VERSION THAT APPLIED AN EARLIER ANSWER ONLY (another press time): still « from »
    desk.night(PRESS - 86_400_000)
    desk.tour_at(after + 10 * 60_000)
    assert desk.decisions()["T5@intraday"]["since"] is False
    #: THE NEXT NIGHT APPLIED IT: the next pass edits it
    desk.night(after)
    desk.tour_at(after + 20 * 60_000)
    assert desk.decisions()["T5@intraday"]["since"] is True
    assert desk.message("T5@intraday")["text"] == _answered(ASK_T5, "✓ Intraday: orange since Mar 2")


def test_the_since_pass_runs_after_the_presses_read_and_edits_two_messages_at_most(tmp_path, monkeypatch):
    """The « since » edits never delay a press: the pass runs after the presses its read returned, two edits at most
    (each Telegram call up to its timeout); the third waits for the next pass."""
    from tests.test_coach_question import G10
    t2 = dict(T5I, unit="T2@swing")
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I, G10, t2])
    desk.press("T5@intraday", "y")
    desk.press("G10@swing", "y", kind="s")
    desk.press("T2@swing", "y")
    after = PRESS + 2 * 86_400_000
    desk.night(after)
    desk.double.lots.append([{"update_id": 99, "callback_query": {
        "id": "cb-99", "from": {"id": VINCENT}, "data": "q:t:T5@intraday:y",
        "message": {"message_id": desk.mid("T5@intraday"), "chat": {"id": CHAT}}}}])
    calls = len(desk.double.appels)
    assert desk.tour_at(after) == 1
    made = desk.double.appels[calls:]
    #: THE PRESS ANSWERED FIRST (« already answered »), then the pass
    assert made.index("answer_callback_query") < len(made) - 1 - made[::-1].index("edit_message_text")
    assert sum(d["since"] for d in desk.decisions().values()) == 2
    desk.tour_at(after + 10 * 60_000)
    assert all(d["since"] for d in desk.decisions().values())


def test_since_an_edit_refused_or_an_unreadable_file_is_a_log_line_the_loop_goes_on(tmp_path, monkeypatch, caplog):
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I])
    desk.press("T5@intraday", "y")
    desk.double._pannes["edit_message_text"] = "message to edit not found"
    desk.night(PRESS + 86_400_000)
    desk.clock["ms"] = PRESS + 2 * 86_400_000
    assert desk.service.tour() == 0
    assert desk.decisions()["T5@intraday"]["since"] is True
    assert any("since" in r.getMessage() for r in caplog.records)
    desk2 = Desk(tmp_path / "b", monkeypatch)
    desk2.ask([T5I])
    (desk2.folder / dc.FILE).write_text("{")
    desk2.clock["ms"] = PRESS + 2 * 86_400_000
    assert desk2.service.tour() == 0
