"""The replay knows the dashboard address the pilot put in its messages.

Found on the VPS on 2026-09-24: the pilot runs with OI_PAPER_DASHBOARD_URL,
so the messages of its snapshot carry « View position › » links and every
checkpoint hashes them; `paper.py replay` rebuilt the snapshots WITHOUT the
address and reported two mismatches on a journal that was sound. Since
2026-09-25 the pilot journals the address (`display` lines) and the replay
reads it there.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from openinterests.research.machine.l4 import registry
from openinterests.research.paper import derive as dv
from tests.paper_scene import Scene, closes_target
from tests.test_paper_journeys import approve

URL = "http://192.168.1.6:8787"


def _cli():
    chemin = Path(__file__).resolve().parents[1] / "scripts/machine/paper.py"
    spec = importlib.util.spec_from_file_location("paper_cli_url", chemin)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    return cli


def test_a_journal_written_with_a_dashboard_address_replays_with_it(tmp_path, capsys):
    scene = Scene(tmp_path, closes_target())
    scene.pilot._dashboard_url = URL
    scene.run()
    scene.t += 180
    approve(scene)
    scene.at(scene.t + 60)
    assert any(URL in m["text"] for m in scene.double.envoyes.values())
    lignes = list(registry.read(scene.paper / "paper.jsonl")["lines"])
    #: the address is in the journal: the replay needs nobody to supply it
    assert [l["dashboard_url"] for l in lignes if l.get("event") == "display"] == [URL]
    assert dv.replay(lignes, b"")["identical"]
    environ = {"OI_PAPER_DIR": str(scene.paper), "OI_APPROVAL_DIR": str(scene.approval),
               "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1",
               "OI_PAPER_ACCOUNT": "0x0", "OI_PAPER_DASHBOARD_URL": URL}
    assert _cli().main(["replay"], environ=environ) == 0
    assert '"identical": true' in capsys.readouterr().out
    scene.close()


def test_the_telegram_double_admits_a_link_and_only_its_address():
    import pytest
    from tests.l4_telegram_double import AppelNonDeclare, _balisage
    _balisage("send_message", '<b>OK</b> <a href="http://x.y:8787/t-1.html">View</a>', True)
    _balisage("send_message", "<blockquote expandable>x</blockquote>", True)
    for mauvais in ('<a onclick="x">y</a>', '<a href="javascript:x">y</a>',
                    '<b class="x">y</b>', "1 < 2"):
        with pytest.raises(AppelNonDeclare):
            _balisage("send_message", mauvais, True)


def test_a_change_of_dashboard_address_replays_without_a_false_mismatch(tmp_path, capsys):
    """Vincent's objection (2026-09-25): the replay rebuilt EVERY message with
    the address it was given — the current one. A journal whose address
    changed on the way must replay identically, each message with the
    address in force when it was derived."""
    scene = Scene(tmp_path, closes_target())
    scene.pilot._dashboard_url = URL
    scene.run()
    scene.t += 180
    approve(scene)
    scene.at(scene.t + 60)
    scene.pilot._dashboard_url = "http://10.0.0.9:8787"
    for k in range(212, 222):
        scene.at(scene.t + 3600)
    textes = [m["text"] for m in scene.double.envoyes.values()]
    assert any(URL in t for t in textes) and any("10.0.0.9" in t for t in textes)
    lignes = list(registry.read(scene.paper / "paper.jsonl")["lines"])
    assert dv.replay(lignes, b"")["identical"]
    environ = {"OI_PAPER_DIR": str(scene.paper), "OI_APPROVAL_DIR": str(scene.approval),
               "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1",
               "OI_PAPER_ACCOUNT": "0x0", "OI_PAPER_DASHBOARD_URL": "http://10.0.0.9:8787"}
    assert _cli().main(["replay"], environ=environ) == 0
    assert '"identical": true' in capsys.readouterr().out
    scene.close()
