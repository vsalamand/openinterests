from __future__ import annotations

import re

from openinterests.read import Read, Level
from openinterests.pointers import (
    resolve_pointer, matches, matches_text, is_numeric, num_key,
    prose_number_tokens, display_value,
)


def _all_atoms(read: Read) -> list:
    return [a for a, _ in _iter_atoms(read)]


def _level_atoms(level: Level) -> list:
    extra = [a for a in (level.first_target, level.invalidation) if a is not None]
    return [level.trigger, level.distance_pct, level.spot_ref] + extra + list(level.atoms)


def _geometry_atoms(level: Level) -> list:
    """The atoms the RENDERER reads as floats — trigger, target, stop and the
    two computed distances. They price the plan and hash into the cards, so
    they must trace to a NUMBER in state; a text atom here would render a
    price nobody declared."""
    return [a for a in (level.trigger, level.distance_pct, level.spot_ref,
                        level.first_target, level.invalidation) if a is not None]


def _iter_atoms(read: Read):
    """Yield (atom, is_geometry) — geometry atoms carry the plan's prices."""
    if read.hook is not None:
        for a in read.hook.atoms:
            yield a, False
    for a in read.verdict.atoms:
        yield a, False
    for b in read.bias_check:
        for a in b.atoms:
            yield a, False
    for b in read.story:
        for a in b.atoms:
            yield a, False
    for l in read.levels:
        geo = {id(a) for a in _geometry_atoms(l)}
        for a in _level_atoms(l):
            yield a, id(a) in geo


def _iter_blocks(read: Read):
    if read.hook is not None:
        yield "hook", read.hook.prose, read.hook.atoms
    yield "verdict", read.verdict.prose, read.verdict.atoms
    for i, b in enumerate(read.bias_check):
        yield f"bias_check[{i}]", b.prose, b.atoms
    for i, b in enumerate(read.story):
        yield f"story[{i}]", b.prose, b.atoms
    for i, l in enumerate(read.levels):
        yield f"level[{i}]", l.prose_chain, _level_atoms(l)


#: Generation artefacts that must never reach a reader. On 2026-08-06 a
#: published Day Trade brief carried "…between the two walls.query.fo
#: removeme" — model junk that passed the gate AND the lint, because every
#: check asked "is this number real?" and none asked "is this text?".
_ARTEFACT = re.compile(
    r"(?:\bremoveme\b|\bTODO\b|\bFIXME\b|\blorem ipsum\b"
    r"|\bplaceholder\b|<\|[^>]*\|>|\{\{.*?\}\}"
    r"|https?://|\w+\.(?:com|net|org|io|fo)\b"
    r"|[a-z]{2,}\.[a-z]{2,}\s+\w+\b(?<!\bvs\b))", re.IGNORECASE)


def validate_artefacts(read: Read) -> list:
    """Reject machine junk in reader-facing prose — a separate question from
    'does every number trace', which is what every other check asks."""
    v = []
    for label, prose, _ in _iter_blocks(read):
        for m in _ARTEFACT.finditer(prose or ""):
            frag = (prose[max(0, m.start() - 30):m.end() + 20]).replace("\n", " ")
            v.append(f"[artefact] {label}: «{m.group(0)}» — generation junk "
                     f"in reader prose …{frag}…")
    return v


def validate_structure(read: Read, profile: str = "full") -> list:
    v = []
    if len(read.story) < 2:
        v.append(f"[structure] story has {len(read.story)} block(s), need >= 2")
    if profile == "full" and len(read.bias_check) < 2:
        v.append(f"[structure] bias_check has {len(read.bias_check)} block(s), need >= 2")
    dirs = [l.direction for l in read.levels]
    if "up" not in dirs:
        v.append("[structure] no 'up' level")
    if "down" not in dirs:
        v.append("[structure] no 'down' level")
    for i, l in enumerate(read.levels):
        if not l.prose_chain.strip():
            v.append(f"[structure] level[{i}] missing prose_chain")
        if not l.guardrail.strip():
            v.append(f"[structure] level[{i}] missing guardrail")
    if not read.meta.change_note.strip():
        v.append("[structure] meta.change_note is empty")
    return v


