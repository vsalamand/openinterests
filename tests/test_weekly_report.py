from __future__ import annotations

import json
from datetime import datetime, timezone

from openinterests import weekly_report as wr
from openinterests.weekly_report import build_report

NOW = int(datetime(2026, 7, 31, 6, 30, tzinfo=timezone.utc).timestamp())  # a Friday


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _paths(tmp_path, metrics=(), outcomes=()):
    m, o = tmp_path / "m.jsonl", tmp_path / "o.jsonl"
    _write(m, metrics); _write(o, outcomes)
    return dict(metrics_path=m, outcomes_path=o)


def test_dashboard_products_costs_and_calls(tmp_path):
    metrics = [
        # Two judged swing briefs (one legacy row without `product`).
        {"ts": "2026-07-28T06:30Z", "judge_accuracy": 5, "judge_recipe": 4,
         "judge_voice": 4, "passed": True, "cost_usd": 0.45, "attempts": 2},
        {"ts": "2026-07-29T06:30Z", "product": "swing", "judge_accuracy": 5,
         "judge_recipe": 3, "judge_voice": 3, "passed": True,
         "cost_usd": 0.42, "attempts": 1},
        # A day-trade brief and a $0 check-in.
        {"ts": "2026-07-29T13:05Z", "product": "intraday", "judge_accuracy": 4,
         "judge_recipe": 4, "judge_voice": 4, "passed": True,
         "cost_usd": 0.61, "attempts": 1},
        {"ts": "2026-07-30T06:30Z", "product": "swing", "judge_accuracy": None,
         "judge_recipe": None, "judge_voice": None, "passed": True,
         "cost_usd": 0.0, "attempts": 0, "checkin": True},
        # Out of window: must not count anywhere.
        {"ts": "2026-07-10T06:30Z", "judge_accuracy": 1, "judge_recipe": 1,
         "judge_voice": 1, "passed": False, "cost_usd": 9.0, "attempts": 3},
    ]
    outcomes = [
        {"run_id": "a", "outcome": "range", "evaluated_ts": "2026-07-28T06:30Z"},
        {"run_id": "b", "outcome": "down_break", "follow_pct": -1.87,
         "evaluated_ts": "2026-07-29T06:30Z"},
        {"run_id": "c", "outcome": "down_break", "follow_pct": 1.87,
         "evaluated_ts": "2026-07-30T06:30Z"},
    ]
    text = build_report(now_ts=NOW, **_paths(tmp_path, metrics, outcomes))
    assert "📊 System weekly ·" in text
    assert "PRODUITS" in text and "AGENT" in text and "OPS" in text
    assert "Swing: 2 brief(s) · judge acc/recipe/voice 5.0/3.5/3.5" in text
    assert "Day Trade: 1 brief(s) · judge acc/recipe/voice 4.0/4.0/4.0" in text
    assert "Check-ins: 1 ($0)" in text
    assert "Calls: 3 scored — 1 range held, 2 break(s): 1 worked, 1 faded" in text
    # Costs: 0.45 + 0.42 swing, 0.61 intraday; the July 10 row is excluded.
    assert "Swing $0.87" in text and "Day Trade $0.61" in text
    assert "total $1.48/sem" in text and "sous le cap" in text
    assert "Reader rating" not in text  # manual ratings retired 2026-08-03


def test_a_run_that_published_nothing_says_why(tmp_path):
    """"9 run(s) published nothing" out of eleven is the loudest number on
    the dashboard and it said nothing about what went wrong (round 14). The
    two causes need different actions: a gate failure is the read's problem,
    a starved run is the data's."""
    metrics = [
        {"ts": "2026-07-28T06:30Z", "product": "swing", "passed": False,
         "lint_pass": False, "attempts": 2},
        {"ts": "2026-07-29T06:30Z", "product": "swing", "passed": False,
         "lint_pass": False, "attempts": 1},
        {"ts": "2026-07-29T06:31Z", "product": "swing", "aborted": True,
         "lint_pass": False, "attempts": 0},
    ]
    text = build_report(now_ts=NOW, **_paths(tmp_path, metrics))
    assert "3 run(s) published nothing (2 gate, 1 data)" in text


