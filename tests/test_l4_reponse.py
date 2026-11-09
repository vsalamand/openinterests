"""RÉPONDRE AUX APPUIS ET AFFICHER LA DÉCISION PUBLIÉE — le parcours entier.

`MACHINE-V2.md` §2quinquies.8 point 3 ; brief
`docs/history/tranches/2026-09-16-repondre-aux-clics.md`.

L'ATTELAGE EST LE VRAI PARCOURS : l'émetteur propose et envoie à une
doublure stricte, puis on appuie sur les boutons de CE message. Registres
réels dans un répertoire temporaire, identités de doublure, aucun réseau.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import approval_click as AC
from openinterests.research.machine.l4 import emission as EM
from openinterests.research.machine.l4 import publication as PUB
from openinterests.research.machine.l4 import registry as REG
from openinterests.research.machine.l4 import rendering as REND
from openinterests.research.machine.l4.deciding import Decideur
from openinterests.research.machine.l4.proposal import Proposer
from openinterests.research.machine.l4.reponse import Repondeur
from tests.l4_telegram_double import PanneTelegram, TelegramDouble
from tests.test_l4_emission import (CHAT, FRONTIERE, JETON, NB, STRATEGIE,
                                    _fiche)

ADMIS = {"from_id": 1001, "chat_id": CHAT}

#: Les mots qui feraient croire qu'un ordre a bougé.
MOTS_D_ORDRE = ("sent", "filled", "executed", "placed", "submitted",
                "order is live", "accepted by")


class _Attelage:
    """Émetteur, décideur et répondeur réels, sur une doublure stricte."""

    def __init__(self, tmp_path, *, pannes=None, fiche=None):
        self.double = TelegramDouble(jeton=JETON, chat=CHAT, pannes=pannes)
        self.proposeur = Proposer(tmp_path / "intentions.jsonl",
                                  strategy_id=STRATEGIE)
        self.emetteur = EM.Emetteur(self.double, self.proposeur,
                                    jeton=JETON, chat=CHAT)
        self.decideur = Decideur(tmp_path / "decisions.jsonl", now=lambda: NB)
        self.proposee = self.emetteur.proposer(
            fiche or _fiche(), boundary=FRONTIERE, strategy_id=STRATEGIE)
        self.repondeur = self.nouveau_repondeur()
        self._n = 0

    def nouveau_repondeur(self):
        """Un répondeur neuf : sa mémoire des premiers appuis est VIDE."""
        return Repondeur(self.double, self.decideur, self.emetteur,
                         jeton=JETON, chat=CHAT, admis=ADMIS,
                         intentions_path=self.proposeur.path,
                         now=lambda: NB)

    def appui(self, geste, *, from_id=1001, nonce=None):
        self._n += 1
        return {"id": f"appui-{self._n}", "from": {"id": from_id},
                "data": AC.callback_data(geste, nonce or self.proposee["nonce"]),
                "message": {"message_id": self.proposee["message_id"],
                            "chat": {"id": CHAT}}}

    def presser(self, geste, **k):
        return self.repondeur.repondre(self.appui(geste, **k))

    @property
    def ecran(self):
        return self.double.envoyes[self.proposee["message_id"]]

    def evenements(self, chemin) -> list:
        return [l["event"] for l in REG.read(chemin)["lines"]]

    def octets(self):
        return (self.proposeur.path.read_bytes(),
                self.decideur.path.read_bytes())


def _boutons(ecran) -> list:
    return [b["text"] for b in ecran["reply_markup"]["inline_keyboard"][0]]


# ============================================================================
# LE PARCOURS NOMINAL
# ============================================================================

def test_the_first_approve_press_writes_nothing(tmp_path):
    """Le premier appui n'est pas une décision : les deux registres restent
    identiques à l'octet."""
    a = _Attelage(tmp_path)
    avant = a.octets()
    verdict = a.presser(AC.APPROUVER)
    assert verdict["verdict"] == AC.CONFIRMATION_DEMANDEE
    assert a.octets() == avant


def test_the_confirmation_screen_keeps_reject(tmp_path):
    a = _Attelage(tmp_path)
    a.presser(AC.APPROUVER)
    assert _boutons(a.ecran) == ["Place order", "Reject"]
    assert "NOTHING HAS BEEN DECIDED YET." in a.ecran["text"]


