"""THE SEVEN PAPER JOURNEYS, REPLAYED OFFLINE UNDER STRICT DOUBLES.

Approve then exit rule · approve then stop · reject with a reason · expire ·
invalidate · status unknown then stop · system paused. Each one runs the
real pilot and the real approval service on one strict Telegram double, and
ends by replaying the paper journal: the same recorded inputs give the same
journal, to the hash.
"""
from __future__ import annotations

import re

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.paper import dashboard
from openinterests.research.paper import derive as dv
from openinterests.research.paper import telegram_text as tt
from openinterests.research.paper.model import CONFIRM_S, D, driver_path, local_time
from openinterests.research.machine.l4 import registry
from openinterests.research.paper.model import DRIVER_V1, driver
from tests.paper_scene import (Scene, closes_crash, closes_exit_rule,
                               closes_flip, closes_target, tick_of)


def rejoue(scene):
    lignes = list(registry.read(scene.paper / "paper.jsonl")["lines"])
    rendu = dv.replay(lignes, driver_path().read_bytes())
    assert rendu["identical"], rendu["mismatches"]
    return rendu


def approve(scene, n=1):
    assert scene.press(n, "a")["verdict"] == "confirmation_demandee"
    assert scene.press(n, "c")["verdict"] == "approuvée"


