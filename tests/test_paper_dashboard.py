"""THE DASHBOARD — three destinations, one snapshot, numbers that reconcile.

Rendered from the TEST scenarios: a `driver-ema-v1` segment (no target: an
exit rule, a stop, a rejection, an expiry, an invalidation) followed by a
`driver-ema-v2` segment (a take profit reached, then an open trade whose
prices stopped coming). The arithmetic asserted here is the ratified one:
the P&L, the R, the win rate, the drawdown and the curve come from the
trades TAKEN and CLOSED — never from an open trade, never from a rejected or
expired signal.
"""
from __future__ import annotations

import hashlib
import re

from openinterests.research.paper import dashboard, fixtures
from openinterests.research.paper.model import (APPROVED, EXPIRED, REJECTED,
                                                D, driver_path, fmt_r, fmt_usd)
from tests.paper_scene import Scene, closes_target

BRUT = driver_path().read_bytes()
SHA = hashlib.sha256(BRUT).hexdigest()


def site():
    snap = fixtures.snapshot(driver_bytes=BRUT)
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA, fixture="t")
    return snap, dashboard.render(snap, ctx)


def texte(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&amp;", "&")


def test_the_three_destinations_and_one_page_per_trade():
    snap, pages = site()
    for nom in ("index.html", "journal.html", "performance.html"):
        assert nom in pages and "PAPER" in pages[nom]
        assert "strategies.html" not in pages[nom] and "signals.html" not in pages[nom]
    assert {f"trade-{s['n']}.html" for s in snap["signals"]} <= set(pages)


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
    assert D(p["win_rate_pct"]) == D(len(gagnes)) * 100 / len(fermes)
    cumul, pic, dd = D(0), D(0), D(0)
    for _t, cum, _dd, _n in p["series"]:
        cumul, pic = D(cum), max(pic, D(cum))
        dd = max(dd, pic - cumul)
    assert D(p["max_dd_r"]) == dd and cumul == D(p["cum_r"])

    #: what never enters those numbers
    hypo = snap["performance"]["live"]["hypothetical"]
    assert hypo[REJECTED]["n"] == 2 and hypo[EXPIRED]["n"] == 1
    assert p["signals"] == [s["n"] for s in sorted(
        fermes, key=lambda s: s["recorded"]["exit_ts"])]
    assert all(s["n"] not in p["signals"] for s in ouverts)
    assert len(p["series"]) == len(fermes)

    #: and the same figures on the three pages
    accueil, perf = texte(pages["index.html"]), texte(pages["performance.html"])
    for page in (accueil, perf):
        assert fmt_usd(p["net_usd"]) in page and fmt_r(p["cum_r"]) in page
        assert f'{p["wins"]} won' in page and f'{p["losses"]} lost' in page
    assert f'{p["win_rate_pct"]} %' in accueil and f'{p["win_rate_pct"]} %' in perf
    assert "unrealised, not counted" in perf


def test_every_trade_reads_the_same_on_the_journal_and_on_its_page():
    snap, pages = site()
    journal = texte(pages["journal.html"])
    for s in snap["signals"]:
        page = texte(pages[f"trade-{s['n']}.html"])
        assert s["intention_id"] in pages[f"trade-{s['n']}.html"]
        assert s["decision_label"] in journal and s["decision_label"] in page
        rec, ref = s["recorded"], s["reference"]
        if rec and rec["status"] == "closed":
            assert fmt_r(rec["r"]) in journal and fmt_r(rec["r"]) in page
            assert fmt_usd(rec["net"]) in page
        elif s["decision"] in (REJECTED, EXPIRED) and ref and ref["status"] == "closed":
            assert f'hypothetical {fmt_r(ref["r"])}' in journal


def test_the_two_driver_segments_are_visible_and_never_mixed():
    snap, pages = site()
    v1 = [s for s in snap["signals"] if s["driver"]["version"] == 1]
    v2 = [s for s in snap["signals"] if s["driver"]["version"] == 2]
    assert v1 and v2
    for s in v1:
        page = pages[f"trade-{s['n']}.html"]
        assert "driver-ema-v1" in page and "this version had no target" in page
        assert "Take Profit" not in texte(page)
        assert (s["recorded"] or s["reference"] or {}).get("target") is None
    cible = next(s for s in v2 if s["recorded"] and s["recorded"]["exit_kind"] == "take profit")
    page = pages[f"trade-{cible['n']}.html"]
    assert "driver-ema-v2" in page and "Take Profit" in texte(page)
    assert "take profit reached" in texte(page).lower()
    assert "Planned +" in texte(page) and "before costs" in texte(page)
    assert "no target · driver v1" in texte(pages["journal.html"])


def test_home_answers_the_ten_second_questions():
    snap, pages = site()
    accueil = texte(pages["index.html"])
    ouvert = next(s for s in snap["signals"] if s["recorded"]
                  and s["recorded"]["status"] == "open")
    rec = ouvert["recorded"]
    for valeur in (rec["fill"], rec["stop"], rec["target"]):
        assert dashboard.fmt_int(valeur) in accueil
    assert "Risk/Reward" in accueil and "1:2" in accueil
    assert "Planned, before costs" in accueil
    assert "Price data unavailable" in accueil          # the state that needs a look
    assert "kept exactly as it was, nothing closed" in accueil


def test_the_pages_are_mobile_first_and_hold_no_foreign_script():
    _snap, pages = site()
    for html in pages.values():
        assert 'name="viewport"' in html and "max-width:430px" in html
        assert re.findall(r"<script[^>]*src=", html) == []
        assert "<iframe" not in html
        assert "min-height:44px" in html.replace(" ", "")
    assert "www.tradingview.com/chart/?symbol=HYPERLIQUID%3ABTCUSDC.P" in pages["index.html"]


def test_the_paused_state_is_loud_and_says_nothing_is_evaluated():
    fichiers = dashboard.test_site(BRUT, SHA)
    pause = fichiers["test/paused.html"]
    assert "System paused" in pause and "banner crit" in pause
    assert "not evaluated" in texte(pause)
    for nom in ("test/index.html", "test/journal.html", "test/performance.html"):
        assert "TEST SCENARIOS" in fichiers[nom]


def test_the_pilot_renders_the_live_site(tmp_path):
    import importlib.util
    from pathlib import Path
    chemin = Path(__file__).resolve().parents[1] / "scripts/machine/paper.py"
    spec = importlib.util.spec_from_file_location("paper_cli_site", chemin)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    scene = Scene(tmp_path, closes_target())
    scene.pilot._render = cli.render_live
    snap = scene.run()
    accueil = (scene.paper / "site/index.html").read_text()
    assert "Waiting for you" in accueil and "Take Profit" in accueil
    assert snap["signals"][0]["intention_id"] in (scene.paper / "site/trade-1.html").read_text()
    assert (scene.paper / "site/journal.html").exists()
    scene.close()


def test_the_deployment_serves_localhost_only_and_reads_no_key_file():
    from pathlib import Path
    deploy = Path(__file__).resolve().parents[1] / "deploy"
    tableau = (deploy / "openinterests-dashboard.service").read_text()
    assert "--bind 127.0.0.1" in tableau and "EnvironmentFile" not in tableau
    pilote = (deploy / "openinterests-paper.service").read_text()
    fichiers = [l.split("=", 1)[1] for l in pilote.splitlines() if l.startswith("EnvironmentFile=")]
    assert fichiers == ["/etc/openinterests/approval.env", "/etc/openinterests/paper.env"]
    assert "ssh -N -L 8787:127.0.0.1:8787" in (deploy / "dashboard-tunnel.sh").read_text()
    assert "OnCalendar=*:*:10" in (deploy / "openinterests-paper.timer").read_text()
