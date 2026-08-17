"""Le canal de livraison de la revue hebdo (Vincent, 2026-08-17 : « où
est-ce que je les reçois ? »).

Une session Claude fraîche n'a pas les jetons Telegram — ce script est
le seul pont, appelé par notify.yml avec le contenu de deploy/.notify
sur STDIN. Ce qui est asséré : le texte passe verbatim (jamais reformaté
ou tronqué), un placeholder vide/commentaires ne part jamais, et
l'absence de jetons ou une panne Telegram rendent un échec visible
plutôt qu'un succès muet.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "analysis"))
sys.path.insert(0, str(REPO / "src"))

import send_notify  # noqa: E402
from openinterests.notify import telegram  # noqa: E402


def _run(text: str, env: dict, monkeypatch) -> "tuple[int, str]":
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stdout", buf)
    rc = send_notify.main()
    return rc, buf.getvalue()


def test_the_placeholder_never_sends(monkeypatch):
    calls = []
    monkeypatch.setattr(telegram, "send_message",
                        lambda *a: calls.append(a))
    placeholder = ("# Canal de notification : ce fichier est lu par ...\n"
                  "# Vide ou uniquement des lignes `#` = aucun envoi.\n")
    rc, out = _run(placeholder, {"OI_TG_TOKEN_AGENT": "tok",
                                  "OI_TG_CHAT_AGENT": "42"}, monkeypatch)
    assert rc == 0 and calls == []
    assert "rien à envoyer" in out


def test_a_blank_message_never_sends(monkeypatch):
    calls = []
    monkeypatch.setattr(telegram, "send_message",
                        lambda *a: calls.append(a))
    rc, _ = _run("   \n\n  \n", {"OI_TG_TOKEN_AGENT": "tok",
                                  "OI_TG_CHAT_AGENT": "42"}, monkeypatch)
    assert rc == 0 and calls == []


def test_the_real_message_is_sent_verbatim_on_the_agent_bot(monkeypatch):
    calls = []
    monkeypatch.setattr(telegram, "send_message",
                        lambda tok, chat, msg: calls.append((tok, chat, msg)))
    text = "Revue hebdo — health=0 smoke=0, tout vert.\nSélection : 1/17."
    rc, out = _run(text, {"OI_TG_TOKEN_AGENT": "tok123",
                          "OI_TG_CHAT_AGENT": "777"}, monkeypatch)
    assert rc == 0
    assert calls == [("tok123", "777", text)]
    assert "envoyée" in out


def test_falls_back_to_the_default_chat(monkeypatch):
    calls = []
    monkeypatch.setattr(telegram, "send_message",
                        lambda tok, chat, msg: calls.append((tok, chat, msg)))
    rc, _ = _run("un message", {"OI_TG_TOKEN_AGENT": "tok123",
                                "TELEGRAM_CHAT_ID": "999"}, monkeypatch)
    assert calls == [("tok123", "999", "un message")]


def test_missing_credentials_is_a_visible_failure_not_a_silent_one(
        monkeypatch):
    calls = []
    monkeypatch.setattr(telegram, "send_message",
                        lambda *a: calls.append(a))
    monkeypatch.delenv("OI_TG_TOKEN_AGENT", raising=False)
    monkeypatch.delenv("OI_TG_CHAT_AGENT", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    rc, out = _run("un message important", {}, monkeypatch)
    assert rc == 1 and calls == []
    assert "NON envoyée" in out


def test_a_telegram_failure_is_a_visible_failure(monkeypatch):
    def _boom(*_a):
        raise telegram.TelegramError("telegram POST 500: down")
    monkeypatch.setattr(telegram, "send_message", _boom)
    rc, out = _run("un message", {"OI_TG_TOKEN_AGENT": "tok",
                                  "OI_TG_CHAT_AGENT": "42"}, monkeypatch)
    assert rc == 1
    assert "NON envoyée" in out


def test_the_workflow_reads_notify_at_the_triggering_sha():
    """Même discipline que qa.yml (constat épinglé le 2026-08-15) : un
    second push pendant que ce job tourne ne doit jamais faire envoyer
    un message différent de celui qui a déclenché l'envoi."""
    y = (REPO / ".github" / "workflows" / "notify.yml").read_text(
        encoding="utf-8")
    ycode = "\n".join(ln for ln in y.splitlines()
                      if not ln.lstrip().startswith("#"))
    assert "git show ${{ github.sha }}:deploy/.notify" in ycode
    assert 'paths: ["deploy/.notify"]' in ycode
    assert 'branches-ignore: ["main"]' in ycode
    assert "!github.event.forced" in ycode
    assert "analysis/send_notify.py" in ycode
