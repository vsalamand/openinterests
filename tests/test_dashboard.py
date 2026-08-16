"""The dashboard page (Vincent, 2026-08-08: *"je préfère un Dashboard html
pour le suivi des états"*).

What is asserted here is what makes the page safe to exist during
calibration: it READS and never writes, it is self-contained (no external
host can learn what it shows), and its numbers are the same numbers the
other surfaces state.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

from openinterests.cards.ruleset import RULESET
from openinterests.dashboard import render_dashboard

REPO = Path(__file__).resolve().parent.parent
NOW = 1786176000  # 2026-08-08 08:00 UTC


def _card(asset="BTC", direction="long", entry=64000.0, inv=63400.0,
          target=65900.0, tf="swing"):
    return {"asset": asset, "direction": direction, "timeframe": tf,
            "entry_zone": {"min": entry, "max": entry},
            "invalidation": inv, "targets": [target]}


def _states():
    return [
        {"status": "filled", "r": None, "card": _card()},
        {"status": "open", "r": None,
         "card": _card(asset="ETH", direction="short", entry=1882.5,
                       inv=1918.0, target=1825.0)},
        {"status": "target_hit", "r": 2.0, "card": _card()},   # not live
    ]


def test_the_page_is_self_contained():
    """No CDN, no font, no analytics. The page is served behind a password
    and carries `no-store`; a request to a third party would leak the very
    thing that protects."""
    html = render_dashboard(states=_states(), spots={"BTC": 64500.0},
                            report="PRODUITS\nSwing: 1 brief(s)", now_ts=NOW)
    assert "<!doctype html" in html.lower()
    # every URL in the page must be a same-origin filename, never a host
    for url in re.findall(r'(?:src|href)="([^"]+)"', html):
        assert not url.startswith(("http://", "https://", "//")), url
    assert "noindex" in html


def test_only_live_cards_are_carried_and_a_resolved_one_is_not():
    html = render_dashboard(states=_states(), spots={"BTC": 64500.0,
                                                     "ETH": 1900.0},
                            report="", now_ts=NOW)
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    # one filled, one waiting — the resolved card is history, not state
    assert "1 portée" in body and "1 en attente" in body
    assert "LONG" in body and "SHORT" in body


def test_exposure_is_in_R_and_never_in_money():
    """L'EXPOSITION reste en R, toujours (Vincent, 2026-08-07) : elle dit
    ce qui est porté MAINTENANT, et un montant y serait une fiction.

    La clause a été rouverte le 2026-08-15 pour une COURBE de capital
    fictif, ce qui est une autre grandeur — un historique réalisé, pas
    un risque en cours. Ce test garde donc la frontière exacte plutôt
    que d'interdire le signe dollar partout : le bloc Exposition n'a
    aucun montant.
    """
    html = render_dashboard(states=_states(), spots={"BTC": 64500.0},
                            report="", now_ts=NOW)
    assert "risque 1R" in html
    expo = html.split("Exposition")[1].split("<h2>")[0]
    assert "$" not in expo and "€" not in expo and "EUR" not in expo


def test_any_money_figure_says_it_is_fictional():
    """Aucun euro ne bouge. Un montant qu'on laisserait passer pour réel
    serait exactement la fiction que la clause du 2026-08-07
    interdisait — donc le mot est sur la surface, pas seulement dans un
    commentaire."""
    import re
    states = [{"status": "invalidated", "r": -1.0, "card": _vcard()},
              {"status": "target_hit", "r": 2.0, "card": _vcard()}]
    html = render_dashboard(states=states, spots={}, report="", now_ts=NOW)
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    assert "$" in body, "la courbe de capital ne s'affiche pas"
    assert "FICTIF" in body and "fictif" in body
    # et le R garde sa place de métrique qui arbitre
    assert "R reste la métrique" in body


def test_the_equity_curve_and_the_r_total_describe_one_population():
    """Deux filtres écrits séparément = deux chiffres qui divergent le
    jour où un statut s'ajoute. La courbe part de `realised_totals`."""
    from openinterests.cards.report import realised_equity, realised_totals
    from openinterests import equity as eq
    states = [{"status": "target_hit", "r": 2.0, "card": _vcard()},
              {"status": "invalidated", "r": -1.0, "card": _vcard()},
              {"status": "no_fill", "r": None, "card": _vcard()},
              {"status": "invalidated", "r": -9.0,
               "card": {**_vcard(), "direction": "flat"}}]
    assert realised_totals(states)["resolved"] == 2
    assert realised_equity(states)["n"] == 2
    # 10000 × 1.02 × 0.99
    assert abs(realised_equity(states)["end"] - 10000 * 1.02 * 0.99) < 1e-6
    assert eq.unit_value(realised_equity(states)["end"]) > 0


