"""The dashboard, as a page — one self-contained HTML file.

Vincent, 2026-08-08: *"je préfère un Dashboard html pour le suivi des
états"*, after arbitrating the split that sent EVENTS to the trading-agent
bot and STATE to the dashboard. Telegram is structurally bad at tables, and
the state half is tables: what is carried, what it risks, how the cohort is
progressing toward its verdict.

WHY A PAGE AND NOT A MESSAGE. State has no cadence at all during
calibration — no capital moves, so nothing about it is urgent. A message
has to be pushed on some rhythm and that rhythm was always an artefact of
the medium. A page is read when the reader wants it, and it can hold what a
chat cannot.

IT READS, IT NEVER WRITES. That is what keeps it non-contaminating under
the VALIDATION clauses: the round-1 verdict depends on what is EMITTED, on
the resolver and on the journal, and this module opens none of them for
writing. Nothing here may ever change a card.

Self-contained by construction, like `renderers/interactive.py`: no CDN, no
external font, no analytics. The page is served behind a password and
carries `no-store`; a request to a third party would leak the very thing
that protects.
"""
from __future__ import annotations

import html
from datetime import datetime, timezone

#: One palette, the products' own — a dashboard that looks like a different
#: system than the briefs is a dashboard the reader reads as someone else's.
_CSS = """
:root{--bg:#131517;--fg:#e8e6e1;--dim:#9aa0a6;--line:#262a2e;
  --long:#43c58a;--short:#e07a77;--warn:#e0a458}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
  font:16px/1.55 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  padding:24px 18px 64px;max-width:820px;margin:0 auto}
h1{font-size:21px;margin:0 0 2px;letter-spacing:.01em}
h2{font-size:13px;letter-spacing:.09em;text-transform:uppercase;
  color:var(--dim);margin:34px 0 10px;font-weight:600}
.sub{color:var(--dim);font-size:14px;margin:0 0 8px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th{text-align:left;font-size:12px;letter-spacing:.06em;color:var(--dim);
  text-transform:uppercase;font-weight:600;padding:0 10px 6px 0}
td{padding:7px 10px 7px 0;border-top:1px solid var(--line);font-size:15px}
td.n,th.n{text-align:right;padding-right:0}
.long{color:var(--long)}.short{color:var(--short)}.warn{color:var(--warn)}
.big{font-size:26px;letter-spacing:-.01em}
.k{color:var(--dim);font-size:13px}
.wrap{overflow-x:auto}
img{max-width:100%;height:auto;border-radius:6px;margin-top:12px;
  border:1px solid var(--line)}
footer{color:var(--dim);font-size:13px;margin-top:44px;
  border-top:1px solid var(--line);padding-top:12px}
.stopbar{height:4px;background:var(--line);border-radius:2px;min-width:64px}
.stopbar i{display:block;height:100%;background:var(--warn);border-radius:2px}
@media(max-width:520px){body{padding:18px 14px 52px}td{font-size:14px}}
"""


def _esc(v) -> str:
    return html.escape(str(v), quote=True)


def _as_text(s: str) -> str:
    """The weekly report carries the agent book, which is written in
    TELEGRAM HTML. Escaped whole, the page printed a literal
    `<b>EXPOSURE</b>` and `&lt;0.01%`; the tags come off and the entities
    come back before anything is escaped for THIS medium."""
    import re
    return html.unescape(re.sub(r"</?(?:b|i|u|s|code|pre|blockquote"
                               r"(?: expandable)?)>", "", s or ""))


def _rr(card: dict):
    """A card's geometric ratio, from the ONE implementation. Writing a
    second one here is the twin-drift defect the registry exists to catch,
    and I had written it before catching it."""
    from openinterests.cards.ratio import card_rr
    return card_rr(card)


def _px(v, scale) -> str:
    return f"{v:,.0f}" if (scale or 0) >= 5000 else f"{v:,.10g}"


def _r(v, digits: int = 2) -> str:
    """Un R signé, ou « — » quand la donnée n'existe pas (les MFE/MAE
    d'avant le 2026-07-30) — jamais un zéro inventé."""
    return f"{v:+.{digits}f}R" if v is not None else "—"


