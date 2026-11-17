"""THE DASHBOARD — three destinations, one snapshot, numbers that reconcile.

Rendered from the TEST scenarios: a `driver-ema-v1` segment (no target: an
exit rule, a stop, a rejection, an expiry, an invalidation) followed by a
`driver-ema-v2` segment (a take profit reached, then an open trade whose
prices stopped coming). The arithmetic asserted here is the ratified one:
the P&L, the R, the win rate and the drawdown come from the trades TAKEN and
CLOSED — never from an open trade, never from a rejected or expired signal.

THE DESIGN IS ASSERTED AS A BUDGET (Vincent, 2026-09-23): body text at
17 px, secondary at 14 px, three words for the nature of an amount, no
explanatory sentence at the first level, and no signal that was not taken
ever showing dollars.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from openinterests.research.paper import dashboard
from openinterests.simulation import fixtures
from openinterests.research.paper.model import (APPROVED, EXPIRED, REJECTED,
                                                D, driver_path, fmt_r, fmt_usd)
from tests.paper_scene import Scene, closes_target

BRUT = driver_path().read_bytes()
SHA = hashlib.sha256(BRUT).hexdigest()


def site():
    snap = fixtures.snapshot(driver_bytes=BRUT)
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA, fixture="t")
    return snap, dashboard.render(snap, ctx)


def texte(page: str) -> str:
    sans = re.sub(r"<style.*?</style>|<script.*?</script>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sans))


def premier_niveau(page: str) -> str:
    """What a screen shows before any touch: its own body, without the
    shell's navigation, banner and footer."""
    sans = re.sub(r"<style.*?</style>|<script.*?</script>|<nav.*?</nav>"
                  r"|<div class=\"banner[^\"]*\">.*?</span></div>", " ", page,
                  flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sans))


def test_the_three_destinations_and_one_page_per_trade():
    snap, pages = site()
    #: THE CATALOGUE (contract MVP 2 §1) is one page more, not a fourth tab:
    #: it is reached from Positions, and the three destinations stay three.
    assert set(pages) == {"index.html", "journal.html", "performance.html",
                          "catalogue.html"} | {
        f"trade-{s['n']}.html" for s in snap["signals"]}
    for page in pages.values():
        for nom in ("Positions", "Journal", "Performance"):
            assert f">{nom}</a>" in page
    #: NO CHART, AND NO LINK TO ONE (Vincent, 2026-09-23).
    assert not any("tradingview" in p.lower() or "<polyline" in p for p in pages.values())


def test_the_numbers_reconcile_from_one_data_set():
    snap, pages = site()
    sigs = snap["signals"]
    pris = [s for s in sigs if s["decision"] == APPROVED and s["recorded"]]
    fermes = [s for s in pris if s["recorded"]["status"] == "closed"]
    ouverts = [s for s in pris if s["recorded"]["status"] == "open"]
    p = snap["performance"]["live"]["taken"]

    assert p["n"] == len(fermes) == 4 and len(ouverts) == 1
    assert D(p["net_usd"]) == sum(D(s["recorded"]["net"]) for s in fermes)
    assert D(p["cum_r"]) == sum(D(s["recorded"]["r"]) for s in fermes)
    gagnes = [s for s in fermes if D(s["recorded"]["r"]) > 0]
    assert (p["wins"], p["losses"]) == (len(gagnes), len(fermes) - len(gagnes))
    assert all(s["n"] not in p["signals"] for s in ouverts)

    #: the same figures, on the pages that show them — the net R leads,
    #: the dollars follow, and the two never mix with the hypothetical ones
    perf = texte(pages["performance.html"])
    assert fmt_r(p["cum_r"]) in perf and fmt_usd(p["net_usd"]) in perf
    assert f'{p["wins"]} won' in perf and f'{p["losses"]} lost' in perf
    latent = sum(D(s["recorded"]["unrealized"]) for s in ouverts)
    assert fmt_usd(latent) in perf and fmt_usd(latent) in texte(pages["index.html"])
    assert "never in the figure above" in perf
    hypo = snap["performance"]["live"]["hypothetical"]
    somme = D(hypo[REJECTED]["cum_r"]) + D(hypo[EXPIRED]["cum_r"])
    assert "skipped" in perf and fmt_r(somme) in perf
    assert fmt_r(D(p["cum_r"]) + somme) not in perf      # aucun total commun
    assert "never in the figure above" in perf