def test_approve_confirm_then_closed_by_the_exit_rule(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    snap = scene.run()
    sig = scene.sig(1)
    assert (sig["label"], sig["source"], sig["decision"], sig["proposal"]) == (
        "#1", "live", "pending", "proposed")
    carte = scene.double.envoyes[sig["message_id"]]
    assert carte["text"].startswith("<b>TO APPROVE · #1</b>\nBTC-PERP · LONG")
    assert carte["html"] is True
    assert [b["text"] for b in carte["reply_markup"]["inline_keyboard"][0]] == [
        "Review order", "Reject"]
    assert snap["status"]["system"] == "online"

    scene.t += 180
    approve(scene)
    assert "<b>APPROVED · #1" in scene.double.envoyes[sig["message_id"]]["text"]
    scene.at(scene.t + 60)
    sig = scene.sig(1)
    assert sig["decision"] == "approved" and sig["recorded"]["status"] == "open"
    ouvert = scene.sent("opened:1")
    assert len(ouvert) == 1 and "<b>OPEN · #1</b>" in ouvert[0]["text"]
    assert sig["recorded"]["start_price"] == "100640"      # mid = last close + 40

    for k in range(211, 230):
        scene.at(tick_of(k) + 70)
    sig, suivant = scene.sig(1), scene.sig(2)
    assert (sig["recorded"]["status"], sig["recorded"]["exit_kind"]) == ("closed", "exit rule")
    assert sig["reference"]["exit_kind"] == "exit rule"
    assert D(sig["delay_impact_r"]) == D(sig["recorded"]["r"]) - D(sig["reference"]["r"])
    assert (suivant["side"], suivant["proposal"]) == (-1, "proposed")
    ferme = scene.sent("closed:1")
    assert len(ferme) == 1
    assert "Opposite EMA cross at" in ferme[0]["text"]
    assert "Flat" not in ferme[0]["text"]
    fins = [(l["event"], l.get("issue")) for l in scene.lines("intentions.jsonl")
            if l.get("intention_id") == sig["intention_id"]]
    assert fins == [("proposée", None), ("consommée", None), ("issue", "non_envoyée")]
    rejoue(scene)
    scene.close()


def test_approve_then_stop_hit(tmp_path):
    scene = Scene(tmp_path, closes_crash())
    scene.run()
    scene.t += 120
    approve(scene)
    scene.at(scene.t + 60)
    for k in range(211, 215):
        scene.at(tick_of(k) + 70)
    rec = scene.sig(1)["recorded"]
    assert (rec["status"], rec["exit_kind"]) == ("closed", "stop")
    assert rec["r"].startswith("-1.0")
    texte = scene.sent("closed:1")[0]["text"]
    assert "🔴 LOST" in texte.split("\n")[0]
    assert "• Result: " in texte
    rejoue(scene)
    scene.close()


def test_reject_with_an_optional_reason(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    scene.t += 120
    assert scene.press(1, "r")["verdict"] == "refusée"
    scene.at(scene.t + 60)
    sig = scene.sig(1)
    assert sig["decision"] == "rejected" and sig["reference"] is not None
    invite = scene.sent("rejected:1")
    assert len(invite) == 1 and invite[0]["silent"] is True
    clavier = invite[0]["reply_markup"]["inline_keyboard"]
    assert [b["text"] for rang in clavier for b in rang] == [
        "Market context", "Risk", "Signal quality", "Existing exposure",
        "Unavailable", "Other"]
    message_id = next(i for i, m in scene.double.envoyes.items() if m is invite[0])
    verdict = scene.press(1, "m", data=clavier[0][1]["callback_data"],
                          message_id=message_id)
    assert verdict["verdict"] == "motif enregistré"
    assert [l["motif"] for l in scene.lines("motifs.jsonl")] == ["Risk"]
    assert scene.double.envoyes[message_id]["text"].endswith(
        "Rejected · Risk.")
    scene.at(scene.t + 60)
    assert scene.sig(1)["motif"] == "Risk"
    assert scene.press(1, "m", data=clavier[0][0]["callback_data"],
                       message_id=message_id)["verdict"] == "motif refusé"
    scene.at(tick_of(211) + 70)
    assert [l["event"] for l in scene.lines("intentions.jsonl")
            if l.get("intention_id") == sig["intention_id"]] == ["proposée", "expirée"]
    rejoue(scene)
    scene.close()


def test_an_expiry_between_two_ticks_is_seen_at_the_next_run(tmp_path):
    """Le journal n'avance que sur un événement : une fiche expirée entre
    deux bougies gardait ses boutons jusqu'au tick horaire suivant — une
    heure — et l'appui répondait « Intention expired. » sur un écran qui
    demandait encore une approbation (constat Vincent, 2026-09-23)."""
    scene = Scene(tmp_path, closes_exit_rule(), start_k=205)
    scene.run()
    depart = scene.t + 300
    scene.at(depart, inject_side=1)                  # expire à depart + 1 h
    sig = scene.sig(1)
    scene.at(tick_of(206) + 70)                      # la bougie, AVANT l'échéance
    assert scene.sig(1)["decision"] == "pending"
    assert scene.double.envoyes[sig["message_id"]]["reply_markup"] is not None

    scene.at(depart + 3600 + 10)                     # aucune bougie ici
    carte = scene.double.envoyes[sig["message_id"]]
    assert scene.sig(1)["decision"] == "expired"
    assert carte["text"].startswith("<b>NOT TAKEN · expired")
    assert carte["reply_markup"] is None
    assert scene.sent("expired:1")
    assert [l["event"] for l in scene.lines("intentions.jsonl")] == [
        "proposée", "expirée"]
    assert scene.press(1, "a")["verdict"] == "refusé"
    rejoue(scene)
    scene.close()


def test_expired_without_a_decision(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    scene.at(tick_of(211) + 70)
    sig = scene.sig(1)
    assert sig["decision"] == "expired" and sig["reference"]["status"] == "open"
    ligne = scene.sent("expired:1")[0]
    assert ligne["silent"] is True
    assert "No position opened." in ligne["text"]
    carte = scene.double.envoyes[sig["message_id"]]
    assert carte["text"].startswith("<b>NOT TAKEN · expired")
    assert carte["reply_markup"] is None
    assert [l["event"] for l in scene.lines("intentions.jsonl")] == ["proposée", "expirée"]
    assert scene.press(1, "a")["verdict"] == "refusé"          # too late: no line
    assert scene.lines("decisions.jsonl") == ()
    rejoue(scene)
    scene.close()


def test_invalidated_by_the_opposite_cross_before_a_decision(tmp_path):
    scene = Scene(tmp_path, closes_flip())
    scene.run()
    scene.at(tick_of(211) + 70)
    un, deux = scene.sig(1), scene.sig(2)
    assert (un["decision"], un["reference"], deux["side"]) == ("invalidated", None, -1)
    assert "The opposite cross came first." in \
        scene.sent("invalidated:1")[0]["text"]
    assert [l["event"] for l in scene.lines("intentions.jsonl")] == [
        "proposée", "invalidée", "proposée"]
    rejoue(scene)
    scene.close()


def test_status_unknown_then_the_stop_found_in_order(tmp_path):
    scene = Scene(tmp_path, closes_crash())
    scene.run()
    scene.t += 120
    approve(scene)
    scene.at(scene.t + 60)
    scene.marche.hidden = {211, 212, 213}
    for k in (211, 212, 213):
        scene.at(tick_of(k) + 70)
    sig = scene.sig(1)
    assert sig["recorded"]["status"] == "open" and sig["status"] == "Status unknown"
    assert scene.snap["status"]["data"] == "delayed"
    alerte = scene.sent("unknown:")
    assert len(alerte) == 1 and alerte[0]["silent"] is False
    assert "Positions and stops kept, nothing closed" in alerte[0]["text"]
    scene.marche.hidden = set()
    scene.at(tick_of(214) + 70)
    rec = scene.sig(1)["recorded"]
    assert (rec["status"], rec["exit_kind"], rec["exit_ts"]) == ("closed", "stop", tick_of(213))
    rejoue(scene)
    scene.close()


def test_system_paused_on_an_unreadable_registry(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    with open(scene.approval / "decisions.jsonl", "a") as f:
        f.write("{not json\n")
    scene.at(scene.t + 60)
    assert scene.snap["status"]["system"] == "paused"
    alerte = scene.sent("paused:")
    assert len(alerte) == 1 and "journal inconsistent" in alerte[0]["text"]
    avant = len(scene.double.envoyes)
    scene.at(tick_of(211) + 70)
    assert len(scene.double.envoyes) == avant               # nothing proposed
    assert len(scene.snap["signals"]) == 1
    rejoue(scene)
    scene.close()


def test_a_tampered_input_breaks_the_replay(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    lignes = [dict(l) for l in registry.read(scene.paper / "paper.jsonl")["lines"]]
    for l in lignes:
        if l["event"] == "candles":
            l["closed"] = [[t, o, h, lo, "90000", v] if t == max(r[0] for r in l["closed"])
                           else [t, o, h, lo, c, v] for t, o, h, lo, c, v in l["closed"]]
    rendu = dv.replay(lignes, driver_path().read_bytes())
    assert not rendu["identical"] and rendu["mismatches"]
    scene.close()


def test_the_decisions_journal_is_written_only_by_the_approval_service(tmp_path):
    """The whole approve journey runs while the approval service holds the
    decisions lock: the pilot never asks for it. Every decision line is the
    service's, and there are exactly the two a Confirm produces."""
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    scene.t += 120
    approve(scene)
    for k in range(211, 214):
        scene.at(tick_of(k) + 70)
    assert [l["event"] for l in scene.lines("decisions.jsonl")] == ["approuvée", "publiée"]
    scene.close()


def test_the_first_press_is_forgotten_after_sixty_seconds(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    assert scene.press(1, "a")["verdict"] == "confirmation_demandee"
    scene.t += 61
    refus = scene.press(1, "c")
    assert (refus["verdict"], refus["condition"]) == ("refusé", "confirmation")
    assert scene.lines("decisions.jsonl") == ()
    assert scene.press(1, "a")["verdict"] == "confirmation_demandee"
    scene.t += 59
    assert scene.press(1, "c")["verdict"] == "approuvée"
    scene.close()


def test_a_test_signal_is_marked_test_everywhere(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule(), start_k=205)
    scene.run()
    scene.at(scene.t + 300, inject_side=1)
    sig = scene.sig(1)
    assert (sig["source"], sig["proposal"]) == ("test", "proposed")
    assert scene.double.envoyes[sig["message_id"]]["text"].startswith(
        "<b>TO APPROVE · #1</b>")
    assert sig["reason"].startswith("TEST — injected signal")
    assert scene.snap["performance"]["live"]["counts"]["signals"] == 0
    rejoue(scene)
    scene.close()


def test_a_second_pilot_does_not_start(tmp_path):
    import subprocess
    import sys
    from pathlib import Path
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    tenu = registry.Writer(scene.paper / "paper.jsonl")
    try:
        second = Path(__file__).resolve().parent / "l4_second_writer.py"
        rendu = subprocess.run([sys.executable, str(second),
                                str(scene.paper / "paper.jsonl")],
                               capture_output=True, text=True)
        assert rendu.returncode == 3, rendu.stderr
    finally:
        tenu.close()
    scene.close()


def test_hours_between_two_decisions_write_nothing(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    avant = len(registry.read(scene.paper / "paper.jsonl")["lines"])
    for pas in range(1, 20):
        scene.at(tick_of(210) + 70 + 60 * pas)
    assert len(registry.read(scene.paper / "paper.jsonl")["lines"]) == avant
    scene.close()


def test_the_command_replays_a_journal_and_refuses_a_key(tmp_path, capsys):
    import importlib.util
    from pathlib import Path
    chemin = Path(__file__).resolve().parents[1] / "scripts/machine/paper.py"
    spec = importlib.util.spec_from_file_location("paper_cli", chemin)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    assert cli.main(["replay", "--journal", str(scene.paper / "paper.jsonl")],
                    environ={}) == 0
    assert '"identical": true' in capsys.readouterr().out
    assert cli.main(["run"], environ={"HL_AGENT_KEY_MAINNET": "x"}) == 2
    scene.close()


def test_the_take_profit_closes_the_trade_and_says_so(tmp_path):
    """`driver-ema-v2`: a target at 2 R, reached before any opposite cross."""
    scene = Scene(tmp_path, closes_target())
    scene.run()
    sig = scene.sig(1)
    carte = scene.double.envoyes[sig["message_id"]]["text"]
    assert "• Take profit: " in carte and "• Current price: " in carte
    assert "⏰ Approve by" in carte
    scene.t += 120
    approve(scene)
    scene.at(scene.t + 60)
    ouvert = scene.sent("opened:1")[0]["text"]
    assert "• Take profit: " in ouvert and "• Stop: " in ouvert
    for k in range(211, 218):
        scene.at(tick_of(k) + 70)
    rec = scene.sig(1)["recorded"]
    assert (rec["status"], rec["exit_kind"]) == ("closed", "take profit")
    assert rec["exit"] == rec["target"] and D(rec["r"]) > D("1.9")
    assert scene.sig(1)["result"] == "won"
    gagne = scene.sent("closed:1")[0]["text"]
    assert "🟢 WON" in gagne.split("\n")[0]
    assert "• Result: " in gagne
    rejoue(scene)
    scene.close()


def test_the_journal_opens_a_new_segment_and_keeps_the_old_trades(tmp_path):
    """A journal written under v1 keeps v1 rules for its own signals; the
    pilot opens a segment for v2, and only the new signals carry the target."""
    scene = Scene(tmp_path, closes_target())
    scene.run()
    sig = scene.sig(1)
    assert sig["driver"]["strategy"] == "driver-ema-v2"
    assert sig["driver"]["target_r"] == "2"
    assert scene.snap["driver"] == driver()
    events = [l for l in registry.read(scene.paper / "paper.jsonl")["lines"]
              if l.get("event") == "driver"]
    assert len(events) == 1 and events[0]["driver"]["version"] == 2
    scene.at(tick_of(211) + 70)
    assert len([l for l in registry.read(scene.paper / "paper.jsonl")["lines"]
                if l.get("event") == "driver"]) == 1     # one segment, not one a run
    scene.close()


def test_a_v1_signal_keeps_its_rules_and_is_never_recomputed(tmp_path):
    """A journal whose signals were born before the take profit: no target on
    them, and their model version is the one v1 always had."""
    from openinterests.research.paper import derive as dv2
    scene = Scene(tmp_path, closes_target())
    scene.run()
    lignes = [dict(l) for l in registry.read(scene.paper / "paper.jsonl")["lines"]
              if l.get("event") != "driver"]
    snap = dv2.derive(lignes, driver_path().read_bytes())
    sig = snap["signals"][0]
    assert sig["driver"] == DRIVER_V1
    assert sig["estimate"].get("target") is None
    assert sig["reference"]["target"] is None
    assert sig["model_version"] == DRIVER_V1["model_version"]
    scene.close()


def test_a_checkpoint_of_an_earlier_derivation_is_named_not_called_a_mismatch(tmp_path):
    """The snapshot's shape changes with the code; a checkpoint written by an
    earlier derivation cannot be reproduced. The replay copies it unchanged —
    the journal's own chain still matches — counts it, and says so."""
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    #: the journal as an older pilot would really have written it: no
    #: `derivation` on its checkpoints, and a chain computed over that.
    lignes, precedent = [], registry.GENESIS
    for numero, ligne in enumerate(registry.read(scene.paper / "paper.jsonl")["lines"]):
        corps = {k: v for k, v in ligne.items() if k not in registry.CHAIN}
        corps.pop("derivation", None)
        corps.update(seq=numero, prev_sha256=precedent)
        corps["sha"] = precedent = registry._sha(corps)
        lignes.append(corps)
    rendu = dv.replay(lignes, driver_path().read_bytes())
    assert rendu["checkpoints_from_an_earlier_derivation"] >= 1
    assert rendu["checkpoints_verified"] == 0
    assert rendu["mismatches"] == [] and rendu["identical"] is True
    scene.close()


def test_a_second_test_signal_is_accepted_while_a_test_position_is_open(
        tmp_path, monkeypatch):
    """« Une position de test ouverte par version » était une contrainte du
    pilote, pas une limite produit (Vincent, 2026-09-23) : elle bloquait une
    séance de validation aussi longtemps que le marché gardait un test
    ouvert. Ce qui la remplace, c'est la visibilité — la fiche dit
    l'exposition et le risque total AVANT la décision."""
    from openinterests.research.paper import pilot
    scene = Scene(tmp_path, closes_target(), start_k=205)
    scene.run()
    scene.at(scene.t + 300, inject_side=1)
    approve(scene)
    scene.at(scene.t + 60)
    assert scene.sig(1)["recorded"]["status"] == "open"

    scene.at(scene.t + 60, inject_side=1)
    carte = scene.double.envoyes[scene.sig(2)["message_id"]]["text"]
    assert "TO APPROVE · #2" in carte
    #: LA CARTE PORTE LE PLAN, L'ÉCRAN DE CONFIRMATION LE RISQUE TOTAL
    #: (Vincent, 2026-09-24) — c'est là que la décision se scelle.
    assert "All stops" not in carte
    assert scene.press(2, "a")["verdict"] == "confirmation_demandee"
    confirme = scene.double.envoyes[scene.sig(2)["message_id"]]["text"]
    assert [l for l in confirme.split("\n") if l.startswith("• All stops")] == [
        "• All stops: −$19.97"]
    assert scene.press(2, "c")["verdict"] == "approuvée"
    snap = scene.at(scene.t + 60)

    #: DEUX POSITIONS DE TEST OUVERTES, et le produit les tient séparées.
    ouvertes = [s for s in snap["signals"]
                if s["recorded"] and s["recorded"]["status"] == "open"]
    assert [s["n"] for s in ouvertes] == [1, 2]
    assert all(s["source"] == "test" for s in ouvertes)
    assert snap["performance"]["live"]["counts"]["signals"] == 0
    accueil = re.sub("<[^>]+>", " ", dashboard.page_home(
        snap, dashboard.context(rendered=scene.t, driver_sha="sha")))
    accueil = re.sub(r"\s+", " ", accueil)
    assert "2 trades open" in accueil
    assert "at the stops" in accueil and "−$19.98" in accueil

    #: UNE FICHE QUI ATTEND NE CACHE PLUS LES POSITIONS : Home porte la
    #: carte à décider ET l'exposition à laquelle cette décision s'ajoute.
    scene.at(scene.t + 60, inject_side=1)
    attente = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", dashboard.page_home(
        scene.snap, dashboard.context(rendered=scene.t, driver_sha="sha"))))
    assert "decide in Telegram" in attente          # la fiche en attente
    assert "2 trades open" in attente and "−$19.98" in attente
    scene.press(3, "r")

    #: Et une version plus récente du driver s'y ajoute sans rien changer
    #: aux deux premières.
    suivant = {**driver(), "strategy": "driver-ema-v3", "version": 3,
               "model_version": "3" * 64}
    monkeypatch.setattr(pilot, "driver", lambda: suivant)
    snap = scene.at(scene.t + 120, inject_side=1)
    assert [s["driver"]["strategy"] for s in snap["signals"]] == [
        "driver-ema-v2", "driver-ema-v2", "driver-ema-v2", "driver-ema-v3"]
    scene.close()


# ============================================================================
# LES DEUX CLICS — revue du parcours Telegram de Vincent (2026-09-23)
# ============================================================================

def _decisions(scene) -> bytes:
    chemin = scene.approval / "decisions.jsonl"
    return chemin.read_bytes() if chemin.exists() else b""


def _reponses(scene) -> list:
    """Les réponses d'appui, avec l'état du registre AU MOMENT de chacune :
    la doublure ne garde pas les réponses, et c'est l'ordre qui est en jeu."""
    dites, vrai = [], scene.double.answer_callback_query

    def espion(jeton, appui_id, texte, *, alert=False):
        dites.append((texte, alert, _decisions(scene)))
        return vrai(jeton, appui_id, texte, alert=alert)

    scene.double.answer_callback_query = espion
    return dites


def _boutons(scene, n=1) -> list:
    clavier = scene.double.envoyes[scene.sig(n)["message_id"]]["reply_markup"]
    return [b["text"] for b in clavier["inline_keyboard"][0]]


def test_each_paper_press_is_answered_before_anything_is_written(tmp_path):
    """« Demande reçue, traitement en cours », tout de suite, et aucune
    alerte bloquante : elle montrerait les prix du signal comme s'ils
    étaient ceux de la position (Vincent, 2026-09-23)."""
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    dites = _reponses(scene)
    scene.t += 30
    scene.press(1, "a")
    scene.press(1, "c")
    (premiere, alerte1, _rien), (seconde, alerte2, avant) = dites
    assert (alerte1, alerte2) == (False, False)
    assert premiere.startswith("Approve received") and "Confirm before " in premiere
    assert seconde == tt.RECEIVED
    assert b"approuv" not in avant and b"approuv" in _decisions(scene)
    assert "<b>APPROVED · #1" in scene.double.envoyes[
        scene.sig(1)["message_id"]]["text"]
    scene.close()


def test_the_first_press_names_the_exact_second_the_window_closes(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    dites = _reponses(scene)
    scene.press(1, "a")
    limite = local_time(scene.t + CONFIRM_S, seconds=True)
    assert f"Confirm before {limite}." in dites[-1][0]
    assert f"⏰ Confirm by <b>{limite}</b>." in scene.double.envoyes[
        scene.sig(1)["message_id"]]["text"]
    assert _boutons(scene) == ["Place order", "Reject"]
    scene.close()


def test_a_confirmation_after_the_window_puts_the_card_back(tmp_path):
    """Une fenêtre fermée se dit, et rend son bouton : sans cela, l'appui
    suivant n'a plus rien à viser."""
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    dites = _reponses(scene)
    scene.press(1, "a")
    scene.t += CONFIRM_S + 1
    scene.press(1, "c")
    assert dites[-1][0] == tt.WINDOW_CLOSED
    assert _decisions(scene) == b""
    assert scene.double.envoyes[scene.sig(1)["message_id"]]["text"].startswith(
        "<b>TO APPROVE · #1</b>")
    assert _boutons(scene) == ["Review order", "Reject"]
    approve(scene)                          # et le parcours reste possible
    scene.close()


def test_a_second_confirm_names_the_decision_already_written(tmp_path):
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    approve(scene)
    dites = _reponses(scene)
    assert scene.press(1, "c")["verdict"] == "refusé"
    assert dites[-1][0] == "Already approved."
    assert _decisions(scene).count('"approuvée"'.encode()) == 1
    scene.close()


def test_a_write_that_fails_says_so_and_gives_the_button_back(tmp_path):
    """L'échec s'affiche sans ambiguïté sur le message lui-même — la
    réponse immédiate, elle, n'a annoncé aucune décision."""
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    dites = _reponses(scene)
    scene.press(1, "a")

    def casse(_verdict):
        raise ExecutionRefusal("registre indisponible")

    scene.service._decideur.enregistrer = casse
    assert scene.press(1, "c") is None
    assert dites[-2][0] == tt.RECEIVED
    message = scene.double.envoyes[scene.sig(1)["message_id"]]
    assert message["text"].endswith(tt.NOT_WRITTEN)
    assert _boutons(scene) == ["Review order", "Reject"]
    assert _decisions(scene) == b""
    scene.close()


def test_a_close_speaks_for_its_own_position_only(tmp_path):
    """La carte de clôture a porté « Flat until the next EMA cross », faux
    quand une autre position restait ouverte (2026-09-23), puis « Still
    open: … », inutile là (Vincent, 2026-09-24). Ici #1 atteint sa cible ;
    #2, entrée plus haut, reste ouverte — et la carte n'en parle pas."""
    scene = Scene(tmp_path, closes_target(), start_k=205)
    scene.run()
    scene.at(scene.t + 300, inject_side=1)
    approve(scene)
    scene.at(scene.t + 60)
    scene.at(tick_of(213) + 70)                        # le marché est monté
    scene.at(scene.t + 60, inject_side=1)
    approve(scene, 2)
    scene.at(scene.t + 60)
    assert [s["n"] for s in scene.snap["signals"]
            if s["recorded"] and s["recorded"]["status"] == "open"] == [1, 2]

    for k in range(214, 220):
        scene.at(tick_of(k) + 70)
        if scene.sig(1)["recorded"]["status"] == "closed":
            break
    assert scene.sig(1)["recorded"]["exit_kind"] == "take profit"
    assert scene.sig(2)["recorded"]["status"] == "open"
    ferme = scene.sent("closed:1")
    assert len(ferme) == 1
    texte = ferme[0]["text"]
    for mot in ("Still open", "Flat", "#2"):
        assert mot not in texte
    assert texte.startswith("<b>🟢 WON · #1</b>")
    assert "Take profit at" in texte
    rejoue(scene)
    scene.close()


def test_a_card_that_arrives_on_an_open_position_states_the_exposure(tmp_path):
    """Une fiche peut arriver alors qu'une position paper est ouverte : la
    décision a besoin de l'exposition et du risque total AVANT (Vincent,
    2026-09-23)."""
    scene = Scene(tmp_path, closes_exit_rule())
    scene.run()
    scene.t += 60
    approve(scene)
    scene.at(scene.t + 60)
    assert scene.sig(1)["recorded"]["status"] == "open"
    assert scene.sig(1)["status"] == "Open"
    scene.at(scene.t + 120, inject_side=1)
    carte = scene.double.envoyes[scene.sig(2)["message_id"]]["text"]
    assert "All stops" not in carte          # la carte porte le plan seul
    assert scene.press(2, "a")["verdict"] == "confirmation_demandee"
    confirme = scene.double.envoyes[scene.sig(2)["message_id"]]["text"]
    ligne = [l for l in confirme.split("\n") if l.startswith("• All stops")]
    assert ligne == ["• All stops: −$19.97"]
    rejoue(scene)
    scene.close()


def test_the_approval_screen_leaves_the_thread_once_the_position_is_open(tmp_path):
    """« Peut-on supprimer les cards Approved ? Elles polluent le thread »
    (Vincent, 2026-09-24). L'écran d'approbation est un état de passage :
    il quitte le fil quand « OPEN » est parti, jamais avant."""
    scene = Scene(tmp_path, closes_target(), start_k=205)
    scene.run()
    scene.at(scene.t + 300, inject_side=1)
    carte_id = scene.sig(1)["message_id"]
    approve(scene)
    #: juste après la décision, l'écran est là — la position n'est pas ouverte
    assert carte_id in scene.double.envoyes
    assert "APPROVED" in scene.double.envoyes[carte_id]["text"]

    scene.at(scene.t + 60)
    assert scene.sig(1)["recorded"]["status"] == "open"
    ouvert = [m for m in scene.double.envoyes.values()
              if m["text"].startswith("<b>OPEN")]
    assert len(ouvert) == 1
    #: et l'écran d'approbation a quitté le fil, une fois « OPEN » parti
    assert carte_id not in scene.double.envoyes
    #: la décision, elle, reste dans les registres
    assert scene.sig(1)["decision"] == "approved"
    rejoue(scene)
    scene.close()


def test_the_approval_screen_stays_when_nothing_opens(tmp_path):
    """Si l'ouverture n'arrive jamais, l'écran reste : c'est le seul
    témoin visible de la décision."""
    scene = Scene(tmp_path, closes_target(), start_k=205)
    scene.run()
    scene.at(scene.t + 300, inject_side=1)
    carte_id = scene.sig(1)["message_id"]
    approve(scene)
    assert scene.sig(1)["recorded"] is None      # rien n'est encore ouvert
    assert carte_id in scene.double.envoyes
    assert "APPROVED" in scene.double.envoyes[carte_id]["text"]
    scene.close()
