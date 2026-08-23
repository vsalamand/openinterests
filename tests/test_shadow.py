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


def test_a_shadow_that_cannot_tell_the_bots_apart_mutes_everything(capsys):
    """DEUX CONSTATS DU GATE, dans les deux sens.

    [Q1/Q6] La première version rendait un envoyeur qui ne coupait RIEN
    quand l'ensemble à couper était vide — shadow armé, bannière
    affichée, health_check vert, et le produit publiant exactement les
    briefs perdants qu'il prétendait taire.

    [Q2] La deuxième levait, et `run()` transformait ça en `return 2` :
    le run entier s'arrêtait, donc plus aucune carte émise ni résolue —
    ce que « shadow n'est pas un gel » promettait d'éviter, sur la
    configuration même que le correctif visait.

    Des trois issues, couper TOUT est la moins chère : publier
    contredit une décision, arrêter le pipeline arrête la mesure qui est
    la raison d'être du shadow. Le coût — les événements de cartes se
    taisent aussi sur une configuration à un seul bot — est réel et il
    est annoncé fort.
    """
    wrapped = shadow.wrap_send(lambda t, c, x: "sent", {"OI_SHADOW": "1"},
                               muted_tokens=set())
    assert wrapped("n-importe-quel-jeton", "c", "un brief") is None
    out = capsys.readouterr().out
    assert "AUCUN jeton" in out and "pipeline continue" in out


def test_off_returns_the_very_same_photo_sender():
    def send_photo(t, c, p, caption=""):
        return "sent"
    assert shadow.wrap_send_photo(send_photo, {},
                                  muted_tokens={"brief"}) is send_photo


def test_the_plan_chart_is_muted_on_the_brief_bot_too(capsys):
    """TROUVÉ 2026-08-23 (revue hebdo) : `wrap_send` ne couvrait que le
    texte. `_send_plan_chart` appelle `send_photo` directement avec le
    jeton BRUT du bot BRIEF — chaque check-in (5 jours sur 7) et chaque
    resend depuis le cache envoyaient encore l'image du plan, légende
    entrée/cible/invalidation comprise, texte muet ou pas. Même
    discipline que `wrap_send` : couper par DESTINATION, jamais par
    site d'appel, et le dire fort plutôt qu'avaler en silence."""
    seen = []

    def send_photo(token, chat_id, png_path, caption=""):
        seen.append((token, png_path, caption))
        return "sent"

    wrapped = shadow.wrap_send_photo(
        send_photo, {"OI_SHADOW": "1"},
        muted_tokens={"tok-brief-BTC"})
    assert wrapped("tok-brief-BTC", "c", "/tmp/plan.png",
                   caption="Entry 100 / Stop 90") is None
    assert wrapped("tok-agent", "c", "/tmp/book.png",
                   caption="Open cards.") == "sent"
    assert seen == [("tok-agent", "/tmp/book.png", "Open cards.")]
    out = capsys.readouterr().out
    assert "[shadow]" in out and "Entry 100" in out


def test_a_shadow_with_no_photo_sender_stays_a_noop():
    """`send_photo=None` (pas de navigateur headless) ne doit pas faire
    planter l'enveloppe — même best-effort que le chemin non-shadow."""
    wrapped = shadow.wrap_send_photo(None, {"OI_SHADOW": "1"},
                                     muted_tokens={"tok"})
    assert wrapped("tok", "c", "/tmp/plan.png", caption="x") is None