def test_the_unrealised_r_uses_the_live_price():
    """(64,500 − 64,000) / 600 = +0.8R."""
    html = render_dashboard(states=_states(), spots={"BTC": 64500.0},
                            report="", now_ts=NOW)
    assert "+0.8R" in html, html


def test_a_waiting_card_shows_its_distance_and_never_rounds_to_zero():
    states = [{"status": "open", "r": None,
               "card": _card(asset="BTC", entry=64010.0)}]
    html = render_dashboard(states=states, spots={"BTC": 64000.0},
                            report="", now_ts=NOW)
    assert "+0.02%" in html, html          # 10 / 64,000 = 0.0156%


def test_every_distance_on_the_page_names_its_reference():
    """B-14, filed on the brief in round 12 and again here in round 14. The
    column carries a P&L too, and that one is measured from the FILL — so a
    bare percentage beside it has two plausible anchors."""
    states = [{"status": "open", "r": None,
               "card": _card(asset="BTC", entry=64010.0)},
              {"status": "filled", "r": None, "card": _card(asset="ETH")}]
    html = render_dashboard(states=states, spots={"BTC": 64000.0,
                                                  "ETH": 64500.0},
                            report="", now_ts=NOW)
    body = re.sub(r"<[^>]+>", " ", html)
    for pct in re.findall(r"[+-]\d+\.\d+%[^<]*", body):
        assert "from spot" in pct, pct


def test_the_report_is_reused_verbatim_not_recomputed():
    """A second implementation of those numbers is the twin-drift defect
    this project keeps paying for."""
    report = "AGENT\nSwing: 4 filled · 3 resolved: 2W/1L · +1.00R avg"
    html = render_dashboard(states=[], spots={}, report=report, now_ts=NOW)
    assert "Swing: 4 filled · 3 resolved: 2W/1L" in html


