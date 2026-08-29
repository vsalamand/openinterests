#!/usr/bin/env python3
"""End-to-end smoke on REAL data — the gap every green suite left open.

Every unit test in this repo drives fakes. Fixtures have the shapes I
thought to write; live state has the shapes the market actually produces —
a bid wall and an ask wall bucketed onto one price, a session value area
three hours old, a liquidation zone at +427%, a macro calendar with no
event inside the horizon. Each of those reached the reader through a fully
green suite, and each was found by a human or by the panel, hours later.

So: once a day, before the product goes out, run the pipeline against LIVE
state and assert the invariants that only real data can violate. No LLM
call, no Telegram, no cards — this costs nothing but the data fetch.

Two modes, both read-only:
  - with today's cached state (default when present): the exact bytes the
    brief was built on;
  - otherwise a fresh assemble, which is also the fetch-health check.

When the day's READ cache exists, the full publication gate runs on it too
(structure, provenance, reconciliation, integrity, artefacts, then the
lint), plus the renderers and a real chart screenshot. That is the whole
product path minus the generation.

Exit 0 = every invariant held. Exit 1 = at least one broke, named, with
the value that broke it. Run by cron at 05:30 UTC and by the report
workflow.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

fails: list = []
checked = 0


def check(ok: bool, label: str, detail: str = "") -> None:
    global checked
    checked += 1
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f" — {detail}" if detail
                                                    and not ok else ""))
    if not ok:
        fails.append(label)


def _load_state(asset: str, date: str) -> "tuple[dict, str]":
    cached = REPO / "briefs" / f"{date}-{asset}.state.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8")), str(cached)
    from openinterests.data.assemble import assemble_state
    return assemble_state(now_ts=int(time.time()), asset=asset,
                          trigger_profile="swing"), "live assemble"


def state_invariants(state: dict, asset: str) -> None:
    """The shapes only real data produces. Each one shipped to the reader."""
    st = state.get("structure") or {}
    spot = st.get("spot_usd")
    check(isinstance(spot, (int, float)) and spot > 0,
          f"{asset}: spot present", repr(spot))
    if not isinstance(spot, (int, float)) or not spot:
        return

    ob = state.get("orderbook") or {}
    bids = {w.get("price") for w in (ob.get("bid_walls") or [])}
    asks = {w.get("price") for w in (ob.get("ask_walls") or [])}
    check(not (bids & asks), f"{asset}: no price is both a bid and an ask wall",
          f"{sorted(bids & asks)}")

    vps = st.get("vp_session")
    if vps:
        val, vah = vps.get("val"), vps.get("vah")
        check(isinstance(val, (int, float)) and isinstance(vah, (int, float))
              and vah > val,
              f"{asset}: the session value area has width", f"{val}/{vah}")

    for side in ("long_zones", "short_zones"):
        for z in ((state.get("liquidations_hl") or {}).get(side) or []):
            px = z.get("px")
            check(isinstance(px, (int, float))
                  and abs(px - spot) / spot <= 0.15,
                  f"{asset}: liquidation zones stay inside ±15% of spot",
                  f"{side} {px} vs spot {spot}")

    macro = state.get("macro") or {}
    if macro.get("events"):
        check(macro.get("next_event_ts") is not None,
              f"{asset}: a populated calendar yields a structured next event")

    # The appendix renders the top three walls per side. A fourth one the
    # prose could cite would be unverifiable — the exact shape that made a
    # real number read as invented (panel 2026-08-06→07).
    for name in ("bid", "ask"):
        extra = (ob.get(f"{name}_walls") or [])[3:]
        check(not extra,
              f"{asset}: no {name} wall beyond the three the appendix shows",
              f"{[w.get('price') for w in extra]}")


def read_path_invariants(state: dict, asset: str, date: str) -> None:
    """The publication gate, on the day's real read. No generation."""
    cached = REPO / "briefs" / f"{date}-{asset}.read.json"
    if not cached.exists():
        print(f"SKIP  {asset}: no read cached for {date} — gate not exercised")
        return
    from openinterests.read import load_read
    from openinterests.validate import validate_read
    read = load_read(cached)
    gate = validate_read(read, state, profile="swing")
    check(not gate, f"{asset}: the day's read passes the publication gate",
          "; ".join(gate)[:300])

    from openinterests.renderers.long_form import render_long_form
    md = render_long_form(read, state)
    check(bool(md) and "### Trade plan" in md,
          f"{asset}: the brief renders from live state")

    import subprocess
    tmp_md = REPO / "data" / f".smoke-{asset}.md"
    tmp_state = REPO / "data" / f".smoke-{asset}.state.json"
    try:
        tmp_md.write_text(md, encoding="utf-8")
        tmp_state.write_text(json.dumps(state), encoding="utf-8")
        r = subprocess.run([sys.executable, str(REPO / "scripts" / "brief_lint.py"),
                            str(tmp_md), "--state", str(tmp_state)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"{asset}: the rendered brief passes the lint",
              r.stdout[-400:])
    finally:
        tmp_md.unlink(missing_ok=True)
        tmp_state.unlink(missing_ok=True)

    from openinterests.renderers.plan_chart import plan_chart_html, screenshot_html
    html = plan_chart_html(state, read)
    check(html is not None, f"{asset}: the plan chart builds from live state")
    if html:
        png = REPO / "data" / f".smoke-{asset}.png"
        try:
            check(screenshot_html(html, png),
                  f"{asset}: the chart screenshots on this host")
        finally:
            png.unlink(missing_ok=True)


# ===================================================================
# THE INTRADAY LAB. Everything above smokes the BRIEF; until 2026-08-13
# nothing smoked the lab at all — the seven-stage agent had no daily
# production verification of any kind. A scan that quietly stops
# emitting, a cache that goes stale, an emission path that drops the
# fields the readouts slice on: each would have survived for days behind
# a fully green suite, because every unit test writes its own journal.
#
# Vincent, 2026-08-13: *« Je ne veux pas apprendre que ça ne marche pas
# dans 1 semaine. »* These checks are that sentence, executable.
#
# EFFECTS, NOT WIRING (finding R-10). Not "the runner calls the scan" —
# three health checks said exactly that on the day stage 1 wrote zero
# rows. Every check below reads an ARTEFACT: a cache's freshness, a
# journal's growth, a field's presence on a real card.

#: A 5m cache older than this on a weekday means the scan is not
#: running, or the venue stopped answering. Generous on purpose — the
#: scan fires every 5 minutes, so 90 minutes is eighteen missed passes
#: and cannot be a blip.
STALE_CACHE_MIN = 90

#: Premier jour de week-end COUVERT par la strate intraday-2.8-weekend
#: (livrée le 2026-08-23 : le scan tourne 7j/7, familles de flux
#: seules). Avant cette date, samedi et dimanche étaient muets PAR
#: RÈGLE : exiger d'eux une émission serait une fausse alerte sur tout
#: l'historique. À partir d'elle, un week-end muet est une PANNE — le
#: contraire exact — et la constante est ce qui fait basculer les deux
#: contrôles ci-dessous au bon moment, sans fenêtre d'ambiguïté.
WEEKEND_LAB_SINCE = "2026-08-29"

#: Fields the readouts SLICE ON. A card missing one is not a cosmetic
#: regression: the R chain, the selection census and the aperture's
#: response curve each go blind on exactly one of them, silently, while
#: still printing a number.
REQUIRED_CTX = ("arm", "family", "strict", "aperture")


def lab_invariants(now_ts: int, data_dir: "Path | None" = None,
                   scan=None) -> None:
    """The intraday lab, on the artefacts it actually produced.

    `data_dir` and `scan` are injectable for the same reason every seam
    in this repo is: the INVARIANTS are testable against a synthetic
    directory, while the data they run on is exactly what cannot be
    faked — which is why this runs on the VPS every morning.
    """
    data = data_dir or (REPO / "data")
    if scan is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "scan", REPO / "scripts" / "intraday_scan.py")
        scan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scan)

    # 1. Every DECLARED instrument has a fresh cache. Declared, not
    #    "every cache present": an instrument added to ASSETS and never
    #    fetched is the HYPE defect, which stayed invisible precisely
    #    because a missing file looks like nothing at all.
    from openinterests.intraday import session as S
    # DEPUIS LA STRATE WEEK-END (2026-08-23) le scan tourne 7 jours sur
    # 7 : la fraîcheur se juge tous les jours, sinon un scan mort le
    # samedi resterait invisible jusqu'au lundi — vert par absence, la
    # classe exacte que ce fichier existe pour fermer. La bascule est
    # datée (WEEKEND_LAB_SINCE) pour ne pas accuser l'historique.
    today_iso = datetime.fromtimestamp(now_ts, timezone.utc).date().isoformat()
    weekday = (S.is_weekday(S.day_of(now_ts))
               or today_iso >= WEEKEND_LAB_SINCE)
    for asset in scan.ASSETS:
        # LE NOM DE FICHIER EST CELUI DU SCAN, JAMAIS RECOMPOSÉ (premier
        # faux « perte amont » du 2026-08-16) : le scan slugifie le `:`
        # des noms HIP-3 (`scan_5m_xyz-SP500.jsonl`) ; ce check
        # recomposait le chemin à la main avec le deux-points et a lu
        # « absent » pendant trois jours des caches bien vivants — le
        # défaut jumeau, dans un nom de fichier.
        path = data / scan.cache_path(asset).name
        rows = _tail_ts(path)
        check(rows is not None and rows > 0,
              f"lab: {asset} has a 5m cache with candles in it",
              f"{path.name} absent or empty")
        if rows and weekday:
            age = (now_ts - rows) / 60
            check(age <= STALE_CACHE_MIN,
                  f"lab: {asset}'s 5m cache is fresh",
                  f"last candle {age:.0f} min old (limit {STALE_CACHE_MIN})")

    # 2. A venue with no taker split must not be carrying one. A
    #    fabricated `tb` would put the instrument in permanent
    #    capitulation, and it would look like a signal, not a bug.
    for asset in scan.ASSETS:
        if scan.has_taker_flow(asset):
            continue
        rows = _rows(data / scan.cache_path(asset).name)
        check(all("tb" not in r for r in rows),
              f"lab: {asset} carries no fabricated taker split",
              f"{sum(1 for r in rows if 'tb' in r)} candle(s) with tb")

    # 3. The journal is GROWING and its cards carry what the readouts
    #    slice on. Checked on the most recent cards only: a regression
    #    shows up at the head, and history is allowed to predate a field.
    events = _rows(data / "filtered_cards.jsonl")
    emitted = [e for e in events if e.get("event") == "emitted"]
    check(bool(emitted), "lab: the witness journal holds emitted cards")
    # LA POPULATION DU CHECK EST CELLE QUI PORTE CES CHAMPS (premier
    # rouge du report planifié, 2026-08-16) : le journal témoin est
    # PARTAGÉ — le bras filtré swing y écrit aussi, sans `family`/
    # `strict`/`aperture`, qui sont des tampons du labo intraday. Et la
    # FENÊTRE est celle du labo, pas celle du journal partagé (deuxième
    # rouge, le soir même) : un week-end où seul le bras swing écrit
    # remplissait `emitted[-10:]` de cartes swing, et le labo — fermé le
    # week-end par construction — disparaissait de la fenêtre sans être
    # en panne. Filtrer d'abord, fenêtrer ensuite.
    lab_cards = [e["card"] for e in emitted
                 if e.get("card")
                 and str(e["card"].get("ruleset") or "")
                 .startswith("intraday-2")]
    for card in lab_cards[-10:]:
        ctx = card.get("context") or {}
        if ctx.get("arm") == "null":
            continue          # the null arm is deterministic, no scoring
        missing = [k for k in REQUIRED_CTX if k not in ctx]
        check(not missing,
              f"lab: recent card carries every sliced field "
              f"({card.get('ruleset')})",
              f"missing {missing}")
    # UN FILTRE QUI EXCUSE TOUTES LES CARTES EST UN LABO MORT LU VERT
    # (finding [Q5] du gate sur le correctif de population lui-même),
    # mais l'invariant exact est TEMPOREL, pas positionnel : le null arm
    # émet une carte par actif chaque jour ouvré par construction
    # (`null_setup`, hash-seeded), donc la plus récente émission du labo
    # doit dater du dernier jour ouvré de scan — vendredi quand le smoke
    # tourne samedi, dimanche ou lundi matin. Plus ancienne = un jour de
    # scan entier sans une seule carte, une panne, jamais le calendrier.
    today = datetime.fromtimestamp(now_ts, timezone.utc).date()
    last_scan_day = today - timedelta(days=1)
    # Un jour de week-end n'est plus « pas un jour de scan » depuis la
    # strate intraday-2.8-weekend : le bras null émet aussi le samedi et
    # le dimanche. On ne recule par-dessus que les week-ends ANTÉRIEURS
    # à la bascule — sinon le premier lundi couvert exigerait du
    # dimanche une émission que l'ancien code n'a jamais faite (fausse
    # alerte de transition), et à l'inverse un samedi mort après la
    # bascule resterait couvert par le vendredi (vert par absence).
    while (last_scan_day.weekday() >= 5
           and last_scan_day.isoformat() < WEEKEND_LAB_SINCE):
        last_scan_day -= timedelta(days=1)
    newest = str((lab_cards[-1] if lab_cards else {})
                 .get("created_at") or "")[:10]
    check(bool(lab_cards) and newest >= last_scan_day.isoformat(),
          "lab: the newest intraday-2.x emission dates from the last "
          "scan weekday (a lab silent across a scan day is down, not "
          "unlucky)",
          f"newest {newest or 'none'} < {last_scan_day.isoformat()}")

    # 4. The chain still telescopes on the REAL journal. The identity is
    #    asserted inside the code, so running it here is what turns that
    #    assert into a daily guarantee rather than a claim.
    sys.path.insert(0, str(REPO / "analysis"))
    import r_attribution as ra
    try:
        result = ra.read(data / "filtered_cards.jsonl")
        check(bool(result["cohorts"]), "lab: the R chain reads the journal")
        ra.render(result)      # raises if an aggregate drops an axis
        check(True, "lab: the R chain renders and stays stratified")
    except Exception as e:  # noqa: BLE001
        check(False, "lab: the R chain reads and renders",
              f"{type(e).__name__}: {e}")

    # 5. Stage 1's pool exists. The file IS the effect — the runner
    #    calling the harvest is not (R-10).
    pool = data / "idea_pool.jsonl"
    check(pool.exists() and bool(_rows(pool)),
          "lab: stage 1's idea pool exists and holds ideas")