def test_the_panels_are_measured_and_priced(tmp_path):
    """"hors panels (non instrumentés)" was filed every round — the
    panels are the unmeasured half of a 50$/month cap.

    They were metered in TOKENS first, deliberately: the rate card
    covered the two Claude models the pipeline generates with and none of
    the review vendors, and a made-up dollar figure on the cap line is
    worse than an honest volume. The card now carries every vendor the
    panel calls, each rate dated, so they are priced and counted — and a
    row that STILL cannot be priced is named rather than dropped."""
    metrics = [
        {"ts": "2026-07-29T06:35Z", "product": "panel", "calls": 9,
         "tokens_in": 240000, "tokens_out": 18000,
         "models": ["claude-fable-5", "grok-4"]},
        {"ts": "2026-07-30T13:10Z", "product": "panel", "calls": 6,
         "tokens_in": 160000, "tokens_out": 12000, "models": ["grok-4"]},
        {"ts": "2026-07-10T06:35Z", "product": "panel", "calls": 99,
         "tokens_in": 9_000_000, "tokens_out": 9_000_000},  # out of window
    ]
    text = build_report(now_ts=NOW, **_paths(tmp_path, metrics))
    assert "Panels : 2 run(s) · 15 review(s) · 400k tokens in / 30k out" in text
    # PRICED NOW (2026-08-13, Vincent: « calcule le coût de tous les
    # appels »). The old contract — volume only, never a dollar figure we
    # cannot source — was right while the rate card covered two models
    # and none of the review vendors. The card covers them all now, each
    # rate dated, so the panels join the total instead of sitting outside
    # the one line whose job is to say whether we are under the cap.
    panel_line = [l for l in text.splitlines() if "review(s)" in l][0]
    assert "$" in panel_line and "compté dans le total" in panel_line
    assert "total $0.00/sem" not in text
    # and PRODUITS stays about products: a panel row is not a brief
    assert "panel" not in text.split("PRODUITS")[1].split("AGENT")[0]


def test_a_week_without_a_panel_says_so(tmp_path):
    """Silence on that line used to mean "not instrumented"; it now means
    "no round ran", and the two must not look the same."""
    text = build_report(now_ts=NOW, **_paths(tmp_path))
    assert "Panels : aucun run mesuré cette semaine" in text


def test_dashboard_handles_empty_files(tmp_path):
    text = build_report(now_ts=NOW, **_paths(tmp_path))
    assert "no runs this week" in text
    assert "Calls: none scored this week" in text
    assert "Cards: none yet" in text  # no cards_path -> explicit, not silent
    assert "Health check: not available this run" in text


def _mk_cards(tmp_path, created="2026-07-28T06:30:00Z",
              expiry="2026-08-02T06:30:00Z", timeframe="swing"):
    from openinterests.cards import journal
    from openinterests.cards.schema import CardSource, EntryZone, SetupCard, new_card_id

    src = CardSource(brief_id="2026-07-28T06:30Z", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="claude-opus-4-8")

    def card(direction="long", entry=64000.0, inv=63400.0, target=65900.0):
        return SetupCard(
            card_id=new_card_id(), created_at=created, source=src,
            asset="BTC", timeframe=timeframe, direction=direction,
            entry_zone=EntryZone(min=entry, max=entry), invalidation=inv,
            targets=[target], horizon_expiry=expiry, confidence="mod")

    jp = tmp_path / "cards.jsonl"
    a, b, c = card(), card(), card(direction="short", entry=61000.0,
                                   inv=61600.0, target=60300.0)
    for x in (a, b, c):
        journal.emit_event(x, "2026-07-28T06:30Z", jp)
    journal.append_event({"event": "resolved", "card_id": a.card_id,
                          "status": "target_hit", "ts": "2026-07-30T10:00:00Z",
                          "entry_ref": 64000.0, "exit_price": 65900.0,
                          "r": 3.1667}, jp)
    journal.append_event({"event": "resolved", "card_id": c.card_id,
                          "status": "no_fill", "ts": "2026-07-30T10:00:00Z",
                          "entry_ref": None, "exit_price": None, "r": None}, jp)
    return jp


def test_dashboard_agent_section_swing_and_shadow(tmp_path):
    jp = _mk_cards(tmp_path)
    sp = _mk_cards(tmp_path / "shadow")  # same shape, separate journal
    text = build_report(now_ts=NOW, cards_path=jp, shadow_path=sp,
                        **_paths(tmp_path))
    # 1 resolved fill (target_hit), 1 open, 1 no_fill excluded from W/L.
    assert "Swing: 1 filled" in text
    assert "1 resolved: 1W/0L · +3.17R avg" in text
    # WHY there is no denominator: swing's VALIDATION is deferred, so no N
    # is registered to divide by. Day Trade shows 2/40 right above, and two
    # reviewers read the difference as a missing number (round 14).
    assert "no verdict N yet (swing protocol deferred)" in text
    # And the control cohort's SCORE stays sealed, out loud — printing a
    # running W/L weekly is the mid-round peek docs/SHADOW-CARDS.md
    # pre-registers against; the line says so instead of leaving a gap.
    assert ("Control (shadow): 3 card(s) · 1 filled · score sealed until "
            "the round verdict (pre-registered)") in text
    shadow = text.split("Control (shadow)")[1].split("\n")[0]
    assert "W/" not in shadow and "R avg" not in shadow


