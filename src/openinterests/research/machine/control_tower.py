"""`docs/machine/CONTROL-TOWER.md` — the VIEW, regenerated from the sources.

Spec: `docs/MACHINE-V2.md` §4 — "Deux fichiers, un principe : le JSONL est
la vérité, le MD est une vue." This module is the arrow between them.

NOTHING ON THE PAGE IS INJECTED BY HAND
---------------------------------------
`render` takes the append-only sources and NOTHING ELSE: no context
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
    prose lines;
  - `PREREGISTRATIONS.jsonl` carries `program_open`, and only that is read
    here. §1.0bis starts metrics 2 and 3 at "`programme_open` = `ts` de la
    ligne `program_open` du programme" — a clock that lives in no other
    file. Three sources rather than two is not a loosening: the guarantee
    was never the COUNT, it is that every one of them is append-only,
    committed and hashed.

The selection denominator is therefore COMPUTED — pre-V2 freezes plus the
candidates the registry knows — rather than asserted. §4.2 calls that
counter "l'anti-multiple-testing rendu visible"; a number typed onto a page
is not visible, it is claimed.

`as_of` — the page's clock — is DECLARED, as an `as_of` fact. It is never
`today` (a generator whose output moves when nobody changed a fact cannot be
checked in CI) and no longer the latest timestamp across the sources either:
that conflated "when was this page computed?" with "when did anything last
happen?", and appending an unrelated `machine_note` dated a month out slid
the rolling window past every freeze, turning the §5 brake from 4/2 DÉPASSÉ
into 0/2 respecté without a single freeze expiring. Any decisional quantity
here is declared or computed from the things it is about — never folded out
of every fact in the file.

THE ONE PRINCIPLE THAT DECIDES WHO IS COUNTED (name it before touching a
counter, because the two families read the same registry and want opposite
things from it):

  - **SELECTION-PRESSURE counters are machine-wide and PROTOCOL-AGNOSTIC.**
    The denominator "candidats gelés depuis l'origine" and the freeze
    throttle answer "how much searching has this machine done?". A freeze
    is a freeze: the three pre-V2 deaths count, and M1-C1 counts. Its
    grandfathering exempts it from the V2 STATE MACHINE, never from the
    selection pressure it genuinely exerted — a freeze that pays no
    throttle would let the machine grant itself a third real freeze in the
    month, which is the brake §5 calls "le frein anti-multiple-testing
    principal".

  - **PIPELINE-HEALTH counters are STRICTLY V2.** The kill rate per stage
    answers "is this machine's S2/S3/S4 killing too much or too little?".
    M1-C1 runs under its own frozen protocol with its own gates, so
    counting it would dilute the rate of the real challengers with a
    candidate those stages never judged.

Both families are computed here, from the same two sources, and they must
not be made consistent with each other: they are answering different
questions, and the day they agree by construction one of them has stopped
measuring anything.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

from .. import prereg as PREREG
from . import facts as F
from . import registry as R

#: The third append-only source (§1.0bis, metrics 2 and 3).
PREREG_PATH = (Path(__file__).resolve().parents[4] / "docs"
               / "PREREGISTRATIONS.jsonl")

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

#: §1.0bis: "`UNKNOWN` tant qu'elles ne sont pas mesurables, jamais 0".
#: Spelled out on the page rather than rendered as a dash, because a dash
#: reads as "nothing to say" and the whole point is that the machine knows
#: exactly what it does not know yet, and why.
UNKNOWN = "UNKNOWN"

#: THE FIVE PRIMARY METRICS OF §1.0bis, in spec order, with the
#: operational definition and the source the spec assigns to each. R2's
#: five names (`time-to-micro-live`, `capital risqué / verdict`,
#: `time-to-scale`, …) are REPLACED, not extended (§1.0, R3).
#:
#: The table used to be five dashes under five headings no code computed.
#: A metric that is defined but never measured is a metric somebody
#: eventually types in by hand — the same failure as the hand-maintained
#: denominator, one column further right.
METRICS = (
    ("r_net_reel", "R net réel du portefeuille",
     "`R_an` sur fills réels, net des frais, du funding et du slippage "
     "réalisés", "journal de fills réels S4/S5"),
    ("time_to_first_real_risk", "Time-to-first-real-risk",
     "`programme_open` → premier fill réel en S4 (l'entrée en S4 au "
     "registre n'arrête pas l'horloge : c'est le fill)",
     "prereg → journal de fills"),
    ("time_to_economic_verdict", "Time-to-economic-verdict",
     "`programme_open` → première transition registre vers KILL, "
     "INDÉTERMINÉ ou production (S5)", "prereg → REGISTRY.jsonl"),
    ("r_improvement_velocity", "R improvement velocity",
     "variation du R net réel entre deux readouts machine, rapportée au "
     "temps écoulé", "readouts machine (journal de fills)"),
    ("capital_max_perdable", "Capital maximal perdable par verdict",
     "somme des `capital_max_loss_usd` déclarés à l'entrée de chaque "
     "palier S4/S5 du candidat, à la date de son verdict",
     "REGISTRY.jsonl"),
)

#: A verdict, for metrics 3 and 5: the three ways a candidate stops being
#: a question. §1.0bis names them together — "KILL, INDÉTERMINÉ ou
#: production (S5)" — because the machine's clock stops on ANY of them,
#: not only on the happy one.
_VERDICT_STATUSES = ("KILLED", "INDETERMINATE", "CHAMPION")

#: The paliers that put capital at risk, and therefore the only lines
#: metric 5 sums.
_CAPITAL_STAGES = ("MICRO_LIVE", "CHAMPION")

#: Why three of the five cannot be measured yet. Named rather than left
#: blank: §7.7 says the real-fill journal "n'existe pas et se construit
#: avec le premier S4", so the honest value is UNKNOWN plus the reason.
_NO_FILL_JOURNAL = ("n'existe pas encore ; se construit avec le premier S4 "
                    "(§7.7)")


class TowerError(Exception):
    """A source that does not validate is not drawn."""


#: ONE parser for every machine timestamp — see `facts.parse_iso`. Having
#: two would let one of them accept what the other refuses, which is how a
#: date passes validation and then fails silently at the point of use.
_dt = F.parse_iso


def _wrap(text: str, indent: str = "") -> list:
    return textwrap.wrap(text, WRAP, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False)


def _fr_num(x) -> str:
    """French decimal comma — the page is read by one person, in French."""
    s = f"{x:g}" if isinstance(x, float) else str(x)
    return s.replace(".", ",")


def _status_label(entries: list, entry: dict) -> str:
    """Le STATUT affiché. `KILLED` est le seul terminal que la state
    machine rende atteignable depuis STRESSED, et il porte donc deux faits
    sans rapport. La page dit lequel : un candidat invalidé n'a pas été
    tué, il n'a pas été jugé."""
    st = str(entry.get("status") or "?")
    if st == "KILLED":
        reason = R.terminal_reason(entries, entry.get("candidate"))
        if reason == "invalidation":
            return "INVALIDÉ *(exécution invalide — aucun verdict)*"
        if reason == "UNDECLARED":
            return "KILLED *(motif NON DÉCLARÉ)*"
    return st


