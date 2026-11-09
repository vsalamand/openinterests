"""PROPOSER LE MESSAGE DANS UN ORDRE SÛR — ce que l'ordre garantit.

`MACHINE-V2.md` §2quinquies.8 point 3 *(iv)* ; brief
`docs/history/tranches/2026-09-16-proposer-dans-un-ordre-sur.md`.

Aucune connexion : le transport est une doublure STRICTE, et le scellement
réseau des scènes reste actif. Aucun jeton réel, aucun bot, aucun chat.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import (ExecutionRefusal,
                                                      client_id)
from openinterests.research.machine.l4 import emission as EM
from openinterests.research.machine.l4 import intention as I
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.l4.proposal import Proposer
from tests.l4_telegram_double import (AppelNonDeclare, PanneTelegram,
                                      TelegramDouble)

JETON, CHAT = "jeton-de-doublure", 2002
STRATEGIE, COIN, FRONTIERE = "driver-ema-v1", "BTC", 7
NB, NA = "2026-09-16T08:12:00Z", "2026-09-16T08:22:00Z"


def _fiche(**change) -> dict:
    """Une fiche scellée dont le cloid est celui que l'exécuteur enverrait."""
    brute = {
        "account": "0x" + "c2" * 20,
        "cloid": client_id(STRATEGIE, COIN, FRONTIERE, "open"),
        "coin": COIN, "exposure_after": "estimation : 48.24 USDC",
        "expected_return": "NON DÉFINI",
        "fees": "2 × taker 0,045 % au barème du 2026-08-31",
        "funded_capital": 50.0,
        "funding": "taux lu 0,0012 %/h, daté 2026-09-16T07:00:00Z",
        "hash": "", "intention_id": "canary-testnet-2026-09-16-01-1",
        "limit_px": 60300.5, "network": "testnet",
        "not_after": NA, "not_before": NB, "notional_estimate": 48.24,
        "objective": "AUCUN OBJECTIF FIXE", "order_type": "limit_ioc",
        "quantity": 0.0008, "reason": "étape du plan : ouverture du canary",
        "risk_to_stop": "0.20 USDC — au déclenchement, fill non garanti",
        "side": "buy",
        "stop_rule": "2 % du prix exécuté, dimensionné sur la position relue",
        "unbounded_residual": "LONG à L = 1 : borné par le notionnel",
    }
    brute.update(change)
    brute["hash"] = ""
    return I.sealed(brute)


def _attelage(tmp_path, **pannes):
    """Un émetteur complet : doublure stricte, écrivain réel, registre réel."""
    double = TelegramDouble(jeton=JETON, chat=CHAT, pannes=pannes or None)
    proposeur = Proposer(tmp_path / "intentions.jsonl", strategy_id=STRATEGIE)
    return double, proposeur, EM.Emetteur(double, proposeur,
                                          jeton=JETON, chat=CHAT)


def _lignes(proposeur) -> list:
    #: `list(...)` : le registre rend un TUPLE de lignes, et comparer un
    #: tuple à une liste échoue sur une égalité que rien ne signale.
    return list(R.read(proposeur.path)["lines"])


# ============================================================================
# L'ORDRE DES TROIS GESTES
# ============================================================================

def test_the_first_message_carries_no_keyboard(tmp_path):
    """Rien n'est actionnable tant que le registre ignore quel message
    affiche quoi. Le clavier vient APRÈS l'enregistrement."""
    double, _, emetteur = _attelage(tmp_path)
    envois = []
    vrai = double.send_message

    def espion(jeton, chat, texte, *, reply_markup=None, **reste):
        envois.append(reply_markup)
        return vrai(jeton, chat, texte, reply_markup=reply_markup, **reste)

    double.send_message = espion
    emetteur.proposer(_fiche(), boundary=FRONTIERE, strategy_id=STRATEGIE)
    assert envois == [None], envois


def test_the_durable_line_carries_the_message_id_the_service_returned(tmp_path):
    """La condition (iv) compare un clic au `message_id` ENREGISTRÉ : il
    doit donc être celui que le service a réellement rendu."""
    double, proposeur, emetteur = _attelage(tmp_path)
    proposee = emetteur.proposer(_fiche(), boundary=FRONTIERE,
                                 strategy_id=STRATEGIE)
    (envoye,) = list(double.envoyes)
    assert proposee["message_id"] == envoye
    assert _lignes(proposeur)[-1]["message_id"] == envoye