def test_dashboard_intraday_count_restart(tmp_path):
    # Intraday cards created BEFORE the 2026-08-05 geometry-freeze restart
    # leave the N=40 count (VALIDATION-intraday Protocol notes) — the
    # dashboard must not count them toward the verdict.
    jp = _mk_cards(tmp_path, created="2026-08-04T14:36:00Z",
                   expiry="2026-08-05T02:36:00Z", timeframe="intraday")
    text = build_report(now_ts=NOW, cards_path=jp, **_paths(tmp_path))
    assert "Day Trade" not in text.split("AGENT")[1].split("OPS")[0]

    jp2 = _mk_cards(tmp_path / "post", created="2026-08-05T13:00:00Z",
                    expiry="2026-08-06T01:00:00Z", timeframe="intraday")
    text = build_report(now_ts=NOW, cards_path=jp2, **_paths(tmp_path))
    assert "Day Trade: 1/40 filled toward verdict" in text


def test_dashboard_health_line_rides_ops(tmp_path):
    text = build_report(now_ts=NOW, health_line="Health check: 0 failure(s), 0 warning(s)",
                        **_paths(tmp_path))
    assert "Health check: 0 failure(s), 0 warning(s)" in text

def test_the_agent_arithmetic_closes(tmp_path):
    """Round 13, all three voices: "18 fills ≠ 5W+12L", ""5 live" ≠ "1 open
    + 4 waiting"", "record 6W/16L ≠ somme des produits". Every count was
    correct and the LINE invited the reader to add them. The rendered line
    is what is asserted — the first version of this test computed the
    numbers itself and ended on a tautology, guarding nothing."""
    import re
    from openinterests import weekly_report as wr
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    jp = tmp_path / "cards.jsonl"
    src = CardSource(brief_id="b", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="m")

    def _card():
        return SetupCard(
            card_id=new_card_id(), created_at="2026-08-06T06:30:00Z",
            source=src, asset="BTC", timeframe="swing", direction="long",
            entry_zone=EntryZone(min=64000.0, max=64000.0),
            invalidation=63400.0, targets=[65900.0],
            horizon_expiry="2026-08-11T06:30:00Z", confidence="mod")

    for r, status in ((2.0, "target_hit"), (2.0, "target_hit"),
                      (-1.0, "invalidated")):
        c = _card()
        _j.emit_event(c, "2026-08-06T06:30Z", jp)
        _j.append_event({"event": "filled", "card_id": c.card_id,
                         "ts": "2026-08-06T08:00:00Z",
                         "entry_ref": 64000.0}, jp)
        _j.append_event({"event": "resolved", "card_id": c.card_id,
                         "ts": "2026-08-07T08:00:00Z", "status": status,
                         "r": r, "exit_price": 65900.0}, jp)
    held = _card()                      # filled, still open
    _j.emit_event(held, "2026-08-06T06:30Z", jp)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-08-07T08:00:00Z", "entry_ref": 64000.0}, jp)
    _j.emit_event(_card(), "2026-08-06T06:30Z", jp)      # waiting

    line = [l for l in wr._agent_lines(jp, None) if l.startswith("Swing:")][0]
    n = {k: int(v) for v, k in re.findall(
        r"(\d+) (filled|resolved|still open|waiting)", line)}
    assert n["filled"] == n["resolved"] + n["still open"], line
    assert n == {"filled": 4, "resolved": 3, "still open": 1, "waiting": 1}, line
    # "open" no longer names two different things on two lines
    assert "live" not in line, line