def test_the_journal_leads_with_the_state_then_the_net_r():
    """L'état domine (Vincent, 2026-09-24) : Open, Closed ou Not taken se
    lit d'abord ; le R net vient du net et des coûts de CETTE simulation, et
    son qualificatif dit comment le lire."""
    snap, pages = site()
    journal = texte(pages["journal.html"])
    for s in snap["signals"]:
        etat = dashboard.state_of(s)
        nature = dashboard.qualifier_of(s)
        assert etat in ("Open", "Closed", "Not taken", "To approve")
        assert etat in journal
        assert nature in ("current", "final", "simulated", "")
        valeur, _classe, _petit = dashboard.result_of(s)
        assert "$" not in valeur                       # le Journal se lit en R
        rec, ref = s["recorded"], s["reference"]
        if rec and rec["status"] == "closed":
            assert valeur == fmt_r(rec["r"])           # le R du trade lui-même
            assert nature == "final"
        elif rec and rec["status"] == "open":
            assert valeur == fmt_r(rec["unrealized_r"])
            assert nature == "current"
        elif ref and ref["status"] == "closed":
            assert valeur == fmt_r(ref["r"])           # celui de SA simulation
            assert nature == "simulated"  # noqa: PLR2004
        else:
            assert valeur in ("running", "—") and nature == "simulated"
        assert f'#{s["n"]}' in journal
    #: un signal non pris ne porte pas de dollars dans sa ligne
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA)
    for s in snap["signals"]:
        ligne = dashboard.journal_row(s, ctx)
        assert ("$" in ligne) == (dashboard.kind_of(s) == "taken"), s["n"]


def test_a_trade_page_shows_both_units():
    """Les deux unités vivent sur la page qui les explique (Vincent,
    2026-09-24) : les dollars de ce trade et son R net, côte à côte."""
    snap, pages = site()
    for s in snap["signals"]:
        page = texte(pages[f"trade-{s['n']}.html"])
        rec, ref = s["recorded"], s["reference"]
        if rec and rec["status"] == "closed":
            assert fmt_usd(rec["net"]) in page and fmt_r(rec["r"]) in page
        elif rec and rec["status"] == "open":
            assert fmt_usd(rec["unrealized"]) in page
            assert fmt_r(rec["unrealized_r"]) in page
        elif ref and ref["status"] == "closed" and ref.get("net") is not None:
            assert fmt_usd(ref["net"]) in page and fmt_r(ref["r"]) in page
            assert "never your P&amp;L" in page


def test_the_journal_counter_and_its_categories_add_up():
    snap, pages = site()
    sigs = snap["signals"]
    pris = [s for s in sigs if dashboard.kind_of(s) == "taken"]
    non_pris = [s for s in sigs if dashboard.kind_of(s) == "untaken"]
    attente = [s for s in sigs if dashboard.kind_of(s) == "waiting"]
    assert len(pris) + len(non_pris) + len(attente) == len(sigs)
    journal = pages["journal.html"]
    #: UNE SEULE LISTE : chaque décision paraît une fois, et une seule.
    assert journal.count('data-kind="taken"') == len(pris)
    assert journal.count('data-kind="untaken"') == len(non_pris)
    for libelle in (f"All {len(sigs)}", f"Traded {len(pris)}",
                    f"Skipped {len(non_pris)}"):
        assert f'>{libelle}</button>' in journal


def test_the_filter_counts_each_decision_once():
    """Le compteur affichait le double : chaque décision existait deux fois
    dans la page, en ligne sur mobile et en rang de table sur desktop
    (constaté sur le produit, 2026-09-24). Il n'y a plus qu'une liste, et
    les comptes sont écrits sur les filtres eux-mêmes."""
    snap, pages = site()
    page = pages["journal.html"]
    assert page.count('data-kind=') == len(snap["signals"])
    pris = len([s for s in snap["signals"] if dashboard.kind_of(s) == "taken"])
    laisses = len([s for s in snap["signals"] if dashboard.kind_of(s) == "untaken"])
    corps = texte(page)
    assert f"All {len(snap['signals'])}" in corps
    assert f"Traded {pris}" in corps and f"Skipped {laisses}" in corps
    assert "[data-kind]').forEach" in dashboard.JS.replace(" ", "")