def test_the_keyboard_is_posted_on_that_message_without_a_second_send(tmp_path):
    """Un second envoi créerait un message que le registre ne connaît pas."""
    double, _, emetteur = _attelage(tmp_path)
    proposee = emetteur.proposer(_fiche(), boundary=FRONTIERE,
                                 strategy_id=STRATEGIE)
    assert double.appels.count("send_message") == 1
    assert double.appels.count("edit_message_reply_markup") == 1
    clavier = double.envoyes[proposee["message_id"]]["reply_markup"]
    libelles = [b["text"] for b in clavier["inline_keyboard"][0]]
    donnees = [b["callback_data"] for b in clavier["inline_keyboard"][0]]
    assert libelles == ["Review order", "Reject"]
    assert donnees == [f"a:{proposee['nonce']}", f"r:{proposee['nonce']}"]


def test_re_arming_the_keyboard_sends_nothing_new(tmp_path):
    """La reprise repose le clavier sur le MÊME message : idempotent."""
    double, _, emetteur = _attelage(tmp_path)
    proposee = emetteur.proposer(_fiche(), boundary=FRONTIERE,
                                 strategy_id=STRATEGIE)
    avant = dict(double.envoyes[proposee["message_id"]])
    emetteur.armer(proposee)
    assert double.appels.count("send_message") == 1
    assert double.envoyes[proposee["message_id"]] == avant


# ============================================================================
# CE QUI REFUSE AVANT TOUT ENVOI
# ============================================================================

@pytest.mark.parametrize("strategie", [None, "", 7])
def test_a_missing_strategy_refuses_before_anything_is_sent(tmp_path,
                                                            strategie):
    double, proposeur, emetteur = _attelage(tmp_path)
    with pytest.raises(ExecutionRefusal, match="[Ss]tratégie"):
        emetteur.proposer(_fiche(), boundary=FRONTIERE,
                          strategy_id=strategie)
    assert double.envoyes == {}
    assert _lignes(proposeur) == []


def test_a_fiche_that_cannot_be_shown_entirely_refuses_before_sending(tmp_path):
    """Le rendu refuse, donc rien ne part : la fiche se corrige à la
    source, jamais à l'écran."""
    double, proposeur, emetteur = _attelage(tmp_path)
    incomplete = dict(_fiche())
    incomplete["reason"] = None
    with pytest.raises(ExecutionRefusal, match="proposition sans"):
        emetteur.proposer(incomplete, boundary=FRONTIERE,
                          strategy_id=STRATEGIE)
    assert double.envoyes == {}
    assert _lignes(proposeur) == []


def test_a_render_longer_than_one_message_refuses_before_sending(tmp_path):
    double, proposeur, emetteur = _attelage(tmp_path)
    longue = _fiche(reason="x" * 5000)
    with pytest.raises(ExecutionRefusal, match="rien n'est affiché"):
        emetteur.proposer(longue, boundary=FRONTIERE, strategy_id=STRATEGIE)
    assert double.envoyes == {}
    assert _lignes(proposeur) == []


def test_an_emitter_without_transport_is_refused(tmp_path):
    _, proposeur, _ = _attelage(tmp_path)
    with pytest.raises(ExecutionRefusal, match="transport"):
        EM.Emetteur(None, proposeur, jeton=JETON, chat=CHAT)


def test_an_emitter_without_writer_rearms_but_never_proposes(tmp_path):
    """LE SERVICE D'APPROBATION repose des claviers à la reprise sans être
    l'écrivain d'`intentions.jsonl` : un émetteur sans écrivain arme, et
    refuse nommément de proposer — aucun envoi, aucune ligne."""
    double, proposeur, emetteur = _attelage(tmp_path)
    proposee = emetteur.proposer(_fiche(), boundary=FRONTIERE,
                                 strategy_id=STRATEGIE)
    rearmeur = EM.Emetteur(double, None, jeton=JETON, chat=CHAT)
    rearmeur.armer(proposee)
    assert double.envoyes[proposee["message_id"]]["reply_markup"] == (
        EM._clavier(proposee["nonce"]))
    envoyes = len(double.envoyes)
    with pytest.raises(ExecutionRefusal, match="sans écrivain"):
        rearmeur.proposer(_fiche(intention_id="autre"), boundary=FRONTIERE,
                          strategy_id=STRATEGIE)
    assert len(double.envoyes) == envoyes
    assert sum(l.get("event") == "proposée"
               for l in R.read(proposeur.path)["lines"]) == 1


# ============================================================================
# LE MESSAGE ORPHELIN — `void`, et aucune ligne
# ============================================================================

def test_a_proposal_refused_after_the_send_leaves_a_void_message(tmp_path):
    """LE SEUL CAS où un message existe sans ligne durable. L'identifiant
    est déjà pris : l'écrivain refuse SOUS SON VERROU, donc après l'envoi."""
    double, proposeur, emetteur = _attelage(tmp_path)
    emetteur.proposer(_fiche(), boundary=FRONTIERE, strategy_id=STRATEGIE)
    avant = len(_lignes(proposeur))
    with pytest.raises(ExecutionRefusal, match="déjà utilisé"):
        emetteur.proposer(_fiche(), boundary=FRONTIERE, strategy_id=STRATEGIE)
    dernier = max(double.envoyes)
    assert double.envoyes[dernier]["text"] == EM.VOID
    assert double.envoyes[dernier]["reply_markup"] is None
    assert len(_lignes(proposeur)) == avant