def test_the_pooled_cumulative_r_line_is_the_sum_of_every_version(tmp_path):
    """LA NORTH STAR, DANS LA SECTION QUE QUELQU'UN LIT.

    Le R cumulé arbitre tous les arbitrages (clause du 2026-08-12) et
    n'était rendu sur aucune surface avant le 2026-08-15 : la section
    AGENT donnait une MOYENNE par produit, jamais le cumul. Un maillon
    ne se poole pas ; une somme, si — l'unité est la même dans toute
    version, une carte vaut 1R de risque par construction du stop.
    """
    import re
    from openinterests import weekly_report as wr
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    jp = tmp_path / "cards.jsonl"
    src = CardSource(brief_id="b", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="m")

    def _resolve(r, status, tf, ruleset):
        c = SetupCard(
            card_id=new_card_id(), created_at="2026-08-06T06:30:00Z",
            source=src, asset="BTC", timeframe=tf, direction="long",
            entry_zone=EntryZone(min=64000.0, max=64000.0),
            invalidation=63400.0, targets=[65900.0], ruleset=ruleset,
            horizon_expiry=("2026-08-06T18:30:00Z" if tf == "intraday"
                            else "2026-08-11T06:30:00Z"),
            confidence="mod")
        _j.emit_event(c, "2026-08-06T06:30Z", jp)
        _j.append_event({"event": "filled", "card_id": c.card_id,
                         "ts": "2026-08-06T08:00:00Z",
                         "entry_ref": 64000.0}, jp)
        _j.append_event({"event": "resolved", "card_id": c.card_id,
                         "ts": "2026-08-07T08:00:00Z", "status": status,
                         "r": r, "exit_price": 65900.0}, jp)

    # DEUX produits et TROIS versions : exactement la population que le
    # refus de pooler rendait illisible.
    _resolve(2.0, "target_hit", "swing", "swing-2.1")
    _resolve(-1.0, "invalidated", "swing", "swing-2.2")
    _resolve(-1.0, "invalidated", "intraday", "intraday-2.8")
    _resolve(0.5, "scratched", "intraday", "intraday-2.8")

    lines = wr._agent_lines(jp, None)
    line = [l for l in lines if l.startswith("R cumulé")][0]
    # 2.0 − 1.0 − 1.0 + 0.5 = +0.50R sur 4 résolutions, 2W/2L
    assert "+0.50R" in line, line
    assert "4 résolutions" in line and "2W/2L" in line, line
    # et le mot qui empêche de la lire comme une performance par trade
    assert "somme" in line, line
    # LA COHÉRENCE AVEC LES LIGNES PRODUIT : la somme des cumuls par
    # produit doit être celle-ci. Chaque ligne produit donne une moyenne
    # et son n ; le total doit se retrouver.
    total = 0.0
    for label in ("Swing:", "Day Trade:"):
        pl = [l for l in lines if l.startswith(label)]
        if not pl:
            continue
        m = re.search(r"(\d+) resolved.*?([-+][\d.]+)R avg", pl[0])
        if m:
            total += int(m.group(1)) * float(m.group(2))
    assert abs(total - 0.5) < 0.02, (total, lines)


def test_the_pooled_line_names_the_cards_the_product_lines_drop(tmp_path):
    """L'ARITHMÉTIQUE DOIT FERMER — constat du round 13, une fois de plus.

    Les lignes produit excluent l'intraday d'avant le redémarrage du
    comptage ; le cumul réalisé les inclut, parce qu'un R gagné ou perdu
    l'est pour de bon. L'écart est réel et légitime ; muet, il se lit
    comme une erreur de calcul. La ligne le nomme.
    """
    from openinterests import weekly_report as wr
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    jp = tmp_path / "cards.jsonl"
    src = CardSource(brief_id="b", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="m")

    def _resolve(r, created, expiry):
        c = SetupCard(
            card_id=new_card_id(), created_at=created, source=src,
            asset="BTC", timeframe="intraday", direction="long",
            entry_zone=EntryZone(min=64000.0, max=64000.0),
            invalidation=63400.0, targets=[65900.0],
            horizon_expiry=expiry, confidence="mod")
        _j.emit_event(c, created, jp)
        _j.append_event({"event": "filled", "card_id": c.card_id,
                         "ts": created, "entry_ref": 64000.0}, jp)
        _j.append_event({"event": "resolved", "card_id": c.card_id,
                         "ts": created, "status": "invalidated",
                         "r": r, "exit_price": 63400.0}, jp)

    _resolve(-1.0, "2026-08-01T13:00:00Z", "2026-08-02T01:00:00Z")  # avant
    _resolve(-1.0, "2026-08-06T13:00:00Z", "2026-08-07T01:00:00Z")  # après
    line = [l for l in wr._agent_lines(jp, None)
            if l.startswith("R cumulé")][0]
    assert "-2.00R sur 2 résolutions" in line, line
    assert "dont 1 d'avant le redémarrage" in line, line


def _judge_row(ts, passed, product="swing", asset="BTC"):
    """La ligne écrite APRÈS publication : le brief est parti sur
    Telegram, `passed` porte le verdict du JUGE, `lint_pass` est vrai."""
    return {"ts": ts, "asset": asset, "product": product, "attempts": 2,
            "passed": passed, "lint_pass": True, "cost_usd": 0.4,
            "judge_accuracy": 3.0, "judge_recipe": 3.0, "judge_voice": 3.0}


