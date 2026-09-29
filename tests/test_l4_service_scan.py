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


def scans_in(tmp_path, *records):
    folder = tmp_path / "momentum" / "scans"
    folder.mkdir(parents=True)
    for r in records:
        (folder / f"scan-{r['scan_id']}.json").write_text(json.dumps(r))
    return {**ENV, S.MOMENTUM: str(tmp_path / "momentum")}


def record(scan_id, label, t, candidates=0):
    return {"scan_id": scan_id, "label": label, "decision_ms": t,
            "candidates": [{"coin": f"C{i}"} for i in range(candidates)], "plans_issued": 0}


def sent(scene):
    return [m["text"] for m in scene.double.envoyes.values()]


def test_the_receiver_now_asks_for_messages_too():
    assert T.ADMISES == ("callback_query", "message")


def test_scan_answers_the_latest_dated_scan(tmp_path):
    scene = Scene(tmp_path)
    env = scans_in(tmp_path,
                   record("asia-2026-10-02", "Asia open · Fri 2 Oct, 09:00 Tokyo (02:00 Paris)",
                          1_790_899_231_000),
                   record("london-2026-10-02", "London open · Fri 2 Oct, 08:00 London (09:00 Paris)",
                          1_790_924_400_000))
    service = scene.demarrer(env)
    assert service.traiter(message(1, "/scan"))["verdict"] == "scan"
    [text] = sent(scene)
    assert "London open · Fri 2 Oct, 08:00 London (09:00 Paris)" in text
    assert "no candidate" in text and "Details on the dashboard." in text


def test_scan_before_any_scan_says_so(tmp_path):
    scene = Scene(tmp_path)
    service = scene.demarrer({**ENV, S.MOMENTUM: str(tmp_path / "absent")})
    service.traiter(message(1, "/scan@OpenInterestsBot"))
    assert "No scan yet" in sent(scene)[0]


def test_scan_from_anyone_else_or_elsewhere_is_ignored(tmp_path):
    scene = Scene(tmp_path)
    service = scene.demarrer(scans_in(tmp_path, record("us-2026-10-01", "US open", 1)))
    assert service.traiter(message(1, "/scan", from_id=INCONNU)) is None
    assert service.traiter(message(2, "/scan", chat=CHAT + 1)) is None
    assert sent(scene) == []


def test_other_messages_are_ignored(tmp_path):
    scene = Scene(tmp_path)
    service = scene.demarrer(scans_in(tmp_path, record("us-2026-10-01", "US open", 1)))
    for text in ("hello", "/start", "scan", ""):
        assert service.traiter(message(1, text)) is None
    assert service.traiter({"update_id": 9, "message": {"from": {"id": VINCENT}}}) is None
    assert sent(scene) == []