def _rows(path: Path) -> list:
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def _tail_ts(path: Path) -> "int | None":
    rows = _rows(path)
    return rows[-1].get("t") if rows else (0 if path.exists() else None)


def main(argv=None) -> int:
    import argparse
    from datetime import datetime, timezone
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--assets", default="BTC,ETH")
    ap.add_argument("--date", default=None)
    ap.add_argument("--no-lab", action="store_true",
                    help="skip the intraday-lab checks (brief-only run)")
    args = ap.parse_args(argv)
    date = args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for asset in [a.strip().upper() for a in args.assets.split(",") if a.strip()]:
        try:
            state, source = _load_state(asset, date)
        except Exception as e:  # noqa: BLE001 — a fetch failure IS a finding
            check(False, f"{asset}: state available", f"{type(e).__name__}: {e}")
            continue
        print(f"--- {asset} ({source}) ---")
        state_invariants(state, asset)
        read_path_invariants(state, asset, date)
    if not args.no_lab:
        print("--- intraday lab ---")
        try:
            lab_invariants(int(time.time()))
        except Exception as e:  # noqa: BLE001 — a crash here IS a finding
            check(False, "lab: the smoke runs at all",
                  f"{type(e).__name__}: {e}")
    print(f"\nsmoke: {checked} check(s), {len(fails)} failure(s)")
    for f in fails:
        print(f"  - {f}")
    # LA TRACE DATÉE DE SA PROPRE EXÉCUTION (phase 0d de la roadmap) : la
    # sortie du smoke part dans cron.log SANS horodatage exploitable — le
    # watchdog ne peut pas dire « le smoke a tourné il y a moins de 48 h »
    # sans une trace que le mécanisme écrit lui-même. Écrite que le smoke
    # soit vert ou rouge : l'observable est « il a TOURNÉ », le verdict
    # voyage dans la même ligne. Best-effort — une trace ne casse pas un
    # smoke.
    try:
        (REPO / "data" / "smoke_last.json").write_text(json.dumps(
            {"ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
             "checked": checked, "failures": len(fails)},
            sort_keys=True), encoding="utf-8")
    except OSError:
        pass
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