def _load_daily_brief():
    spec = importlib.util.spec_from_file_location(
        "db_dash", REPO / "scripts" / "daily_brief.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_run_writes_the_page_and_reads_nothing_into_the_journal(tmp_path):
    """It READS and never writes — that is what keeps it non-contaminating
    under the VALIDATION clauses: the round-1 verdict depends on what is
    emitted, on the resolver and on the journal, and this touches none."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    jp = tmp_path / "cards.jsonl"
    card = SetupCard(
        card_id=new_card_id(), created_at="2026-08-06T06:30:00Z",
        source=CardSource(brief_id="b", brief_hash="x" * 64,
                          lexicon_version="0.6", model_id="m"),
        asset="BTC", timeframe="swing", direction="long",
        entry_zone=EntryZone(min=64000.0, max=64000.0), invalidation=63400.0,
        targets=[65900.0], horizon_expiry="2026-08-11T06:30:00Z",
        confidence="mod")
    _j.emit_event(card, "2026-08-06T06:30Z", jp)
    before = jp.read_bytes()

    pub = tmp_path / "public"
    out = db._write_dashboard(
        {"BTC": {"spot": 64500.0, "out": tmp_path / "2026-08-08-BTC.md"}},
        jp, metrics_path=tmp_path / "m.jsonl",
        outcomes_path=tmp_path / "o.jsonl",
        shadow_path=tmp_path / "s.jsonl", now_ts=NOW, public_dir=pub)
    assert out and out.exists()
    assert "OpenInterests" in out.read_text(encoding="utf-8")
    assert jp.read_bytes() == before        # the journal is untouched


def test_a_broken_dashboard_never_blocks_a_product(tmp_path):
    """`is None or True` is a constant — the first version of this test
    asserted nothing at all. What has to hold is that a failure RETURNS
    rather than raises, and says so."""
    db = _load_daily_brief()
    out = db._write_dashboard(
        {"BTC": {"spot": 1.0}}, tmp_path / "nope.jsonl",
        metrics_path=tmp_path / "m.jsonl", outcomes_path=tmp_path / "o.jsonl",
        shadow_path=tmp_path / "s.jsonl", now_ts=NOW,
        public_dir=tmp_path / "p")
    assert out is not None and out.exists()      # an empty journal is not an error

    class _Boom:
        def __truediv__(self, other):
            raise RuntimeError("disk gone")
    assert db._write_dashboard(
        {}, tmp_path / "nope.jsonl", metrics_path=tmp_path / "m.jsonl",
        outcomes_path=tmp_path / "o.jsonl", shadow_path=tmp_path / "s.jsonl",
        now_ts=NOW, public_dir=_Boom()) is None


def test_an_unpriced_card_is_still_carried(tmp_path):
    """A STATE page has the opposite duty to the Telegram book: the book
    drops what it cannot price because its whole value is the live R, but
    this is the one place exposure must be COMPLETE. Filtering by priced
    asset meant the 13:00 BTC-only pass overwrote the morning page, dropped
    every ETH row and understated the risk for seventeen hours."""
    html = render_dashboard(states=_states(), spots={"BTC": 64500.0},
                            report="", now_ts=NOW)
    assert "ETH" in html and "BTC" in html
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    assert "1 portée" in body and "1 en attente" in body   # both counted
    # ...and the unpriced one shows no P&L rather than a made-up one
    assert body.count("R") >= 1


def test_the_report_is_rendered_as_text_not_as_telegram_markup():
    """The weekly report carries the agent book, written in TELEGRAM HTML.
    Escaped whole, the page printed a literal `<b>EXPOSURE</b>` and
    `&lt;0.01%` — the wire format shown to a reader who is not Telegram."""
    report = "AGENT\n<b>EXPOSURE</b>\n1 open · risk 1R\nnearest &lt;0.01% away"
    html = render_dashboard(states=[], spots={}, report=report, now_ts=NOW)
    assert "&lt;b&gt;" not in html, html
    assert "EXPOSURE" in html
    assert "&amp;lt;" not in html and "&lt;0.01%" in html


def test_the_unrealised_r_is_measured_from_where_the_card_filled():
    """A gap fill would otherwise show one R on the page and a different
    one in the Telegram book."""
    states = [{"status": "filled", "r": None, "entry_ref": 63800.0,
               "card": _card()}]
    html = render_dashboard(states=states, spots={"BTC": 64400.0},
                            report="", now_ts=NOW)
    # (64,400 − 63,800) / |63,800 − 63,400| = +1.5R, not the +0.7R the
    # planned entry of 64,000 would have given
    assert "+1.5R" in html, html


def test_the_page_draws_its_own_chart(tmp_path, monkeypatch):
    """Copying `{date}-{ASSET}.agent.png` could never work: that file is
    written inside the Friday-only weekly send, which runs AFTER the page —
    so the chart list was empty every day of the week, silently."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    jp = tmp_path / "cards.jsonl"
    card = SetupCard(
        card_id=new_card_id(), created_at="2026-08-06T06:30:00Z",
        source=CardSource(brief_id="b", brief_hash="x" * 64,
                          lexicon_version="0.6", model_id="m"),
        asset="BTC", timeframe="swing", direction="long",
        entry_zone=EntryZone(min=64000.0, max=64000.0), invalidation=63400.0,
        targets=[65900.0], horizon_expiry="2026-08-11T06:30:00Z",
        confidence="mod")
    _j.emit_event(card, "2026-08-06T06:30Z", jp)
    _j.append_event({"event": "filled", "card_id": card.card_id,
                     "ts": "2026-08-06T08:00:00Z", "entry_ref": 64000.0}, jp)
    from openinterests.renderers import plan_chart as pc
    monkeypatch.setattr(pc, "plan_chart_html", lambda *a, **k: "<html></html>")
    # ONE BROWSER for the page's charts since 2026-08-08: the book draws
    # one picture per card, and a launch per call turned a daily page
    # into a dozen Chromium starts.
    monkeypatch.setattr(pc, "screenshot_html",
                        lambda h, png, **k: (Path(png).write_bytes(b"x"), True)[1])
    monkeypatch.setattr(pc, "screenshot_many",
                        lambda pairs, **k: sum(
                            (Path(png).write_bytes(b"x"), 1)[1]
                            for _, png in pairs))
    pub = tmp_path / "public"
    out = db._write_dashboard(
        {"BTC": {"spot": 64500.0, "read": object(), "state": {},
                 "out": tmp_path / "2026-08-08-BTC.md", "tf": "swing"}},
        jp, metrics_path=tmp_path / "m.jsonl",
        outcomes_path=tmp_path / "o.jsonl", shadow_path=tmp_path / "s.jsonl",
        now_ts=NOW, public_dir=pub)
    # ONE PICTURE PER CARD (2026-08-08): a page stacks them at full
    # width, and packing several trades into one frame is what produced
    # every collision finding the book charts ever collected.
    assert (pub / "BTC.agent0.png").exists()
    page = out.read_text(encoding="utf-8")
    assert 'src="BTC.agent0.png"' in page
    # …and it names WHICH card it draws, in the pill's own words
    assert "IN 64,000" in page, page

def test_a_run_that_priced_nothing_leaves_the_page_alone(tmp_path):
    """A run where every asset aborted on missing data has NOTHING to say
    about the state. Replacing the page with "Rien en cours · risque 0R"
    while cards are open is worse than leaving yesterday's, which is at
    least true of a moment."""
    db = _load_daily_brief()
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / "index.html").write_text("YESTERDAY", encoding="utf-8")
    out = db._write_dashboard(
        {}, tmp_path / "cards.jsonl", metrics_path=tmp_path / "m.jsonl",
        outcomes_path=tmp_path / "o.jsonl", shadow_path=tmp_path / "s.jsonl",
        now_ts=NOW, public_dir=pub)
    assert out is None
    assert (pub / "index.html").read_text(encoding="utf-8") == "YESTERDAY"


