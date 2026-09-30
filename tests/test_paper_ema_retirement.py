"""THE EMA DRIVER IS RETIRED (Vincent, 2026-09-30).

The pilot keeps running every minute — it renders the dashboard and the
Momentum Journal — but it proposes no EMA card any more. Its pending card is
invalidated at once: the card loses its buttons, its L4 intention is closed
by `invalidée`, and an old button can no longer approve it. Nothing already
written in the journal is rewritten.
"""
from __future__ import annotations

from openinterests.research.machine.l4 import registry
from openinterests.research.paper import derive as dv
from openinterests.research.paper.model import driver_path
from tests.paper_scene import Scene, closes_exit_rule, closes_flip, tick_of


def _retire(scene):
    scene.pilot._retire_ema = True


def _journal(scene):
    return registry.read(scene.paper / "paper.jsonl")["lines"]


def test_a_pending_card_is_invalidated_and_its_button_refused(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    assert scene.sig(1)["proposal"] == "proposed"
    avant = [dict(l) for l in _journal(scene)]
    _retire(scene)
    scene.at(scene.t + 60)
    sig = scene.sig(1)
    assert (sig["decision"], sig["invalid_reason"]) == (
        "invalidated", dv.EMA_RETIRED_REASON)
    # the history is untouched: the retirement only appends
    assert list(_journal(scene))[:len(avant)] == avant
    assert [l["event"] for l in _journal(scene)].count("driver_retired") == 1
    # the L4 intention is closed at once, not at the end of its window
    evenements = [l["event"] for l in scene.lines("intentions.jsonl")]
    assert evenements == ["proposée", "invalidée"]
    assert scene.t < sig["expires"]
    # the card is replaced by its state (Telegram drops the buttons of an
    # edited text), and a notice says why
    assert "invalidated" in scene.double.envoyes[sig["message_id"]]["text"]
    assert "EMA strategy was retired" in scene.sent("invalidated:1")[0]["text"]
    # an old button can no longer approve it
    verdict = scene.press(1, "a")["verdict"]
    assert verdict == "refusé", verdict
    assert not scene.lines("decisions.jsonl")
    scene.close()


def test_no_ema_card_after_the_retirement_and_the_site_still_rendered(tmp_path):
    scene = Scene(tmp_path, closes_flip())
    rendus = []
    scene.pilot._render = lambda snap, d: rendus.append(snap)
    _retire(scene)
    scene.run()
    scene.at(tick_of(211) + 70)
    scene.at(tick_of(212) + 70)
    assert scene.snap["signals"] == []
    assert not scene.lines("intentions.jsonl")
    assert len(rendus) == 3
    assert (scene.paper / "site" / "snapshot.json").exists()
    assert [l["event"] for l in _journal(scene)].count("driver_retired") == 1
    assert [t["status"] for t in scene.snap["ticks"]][-2:] == ["retired", "retired"]
    scene.close()


def test_the_replay_derives_the_same_retirement(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    _retire(scene)
    scene.at(scene.t + 60)
    scene.at(tick_of(212) + 70)
    rendu = dv.replay(list(_journal(scene)), driver_path().read_bytes())
    assert rendu["identical"], rendu["mismatches"]
    scene.close()
