"""LE TRANSPORT TELEGRAM RÉEL — les quatre verbes, la lecture, et jamais le jeton.

Chaque verbe est joué contre un POSTeur de scène qui enregistre l'URL et
la charge : la méthode de l'API, les champs exacts, et le `result` rendu
tel quel. Aucun réseau — le scellement de `conftest` reste actif et rien
ici ne l'ouvre.
"""
from __future__ import annotations

import pytest

from openinterests.notify.telegram import API, TelegramError
from openinterests.research.machine.l4 import telegram_transport as T

JETON = "123456:jeton-de-scene"
CHAT = 4242


class Posteur:
    """Le seam de POST : enregistre, puis rend ce que la scène a déclaré."""

    def __init__(self, reponses):
        self.reponses = list(reponses)
        self.appels = []

    def __call__(self, url, payload, *, timeout=25):
        self.appels.append((url, payload, timeout))
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse


def _ok(result):
    return {"ok": True, "result": result}


def _methode(url):
    assert url.startswith(f"{API}/bot{JETON}/")
    return url.rsplit("/", 1)[1]


def test_send_message_posts_the_text_without_parse_mode_and_returns_result():
    posteur = Posteur([_ok({"message_id": 77, "chat": {"id": CHAT}})])
    rendu = T.TransportTelegram(poster=posteur).send_message(
        JETON, CHAT, "APPROVAL REQUIRED", reply_markup=None)
    assert rendu["message_id"] == 77
    url, payload, _ = posteur.appels[0]
    assert _methode(url) == "sendMessage"
    assert payload == {"chat_id": CHAT, "text": "APPROVAL REQUIRED",
                       "disable_web_page_preview": True}
    assert "parse_mode" not in payload and "reply_markup" not in payload


def test_only_a_message_that_asks_for_it_goes_out_as_html():
    """Le balisage n'existe que là où le produit paper le compose (Vincent,
    2026-09-23) ; une fiche canary part en texte nu, ses chiffres sont le
    consentement."""
    posteur = Posteur([_ok({"message_id": 1}), _ok({"message_id": 1})])
    transport = T.TransportTelegram(poster=posteur)
    transport.send_message(JETON, CHAT, "▲ <b>LONG</b>", html=True)
    transport.edit_message_text(JETON, CHAT, 1, "✓ <b>Approved</b>", html=True)
    assert [a[1]["parse_mode"] for a in posteur.appels] == ["HTML", "HTML"]
    assert [_methode(a[0]) for a in posteur.appels] == ["sendMessage",
                                                        "editMessageText"]


def test_send_message_carries_a_keyboard_when_given_one():
    clavier = {"inline_keyboard": [[{"text": "x", "callback_data": "a:n"}]]}
    posteur = Posteur([_ok({"message_id": 1})])
    T.TransportTelegram(poster=posteur).send_message(
        JETON, CHAT, "t", reply_markup=clavier)
    assert posteur.appels[0][1]["reply_markup"] == clavier


def test_edit_reply_markup_removes_a_keyboard_with_an_empty_one():
    """RETIRER UN CLAVIER se dit par un clavier vide : sans le champ, l'API
    ne change rien, et l'écran final garderait ses boutons."""
    posteur = Posteur([_ok({"message_id": 5}), _ok({"message_id": 5})])
    transport = T.TransportTelegram(poster=posteur)
    clavier = {"inline_keyboard": [[{"text": "Approve", "callback_data": "a:n"}]]}
    transport.edit_message_reply_markup(JETON, CHAT, 5, reply_markup=clavier)
    transport.edit_message_reply_markup(JETON, CHAT, 5, reply_markup=None)
    (u1, p1, _), (u2, p2, _) = posteur.appels
    assert _methode(u1) == _methode(u2) == "editMessageReplyMarkup"
    assert p1 == {"chat_id": CHAT, "message_id": 5, "reply_markup": clavier}
    assert p2 == {"chat_id": CHAT, "message_id": 5,
                  "reply_markup": {"inline_keyboard": []}}


