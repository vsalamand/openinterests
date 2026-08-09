from __future__ import annotations
import re

from openinterests.read import Read, Level, branch_rr, effective_grade, friction_for
from openinterests.renderers.audit import render_coverage, render_full_data

_ARROW = {"up": "↑", "down": "↓"}

#: Ladder candidates: (path from the STATE ROOT, label). Order = dedupe
#: priority — when two levels sit within _LADDER_DEDUPE_PCT of each other the
#: earlier (more-watched) entry wins. Labels stay lexicon vocabulary,
#: lowercase, no acronyms, so the ladder passes the output lint unchanged.
#: A list value (e.g. the anchored-vwap series) contributes its last non-None
#: element.
_LADDER_CANDIDATES = [
    (("structure", "vp_week", "vah"), "weekly value-area high"),
    (("structure", "vp_week", "poc"), "weekly point of control"),
    (("structure", "vp_week", "val"), "weekly value-area low"),
    (("structure", "pwh"), "prior week high"),
    (("structure", "pwl"), "prior week low"),
    (("structure", "pdh"), "prior day high"),
    (("structure", "pdl"), "prior day low"),
    (("orderbook", "top_bid_wall_price"), "bid wall"),
    (("orderbook", "top_ask_wall_price"), "ask wall"),
    (("options", "flip_display"), "gamma flip"),
    (("series", "avwap", "from_swing_low"), "anchored vwap (swing low)"),
    (("series", "avwap", "from_swing_high"), "anchored vwap (swing high)"),
    (("structure", "vp_comp30", "vah"), "30-day value-area high"),
    (("structure", "vp_comp30", "poc"), "30-day point of control"),
    (("structure", "vp_comp30", "val"), "30-day value-area low"),
]
_LADDER_DEDUPE_PCT = 0.15
_LADDER_PER_SIDE = 4
_TRIGGER_MATCH_PCT = 0.05


def _dist_pct(v: float) -> str:
    """A distance from spot that never renders as `0.0`.

    Tenths read as zero for anything under 0.05%, and a trigger THAT close
    is the most decision-relevant number the brief prints — the agent book
    was already saying `+0.03%` for the level the Decision Box called
    `+0.0%` (A-25, extended to the brief layer). No `<` bound here: a raw
    comparator in prose opens a fake tag and blinds the lint scans.
    """
    return f"{v:+.2f}" if abs(v) < 0.1 else f"{v:+.1f}"


def _px(v: float) -> str:
    """Price display that keeps sub-unit precision: ETH triggers live on a
    2.5-step grid, and `:,.0f` silently rounded 1,872.5 to 1,872 — the plan
    and the setup head showed two different triggers (panel catch
    2026-08-01). One source of truth: the value's own precision."""
    return f"{v:,.1f}" if v % 1 else f"{v:,.0f}"


def _disp(v: float, scale: float) -> str:
    """Display rounding at the asset's scale for DENSE surfaces (ladder,
    decision box): on a BTC-scale chart "62,228.8" is decimal noise
    (reader 2026-08-06); the lint's half-unit tolerance covers the
    rounding. ETH-scale prices keep their half-point grid via _px."""
    return f"{v:,.0f}" if scale >= 5000 else _px(v)


def _resolve_level(state: dict, path: tuple) -> "float | None":
    node = state
    for key in path:
        node = node.get(key) if isinstance(node, dict) else None
    if isinstance(node, list):
        node = next((x for x in reversed(node) if isinstance(x, (int, float))), None)
    return float(node) if isinstance(node, (int, float)) else None


#: Intraday furniture excluded from the swing ladder.
_INTRADAY_LABELS = {"prior day high", "prior day low", "bid wall", "ask wall"}