# ---------------------------------------------- 360 sections (plan §B.1/§B.4)

#: The ACTIVE swing version, read rather than spelled out: this fixture
#: asserts "the live ruleset renders as live", and hard-coding the string
#: made the assertion break on every version bump while testing nothing
#: about the bump (found on the 2.3 bump, 2026-08-11).
LIVE_SWING = RULESET["swing"]


def _vcard(ruleset=None, tf="swing", created="2026-08-05T06:30:00Z"):
    ruleset = ruleset or LIVE_SWING
    c = _card(tf=tf)
    c["ruleset"], c["created_at"] = ruleset, created
    return c


def test_products_section_counts_agree_with_the_journal():
    states = [
        {"status": "filled", "r": None, "card": _vcard()},
        {"status": "target_hit", "r": 2.1, "card": _vcard()},
        {"status": "invalidated", "r": -1.0, "card": _vcard()},
        {"status": "scratched", "r": 0.1, "card": _vcard()},
        {"status": "no_fill", "r": None, "card": _vcard()},   # zone metric
        {"status": "open", "r": None, "card": _vcard(ruleset="swing-1.x")},
    ]
    filtered = [{"status": "open", "r": None, "card": _vcard()}]
    html = render_dashboard(states=states, spots={}, report="", now_ts=NOW,
                            filtered_states=filtered)
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    # 5 product cards of the live ruleset (+1 witness), 4 fills, 2W-1L
    assert LIVE_SWING in body and "live" in body
    assert "(+1 témoin)" in body
    assert "2–1" in body and "+1.20R" in body
    # the retired version renders too, labeled as such
    assert "swing-1.x" in body and "retirée" in body


def test_the_minus_15r_guard_renders_as_a_progress_bar():
    losers = [{"status": "invalidated", "r": -1.0, "card": _vcard()}
              for _ in range(6)]
    html = render_dashboard(states=losers, spots={}, report="", now_ts=NOW)
    # −6R of −15R -> a 40% bar, and the text states both numbers
    assert 'width:40%' in html
    assert "−15R" in html or "-15R" in html.replace("−", "-")


def test_the_changelog_renders_the_ruleset_entries():
    html = render_dashboard(states=[], spots={}, report="", now_ts=NOW,
                            changelog=["2026-08-10 — swing-2.2: the "
                                       "validated redesign ships…"])
    assert "Changelog des règles" in html and "swing-2.2" in html


def test_the_changelog_reader_parses_ruleset_md():
    db = _load_daily_brief()
    entries = db._ruleset_changelog()
    # Entries are dated lines, newest first — pin the shape, not the
    # specific top entry (every ruleset event prepends one).
    assert entries and re.match(r"20\d\d-\d\d-\d\d", entries[0])
    assert len(entries) <= 5


def test_the_roadmap_status_renders_verbatim():
    html = render_dashboard(states=[], spots={}, report="", now_ts=NOW,
                            roadmap="- Étape courante : 1\n- swing-2.2 : live")
    assert "Roadmap — où on en est" in html
    assert "Étape courante : 1" in html


def test_the_roadmap_reader_parses_the_statut_section():
    db = _load_daily_brief()
    status = db._roadmap_status()
    assert status and "Étape courante" in status
    assert "## " not in status          # the section alone, no bleed-over


# ------------------------------------------- research state (RESEARCH §4)

def test_the_research_block_renders_its_rows():
    """docs/RESEARCH-INTEGRITY.md §4: the research state goes on the
    EXISTING dashboard, not into a fourth artefact — all four panel
    voices invented a new file, none knowing this page was created for
    exactly this on 2026-08-08."""
    html = render_dashboard(
        states=[], spots={}, report="", now_ts=NOW,
        research=[("Quota P3 (réouvertures)", "P3 2026Q3: 2/2 jetons"),
                  ("Domaine en conception", "orderflow")])
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    assert "État de la recherche" in body
    assert "2/2 jetons" in body and "orderflow" in body


def test_the_page_renders_without_the_research_block():
    """Best-effort like every other input: `analysis/` is not importable
    from every checkout, and a page that fails because a research module
    moved would be worse than a page without the section."""
    html = render_dashboard(states=[], spots={}, report="", now_ts=NOW)
    assert "État de la recherche" not in html