def _stage_label(entry: dict, entries: list = ()) -> str:
    """The stage cell. The grandfathering suffix is DERIVED from the line's
    own note, not supplied: M1-C1 says so itself in the registry, and a
    label the generator is told to print is a label nobody can check.

    `S_KILLED` is renamed on the page when the declared terminal reason is
    an invalidation. Le statut technique est imposé par la state machine —
    c'est le seul terminal atteignable depuis STRESSED — mais la page ne
    doit jamais présenter comme tué un candidat que personne n'a jugé."""
    stage = str(entry.get("stage") or "").replace("S_", "S-")
    if stage == "S-KILLED" and entries and R.terminal_reason(
            entries, entry.get("candidate")) == "invalidation":
        stage = "S-INVALIDÉ"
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


def as_of(fact_entries: list) -> str:
    """The declared page clock as a date string, or "" if none is declared.

    Takes ONLY the facts, and only the `as_of` kind within them: nothing
    else in either source is allowed to answer this question.
    """
    d = F.as_of_declared(fact_entries)
    return d.date().isoformat() if d else ""


def freeze_ledger(reg_entries: list, fact_entries: list) -> list:
    """Every candidate EVER FROZEN, machine-wide, once each.

    Two sources, one set: a `freeze` fact for the freezes that have no
    FROZEN transition (the three pre-V2 deaths, and M1-C1 which was seeded
    straight into SHADOW), plus the FIRST FROZEN transition of every V2
    candidate. Sorted by freeze date, then name, so the page is stable.

    Only actual freezes are here. A candidate that has merely entered
    EXPLORING has NOT been frozen — it has no T0, no hashed bundle, and
    nothing it could exert selection pressure with. Counting it under a
    heading that reads "candidats GELÉS depuis l'origine" would inflate the
    denominator with searches that never happened.
    """
    seen, rows = {}, []
    for f in F.freezes(fact_entries):
        seen[f["candidate"]] = {
            "candidate": f["candidate"], "program": f.get("program", "?"),
            "frozen_at": f["frozen_at"],
            "upper_bound": bool(f.get("frozen_at_is_upper_bound")),
            "verdict": f.get("verdict"),
            "claims_filiation": f.get("derived_from") is not None,
            "migration": R.is_migration(f)}
    for e in reg_entries:
        c = e.get("candidate")
        if e.get("status") == "FROZEN" and c not in seen:
            # FIRST FROZEN line only — a candidate re-entering FROZEN is
            # impossible (§2 forbids going back), but counting per line
            # instead of per candidate would still be the wrong shape.
            seen[c] = {"candidate": c, "program": e.get("program", "?"),
                       "frozen_at": e.get("ts"), "upper_bound": False,
                       "verdict": None,
                       # CLAIMED vs ESTABLISHED, kept apart on purpose. The
                       # first is what the line says; the second is what it
                       # proved. Only the second is exempt, and a line that
                       # claims without proving must raise rather than fall
                       # into either bucket — see `counters`.
                       "claims_filiation": e.get("derived_from") is not None,
                       "migration": R.is_migration(e)}
    for c in sorted(seen):
        rows.append(seen[c])
    rows.sort(key=lambda r: (str(r["frozen_at"]), r["candidate"]))
    return rows