def render_key_levels(state: dict | None, read: "Read | None" = None,
                      profile: str = "tactical") -> list[str]:
    """The hierarchical price ladder that opens the brief.

    Built deterministically from the facts file, not the LLM, so spot and the
    map are always visible. Shape (per the reader feedback): Resistance block,
    bold spot line, Support block; each level shows its %-distance once (the
    parenthesized signed form is lint-exempt — it is computed from two state
    prices, never invented); the day's read triggers are annotated in place
    (`← up trigger` / `← down trigger`) or force-included when no named level
    matches them. Returns [] when the state carries no spot.
    """
    spot = ((state or {}).get("structure") or {}).get("spot_usd")
    if not isinstance(spot, (int, float)) or not spot:
        return []
    picked: list = []
    for path, label in _LADDER_CANDIDATES:
        if profile == "swing" and label in _INTRADAY_LABELS:
            continue
        price = _resolve_level(state, path)
        if price is None:
            continue
        # A level that collapses into one already picked is CONFLUENCE, not
        # a duplicate to discard: three names on one price is the strongest
        # thing a level can say, and the ladder silently ate it (panel
        # 2026-08-07: "triple confluence at 1,882.5 never named").
        near = next((i for i, (p, _, _, _) in enumerate(picked)
                     if abs(price - p) / spot * 100 < _LADDER_DEDUPE_PCT),
                    None)
        if near is not None:
            picked[near][3].append(label)
            continue
        picked.append([price, label, "", []])

    # Annotate the day's triggers in place, or add them as their own rows.
    triggers = {}
    for lv in (read.levels if read is not None else []):
        triggers.setdefault(lv.direction, float(lv.trigger.value))
    for direction, t_price in triggers.items():
        note = " ← up trigger" if direction == "up" else " ← down trigger"
        for i, (price, label, old_note, also) in enumerate(picked):
            if abs(price - t_price) / spot * 100 < _TRIGGER_MATCH_PCT:
                # The row takes the trigger's EXACT price: the gamma flip
                # showed 62,900 (display rounding) as the down-trigger row
                # while the plan said 62,877 — two prices for one level
                # (grok catch, 2026-08-02).
                picked[i] = [t_price, label, old_note or note, also]
                break
        else:
            picked.append([t_price, "plan trigger", note, []])

    def side_rows(rows):
        # Nearest N to spot, triggers always kept, displayed top-down.
        # A non-trigger level hugging spot (<0.2%) is noise, not a level.
        rows = [r for r in rows
                if r[2] or r[1].endswith("trigger")
                or abs(r[0] - spot) / spot * 100 >= 0.2]
        rows = sorted(rows, key=lambda r: abs(r[0] - spot))
        kept = rows[:_LADDER_PER_SIDE]
        for row in rows[_LADDER_PER_SIDE:]:
            if row[2] or row[1].endswith("trigger"):
                kept[-1] = row
        return sorted(kept, key=lambda r: -r[0])

    above = side_rows([r for r in picked if r[0] > spot])
    below = side_rows([r for r in picked if r[0] <= spot])

    # Mobile-width rows (reader screenshots 2026-08-06: the old padded
    # columns hit ~46 chars and double-wrapped on a ~38-char phone <pre>,
    # destroying the alignment monospace was for). Trigger annotation is a
    # 2-char ▲/▼ prefix now, prices display-round at asset scale, and the
    # price column width adapts to the widest price actually shown.
    pw = max((len(_disp(p, spot)) for p, _, _, _ in above + below), default=6)

    def fmt(price, label, note, also=()):
        mark = ("▲ " if "up trigger" in note
                else ("▼ " if "down trigger" in note else "  "))
        pct = f"({_dist_pct((price - spot) / spot * 100)}%)"
        # Display-only compaction so the row fits the phone budget at every
        # asset scale (ETH prices carry a half-point decimal). The prose keeps
        # the full lexicon names — an abbreviation is not a second framing.
        label = (label.replace("anchored vwap (swing low)", "vwap from swing low")
                 .replace("anchored vwap (swing high)", "vwap from swing high")
                 .replace("30-day ", "30d "))
        # Confluence is the level's strongest claim: mark it where the eye
        # already is (panel 2026-08-07). The first form appended "+2" to the
        # label — and the very next panel read it as a display artefact
        # ("prior day high +1"), which is fair: a bare number glued to a
        # name looks like a bug. A prefix symbol, explained once under the
        # block, cannot be mistaken for part of the label.
        if len(also) >= 1 and mark == "  ":
            mark = "◆ "
        return f"{mark}{_disp(price, spot):>{pw}} {label} {pct}"

    lines = [f"**Spot {spot:,.0f}**", "", "### Key levels", "```"]
    if above:
        lines.append("Resistance")
        lines.extend(fmt(*r) for r in above)
    if below:
        lines.append("Support")
        lines.extend(fmt(*r) for r in below)
    lines.append("```")
    if any(r[2] for r in above + below):
        lines.append("*▲ ▼ mark the plan's trigger levels*")
    # One plain-English line for the densest concept on the map (reader ask).
    if any(r[3] for r in above + below):
        lines.append("◆ several levels at this price")
    if any(label == "gamma flip" for _, label, _, _ in above + below):
        lines.append("*gamma flip ≈ where dealer hedging turns from dampening "
                     "moves to amplifying them*")
    lines.append("")
    return lines