def test_every_trade_reads_the_same_on_the_journal_and_on_its_page():
    snap, pages = site()
    journal = texte(pages["journal.html"])
    for s in snap["signals"]:
        page = texte(pages[f"trade-{s['n']}.html"])
        montant, _c, _p = dashboard.amount_of(s)
        #: le net en dollars d'un trade PRIS se lit des deux côtés ; un
        #: signal non pris n'en porte nulle part hors de sa propre page.
        if dashboard.kind_of(s) == "taken":
            assert montant in journal and montant in page
        valeur, _c2, _p2 = dashboard.result_of(s)
        assert valeur in journal
        if not dashboard.waiting(s):
            assert s["decision_label"] in page


def test_no_user_screen_carries_an_engine_identifier():
    """AUCUNE MÉTADONNÉE TECHNIQUE À L'ÉCRAN (Vincent, 2026-09-24) : ni le
    pied de page qui nommait l'absence de clé et de capital, ni
    l'identifiant d'intention, ni le nom du driver."""
    snap, pages = site()
    for nom, page in pages.items():
        corps = texte(page)
        assert "no key" not in corps and "no capital" not in corps, nom
        assert "driver-ema" not in corps, nom
        assert "paper-ema" not in corps, nom
        for s in snap["signals"]:
            assert not (s["intention_id"] and s["intention_id"] in corps), nom


def test_the_two_driver_segments_are_visible_and_never_mixed():
    snap, pages = site()
    v1 = [s for s in snap["signals"] if s["driver"]["version"] == 1]
    v2 = [s for s in snap["signals"] if s["driver"]["version"] == 2]
    assert v1 and v2
    for s in v1:
        page = texte(pages[f"trade-{s['n']}.html"])
        sim = s["recorded"] or s["reference"]
        assert sim is None or sim.get("target") is None
        if sim is not None:
            #: la cible est NOMMÉE ABSENTE, jamais montrée comme un prix,
            #: et rien n'est dessiné sur un axe qui n'existe pas
            assert "Target none" in page
            assert "target" not in page.replace("Target none", "")
    cible = next(s for s in v2 if s["recorded"]
                 and s["recorded"]["exit_kind"] == "take profit")
    assert "take profit" in texte(pages[f"trade-{cible['n']}.html"])


def test_positions_answers_in_ten_seconds_and_says_nothing_more():
    snap, pages = site()
    ouvert = next(s for s in snap["signals"] if s["recorded"]
                  and s["recorded"]["status"] == "open")
    rec = ouvert["recorded"]
    corps = premier_niveau(pages["index.html"])
    #: what is open, what it risks, where its stop and its target are
    assert "1 trade open" in corps
    assert "at the stops" in corps
    assert fmt_usd(-D(rec["stop_loss_gross"])) in corps
    assert dashboard.fmt_int(rec["stop"]) in corps
    assert dashboard.fmt_int(rec["target"]) in corps
    #: l'entrée y est aussi depuis le 2026-09-24 (Vincent) — mais rien de
    #: plus : pas de R, pas de phrase explicative
    assert f'entry {dashboard.fmt_int(rec["fill"])}' in corps
    assert " R" not in corps
    assert "before costs" not in corps and "no order rests" not in corps
    assert len(corps.split()) < 70, corps


def test_the_type_is_readable_without_zooming():
    """17 px for the body, 14 px for the secondary — the floor Vincent set
    after reading the first version on an iPhone. The only smaller sizes are
    the PAPER and TEST marks, the section labels and the table headers."""
    css = dashboard.CSS.replace(" ", "")
    assert "font-size:17px" in css
    tailles = sorted({float(t) for t in re.findall(r"font-size:([\d.]+)px", css)})
    assert [t for t in tailles if t < 14] == [12], tailles
    for bloc in re.findall(r"[^{}]+\{[^}]*font-size:12px[^}]*\}", css):
        assert "nav.tabs" in bloc, bloc