def test_edit_text_and_answer_callback_post_the_documented_fields():
    posteur = Posteur([_ok({"message_id": 9}), _ok(True)])
    transport = T.TransportTelegram(poster=posteur)
    transport.edit_message_text(JETON, CHAT, 9, "DECISION PUBLISHED")
    transport.answer_callback_query(JETON, "q-1", "Approval recorded.",
                                    alert=True)
    (u1, p1, _), (u2, p2, _) = posteur.appels
    assert _methode(u1) == "editMessageText"
    assert p1 == {"chat_id": CHAT, "message_id": 9,
                  "text": "DECISION PUBLISHED", "disable_web_page_preview": True}
    assert _methode(u2) == "answerCallbackQuery"
    assert p2 == {"callback_query_id": "q-1", "text": "Approval recorded.",
                  "show_alert": True}


def test_reading_updates_long_polls_for_callback_queries_and_messages():
    """Messages are read for /scan only (Momentum Breakout Swing); the service
    ignores every other message."""
    appuis = [{"update_id": 10, "callback_query": {"id": "q"}}]
    posteur = Posteur([_ok(appuis), _ok([])])
    transport = T.TransportTelegram(poster=posteur)
    assert transport.lire_appuis(JETON) == appuis
    assert transport.lire_appuis(JETON, offset=11) == []
    (u1, p1, t1), (_, p2, _) = posteur.appels
    assert _methode(u1) == "getUpdates"
    assert p1 == {"timeout": T.ATTENTE_S, "allowed_updates": ["callback_query", "message"]}
    assert p2["offset"] == 11
    #: LE DÉLAI HTTP DÉPASSE LE LONG POLLING, sinon chaque attente vide
    #: serait une panne.
    assert t1 > T.ATTENTE_S


def test_a_not_ok_answer_is_a_named_failure_never_a_result():
    posteur = Posteur([{"ok": False, "description": "Bad Request: chat not found"},
                       _ok("not a list")])
    transport = T.TransportTelegram(poster=posteur)
    with pytest.raises(TelegramError, match="chat not found"):
        transport.send_message(JETON, CHAT, "t")
    with pytest.raises(TelegramError, match="did not return a list"):
        transport.lire_appuis(JETON)


def test_no_failure_ever_carries_the_token():
    """La classe de fuite que le module d'envoi ferme déjà : elle reste
    fermée ici, sur chaque verbe, y compris la réponse `ok: false`."""
    transport = T.TransportTelegram(poster=Posteur(
        [TelegramError("telegram POST failed: URLError")] * 5
        + [{"ok": False, "description": "d"}]))
    gestes = (
        lambda: transport.send_message(JETON, CHAT, "t"),
        lambda: transport.edit_message_reply_markup(JETON, CHAT, 1),
        lambda: transport.edit_message_text(JETON, CHAT, 1, "t"),
        lambda: transport.answer_callback_query(JETON, "q", "t"),
        lambda: transport.lire_appuis(JETON),
        lambda: transport.send_message(JETON, CHAT, "t"),
    )
    for geste in gestes:
        with pytest.raises(TelegramError) as info:
            geste()
        assert JETON not in str(info.value) and JETON not in repr(info.value)


def test_a_call_without_a_token_is_refused_before_any_post():
    posteur = Posteur([])
    with pytest.raises(TelegramError, match="without a token"):
        T.TransportTelegram(poster=posteur).send_message("", CHAT, "t")
    assert posteur.appels == []


def test_an_edit_without_effect_is_a_success_never_a_failure():
    """CONSTATÉ AU PREMIER PARCOURS RÉEL (2026-09-21) : l'écran final édite
    le texte — ce qui retire déjà le clavier — puis le clavier, et l'API
    répond 400 « message is not modified » à un état atteint. Une édition
    idempotente rend le message tel quel ; toute autre erreur reste une
    panne, y compris sur les deux verbes d'édition."""
    refus = {"ok": False, "description": "Bad Request: message is not modified: "
             "specified new message content and reply markup are exactly the same"}
    posteur = Posteur([refus, refus, {"ok": False, "description": "Bad Request: chat not found"}])
    transport = T.TransportTelegram(poster=posteur)
    assert transport.edit_message_text(JETON, CHAT, 9, "DECISION PUBLISHED") == {
        "message_id": 9, "unchanged": True}
    assert transport.edit_message_reply_markup(JETON, CHAT, 9) == {
        "message_id": 9, "unchanged": True}
    with pytest.raises(TelegramError, match="chat not found"):
        transport.edit_message_text(JETON, CHAT, 9, "t")
    assert [_methode(u) for u, _, _ in posteur.appels] == [
        "editMessageText", "editMessageReplyMarkup", "editMessageText"]