_PATH = {"up": "Bullish", "down": "Bearish"}

_GRADE_WORD = {"A": "strong", "B": "moderate", "C": "observation only"}


def _bottom_line(read: Read, profile: str = "swing") -> str:
    friction = friction_for(read.meta.cadence)
    """One deterministic closing line (reader ask): posture + best grade on
    offer. Composed from the triggers and effective grades only — no new
    facts, so it cannot contradict the narrative."""
    ups = [lv for lv in read.levels if lv.direction == "up"]
    dns = [lv for lv in read.levels if lv.direction == "down"]
    if not ups or not dns:
        return ""
    up = float(ups[0].trigger.value)
    dn = float(dns[0].trigger.value)
    grades = [g for g in (effective_grade(lv, friction) for lv in read.levels) if g]
    best = min(grades) if grades else None  # 'A' < 'B' < 'C'
    # "Action:" verdict head (panel 2026-08-01, all three personas): the
    # brief ends on what to DO, in bold, not on an analyst's shrug. The
    # candle word follows the profile — the first tactical brief closed on
    # "daily candle close" in a 4-hour-rule plan (grok catch, 2026-08-02).
    candle = "daily candle" if profile == "swing" else "4-hour candle"
    line = (f"**Action: flat inside {_px(dn)}–{_px(up)}.** A {candle} "
            "close beyond a trigger activates its plan — until then, patience")
    if best:
        line += f" (best setup on offer: {best}, {_GRADE_WORD[best]})"
    return line + "."


def _emission_filter_note(state, lv, profile: str) -> "str | None":
    """swing-2.0 emission filter, mirrored on the reading surface: a branch
    whose card the ruleset routes to the filtered arm must SAY so — the
    published plan and the journaled card are twins (SURFACES rule)."""
    if state is None:
        return None
    # Guarded: this sits on the BRIEF render path. A malformed candle row
    # that would only have cost the cards must never cost the publication —
    # no filter verdict is the safe degradation (the card side fails on its
    # own try-wrapped path and the run log says so).
    try:
        from openinterests.cards import emit as cards_emit
        from openinterests.cards.ruleset import emission_filter_reason
        tf = "swing" if profile == "swing" else "intraday"
        return emission_filter_reason(tf, cards_emit._setup_type(state, lv),
                                      cards_emit._regime_from_state(state))
    except Exception:  # noqa: BLE001
        return None


