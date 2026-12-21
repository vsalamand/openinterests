"""THE DISK WATCH'S TWO TELEGRAM TEXTS, PINNED (incident of 2026-12-21; the full proof of 8c72a9d9, run 50852520527:
`scripts/machine/disk_watch.py::send_telegram` a message surface without a validated reference).

Each text, as `disk_watch.main` sends it (crossing 80 %, then back under 75 %), is written once under
tests/fixtures/disk/telegram/ and pinned by its sha256 in VALIDATED.json: a visible change fails here until Vincent
validates it. No emoji (Vincent, 2026-12-16: « c'est nul dans l'UI »).

    OI_UX_GOLDENS=write pytest tests/test_disk_texts.py      # re-write the texts, then his validation
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "disk" / "telegram"
STATES = ("high", "back")


@pytest.fixture
def sent(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("disk_watch", ROOT / "scripts" / "machine" / "disk_watch.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m.socket, "gethostname", lambda: "vps-mainnet")
    env = {"OI_TG_TOKEN_AGENT": "jeton", "OI_TG_CHAT_AGENT": "1", "OI_ALERT_STATE": str(tmp_path / "alerts")}
    texts = []
    for pct in (81, 74):
        assert m.main([], env, used=lambda: pct, held=lambda: None, send=lambda e, t: texts.append(t)) == 0
    return dict(zip(STATES, (t + "\n" for t in texts)))


@pytest.mark.parametrize("state", STATES)
def test_each_text_reads_exactly_as_the_reference(state, sent):
    path = GOLDEN / f"{state}.html"
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.write_text(sent[state], encoding="utf-8")
    assert sent[state] == path.read_text(encoding="utf-8"), f"the text « {state} » changed: Vincent's decision"


def test_the_texts_carry_no_emoji_and_say_the_share_as_written():
    assert (GOLDEN / "high.html").read_text() == ("<b>Disk 81% used</b> on vps-mainnet. "
                                                  "Said again when back under 75%.\n")
    assert (GOLDEN / "back.html").read_text() == "<b>Disk back to 74% used</b> on vps-mainnet.\n"


def test_no_text_changes_without_vincent_s_validation():
    manifest = json.loads((GOLDEN / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(GOLDEN.glob("*.html"))}
    assert manifest.get("validated"), "the disk's texts wait for Vincent's words (scripts/name_validation.py)"
    assert got == manifest["states"], "a visible text changed without Vincent's validation"