def validate_provenance(read: Read, state: dict) -> list:
    v = []
    for atom, geometry in _iter_atoms(read):
        try:
            sv = resolve_pointer(state, atom.pointer)
        except (KeyError, IndexError, ValueError):
            v.append(f"[provenance] pointer «{atom.pointer}» does not resolve in state")
            continue
        if sv is None:
            # A hole is not a text fact: without this, `matches_text` would
            # happily trace a display reading "None" back to it.
            v.append(f"[provenance] pointer «{atom.pointer}» holds no value in state")
            continue
        if not is_numeric(sv):
            # A state fact with no magnitude — options.front_expiry_date, a
            # venue name. The prompt ASKS the brief to cite the expiry date,
            # so it needs a provenance path; run through `matches` it was
            # rejected whatever the model wrote, because `float("2026-08-14")`
            # raises and the check fails closed. That deterministic rejection
            # killed every generation from 2026-08-13 (found 2026-08-14).
            if geometry:
                v.append(f"[provenance] «{atom.pointer}» holds no number ({sv!r}): "
                         "a level's trigger, target, stop or distance must "
                         "trace to a numeric state fact")
            elif not matches_text(atom.display, sv):
                v.append(
                    f"[provenance] display «{atom.display}» does not trace to state "
                    f"at «{atom.pointer}» (state holds {sv})"
                )
            continue
        dv = display_value(atom.display)
        if not matches(atom.display, dv, sv):
            v.append(
                f"[provenance] display «{atom.display}» does not trace to state at «{atom.pointer}» "
                f"(state holds {sv})"
            )
        if not matches(atom.display, atom.value, dv):
            v.append(
                f"[provenance] atom value {atom.value} inconsistent with display «{atom.display}»"
            )
    return v


def validate_reconciliation(read: Read) -> list:
    v = []
    for label, prose, atoms in _iter_blocks(read):
        declared = {num_key(a.display) for a in atoms}
        for tok in prose_number_tokens(prose):
            if num_key(tok) not in declared:
                v.append(f"[reconcile] number «{tok}» in {label} prose is not a declared atom")
    # change_note summarizes existing facts: reconcile against the UNION of all
    # declared atoms in the read, not a single block's atom list.
    declared_all = {num_key(a.display) for a in _all_atoms(read)}
    for tok in prose_number_tokens(read.meta.change_note):
        if num_key(tok) not in declared_all:
            v.append(f"[reconcile] number «{tok}» in change_note prose is not a declared atom")
    return v


def _last_daily_close(state: dict) -> "float | None":
    """Final 4h close of the last COMPLETE UTC day in the state's series."""
    candles = ((state.get("series") or {}).get("candles_4h")) or []
    days: dict = {}
    for c in candles:
        days.setdefault(c["t"] - (c["t"] % 86400), []).append(c)
    closes = [float(sorted(cs, key=lambda x: x["t"])[-1]["c"])
              for d, cs in sorted(days.items()) if len(cs) == 6]
    return closes[-1] if closes else None


def reference_close(state: dict, cadence: str) -> tuple:
    """(clôture de référence, nom de la bougie) pour la règle « le plan
    regarde devant ».

    UNE SEULE SOURCE, parce que deux en feraient des jumelles. Le gate
    l'utilise pour REFUSER un plan que le marché a déjà exécuté, et le
    prompt l'utilise pour DONNER la borne au modèle au lieu de la lui
    faire deviner. Si les deux la calculaient chacune de leur côté, le
    jour où l'une change de bougie l'autre refuserait des plans corrects
    — et personne ne saurait pourquoi.

    La bougie suit la règle du produit : le swing agit sur la clôture
    quotidienne, l'intraday sur la 4 h. Juger un déclencheur intraday
    contre la clôture d'hier faux-rejetterait tout plan bâti après un
    mouvement de nuit.
    """
    if "swing" in (cadence or ""):
        return _last_daily_close(state), "daily"
    closes = ((state.get("structure") or {}).get("last_4h_closes")) or []
    last = float(closes[-1]) if closes else _last_daily_close(state)
    return last, "4-hour"