def test_the_void_mark_never_invents_a_line_when_it_fails(tmp_path):
    """Si même l'édition échoue, la cause réelle remonte inchangée et le
    registre ne bouge pas d'un octet."""
    double, proposeur, emetteur = _attelage(
        tmp_path, edit_message_text="service indisponible")
    emetteur.proposer(_fiche(), boundary=FRONTIERE, strategy_id=STRATEGIE)
    avant = len(_lignes(proposeur))
    with pytest.raises(ExecutionRefusal, match="déjà utilisé"):
        emetteur.proposer(_fiche(), boundary=FRONTIERE, strategy_id=STRATEGIE)
    assert len(_lignes(proposeur)) == avant


def test_a_line_carrying_another_strategy_voids_the_message(tmp_path):
    """L'écran aurait montré une stratégie que la ligne durable ne porte
    pas : le message ne vaut rien."""
    double, proposeur, emetteur = _attelage(tmp_path)
    with pytest.raises(ExecutionRefusal, match="stratégie"):
        emetteur.proposer(_fiche(), boundary=FRONTIERE,
                          strategy_id="une-autre-strategie")
    dernier = max(double.envoyes)
    assert double.envoyes[dernier]["text"] == EM.VOID


@pytest.mark.parametrize("rendu", [{}, {"message_id": None},
                                   {"message_id": 0}, {"message_id": -3},
                                   {"message_id": True}, {"message_id": "12"},
                                   "pas un objet"])
def test_an_unusable_message_id_is_never_proposed(tmp_path, rendu):
    """On ne sait pas désigner ce qui a été affiché : rien ne s'enregistre."""
    double, proposeur, emetteur = _attelage(tmp_path)
    double.send_message = lambda *a, **k: rendu
    with pytest.raises(ExecutionRefusal, match="identifiant de message"):
        emetteur.proposer(_fiche(), boundary=FRONTIERE, strategy_id=STRATEGIE)
    assert _lignes(proposeur) == []


# ============================================================================
# L'ÉCHEC DU CLAVIER LAISSE UNE PROPOSITION SANS BOUTON
# ============================================================================

def test_a_keyboard_failure_leaves_a_valid_proposal_without_buttons(tmp_path):
    """Aucun bouton n'existe, donc aucun clic ne peut naître — et la
    reprise pourra reposer le clavier sur ce même message."""
    double, proposeur, emetteur = _attelage(
        tmp_path, edit_message_reply_markup="service indisponible")
    with pytest.raises(PanneTelegram):
        emetteur.proposer(_fiche(), boundary=FRONTIERE, strategy_id=STRATEGIE)
    ligne = _lignes(proposeur)[-1]
    assert ligne["event"] == "proposée"
    assert double.envoyes[ligne["message_id"]]["reply_markup"] is None
    emetteur.armer(ligne)
    assert double.envoyes[ligne["message_id"]]["reply_markup"] is not None


@pytest.mark.parametrize("proposee", [
    {"nonce": "", "message_id": 1001}, {"message_id": 1001},
    {"nonce": "n-1"}, {"nonce": "n-1", "message_id": 0},
    {"nonce": "n-1", "message_id": True},
])
def test_arming_refuses_a_proposal_it_cannot_designate(tmp_path, proposee):
    _, _, emetteur = _attelage(tmp_path)
    with pytest.raises(ExecutionRefusal, match="nonce|message_id"):
        emetteur.armer(proposee)


# ============================================================================
# LA DOUBLURE EST STRICTE, ET L'ÉMETTEUR N'OUVRE RIEN
# ============================================================================

