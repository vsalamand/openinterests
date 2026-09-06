#!/usr/bin/env python3
"""LE MONITEUR D'EXÉCUTION DU VPS — phase 0d de la roadmap
(docs/PRODUIT-ROADMAP.md, partie 7, question 1 : « est-ce que ça tourne ? »).

LE DÉFAUT CENTRAL, MESURÉ (roadmap, partie 3) : cinq décisions testées au
hasard, cinq trous entre la décision et le code qui s'exécute — et chaque
trou a été trouvé par un humain lisant cron.log à la main, des jours plus
tard. Ce script rend la question mécanique : pour chaque mécanisme vivant,
la date de son DERNIER EFFET OBSERVABLE — jamais son dernier déploiement,
jamais « le code existe », jamais « les tests passent ». Rouge au-delà de
son budget (48 h par défaut ; les mécanismes hebdomadaires portent le
leur).

DEUX CONTRAINTES D'ARCHITECTURE, toutes deux de la roadmap :

* Il tourne SUR le VPS, par cron (invariant 6 : aucun mécanisme de
  surveillance ne dépend uniquement de GitHub Actions). L'instrument qui
  détecte les défauts de liaison ne peut pas avoir son point de
  défaillance unique hors de la machine qu'il surveille. report.yml
  continue de lire health_check — c'est la SECONDE couche, plus la seule.
* Il ALERTE au niveau « message du matin » (partie 7) : un mécanisme sans
  effet depuis 48 h part sur le bot AGENT — le canal que Vincent lit déjà
  chaque jour — jamais sur le bot BRIEF (en shadow), jamais dans un log
  que rien ne lit.

CE QU'IL N'EST PAS : l'écran 2 (« est-ce que ça fait ce que je crois ? »)
et l'écran 3 (« je gagne ou je perds ? ») arrivent aux phases 8-9. Un
tableau qui mélange « le cron n'a pas tourné » et « je suis en drawdown »
ne permet de réagir correctement à aucun des deux.

SON PROPRE EFFET EST OBSERVABLE : chaque tir écrit
data/watchdog_state.json (horodatage + verdict), et health_check FAIL si
cette trace a plus de 48 h — le watchdog est un mécanisme vivant comme
les autres, surveillé par la couche qui le double.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

#: Le budget par défaut de la roadmap : « rouge au-delà de 48 heures ».
DEFAULT_BUDGET_H = 48

#: La page servie — même chemin que health_check.shadow_is_visible.
PUBLIC_DIR = Path("/var/www/openinterests")

#: Mise en service du watchdog. Borne la période où « jamais observé »
#: est un état normal pour SA propre trace (même motif que STAGE7_SINCE :
#: sans borne, « jamais tourné » et « pas encore l'heure » sont rendus
#: identiques, la classe du 13 août).
WATCHDOG_SINCE = "2026-08-29"

_RUN_HEADER = re.compile(
    r"=== (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z) (?:intraday )?run ===")

#: La ligne que la DECOMMISSION GUARD imprime (run-daily.sh, run-intraday.sh,
#: 2026-08-31) avant de sortir sans travail produit — sa propre note dit déjà
#: « the watchdog reads it as the mechanism's observable effect », mais rien
#: ne la lisait : le format ne matchait pas _RUN_HEADER (pas de literal
#: `run ===`, secondes incluses). Sans ce second motif, un runner qui
#: s'auto-neutralise correctement chaque jour lit comme un runner mort.
_DECOMMISSION_LINE = re.compile(
    r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z) decommissioned: .* exits")


def _ts(iso: str) -> "float | None":
    """Unix ts d'un horodatage maison (YYYY-MM-DDTHH:MMZ) ou date nue."""
    for fmt in ("%Y-%m-%dT%H:%MZ", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(iso, fmt).replace(
                tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
    try:  # dernier recours : ISO complet, offset inclus
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _iso(ts: "float | None") -> str:
    if ts is None:
        return "jamais"
    return datetime.fromtimestamp(ts, timezone.utc).strftime(
        "%Y-%m-%dT%H:%MZ")


def _tail(path: Path, nbytes: int = 400_000) -> str:
    """La fin d'un fichier potentiellement gros — cron.log grandit sans
    borne et le watchdog n'a besoin que des derniers jours."""
    try:
        with path.open("rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - nbytes))
            return fh.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def _mtime(path: Path) -> "float | None":
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def _last_jsonl_ts(path: Path, *, needle: str = "",
                   field: str = "ts") -> "float | None":
    """Le `field` de la DERNIÈRE ligne (contenant `needle`) d'un journal."""
    best = None
    for ln in _tail(path).splitlines()[::-1]:
        if needle and needle not in ln:
            continue
        try:
            row = json.loads(ln)
        except ValueError:
            continue
        got = _ts(str(row.get(field) or ""))
        if got is not None:
            best = got
            break
    return best


def _git_last_commit_ts(repo: Path, relpath: str) -> "float | None":
    try:
        r = subprocess.run(
            ["git", "log", "-1", "--format=%ct", "--", relpath],
            cwd=repo, capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip()) if r.stdout.strip() else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def collect(repo: "Path | None" = None,
            public_dir: "Path | None" = None) -> list:
    """[(nom, dernier effet ts|None, budget h, détail)] — LA table.

    Chaque observable est un EFFET (une ligne journalisée, un fichier
    écrit, un commit), jamais une invocation. Les budgets hebdomadaires
    (9 j) couvrent l'étape 7, la calibration et la revue — un dimanche
    manqué se voit le mardi, pas trois semaines plus tard.
    """
    root = Path(repo) if repo else REPO
    pub = Path(public_dir) if public_dir else PUBLIC_DIR
    data = root / "data"
    rows = []

    # LE PIPELINE V4 EST DÉCOMMISSIONNÉ (2026-08-31, go de Vincent, V5.2
    # partie 13) : run-daily.sh/run-intraday.sh sortent avant tout travail
    # produit dès que `deploy/.decommissioned` existe. market_history, le
    # cache scan et le dashboard ne bougeront donc plus JAMAIS — les
    # compter rouges serait crier au loup pour un mécanisme mort par
    # décision, pas par panne (constat de l'audit hebdo du 2026-09-06).
    decommissioned = (root / "deploy" / ".decommissioned").exists()

    # 1. Le run quotidien — l'archive market_history est écrite par CHAQUE
    # run avant tout garde (série quotidienne irrécupérable) : c'est la
    # preuve que le python du runner a tourné, shadow ou pas.
    if not decommissioned:
        rows.append(("run quotidien (market_history)",
                     _last_jsonl_ts(data / "market_history.jsonl",
                                    field="date"),
                     DEFAULT_BUDGET_H, "data/market_history.jsonl"))

    # 2. Les runners eux-mêmes — les en-têtes datés de cron.log. Reste
    # surveillé même décommissionné : la ligne DECOMMISSION GUARD est
    # elle-même l'effet observable qui prouve que cron + pull + re-exec
    # tournent toujours (voir _DECOMMISSION_LINE).
    tail = _tail(data / "cron.log")
    headers = _RUN_HEADER.findall(tail)
    last = _ts(headers[-1]) if headers else None
    if decommissioned:
        decom = _DECOMMISSION_LINE.findall(tail)
        if decom:
            decom_ts = _ts(decom[-1])
            if decom_ts is not None and (last is None or decom_ts > last):
                last = decom_ts
    rows.append(("runners (en-têtes cron.log)", last,
                 DEFAULT_BUDGET_H, "data/cron.log"))

    # 3. Le scan intraday-2.1 (*/5, fenêtre 07-21 UTC semaine) — 72 h pour
    # couvrir le week-end hors fenêtre sans faux rouge le lundi matin.
    if not decommissioned:
        rows.append(("scan intraday (cache 5m)",
                     _mtime(data / "scan_5m_BTC.jsonl"),
                     72, "data/scan_5m_BTC.jsonl"))

    # 4. Le collecteur hlflow — le défaut du 13 août est « le daemon tourne
    # et n'écrit RIEN » : l'observable est donc les OCTETS (mtime du
    # journal le plus récent), jamais systemctl status.
    hl = sorted(data.glob("hlflow_5m_*.jsonl"), key=lambda p: _mtime(p) or 0)
    rows.append(("collecteur hlflow (octets écrits)",
                 _mtime(hl[-1]) if hl else None,
                 DEFAULT_BUDGET_H, "data/hlflow_5m_*.jsonl"))

    # 5. Le smoke de 05:30 — sa trace datée (phase 0d), verdict inclus.
    smoke_ts, smoke_note = None, "data/smoke_last.json"
    sl = data / "smoke_last.json"
    if sl.exists():
        try:
            row = json.loads(sl.read_text(encoding="utf-8"))
            smoke_ts = _ts(str(row.get("ts") or ""))
            if row.get("failures"):
                smoke_note += f" — {row['failures']} échec(s) au dernier tir"
        except (ValueError, OSError):
            pass
    # `since` : la trace n'existe que depuis la phase 0d, et le VPS ne
    # prend le code qu'au reset de 06:33 — le premier smoke TRACÉ arrive
    # donc à J+2. « Jamais observé » pendant la mise en service est de
    # l'attente, pas une panne.
    rows.append(("smoke 05:30", smoke_ts, DEFAULT_BUDGET_H, smoke_note,
                 "2026-08-29"))

    # 6. Le dashboard servi — la page que Vincent ouvre, pas le renderer.
    # Écrit par daily_brief.py, lui-même derrière la DECOMMISSION GUARD.
    if not decommissioned:
        rows.append(("dashboard servi (index.html)",
                     _mtime(pub / "index.html"),
                     DEFAULT_BUDGET_H, str(pub / "index.html")))

    # PAS DE LIGNE X-SETUPS ICI (constat de la revue de code sur la
    # première version) : les lignes `xs-` du journal mesurent le
    # RENDEMENT de Grok, pas l'exécution de la capture — un week-end
    # calme où chaque candidat meurt sur les gardes déterministes est
    # sain et aurait sonné rouge. La décision du 2026-08-23 met les
    # jours calmes au niveau WARN, et ce WARN vit déjà dans
    # health_check.x_setups_quiet. Une ligne d'exécution exigerait une
    # trace datée écrite par x_setups lui-même (le motif smoke_last) —
    # à poser le jour où ce mécanisme le mérite, pas en le mesurant mal.

    # 7-8. Les lectures du dimanche — hebdomadaires, budget 9 jours.
    for name, glob in (("étape 7 (dimanche)", "*-stage7.md"),
                       ("calibration par axe (dimanche)",
                        "*-calibration*.md")):
        reports = sorted((root / "briefs").glob(glob)) \
            if (root / "briefs").exists() else []
        rows.append((name,
                     _ts(reports[-1].name[:10]) if reports else None,
                     9 * 24, f"briefs/{glob}"))

    # 9. La revue hebdomadaire LIVRÉE — le commit de deploy/.notify, la
    # même autorité que le Routine-watchdog du lundi : pas d'API GitHub,
    # le dépôt local suffit.
    rows.append(("revue hebdo livrée (deploy/.notify)",
                 _git_last_commit_ts(root, "deploy/.notify"),
                 9 * 24, "git log -- deploy/.notify"))
    return rows


def verdict(rows: list, now_ts: float) -> "tuple[list, list]":
    """(rouges, lignes formatées) — un mécanisme est ROUGE si son dernier
    effet est plus vieux que son budget, ou n'a JAMAIS été observé :
    « jamais tourné » et « pas encore l'heure » rendus identiques est la
    classe de défaut que ce script existe pour fermer."""
    reds, lines = [], []
    for row in rows:
        name, last, budget_h, detail = row[:4]
        since = row[4] if len(row) > 4 else None
        if last is None and since:
            s = _ts(since)
            if s is not None and now_ts < s + 3 * 86400:
                lines.append(f"attente  {name} — mis en service {since}, "
                             "premier effet pas encore attendu")
                continue
        age_h = None if last is None else (now_ts - last) / 3600
        red = age_h is None or age_h > budget_h
        mark = "ROUGE" if red else "ok   "
        age_txt = "jamais observé" if age_h is None else f"{age_h:.0f} h"
        lines.append(f"{mark}  {name} — dernier effet {_iso(last)} "
                     f"({age_txt}, budget {budget_h} h) [{detail}]")
        if red:
            reds.append((name, last, budget_h, detail))
    return reds, lines


def _load_env(repo: Path) -> dict:
    """Les secrets du VPS — le cron appelle ce script sans passer par un
    runner, donc sans `.env` chargé. Parse minimal, jamais exécuté."""
    import os
    env = dict(os.environ)
    p = repo / ".env"
    if not p.exists():
        return env
    try:
        for ln in p.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if not ln or ln.startswith("#") or "=" not in ln:
                continue
            if ln.startswith("export "):
                ln = ln[len("export "):]
            k, _, v = ln.partition("=")
            env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except OSError:
        pass
    return env


def alert_text(reds: list, total: int, now_ts: float) -> str:
    """Le « message du matin » de la partie 7 — court, actionnable, sans
    jargon interne : chaque ligne dit le mécanisme, depuis quand, où
    regarder."""
    head = (f"🔴 WATCHDOG VPS — {len(reds)} mécanisme(s) sans effet "
            f"observable ({_iso(now_ts)})")
    body = []
    for name, last, budget_h, detail in reds:
        since = "jamais observé" if last is None else f"depuis {_iso(last)}"
        body.append(f"• {name} — {since} (budget {budget_h} h). "
                    f"Regarder : {detail}")
    body.append(f"{total - len(reds)}/{total} mécanismes verts. "
                "Détail complet : data/cron.log (section watchdog).")
    return "\n".join([head] + body)


def main(argv=None, *, env=None, send=None, now_ts=None,
         repo=None, public_dir=None) -> int:
    root = Path(repo) if repo else REPO
    now = now_ts if now_ts is not None else datetime.now(
        timezone.utc).timestamp()
    if not (root / "data" / "cron.log").exists() and repo is None:
        # Un checkout de dev n'a pas de production à surveiller.
        print("watchdog: pas de data/cron.log — rien à surveiller ici")
        return 0
    rows = collect(repo=root, public_dir=public_dir)
    reds, lines = verdict(rows, now)
    print(f"--- watchdog {_iso(now)} ---")
    for ln in lines:
        print(ln)
    # La trace de SON propre effet — ce que health_check lit.
    try:
        (root / "data" / "watchdog_state.json").write_text(json.dumps(
            {"ts": _iso(now), "mechanisms": len(rows),
             "reds": [r[0] for r in reds]}, sort_keys=True),
            encoding="utf-8")
    except OSError:
        print("watchdog: état non écrit (disque ?)")
    if reds:
        text = alert_text(reds, len(rows), now)
        e = env if env is not None else _load_env(root)
        token = e.get("OI_TG_TOKEN_AGENT") or e.get("TELEGRAM_BOT_TOKEN")
        chat = e.get("OI_TG_CHAT_AGENT") or e.get("TELEGRAM_CHAT_ID")
        sender = send
        if sender is None:
            from openinterests.notify.telegram import send_message

            def sender(tok, ch, txt):
                return send_message(tok, ch, txt)
        if token and chat:
            try:
                sender(token, chat, text)
                print("watchdog: alerte envoyée sur le bot AGENT")
            except Exception as exc:  # noqa: BLE001 — l'alerte ne plante pas le tir
                print(f"watchdog: envoi Telegram en échec "
                      f"({type(exc).__name__}: {str(exc)[:200]})")
        else:
            print("watchdog: pas de jeton Telegram — alerte non envoyée, "
                  "le rouge reste lisible ci-dessus")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