def validate_integrity(read: Read, state: dict) -> list:
    """Pre-publication integrity — the checks a paying reader would run
    (panel 2026-07-31, first ETH brief: BTC units in an ETH read, both
    triggers on the same collapsed level, a trigger the market had already
    satisfied). A failure regenerates; it must never publish."""
    v = []
    ups = [l for l in read.levels if l.direction == "up"]
    dns = [l for l in read.levels if l.direction == "down"]
    tu = float(ups[0].trigger.value) if ups else None
    td = float(dns[0].trigger.value) if dns else None
    # Width check covers equal, INVERTED (td > tu — every price satisfies
    # both plans) and near-zero zones (audit 2026-08-03; was exact float
    # equality only). Threshold: 0.05% of the up trigger.
    if tu is not None and td is not None and tu - td <= abs(tu) * 0.0005:
        v.append(f"[integrity] up/down triggers {tu:g}/{td:g} leave no real "
                 "no-trade zone (inverted or collapsed) — a single pivot needs "
                 "distinct acceptance and rejection levels")
    # The reference candle matches the brief's own trigger rule: swing acts
    # on the daily close, tactical/intraday on the 4-hour close — judging an
    # intraday trigger against yesterday's daily close would false-reject
    # every plan built after an overnight move.
    last_close, candle = reference_close(state, read.meta.cadence or "")
    if last_close is not None:
        if tu is not None and last_close > tu:
            v.append(f"[integrity] bullish trigger {tu:g} is already satisfied: "
                     f"the last {candle} close printed {last_close:g} above it — "
                     "the plan must look forward, not describe the past")
        if td is not None and last_close < td:
            v.append(f"[integrity] bearish trigger {td:g} is already satisfied: "
                     f"the last {candle} close printed {last_close:g} below it — "
                     "the plan must look forward, not describe the past")
    if read.meta.asset != "BTC":
        for label, prose, _atoms in _iter_blocks(read):
            # Quantity-in-BTC patterns only ("12.3k BTC", "1,200 BTC") — a
            # blanket \bBTC\b ban also hit legitimate cross-asset context
            # ("ETH lagging BTC into the expiry") and forced 3 repair
            # rounds over a correct word (audit 2026-08-03).
            if re.search(r"\d[\d,.]*\s*k?\s*BTC\b", prose):
                v.append(f"[integrity] {label} prose quotes BTC units in a "
                         f"{read.meta.asset} brief — flow quantities are "
                         f"denominated in {read.meta.asset}")
    return v


def validate_read(read: Read, state: dict, profile: str = "full") -> list:
    return (
        validate_structure(read, profile)
        + validate_provenance(read, state)
        + validate_reconciliation(read)
        + validate_integrity(read, state)
        + validate_artefacts(read)
    )


#: The gate's check families, in the order a violation names them. The
#: KPI groups by this: "11 rejections, 6 of them one dictionary word" is
#: actionable, "11 rejections" is a number nobody can act on.
GATE_CLASSES = (
    "provenance", "integrity", "structure", "reconcile", "artefact",
    "state-diff", "lexicon", "BAN", "style", "close", "referent",
    "bridge", "register", "iv-expiry",
)


def gate_failure_class(violations) -> str:
    """The family of the FIRST violation — the one that actually cost the
    brief, since the gate reports the first and the run stops there.

    Unrecognised prefixes return "other" rather than raising: a KPI that
    crashes on a new check family would take the product down with it,
    which is a strictly worse trade than an unclassified row.
    """
    first = (violations or [None])[0]
    if not first:
        return "unknown"
    # `brief_lint` prefixes its own violations with "- " when the
    # copywriter collects them, so the bracket is not always first.
    m = re.match(r"\s*(?:-\s*)?\[([a-zA-Z-]+)\]", str(first))
    if not m:
        return "other"
    name = m.group(1)
    return name if name in GATE_CLASSES else "other"
