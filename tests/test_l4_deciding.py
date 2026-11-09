"""ENREGISTRER ET PUBLIER LA DÉCISION D'UN APPUI ACCEPTÉ — une seule fois.

`MACHINE-V2.md` §2quinquies.8 point 3 et §2quinquies.5.2. Brief :
`docs/history/tranches/2026-09-16-enregistrer-et-publier-la-decision.md`.

Registres réels ; la doublure de `fsync` est STRICTE — elle déclare ce
qu'elle fait. Aucun Telegram : ce module ne parle à personne.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine import execution
from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import approval_click as AC
from openinterests.research.machine.l4 import deciding as DEC
from openinterests.research.machine.l4 import publication as P
from openinterests.research.machine.l4 import registry as R
from tests.l4_fs_double import LEVE, FsyncDouble
from tests.test_l4_publication import QUAND, REFERENCE, _journal, _publiees

TARD = "2099-01-01T00:00:00Z"


def _proposition(**change) -> dict:
    ligne = {"intention_id": REFERENCE["intention_id"],
             "nonce": REFERENCE["nonce"],
             "not_before": REFERENCE["not_before"],
             "not_after": REFERENCE["not_after"]}
    ligne.update(change)
    return ligne


def _verdict(verdict=AC.DECISION_APPROUVEE, proposition=None, **change) -> dict:
    ligne = {"verdict": verdict, "condition": None, "reponse": "peu importe",
             "intention_id": REFERENCE["intention_id"],
             "nonce": REFERENCE["nonce"],
             "proposition": _proposition() if proposition is None else proposition}
    ligne.update(change)
    return ligne


def _decideur(tmp_path, quand=QUAND) -> DEC.Decideur:
    return DEC.Decideur(_journal(tmp_path), now=lambda: quand)


def _lignes(chemin, *evenements) -> list:
    return [l for l in R.read(chemin)["lines"] if l.get("event") in evenements]


def _octets(chemin) -> bytes:
    return chemin.read_bytes() if chemin.exists() else b""


# ============================================================================
# LE CHEMIN NOMINAL — une décision durable, et une seule
# ============================================================================

@pytest.mark.parametrize("verdict,evenement",
                         [(AC.DECISION_APPROUVEE, "approuvée"),
                          (AC.DECISION_REFUSEE, "refusée")],
                         ids=["approbation", "refus"])
def test_an_accepted_press_becomes_a_published_decision(tmp_path, verdict,
                                                        evenement):
    decideur = _decideur(tmp_path)
    try:
        rendu = decideur.enregistrer(_verdict(verdict))
    finally:
        decideur.close()
    assert rendu["decision"]["event"] == evenement
    assert _lignes(decideur.path, evenement) == [rendu["decision"]]
    assert P.publication_concordante(R.read(decideur.path)["lines"],
                                     rendu["decision"]) == rendu["publication"]


def test_the_nonce_and_window_come_from_the_proposal_not_the_verdict(tmp_path):
    """SANS CE TEST, un appelant substituerait le nonce ou la fenêtre — le
    défaut de #467, une fois de plus, mais une étape plus tôt."""
    decideur = _decideur(tmp_path)
    try:
        decideur.enregistrer(_verdict(nonce="NONCE-INVENTE",
                                      not_after="2099-01-01T00:00:00Z"))
    finally:
        decideur.close()
    ecrite = _lignes(decideur.path, "approuvée")[0]
    assert ecrite["nonce"] == REFERENCE["nonce"]
    assert ecrite["not_after"] == REFERENCE["not_after"]
    assert "NONCE-INVENTE" not in decideur.path.read_text(encoding="utf-8")


# ============================================================================
# CE QUI N'ÉCRIT RIEN — et le registre ne bouge pas d'un octet
# ============================================================================