def _gate_row(ts, product="swing", asset="BTC", klass="ban"):
    """La ligne écrite AU GATE : rien n'est publié."""
    return {"ts": ts, "asset": asset, "product": product, "attempts": 2,
            "passed": False, "lint_pass": False, "cost_usd": 0.4,
            "gate_violation": "banned word", "gate_class": klass}


def test_a_brief_under_the_judge_bar_is_not_a_gate_rejection():
    """TROUVÉ 2026-08-23 sur le journal réel du VPS, en chassant une
    contradiction que le panel signalait depuis deux semaines : OPS
    « 0 rejet / 102 générations » contre PRODUITS « 34 run(s) published
    nothing (34 gate) ». Les 34 étaient des briefs PUBLIÉS — envoyés,
    cartes émises — scorés sous la barre du juge. Le nombre le plus fort
    du dashboard parlait de qualité éditoriale sous une étiquette qui
    annonçait une panne de production."""
    rows = [_judge_row("2026-08-20T06:34Z", False),
            _judge_row("2026-08-21T06:34Z", False, asset="ETH"),
            _judge_row("2026-08-22T06:34Z", True)]
    lines = wr._product_lines(rows)
    text = "\n".join(lines)
    assert "published nothing" not in text, text
    assert "2 published under the judge bar" in text, text
    assert wr.gate_kpi_line(rows) == "Gate: 0 rejection / 3 generations"


def test_a_real_gate_rejection_is_still_counted_on_both_surfaces():
    rows = [_gate_row("2026-08-20T06:34Z"),
            _judge_row("2026-08-21T06:34Z", True)]
    text = "\n".join(wr._product_lines(rows))
    assert "1 run(s) published nothing (1 gate)" in text, text
    assert "under the judge bar" not in text, text
    line = wr.gate_kpi_line(rows)
    assert "1 rejection(s) / 2 generations (50%)" in line, line
    assert "top cause `ban`" in line, line


def test_a_pre_instrumentation_gate_rejection_is_not_erased():
    """`gate_class` n'existe que depuis le 2026-08-14 ; `lint_pass:
    False` depuis toujours. S'ancrer sur la classe effacerait
    silencieusement l'historique — l'ancien OPS le faisait."""
    old = _gate_row("2026-08-01T06:34Z")
    del old["gate_class"], old["gate_violation"]
    assert wr.is_gate_rejection(old)
    line = wr.gate_kpi_line([old, _judge_row("2026-08-02T06:34Z", True)])
    assert "1 rejection(s) / 2 generations" in line, line
    assert "before 08-14" in line, line


def test_a_starved_run_is_never_read_as_a_gate_rejection():
    starved = {"ts": "2026-08-20T06:34Z", "asset": "BTC", "product": "swing",
               "attempts": 0, "passed": False, "lint_pass": False,
               "aborted": "core-data-missing"}
    assert not wr.is_gate_rejection(starved)
    text = "\n".join(wr._product_lines([starved]))
    assert "1 run(s) published nothing (1 data)" in text, text


def test_a_shadow_zero_day_is_not_counted_as_a_generation():
    """TROUVÉ 2026-08-23, troisième défaut de la même ligne. Un
    check-in, une réutilisation de cache et une journée en shadow zéro
    écrivent tous `passed: True, attempts: 0` : aucune génération,
    aucun appel au gate. Le dénominateur comptait `passed` truthy, donc
    sous shadow zéro — où plus rien n'est généré depuis le 16/08 — la
    ligne OPS annonçait « 0 rejet / 36 générations ». Vert par absence,
    dans le KPI qui existe pour mesurer le gate."""
    rows = [{"passed": True, "lint_pass": True, "attempts": 0,
             "checkin": True},
            {"passed": True, "lint_pass": True, "attempts": 0,
             "cached": True},
            {"passed": True, "lint_pass": True, "attempts": 0,
             "shadow_zero": True}]
    assert wr.gate_kpi_line(rows) == "Gate: no generation this week"


def test_the_rate_counts_only_what_actually_reached_the_gate():
    rows = [_gate_row("2026-08-20T06:34Z"),
            _judge_row("2026-08-20T06:34Z", True, asset="ETH"),
            {"passed": True, "lint_pass": True, "attempts": 0,
             "checkin": True},
            {"passed": False, "lint_pass": False, "attempts": 0,
             "aborted": "core-data-missing"}]
    line = wr.gate_kpi_line(rows)
    assert "1 rejection(s) / 2 generations (50%)" in line, line
