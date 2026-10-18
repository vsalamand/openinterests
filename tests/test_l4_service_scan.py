"""/scan in the approval receiver — Momentum Breakout Swing, mandate §2, §7.

Written before the change. The receiver reads button presses only; /scan
is the one command it answers: the latest dated scan, never a new one, to
the admitted person in the admitted chat only. Anything else stays ignored.
"""
from __future__ import annotations

import json

from openinterests.research.machine.l4 import service as S
from openinterests.research.machine.l4 import telegram_transport as T
from tests.test_l4_service import CHAT, ENV, INCONNU, VINCENT, Scene


def message(n, text, *, from_id=VINCENT, chat=CHAT):
    return {"update_id": 100 + n, "message": {"message_id": 500 + n, "text": text,
                                              "from": {"id": from_id}, "chat": {"id": chat}}}


def passes_in(tmp_path, *entries):
    """The engine's pass records (`recommendations/closes.jsonl`), as it writes them."""
    folder = tmp_path / "momentum" / "recommendations"
    folder.mkdir(parents=True)
    (folder / "closes.jsonl").write_text("".join(json.dumps(e) + "\n" for e in entries))
    return {**ENV, S.MOMENTUM: str(tmp_path / "momentum")}


def entry(close_ms, *, issued=0, strategies=("pullback",), status="done"):
    return {"close_ms": close_ms, "close": "", "status": status, "issued": issued,
            "strategies": [{"id": x} for x in strategies]}


def sent(scene):
    return [m["text"] for m in scene.double.envoyes.values()]


def test_the_receiver_now_asks_for_messages_too():
    assert T.ADMISES == ("callback_query", "message")


def test_scan_answers_the_engine_s_last_pass_that_judged_a_strategy(tmp_path):
    """Timeframe mandate §5, lot 6: Momentum's detection and its scans retired, /scan answers the engine's last pass
    that judged a strategy in service — an hour that judged none, or a Scan now, is not it."""
    scene = Scene(tmp_path)
    env = passes_in(tmp_path, entry(1_790_899_200_000, issued=1),           # 2026-10-02 00:00 UTC
                    entry(1_790_913_600_000, issued=2),                      # 04:00 UTC, 06:00 Paris
                    entry(1_790_917_200_000, strategies=()),                 # 05:00: nothing due
                    entry(1_790_917_200_000, issued=3, status="manual"))     # a Scan now
    service = scene.demarrer(env)
    assert service.traiter(message(1, "/scan"))["verdict"] == "scan"
    [text] = sent(scene)
    #: the scene's clock is another day than the pass's: its day is said
    assert text == "Latest scan: Close · Fri 06:00 Paris · 2 recommendations. Details on the dashboard."


def test_scan_before_any_scan_says_so(tmp_path):
    scene = Scene(tmp_path)
    service = scene.demarrer({**ENV, S.MOMENTUM: str(tmp_path / "absent")})
    service.traiter(message(1, "/scan@OpenInterestsBot"))
    assert sent(scene)[0] == "No scan yet."


def test_scan_from_anyone_else_or_elsewhere_is_ignored(tmp_path):
    scene = Scene(tmp_path)
    service = scene.demarrer(passes_in(tmp_path, entry(1)))
    assert service.traiter(message(1, "/scan", from_id=INCONNU)) is None
    assert service.traiter(message(2, "/scan", chat=CHAT + 1)) is None
    assert sent(scene) == []


def test_other_messages_are_ignored(tmp_path):
    scene = Scene(tmp_path)
    service = scene.demarrer(passes_in(tmp_path, entry(1)))
    for text in ("hello", "/start", "scan", ""):
        assert service.traiter(message(1, text)) is None
    assert service.traiter({"update_id": 9, "message": {"from": {"id": VINCENT}}}) is None
    assert sent(scene) == []


def test_the_answer_counts_the_pass_s_recommendations_in_the_lists_words():
    from openinterests.research.momentum_breakout import telegram as tg
    assert tg.pass_reply(entry(1_790_913_600_000)) == "Latest scan: Close · 06:00 Paris · no recommendation. Details on the dashboard."
    assert tg.pass_reply(entry(1_790_913_600_000, issued=1)).endswith("· 1 recommendation. Details on the dashboard.")


def test_a_pass_of_another_day_says_its_day():
    """Checkpoint C (Vincent, 2026-10-18): never an hour that reads as today's when the pass is older."""
    from openinterests.research.momentum_breakout import telegram as tg
    pass_ms = 1_790_913_600_000                                             # Fri 2 Oct, 06:00 Paris
    assert tg.pass_reply(entry(pass_ms), pass_ms + 3_600_000).startswith("Latest scan: Close · 06:00 Paris")
    assert tg.pass_reply(entry(pass_ms, issued=2), pass_ms + 24 * 3_600_000) == (
        "Latest scan: Close · Fri 06:00 Paris · 2 recommendations. Details on the dashboard.")