def _refuse_entries_after_the_clock(ref, reg_entries, fact_entries) -> None:
    """A page may not report an event it claims not to have seen yet.

    The two clocks — the declared `as_of` and the `ts` of each recorded
    entry — were separated so that no unrelated fact could answer for the
    page's own clock. Separating them was necessary and not sufficient:
    nothing tied them back together, so a page could read "État au
    2026-09-01" while folding in a fact recorded on 2026-10-05. Either the
    page is stale and must not be rendered, or its clock is wrong; both
    are refusals, never a silent render.

    Compared at DATE granularity, which is what the page displays: the
    registry's own seed line is timestamped hours after midnight of the
    declared day, and refusing that would be pedantry, not protection.
    """
    if not ref:
        return
    late = []
    for label, entries in (("registre", reg_entries), ("faits", fact_entries)):
        for i, e in enumerate(entries, 1):
            t = _dt(e.get("ts"))
            if t is None:
                # NEVER skip. A guard that only judges what happens to parse
                # is a guard an unparseable date walks past — the entry then
                # affects the view while escaping the comparison entirely.
                # Both sources validate `ts` now, so reaching this means a
                # hand-edited file: stop, do not render.
                raise TowerError(
                    f"{label} ligne {i} : ts {e.get('ts')!r} inanalysable — "
                    "une entrée dont la date ne s'analyse pas ne peut pas "
                    "être comparée à `as_of`, donc ne peut pas être rendue")
            if t.date() > ref.date():
                what = e.get("kind") or e.get("event")
                late.append(f"{label} ligne {i} ({what}, ts={e.get('ts')})")
    if late:
        raise TowerError(
            f"`as_of` déclare l'état au {ref.date().isoformat()}, mais la vue "
            f"intègre des entrées POSTÉRIEURES : {', '.join(late)} — une page "
            "ne peut pas être arrêtée à une date et rapporter ce qui s'est "
            "passé après. Avancer l'horloge (fait `as_of` cohérent) ou "
            "retirer l'entrée ; jamais rendre antidaté")