def test_the_desktop_hides_the_bottom_bar_and_shows_its_own_nav():
    """`nav.tabs` l'emporte sur `.mob` par spécificité : la barre du bas
    restait affichée sur desktop (constaté 2026-09-24)."""
    css = dashboard.CSS.replace(" ", "").replace("\n", "")
    desktop = css[css.index("@media(min-width:900px)"):]
    assert "nav.tabs.mob{display:none}" in desktop
    assert ".desk{display:block}" in desktop
    _snap, pages = site()
    assert '<nav class="tabs desk">' in pages["journal.html"]
    assert '<nav class="tabs mob">' in pages["journal.html"]


def test_the_pages_are_mobile_first_and_hold_no_foreign_script():
    _snap, pages = site()
    for page in pages.values():
        assert 'name="viewport" content="width=device-width' in page
        assert page.count("<script") == 1
        assert "src=" not in page.split("<script")[1][:200]
        assert "fonts.googleapis.com" in page
    #: TOUT CE QUI SE PRESSE FAIT AU MOINS 44 px.
    css = dashboard.CSS.replace(" ", "")
    assert "min-height:62px" in css and "min-height:44px" in css
    assert "min-height:40px" in css[css.index("@media(min-width:900px)"):]


def test_the_paused_state_is_loud_and_says_what_it_means_for_the_reader():
    """La bannière nommait un registre incohérent : elle dit maintenant ce
    que la pause change pour son lecteur (Vincent, 2026-09-24)."""
    snap = fixtures.snapshot(paused=True, driver_bytes=BRUT)
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA, fixture="p")
    page = dashboard.page_home(snap, ctx)
    assert "banner crit" in page
    corps = texte(page)
    assert "Paused" in corps
    assert "Your positions are frozen where they were" in corps
    assert "Nothing will be closed" in corps
    #: la cause technique reste dans le journal, jamais à l'écran
    assert snap["status"]["paused_reason"] not in corps


def test_a_price_that_stopped_coming_is_never_shown_as_the_price_now():
    snap, pages = site()
    assert snap["status"]["data"] != "up to date"
    assert "No price yet" in texte(pages["index.html"])
    sig = next(s for s in snap["signals"] if s["recorded"]
               and s["recorded"]["status"] == "open")
    page = texte(pages[f"trade-{sig['n']}.html"])
    #: the price that carries the P&L is dated, on the page that shows it
    assert "1h close" in page
    assert dashboard.fmt_int(sig["recorded"]["last_price"]) in page
    #: et sur Positions il n'est jamais légendé « now »
    accueil = texte(pages["index.html"])
    assert "last seen" in accueil and "current price" not in accueil


def test_performance_never_names_the_test_bench(tmp_path):
    """LES SCÉNARIOS ÉPROUVENT LE PRODUIT, ILS NE SONT PAS COMMENTÉS DANS
    SON INTERFACE (Vincent, 2026-09-24) : la page montrait « TEST RESULTS »
    puis « PAPER TRADES », deux blocs pour un seul produit."""
    scene = Scene(tmp_path, closes_target(), start_k=205)
    scene.run()
    scene.at(scene.t + 300, inject_side=1)
    assert scene.press(1, "a")["verdict"] == "confirmation_demandee"
    assert scene.press(1, "c")["verdict"] == "approuvée"
    snap = scene.at(scene.t + 60)
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA)
    page = dashboard.page_performance(snap, ctx)
    corps = texte(page)
    for mot in ("TEST RESULTS", "PAPER TRADES", "REHEARSAL", "Rehearsal",
                "TEST", "Test results"):
        assert mot not in corps, mot
    #: un seul chiffre, celui de tout ce que le produit a fait
    assert corps.count("Nothing closed yet") == 1
    assert "1 still open" in corps                 # la position y figure
    #: rien n'est présenté comme un résultat tant que rien n'est clos
    assert "won" not in corps and "lost" not in corps
    #: et les trois périmètres restent dans les données
    assert set(snap["performance"]) == {"live", "test", "all"}
    scene.close()


