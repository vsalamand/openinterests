"""`docs/machine/CONTROL-TOWER.md` — the VIEW, regenerated from the sources.

Spec: `docs/MACHINE-V2.md` §4 — "Deux fichiers, un principe : le JSONL est
la vérité, le MD est une vue." This module is the arrow between them.

NOTHING ON THE PAGE IS INJECTED BY HAND
---------------------------------------
`render` takes the two append-only sources and NOTHING ELSE: no context
object, no defaults, no parameter a caller could use to type a number onto
the page. An earlier version accepted a `Context` for the facts the
registry does not hold, which meant the page's most important counter — the
selection denominator — was whatever the person running the generator
passed in. That is the same failure as a hand-maintained page, one level
further from view.

  - `REGISTRY.jsonl` (§4.1) carries candidate transitions. From it:
    the candidate table, M (candidates ever in MICRO_LIVE — an INPUT of the
    S4.10 gate), capital vs the §5 envelope, the kill rate WITH its
    denominator, the rolling-month freeze throttle, and `as_of`;
  - `MACHINE-FACTS.jsonl` carries what is not a transition: the pre-V2
    frozen candidates, the per-programme S1 budgets, and the page's two
    prose lines.

The selection denominator is therefore COMPUTED — pre-V2 freezes plus the
candidates the registry knows — rather than asserted. §4.2 calls that
counter "l'anti-multiple-testing rendu visible"; a number typed onto a page
is not visible, it is claimed.

`as_of` is the latest timestamp across both sources, never `today`: a
generator whose output changes when nobody changed a fact cannot be checked
in CI, and the rolling window would silently slide under a stale page.
"""
from __future__ import annotations

import datetime
import textwrap

from . import facts as F
from . import registry as R

#: Prose is wrapped, tables are not. A generated page with 300-character
#: bullets produces a git diff nobody reads, and an unreadable diff on the
#: machine's own state page defeats the reason it is in git at all. Table
#: rows are left long on purpose: wrapping one breaks the Markdown.
WRAP = 76

#: §5 aggregate max-loss envelope, the only figure Vincent has to hold in
#: his head. Quoted, never recomputed.
ENVELOPE_USD = 500

#: §5 freeze throttle: "<= 2 / mois glissant", the main anti-multiple-
#: testing brake. 30 days, counted back from `as_of`.
THROTTLE_MAX = 2
THROTTLE_DAYS = 30

_OUTCOMES_FR = {"sealed": "scellés", "visible": "visibles"}


class TowerError(Exception):
    """A source that does not validate is not drawn."""


def _dt(ts: str):
    """Parse an ISO timestamp, date-only or with a trailing Z."""
    s = str(ts).replace("Z", "+00:00")
    try:
        d = datetime.datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d


def _wrap(text: str, indent: str = "") -> list:
    return textwrap.wrap(text, WRAP, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False)


def _fr_num(x) -> str:
    """French decimal comma — the page is read by one person, in French."""
    s = f"{x:g}" if isinstance(x, float) else str(x)
    return s.replace(".", ",")


def _stage_label(entry: dict) -> str:
    """The stage cell. The grandfathering suffix is DERIVED from the line's
    own note, not supplied: M1-C1 says so itself in the registry, and a
    label the generator is told to print is a label nobody can check."""
    stage = str(entry.get("stage") or "").replace("S_", "S-")
    if "grandfathered" in str(entry.get("note") or ""):
        stage += " *(protocole propre, grandfathered)*"
    return stage


def _money(entry: dict) -> str:
    return (f"{entry.get('capital_engaged_usd', 0):g} $ "
            f"({entry.get('capital_max_loss_usd', 0):g} $)")


def _gate(entry: dict) -> str:
    g = str(entry.get("next_gate") or "—")
    when = entry.get("next_gate_earliest")
    return f"{g} ({when})" if when else g


def as_of(reg_entries: list, fact_entries: list) -> str:
    """The machine's own clock: the latest fact anybody recorded."""
    stamps = [_dt(e["ts"]) for e in list(reg_entries) + list(fact_entries)
              if e.get("ts")]
    stamps = [s for s in stamps if s]
    return max(stamps).date().isoformat() if stamps else ""