def counters(reg_entries: list, fact_entries: list) -> dict:
    """Every machine counter of §4.2, computed from the registry and facts.

    THE PROPERTY THIS FUNCTION OWES THE §5 BRAKE, stated once because
    four separate defects have now attacked it, all in the same direction
    — under-counting, which is the direction that grants permission:

        Only an explicit AND temporally coherent advance of the page's
        declared state can carry a freeze out of the rolling window.
        No other licit append can lower the throttle.

    Enumerating the four known routes was never going to be enough; what
    is tested is the property. `tests/test_machine_control_tower.py`
    pins it by attempting every shape of licit append and asserting the
    counter cannot fall, then asserting an honest advance still can — a
    guard that also blocks the legitimate case would be the opposite bug.
    """
    cur = R.current(reg_entries)
    ref = F.as_of_declared(fact_entries)
    _refuse_entries_after_the_clock(ref, reg_entries, fact_entries)

    m_s4 = len({e.get("candidate") for e in reg_entries
                if e.get("status") == "MICRO_LIVE"})
    live = [e for e in cur.values() if e.get("status") not in R.TERMINAL]

    # ---- PIPELINE HEALTH: strictly V2. Grandfathered candidates run under
    # their own protocol and their own gates; folding them in would dilute
    # the rate of the challengers these stages actually judged.
    entered, killed = {}, {}
    for e in reg_entries:
        if e.get("candidate") in R.GRANDFATHERED:
            continue
        st, stage = e.get("status"), e.get("stage")
        if e.get("event") == "stage_enter" and st in R.STATUSES:
            entered.setdefault(stage, set()).add(e.get("candidate"))
        if e.get("event") == "kill":
            # SEUL UN VERDICT DE BATTERIE ENTRE DANS LA SANTÉ DU PIPELINE.
            # Un taux de kill répond à « ce stage tue-t-il trop ou pas
            # assez ». Une INVALIDATION ne répond ni à l'un ni à l'autre :
            # la batterie n'a rien tranché, elle a tourné sur des données
            # fausses. La compter ferait lire un bug de collecte comme un
            # jugement du stage (décision Vincent, 2026-09-02).
            if R.terminal_reason(reg_entries, e.get("candidate")) \
                    == "battery_kill":
                killed.setdefault(_stage_before_kill(reg_entries, e),
                                  set()).add(e.get("candidate"))
    kill_rate = {s: {"killed": len(killed.get(s, ())),
                     "entered": len(entered.get(s, ()))}
                 for s in sorted(set(entered) | set(killed))}

    # ---- ISSUES DU CRASH-TEST, comptées séparément et nommées.
    # §S2.6 ne connaît que PASS et KILL. Une INVALIDATION n'est ni l'un ni
    # l'autre — c'est l'absence de verdict — et la ranger dans une des deux
    # colonnes serait attribuer à la batterie une décision qu'elle n'a pas
    # prise. Trois nombres, donc, et §S2.10 ne regarde que le deuxième.
    stress = {"pass": 0, "kill": 0, "invalidation": 0}
    for cand in sorted({e.get("candidate") for e in reg_entries
                        if e.get("candidate")}):
        lines_c = [e for e in reg_entries if e.get("candidate") == cand]
        reached = {e.get("status") for e in lines_c}
        reason = R.terminal_reason(reg_entries, cand)
        if reason == "invalidation":
            stress["invalidation"] += 1
        elif reason == "battery_kill" and "STRESSED" not in reached:
            stress["kill"] += 1
        elif "STRESSED" in reached and reason != "invalidation":
            stress["pass"] += 1

    # ---- SELECTION PRESSURE: machine-wide, protocol-agnostic.
    ledger = freeze_ledger(reg_entries, fact_entries)
    throttle_used, ambiguous, throttled, migrations = 0, [], [], []
    # A FILIATION CLAIMED BUT NOT ESTABLISHED IS A REFUSAL, NEVER A GUESS.
    # This is the §5 brake's first EXEMPTION, and an exemption is
    # under-counting by construction — "the direction that grants
    # permission". Excluding a malformed one would relax the brake on the
    # strength of a key nobody validated; counting it silently would let a
    # corrupt source render as if it were clean. Both are the silent
    # permissive path this file exists to refuse.
    broken = [r for r in ledger if r["claims_filiation"] and not r["migration"]]
    if broken:
        raise TowerError(
            "filiation §5bis INVALIDE sur : "
            + ", ".join(r["candidate"] for r in broken)
            + " — l'exemption de throttle se mérite par les quatre champs de "
            "§5bis.8 (nom et sha_bundle du legacy, hash de règle commun, "
            "commit épinglé). Une filiation qu'on ne peut pas auditer ne "
            "peut pas exempter : corriger la source ou escalader")
    if ledger and not ref:
        raise TowerError(
            "aucun `as_of` déclaré alors que des gels existent — l'horloge "
            "de la page se DÉCLARE (fait `as_of`), elle ne se déduit pas "
            "d'un maximum sur des faits sans rapport ; le frein §5 ne peut "
            "pas se calculer sans elle")
    # PARSE EVERY FREEZE FIRST. Never `continue`: skipping an unparseable
    # date subtracts a slot from the anti-multiple-testing brake without
    # telling anyone. Doing it before anything else also means the newest
    # freeze is computed over dates that are known to exist.
    dated = []
    for row in ledger:
        t = _dt(row["frozen_at"])
        if not t:
            raise TowerError(
                f"gel {row['candidate']!r} : date {row['frozen_at']!r} "
                "inanalysable — un gel ne peut pas être ignoré dans le "
                "calcul du frein §5 ; corriger la source ou escalader")
        dated.append((row, t))
    if dated:
        newest = max(t for _, t in dated)
        if ref < newest:
            # A page cannot have been computed before the last event it
            # reports. Left unchecked, a back-dated as_of would push recent
            # freezes out of the window — the same under-count, other route.
            raise TowerError(
                f"`as_of` ({ref.isoformat()}) est ANTÉRIEUR au gel le plus "
                f"récent ({newest.isoformat()}) — non-sens temporel : une "
                "page ne peut pas être calculée avant l'événement qu'elle "
                "rapporte")
    for row, t in dated:
        inside = (ref - t).days <= THROTTLE_DAYS
        if row["migration"]:
            # §5bis: "une ré-instanciation legacy conforme n'y compte pas
            # (elle compte partout ailleurs)". The clause corrects a
            # CLASSIFICATION error — the throttle brakes new HYPOTHESES,
            # and re-instantiating an already-frozen rule adds none. It is
            # still in `ledger`, so it still raises the selection
            # denominator and M. Recorded by name, because a brake that is
            # relaxed in silence is a brake that was removed.
            migrations.append(row["candidate"])
        elif inside and row["upper_bound"]:
            # A BOUND CANNOT DECIDE A BRAKE. If the only thing known is
            # "frozen no later than X" and X falls inside the window, the
            # honest answer is that we do not know whether this freeze
            # consumes a slot — so the generator refuses instead of picking
            # the convenient side.
            ambiguous.append(row["candidate"])
        elif inside:
            throttle_used += 1
            throttled.append(row["candidate"])
    if ambiguous:
        raise TowerError(
            "throttle indécidable : " + ", ".join(ambiguous) + " ne "
            "porte(nt) qu'une BORNE SUPÉRIEURE de date de gel, et elle "
            "tombe dans la fenêtre glissante. Une borne ne peut pas "
            "trancher un frein — sourcer le T0 exact, ou escalader.")
    return {
        "m_s4": m_s4,
        "capital_engaged_usd": sum(e.get("capital_engaged_usd", 0)
                                   for e in live),
        "capital_max_loss_usd": sum(e.get("capital_max_loss_usd", 0)
                                    for e in live),
        "envelope_usd": ENVELOPE_USD,
        "kill_rate": kill_rate,
        "stress_outcomes": stress,
        "throttle_used": throttle_used,
        "throttle_max": THROTTLE_MAX,
        "throttle_candidates": throttled,
        "throttle_migrations": migrations,
        "throttle_exceeded": throttle_used > THROTTLE_MAX,
        "frozen_since_origin": len(ledger),
        "denominator_rows": ledger,
    }