def _equity_svg(points: list, start: float) -> str:
    """La courbe de capital FICTIF, en SVG inline — l'Overview du
    Strategy Tester (Vincent, 2026-08-16 : « inspire-toi de TradingView,
    ils ont bien étudié le sujet »). Auto-contenue comme tout le reste
    de la page : pas de librairie, pas de CDN. La ligne pointillée est
    le capital de départ ; vert au-dessus à l'arrivée, rouge en dessous
    — la même sémantique de couleur que chaque R de la page."""
    if len(points) < 2:
        return ""
    w, h, pad = 640, 130, 8
    lo, hi = min(points), max(points)
    if hi <= lo:
        hi = lo + 1.0
    def _x(i: int) -> float:
        return pad + i * (w - 2 * pad) / (len(points) - 1)
    def _y(v: float) -> float:
        return pad + (hi - v) * (h - 2 * pad) / (hi - lo)
    line = " ".join(f"{_x(i):.1f},{_y(v):.1f}"
                    for i, v in enumerate(points))
    cls = "long" if points[-1] >= start else "short"
    base = ""
    if lo <= start <= hi:
        yb = _y(start)
        base = (f'<line x1="{pad}" y1="{yb:.1f}" x2="{w - pad}" '
                f'y2="{yb:.1f}" stroke="var(--line)" '
                'stroke-dasharray="4 4"/>')
    return (f'<svg viewBox="0 0 {w} {h}" role="img" '
            'aria-label="courbe de capital fictif" '
            'style="width:100%;height:auto;display:block">'
            f'{base}<polyline points="{line}" fill="none" class="{cls}" '
            'stroke="currentColor" stroke-width="2"/></svg>')


def _rows(states: list, spots: dict) -> list:
    """One row per live card: what it is, where it sits, what it risks."""
    out = []
    # EVERY live card, priced or not. The Telegram book drops what it
    # cannot price because its whole value is the live R; a STATE page has
    # the opposite duty — it is the one place exposure must be COMPLETE.
    # Filtering here meant the 13:00 BTC-only pass overwrote the morning
    # page, dropped every ETH row and understated the risk for seventeen
    # hours. An unpriced row shows its geometry and leaves the P&L blank,
    # which is true; hiding it is not.
    live = [s for s in states if s.get("status") in ("open", "filled")]
    for s in sorted(live, key=lambda s: s["status"] != "filled"):
        c = s.get("card") or {}
        entry = (c.get("entry_zone") or {}).get("min")
        tgt = (c.get("targets") or [None])[0]
        inv = c.get("invalidation")
        if entry is None or tgt is None or inv is None:
            continue
        asset = c.get("asset", "?")
        long_ = c.get("direction") == "long"
        sp = (spots or {}).get(asset)
        pnl = ""
        # From `entry_ref` — where the card actually filled — not from the
        # planned entry: a gap fill would otherwise show one R here and a
        # different one in the Telegram book.
        ref = s.get("entry_ref") or entry
        if s["status"] == "filled" and sp and abs(ref - inv):
            v = (sp - ref) / abs(ref - inv) * (1 if long_ else -1)
            pnl = "0.0R" if abs(v) < 0.05 else f"{v:+.1f}R"
        dist = ""
        if s["status"] != "filled" and sp:
            # Same floor as every other surface: a distance that rounds to
            # zero hides the very thing the row exists for.
            d = (entry - sp) / sp * 100
            if abs(d) < 0.005:
                dist = "<0.01%"
            else:
                dist = f"{d:+.2f}%" if abs(d) < 0.1 else f"{d:+.1f}%"
            # AND ITS REFERENCE (B-14, filed on the brief in round 12 and
            # again here in round 14): the column also carries a P&L, which
            # is measured from the FILL, so a bare percentage beside it has
            # two plausible anchors and the reader has to guess which.
            dist += " from spot"
        rr = _rr(c)
        out.append({
            "asset": asset, "long": long_,
            "state": "IN" if s["status"] == "filled" else "WAITING",
            "tf": {"swing": "swing", "intraday": "day"}.get(c.get("timeframe"), "?"),
            "entry": _px(entry, entry), "tp": _px(tgt, entry),
            "sl": _px(inv, entry),
            "rr": f"→ +{rr:.1f}R" if rr is not None else "",
            "pnl": pnl, "dist": dist,
        })
    return out