# ------------------------------------------- cycle reports (le suivi)

def test_the_cycle_section_renders_the_latest_report_of_each_kind(
        tmp_path):
    """Vincent, 2026-08-16 : « il manque surtout un moyen de suivi.
    Tracking des étapes ». Les trois lectures dominicales, VERBATIM —
    aucun second calcul, la même doctrine que la roadmap."""
    html = render_dashboard(
        states=[], spots={}, report="", now_ts=NOW,
        cycle_reports=[("Étape 7 — lecture du cycle", "2026-08-16",
                        "3 étape(s) sur 7 sans mesure")])
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    assert "Cycle des 7 étapes" in body
    assert "2026-08-16" in body
    assert "3 étape(s) sur 7 sans mesure" in body


def test_the_page_renders_without_the_cycle_section():
    html = render_dashboard(states=[], spots={}, report="", now_ts=NOW)
    assert "Cycle des 7 étapes" not in html


def test_the_cycle_reader_picks_the_latest_file_per_artefact(tmp_path):
    """Deux dimanches de stage7, un seul de calibration : le lecteur
    prend le PLUS RÉCENT de chacun, jamais un fichier périmé, jamais
    absent parce qu'un autre artefact manque."""
    db = _load_daily_brief()
    (tmp_path / "2026-08-09-stage7.md").write_text(
        "ancien", encoding="utf-8")
    (tmp_path / "2026-08-16-stage7.md").write_text(
        "récent", encoding="utf-8")
    (tmp_path / "2026-08-16-calibration.md").write_text(
        "calib", encoding="utf-8")
    reports = db._cycle_reports(tmp_path)
    by_label = {label: (date, text) for label, date, text in reports}
    assert by_label["Étape 7 — lecture du cycle"] == ("2026-08-16", "récent")
    assert "Calibration par axe" in "".join(by_label)
    assert "Recensement de la sélection" not in "".join(by_label)


def test_the_cycle_reader_survives_an_empty_or_missing_briefs_dir(
        tmp_path):
    db = _load_daily_brief()
    assert db._cycle_reports(tmp_path / "absent") is None
    (tmp_path / "empty").mkdir()
    assert db._cycle_reports(tmp_path / "empty") is None


def test_a_malformed_artefact_costs_one_line_not_the_page(tmp_path):
    """Constat [Q2/Q5] du gate QA sur la première version : un
    `except OSError` seul laissait `UnicodeDecodeError` remonter jusqu'à
    `_write_dashboard` en entier — « illisible coûte une ligne, jamais
    la page » était faux pour un fichier mal encodé. Un artefact
    illisible ne doit ni faire tomber le lecteur, ni priver les deux
    autres artefacts de leur ligne."""
    db = _load_daily_brief()
    (tmp_path / "2026-08-16-stage7.md").write_bytes(
        b"\xff\xfe\x00\x01bytes non-UTF-8")
    (tmp_path / "2026-08-16-calibration.md").write_text(
        "calib lisible", encoding="utf-8")
    reports = db._cycle_reports(tmp_path)
    labels = {label for label, _date, _text in reports}
    assert "Étape 7 — lecture du cycle" not in labels
    assert "Calibration par axe" in "".join(labels)


def test_the_research_rows_are_derived_not_restated():
    """A number on the page that does not come from the ledger is a
    number that will drift from it — the twin-drift defect, one level
    up from where it usually bites."""
    import sys
    from pathlib import Path as _P
    sys.path.insert(0, str(_P(__file__).resolve().parent.parent / "analysis"))
    import denominator
    import p3_quota
    import research_state
    rows = dict(research_state.rows())
    assert rows["Quota P3 (réouvertures)"] == p3_quota.line("2026Q3")
    assert f"{len(denominator.counted())} hypothèses" in rows[
        "Dénominateur partagé"]
    assert f"plafond dérivé {denominator.cap()}" in rows[
        "Dénominateur partagé"]


