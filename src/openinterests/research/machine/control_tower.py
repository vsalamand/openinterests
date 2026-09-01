"""`docs/machine/CONTROL-TOWER.md` — the VIEW, regenerated from the JSONL.

Spec: `docs/MACHINE-V2.md` §4 — "Deux fichiers, un principe : le JSONL est
la vérité, le MD est une vue." This module is the arrow between them.

WHAT IS DERIVABLE, AND WHAT IS HONESTLY NOT
-------------------------------------------
The registry holds one line per transition of the V2 machine. From it we
can derive, mechanically and without judgement: the candidate table, M
(candidates ever entered in MICRO_LIVE — an INPUT of the S4.10 gate, §4.2),
engaged capital and aggregate max loss against the §5 envelope, the kill
rate per stage, and the rolling-month freeze throttle.

Three things in the current page are NOT in the registry and cannot be
invented here:

  1. **the five finality KPIs (§1.0)** — they are measured on real orders
     and real R, and no line of the registry carries them yet;
  2. **"candidats gelés depuis l'origine"** — the selection denominator
     cited in every scale dossier. The committed page says 4 (H1, H2, H-R1,
     M1-C1); the registry only knows M1-C1, because the first three were
     frozen before the V2 registry existed. Deriving it from the JSONL
     alone would print **1**, and quietly shrinking the multiple-testing
     denominator by a factor of four is the single most dangerous number
     this file could get wrong. So it is REFUSED, not guessed: absent a
     supplied value, the generator prints a visible marker;
  3. **the programmes table** (S1 budget consumed) — it lives in
     `M1-TRIALS.jsonl` and in each programme's own dossier.

`Context` carries those three, and only those. Everything a `Context` field
holds is a fact the JSONL does not contain — which makes the class itself
the list of things still to be wired, rather than a place to park anything
awkward.
"""
from __future__ import annotations

import dataclasses
import textwrap

from . import registry as R

#: Prose is wrapped, tables are not. A generated page with 300-character
#: bullets produces a git diff nobody reads, and an unreadable diff on the
#: machine's own state page defeats the reason it is in git at all. Table
#: rows are left long on purpose: wrapping one breaks the Markdown.
WRAP = 76

#: §5 aggregate max-loss envelope, the only figure Vincent has to hold in
#: his head. Quoted, never recomputed.
ENVELOPE_USD = 500

_OUTCOMES_FR = {"sealed": "scellés", "visible": "visibles"}

#: What is printed when a non-derivable number was not supplied. Loud on
#: purpose: a dash reads as "zero" to a tired reader, and one of these
#: fields is the selection denominator.
MISSING = "**⚠ NON DÉRIVABLE DU JSONL — à fournir**"


@dataclasses.dataclass
class Context:
    """The facts the registry does not hold. See the module docstring."""
    as_of: str = ""
    #: The five §1.0 KPIs, in order, plus the note under the table.
    kpi: tuple = ("—", "—", "—", "—", "—")
    kpi_note: str = ""
    #: Selection denominator INCLUDING the pre-V2 frozen candidates.
    frozen_since_origin: "int | None" = None
    frozen_since_origin_detail: str = ""
    kill_rate_note: str = ""
    #: ((programme, statut, budget S1 consommé, notes), ...)
    programs: tuple = ()


def _wrap(text: str, indent: str = "") -> list:
    return textwrap.wrap(text, WRAP, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False)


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


def counters(entries: list) -> dict:
    """The machine counters that ARE derivable (§4.2).

    `m_s4` is not documentary: it divides alpha at the single promotion
    point (§S4.10), so it is computed from the registry rather than
    maintained by hand — a hand-maintained M is a gate threshold that
    drifts.
    """
    cur = R.current(entries)
    m_s4 = len({e.get("candidate") for e in entries
                if e.get("status") == "MICRO_LIVE"})
    live = [e for e in cur.values()
            if e.get("status") not in R.TERMINAL]
    kills_by_stage = {}
    for e in entries:
        if e.get("event") == "kill" or e.get("status") == "KILLED":
            prev = _stage_before_kill(entries, e)
            kills_by_stage[prev] = kills_by_stage.get(prev, 0) + 1
    return {
        "m_s4": m_s4,
        "capital_engaged_usd": sum(e.get("capital_engaged_usd", 0)
                                   for e in live),
        "capital_max_loss_usd": sum(e.get("capital_max_loss_usd", 0)
                                    for e in live),
        "envelope_usd": ENVELOPE_USD,
        "kills_by_stage": kills_by_stage,
        "frozen_in_registry": len({e.get("candidate") for e in entries
                                   if e.get("status") == "FROZEN"}),
        "candidates_known": len(cur),
    }