def _level_line(lv: Level, friction: float = 0.0,
                spot: "float | None" = None,
                filter_note: "str | None" = None) -> str:
    """One trade-plan branch: labeled head + the chain's own line breaks.

    The head shows the trigger and its signed distance once (the
    parenthesized form is lint-exempt). The distance is COMPUTED from spot
    (audit 2026-08-05: the model quoted the levels-block trigger's distance
    for a different plan trigger — "1,905 (+0.3%)" when the truth was
    +2.5%; deterministic beats generated). Falls back to the atom when
    spot is missing.
    """
    arrow = _ARROW.get(lv.direction, "•")
    eff = effective_grade(lv, friction)
    grade = f" · Setup {eff}" if eff else ""
    trig_v = float(lv.trigger.value)
    if spot:
        dist = _dist_pct((trig_v - spot) / spot * 100)
    else:
        dist = ("+" if lv.direction == "up" else "-") + lv.distance_pct.display
    head = (f"**{arrow} {_PATH.get(lv.direction, lv.direction)} · "
            f"{lv.trigger.display} ({dist}% from spot){grade}**")
    chain = lv.prose_chain.replace("\n", "  \n")
    # Deterministic risk/reward line from the structured endpoints (reader
    # ask): signed moves from the trigger, in the lint-exempt parenthesized
    # form since both are computed from state-backed atom values.
    rr = ""
    if lv.first_target is not None and lv.invalidation is not None:
        trig = float(lv.trigger.value)
        risk = (float(lv.invalidation.value) - trig) / trig * 100
        target = (float(lv.first_target.value) - trig) / trig * 100
        # Say WHICH reference (panel 2026-08-07): the branch head prints
        # the trigger's distance from SPOT while these print distance from
        # the TRIGGER, and both were bare percentages. The reader read it
        # as an inconsistency, correctly — nothing said they measured
        # different things.
        rr = (f"From the trigger: Risk ({risk:+.1f}%) · "
              f"Target ({target:+.1f}%)")
        if risk:
            ratio = abs(target) / abs(risk)
            net = ratio - friction
            rr += f" · R:R ({ratio:.1f}) · net ({net:.1f})"
            # Publishing a thin R:R as tradable kills credibility (reader
            # panel 2026-07-30; minimum set to 2 by Vincent). Judged NET of
            # the product's assumed friction (geometry freeze 2026-08-05):
            # a 2.1 geometric intraday ratio is 1.9 after the 0.2R the
            # brief's own text assumes — flag it, never dress it.
            if filter_note:
                # Emission filter (ruleset swing-2.0): the card went to the
                # filtered arm, so the branch is observation-only whatever
                # its ratio — one flag, the filter named, nothing dressed.
                rr += (f" — **observation only: filtered by rule "
                       f"({filter_note})**")
            elif net < 2.0:
                # One flag, once. The second sentence ("No entry under
                # current risk parameters — levels kept for observation
                # until the structure improves") said nothing the flag did
                # not, and "observation only" then appeared seven times in
                # one brief (prose audit 2026-08-06).
                rr += " — **observation only: net R:R under the 2:1 minimum**"
            else:
                # Entry cap: the close price at which the NET ratio falls
                # back to exactly 2:1 — solve |target - E| =
                # (2 + friction) |E - inv| for E. A triggering close past
                # it voids the published minimum (the shown R:R assumes
                # entry AT the trigger).
                k = 2.0 + friction
                cap = (float(lv.first_target.value)
                       + k * float(lv.invalidation.value)) / (1 + k)
                rr += (f"  \nEntry cap: a triggering candle close past "
                       f"{cap:,.0f} breaks the 2:1 minimum.")
        rr += "  \n"
    # The branch's own guardrail line repeated the candle rule under every
    # branch; it renders only when it says something the Rule line doesn't.
    tail = lv.guardrail.strip()
    generic = ("candle close" in tail.lower() and "wick" in tail.lower()
               and len(tail) < 80)
    return f"{head}  \n{chain}  \n{rr}" + ("" if generic else f"*{tail}*")


def _execution_block(read: Read, profile: str) -> list:
    """The plan compressed to the lines a trader checks first: the no-trade
    zone between the triggers, what each candle close activates, the time
    stop, and the exact candle being judged (venue + hour — without it two
    venues can give opposite verdicts on the same trigger)."""
    ups = [lv for lv in read.levels if lv.direction == "up"]
    dns = [lv for lv in read.levels if lv.direction == "down"]
    if not ups or not dns:
        return []
    up = float(ups[0].trigger.value)
    dn = float(dns[0].trigger.value)
    candle = "daily candle close" if profile == "swing" else "4-hour candle close"
    trade = "swing trade" if profile == "swing" else "trade"
    # The candle spec used to be restated here, and again under every branch,
    # and again in the chart footer — five statements of one rule (guardrail
    # audit 2026-08-06). The Decision Box states it once, at the top, where
    # the decision is made; the chart repeats it because it travels alone.
    out = [
        f"Inside {_px(dn)}–{_px(up)} → no {trade}, stay flat.  \n"
        f"A {candle} above {_px(up)}: bullish plan. "
        f"A {candle} below {_px(dn)}: bearish plan.",
        "",
    ]
    # Management rule (ruleset swing-2.0, 2026-08-09): the plan states what
    # happens AFTER the fill — the missing half of the story per the
    # post-mortems. Deterministic, from the ruleset constants the resolver
    # applies; the card hashes the same rule.
    from openinterests.cards.ruleset import (
        RULESET, active_swing_ruleset, management_for,
    )
    version = active_swing_ruleset(read.meta.timestamp) if profile == "swing" \
        else RULESET.get("intraday")
    mgmt = management_for(version)
    if mgmt and "partial_frac" in mgmt:
        pct = int(mgmt["partial_frac"] * 100)
        out[0] += (f"  \nIf filled: take {pct}% off at "
                   f"+{mgmt['partial_r']:g}R, stop to break-even.")
    elif mgmt and mgmt.get("be_r") is not None:
        # swing-2.2 (BE-only, arbitrated 2026-08-10): the daily close ARMS
        # the plan; the 15m layer executes it. Same constants the resolver
        # applies — the card hashes the same rule.
        out[0] += (f"  \nExecution: entry on the first 15m candle close "
                   f"beyond the trigger; stop to break-even "
                   f"(+{mgmt['be_offset_r']:g}R) after a 15m candle close at "
                   f"+{mgmt['be_r']:g}R; without a 15m candle close at "
                   f"+{mgmt['scratch_min_r']:g}R within "
                   f"{mgmt['scratch_hours']}h, the trade exits.")
    return out


