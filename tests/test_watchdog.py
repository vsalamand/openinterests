"""PHASE 0d DE LA ROADMAP (docs/PRODUIT-ROADMAP.md) — le moniteur
d'exécution du VPS.

Le défaut central mesuré par la roadmap : cinq décisions testées, cinq
trous entre la décision et le code qui s'exécute, tous trouvés par un
humain lisant cron.log à la main. Ce qui est asséré ici : la table lit
des EFFETS datés (jamais des invocations), « jamais observé » est rouge
(la classe « jamais tourné » = « pas encore l'heure » est celle du 13
août), l'alerte part sur le bot AGENT quand un mécanisme est rouge, et
le watchdog écrit la trace datée de son propre passage.
"""
from __future__ import annotations

import importlib.util as ilu
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _wd():
    s = ilu.spec_from_file_location("watchdog", REPO / "deploy" / "watchdog.py")
    m = ilu.module_from_spec(s)
    s.loader.exec_module(m)
    return m


NOW = datetime(2026, 9, 15, 7, 40, tzinfo=timezone.utc).timestamp()


def test_verdict_reds_beyond_budget_and_never_observed():
    wd = _wd()
    rows = [
        ("frais", NOW - 3600, 48, "a"),           # 1 h — vert
        ("périmé", NOW - 60 * 3600, 48, "b"),     # 60 h — rouge
        ("jamais", None, 48, "c"),                # jamais tourné — rouge
        ("hebdo frais", NOW - 5 * 86400, 9 * 24, "d"),   # 5 j / 9 j — vert
    ]
    reds, lines = wd.verdict(rows, NOW)
    assert [r[0] for r in reds] == ["périmé", "jamais"]
    assert any("ROUGE" in ln and "périmé" in ln for ln in lines)
    assert any("jamais observé" in ln for ln in lines)


def test_commissioning_window_is_waiting_not_red():
    """« Jamais observé » pendant les 3 jours de mise en service d'un
    mécanisme NEUF est de l'attente — passé la fenêtre, c'est une panne."""
    wd = _wd()
    since = datetime(2026, 9, 14, tzinfo=timezone.utc).strftime("%Y-%m-%d")
    rows = [("neuf", None, 48, "x", since)]
    reds, lines = wd.verdict(rows, NOW)          # J+1 — attente
    assert reds == [] and any("attente" in ln for ln in lines)
    later = NOW + 4 * 86400                      # J+5 — rouge
    reds, _ = wd.verdict(rows, later)
    assert [r[0] for r in reds] == ["neuf"]


def _repo(tmp_path, *, fresh: bool) -> Path:
    """Un dépôt de test : chaque observable présent et daté (fresh) ou
    absent/périmé (not fresh)."""
    root = tmp_path / "repo"
    (root / "data").mkdir(parents=True)
    (root / "briefs").mkdir()
    pub = tmp_path / "www"
    pub.mkdir()
    now = datetime.fromtimestamp(NOW, timezone.utc)
    today = now.strftime("%Y-%m-%d")
    stamp = now.strftime("%Y-%m-%dT%H:%MZ")
    (root / "data" / "cron.log").write_text(
        f"=== {stamp} run ===\n" if fresh else "vieux bruit\n",
        encoding="utf-8")
    if fresh:
        (root / "data" / "market_history.jsonl").write_text(
            json.dumps({"date": today, "asset": "BTC"}) + "\n",
            encoding="utf-8")
        (root / "data" / "scan_5m_BTC.jsonl").write_text("{}\n",
                                                         encoding="utf-8")
        (root / "data" / "hlflow_5m_BTC.jsonl").write_text("{}\n",
                                                           encoding="utf-8")
        (root / "data" / "smoke_last.json").write_text(json.dumps(
            {"ts": stamp, "checked": 38, "failures": 0}), encoding="utf-8")
        (root / "data" / "filtered_cards.jsonl").write_text(
            json.dumps({"card_id": "xs-1", "ts": stamp}) + "\n",
            encoding="utf-8")
        (root / "briefs" / f"{today}-stage7.md").write_text("s7",
                                                            encoding="utf-8")
        (root / "briefs" / f"{today}-calibration.md").write_text(
            "cal", encoding="utf-8")
        (pub / "index.html").write_text("<html>", encoding="utf-8")
        stamp_ts = NOW - 1800
        for p in (root / "data").iterdir():
            os.utime(p, (stamp_ts, stamp_ts))
        os.utime(pub / "index.html", (stamp_ts, stamp_ts))
    return root


def test_collect_reads_dated_effects(tmp_path):
    wd = _wd()
    root = _repo(tmp_path, fresh=True)
    rows = wd.collect(repo=root, public_dir=tmp_path / "www")
    by_name = {r[0]: r for r in rows}
    assert by_name["run quotidien (market_history)"][1] is not None
    assert by_name["runners (en-têtes cron.log)"][1] is not None
    assert by_name["smoke 05:30"][1] is not None
    # PAS de ligne x-setups : les lignes `xs-` mesurent le rendement de
    # Grok, pas l'exécution — les jours calmes sont un WARN (décision du
    # 2026-08-23, health_check.x_setups_quiet), jamais un rouge watchdog.
    assert "capture x-setups (journal)" not in by_name
    # le dépôt de test n'est pas un dépôt git : la revue hebdo n'a pas
    # d'effet observable ici — et c'est bien « jamais », pas un crash
    assert by_name["revue hebdo livrée (deploy/.notify)"][1] is None
    reds, _ = wd.verdict(rows, NOW)
    assert [r[0] for r in reds] == ["revue hebdo livrée (deploy/.notify)"]