def _verdicts(reg_entries: list) -> dict:
    """{candidate: verdict line} — the FIRST line that renders a verdict.

    First, not last: a candidate's clock stops the day the verdict is
    written, and §2 forbids anything following a terminal one anyway.
    """
    out = {}
    for e in reg_entries:
        c = e.get("candidate")
        if e.get("status") in _VERDICT_STATUSES and c not in out:
            out[c] = e
    return out


def _program_opens(prereg_entries) -> dict:
    """{program: earliest `program_open` ts} — the start of metrics 2 and 3.

    §1.0bis: "`programme_open` = `ts` de la ligne `program_open` du
    programme dans `PREREGISTRATIONS.jsonl`". A `program_open` that does
    not name its programme cannot start a clock, so it RAISES: timing
    something else is worse than timing nothing.
    """
    out = {}
    for i, e in enumerate(prereg_entries or (), 1):
        if e.get("kind") != "program_open":
            continue
        prog = e.get("program")
        if not prog:
            raise TowerError(
                f"prereg ligne {i} : `program_open` sans champ `program` — "
                "une horloge qui ne sait pas ce qu'elle chronomètre ne peut "
                "pas démarrer (§1.0bis, métriques 2 et 3)")
        t = _dt(e.get("ts"))
        if t is None:
            raise TowerError(
                f"prereg ligne {i} : `program_open` de {prog!r} porte un ts "
                f"{e.get('ts')!r} inanalysable — il ne peut pas ouvrir une "
                "mesure de durée")
        if prog not in out or t < out[prog]:
            out[prog] = t
    return out