#: Sentinel marking the narrative/appendix boundary. The output lint
#: (scripts/brief_lint.py) scans everything BEFORE it (verdict + levels +
#: change_note + story + the bias-check <details> body) and excludes
#: everything from it onward — the whole "Under the hood" appendix: coverage,
#: the Frame line (IV/GEX/POC acronyms), and the raw data table.
FULL_DATA_SENTINEL = "<!-- FULL-DATA-TABLE -->"



def _regime_line(state) -> "str | None":
    """One deterministic positioning line for the Decision Box: spot vs the
    weekly value area — the auction fact the whole plan hangs on."""
    if not isinstance(state, dict):
        return None
    st = state.get("structure") or {}
    spot = st.get("spot_usd")
    vp = st.get("vp_week") or {}
    vah, val = vp.get("vah"), vp.get("val")
    if not spot or vah is None or val is None:
        return None
    pos = ("Below" if spot < val else ("Above" if spot > vah else "Inside"))
    return f"{pos} the weekly value area ({_px(val)}\u2013{_px(vah)})"


def _short_event(label: str) -> str:
    """"Aug 07 12:30 UTC Unemployment Claims (cons 203K, prior 197K)" ->
    "Claims 12:30 UTC". The box is 38 columns wide; the full label is in
    the appendix table."""
    label = label.split(" (")[0].strip()
    m = re.match(r"^\w{3} \d{1,2} (\d{1,2}:\d{2}) UTC\s+(.+)$", label)
    if not m:
        return label[:30]
    name = m.group(2).strip()
    for long, short in (("Unemployment Claims", "Claims"),
                        ("Non-Farm Employment Change", "Payrolls"),
                        ("Average Hourly Earnings", "Earnings"),
                        ("Deribit monthly options expiry", "Deribit expiry")):
        name = name.replace(long, short)
    return f"{name[:22]} {m.group(1)} UTC"