def counters(reg_entries: list, fact_entries: list) -> dict:
    """Every machine counter of §4.2, computed from the two sources."""
    cur = R.current(reg_entries)
    ref = _dt(as_of(reg_entries, fact_entries) or "2000-01-01")

    m_s4 = len({e.get("candidate") for e in reg_entries
                if e.get("status") == "MICRO_LIVE"})
    live = [e for e in cur.values() if e.get("status") not in R.TERMINAL]

    # KILL RATE WITH ITS DENOMINATOR. A bare count of kills says nothing
    # about the health of a stage: §4.2 asks whether a stage kills too much
    # or too little, and neither question has an answer without how many
    # candidates entered it.
    entered, killed = {}, {}
    for e in reg_entries:
        st, stage = e.get("status"), e.get("stage")
        if e.get("event") == "stage_enter" and st in R.STATUSES:
            entered.setdefault(stage, set()).add(e.get("candidate"))
        if e.get("event") == "kill":
            prev = _stage_before_kill(reg_entries, e)
            killed.setdefault(prev, set()).add(e.get("candidate"))
    kill_rate = {}
    for stage in sorted(set(entered) | set(killed)):
        n_in = len(entered.get(stage, ()))
        n_k = len(killed.get(stage, ()))
        kill_rate[stage] = {"killed": n_k, "entered": n_in}

    # ROLLING-MONTH FREEZE THROTTLE (§5), computed from the timestamps of
    # the FROZEN transitions — not from the whole history, which is what an
    # unfiltered count would report. Only V2 freezes count: a pre-V2 freeze
    # was never subject to this throttle, and M1-C1 is grandfathered out of
    # the state machine (it has no FROZEN line at all).
    frozen_recent = set()
    for e in reg_entries:
        if e.get("status") != "FROZEN":
            continue
        t = _dt(e.get("ts", ""))
        if t and ref and (ref - t).days <= THROTTLE_DAYS:
            frozen_recent.add(e.get("candidate"))

    # SELECTION DENOMINATOR — computed, never typed: the pre-V2 freezes the
    # facts file carries, plus every candidate the registry knows.
    priors = F.prior_freezes(fact_entries)
    denom_rows = [(p["candidate"], p["program"], p["verdict"]) for p in priors]
    denom_rows += [(c, e.get("program", "?"),
                    str(e.get("status", "")).lower())
                   for c, e in sorted(cur.items())]
    return {
        "m_s4": m_s4,
        "capital_engaged_usd": sum(e.get("capital_engaged_usd", 0)
                                   for e in live),
        "capital_max_loss_usd": sum(e.get("capital_max_loss_usd", 0)
                                    for e in live),
        "envelope_usd": ENVELOPE_USD,
        "kill_rate": kill_rate,
        "throttle_used": len(frozen_recent),
        "throttle_max": THROTTLE_MAX,
        "frozen_since_origin": len(denom_rows),
        "denominator_rows": denom_rows,
    }


def _stage_before_kill(entries: list, killed: dict) -> str:
    prev = None
    for e in entries:
        if e is killed:
            break
        if e.get("candidate") == killed.get("candidate"):
            prev = e.get("stage")
    return prev or killed.get("stage") or "?"