def primary_metrics(reg_entries: list, fact_entries: list,
                    prereg_entries=(), fills=None) -> dict:
    """The five §1.0bis metrics, MEASURED — {key: {value, why}}.

    Never declared, never defaulted to 0: each value is either read off an
    append-only source or it is `UNKNOWN` WITH THE REASON. `fills` is the
    real-fill journal (§7.7, does not exist yet); passing `None` is the
    current truth, not a fallback, and the three metrics that need it say
    so by name instead of showing a dash.
    """
    _ = fact_entries          # the clock is checked by `counters`
    out = {k: {"value": UNKNOWN, "why": _NO_FILL_JOURNAL}
           for k, *_rest in METRICS}
    opens = _program_opens(prereg_entries)
    verdicts = _verdicts(reg_entries)

    if fills is None:
        out["time_to_first_real_risk"]["why"] = (
            _NO_FILL_JOURNAL + ". L'entrée en S4 au registre n'arrêterait "
            "pas cette horloge : c'est le fill qui compte")
    if not opens:
        out["time_to_economic_verdict"] = {
            "value": UNKNOWN,
            "why": "aucune ligne `program_open` au registre de "
                   "pré-enregistrement — aucun programme V2 n'a démarré "
                   "d'horloge"}
    else:
        per_prog = []
        for prog in sorted(opens):
            first = None
            for cand, line in verdicts.items():
                if line.get("program") != prog:
                    continue
                t = _dt(line.get("ts"))
                if t is not None and (first is None or t < first):
                    first = t
            if first is not None:
                per_prog.append(f"{prog} : {(first - opens[prog]).days} j")
        out["time_to_economic_verdict"] = (
            {"value": " · ".join(per_prog),
             "why": "mesuré de `program_open` au premier verdict du "
                    "programme"}
            if per_prog else
            {"value": UNKNOWN,
             "why": "programme(s) ouvert(s), aucun verdict rendu — le temps "
                    "écoulé n'est pas un verdict"})

    if verdicts:
        per_cand = []
        for cand in sorted(verdicts):
            vt = _dt(verdicts[cand].get("ts"))
            total = sum(e.get("capital_max_loss_usd", 0) for e in reg_entries
                        if e.get("candidate") == cand
                        and e.get("status") in _CAPITAL_STAGES
                        and (vt is None or (_dt(e.get("ts")) or vt) <= vt))
            per_cand.append(f"{total:g} $ ({cand})")
        out["capital_max_perdable"] = {
            "value": " · ".join(per_cand),
            "why": "paliers S4/S5 déclarés au registre jusqu'à la date du "
                   "verdict"}
    else:
        out["capital_max_perdable"] = {
            "value": UNKNOWN,
            "why": "aucun verdict rendu — la métrique se lit PAR VERDICT, "
                   "et 0 se lirait comme des verdicts déjà rendus à coût nul"}
    return out