def test_the_double_refuses_anything_undeclared(tmp_path):
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    envoye = double.send_message(JETON, CHAT, "texte")["message_id"]
    with pytest.raises(AppelNonDeclare, match="jeton"):
        double.send_message("autre-jeton", CHAT, "texte")
    with pytest.raises(AppelNonDeclare, match="chat"):
        double.send_message(JETON, 999, "texte")
    with pytest.raises(AppelNonDeclare, match="jamais envoyé"):
        double.edit_message_text(JETON, CHAT, envoye + 1, "texte")
    with pytest.raises(AppelNonDeclare, match="appel non déclaré"):
        double.forward_message()
    #: `delete_message` EXISTE depuis le 2026-09-24 (l'écran d'approbation
    #: quitte le fil) — et il refuse comme les autres ce qui n'a pas été
    #: envoyé par ce double.
    with pytest.raises(AppelNonDeclare, match="jamais envoyé"):
        double.delete_message(JETON, CHAT, envoye + 1)
    assert double.delete_message(JETON, CHAT, envoye) == {"ok": True}
    with pytest.raises(AppelNonDeclare, match="jamais envoyé"):
        double.edit_message_text(JETON, CHAT, envoye, "texte")
    assert set(double.VERBES) == {"send_message", "edit_message_reply_markup",
                                  "edit_message_text",
                                  "answer_callback_query", "send_photo"}
    #: LA PHOTO D'UNE CARTE (2026-10-04) : un fichier qui existe, une légende
    #: de 1 024 caractères au plus — comme le vrai service.
    with pytest.raises(AppelNonDeclare, match="absent"):
        double.send_photo(JETON, CHAT, tmp_path / "absent.png", "légende")
    image = tmp_path / "carte.png"
    image.write_bytes(b"\x89PNG")
    with pytest.raises(AppelNonDeclare, match="1 024"):
        double.send_photo(JETON, CHAT, image, "x" * 1025)
    photo = double.send_photo(JETON, CHAT, image, "légende")["message_id"]
    double.edit_message_text(JETON, CHAT, photo, "nouvelle légende")
    assert double.envoyes[photo]["text"] == "nouvelle légende"
    with pytest.raises(AppelNonDeclare, match="1 024"):
        double.edit_message_text(JETON, CHAT, photo, "x" * 1025)


def test_the_emitter_opens_no_connection(tmp_path):
    """Le transport est FOURNI : aucun module d'ordre, de transport
    Hyperliquid, de runner, de SDK, de sûreté ni de câblage dans la
    clôture d'import de l'émetteur.

    CE QUI EST ATTENDU, ET NOMMÉ : `urllib` y figure, parce que le rendu
    lit sa borne dans le module d'envoi — « la borne est lue, jamais
    recopiée » (#492) — et que ce module importe `urllib` à son
    chargement. L'émetteur, lui, n'en appelle rien : il ne connaît que le
    transport qu'on lui donne, ce que prouvent les scènes ci-dessus, où
    une doublure stricte refuse tout appel non déclaré.
    """
    import subprocess
    import sys

    interdits = ("hl_transport", "wiring", "safety", "probe", "hyperliquid",
                 "eth_account", "runner")
    code = ("import importlib, sys;"
            "importlib.import_module("
            "'openinterests.research.machine.l4.emission');"
            f"print([m for m in sys.modules if any(x in m for x in "
            f"{interdits!r})])")
    sortie = subprocess.run([sys.executable, "-B", "-c", code],
                            capture_output=True, text=True, check=True)
    assert sortie.stdout.strip() == "[]", sortie.stdout


def test_the_real_transport_edits_a_photo_s_caption_and_uploads_a_card(tmp_path):
    """The Bot API refuses to edit the text of a photo: the transport then
    edits its caption — every path that edits a card stays a text edit. A
    photo is uploaded with its caption, its markup and HTML."""
    from openinterests.research.machine.l4 import telegram_transport as TT
    calls = []

    def poster(url, payload, timeout=25):
        calls.append((url.rsplit("/", 1)[1], payload))
        if url.endswith("editMessageText"):
            return {"ok": False, "description": "Bad Request: " + TT.SANS_TEXTE}
        return {"ok": True, "result": {"message_id": payload["message_id"]}}

    uploads = []

    def televerseur(url, champs, fichier, timeout=30):
        uploads.append((url.rsplit("/", 1)[1], champs, fichier[:2]))
        return {"ok": True, "result": {"message_id": 7}}
    t = TT.TransportTelegram(poster=poster, televerseur=televerseur)
    assert t.edit_message_text("jeton", 1, 5, "<b>x</b>", html=True)["message_id"] == 5
    assert [c[0] for c in calls] == ["editMessageText", "editMessageCaption"]
    assert calls[1][1] == {"chat_id": 1, "message_id": 5, "caption": "<b>x</b>", "parse_mode": "HTML"}
    image = tmp_path / "c.png"
    image.write_bytes(b"\x89PNG")
    assert t.send_photo("jeton", 1, image, "card", reply_markup={"inline_keyboard": []},
                        html=True) == {"message_id": 7}
    [(method, champs, fichier)] = uploads
    assert method == "sendPhoto" and fichier == ("photo", "c.png")
    assert champs == {"chat_id": "1", "caption": "card", "parse_mode": "HTML",
                      "reply_markup": '{"inline_keyboard": []}'}
    with pytest.raises(TT.TelegramError, match="over 1024"):
        t.send_photo("jeton", 1, image, "x" * 1025)