def _decision_box(read: Read, state, profile: str) -> list:
    """The plan as a 5-line card readable in 8 seconds (editorial v2,
    2026-08-05 — 'one story, one decision'; Decision Box shape from the
    panel convergence). Deterministic: composed from the structured atoms
    and the same net-of-friction math as the branch cards."""
    ups = [lv for lv in read.levels if lv.direction == "up"]
    dns = [lv for lv in read.levels if lv.direction == "down"]
    if not ups or not dns:
        return []
    friction = friction_for(read.meta.cadence)
    scale = float(ups[0].trigger.value)
    rows = []
    regime = _regime_line(state)
    if regime:
        # Two short rows rather than one 52-char row that wrapped on a phone.
        head, _, zone = regime.partition(" (")
        rows.append(f"Regime  {head}")
        if zone:
            rows.append(f"        {zone.rstrip(')')}")
    up_t, dn_t = ups[0].trigger, dns[0].trigger
    rows.append(f"Action  Flat {_disp(float(dn_t.value), scale)}"
                f"\u2013{_disp(float(up_t.value), scale)}")
    # MOBILE WIDTH (reader screenshots 2026-08-06): every row must fit a
    # ~38-char phone <pre>. A branch reads as TWO short lines \u2014 the
    # condition, then its numbers \u2014 instead of one 70-char line that
    # wrapped twice and broke prices mid-number.
    for lv in (ups[0], dns[0]):
        arrow = "\u25b2" if lv.direction == "up" else "\u25bc"
        cmp_ = ">" if lv.direction == "up" else "<"
        side = "long" if lv.direction == "up" else "short"
        trig_d = _disp(float(lv.trigger.value), scale)
        if lv.first_target is None or lv.invalidation is None:
            rows.append(f"{arrow} candle close {cmp_} {trig_d}")
            rows.append(f"   {side} · plan below")
            continue
        trig = float(lv.trigger.value)
        risk = abs(float(lv.invalidation.value) - trig)
        ratio = (abs(float(lv.first_target.value) - trig) / risk) if risk else None
        if ratio is None:
            rows.append(f"{arrow} candle close {cmp_} {trig_d}")
            rows.append(f"   {side} · plan below")
            continue
        net = ratio - friction
        rows.append(f"{arrow} candle close {cmp_} {trig_d}")
        note = _emission_filter_note(state, lv, profile)
        if note:
            # swing-2.0 emission filter: the box says the branch is not on
            # offer and why, DERIVED from the same reason string the branch
            # line prints (a hardcoded copy here would be a twin). " regime"
            # is dropped to hold the 38-col budget.
            rows.append(f"   {side} \u00b7 observation only")
            rows.append(f"   filtered: {note.removesuffix(' regime')}")
        elif net < 2.0:
            rows.append(f"   {side} \u00b7 observation only")
            rows.append(f"   net ({net:.1f}) under the 2:1 minimum")
        else:
            # Plain words, not TP/SL: the box is linted (no out-of-lexicon
            # acronyms) and plain-first is the reader rule (2026-08-06).
            rows.append(f"   {side} \u00b7 target "
                        f"{_disp(float(lv.first_target.value), scale)} \u00b7 stop "
                        f"{_disp(float(lv.invalidation.value), scale)}")
            # The A/B/C grade is a TRADING-layer rating (it feeds card
            # confidence and hypothesis H-G) — it left the brief with the
            # product split (2026-08-06). The net-of-friction ratio and the
            # observation-only flag STAY: those are brief-layer honesty,
            # they stop a dressed-up ratio from being published.
            rows.append(f"   net ({net:.1f})")
    # The NEXT catalyst, chosen by the machine. Three rounds running the
    # prose named tomorrow's payrolls while the day's own print was nine
    # hours away (panel 2026-08-05→07) — the events string is chronological
    # but a model picks from it freely. A renderer cannot pick wrong.
    nxt = ((state or {}).get("macro") or {}).get("next_event")
    if nxt:
        rows.append(f"Next    {_short_event(str(nxt))}")
    candle = ("Daily candle close, 00:00 UTC"
              if profile == "swing" else "4-hour candle close, UTC")
    rows.append(f"Rule    {candle}")
    rows.append("        Binance spot \u2014 wicks ignored")
    return ["```", *rows, "```", ""]