def _stage_before_kill(entries: list, killed: dict) -> str:
    prev = None
    for e in entries:
        if e is killed:
            break
        if e.get("candidate") == killed.get("candidate"):
            prev = e.get("stage")
    return prev or killed.get("stage") or "?"


def render(reg_entries: list, fact_entries: list, prereg_entries=()) -> str:
    """The Control Tower page, as text. Deterministic: same sources ->
    byte-identical output, which is what makes `--check` meaningful."""
    c = counters(reg_entries, fact_entries)
    metrics = primary_metrics(reg_entries, fact_entries, prereg_entries)
    cur = R.current(reg_entries)
    notes = F.notes(fact_entries)
    stamp = as_of(fact_entries)

    o = ["# Control Tower — Machine V2", ""]
    o += _wrap("*Vue régénérée depuis `REGISTRY.jsonl`, "
               "`MACHINE-FACTS.jsonl` et `PREREGISTRATIONS.jsonl` (la vérité "
               "est dans les JSONL, jamais cette page). Spec : "
               f"`docs/MACHINE-V2.md` §4. État au {stamp}.*")

    o += ["", "## Métriques primaires (§1.0bis) — la première ligne qu'on "
          "lit", ""]
    # MEASURED, never declared, and `UNKNOWN` rather than 0 while a source
    # does not exist — §1.0bis, both rules. Each row carries the source it
    # was read from, so a number typed here would have nowhere to come
    # from.
    o.append("| # | Métrique | Valeur | Source · pourquoi |")
    o.append("|---|---|---|---|")
    for i, (key, label, _definition, source) in enumerate(METRICS, 1):
        m = metrics[key]
        o.append(f"| {i} | **{label}** | `{m['value']}` | {source} — "
                 f"{m['why']} |")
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
                     p=e.get("program", "?"), c=name,
                     st=_stage_label(e, reg_entries),
                     h=str(e.get("sha_bundle") or "")[:8], m=_money(e),
                     oc=_OUTCOMES_FR.get(e.get("outcomes"),
                                         str(e.get("outcomes"))),
                     g=_gate(e), s=_status_label(reg_entries, e),
                     a=e.get("owner_action") or "—"))

    o += ["", "## Compteurs machine", ""]
    detail = ", ".join(
        "{c} ({p}, {v})".format(
            c=r["candidate"], p=r["program"],
            # A candidate the registry tracks shows its LIVE status; one it
            # does not (the pre-V2 deaths) shows the verdict its fact
            # recorded.
            # Le dénominateur nomme l'état RÉEL, pas le statut technique :
            # écrire « killed » à côté d'un candidat que la batterie n'a
            # jamais jugé serait le compter comme un verdict dans la seule
            # ligne que tout dossier de scale doit citer.
            v=("invalidé" if R.terminal_reason(
                reg_entries, r["candidate"]) == "invalidation"
               else str(cur[r["candidate"]]["status"]).lower())
            if r["candidate"] in cur else r["verdict"])
        for r in c["denominator_rows"])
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
    so = c["stress_outcomes"]
    bullets.append(
        f"- **Crash-test historique — issues : {so['pass']} PASS · "
        f"{so['kill']} KILL · {so['invalidation']} INVALIDATION.** Une "
        "invalidation n'est pas un verdict : la batterie n'a rien tranché. "
        "Elle ne compte dans aucun taux de kill et ne déclenche pas §S2.10, "
        "dont la condition porte sur un kill DÉCLARÉ par la batterie.")
    if c["kill_rate"]:
        rate = " · ".join(
            f"{s.replace('S_', 'S-')} {v['killed']}/{v['entered']}"
            for s, v in sorted(c["kill_rate"].items()))
        line = f"- **Taux de kill par stage (V2)** : {rate} (tués/entrés)"
    else:
        line = ("- **Taux de kill par stage (V2)** : aucun candidat V2 n'a "
                "encore traversé de stage")
    if notes.get("kill_rate"):
        line += f" — {notes['kill_rate']}"
    else:
        line += "."
    bullets.append(line)
    bullets.append("- **Fenêtres brûlées** → "
                   "[`DATA-EPOCHS.md`](DATA-EPOCHS.md).")
    if c["throttle_exceeded"]:
        # A BRAKE THAT IS EXCEEDED MUST READ AS EXCEEDED. A page showing a
        # breached limit as if it were respected is the worst state this
        # file can be in — worse than showing nothing.
        bullets.append(
            f"- **⚠ Throttle gels : {c['throttle_used']}/"
            f"{c['throttle_max']} — PLAFOND §5 DÉPASSÉ** sur les "
            f"{THROTTLE_DAYS} derniers jours glissants "
            f"({', '.join(c['throttle_candidates'])}). Le frein "
            "anti-multiple-testing est franchi : aucun nouveau gel ne "
            "peut être justifié sans arbitrage Vincent."
            + (f" {notes['throttle']}" if notes.get("throttle") else ""))
    else:
        bullets.append(
            f"- **Throttle gels** : {c['throttle_used']}/"
            f"{c['throttle_max']} sur les {THROTTLE_DAYS} derniers jours "
            "glissants (§5).")
    if c["throttle_migrations"]:
        # An exemption that is not visible is an exemption nobody can
        # contest. It is named, counted, and pointed back at its clause.
        bullets.append(
            f"- **Hors throttle — ré-instanciations legacy §5bis : "
            f"{len(c['throttle_migrations'])}** "
            f"({', '.join(c['throttle_migrations'])}). Une règle déjà gelée, "
            "ré-instanciée à l'identique, n'ajoute aucune hypothèse : elle "
            "ne consomme pas le quota mensuel, et compte partout ailleurs "
            "(dénominateur de sélection, M, budget S1 du programme).")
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