#: Terminal statuses that mean the card FILLED and resolved (no_fill is a
#: zone metric, never an outcome). Mirrors cards/report.py.
_FILLED = ("invalidated", "target_hit", "expired", "scratched")


def _product_rows(states: list, filtered_states: "list | None",
                  now_ts: int) -> list:
    """PRODUCTS — one row per product×version (360 plan §B.1), computed
    from the journals alone. The −15R stop rule renders as a progress bar:
    the closer the bar, the closer the version is to stopping itself."""
    from openinterests.cards.ruleset import RULESET, VERSION_STOP_R
    from openinterests.cards.schema import parse_iso
    groups: dict = {}
    for arm, sts in (("product", states or []),
                     ("filtered", filtered_states or [])):
        for s in sts:
            c = s.get("card") or {}
            if c.get("direction") == "flat":
                continue
            key = (c.get("timeframe") or "?", c.get("ruleset") or "v1")
            g = groups.setdefault(key, {"emitted": 0, "filtered": 0,
                                        "fills": 0, "w": 0, "l": 0,
                                        "cum_r": 0.0, "first": None})
            if arm == "filtered":
                g["filtered"] += 1
                continue
            g["emitted"] += 1
            try:
                born = parse_iso(c["created_at"]).timestamp()
                g["first"] = born if g["first"] is None else min(g["first"], born)
            except (KeyError, ValueError):
                pass
            if s.get("status") == "filled":
                g["fills"] += 1
            elif s.get("status") in _FILLED:
                g["fills"] += 1
                r = s.get("r")
                if r is not None:
                    g["cum_r"] += r
                    g["w" if r > 0 else "l"] += 1
    out = []
    for (tf, version), g in sorted(groups.items()):
        live = RULESET.get(tf) == version
        frac = min(1.0, max(0.0, g["cum_r"] / VERSION_STOP_R)) \
            if g["cum_r"] < 0 else 0.0
        age = (int((now_ts - g["first"]) // 86400)
               if g["first"] is not None else None)
        out.append({
            "product": {"swing": "Swing", "intraday": "Day"}.get(tf, tf),
            "version": version, "live": live,
            "emitted": g["emitted"], "filtered": g["filtered"],
            "fills": g["fills"], "w": g["w"], "l": g["l"],
            "cum_r": g["cum_r"], "stop_frac": frac, "age_days": age,
        })
    return out


#: LE LIBELLÉ DU BANDEAU, EXPORTÉ. `health_check` vérifie que la page
#: servie le porte ; l'y réécrire à la main ferait de deux chaînes
#: identiques une surface jumelle, et un simple désaccord d'accent
#: donnerait un rouge permanent (constat [Q6] du gate QA).
NORTH_STAR_LABEL = "R réalisé"


def pooled_realised(prows: list, states: "list | None" = None) -> dict:
    """LE R CUMULÉ DU PROJET — la somme, toutes versions confondues.

    La north star est le R cumulé (clause du 2026-08-12), et le 15 août
    personne ne l'avait jamais vu : le tableau ci-dessus affiche SEPT
    lignes de version, toutes à petit n, et aucune ne dit où le produit
    en est. La somme se lisait donc de tête, ou pas du tout.

    Elle n'était pas rendue parce qu'un garde-fou réel — `cohorts()`
    refuse de pooler — avait été appliqué à la mauvaise grandeur. La
    distinction, qui est tout ce qui manquait :

    * une **SOMME de R réalisés** poole, toujours. L'unité est la même
      dans toutes les versions par définition (une carte = 1R de risque,
      fixé par son stop), donc additionner est de l'arithmétique, pas une
      inférence. C'est un tableau d'affichage : il dit OÙ ON EN EST.
    * une **DIFFÉRENCE DE MOYENNES** (les maillons détection/sélection)
      ne poole pas. Elle prétend mesurer un MÉCANISME, et une moyenne qui
      mélange deux détecteurs est pondérée par le nombre de jours que
      chaque version a tourné — un accident de calendrier. `cohorts()`
      garde ce refus, entier.

    Le bras témoin n'entre JAMAIS ici : `_product_rows` ne somme le R que
    des cartes produit, et le bras null existe pour perdre — sa perte est
    une mesure, pas un coût.

    LE TOTAL VIENT DE `report.realised_totals`, PAS D'ICI. La première
    version le recalculait, et le rapport hebdo le recalculait de son
    côté : deux implémentations de la north star sur deux surfaces, que
    rien ne forçait à coïncider. Le gate QA a bloqué au constat [Q6] et
    il avait raison. Le total est donc calculé une fois, à partir des
    états eux-mêmes ; ce qui reste ici est le SPLIT par version, qui est
    une autre question et n'a qu'un lecteur.
    """
    from openinterests.cards.report import realised_totals
    live = [p for p in prows if p["live"]]
    totals = realised_totals(states if states is not None else [])
    if states is None:                 # appelant historique : on retombe
        totals = {"cum_r": sum(p["cum_r"] for p in prows),
                  "resolved": sum(p["w"] + p["l"] for p in prows),
                  "w": sum(p["w"] for p in prows),
                  "l": sum(p["l"] for p in prows)}
    return {
        **totals,
        "versions": len(prows),
        # Ce que les versions VIVES portent, à côté du total. Une version
        # retirée pèse sur le cumul du projet — c'est du R réellement
        # perdu, il ne s'efface pas — mais elle ne dit plus rien de ce
        # qui tourne aujourd'hui, et confondre les deux est la façon la
        # plus simple de se rassurer ou de se condamner à tort.
        "live_r": sum(p["cum_r"] for p in live),
        "live_resolved": sum(p["w"] + p["l"] for p in live),
        "live_versions": sorted(f'{p["product"]} {p["version"]}'
                                for p in live),
    }


def render_dashboard(*, states: list, spots: dict, report: str,
                     charts: "list | None" = None,
                     now_ts: int, cohort: str = "",
                     filtered_states: "list | None" = None,
                     changelog: "list | None" = None,
                     roadmap: "str | None" = None,
                     research: "list | None" = None,
                     cycle_reports: "list | None" = None,
                     shadow_banner: "str | None" = None) -> str:
    """The whole page. `report` is the deterministic weekly text, reused
    verbatim — a second implementation of those numbers is the twin-drift
    defect this project keeps paying for."""
    rows = _rows(states, spots)
    carried = [r for r in rows if r["state"] == "IN"]
    waiting = [r for r in rows if r["state"] == "WAITING"]
    upside = sum(float(r["rr"].split("+")[1][:-1])
                 for r in rows if r["rr"])
    stamp = datetime.fromtimestamp(now_ts, timezone.utc).strftime(
        "%b %d, %Y · %H:%M UTC")

    body = [f"<h1>OpenInterests</h1>",
            f'<p class="sub">État du système et du portefeuille · {_esc(stamp)}</p>']

    # LE SHADOW SE VOIT, OU IL RESSEMBLE À UNE PANNE. Le produit ne
    # publie plus (Vincent 2026-08-15) ; sans cette bannière, un lecteur
    # qui ne reçoit plus rien ne peut pas distinguer une décision d'une
    # panne — et c'est exactement la classe de défaut que ce projet paie
    # en boucle. En tête, avant tout chiffre.
    if shadow_banner:
        body.append(f'<p class="sub" style="border-left:3px solid #c0392b;'
                    f'padding-left:.7em"><b>{_esc(shadow_banner)}</b></p>')

    # LE R RÉALISÉ EN PREMIER — c'est la north star (clause du
    # 2026-08-12), et jusqu'au 15 août elle n'était affichée nulle part :
    # la page listait sept versions à petit n et laissait la somme se
    # faire de tête. Une métrique qui arbitre tous les arbitrages et que
    # personne ne voit n'arbitre rien.
    prows = _product_rows(states, filtered_states, now_ts)
    pooled = pooled_realised(prows, states)
    if pooled["resolved"]:
        pcls = "short" if pooled["cum_r"] < 0 else "long"
        body.append(f"<h2>{NORTH_STAR_LABEL}</h2>")
        body.append(
            '<table><tr>'
            f'<td><span class="big {pcls}">{pooled["cum_r"]:+.2f}R</span> '
            f'<span class="k">cumulé · {pooled["resolved"]} résolutions · '
            f'{pooled["w"]}W/{pooled["l"]}L</span></td>'
            f'<td><span class="big">{pooled["live_r"]:+.2f}R</span> '
            f'<span class="k">versions vives '
            f'({pooled["live_resolved"]} rés.)</span></td>'
            '</tr></table>')
        # LE CAPITAL FICTIF, à côté du R et jamais à sa place (Vincent,
        # 2026-08-15 : « 1% du courant »). Le mot « fictif » est sur la
        # ligne : aucun euro ne bouge, et la clause du 2026-08-07
        # bannissait les montants précisément pour ça.
        from openinterests.cards.report import realised_equity
        from openinterests import equity as _eq
        eq = realised_equity(states)
        ecls = "short" if eq["end"] < eq["start"] else "long"
        body.append(
            '<table><tr>'
            f'<td><span class="big {ecls}">{eq["end"]:,.0f} $</span> '
            f'<span class="k">capital FICTIF · {eq["pct"]:+.1f}% · '
            f'départ {eq["start"]:,.0f} $</span></td>'
            f'<td><span class="big">{_eq.unit_value(eq["end"]):,.0f} $</span> '
            f'<span class="k">ce que vaut 1R aujourd\'hui</span></td>'
            f'<td><span class="big short">{eq["max_drawdown_pct"]:.1f}%</span> '
            '<span class="k">creux maximal</span></td>'
            '</tr></table>')
        if eq.get("skipped"):
            body.append('<p class="k warn">⚠ '
                        f'{len(eq["skipped"])} carte(s) écartée(s) de la '
                        'courbe pour R impossible — la courbe porte donc '
                        'moins de cartes que le R cumulé ci-dessus.</p>')
        body.append('<p class="k">Capital <b>fictif</b> : aucun euro ne '
                    'bouge. 1R vaut 1&nbsp;% du capital COURANT, donc les '
                    'positions rétrécissent après des pertes et le compte '
                    'ne peut pas atteindre zéro. Le R reste la métrique '
                    'qui arbitre — il s\'additionne, les euros se '
                    'multiplient.</p>')
        body.append('<p class="k">Somme des R réalisés sur les cartes '
                    'PRODUIT, toutes versions confondues — les bras '
                    'témoins et le contrôle mécanique n\'y entrent '
                    'jamais. Une somme se poole (une carte = 1R de risque '
                    'dans toute version) ; les moyennes par maillon, non.'
                    '</p>')

        # LE PANNEAU STRATEGY TESTER (Vincent, 2026-08-16 : « je veux
        # que tu t'inspires de TradingView pour le dashboard. Ils ont
        # bien étudié le sujet ») — la clause « standards d'affichage
        # des traders » du 2026-08-07, appliquée à la performance.
        # Overview (courbe + tuiles), résumé, liste des trades avec
        # runup/drawdown. Tout dérive de `strategy_stats`, qui dérive
        # de `realised_totals` : même population que le bandeau
        # ci-dessus, par construction et non par discipline.
        from openinterests.cards.report import strategy_stats
        stats = strategy_stats(states)
        if stats["n"]:
            body.append("<h2>Performance</h2>")
            svg = _equity_svg(eq.get("points") or [], eq["start"])
            if svg:
                body.append(svg)
                body.append('<p class="k">Courbe de capital FICTIF — '
                            f'départ {eq["start"]:,.0f} $, la ligne '
                            'pointillée. Un trade par pas.</p>')
            pf = stats["profit_factor"]
            pcls = ("long" if (pf or 0) >= 1 else "short")
            body.append(
                '<table><tr>'
                f'<td><span class="big">{stats["pct_profitable"]:.0f}%'
                '</span> <span class="k">profitable</span></td>'
                f'<td><span class="big {pcls}">'
                + (f"{pf:.2f}" if pf is not None
                   else ("∞" if stats["gross_win_r"] > 0 else "—"))
                + '</span> <span class="k">profit factor</span></td>'
                f'<td class="n"><span class="big">'
                f'{_r(stats["avg_trade_r"])}</span> '
                '<span class="k">par trade</span></td>'
                '</tr></table>')
            body.append(
                '<table><tr>'
                f'<td><span class="k">gain moyen</span> '
                f'<span class="long">{_r(stats["avg_win_r"])}</span> · '
                f'<span class="k">perte moyenne</span> '
                f'<span class="short">{_r(stats["avg_loss_r"])}</span>'
                + (f' · <span class="k">payoff</span> '
                   f'{stats["payoff"]:.2f}' if stats["payoff"] else "")
                + '</td>'
                f'<td class="n"><span class="k">plus gros</span> '
                f'<span class="long">{_r(stats["largest_win_r"])}</span> '
                f'/ <span class="short">{_r(stats["largest_loss_r"])}'
                '</span></td>'
                + (f'<td class="n"><span class="k">durée moyenne</span> '
                   f'{stats["avg_duration_h"]:.0f} h</td>'
                   if stats["avg_duration_h"] is not None else "")
                + '</tr></table>')

            # LA LISTE DES TRADES — le troisième onglet du Strategy
            # Tester. Les plus récents d'abord (la page se lit sur un
            # téléphone), le cumul reste celui de l'ordre réel. Cap
            # AFFICHÉ, jamais silencieux — la règle du book chart.
            shown = stats["trades"][::-1][:30]
            older = len(stats["trades"]) - len(shown)
            body.append('<div class="wrap"><table><tr>'
                        '<th>Date</th><th>Actif</th><th>Sens</th>'
                        '<th>Entrée</th><th>Sortie</th>'
                        '<th class="n">R</th><th class="n">Runup</th>'
                        '<th class="n">Drawdown</th>'
                        '<th class="n">Cumul</th></tr>')
            for tr in shown:
                side = "LONG" if tr["direction"] == "long" else "SHORT"
                scls = "long" if tr["direction"] == "long" else "short"
                rcls = "short" if tr["r"] < 0 else "long"
                ccls = "short" if tr["cum_r"] < 0 else "long"
                entry = (_px(tr["entry"], tr["entry"])
                         if tr["entry"] is not None else "—")
                exit_ = (_px(tr["exit"], tr["exit"])
                         if tr["exit"] is not None else "—")
                body.append(
                    f'<tr><td class="k">{_esc(tr["date"])}</td>'
                    f'<td>{_esc(tr["asset"] or "—")}</td>'
                    f'<td class="{scls}">{side}</td>'
                    f'<td>{entry}</td><td>{exit_}</td>'
                    f'<td class="n {rcls}">{_r(tr["r"])}</td>'
                    f'<td class="n k">{_r(tr["mfe_r"])}</td>'
                    f'<td class="n k">{_r(tr["mae_r"])}</td>'
                    f'<td class="n {ccls}">{_r(tr["cum_r"])}</td></tr>')
            body.append("</table></div>")
            if older > 0:
                body.append(f'<p class="k">+{older} trade(s) plus '
                            'ancien(s), non affichés — la liste '
                            'complète vit dans le journal.</p>')

    # EXPOSURE, in R and never in euros: no capital is engaged by
    # design during calibration, so a euro figure would be a fiction — but a
    # card IS one unit of risk, defined by its stop.
    body.append("<h2>Exposition</h2>")
    body.append(
        '<table><tr>'
        f'<td><span class="big">{len(carried)}</span> '
        f'<span class="k">portée{"s" if len(carried) > 1 else ""} '
        f'· risque {len(carried)}R</span></td>'
        f'<td><span class="big">{len(waiting)}</span> '
        f'<span class="k">en attente · +{len(waiting)}R si remplie'
        f'{"s" if len(waiting) > 1 else ""}</span></td>'
        f'<td class="n"><span class="big">+{upside:.1f}R</span> '
        '<span class="k">visé</span></td></tr></table>')
    if spots:
        body.append('<p class="k">' + " · ".join(
            f"{_esc(a)} {_px(v, v)}" for a, v in sorted(spots.items())) + "</p>")

    if rows:
        body.append("<h2>Ce qui est porté</h2>")
        body.append('<div class="wrap"><table><tr>'
                    "<th>Actif</th><th>Sens</th><th>État</th><th>Entrée</th>"
                    '<th>TP</th><th>SL</th><th class="n">Ratio</th>'
                    '<th class="n">P&amp;L / distance</th></tr>')
        for r in rows:
            cls = "long" if r["long"] else "short"
            side = "LONG" if r["long"] else "SHORT"
            tail = r["pnl"] or r["dist"]
            tcls = ""
            if r["pnl"]:
                tcls = "short" if r["pnl"].startswith("-") else "long"
            body.append(
                f'<tr><td>{_esc(r["asset"])} <span class="k">{_esc(r["tf"])}'
                f'</span></td><td class="{cls}">{side}</td>'
                f'<td>{_esc(r["state"])}</td><td>{_esc(r["entry"])}</td>'
                f'<td>{_esc(r["tp"])}</td><td>{_esc(r["sl"])}</td>'
                f'<td class="n">{_esc(r["rr"])}</td>'
                f'<td class="n {tcls}">{_esc(tail)}</td></tr>')
        body.append("</table></div>")
    else:
        body.append("<h2>Ce qui est porté</h2><p class=\"k\">Rien en cours.</p>")

    # PRODUCTS — per product×version (360 plan §B.1): status, funnel,
    # W-L, cumulative R with the distance to the −15R stop as a bar.
    if prows:
        body.append("<h2>Produits</h2>")
        body.append('<div class="wrap"><table><tr>'
                    "<th>Produit</th><th>Version</th><th>Cartes</th>"
                    '<th class="n">Fills</th><th class="n">W–L</th>'
                    '<th class="n">R cumulé</th><th>Garde −15R</th>'
                    '<th class="n">Âge</th></tr>')
        for p in prows:
            status = ('<span class="long">live</span>' if p["live"]
                      else '<span class="k">retirée</span>')
            rcls = ("short" if p["cum_r"] < 0
                    else ("long" if p["cum_r"] > 0 else ""))
            filt = (f' <span class="k">(+{p["filtered"]} témoin)</span>'
                    if p["filtered"] else "")
            bar = (f'<div class="stopbar"><i style="width:'
                   f'{p["stop_frac"] * 100:.0f}%"></i></div>'
                   f'<span class="k">{p["cum_r"]:+.1f}R / −15R</span>')
            age = f'{p["age_days"]}j' if p["age_days"] is not None else "—"
            body.append(
                f'<tr><td>{_esc(p["product"])}</td>'
                f'<td>{_esc(p["version"])} {status}</td>'
                f'<td>{p["emitted"]}{filt}</td>'
                f'<td class="n">{p["fills"]}</td>'
                f'<td class="n">{p["w"]}–{p["l"]}</td>'
                f'<td class="n {rcls}">{p["cum_r"]:+.2f}R</td>'
                f'<td>{bar}</td><td class="n">{age}</td></tr>')
        # LA LIGNE TOTAL, calculée par la MÊME fonction que le bandeau du
        # haut. Deux implémentations de la même somme sur une page qui
        # l'affiche deux fois est exactement le défaut de jumeaux que ce
        # projet paie en boucle : ici elles ne peuvent pas diverger.
        tcls = "short" if pooled["cum_r"] < 0 else "long"
        body.append(
            f'<tr><td><b>Total</b></td>'
            f'<td class="k">{pooled["versions"]} versions</td>'
            f'<td>—</td><td class="n">—</td>'
            f'<td class="n">{pooled["w"]}–{pooled["l"]}</td>'
            f'<td class="n {tcls}"><b>{pooled["cum_r"]:+.2f}R</b></td>'
            f'<td class="k">somme, pas une moyenne</td>'
            f'<td class="n">—</td></tr>')
        body.append("</table></div>")

    # LE CYCLE DES 7 ÉTAPES (Vincent, 2026-08-16 : « il manque surtout
    # un moyen de suivi. Tracking des étapes, trades en cours,
    # performances »). Les deux derniers existaient déjà — Exposition,
    # Ce qui est porté et Produits couvrent le portefeuille et le R.
    # Ce qui manquait : les trois lectures dominicales (étape 7, le
    # recensement de sélection, la calibration par axe) s'écrivaient
    # dans briefs/ sans qu'aucune page n'y renvoie — un lecteur devait
    # savoir qu'elles existaient pour les trouver.
    #
    # RENDU VERBATIM, comme la roadmap : le texte est déjà celui du
    # rapport scellé (hash du journal inclus), donc l'afficher est une
    # LECTURE, jamais un second calcul — la classe de défaut jumeau que
    # ce projet paie en boucle est fermée par construction ici, pas par
    # discipline.
    if cycle_reports:
        body.append("<h2>Cycle des 7 étapes</h2>")
        for label, date, text in cycle_reports:
            body.append(f'<p class="k">{_esc(label)} · {_esc(date)}</p>')
            body.append('<pre style="white-space:pre-wrap;font:14px/1.6 '
                        'ui-monospace,SFMono-Regular,Menlo,monospace;'
                        'color:var(--fg);margin:0 0 18px">'
                        + _esc(text) + "</pre>")

    # The deterministic report, verbatim. Its sections are already the
    # dashboard's four questions and they are computed in one place.
    if report:
        body.append("<h2>Système</h2>")
        body.append('<pre style="white-space:pre-wrap;font:14px/1.6 '
                    'ui-monospace,SFMono-Regular,Menlo,monospace;'
                    'color:var(--fg);margin:0">'
                    + _esc(_as_text(report)) + "</pre>")

    # ROADMAP (galaxy plan, 2026-08-09 — Vincent: "savoir où on en est à
    # tout moment"): the Statut section of docs/GALAXY-ROADMAP.md,
    # verbatim — the plan's single source of truth, updated per batch.
    if roadmap:
        body.append("<h2>Roadmap — où on en est</h2>")
        body.append('<pre style="white-space:pre-wrap;font:14px/1.6 '
                    'ui-monospace,SFMono-Regular,Menlo,monospace;'
                    'color:var(--fg);margin:0">' + _esc(roadmap) + "</pre>")

    # ÉTAT DE LA RECHERCHE (docs/RESEARCH-INTEGRITY.md §4). The plan says
    # the research state goes HERE rather than into a fourth artefact —
    # all four panel voices invented one, none knowing the dashboard
    # already existed for exactly this. The CDO's round-1 finding is the
    # reason it must be rendered at all: "un registre qu'on ne lit pas
    # régresse en silence", which is the defect class the whole
    # research-integrity effort exists to close.
    #
    # Read-only like every other block, and it must survive a missing
    # analysis/ directory: the dashboard renders on the VPS from whatever
    # checkout is there, and a page that 500s because a research module
    # moved would be worse than a page without this section.
    if research:
        body.append("<h2>État de la recherche</h2><table>")
        for label, value in research:
            body.append(f'<tr><td class="k">{_esc(label)}</td>'
                        f'<td>{_esc(value)}</td></tr>')
        body.append("</table>")

    # CHANGELOG (360 plan §B.4): the last RULESET.md entries — the "what
    # changed and when" that makes the version slices above readable.
    if changelog:
        body.append("<h2>Changelog des règles</h2><table>")
        for line in changelog[:5]:
            body.append(f'<tr><td class="k">{_esc(line)}</td></tr>')
        body.append("</table>")

    for src, cap in (charts or []):
        body.append(f'<h2>{_esc(cap)}</h2><img alt="{_esc(cap)}" src="{_esc(src)}">')

    body.append(
        '<footer>Lecture seule : cette page n\'écrit rien dans le journal — '
        "c'est ce qui la rend non contaminante pour le verdict du round 1. "
        "Journal privé pendant la calibration."
        + (f"<br>Cohorte : {_esc(cohort)}" if cohort else "") + "</footer>")

    return ("<!doctype html><html lang=\"fr\"><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,"
            "initial-scale=1\"><title>OpenInterests — dashboard</title>"
            "<meta name=\"robots\" content=\"noindex,nofollow\">"
            f"<style>{_CSS}</style><body>" + "\n".join(body) + "</body></html>")