def _daily_brief():
    """Le module de production, chargé tel quel — pas une copie."""
    import importlib.util as ilu
    from pathlib import Path as _P
    repo = _P(__file__).resolve().parent.parent
    s = ilu.spec_from_file_location("daily_brief",
                                    repo / "scripts" / "daily_brief.py")
    m = ilu.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_one_bot_configurations_do_not_silently_empty_the_muted_set():
    """LES VRAIES FONCTIONS DE RÉSOLUTION, pas des doublures.

    CONSTAT [Q6] DU GATE QA sur la première version : elle définissait
    `asset_creds`/`agent_creds` en local tout en affirmant dans son
    docstring utiliser les vraies. Si le repli réel sur
    `OI_TG_TOKEN_AGENT` divergeait de la doublure, le test restait vert
    pendant que la production republiait le brief perdant — le défaut
    même qu'il existe pour garder, reproduit dans le garde.

    Le défaut d'origine : `_agent_creds` RETOMBE sur le jeton du brief
    quand `OI_TG_TOKEN_AGENT` est absent, donc la soustraction vidait
    l'ensemble sur une configuration à un seul bot.
    """
    db = _daily_brief()

    # Un seul bot : rien n'est distinguable, donc rien n'est coupable.
    one = {"TELEGRAM_BOT_TOKEN": "tok", "TELEGRAM_CHAT_ID": "c"}
    assert shadow.brief_tokens(one, ["BTC"],
                               asset_creds=db._asset_creds,
                               agent_creds=db._agent_creds) == set()
    # …et le shadow coupe alors TOUT plutôt que de publier, sans
    # arrêter le pipeline, qui est la raison d'être du shadow.
    sent = []
    wrapped = shadow.wrap_send(lambda t, c, x: sent.append(x),
                               {"OI_SHADOW": "1"},
                               muted_tokens=shadow.brief_tokens(
                                   one, ["BTC"], asset_creds=db._asset_creds,
                                   agent_creds=db._agent_creds))
    wrapped("tok", "c", "un brief perdant")
    assert sent == [], "un brief est parti sur une configuration à un bot"

    # La configuration de PRODUCTION : deux bots, deux actifs.
    prod = {"TELEGRAM_BOT_TOKEN": "tok-default", "TELEGRAM_CHAT_ID": "c",
            "OI_TG_TOKEN_BTC": "tok-btc", "OI_TG_TOKEN_ETH": "tok-eth",
            "OI_TG_TOKEN_AGENT": "tok-agent"}
    muted = shadow.brief_tokens(prod, ["BTC", "ETH"],
                                asset_creds=db._asset_creds,
                                agent_creds=db._agent_creds)
    assert muted == {"tok-default", "tok-btc", "tok-eth"}
    assert "tok-agent" not in muted, "le bot AGENT doit continuer à parler"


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


def test_the_armed_state_is_read_from_the_runners_not_the_environ(tmp_path):
    """Trouvé en relisant le premier report.yml vert (2026-08-16) :
    report.yml lance health_check HORS des runners, donc sans
    `OI_SHADOW` dans l'environnement — et le contrôle rendait « pas de
    shadow » pendant que le shadow supprimait des envois. Sans le seam
    `env`, l'autorité doit être le texte des runners, où la décision
    vit (clause du 2026-08-15). Le test suit l'état réel du dépôt :
    runners armés ⇒ une page muette est rouge même sans variable
    d'environnement ; runners désarmés ⇒ rien à exiger."""
    import importlib.util as ilu
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    s = ilu.spec_from_file_location("health_check",
                                    repo / "deploy" / "health_check.py")
    hc = ilu.module_from_spec(s)
    s.loader.exec_module(hc)
    armed_in_repo = any(
        "OI_SHADOW=1" in (repo / "deploy" / sh).read_text(encoding="utf-8")
        for sh in ("run-daily.sh", "run-intraday.sh", "run-eventcheck.sh"))
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / "index.html").write_text("<h1>OpenInterests</h1>", encoding="utf-8")
    ok, why = hc.shadow_is_visible(public_dir=pub)      # env=None
    if armed_in_repo:
        assert ok is False and "panne" in why
    else:
        assert ok is True and "pas de shadow" in why


def test_the_shadow_decision_of_2026_08_15_is_still_armed_in_the_repo():
    """Constat [Q5] du gate sur le correctif de visibilité : le test
    ci-dessus suit l'état du dépôt, donc si la clause du 2026-08-15
    (`export OI_SHADOW=1`, littéral et inconditionnel — c'est le
    CONTRAT que le contrôle greppe, constat [Q6]) disparaissait des
    runners, il basculerait de branche en silence. Ce test-ci FIGE la
    décision : la sortie du shadow est l'arbitrage de Vincent, et le
    jour où il la prononce, cette assertion se retire dans la même PR
    — une régression accidentelle, elle, échoue ici."""
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    for sh in ("run-daily.sh", "run-intraday.sh", "run-eventcheck.sh"):
        text = (repo / "deploy" / sh).read_text(encoding="utf-8")
        assert "export OI_SHADOW=1" in text, sh


def test_the_exit_condition_is_written_down():
    """PUREMENT DOCUMENTAIRE, et c'est assumé (constat [Q5] du gate).

    `EXIT_CONDITION` ne gouverne aucune sortie automatique : la sortie
    du shadow est l'arbitrage de Vincent, jamais celui de l'agent, donc
    un code qui sortirait tout seul contredirait la décision. Ce que ce
    test garde est étroit et réel — que le critère de fin soit ÉCRIT le
    jour de l'entrée, sans quoi un shadow devient un gel permanent que
    personne n'a décidé — et il ne prétend pas garder autre chose.
    """
    assert "maillon sélection" in shadow.EXIT_CONDITION
    assert "Vincent" in shadow.EXIT_CONDITION