def test_the_confirmation_is_rebuilt_from_the_reread_proposal(tmp_path):
    """Un jeton détenu ailleurs peut éditer l'écran, pas le registre
    (limite A6-1) : un écran altéré ne change pas la confirmation."""
    a = _Attelage(tmp_path)
    a.double.edit_message_text(JETON, CHAT, a.proposee["message_id"],
                               "ÉCRAN ALTÉRÉ PAR UN TIERS")
    a.presser(AC.APPROUVER)
    assert a.ecran["text"] == REND.texte_confirmation(a.proposee)
    assert "ALTÉRÉ" not in a.ecran["text"]


def test_confirm_writes_publishes_then_shows_the_published_state(tmp_path):
    a = _Attelage(tmp_path)
    a.presser(AC.APPROUVER)
    resultat = a.presser(AC.CONFIRMER)
    assert a.evenements(a.decideur.path) == ["approuvée", "publiée"]
    assert resultat["affichage"] is None
    assert a.ecran["text"].startswith("APPROVED — DECISION PUBLISHED")
    assert a.ecran["reply_markup"] is None


def test_the_confirm_alert_comes_from_the_registry(tmp_path):
    """Seconde lecture d'origine différente : l'alerte dit les faits de la
    proposition relue, pas ceux de l'écran."""
    a = _Attelage(tmp_path)
    reponses = []
    vraie = a.double.answer_callback_query

    def espion(jeton, appui_id, texte, *, alert=False):
        reponses.append((texte, alert))
        return vraie(jeton, appui_id, texte, alert=alert)

    a.double.answer_callback_query = espion
    a.presser(AC.APPROUVER)
    a.presser(AC.CONFIRMER)
    assert reponses[-1] == (REND.texte_alerte(a.proposee), True)


def test_a_direct_reject_is_decided_without_confirmation(tmp_path):
    a = _Attelage(tmp_path)
    a.presser(AC.REFUSER)
    assert a.evenements(a.decideur.path) == ["refusée", "publiée"]
    assert a.ecran["text"].startswith("REJECTED — DECISION PUBLISHED")


def test_each_press_rereads_the_registries(tmp_path):
    """Une décision écrite entre deux appuis est vue au second — aucune
    mémoire de processus ne remplace la lecture."""
    a = _Attelage(tmp_path)
    a.presser(AC.REFUSER)
    avant = a.octets()
    verdict = a.presser(AC.APPROUVER)
    assert verdict["verdict"] == AC.REFUSE
    #: L'ÉTAT DURABLE EST NOMMÉ (Vincent, 2026-09-23) : « plus ouverte »
    #: laissait croire à une perte là où la décision est écrite.
    assert verdict["reponse"] == "Already rejected."
    assert a.octets() == avant


# ============================================================================
# CE QUI N'ÉCRIT RIEN
# ============================================================================

def test_a_refused_press_writes_and_edits_nothing(tmp_path):
    a = _Attelage(tmp_path)
    avant, ecran = a.octets(), dict(a.ecran)
    verdict = a.presser(AC.APPROUVER, from_id=9999)
    assert verdict["verdict"] == AC.REFUSE
    assert a.octets() == avant
    assert a.ecran == ecran


def test_confirm_without_a_first_press_is_refused(tmp_path):
    a = _Attelage(tmp_path)
    avant = a.octets()
    verdict = a.presser(AC.CONFIRMER)
    assert verdict["reponse"] == "Press Approve first."
    assert a.octets() == avant


def test_a_second_confirm_writes_no_second_decision(tmp_path):
    """Une décision par intention, jamais réécrite."""
    a = _Attelage(tmp_path)
    a.presser(AC.APPROUVER)
    a.presser(AC.CONFIRMER)
    avant = a.octets()
    assert a.presser(AC.CONFIRMER)["verdict"] == AC.REFUSE
    assert a.octets() == avant


def test_an_alert_that_cannot_be_composed_refuses_before_writing(tmp_path):
    """Composée AVANT l'écriture : trop longue, rien n'est écrit — sinon une
    décision durable resterait sans réponse."""
    a = _Attelage(tmp_path, fiche=_fiche(intention_id="i" * 220))
    a.presser(AC.APPROUVER)
    avant = a.octets()
    with pytest.raises(ExecutionRefusal, match="alerte"):
        a.presser(AC.CONFIRMER)
    assert a.octets() == avant


