"""LE PRODUIT LECTEUR EN SHADOW (Vincent, 2026-08-15 : « Ok avec A »).

Ce qui est asséré ici est ce qui rend la décision sûre : le bot BRIEF se
tait, le bot AGENT continue, la mesure ne s'arrête pas, et l'état est
VISIBLE — un arrêt de publication invisible se lit comme une panne.
"""
from __future__ import annotations

import re

from openinterests import shadow
from openinterests.dashboard import render_dashboard

NOW = 1786176000


def test_shadow_is_off_by_default():
    """Un shadow qui s'active tout seul serait une panne muette."""
    assert shadow.is_shadow({}) is False
    assert shadow.is_shadow({"OI_SHADOW": ""}) is False
    assert shadow.is_shadow({"OI_SHADOW": "0"}) is False
    assert shadow.is_shadow({"OI_SHADOW": "1"}) is True
    assert shadow.is_shadow({"OI_SHADOW": "true"}) is True


def test_off_returns_the_very_same_function():
    """Pas d'enveloppe quand il n'y a rien à couper : le chemin normal ne
    doit pas changer de comportement d'un iota."""
    def send(t, c, x):
        return "sent"
    assert shadow.wrap_send(send, {}, muted_tokens={"brief"}) is send


def test_the_brief_bot_is_muted_and_the_agent_bot_is_not():
    """LA COUPURE EST PAR DESTINATION, pas par site d'appel.

    Le runner porte une quinzaine de `telegram_send` ; un shadow qui en
    oublie un publie un brief perdant en croyant se taire. Couper par
    destinataire ferme cette classe par construction — et le bot AGENT
    doit passer, parce que ce sont les faits de mesure et que le comex
    demande qu'ils restent visibles.
    """
    seen = []

    def send(token, chat, text):
        seen.append((token, text))
        return "sent"

    wrapped = shadow.wrap_send(send, {"OI_SHADOW": "1"},
                               muted_tokens={"tok-brief-BTC", "tok-brief-ETH"})
    assert wrapped("tok-brief-BTC", "c", "le brief BTC") is None
    assert wrapped("tok-brief-ETH", "c", "le brief ETH") is None
    assert wrapped("tok-agent", "c", "carte résolue: -1.0R") == "sent"
    assert seen == [("tok-agent", "carte résolue: -1.0R")]


def test_a_suppressed_send_says_so(capsys):
    """Un envoi supprimé EN SILENCE est indiscernable d'un envoi qui a
    échoué — la classe de défaut exacte de ce projet."""
    wrapped = shadow.wrap_send(lambda t, c, x: "sent", {"OI_SHADOW": "1"},
                               muted_tokens={"tok"})
    wrapped("tok", "c", "Decision Box\nligne 2")
    out = capsys.readouterr().out
    assert "[shadow]" in out and "Decision Box" in out


def test_an_empty_muted_set_mutes_nothing():
    """Sans jeton de bot brief (configuration par défaut, un seul bot),
    la coupure ne doit pas avaler tout le trafic par accident."""
    wrapped = shadow.wrap_send(lambda t, c, x: "sent", {"OI_SHADOW": "1"},
                               muted_tokens=set())
    assert wrapped("tok", "c", "x") == "sent"


def test_the_page_says_it_when_the_product_is_silent():
    """Sans bannière, un lecteur qui ne reçoit plus rien ne peut pas
    distinguer une DÉCISION d'une PANNE. Ce projet a déjà payé deux jours
    d'arrêt produit que personne n'a vus."""
    html = render_dashboard(states=[], spots={}, report="", now_ts=NOW,
                            shadow_banner=shadow.BANNER)
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    assert "SHADOW" in body
    assert "ne publie pas" in body
    # et la bannière est EN TÊTE, avant le premier chiffre
    assert body.index("SHADOW") < body.index("Exposition")


def test_the_page_is_unchanged_when_the_product_publishes():
    html = render_dashboard(states=[], spots={}, report="", now_ts=NOW)
    assert "SHADOW" not in html


def test_health_check_fails_on_an_invisible_shadow(tmp_path):
    """L'effet, pas l'invocation : shadow actif + page muette = rouge."""
    import importlib.util as ilu
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    s = ilu.spec_from_file_location("health_check",
                                    repo / "deploy" / "health_check.py")
    hc = ilu.module_from_spec(s)
    s.loader.exec_module(hc)
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / "index.html").write_text("<h1>OpenInterests</h1>", encoding="utf-8")
    ok, why = hc.shadow_is_visible(env={"OI_SHADOW": "1"}, public_dir=pub)
    assert ok is False and "panne" in why
    # la même page, shadow éteint : rien à exiger
    assert hc.shadow_is_visible(env={}, public_dir=pub)[0] is True
    # et avec la bannière, c'est vert
    (pub / "index.html").write_text(
        render_dashboard(states=[], spots={}, report="", now_ts=NOW,
                         shadow_banner=shadow.BANNER), encoding="utf-8")
    assert hc.shadow_is_visible(env={"OI_SHADOW": "1"}, public_dir=pub)[0]


def test_the_exit_condition_is_written_down():
    """Un shadow sans critère de fin devient un gel permanent que
    personne n'a décidé."""
    assert "maillon sélection" in shadow.EXIT_CONDITION
    assert "Vincent" in shadow.EXIT_CONDITION
