"""THE DASHBOARD — one snapshot, five pages, the same values on every page.

Rendered from the TEST scenarios (the synthetic journal: exit rule, stop,
rejection with its reason, expiry, invalidation, a current status unknown)
and from a live scene run by the real pilot.
"""
from __future__ import annotations

import hashlib
import re

from openinterests.research.paper import dashboard, fixtures
from openinterests.research.paper.model import D, driver_path, fmt_r, fmt_usd
from tests.paper_scene import Scene, closes_exit_rule

BRUT = driver_path().read_bytes()
SHA = hashlib.sha256(BRUT).hexdigest()


def site():
    snap = fixtures.snapshot(driver_bytes=BRUT)
    ctx = dashboard.context(rendered=snap["generated_at"], driver_sha=SHA, fixture="t")
    return snap, dashboard.render(snap, ctx)


def texte(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&amp;", "&")


def test_the_five_pages_and_one_page_per_signal():
    snap, pages = site()
    for nom in ("index.html", "signals.html", "trades.html", "performance.html",
                "strategies.html"):
        assert nom in pages and "PAPER" in pages[nom]
    assert {f"trade-{s['n']}.html" for s in snap["signals"]} <= set(pages)


def test_every_value_is_the_same_on_every_page():
    snap, pages = site()
    signaux = texte(pages["signals.html"])
    for s in snap["signals"]:
        trade = texte(pages[f"trade-{s['n']}.html"])
        assert s["label"] in trade and s["intention_id"] in trade
        assert s["decision_label"] in signaux and s["decision_label"] in trade
        if s["reference"] and s["reference"].get("r") is not None:
            assert fmt_r(s["reference"]["r"]) in trade
        if s["recorded"] and s["recorded"].get("r") is not None:
            assert fmt_r(s["recorded"]["r"]) in trade
    tableau = re.findall(r'data-outcome="([^"]*)"', pages["signals.html"])
    assert sorted(x for x in tableau if x) == sorted(
        s["reference"]["r"] for s in snap["signals"]
        if s["reference"] and s["reference"].get("r") is not None)
    fermes = [s for s in snap["signals"] if s["recorded"] and s["recorded"]["status"] == "closed"]
    pnl = sum((D(s["recorded"]["net"]) for s in fermes), D(0))
    assert fmt_usd(pnl) in texte(pages["index.html"])
    ouvertes = sum(1 for s in snap["signals"] if s["recorded"] and s["recorded"]["status"] == "open")
    assert snap["performance"]["live"]["counts"]["open"] == ouvertes == 1
    perf = texte(pages["performance.html"])
    assert f"n = {snap['performance']['live']['all']['n']}" in perf
    assert fmt_r(snap["performance"]["live"]["all"]["cum_r"]) in texte(pages["strategies.html"])


def test_the_current_status_unknown_is_said_on_the_dashboard():
    _snap, pages = site()
    accueil = texte(pages["index.html"])
    assert "Status unknown — BTC EMA 20/50 — 1h: no closed candle for 3 decisions" in accueil
    assert "a stop touched in the gap is a stop" in accueil


def test_the_test_site_holds_the_rare_states_marked_test():
    fichiers = dashboard.test_site(BRUT, SHA)
    for nom in ("test/index.html", "test/paused.html", "test/partial.html",
                "test/stop-not-confirmed.html"):
        assert "TEST SCENARIOS" in fichiers[nom]
    assert "System paused at" in fichiers["test/paused.html"]
    for nom in ("test/partial.html", "test/stop-not-confirmed.html"):
        assert "TEST SCENARIO · cannot occur in paper" in fichiers[nom]
    assert "Rejected" in texte(fichiers["test/trade-2.html"]) and "Market context" in fichiers["test/trade-2.html"]
    assert "Invalidated" in texte(fichiers["test/trade-5.html"])


def test_no_chart_engine_only_the_tradingview_link_and_no_foreign_script():
    _snap, pages = site()
    for html in pages.values():
        assert re.findall(r"<script[^>]*src=", html) == []
        assert "<iframe" not in html
    assert "https://www.tradingview.com/chart/?symbol=HYPERLIQUID%3ABTCUSDC.P&interval=60" in pages["index.html"]


def test_the_pilot_renders_the_live_site(tmp_path):
    import importlib.util
    from pathlib import Path
    chemin = Path(__file__).resolve().parents[1] / "scripts/machine/paper.py"
    spec = importlib.util.spec_from_file_location("paper_cli_site", chemin)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    scene = Scene(tmp_path, closes_exit_rule())
    scene.pilot._render = cli.render_live
    snap = scene.run()
    accueil = (scene.paper / "site/index.html").read_text()
    assert "Signal #1" in accueil and "Awaiting approval · Telegram" in accueil
    assert (scene.paper / "site/trade-1.html").exists()
    assert snap["signals"][0]["intention_id"] in (scene.paper / "site/trade-1.html").read_text()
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