def test_a_press_without_an_identifier_is_refused(tmp_path):
    a = _Attelage(tmp_path)
    appui = a.appui(AC.APPROUVER)
    del appui["id"]
    with pytest.raises(ExecutionRefusal, match="identifiant"):
        a.repondeur.repondre(appui)


# ============================================================================
# LA DURABILITÉ AVANT L'AFFICHAGE
# ============================================================================

def test_no_final_screen_while_the_publication_is_missing(tmp_path,
                                                          monkeypatch):
    """La décision s'écrit, sa publication échoue : aucun écran ne
    l'annonce, et la ligne `publiée` n'existe pas."""
    a = _Attelage(tmp_path)
    a.presser(AC.APPROUVER)
    ecran = dict(a.ecran)

    def panne(_):
        raise OSError("disque indisponible")

    monkeypatch.setattr(PUB, "sync_directory", panne)
    with pytest.raises(ExecutionRefusal, match="synchronisation"):
        a.presser(AC.CONFIRMER)
    assert a.evenements(a.decideur.path) == ["approuvée"]
    assert a.ecran == ecran


def test_a_late_display_is_named_and_caught_up_by_the_restart(tmp_path):
    """La décision est durable et publiée ; seul l'écran est en retard. Le
    répondeur le DIT au lieu de lever, et la reprise le rattrape."""
    a = _Attelage(tmp_path,
                  pannes={"answer_callback_query": "service indisponible"})
    resultat = a.presser(AC.REFUSER)
    assert "en retard" in resultat["affichage"]
    assert a.evenements(a.decideur.path) == ["refusée", "publiée"]
    assert not a.ecran["text"].startswith("REJECTED")
    compte = a.nouveau_repondeur().reprendre()
    assert compte["affichées"] == [a.proposee["intention_id"]]
    assert a.ecran["text"].startswith("REJECTED — DECISION PUBLISHED")


def test_the_restart_restores_the_initial_screen_of_a_live_intention(tmp_path):
    """Les premiers appuis en mémoire sont perdus : un message resté sur
    l'écran de confirmation n'offrirait plus aucun bouton utilisable. La
    reprise rend l'écran INITIAL et son clavier."""
    a = _Attelage(tmp_path)
    a.presser(AC.APPROUVER)
    assert _boutons(a.ecran) == ["Place order", "Reject"]
    a.repondeur = a.nouveau_repondeur()
    compte = a.repondeur.reprendre()
    assert compte["réarmées"] == [a.proposee["intention_id"]]
    assert a.ecran["text"] == REND.texte_initial(a.proposee)
    assert _boutons(a.ecran) == ["Review order", "Reject"]
    assert a.presser(AC.APPROUVER)["verdict"] == AC.CONFIRMATION_DEMANDEE


# ============================================================================
# CE QUI EST DIT, ET CE QUI NE L'EST JAMAIS
# ============================================================================

def test_every_short_reply_is_english(tmp_path):
    """Réponses définies UNE fois, dans le validateur, et en anglais."""
    a = _Attelage(tmp_path)
    reponses = [a.presser(AC.CONFIRMER)["reponse"],
                a.presser(AC.APPROUVER, from_id=9999)["reponse"],
                a.presser(AC.APPROUVER)["reponse"]]
    for texte in reponses:
        assert texte.isascii(), texte
    assert "Confirm to approve." in reponses


def test_nothing_suggests_an_order_moved(tmp_path):
    a = _Attelage(tmp_path)
    a.presser(AC.APPROUVER)
    resultat = a.presser(AC.CONFIRMER)
    textes = [a.ecran["text"], resultat["reponse"],
              REND.texte_alerte(a.proposee)]
    for texte in textes:
        for mot in MOTS_D_ORDRE:
            assert mot not in texte.lower(), (mot, texte)


def test_a_responder_without_its_parts_is_refused(tmp_path):
    a = _Attelage(tmp_path)
    for pieces in ((None, a.decideur, a.emetteur),
                   (a.double, None, a.emetteur),
                   (a.double, a.decideur, None)):
        with pytest.raises(ExecutionRefusal, match="répondeur sans"):
            Repondeur(*pieces, jeton=JETON, chat=CHAT, admis=ADMIS,
                      intentions_path=a.proposeur.path, now=lambda: NB)