def render_long_form(read: Read, state: dict | None = None,
                     track_record: "str | None" = None) -> str:
    m, v = read.meta, read.validity
    profile = "swing" if "swing" in (m.cadence or "") else "tactical"
    ladder = render_key_levels(state, read, profile)
    # The ladder already shows spot prominently; repeating the LLM's spot
    # display in the validity note would just re-bury it in italics. Keep the
    # spot display only as the no-state fallback.
    validity = (f"*{v.horizon}*" if ladder
                else f"*{v.horizon} {v.spot_display}*")
    # Mockup order (reader's target look): title → Bias line → validity →
    # Spot → Key levels → verdict (the "so what" after the map) → Trade plan.
    # The top block stays flush — no blank lines — so it fits one phone screen.
    if profile == "swing":
        title = "Swing Brief"
    elif "intraday" in (m.cadence or ""):
        # "Day Trade" is the reader-facing name (Vincent 2026-08-02:
        # "tactical ne veut rien dire pour un trader"); the -tactical
        # artifact suffix stays as the internal identifier.
        title = "Day Trade Brief"
    else:
        title = "Edge Brief"
    # The swing/session bias already carries its own label.
    bias_line = (read.bias if read.bias.lower().startswith(
        ("bias:", "swing bias:", "session bias:"))
                 else f"Bias: {read.bias}")
    # One chat carries every asset's briefs (multi-asset 2026-07-31): the
    # title names the asset (one chat can carry several assets' briefs).
    out = [f"# {title} · {m.asset} · {m.datetime_display}",
           f"## {bias_line}",
           validity,
           ""]
    # The scorecard opens the brief (panel levier n°1, 2026-08-01): the
    # public track record is the reason to open it every morning. Rendered
    # from the cards journal in code, never by the LLM; brief_lint exempts
    # the line (its numbers are journal outcomes, not state facts).
    if track_record:
        out += [f"*{track_record.strip()}*", ""]
    # Editorial v2 ("one story, one decision", Vincent 2026-08-02, shipped
    # 2026-08-05): Decision Box up top (8-second read), then the narrative
    # verdict, then the Action close. Ladder, branch cards, flow and bias
    # check move to a collapsed appendix — moved, not deleted: still linted,
    # one tap away (Telegram renders it as an expandable quote).
    # Tension opener (CDO decision 2026-08-06): the day's conflict in one
    # state-backed sentence, above the Decision Box — the reason to read
    # the next line. Optional: reads without a hook render unchanged.
    # TEN-SECOND BASE (Vincent 2026-08-07, from the reader-value ritual:
    # "j'ai décroché dès qu'il y avait trop de contenu à lire… le message
    # de base doit permettre de lire le marché en 10s"). What stays above
    # the fold is the STORY and the DECISION — the day's tension, the two
    # candle closes that matter, what to do until one prints. Everything
    # that explains WHY moves one tap down, with an explicit invitation.
    if read.hook is not None and read.hook.prose.strip():
        out += [f"**{read.hook.prose.strip()}**", ""]
    out += _decision_box(read, state, profile)
    bottom = _bottom_line(read, profile)
    if bottom:
        out.append(bottom)
        out.append("")
    # The story's trap block leads the appendix: the failure path is the
    # first thing worth reading once the reader chooses to read on.
    trap = next((b for b in read.story
                 if b.prose.lower().lstrip().startswith("the trap")), None)
    out.append('<details class="appendix">')
    out.append("<summary>Why — the read, the levels, the flow</summary>")
    out.append("")
    out.append(read.verdict.prose.replace("\n", "  \n"))
    out.append("")
    if trap is not None:
        out.append(trap.prose.strip())
        out.append("")
    out += ladder if ladder else []
    out.append("### Trade plan")
    out += _execution_block(read, profile)
    friction = friction_for(read.meta.cadence)
    spot = ((state.get("structure") or {}).get("spot_usd")
            if isinstance(state, dict) else None)
    for lv in read.levels:
        out.append(_level_line(lv, friction, spot,
                               filter_note=_emission_filter_note(state, lv,
                                                                 profile)))
        out.append("")
    out.append("### Flow & structure")
    for block in read.story:
        if block is trap:
            continue  # already shown above the appendix
        out.append(block.prose)
        out.append("")
    # Bias check: flattened inside the appendix (nested <details> would
    # break the single-block Telegram blockquote conversion).
    if read.bias_check:
        out.append("**Bias check**")
        out.append("")
        for block in read.bias_check:
            out.append(block.prose)
            out.append("")
    out.append("</details>")
    out.append("")
    # Sentinel = the narrative/appendix boundary. Everything from here down is
    # the collapsed "Under the hood" appendix, excluded from the output lint's
    # number-reconciliation and acronym scan. Always emitted (the lint boundary)
    # even when state is None — no false table claim, boundary preserved.
    out.append(FULL_DATA_SENTINEL)
    out.append("")
    out.append("<details>")
    out.append("<summary>Under the hood — full data</summary>")
    out.append("")
    # change_note lives here now: in the narrative it only restated the bias
    # (reader feedback); it stays recorded for the judge and the metrics.
    if m.change_note.strip():
        out.append(f"**What changed.** {m.change_note}")
        out.append("")
    if state is not None:
        out.append(render_coverage(state))
        out.append("")
    # The "Fixed visuals: …" line was pipeline meta-noise in a reader
    # product (panel catch 2026-08-05) — the visuals record stays in the
    # read JSON for the judge/metrics, it just no longer renders.
    # Frame reasoning is optional (lite leaves dominant_block empty) — guard it
    # so lite never prints "**Frame.**  Promotes otherwise: " with empty fields.
    if m.dominant_block.strip():
        out.append(
            f"**Frame.** {m.dominant_block} Promotes otherwise: {m.promotion_check}"
        )
        out.append("")
    if state is not None:
        out.append(render_full_data(state))
    out.append("</details>")
    out.append("")
    out.append(
        f"Lexicon v{m.lexicon_version} · state: `{m.state_path}` · {m.frame_note}. "
        f"*Descriptive, not investment advice.*"
    )
    return "\n".join(out).rstrip() + "\n"