def build(registry_path=R.DEFAULT_PATH, facts_path=F.DEFAULT_PATH,
          prereg_path=PREREG_PATH) -> str:
    """Validate the sources, then draw. A tower drawn from a source that
    does not validate is a picture of a machine that does not exist.

    `PREREGISTRATIONS.jsonl` is the THIRD append-only source, added with
    §1.0bis: metrics 2 and 3 start at `programme_open`, and that line lives
    only there. It is read for its `program_open` lines and nothing else —
    and a tampered entry stops the page, because a pre-registration edited
    after the fact is exactly the thing this project's clocks are anchored
    against.
    """
    problems = [f"REGISTRY.jsonl : {p}" for p in R.validate(registry_path)]
    problems += [f"MACHINE-FACTS.jsonl : {p}" for p in F.validate(facts_path)]
    preregs = PREREG.load(prereg_path)
    problems += [f"PREREGISTRATIONS.jsonl : entrée {e.get('name')!r} altérée "
                 "— son empreinte ne correspond plus à son contenu"
                 for e in preregs if e.get("tampered")]
    if problems:
        raise TowerError("SOURCE INVALIDE — la vue n'est pas rendue :\n  "
                         + "\n  ".join(problems))
    return render(R.load(registry_path), F.load(facts_path), preregs)