def test_the_responder_imports_nothing_forbidden(tmp_path):
    """Aucun module d'ordre, de transport Hyperliquid, de runner, de SDK, de
    sûreté ni de câblage (précision « primitives durables seules »)."""
    import subprocess
    import sys

    interdits = ("hl_transport", "wiring", "safety", "probe", "hyperliquid",
                 "eth_account", "runner")
    code = ("import importlib, sys;"
            "importlib.import_module("
            "'openinterests.research.machine.l4.reponse');"
            f"print([m for m in sys.modules if any(x in m for x in "
            f"{interdits!r})])")
    sortie = subprocess.run([sys.executable, "-B", "-c", code],
                            capture_output=True, text=True, check=True)
    assert sortie.stdout.strip() == "[]", sortie.stdout


# ============================================================================
# CONSTATS DU GATE QA (#495) — écrits ROUGES avant d'être corrigés
# ============================================================================

def test_a_resumption_that_cannot_reach_the_service_names_its_failures(tmp_path):
    """« Rien à rattraper » et « rattrapage cassé » ne se confondent pas.

    Constat du gate : la reprise avalait ses échecs et rendait des listes
    vides, identiques au cas nominal — un agrégateur muet, sur le mécanisme
    même qui doit rattraper les écrans en retard.
    """
    a = _Attelage(tmp_path, pannes={
        "answer_callback_query": "service indisponible",
        "edit_message_text": "service indisponible à la reprise"})
    a.presser(AC.REFUSER)
    compte = a.nouveau_repondeur().reprendre()
    assert compte["affichées"] == []
    assert [e["intention_id"] for e in compte["échecs"]] == [
        a.proposee["intention_id"]]
    assert "indisponible" in compte["échecs"][0]["raison"]


def test_a_resumption_with_nothing_to_catch_up_reports_no_failure(tmp_path):
    """Le cas nominal vide reste distinguable : aucun échec nommé."""
    a = _Attelage(tmp_path)
    a.presser(AC.REFUSER)
    compte = a.nouveau_repondeur().reprendre()
    assert compte["échecs"] == []


def test_a_programming_error_after_publication_is_not_a_late_display(tmp_path):
    """L'étiquette « affichage en retard » ne couvre QUE les pannes du
    service. Une erreur de programmation remonte : aucune reprise ne la
    corrigerait, et la ranger parmi les cas gérés la cacherait.

    Constat du gate. La décision, elle, reste durable et publiée.
    """
    a = _Attelage(tmp_path)

    def transport_casse(*args, **kwargs):
        raise TypeError("signature du transport erronée")

    a.double.answer_callback_query = transport_casse
    with pytest.raises(TypeError, match="signature"):
        a.presser(AC.REFUSER)
    assert a.evenements(a.decideur.path) == ["refusée", "publiée"]


def test_a_rearming_that_cannot_reach_the_service_names_its_failure(tmp_path):
    """Même règle pour une proposition vivante : un réarmement impossible
    est nommé, jamais confondu avec « rien à réarmer »."""
    a = _Attelage(tmp_path)
    a.presser(AC.APPROUVER)

    def panne(*args, **kwargs):
        raise PanneTelegram("service indisponible à la reprise")

    a.double.edit_message_text = panne
    compte = a.nouveau_repondeur().reprendre()
    assert compte["réarmées"] == []
    assert [e["intention_id"] for e in compte["échecs"]] == [
        a.proposee["intention_id"]]


def test_the_confirmation_says_its_effect_place_order_or_prepare_trade():
    """Arbitrage H (Vincent's grouped validation of UX-M2, 2026-11-02): the second screen's act says its effect — « Place
    order » sends the order, « Prepare trade » authorises a wait (`send_after`) that sends nothing yet."""
    from openinterests.research.machine.l4.reponse import _clavier_confirmation
    words = lambda kb: [b["text"] for b in kb["inline_keyboard"][0]]       # noqa: E731
    assert words(_clavier_confirmation("n")) == ["Place order", "Reject"]
    assert words(_clavier_confirmation("n", {"send_after": {"timeframe": "4h"}})) == ["Prepare trade", "Reject"]