RIEN = (
    ("confirmation-demandee", _verdict(AC.CONFIRMATION_DEMANDEE), "appui accepté"),
    ("refus-des-conditions", _verdict(AC.REFUSE), "appui accepté"),
    ("verdict-informe", {"verdict": AC.DECISION_APPROUVEE}, "sans la proposition"),
    ("proposition-incomplete",
     _verdict(proposition={k: v for k, v in _proposition().items()
                           if k != "not_after"}), "proposition sans"),
)


@pytest.mark.parametrize("verdict,motif", [(v, m) for _i, v, m in RIEN],
                         ids=[i for i, _v, _m in RIEN])
def test_what_is_not_an_accepted_press_writes_nothing(tmp_path, verdict, motif):
    decideur = _decideur(tmp_path)
    avant = _octets(decideur.path)
    try:
        with pytest.raises(ExecutionRefusal, match=motif):
            decideur.enregistrer(verdict)
    finally:
        decideur.close()
    assert _octets(decideur.path) == avant


@pytest.mark.parametrize("champ", ["intention_id", "nonce", "not_before",
                                   "not_after"])
def test_a_field_explicitly_null_is_not_a_field(tmp_path, champ):
    """UNE CLÉ PRÉSENTE ET NULLE PASSAIT le contrôle des champs obligatoires,
    qui juge l'ABSENCE : une décision au nonce nul était écrite puis publiée,
    et plus aucun bouton ne la désignait. Constaté par la relecture, reproduit,
    fermé."""
    decideur = _decideur(tmp_path)
    avant = _octets(decideur.path)
    try:
        with pytest.raises(ExecutionRefusal, match="vaut None"):
            decideur.enregistrer(_verdict(proposition=_proposition(**{champ: None})))
    finally:
        decideur.close()
    assert _octets(decideur.path) == avant


def test_one_decision_per_intention_never_rewritten(tmp_path):
    decideur = _decideur(tmp_path)
    try:
        decideur.enregistrer(_verdict())
        avant = _octets(decideur.path)
        with pytest.raises(ExecutionRefusal, match="une décision par intention"):
            decideur.enregistrer(_verdict(AC.DECISION_REFUSEE))
        assert _octets(decideur.path) == avant
    finally:
        decideur.close()
    assert len(_lignes(decideur.path, "approuvée", "refusée")) == 1


def test_a_registry_that_is_not_intact_writes_nothing(tmp_path):
    chemin = _journal(tmp_path)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(b'{"event": "approu')
    decideur = _decideur(tmp_path)
    avant = _octets(chemin)
    try:
        with pytest.raises(ExecutionRefusal, match="registre des décisions"):
            decideur.enregistrer(_verdict())
    finally:
        decideur.close()
    assert _octets(chemin) == avant


# ============================================================================
# LA REPRISE — même procédure, jamais de republication
# ============================================================================

def _decision_non_publiee(tmp_path, **change) -> dict:
    """Écrit une décision SANS la publier — l'état que laisse une panne
    entre l'écriture et la synchronisation."""
    publieur = P.Publisher(_journal(tmp_path), now=lambda: QUAND)
    try:
        return publieur.decide({**REFERENCE, **change})
    finally:
        publieur.close()


def test_the_resumption_publishes_a_decision_still_in_its_window(tmp_path):
    ecrite = _decision_non_publiee(tmp_path)
    decideur = _decideur(tmp_path)
    try:
        reprises = decideur.reprendre()
    finally:
        decideur.close()
    assert reprises["expirées"] == []
    assert len(reprises["publiées"]) == 1
    assert P.publication_concordante(R.read(decideur.path)["lines"], ecrite) \
        == reprises["publiées"][0]


def test_outside_its_window_the_resumption_publishes_nothing(tmp_path):
    _decision_non_publiee(tmp_path)
    decideur = _decideur(tmp_path, quand=TARD)
    avant = _octets(decideur.path)
    try:
        rendu = decideur.reprendre()
    finally:
        decideur.close()
    assert rendu["publiées"] == []
    #: NOMMÉE, PAS ÉCRITE : une approbation expirée avant publication ne se
    #: découvre pas par le silence, et n'ajoute aucune ligne au registre.
    assert [l["intention_id"] for l in rendu["expirées"]] == [REFERENCE["intention_id"]]
    assert _octets(decideur.path) == avant