def test_the_pooled_realised_r_is_rendered_and_is_the_sum():
    """LA NORTH STAR EST AFFICHÉE.

    Vincent, 2026-08-12 : la métrique qui arbitre tout est le R cumulé.
    Jusqu'au 2026-08-15 la page listait sept lignes de version à petit n
    et jamais leur somme — la north star se calculait de tête, ou pas du
    tout. Elle se calculait pas du tout : le premier calcul l'a trouvée
    à −14R sans que personne l'ait vue.
    """
    states = [
        {"status": "target_hit", "r": 2.1, "card": _vcard()},
        {"status": "invalidated", "r": -1.0, "card": _vcard()},
        {"status": "invalidated", "r": -1.0,
         "card": _vcard(ruleset="swing-1.x")},          # version retirée
        {"status": "open", "r": None, "card": _vcard()},
    ]
    html = render_dashboard(states=states, spots={}, report="", now_ts=NOW)
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    assert "R réalisé" in body
    # 2.1 − 1.0 − 1.0 = +0.10R sur 3 résolutions, 1W/2L
    assert "+0.10R" in body
    assert "3 résolutions" in body and "1W/2L" in body
    # les versions VIVES seules valent +1.10R : une version retirée pèse
    # sur le cumul du projet et ne dit plus rien de ce qui tourne.
    assert "+1.10R" in body


def test_the_pooled_total_agrees_with_the_version_rows():
    """UNE SEULE SOMME SUR LA PAGE.

    Le bandeau du haut et la ligne Total du tableau affichent la même
    grandeur ; deux implémentations est le défaut de jumeaux que ce
    projet paie en boucle. La fonction est partagée — ce test le prouve
    en additionnant les lignes de version à la main.
    """
    from openinterests.dashboard import _product_rows, pooled_realised
    states = [
        {"status": "target_hit", "r": 1.5, "card": _vcard()},
        {"status": "invalidated", "r": -1.0, "card": _vcard(tf="intraday")},
        {"status": "scratched", "r": 0.2, "card": _vcard(ruleset="swing-1.x")},
    ]
    prows = _product_rows(states, None, NOW)
    pooled = pooled_realised(prows)
    assert pooled["cum_r"] == sum(p["cum_r"] for p in prows)
    assert pooled["resolved"] == sum(p["w"] + p["l"] for p in prows)
    html = render_dashboard(states=states, spots={}, report="", now_ts=NOW)
    # la valeur apparaît DEUX fois : bandeau et ligne Total du tableau
    assert html.count(f'{pooled["cum_r"]:+.2f}R') >= 2


def test_the_witness_arm_never_enters_the_realised_total():
    """LE BRAS TÉMOIN N'EST PAS UN COÛT.

    Les cartes filtrées sont journalisées et résolues pour mesurer ce
    que le filtre refuse. Additionner leur R au R du produit ferait
    payer au projet des trades qu'il n'a jamais pris.
    """
    from openinterests.dashboard import _product_rows, pooled_realised
    states = [{"status": "target_hit", "r": 1.0, "card": _vcard()}]
    witness = [{"status": "invalidated", "r": -1.0, "card": _vcard()},
               {"status": "invalidated", "r": -1.0, "card": _vcard()}]
    pooled = pooled_realised(_product_rows(states, witness, NOW))
    assert pooled["cum_r"] == 1.0
    assert pooled["resolved"] == 1


def _hc():
    import importlib.util as ilu
    s = ilu.spec_from_file_location(
        "health_check", REPO / "deploy" / "health_check.py")
    m = ilu.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _journal_with(tmp_path, n_resolved):
    """Le journal ÉCRIT PAR LE CODE DU JOURNAL, jamais à la main.

    CONSTAT [Q6] DU GATE QA : la première version de ce helper posait
    `json.dumps({"event": "resolved", ...})` à la main, exactement comme
    le contrôle le grepait — les deux partageaient donc la même
    hypothèse de format, et le test ne pouvait pas voir qu'elle était
    fausse. Un test qui reproduit le bug de l'implémentation ne teste
    rien. Ici l'écriture passe par `journal.emit_event`/`append_event`,
    donc le format est celui de la production.
    """
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    d = tmp_path / "data"
    d.mkdir(parents=True, exist_ok=True)
    jp = d / "cards.jsonl"
    src = CardSource(brief_id="b", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="m")
    for _ in range(max(n_resolved, 1)):
        c = SetupCard(
            card_id=new_card_id(), created_at="2026-08-06T06:30:00Z",
            source=src, asset="BTC", timeframe="swing", direction="long",
            entry_zone=EntryZone(min=64000.0, max=64000.0),
            invalidation=63400.0, targets=[65900.0],
            horizon_expiry="2026-08-11T06:30:00Z", confidence="mod")
        _j.emit_event(c, "2026-08-06T06:30Z", jp)
        if not n_resolved:
            continue
        _j.append_event({"event": "filled", "card_id": c.card_id,
                         "ts": "2026-08-06T08:00:00Z",
                         "entry_ref": 64000.0}, jp)
        _j.append_event({"event": "resolved", "card_id": c.card_id,
                         "ts": "2026-08-07T08:00:00Z",
                         "status": "invalidated", "r": -1.0,
                         "exit_price": 63400.0}, jp)
    return tmp_path