def test_no_user_screen_names_a_test_signal(tmp_path):
    """Ni Positions, ni le Journal, ni une fiche ne distinguent un signal
    injecté d'un signal du marché (Vincent, 2026-09-24)."""
    scene = Scene(tmp_path, closes_target(), start_k=205)
    scene.run()
    scene.at(scene.t + 300, inject_side=1)
    assert scene.press(1, "a")["verdict"] == "confirmation_demandee"
    assert scene.press(1, "c")["verdict"] == "approuvée"
    snap = scene.at(scene.t + 60)
    injecte = scene.sig(1)
    assert injecte["source"] == "test"

    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA)
    for page in (dashboard.page_home(snap, ctx),
                 dashboard.page_journal(snap, ctx),
                 dashboard.page_trade(injecte, snap, ctx)):
        assert "TEST" not in texte(page)
    #: la source reste dans les données, pour le rejeu et les diagnostics
    assert snap["performance"]["test"]["open"]["n"] == 1
    scene.close()


def test_a_signal_left_to_expire_stays_visible_while_its_simulation_runs(tmp_path):
    """Constaté en production le 2026-09-24 : la seule ligne d'un signal non
    pris disparaissait de Performance tant que sa simulation tournait, parce
    que le compte venait des séries CLOSES."""
    scene = Scene(tmp_path, closes_target(), start_k=205)
    scene.run()
    depart = scene.t + 300
    scene.at(depart, inject_side=1)
    scene.at(depart + 3600 + 10)                      # la fiche expire, non prise
    snap = scene.snap
    sig = scene.sig(1)
    assert dashboard.kind_of(sig) == "untaken"
    assert sig["reference"]["status"] == "open"       # la simulation tourne encore
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA)
    corps = texte(dashboard.page_performance(snap, ctx))
    assert "1 signal skipped" in corps                # il reste visible
    assert "—" in corps                               # et sans résultat fini
    scene.close()


def test_the_pilot_renders_the_live_site(tmp_path):
    scene = Scene(tmp_path, closes_target())
    from scripts.machine.paper import render_live
    scene.pilot._render = render_live
    scene.run()
    site_dir = scene.paper / "site"
    assert (site_dir / "index.html").exists() and (site_dir / "snapshot.json").exists()
    assert "Positions" in (site_dir / "index.html").read_text()
    scene.close()


def test_the_deployment_serves_localhost_only_and_reads_no_key_file():
    unite = (Path(__file__).resolve().parents[1]
             / "deploy/openinterests-dashboard.service").read_text()
    #: THE DASHBOARD'S OWN SERVER since 2026-10-04 (decisions on the plan's page):
    #: still 127.0.0.1 only, still no key file; /api/ goes to the desk on 127.0.0.1
    server = (Path(__file__).resolve().parents[1]
              / "scripts/machine/dashboard_server.py").read_text()
    assert "scripts/machine/dashboard_server.py" in unite and "--api 8789" in unite
    assert 'ThreadingHTTPServer(("127.0.0.1", args.port)' in server
    assert 'HTTPConnection("127.0.0.1", port' in server and "port = (self.strategies_port" in server
    assert "approval.env" not in unite and "PRIVATE" not in unite


def test_a_trade_opened_between_two_candles_says_when_its_first_value_comes(tmp_path):
    scene = Scene(tmp_path, closes_target())
    scene.run()
    scene.t += 120
    assert scene.press(1, "a")["verdict"] == "confirmation_demandee"
    assert scene.press(1, "c")["verdict"] == "approuvée"
    snap = scene.at(scene.t + 60)
    sig = scene.sig(1)
    assert sig["recorded"]["status"] == "open" and sig["recorded"]["last_price"] is None
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA)
    page = texte(dashboard.page_trade(sig, snap, ctx))
    assert "no 1h candle has closed since the entry" in page
    assert "first value at" in page
    scene.close()