def render(reg_entries: list, fact_entries: list) -> str:
    """The Control Tower page, as text. Deterministic: same sources ->
    byte-identical output, which is what makes `--check` meaningful."""
    c = counters(reg_entries, fact_entries)
    cur = R.current(reg_entries)
    notes = F.notes(fact_entries)
    stamp = as_of(reg_entries, fact_entries)

    o = ["# Control Tower — Machine V2", ""]
    o += _wrap("*Vue régénérée depuis `REGISTRY.jsonl` et "
               "`MACHINE-FACTS.jsonl` (la vérité est dans les JSONL, jamais "
               "cette page). Spec : `docs/MACHINE-V2.md` §4. "
               f"État au {stamp}.*")

    o += ["", "## KPI de finalité (§1.0) — la première ligne qu'on lit", ""]
    o.append("| time-to-micro-live | capital risqué / verdict | "
             "time-to-scale | R net réel | vitesse d'amélioration |")
    o.append("|---|---|---|---|---|")
    # The five KPIs are measured on real orders. While no candidate has
    # reached micro-live they are not "0" — a 0 in time-to-micro-live reads
    # as "immediate". `UNKNOWN` is never `FLAT` (CLAUDE.md §5).
    o.append("| " + " | ".join(["—"] * 5) + " |")
    if notes.get("kpi"):
        o += [""] + _wrap(f"*{notes['kpi']}*")

    o += ["", "## Candidats", ""]
    o.append("| Programme | Candidat | Stage | Hash | Capital (perte max) | "
             "Outcomes | Prochain gate (au plus tôt) | Statut | "
             "Action owner |")
    o.append("|---|---|---|---|---|---|---|---|---|")
    for name in sorted(cur):
        e = cur[name]
        o.append("| {p} | {c} | {st} | `{h}` | {m} | {oc} | {g} | {s} | "
                 "{a} |".format(
                     p=e.get("program", "?"), c=name, st=_stage_label(e),
                     h=str(e.get("sha_bundle") or "")[:8], m=_money(e),
                     oc=_OUTCOMES_FR.get(e.get("outcomes"),
                                         str(e.get("outcomes"))),
                     g=_gate(e), s=e.get("status", "?"),
                     a=e.get("owner_action") or "—"))

    o += ["", "## Compteurs machine", ""]
    detail = ", ".join(f"{n} ({p}, {v})" for n, p, v in
                       c["denominator_rows"])
    bullets = [
        f"- **Candidats gelés depuis l'origine : {c['frozen_since_origin']}** "
        f"— {detail}. Dénominateur de sélection, cité dans tout dossier de "
        "scale.",
        f"- **M (candidats entrés en S4, input du gate S4.10) : "
        f"{c['m_s4']}.**",
        f"- **Capital engagé : {c['capital_engaged_usd']:g} $ · perte max "
        f"agrégée : {c['capital_max_loss_usd']:g} $** / enveloppe "
        f"{c['envelope_usd']} $ (§5).",
    ]
    if c["kill_rate"]:
        rate = " · ".join(
            f"{s.replace('S_', 'S-')} {v['killed']}/{v['entered']}"
            for s, v in sorted(c["kill_rate"].items()))
        line = f"- **Taux de kill par stage (V2)** : {rate} (tués/entrés)"
    else:
        line = ("- **Taux de kill par stage (V2)** : aucun stage encore "
                "traversé")
    if notes.get("kill_rate"):
        line += f" — {notes['kill_rate']}"
    else:
        line += "."
    bullets.append(line)
    bullets.append("- **Fenêtres brûlées** → "
                   "[`DATA-EPOCHS.md`](DATA-EPOCHS.md).")
    bullets.append(
        f"- **Throttle gels** : {c['throttle_used']}/{c['throttle_max']} sur "
        f"les {THROTTLE_DAYS} derniers jours glissants (§5).")
    for b in bullets:
        o += _wrap(b, "  ")

    budgets = F.program_budgets(fact_entries)
    if budgets:
        o += ["", "## Programmes", ""]
        o.append("| Programme | Statut | Budget S1 consommé | Notes |")
        o.append("|---|---|---|---|")
        for prog in sorted(budgets):
            b = budgets[prog]
            # The STATUS column is derived from the registry, not declared:
            # a programme's state is what its candidates are doing.
            live = [e for cand, e in sorted(cur.items())
                    if e.get("program") == prog
                    and e.get("status") not in R.TERMINAL]
            statut = (f"candidat en {str(live[0]['status']).lower()}"
                      if live else "aucun candidat vivant")
            budget = (f"{_fr_num(b['trials_used'])} essais / "
                      f"{_fr_num(b['trials_budget'])} · "
                      f"{_fr_num(b['days_used'])} j / "
                      f"{_fr_num(b['days_budget'])}")
            o.append(f"| {b['label']} | {statut} | {budget} | {b['note']} |")
    return "\n".join(o) + "\n"


def build(registry_path=R.DEFAULT_PATH, facts_path=F.DEFAULT_PATH) -> str:
    """Validate BOTH sources, then draw. A tower drawn from a source that
    does not validate is a picture of a machine that does not exist."""
    problems = [f"REGISTRY.jsonl : {p}" for p in R.validate(registry_path)]
    problems += [f"MACHINE-FACTS.jsonl : {p}" for p in F.validate(facts_path)]
    if problems:
        raise TowerError("SOURCE INVALIDE — la vue n'est pas rendue :\n  "
                         + "\n  ".join(problems))
    return render(R.load(registry_path), F.load(facts_path))