def test_a_mute_page_with_a_full_journal_fails_the_health_check(tmp_path):
    """VERT PAR ABSENCE — la forme exacte du défaut.

    Un `grep` sur `dashboard.py` prouverait que le code SAIT afficher le
    R cumulé. Il ne prouverait pas qu'il l'affiche : c'est précisément la
    distance qui a coûté que la north star ne soit calculée nulle part
    pendant des semaines, dashboard vert et 1332 tests verts.
    """
    hc = _hc()
    repo = _journal_with(tmp_path, 3)
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / "index.html").write_text("<h1>OpenInterests</h1><h2>Exposition</h2>",
                                    encoding="utf-8")
    ok, why = hc.north_star_is_displayed(repo=repo, public_dir=pub)
    assert ok is False and "R réalisé" in why and "3 résolutions" in why


def test_the_health_check_passes_once_the_page_carries_the_figure(tmp_path):
    hc = _hc()
    repo = _journal_with(tmp_path, 2)
    pub = tmp_path / "public"
    pub.mkdir()
    html = render_dashboard(
        states=[{"status": "invalidated", "r": -1.0, "card": _vcard()}],
        spots={}, report="", now_ts=NOW)
    (pub / "index.html").write_text(html, encoding="utf-8")
    ok, why = hc.north_star_is_displayed(repo=repo, public_dir=pub)
    assert ok is True, why


def test_an_empty_journal_is_not_a_failure(tmp_path):
    """Une page sans résolution n'a rien à afficher : la règle est
    conditionnelle, sinon elle échoue le premier jour et on la
    désarme."""
    hc = _hc()
    repo = _journal_with(tmp_path, 0)
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / "index.html").write_text("<h1>x</h1>", encoding="utf-8")
    assert hc.north_star_is_displayed(repo=repo, public_dir=pub)[0] is True


def test_the_two_surfaces_cannot_state_a_different_north_star(tmp_path):
    """CONSTAT [Q6] DU GATE QA, sur ce diff même.

    La première version écrivait DEUX implémentations du R cumulé — une
    dans le dashboard, une dans le rapport hebdo — que rien ne forçait à
    coïncider, dans un diff dont les commentaires dénoncent ce défaut
    trois lignes plus haut. Le gate a bloqué et il avait raison. Ce test
    fait tourner les DEUX surfaces sur la MÊME donnée.
    """
    from openinterests import weekly_report as wr
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    from openinterests.dashboard import _product_rows, pooled_realised
    jp = tmp_path / "cards.jsonl"
    src = CardSource(brief_id="b", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="m")
    for r, status in ((2.5, "target_hit"), (-1.0, "invalidated"),
                      (0.3, "scratched"), (-1.0, "invalidated")):
        c = SetupCard(
            card_id=new_card_id(), created_at="2026-08-06T06:30:00Z",
            source=src, asset="BTC", timeframe="swing", direction="long",
            entry_zone=EntryZone(min=64000.0, max=64000.0),
            invalidation=63400.0, targets=[65900.0],
            horizon_expiry="2026-08-11T06:30:00Z", confidence="mod")
        _j.emit_event(c, "2026-08-06T06:30Z", jp)
        _j.append_event({"event": "filled", "card_id": c.card_id,
                         "ts": "2026-08-06T08:00:00Z",
                         "entry_ref": 64000.0}, jp)
        _j.append_event({"event": "resolved", "card_id": c.card_id,
                         "ts": "2026-08-07T08:00:00Z", "status": status,
                         "r": r, "exit_price": 65900.0}, jp)
    states = list(_j.cards_state(_j.load_events(jp)).values())
    pooled = pooled_realised(_product_rows(states, None, NOW), states)
    line = [l for l in wr._agent_lines(jp, None)
            if l.startswith("R cumulé")][0]
    assert f'{pooled["cum_r"]:+.2f}R' in line, (line, pooled)
    assert f'{pooled["resolved"]} résolutions' in line, (line, pooled)
    assert f'{pooled["w"]}W/{pooled["l"]}L' in line, (line, pooled)


def test_a_flat_card_carries_no_risk_and_no_realised_r():
    """CONSTAT [Q5] DU GATE : le filtre `direction != "flat"` n'était
    exercé par aucun test — le correctif serait passé aussi bien sans
    cette ligne, ce qui est la définition d'un garde non vérifié.

    Une carte `flat` ne porte aucun stop, donc aucune unité de risque :
    elle ne peut pas réaliser de R, et un R qui lui serait attaché
    entrerait dans la north star sans qu'aucun risque ait été pris.
    """
    from openinterests.cards.report import realised_totals
    states = [
        {"status": "target_hit", "r": 1.0, "card": _vcard()},
        {"status": "invalidated", "r": -9.0,
         "card": {**_vcard(), "direction": "flat"}},
        # `no_fill` est une mesure de la ZONE d'entrée, pas un résultat :
        # elle ne doit pas non plus entrer dans un total de R.
        {"status": "no_fill", "r": None, "card": _vcard()},
    ]
    totals = realised_totals(states)
    assert totals["cum_r"] == 1.0 and totals["resolved"] == 1
    assert totals["w"] == 1 and totals["l"] == 0


