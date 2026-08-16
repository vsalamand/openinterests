"""Le heredoc Python de report.yml s'exécute réellement, pas seulement
en syntaxe.

QA finding [Q1] (2026-08-16, run 31931540135) : le bloc de notification
Telegram n'avait jamais tourné dans ce diff — une IndentationError, un
mauvais import ou une signature `telegram.send_message` différente y
seraient invisibles pour toujours, le job restant VERT puisque le code
de sortie final du step ne dépend que de `[ HC -eq 0 ] && [ SM -eq 0 ]`,
jamais de la notification. Ces tests EXÉCUTENT le texte réel du fichier
workflow — pas une copie recopiée à la main qui pourrait diverger.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

from openinterests.notify import telegram

REPO = Path(__file__).resolve().parent.parent


def _extract_telegram_snippet() -> str:
    """Le corps du heredoc `<<'PY'` de report.yml, tel qu'écrit dans le
    fichier — même transformation qu'un `run: |` YAML applique (une
    indentation commune retirée), sans dépendre de PyYAML : le fichier
    RAW est la source, comme le reste des tests qui lisent les
    workflows (`test_qa_gate.py`)."""
    lines = (REPO / ".github" / "workflows" / "report.yml").read_text(
        encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines)
                if "<<'PY' 2>&1" in ln) + 1
    end = next(i for i in range(start, len(lines))
              if lines[i].strip() == "PY")
    return textwrap.dedent("\n".join(lines[start:end])) + "\n"


def _run_snippet(env: dict) -> str:
    """Exécute le vrai script sous cet environnement, rend son stdout."""
    import contextlib
    import io
    import os

    snippet = _extract_telegram_snippet()
    old = {k: os.environ.get(k) for k in
           ("OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT", "TELEGRAM_CHAT_ID",
            "OI_REPORT_MSG")}
    try:
        for k in old:
            os.environ.pop(k, None)
        os.environ.update(env)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(compile(snippet, "report.yml:telegram-snippet", "exec"), {})
        return buf.getvalue()
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_the_snippet_names_the_module_it_actually_imports():
    snippet = _extract_telegram_snippet()
    assert "from openinterests.notify import telegram" in snippet
    assert "OI_TG_TOKEN_AGENT" in snippet
    assert "telegram.send_message" in snippet


def test_the_snippet_calls_send_message_with_the_agent_creds(monkeypatch):
    calls = []
    monkeypatch.setattr(
        telegram, "send_message",
        lambda tok, chat, msg: calls.append((tok, chat, msg)))
    out = _run_snippet({"OI_TG_TOKEN_AGENT": "tok123",
                        "OI_TG_CHAT_AGENT": "42",
                        "OI_REPORT_MSG": "health_check=1 smoke=0"})
    assert calls == [("tok123", "42", "health_check=1 smoke=0")]
    assert "envoyee" in out


def test_the_snippet_falls_back_to_the_default_chat(monkeypatch):
    calls = []
    monkeypatch.setattr(
        telegram, "send_message",
        lambda tok, chat, msg: calls.append((tok, chat, msg)))
    _run_snippet({"OI_TG_TOKEN_AGENT": "tok123",
                 "TELEGRAM_CHAT_ID": "999",
                 "OI_REPORT_MSG": "x"})
    assert calls == [("tok123", "999", "x")]


def test_the_snippet_stays_silent_and_safe_without_a_token(monkeypatch):
    calls = []
    monkeypatch.setattr(
        telegram, "send_message",
        lambda *a: calls.append(a))
    out = _run_snippet({"OI_REPORT_MSG": "x"})
    assert calls == []
    assert "non envoyee" in out


def test_a_telegram_failure_never_raises_out_of_the_snippet(monkeypatch):
    """Une panne Telegram ne doit jamais faire planter le script — le
    verdict health_check/smoke qui suit doit rester le seul qui compte."""
    def _boom(*_a):
        raise telegram.TelegramError("telegram POST 500: down")
    monkeypatch.setattr(telegram, "send_message", _boom)
    out = _run_snippet({"OI_TG_TOKEN_AGENT": "tok123", "OI_TG_CHAT_AGENT": "42",
                        "OI_REPORT_MSG": "x"})
    assert "NON envoyee" in out
