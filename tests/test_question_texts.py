"""THE WEEK'S QUESTION AS THE APPROVAL SERVICE EDITS IT, PINNED (framing 99-pre-order-review-s5, screen 3 on Telegram,
validated by Vincent on 2026-12-20: « Oui je valide »; captures `shots/session-tg-400-{answered,two-answered,applied}`).

The service edits a question at his press (`execution/l4/service.py::_question`) and when the night applied his answer
(`::_since`). Each edit, driven through `Service.traiter` and `Service.tour` on the strict double, is written once under
tests/fixtures/question/telegram/ (its text, then its keyboard's labels) and pinned by its sha256 in VALIDATED.json: a
visible change fails here until Vincent validates it.

    OI_UX_GOLDENS=write pytest tests/test_question_texts.py      # re-write the texts, then his validation
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "question" / "telegram"


def _shown(msg: dict) -> str:
    rows = (msg.get("reply_markup") or {}).get("inline_keyboard") or []
    return msg["text"] + "\n\n" + "\n".join(" ".join(f"[{b['text']}]" for b in row) for row in rows) + "\n"


@pytest.fixture
def edits(tmp_path, monkeypatch):
    from tests.test_coach_question import G10, PRESS, T5I
    from tests.test_coach_question_press import Desk
    desk = Desk(tmp_path, monkeypatch)
    desk.ask([T5I, G10])
    out = {}
    desk.press("T5@intraday", "y")
    out["answered"] = _shown(desk.message("T5@intraday"))
    desk.press("G10@swing", "y", kind="s")
    out["two-answered"] = _shown(desk.message("G10@swing"))
    after = PRESS + 2 * 86_400_000
    desk.night(after)
    desk.tour_at(after)
    out["applied"] = _shown(desk.message("T5@intraday"))
    desk.press("T5@intraday", "u", at=after + 1000)
    out["change-answer"] = _shown(desk.message("T5@intraday"))
    return out


STATES = ("answered", "two-answered", "applied", "change-answer")


@pytest.mark.parametrize("state", STATES)
def test_each_edit_reads_exactly_as_the_reference(state, edits):
    path = GOLDEN / f"{state}.html"
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.write_text(edits[state], encoding="utf-8")
    assert edits[state] == path.read_text(encoding="utf-8"), f"the edit « {state} » changed: Vincent's decision"


def test_no_edit_changes_without_vincent_s_validation():
    manifest = json.loads((GOLDEN / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(GOLDEN.glob("*.html"))}
    assert got == manifest["states"], "a visible text changed without Vincent's validation"