def _stage_before_kill(entries: list, killed: dict) -> str:
    prev = None
    for e in entries:
        if e is killed:
            break
        if e.get("candidate") == killed.get("candidate"):
            prev = e.get("stage")
    return prev or killed.get("stage") or "?"


def render(entries: list, context: "Context | None" = None) -> str:
    """The Control Tower page, as text. Deterministic: same JSONL + same
    context -> byte-identical output, which is what makes a `--check` mode
    meaningful."""
    ctx = context or Context()
    cur = R.current(entries)
    c = counters(entries)
    o = ["# Control Tower — Machine V2", ""]
    o += _wrap("*Vue régénérée depuis `REGISTRY.jsonl` (la vérité est le "
               "JSONL, jamais cette page). Spec : `docs/MACHINE-V2.md` §4."
               + (f" État au {ctx.as_of}.*" if ctx.as_of else "*"))
    o += ["", "## KPI de finalité (§1.0) — la première ligne qu'on lit", ""]
    o.append("| time-to-micro-live | capital risqué / verdict | "
             "time-to-scale | R net réel | vitesse d'amélioration |")
    o.append("|---|---|---|---|---|")
    o.append("| " + " | ".join(str(x) for x in ctx.kpi) + " |")
    if ctx.kpi_note:
        o += [""] + _wrap(f"*{ctx.kpi_note}*")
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
                     h=str(e.get("sha_bundle") or "")[:8],
                     m=_money(e),
                     oc=_OUTCOMES_FR.get(e.get("outcomes"),
                                         str(e.get("outcomes"))),
                     g=_gate(e), s=e.get("status", "?"),
                     a=e.get("owner_action") or "—"))
    o += ["", "## Compteurs machine", ""]
    bullets = []
    if ctx.frozen_since_origin is None:
        bullets.append(
            f"- **Candidats gelés depuis l'origine : {MISSING}** — le "
            f"registre V2 n'en connaît que {c['candidates_known']} ; les "
            "candidats gelés avant lui n'y ont pas de ligne. Ce compteur "
            "est le DÉNOMINATEUR DE SÉLECTION cité dans tout dossier de "
            "scale : le sous-estimer est la pire erreur que cette page "
            "puisse faire.")
    else:
        bullets.append(
            f"- **Candidats gelés depuis l'origine : "
            f"{ctx.frozen_since_origin}**" +
            (f" — {ctx.frozen_since_origin_detail}"
             if ctx.frozen_since_origin_detail else "") +
            " Dénominateur de sélection, cité dans tout dossier de scale.")
    bullets.append(f"- **M (candidats entrés en S4, input du gate S4.10) : "
                   f"{c['m_s4']}.**")
    bullets.append(f"- **Capital engagé : {c['capital_engaged_usd']:g} $ · "
                   f"perte max agrégée : {c['capital_max_loss_usd']:g} $** / "
                   f"enveloppe {c['envelope_usd']} $ (§5).")
    if c["kills_by_stage"]:
        kb = " · ".join(f"{k} : {v}" for k, v in
                        sorted(c["kills_by_stage"].items()))
        bullets.append(f"- **Taux de kill par stage (V2)** : {kb}.")
    else:
        bullets.append(
            "- **Taux de kill par stage (V2)** : aucun kill enregistré" +
            (f" — {ctx.kill_rate_note}" if ctx.kill_rate_note else "."))
    bullets.append("- **Fenêtres brûlées** → "
                   "[`DATA-EPOCHS.md`](DATA-EPOCHS.md).")
    bullets.append(f"- **Throttle gels** : {c['frozen_in_registry']}/2 sur le "
                   "mois glissant.")
    for b in bullets:
        o += _wrap(b, "  ")
    if ctx.programs:
        o += ["", "## Programmes", ""]
        o.append("| Programme | Statut | Budget S1 consommé | Notes |")
        o.append("|---|---|---|---|")
        for row in ctx.programs:
            o.append("| " + " | ".join(str(x) for x in row) + " |")
    return "\n".join(o) + "\n"