def test_an_already_published_decision_is_never_published_twice(tmp_path):
    decideur = _decideur(tmp_path)
    try:
        decideur.enregistrer(_verdict())
        avant = _octets(decideur.path)
        assert decideur.reprendre() == {"publiées": [], "expirées": []}
    finally:
        decideur.close()
    assert _octets(decideur.path) == avant
    assert len(_publiees(decideur.path)) == 1


def _forger(tmp_path, ligne: dict) -> None:
    """Écrit une ligne TELLE QUELLE dans le registre — ce que le récepteur
    n'écrirait jamais, et que le modèle de panne l'oblige pourtant à lire."""
    ecrivain = R.Writer(_journal(tmp_path))
    try:
        ecrivain.append(ligne)
    finally:
        ecrivain.close()


def test_a_publication_of_another_intention_attests_nothing(tmp_path):
    """LES TROIS FAITS ENSEMBLE — même intention, même nonce, même empreinte.

    Dans un registre honnête, le nonce et l'empreinte suffisent à désigner
    l'acte : le lien à l'intention n'est jamais exercé. Ici une ligne
    `publiée` forgée porte le nonce ET l'empreinte de la décision, sous une
    AUTRE intention : elle n'atteste rien, et la reprise publie vraiment.
    """
    ecrite = _decision_non_publiee(tmp_path)
    _forger(tmp_path, {"event": "publiée", "intention_id": "canary-autre",
                       "nonce": ecrite["nonce"],
                       "decision_sha256": ecrite["sha"]})
    lignes = R.read(_journal(tmp_path))["lines"]
    assert P.publication_concordante(lignes, ecrite) is None
    decideur = _decideur(tmp_path)
    try:
        reprises = decideur.reprendre()
    finally:
        decideur.close()
    assert reprises["expirées"] == []
    assert [l["intention_id"] for l in reprises["publiées"]] == [ecrite["intention_id"]]


def test_the_resumption_never_takes_a_published_line_for_a_decision(tmp_path):
    """Une ligne `publiée` forgée qui porte une fenêtre ne devient pas une
    décision à publier : la reprise ne regarde que les décisions. Sans cette
    scène, la garde n'était écartée que par l'absence de fenêtre."""
    _forger(tmp_path, {"event": "publiée",
                       "intention_id": REFERENCE["intention_id"],
                       "nonce": REFERENCE["nonce"],
                       "decision_sha256": "empreinte-forgée",
                       "not_before": REFERENCE["not_before"],
                       "not_after": REFERENCE["not_after"]})
    chemin = _journal(tmp_path)
    avant = _octets(chemin)
    decideur = _decideur(tmp_path)
    try:
        assert decideur.reprendre() == {"publiées": [], "expirées": []}
    finally:
        decideur.close()
    assert _octets(chemin) == avant


def test_a_failing_preliminary_sync_leaves_no_published_line(tmp_path,
                                                             monkeypatch):
    """La décision est visible, pas durable : aucune `publiée`, et le
    décideur est brisé — le runner attend, l'intention expire.

    La panne est posée APRÈS l'écriture de la décision : l'écriture elle
    aussi synchronise, et un double posé plus tôt ferait échouer l'étape
    précédente au lieu de celle que la scène vise.
    """
    _decision_non_publiee(tmp_path)
    decideur = _decideur(tmp_path)
    monkeypatch.setattr(execution.os, "fsync", FsyncDouble(LEVE))
    try:
        with pytest.raises(ExecutionRefusal,
                           match="aucune `publiée` n'a été tentée"):
            decideur.reprendre()
        monkeypatch.undo()
        assert _publiees(decideur.path) == []
        assert _lignes(decideur.path, "approuvée")
        assert decideur.broken
    finally:
        decideur._publieur._writer.close()
