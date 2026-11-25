"""JUGER UN APPUI TELEGRAM — les six conditions, dans l'ordre, sans rien écrire.

`MACHINE-V2.md` §2quinquies.8 point 3. Brief :
`docs/history/tranches/2026-09-15-juger-un-appui.md`.

Aucun double : des appuis sont des dictionnaires, les registres de vrais
fichiers lus par `registry.read`. Identités de DOUBLURE, jamais un vrai
identifiant Telegram.
"""
from __future__ import annotations

import pytest

from openinterests.execution.l4 import approval_click as AC
from openinterests.execution.l4 import registry
from tests.test_l4_consumable import NA, NB, _chemins, _ecrire_intentions
from tests.test_l4_restart_expiry import ID, _proposee

#: Identités de doublure — aucune n'est un vrai compte.
ADMIS = {"from_id": 1001, "chat_id": 2002}
NONCE = "nonce-de-doublure"
MESSAGE = 77
#: La borne basse est INCLUSE ; un instant juste avant, un juste après.
AVANT, DEDANS, APRES = "2026-09-14T23:59:59Z", NB, "2026-09-16T00:00:00Z"


def _proposition(**change) -> dict:
    ligne = {**_proposee(), "nonce": NONCE, "message_id": MESSAGE}
    ligne.update(change)
    return ligne


def _appui(geste=AC.APPROUVER, *, from_id=1001, chat_id=2002, message_id=MESSAGE,
           nonce=NONCE) -> dict:
    return {"from": {"id": from_id}, "data": AC.callback_data(geste, nonce),
            "message": {"message_id": message_id, "chat": {"id": chat_id}}}


def _juger(tmp_path, appui, *, intentions=None, decisions=(), maintenant=DEDANS,
           premiers=frozenset(), admis=ADMIS) -> dict:
    chemin_i, chemin_d = _chemins(tmp_path)
    _ecrire_intentions(chemin_i, *(intentions if intentions is not None
                                   else [_proposition()]))
    _ecrire_intentions(chemin_d, *decisions)
    avant = (chemin_i.read_bytes(), chemin_d.read_bytes())
    verdict = AC.juger_appui(appui, admis=admis, intentions=registry.read(chemin_i),
                             decisions=registry.read(chemin_d),
                             maintenant=maintenant, premiers_appuis=premiers)
    assert (chemin_i.read_bytes(), chemin_d.read_bytes()) == avant
    return verdict


# ============================================================================
# LE CONTRÔLE — les trois gestes acceptés quand les six conditions tiennent
# ============================================================================

def test_a_first_approval_press_only_asks_for_confirmation(tmp_path):
    verdict = _juger(tmp_path, _appui(AC.APPROUVER))
    assert (verdict["verdict"], verdict["intention_id"]) == (
        AC.CONFIRMATION_DEMANDEE, ID)


def test_a_confirmation_after_the_first_press_approves(tmp_path):
    verdict = _juger(tmp_path, _appui(AC.CONFIRMER),
                     premiers=frozenset({(NONCE, 1001)}))
    assert verdict["verdict"] == AC.DECISION_APPROUVEE
    assert verdict["proposition"]["nonce"] == NONCE


def test_a_refusal_needs_no_confirmation(tmp_path):
    assert _juger(tmp_path, _appui(AC.REFUSER))["verdict"] == AC.DECISION_REFUSEE


def test_the_upper_window_bound_is_included(tmp_path):
    assert _juger(tmp_path, _appui(AC.REFUSER), maintenant=NA)["verdict"] == (
        AC.DECISION_REFUSEE)


# ============================================================================
# CHAQUE CONDITION ALTÉRÉE SEULE → REFUS NOMMÉ, AUCUNE LIGNE
# ============================================================================

ALTERATIONS = (
    ("identite-inconnue", dict(appui=_appui(from_id=9999)), "identite"),
    #: `True == 1` en Python : un identifiant booléen ne doit JAMAIS passer
    #: pour l'identité admise 1.
    ("identite-booleenne", dict(appui=_appui(from_id=True),
                                admis={**ADMIS, "from_id": 1}), "identite"),
    ("autre-chat", dict(appui=_appui(chat_id=9999)), "chat"),
    ("nonce-inconnu", dict(appui=_appui(nonce="autre")), "intention"),
    ("geste-inconnu", dict(appui={**_appui(), "data": "x:" + NONCE}), "intention"),
    ("deja-decidee", dict(appui=_appui(), decisions=[
        {"event": "approuvée", "intention_id": ID}]), "intention"),
    ("terminee", dict(appui=_appui(), intentions=[
        _proposition(), {"event": "invalidée", "intention_id": ID}]), "intention"),
    ("message-ancien", dict(appui=_appui(message_id=MESSAGE - 1)), "message"),
    ("proposition-sans-message", dict(appui=_appui(), intentions=[
        {k: v for k, v in _proposition().items() if k != "message_id"}]), "message"),
    #: NI L'UN NI L'AUTRE N'A DE MESSAGE (campagne sur 3034d953, 2026-11-24) : `None == None` ne fait pas un message
    #: enregistré — l'appui sans message ne s'approuve pas plus que l'autre ; le cas ci-dessus ne le voyait plus.
    ("proposition-et-appui-sans-message", dict(appui=_appui(message_id=None), intentions=[
        {k: v for k, v in _proposition().items() if k != "message_id"}]), "message"),
    ("appui-tardif", dict(appui=_appui(), maintenant=APRES), "fenetre"),
    ("appui-precoce", dict(appui=_appui(), maintenant=AVANT), "fenetre"),
    ("confirmation-sans-premier-appui", dict(appui=_appui(AC.CONFIRMER)), "confirmation"),
    ("confirmation-par-un-autre", dict(appui=_appui(AC.CONFIRMER),
                                       premiers=frozenset({(NONCE, 4242)})), "confirmation"),
)


@pytest.mark.parametrize("kwargs,condition", [(k, c) for _i, k, c in ALTERATIONS],
                         ids=[i for i, _k, _c in ALTERATIONS])
def test_each_altered_condition_refuses_without_writing(tmp_path, kwargs, condition):
    kwargs = dict(kwargs)
    verdict = _juger(tmp_path, kwargs.pop("appui"), **kwargs)
    assert (verdict["verdict"], verdict["condition"]) == (AC.REFUSE, condition)
    assert verdict["reponse"]


def test_the_first_failing_condition_is_the_one_named(tmp_path):
    """Identité ET fenêtre fausses : l'identité, première, est nommée."""
    verdict = _juger(tmp_path, _appui(from_id=9999), maintenant=APRES)
    assert verdict["condition"] == "identite"


def test_an_unreadable_registry_decides_nothing(tmp_path):
    chemin_i, chemin_d = _chemins(tmp_path)
    _ecrire_intentions(chemin_i, _proposition())
    chemin_d.write_bytes(b'{"event": "appr')
    verdict = AC.juger_appui(_appui(), admis=ADMIS, intentions=registry.read(chemin_i),
                             decisions=registry.read(chemin_d), maintenant=DEDANS,
                             premiers_appuis=frozenset())
    assert (verdict["verdict"], verdict["condition"]) == (AC.REFUSE, "intention")
    #: Réponse ANGLAISE depuis le 2026-09-16 (interface entièrement en anglais).
    assert "unreadable" in verdict["reponse"]