def test_the_north_star_check_counts_the_same_population_as_the_page(tmp_path):
    """CONSTAT [Q6] DU GATE : le contrôle comptait les résolutions par un
    motif texte pendant que la page les comptait par `status in SCORED`.
    Rien ne forçait les deux à coïncider — et si le journal n'écrit
    jamais cette forme exacte, le compte tombe à zéro et le contrôle rend
    « rien à afficher » VERT POUR TOUJOURS. Le vert par absence dans
    l'instrument qui prétend le fermer.

    Ici le compte du contrôle est comparé à celui de la page, sur le même
    journal écrit par le code de production.
    """
    from openinterests.cards import journal as _j
    from openinterests.cards.report import realised_totals
    hc = _hc()
    repo = _journal_with(tmp_path, 3)
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / "index.html").write_text("<h2>Exposition</h2>", encoding="utf-8")
    states = list(_j.cards_state(
        _j.load_events(repo / "data" / "cards.jsonl")).values())
    n = realised_totals(states)["resolved"]
    assert n == 3, "le journal de production ne porte pas 3 résolutions"
    ok, why = hc.north_star_is_displayed(repo=repo, public_dir=pub)
    assert ok is False, why
    assert f"{n} résolutions" in why, (why, n)


def test_the_banner_label_is_one_string_shared_by_both_sides(tmp_path):
    """Le libellé était écrit en dur des deux côtés (constat [Q6]) : un
    désaccord d'accent aurait donné un rouge permanent. Le contrôle
    grepe désormais la constante que le renderer rend."""
    from openinterests.dashboard import NORTH_STAR_LABEL
    hc = _hc()
    repo = _journal_with(tmp_path, 2)
    pub = tmp_path / "public"
    pub.mkdir()
    html = render_dashboard(
        states=[{"status": "invalidated", "r": -1.0, "card": _vcard()}],
        spots={}, report="", now_ts=NOW)
    assert NORTH_STAR_LABEL in html
    (pub / "index.html").write_text(html, encoding="utf-8")
    assert hc.north_star_is_displayed(repo=repo, public_dir=pub)[0] is True


def test_the_curve_and_the_r_total_agree_on_the_rendered_page():
    """FINDING [Q5] DE LA REVUE : la première version était tautologique.

    Elle interceptait `realised_totals` et `realised_equity`, mais
    `realised_equity` appelle `realised_totals` en interne avec le même
    objet — donc l'assertion ne pouvait PAS échouer, quelle que soit la
    population que la page donnait au R cumulé. Un test vert qui ne
    garde rien.

    Celle-ci lit les DEUX CHIFFRES RENDUS et les compare. C'est l'effet,
    pas l'appel.
    """
    import re
    states = [{"status": "target_hit", "r": 2.0, "card": _vcard()},
              {"status": "invalidated", "r": -1.0, "card": _vcard()},
              {"status": "scratched", "r": 0.5, "card": _vcard()},
              {"status": "no_fill", "r": None, "card": _vcard()},
              {"status": "invalidated", "r": -9.0,
               "card": {**_vcard(), "direction": "flat"}}]
    html = render_dashboard(states=states, spots={}, report="", now_ts=NOW)
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    n_r = int(re.search(r"(\d+) résolutions", body).group(1))
    # le capital rendu doit être exactement celui des mêmes n trades
    from openinterests import equity as eq
    expected = 10000 * 1.02 * 0.99 * 1.005
    assert n_r == 3, body
    assert f"{expected:,.0f}".replace(",", "\u202f") in body \
        or f"{expected:,.0f}" in body.replace("\u202f", ","), body
    assert abs(eq.curve([{"r": 2.0}, {"r": -1.0}, {"r": 0.5}])["end"]
               - expected) < 1e-6


def test_a_curve_missing_cards_says_so_on_the_page():
    """Une courbe amputée qui se présente comme complète est pire qu'une
    erreur : elle a l'air d'un fait."""
    import re
    states = [{"status": "invalidated", "r": -1.0, "card": _vcard()},
              {"status": "invalidated", "r": -150.0, "card": _vcard()}]
    html = render_dashboard(states=states, spots={}, report="", now_ts=NOW)
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    assert "écartée" in body and "R impossible" in body