def test_decommissioned_v4_rows_are_retired_not_red(tmp_path):
    """Constat de l'audit hebdo du 2026-09-06 : la DECOMMISSION GUARD
    (2026-08-31, V5.2 partie 13) éteint market_history/scan/dashboard pour
    de bon — les compter rouges serait crier au loup sur un mécanisme mort
    par décision. La ligne « runners » reste surveillée : sa propre trace
    datée (que le guard imprime, et que rien ne lisait) prouve que cron +
    pull + re-exec tournent toujours."""
    wd = _wd()
    root = _repo(tmp_path, fresh=False)
    (root / "deploy").mkdir(parents=True, exist_ok=True)
    (root / "deploy" / ".decommissioned").write_text("", encoding="utf-8")
    now = datetime.fromtimestamp(NOW, timezone.utc)
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    (root / "data" / "cron.log").write_text(
        f"{stamp} decommissioned: run-daily.sh exits (V5.2 partie 13)\n",
        encoding="utf-8")
    rows = wd.collect(repo=root, public_dir=tmp_path / "www")
    by_name = {r[0]: r for r in rows}
    assert "run quotidien (market_history)" not in by_name
    assert "scan intraday (cache 5m)" not in by_name
    assert "dashboard servi (index.html)" not in by_name
    assert by_name["runners (en-têtes cron.log)"][1] is not None
    reds, _ = wd.verdict(rows, NOW)
    assert "runners (en-têtes cron.log)" not in [r[0] for r in reds]


def test_main_alerts_on_the_agent_bot_and_writes_its_trace(tmp_path):
    """Un dépôt aux mécanismes morts : l'alerte part sur le bot AGENT
    (jamais le bot BRIEF — il est en shadow), la trace datée s'écrit, et
    la sortie est non nulle."""
    wd = _wd()
    root = _repo(tmp_path, fresh=False)
    sends = []
    rc = wd.main(env={"OI_TG_TOKEN_AGENT": "tok-agent",
                      "OI_TG_CHAT_AGENT": "chat",
                      "TELEGRAM_BOT_TOKEN": "tok-brief",
                      "TELEGRAM_CHAT_ID": "c"},
                 send=lambda t, c, x: sends.append((t, c, x)),
                 now_ts=NOW, repo=root, public_dir=tmp_path / "www")
    assert rc == 1
    assert len(sends) == 1
    token, chat, text = sends[0]
    assert token == "tok-agent" and chat == "chat"
    assert "WATCHDOG" in text and "budget" in text
    state = json.loads((root / "data" / "watchdog_state.json").read_text(
        encoding="utf-8"))
    assert state["reds"] and state["mechanisms"] >= 8


def test_main_is_quiet_when_everything_is_green(tmp_path):
    """Vert = AUCUN message (une alerte quotidienne verte est du bruit
    qu'on apprend à ignorer) — mais la trace s'écrit quand même : le
    silence du watchdog doit rester distinguable de sa mort."""
    wd = _wd()
    root = _repo(tmp_path, fresh=True)
    now = NOW
    wd.collect = lambda repo=None, public_dir=None: [
        ("m", now - 3600, 48, "d")]
    sends = []
    rc = wd.main(env={"OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "c"},
                 send=lambda *a: sends.append(a), now_ts=NOW,
                 repo=root, public_dir=tmp_path / "www")
    assert rc == 0 and sends == []
    state = json.loads((root / "data" / "watchdog_state.json").read_text(
        encoding="utf-8"))
    assert state["reds"] == []


def test_health_check_replays_the_table_and_reads_the_trace(tmp_path):
    """Le critère de fin de phase 0d est DANS health_check : la table est
    rejouée (un état périmé ne tient rien au vert), et la trace du
    watchdog lui-même est un mécanisme contrôlé — absente au-delà de la
    fenêtre de mise en service, c'est un échec."""
    hc_src = (REPO / "deploy" / "health_check.py").read_text(
        encoding="utf-8")
    assert "_wd.collect(repo=REPO)" in hc_src
    assert "_wd.verdict(_rows, _now)" in hc_src
    # la trace du watchdog est UNE LIGNE de la même table, jugée par le
    # même verdict() — la fenêtre de mise en service n'a qu'une
    # implémentation (constat twin-surfaces de la revue de code)
    assert '"watchdog lui-même (trace datée)"' in hc_src \
        or "watchdog lui-même (trace datée)" in hc_src
    assert "watchdog_state.json" in hc_src
    # et le câblage : le runner installe le cron, le smoke écrit sa trace
    daily = (REPO / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    assert "deploy/watchdog.py" in daily and "WATCHDOG_LINE" in daily
    smoke = (REPO / "deploy" / "smoke.py").read_text(encoding="utf-8")
    assert "smoke_last.json" in smoke


def test_alert_text_is_readable_first_pass():
    """TLDR obligatoire, toujours (2026-08-23) : le message du matin dit
    le mécanisme, depuis quand, où regarder — pas de jargon interne."""
    wd = _wd()
    text = wd.alert_text([("smoke 05:30", NOW - 60 * 3600, 48,
                           "data/smoke_last.json")], 10, NOW)
    assert "WATCHDOG" in text
    assert "smoke 05:30" in text
    assert "Regarder : data/smoke_last.json" in text
    assert "9/10" in text