def test_the_test_site_owns_its_directory_and_drops_older_pages(tmp_path):
    """Quatre pages du premier prototype ont survécu à la refonte mobile et
    restaient servies sous `test/` (constat 2026-09-23) : un écran que
    personne ne régénère est un écran que personne ne corrige."""
    site_dir = tmp_path / "site"
    (site_dir / "test").mkdir(parents=True)
    (site_dir / "test" / "partial.html").write_text("ancienne maquette")
    (site_dir / "index.html").write_text("la page live, qui ne bouge pas")
    dashboard.write_site(dashboard.test_site(BRUT, "sha"), site_dir,
                         sole_owner_of=("test",))
    assert not (site_dir / "test" / "partial.html").exists()
    assert (site_dir / "test" / "index.html").exists()
    assert (site_dir / "index.html").read_text() == "la page live, qui ne bouge pas"


def test_a_signal_waiting_for_a_decision_is_never_called_not_taken(tmp_path):
    """Constaté en production le 2026-09-24 : tant que la carte attendait une
    réponse dans Telegram, la fiche annonçait « Not taken » et Performance la
    comptait déjà parmi les signaux laissés passer. Rien n'est décidé."""
    scene = Scene(tmp_path, closes_target(), start_k=205)
    scene.run()
    scene.at(scene.t + 300, inject_side=1)
    snap, sig = scene.snap, scene.sig(1)
    assert sig["proposal"] == "proposed" and sig["decision"] == "pending"

    assert dashboard.state_of(sig) == "To approve"
    assert dashboard.kind_of(sig) == "waiting"
    assert dashboard.qualifier_of(sig) == ""
    #: AUCUN RÉSULTAT : ni le sien, ni celui de la simulation de référence.
    assert dashboard.result_of(sig)[0] == "—"
    assert dashboard.amount_of(sig)[0] == "—"

    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA)
    assert "Not taken" not in texte(dashboard.page_trade(sig, snap, ctx))
    #: DANS LE JOURNAL, sa ligne porte l'état, et aucune des deux catégories.
    ligne = dashboard.journal_row(sig, ctx)
    assert 'data-kind="waiting"' in ligne and "To approve" in ligne
    assert "Not taken" not in texte(ligne)
    #: ET IL N'ENTRE DANS AUCUN COMPTE DE PERFORMANCE.
    assert "Not taken" not in texte(dashboard.page_performance(snap, ctx))
    scene.close()


def test_no_screen_says_paper_stop_any_more():
    """« paper stop » revenait dans le motif de clôture d'une fiche et dans
    l'état d'un signal ouvert, alors que le mot de contexte est dit une fois
    par écran (Vincent, 2026-09-24)."""
    assert "paper" not in "".join(dashboard.CAUSES.values())
    snap, pages = site()
    for nom, page in pages.items():
        assert "paper stop" not in texte(page), nom
    assert "paper stop" not in dashboard.dumps(snap)


def test_every_screen_carries_the_app_name_and_no_context_word():
    """Le coin haut gauche portait « PREVIEW », que rien sur l'écran
    n'expliquait (Vincent, 2026-09-24). Il porte le nom du produit."""
    _snap, pages = site()
    for nom, page in pages.items():
        corps = texte(page)
        assert corps.count("Open Interests") == 2, nom   # le titre et la marque (Vincent, 2026-11-16 : avec un espace)
        assert "PREVIEW" not in corps, nom
        assert "Preview" not in corps, nom


def test_an_open_position_shows_its_entry_and_names_the_current_price():
    """« Il manque le entry price au niveau des cards Open trades. Plutôt
    que Now, on peut dire current price » (Vincent, 2026-09-24)."""
    snap, pages = site()
    ouvert = next(s for s in snap["signals"] if s["recorded"]
                  and s["recorded"]["status"] == "open")
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA)
    ligne = dashboard.position_row(ouvert, ctx)
    assert f'entry {dashboard.fmt_int(ouvert["recorded"]["fill"])}' in ligne
    assert "current price" in dashboard.position_row(ouvert, ctx, frais=True)
    assert ">now<" not in ligne
    #: le prix courant est celui du marché, jamais l'entrée d'une position
    #: ouverte depuis la dernière clôture
    neuve = dict(ouvert, recorded=dict(ouvert["recorded"], last_price=None,
                                       last_ts=None))
    avec = dashboard.position_row(neuve, ctx, marche="83484.0")
    assert dashboard.fmt_int("83484.0") in avec
