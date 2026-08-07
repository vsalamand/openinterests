#!/usr/bin/env python3
"""Daily Telegram delivery pipeline (operate phase).

Runs unattended from the VPS cron before the UK session:
  1. Resolve open setup cards (product + silent shadow cohort).
  2. Generate the brief (reuse the `generate` path), retry once on gate fail.
  3. Send the narrative (+ plan chart) to Telegram.
  4. Judge (Sonnet) for the quality score, log a metrics line, save the .md.

Manual 1-5 ratings were removed 2026-08-03 (Vincent: overkill and subjective
once the automated loops existed — judge score, multi-AI panel, cards).
data/ratings.jsonl stays as a frozen archive; feedback now arrives directly
in the build conversation.

The core logic lives in `run(...)` with injectable seams so the smoke test can
drive it with a fake Anthropic client + fake Telegram poster and no
network. `main()` wires the real ones. Secrets are NEVER printed or logged.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests import levels_tracker
from openinterests import weekly_report
from openinterests.cards import emit as cards_emit
from openinterests.cards import resolver as cards_resolver
from openinterests.metrics import append_metrics
from openinterests.cost import CostTracker, cost as _cost
from openinterests.data.assemble import assemble_state
from openinterests.data.compute.context import last_friday_of_month
from openinterests.data.levels import build_derived
from openinterests.data.http import get_json as _default_getter, post_json as _default_poster
from openinterests.copywriter import build_prompts_for, generate_read
from openinterests.judge import judge_read, verdict_passed
from openinterests.read import load_read, read_from_dict
from openinterests.renderers.long_form import render_long_form
from openinterests.notify import telegram
from openinterests.notify.format import brief_to_telegram

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
BRIEFS = REPO / "briefs"
METRICS_PATH = DATA / "metrics.jsonl"
OUTCOMES_PATH = DATA / "levels_outcomes.jsonl"
CARDS_PATH = DATA / "cards.jsonl"
HISTORY_PATH = DATA / "market_history.jsonl"
SHADOW_PATH = DATA / "shadow_cards.jsonl"
EXEMPLAR_READ = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"
SWING_EXEMPLAR_READ = REPO / "exemplars" / "BTC-swing-2026-07-16-1228Z.read.json"

GEN_MODEL = "claude-opus-4-8"
JUDGE_MODEL = "claude-sonnet-5"  # cost trim: scoring doesn't need Opus
GEN_EFFORT = "low"
#: The reader is a swing trader (product decision, 2026-07-28): full Swing
#: Brief on these UTC weekdays, deterministic $0 "bias still valid" check-in
#: on the others — unless the standing swing triggers broke on a daily candle
#: close, in which case a fresh full brief is generated immediately.
SWING_DAYS = (0, 3)  # Monday, Thursday
#: Assets covered by the daily run (ETH cohort added 2026-07-30: same
#: pipeline, doubled sample for the selection-layer verdict, generalization
#: test for free). Override with OI_ASSETS="BTC" etc.
DEFAULT_ASSETS = "BTC,ETH"


def _iso(now_ts: int) -> str:
    return datetime.fromtimestamp(now_ts, timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def _blocks_present(state: dict) -> list:
    return [k for k in state if not k.startswith("_") and k != "ts"]




def _next_swing_day_name(weekday: int) -> str:
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    for off in range(1, 8):
        if (weekday + off) % 7 in SWING_DAYS:
            return names[(weekday + off) % 7]
    return "Monday"


#: Trailing relative-time clause in a bias sentence ("..., into tomorrow's
#: FOMC decision"). Correct on brief day, stale on later check-in days.
_DATED_CLAUSE = re.compile(
    r",\s*(?:into|ahead of|before|after)\s+"
    r"(?:today|tomorrow|tonight|this week)[’']s?\b[^,.]*", re.IGNORECASE)

def _daily_range(candles: list, days: int = 10) -> "float | None":
    """Median daily high-low, from 4h bars — "how far can tonight go".

    A fixed percentage cannot answer "is this trigger within reach": 1.5%
    is a quiet week on BTC and two sessions on ETH, and a swing no-trade
    zone is often narrower than that end to end. The typical daily range
    is the honest yardstick and it costs one pass over the series we
    already carry.
    """
    if len(candles) < 6:
        return None
    buckets = [candles[i:i + 6] for i in range(len(candles) - 6, -1, -6)][:days]
    rng = sorted(max(c["h"] for c in b) - min(c["l"] for c in b)
                 for b in buckets if len(b) == 6)
    return rng[len(rng) // 2] if rng else None


def _brief_track_record(cards_path, card_tf, asset, env) -> "str | None":
    """The cards scorecard rides the BRIEF only while there is no trading-
    agent bot: cards are the other product, judged on a different rule
    (touch vs candle close). With the agent bot live, the brief keeps its
    OWN scorecard — the `Previous call` line — and nothing else."""
    if env.get("OI_TG_TOKEN_AGENT"):
        return None
    return _cards_note(cards_path, timeframe=card_tf, asset=asset).strip() or None


def _agent_creds(env: dict, asset: str) -> tuple:
    """(token, chat_id) for the TRADING-AGENT bot — the second product.

    Two layers, two products (Vincent, 2026-08-06): the BRIEF bot carries
    the brief and its own scorecard (`Previous call`, judged on the candle
    close); the AGENT bot carries everything about cards — live positions,
    fills, post-mortems, the cards track record (judged on the touch).
    Mixing them put "Action: flat" next to "LONG — filled" in one screen.
    Absent token -> the asset's brief bot, exactly as before."""
    token = env.get("OI_TG_TOKEN_AGENT")
    if not token:
        return _asset_creds(env, asset)
    # A private chat_id is the USER's id: the same across every bot they
    # talk to, so the default chat works unless overridden.
    return token, (env.get("OI_TG_CHAT_AGENT") or env["TELEGRAM_CHAT_ID"])


def _asset_creds(env: dict, asset: str) -> tuple:
    """(token, chat_id) for one asset's Telegram bot. Per-asset bots (reader
    UX 2026-08-01: several assets in one chat is too much) come from
    OI_TG_TOKEN_<ASSET> / OI_TG_CHAT_<ASSET>; absent -> the default bot,
    fully backward-compatible."""
    return (env.get(f"OI_TG_TOKEN_{asset}") or env["TELEGRAM_BOT_TOKEN"],
            env.get(f"OI_TG_CHAT_{asset}") or env["TELEGRAM_CHAT_ID"])


def _swing_checkin(briefs_dir, date: str, state: dict, now_ts: int,
                   asset: str = "BTC") -> "str | None":
    """$0 check-in for non-swing days: short status while the swing bias holds.

    Returns the Telegram text when the latest prior brief is a swing brief and
    no daily candle CLOSE broke its triggers; None otherwise (no swing brief
    yet, or a close broke a trigger -> the caller generates a fresh full
    brief). When spot trades beyond a trigger intraday without a close, the
    check-in must say so — claiming "still valid" with price past the level
    reads as ignoring the market (reader feedback, 2026-07-29).
    """
    prior = levels_tracker.latest_prior_read(briefs_dir, date, asset=asset,
                                             include_today=True)
    if prior is None or "swing" not in ((prior.get("meta") or {}).get("cadence") or ""):
        return None
    trig = levels_tracker.triggers_of(prior)
    if not trig:
        return None
    candles = ((state.get("series") or {}).get("candles_4h")) or []
    rec = levels_tracker.evaluate(prior, candles, now_ts, rule="daily")
    if rec is not None and rec.get("outcome") != "range":
        print(f"swing check-in: trigger broke ({rec['outcome']}) -> fresh full brief")
        return None
    spot = ((state.get("structure") or {}).get("spot_usd"))
    dt = datetime.fromtimestamp(now_ts, timezone.utc)
    bias = _DATED_CLAUSE.sub("", prior.get("bias") or "bias unchanged")
    # The renderer's own heading prefix must not double when quoted back
    # ("Bias: Swing bias: ..." — reader panel 2026-07-31).
    bias = re.sub(r"^\s*(?:swing\s+)?bias\s*:\s*", "", bias, flags=re.IGNORECASE)
    up, dn = trig.get("up"), trig.get("down")
    have_spot = isinstance(spot, (int, float))

    breach = None  # (side, breached level) when spot is past a trigger intraday
    if have_spot:
        if up is not None and spot > up:
            breach = ("above", up)
        elif dn is not None and spot < dn:
            breach = ("below", dn)

    tilt = _bias_side(bias)
    # What each daily close means depends on the standing bias: closing WITH
    # the bias is continuation, closing AGAINST it flips the bias.
    up_means = {"bearish": "bias flips neutral/bullish",
                "bullish": "bullish continuation"}.get(tilt, "bullish branch activates")
    dn_means = {"bullish": "bias flips neutral/bearish",
                "bearish": "bearish continuation"}.get(tilt, "bearish branch activates")

    # The ACTION opens the message (panel 2026-08-07, all three voices: "la
    # posture est en fin de message — en 5 secondes l'œil manque l'essentiel",
    # and the reader's own goal, read the market in ten seconds). Everything
    # after it exists to justify it, in that order.
    # ETH trades a half-point grid: printing 1,882 for a 1,882.5 trigger
    # is the "incohérence 1,882 vs 1,882.5" the panel filed three rounds
    # running — and a reader who compares the two messages is right to
    # distrust both. One formatter, at the asset's own scale.
    px = (lambda v: _fmt_px(v, up or dn or 0))
    zone = " and ".join(px(v) for v in (dn, up) if v is not None)
    if breach:
        side, level = breach
        who = "sellers" if side == "above" else "buyers"
        gap = 100 * abs(spot - level) / level
        action = (f"Watch tonight's close — spot is already {side} "
                  f"{px(level)}.")
        status = ["<b>Status:</b> Bias under pressure",
                  f"Spot {px(spot)} (+{gap:.1f}% {side} {px(level)}, intraday)"]
        reading = ["Bias still technically valid (no daily close yet),",
                   f"but price is already {side} the key level — {who} no "
                   "longer in control intraday."]
    else:
        # "Nothing to do today" is right on a quiet tape and wrong when a
        # trigger is one candle away — "trop catégorique quand le niveau
        # est à 1,1%" (preview review 2026-08-07). The reader's decision
        # is unchanged (still flat), but the POSTURE is not: one is a day
        # to ignore, the other a day to be there at the close. The
        # yardstick is the typical daily range, not a fixed percentage:
        # within one day's range means tonight can reach it.
        # WHICH trigger, not just "a trigger" (round-3 review: the reader
        # had to scroll to learn it was the bearish one, and the direction
        # changes everything — a bias flip is not a continuation).
        edges = [(abs(v - spot), w)
                 for v, w in ((dn, "bearish"), (up, "bullish"))
                 if v is not None and have_spot]
        gap, way = min(edges) if edges else (None, "")
        # HALF the daily range: `gap` is one-directional (spot to the
        # nearer edge) while the range spans both. Comparing them straight
        # would fire on almost every swing plan — a no-trade zone is often
        # narrower end-to-end than a day's range — and a posture line that
        # hedges every day says nothing.
        reach = _daily_range(candles)
        if gap is not None and reach and gap <= reach / 2:
            action = (f"Nothing to do yet — the {way} trigger is "
                      f"{100 * gap / spot:.1f}% away, inside one day's "
                      "range; tonight's close decides.")
        else:
            action = ("Nothing to do today — flat"
                      + (f" between {zone}." if zone else "."))
        # Name the bias, don't just certify it: "Bias intact" says the
        # plan holds without saying what holds (round-3 review).
        status = [f"<b>Status:</b> {tilt.capitalize()} bias intact"
                  if tilt in ("bullish", "bearish") else
                  "<b>Status:</b> Bias intact"]
        if have_spot:
            status.append(f"Spot {px(spot)} (inside the triggers)")
        # The zone is already in the ACTION line, and the Triggers block
        # states both edges with their distance. The bias line quoting them
        # a third time was the top redundancy finding (panel 2026-08-07).
        reading = [f"Bias: {_without_levels(bias, (dn, up))}"]

    def _away(level: float) -> str:
        if not have_spot:
            return ""
        return f" ({100 * (level - spot) / spot:+.1f}% away)"

    # HTML-escaped comparators: the message ships with parse_mode=HTML and a
    # raw "<" made Telegram 400 on EVERY check-in (silently retried as plain
    # text — two API calls a day per asset, audit 2026-08-03).
    # NEAREST FIRST (panel 2026-08-07, three voices): the bearish trigger
    # sat 1.1% away and printed BELOW a bullish one 2.7% away. Whichever
    # can happen first is the one the eye must meet first.
    rows = []
    if up is not None:
        note = "" if breach and breach[0] == "above" else _away(up)
        rows.append((abs(up - spot) if have_spot else 0,
                     f"↑ Daily close &gt; {px(up)}{note} → {up_means}"))
    if dn is not None:
        note = "" if breach and breach[0] == "below" else _away(dn)
        rows.append((abs(dn - spot) if have_spot else 1,
                     f"↓ Daily close &lt; {px(dn)}{note} → {dn_means}"))
    triggers = ["<b>Triggers</b>"] + [r for _, r in sorted(rows)]
    if breach:
        side, level = breach
        back = "below" if side == "above" else "above"
        triggers.append(f"Close back {back} {px(level)} today = pressure "
                        "relieved, bias restored.")

    today = _today_focus(state, dt)
    # Friday: the reader must know the weekend is covered, not guess (panel
    # 2026-07-31) — the cron runs daily, so a close through a trigger tonight
    # or over the weekend produces a full brief the next morning. Trimmed to
    # one clause: the three vendors called the old two-line version noise on
    # a message whose whole value is costing nothing to read.
    # One tail line, always the same shape. The weekend variant said
    # nothing "next full brief: Monday" did not already say (preview
    # review 2026-08-07: "mention de planning weekend inutile").
    # It also NAMES THE SOURCE: a check-in speaks for a plan it never
    # identified, so the reader had to remember which brief was standing
    # ("aucune référence au brief d'origine", preview review 2026-08-07).
    src = levels_tracker.latest_prior_date(briefs_dir, date, asset=asset,
                                           include_today=True)
    from_ = ""
    if src == date:
        # The event-driven path publishes a full brief just after the
        # 00:00 close, and the 06:30 check speaks for THAT one. Naming its
        # date here would print today's date inside a message already
        # headed with it — a self-reference in the line added to remove
        # ambiguity.
        from_ = "Plan from this morning's brief · "
    elif src:
        try:
            day = datetime.strptime(src, "%Y-%m-%d").strftime("%b %d")
            from_ = f"Plan from the {day} brief · "
        except ValueError:
            from_ = ""
    tail = f"{from_}Next full brief: {_next_swing_day_name(dt.weekday())}."
    # The flow deltas are GONE (panel 2026-08-07, unanimous): raw funding /
    # L-S / OI moves, uninterpreted, made the check-in read like a small
    # brief and asked the reader to do the analysis — the one thing a
    # continuity message must never do. They stay in the full brief, where
    # the read explains them.
    # The BIAS line is gone on a quiet day (preview review 2026-08-07, two
    # voices): it re-explains the reasoning, which is the BRIEF's job. A
    # continuity message says the status, the distances, and what to do.
    # It STAYS under pressure: "technically valid, but price is already
    # through the level" is not a restatement, it is the whole situation.
    # Typography, not just order (Vincent 2026-08-07: "tout le texte est dans
    # le même style, rien ne ressort"). Three weights, one job each: the
    # title names the product, the ACTION is the only bold sentence in the
    # body, section labels are bold one-word anchors for the eye. Everything
    # else stays plain — emphasis that is everywhere is emphasis nowhere.
    parts = [f"<b>Swing Check · {asset} · {dt.strftime('%b %d %H:%M')} UTC</b>",
             "", f"<b>{action}</b>", "",
             *status, "", *(reading + [""] if breach else []), *triggers, "",
             *today, tail]
    return "\n".join(parts)


def _without_levels(bias: str, levels) -> str:
    """Drop a trailing clause that only restates the trigger prices.

    "balance between the weekly value-area low at 63,300 and the
    value-area high at 64,900" -> "balance inside the weekly value area".
    The numbers are in the action line and in the Triggers block; a third
    printing is what made a six-line message feel long.
    """
    txt = bias
    for lv in levels:
        if lv is None:
            continue
        # Strip the price in EVERY form the prose may print it — including
        # its decimals. Matching only the integer form left the fraction
        # behind: "the weekly value-area high at 1,882.5" became "…high.5",
        # corrupted text shipped to the reader and caught by the first
        # preview review, an hour after it merged (2026-08-07).
        for form in (f"{lv:,.10g}", f"{lv:,.1f}", f"{lv:,.0f}"):
            txt = re.sub(rf"\s*(?:at\s*)?{re.escape(form)}(?![\d.])", "", txt)
    txt = re.sub(r"\s+(and|between|from|to)\s*(?=$|[,.])", "", txt)
    txt = re.sub(r"\s{2,}", " ", txt).strip(" ,;")
    # Only strip when the sentence SURVIVES it. "sellers hold the edge
    # below 65,450" minus its number is "sellers hold the edge below" — a
    # dangling preposition says less than the redundancy it removed.
    if len(txt.split()) < 4 or re.search(
            r"\b(below|above|at|near|under|over|between|around|toward|"
            r"through|into|from|to|of)$", txt):
        return bias
    return txt


def _bias_side(bias: str) -> "str | None":
    """'bearish' | 'bullish' from the bias wording — earliest cue wins."""
    b = bias.lower()
    hits = [(b.find(w), s) for w, s in
            (("seller", "bearish"), ("bear", "bearish"), ("downside", "bearish"),
             ("buyer", "bullish"), ("bull", "bullish"), ("upside", "bullish"))
            if b.find(w) >= 0]
    return min(hits)[1] if hits else None


def _still_ahead(segment: str, dt: datetime) -> bool:
    """An event that has already printed is not today's risk.

    The preview review caught a check-in announcing a 12:30 release as the
    day's main risk — at 14:11 (2026-08-07). Whatever the send time, an
    event in the past is noise at best and misleading at worst.
    """
    m = re.search(r"(\d{1,2}):(\d{2})\s*UTC", segment)
    if not m:
        return True                      # no time to compare: keep it
    return (int(m.group(1)), int(m.group(2))) > (dt.hour, dt.minute)


def _today_focus(state: dict, dt: datetime) -> list:
    """Today's event risk from the macro calendar, then the close rule.

    macro.events is free text like "Jul 29 18:00 UTC FOMC decision (cons ...);
    Jul 31 08:00 UTC weekly expiry" — segments split on ';', matched on
    today's date prefix, trimmed at the first parenthetical.
    """
    events = str(((state.get("macro") or {}).get("events")) or "")
    prefixes = (dt.strftime("%b %d"), f"{dt.strftime('%b')} {dt.day}")
    out = []
    for seg in events.split(";"):
        seg = seg.strip()
        for p in prefixes:
            if seg.startswith(p):
                ev = seg[len(p):].strip().split(" (")[0].strip()
                m = re.match(r"^(\d{1,2}:\d{2} UTC)\s+(.+)$", ev)
                if m:  # "18:00 UTC FOMC decision" -> "FOMC decision 18:00 UTC"
                    ev = f"{m.group(2)} {m.group(1)}"
                if ev and not out and "Deribit" not in ev \
                        and _still_ahead(seg, dt):
                    # Naming an event without its consequence was flagged
                    # from both directions on the same round (2026-08-07):
                    # one voice called the line superfluous in a continuity
                    # message, the other said the risk was named but never
                    # framed. Both are the same gap — the reader is left to
                    # infer whether an intraday spike counts. It does not,
                    # and saying so costs five words.
                    out.append(f"Today: {ev} is the main event risk — "
                               "only the close counts, a spike is not a "
                               "signal.")
                break
    # Monthly options expiry is date-computable — never depends on the feed
    # (panel 2026-07-31: the check missed expiry day; the flip it quotes can
    # be stale by settlement).
    if dt.date() == last_friday_of_month(dt).date():
        out.append("Deribit monthly expiry 08:00 UTC — the gamma flip can "
                   "shift after settlement.")
    return out


def _rel_time(expiry: str, now_ts: int) -> str:
    """'10h left' / '4d left' — a human tracks a countdown, not an absolute
    UTC timestamp (reader 2026-08-06)."""
    try:
        exp = datetime.strptime(expiry[:19], "%Y-%m-%dT%H:%M:%S").replace(
            tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return ""
    hours = (exp.timestamp() - now_ts) / 3600
    if hours <= 0:
        return "expiring"
    return f"{hours / 24:.0f}d left" if hours >= 48 else f"{hours:.0f}h left"


def _live_card_lines(states: dict, spot: "float | None",
                     asset: "str | None", now_ts: int = 0) -> list:
    """The trading agent's book, ordered by what matters (reader review
    2026-08-06: "l'UX lecteur n'est pas bonne").

    Open POSITIONS first — the only lines carrying live exposure — then the
    waiting cards, nearest entry first, because that is the next thing to
    happen. Two short lines per card instead of one that wrapped three
    times, relative countdowns instead of UTC stamps.
    """
    live = [s for s in states.values() if s["status"] in ("open", "filled")
            and (asset is None or (s.get("card") or {}).get("asset") == asset)]

    def _dist(s):
        c = s.get("card") or {}
        entry = (c.get("entry_zone") or {}).get("min")
        return abs(entry - spot) / spot if (entry and spot) else 9e9

    filled = [s for s in live if s["status"] == "filled"]
    waiting = sorted([s for s in live if s["status"] != "filled"], key=_dist)
    out = []
    for group, title in ((filled, "IN POSITION"), (waiting[:4], "WAITING")):
        if not group:
            continue
        out.append(f"<b>{title}</b>")
        for s in group:
            c = s.get("card") or {}
            entry = (c.get("entry_zone") or {}).get("min")
            target = (c.get("targets") or [None])[0]
            inv = c.get("invalidation")
            if entry is None or target is None or inv is None:
                continue

            def d(v):
                return f"{v:,.0f}" if entry >= 5000 else f"{v:,.10g}"

            arrow = "\u25b2" if c.get("direction") == "long" else "\u25bc"
            side = (c.get("direction") or "?").upper()
            tf = {"swing": "swing", "intraday": "day"}.get(c.get("timeframe"), "?")
            head = f"{arrow} {side} {d(entry)} \u00b7 {tf}"
            if s["status"] != "filled" and spot:
                head += f"   {(entry - spot) / spot * 100:+.1f}% to entry"
            left = _rel_time(c.get("horizon_expiry") or "", now_ts)
            out.append(head)
            out.append(f"   target {d(target)} \u00b7 stop {d(inv)}"
                       + (f" \u00b7 {left}" if left else ""))
        out.append("")
    return out


def _fmt_px(v: float, scale: float) -> str:
    """Price at the asset's own precision — BTC in whole dollars, ETH to the
    half point the grid actually uses."""
    return f"{v:,.0f}" if scale >= 5000 else f"{v:,.10g}"


def _unrealised(card: dict, entry: float, spot: float) -> "tuple | None":
    """(percent move, R) on an open position — the number the reader opens
    the message for. Unanimous panel finding 2026-08-07, all three vendors
    ranking it critical: "piloter à aveugle rend le suivi inutile"."""
    inv = card.get("invalidation")
    if not entry or not spot or inv is None or inv == entry:
        return None
    sign = 1.0 if card.get("direction") == "long" else -1.0
    risk = abs(entry - inv)
    return (sign * (spot - entry) / entry * 100.0,
            sign * (spot - entry) / risk if risk else 0.0)


def _persist_first(path: Path, text: str) -> None:
    """Keep the FIRST artefact of the day as the record of the day.

    A manual re-run must not overwrite it (2026-08-07): I fired several $0
    re-runs while shipping, each stamped with its own time, and the panel
    scored the check-in DOWN three times for "sent at 12:29 instead of
    06:30, event risk announced one minute before the print". The product
    went out at 06:30; the reviewers were reading my test runs. A resend is
    a delivery, not a new edition.
    """
    try:
        if not path.exists():
            path.write_text(text, encoding="utf-8")
    except OSError as e:  # noqa: BLE001 — persistence never blocks delivery
        print(f"artefact not saved ({type(e).__name__})")


def _as_read(text: str) -> str:
    """A Telegram artefact as the READER sees it, for review and archive.

    The wire format escapes comparators (a raw "<" made Telegram 400 on
    every check-in) and marks up bold. A reviewer handed that source reports
    "&gt; is broken on mobile" — which is what happened on the check-in's
    first review. Unescape and strip the tags; never touch what is sent.
    """
    import html
    return html.unescape(re.sub(r"</?(?:b|i|u|s|code|pre|blockquote"
                                r"(?: expandable)?)>", "", text))


def _ts_epoch(ts: str) -> "float | None":
    """Journal timestamps come in two shapes ("...T12:28Z" from emission,
    "...T12:28:00Z" from the resolver). Parse both, refuse to guess."""
    for fmt, width in (("%Y-%m-%dT%H:%M:%S", 19), ("%Y-%m-%dT%H:%M", 16)):
        try:
            return datetime.strptime(ts[:width], fmt).replace(
                tzinfo=timezone.utc).timestamp()
        except (ValueError, TypeError):
            continue
    return None


#: Above this, a ratio is not a good setup, it is a target nobody believes —
#: the reader read 15.8 as a bug, and they were right to (2026-08-07).
_RR_IMPLAUSIBLE = 8.0


def _relation(card: dict, entry: float, held: list) -> str:
    """How a waiting order relates to what is already ON — the two things a
    book must never leave the reader to work out (panel 2026-08-07).

    CONFLICT: the order fills inside an open position's entry→stop span, so
    triggering it means being long and short the same move — Grok's "SHORT
    BTC 63,300 quasi au stop du LONG 64,000".
    ADD-ON: the order sits at an open position's TARGET, so it is the same
    trade continued, not a second one — Gemini's "le WAITING ETH LONG 1,955
    correspond exactement au Target du LONG actif".
    """
    asset = card.get("asset")
    for h in held:
        c = (h.get("card") or {})
        if c.get("asset") != asset:
            continue
        e = (c.get("entry_zone") or {}).get("min")
        inv, tgt = c.get("invalidation"), (c.get("targets") or [None])[0]
        if e is None:
            continue
        if inv is not None and min(e, inv) <= entry <= max(e, inv) \
                and c.get("direction") != card.get("direction"):
            return "⚠ conflict"
        if tgt is not None and abs(entry - tgt) / max(abs(tgt), 1e-9) < 0.001:
            return "↳ add-on"
    return ""


def _agent_book(cards_path, spots: dict, now_ts: int) -> str:
    """The trading agent's whole book, one message, both assets.

    Rewritten 2026-08-07 on the three-vendor review of the message sent the
    day before (2,5 / 2 / 2,5 out of 5). Their unanimous findings, in order:
    live price and unrealised R on open positions; ONE waiting queue sorted
    by proximity across assets, because the next thing to happen does not
    care which asset it belongs to; a "what changed" line at the top, since
    nobody diffs two Telegram messages; the cumulative record demoted to a
    footer.
    """
    try:
        from openinterests.cards import journal as cards_journal
        states = cards_journal.cards_state(
            cards_journal.load_events(cards_path))
    except Exception:  # noqa: BLE001 — the book never blocks delivery
        return ""

    # Only the assets this run priced: a position shown without its live
    # price and R is exactly the book the panel scored 2/5, and the 13:00
    # intraday run prices BTC alone. Never display what cannot be priced.
    states = {k: s for k, s in states.items()
              if (s.get("card") or {}).get("asset") in spots}

    def spot_of(s):
        return spots.get((s.get("card") or {}).get("asset"))

    out: list = []
    # 1. What changed — resolutions of the last 24h, at the top.
    day_ago = now_ts - 86400
    changed = []
    for s in states.values():
        when = _ts_epoch(s.get("resolved_ts") or "")
        if when is None or when < day_ago:
            continue
        c = s.get("card") or {}
        entry = (c.get("entry_zone") or {}).get("min")
        r = s.get("r")
        changed.append(
            f"{_EVENT_ICON.get(s['status'], '•')} {c.get('asset', '?')} "
            f"{(c.get('direction') or '?').upper()} "
            f"{_fmt_px(entry, entry) if entry else '?'} "
            f"{s['status'].replace('_', ' ')}"
            + (f" {r:+.2f}R" if r is not None else ""))
    for line in changed[:2]:
        out.append(line)
    if changed:
        out.append("")

    live = [s for s in states.values() if s["status"] in ("open", "filled")]
    filled = [s for s in live if s["status"] == "filled"]

    def dist(s):
        c = s.get("card") or {}
        entry = (c.get("entry_zone") or {}).get("min")
        sp = spot_of(s)
        return abs(entry - sp) / sp if (entry and sp) else 9e9

    waiting = sorted((s for s in live if s["status"] != "filled"), key=dist)

    for group, title in ((filled, "IN POSITION"), (waiting[:5], "WAITING")):
        if not group:
            continue
        out.append(f"<b>{title}</b>")
        for s in group:
            c = s.get("card") or {}
            entry = (c.get("entry_zone") or {}).get("min")
            target = (c.get("targets") or [None])[0]
            inv = c.get("invalidation")
            if entry is None or target is None or inv is None:
                continue
            sp = spot_of(s)
            arrow = "▲" if c.get("direction") == "long" else "▼"
            asset = c.get("asset", "?")
            head = (f"{arrow} {asset} {(c.get('direction') or '?').upper()} "
                    f"{_fmt_px(entry, entry)}")
            if s["status"] == "filled":
                ref = s.get("entry_ref") or entry
                pnl = _unrealised(c, ref, sp) if sp else None
                if sp:
                    head += f" → {_fmt_px(sp, entry)}"
                if pnl:
                    head += f" ({pnl[0]:+.1f}% · {pnl[1]:+.1f}R)"
            elif sp:
                head += f" · {(entry - sp) / sp * 100:+.1f}%"
            rel = _relation(c, entry, filled)
            if rel:
                head += f"  {rel}"
            detail = (f"   target {_fmt_px(target, entry)} · "
                      f"stop {_fmt_px(inv, entry)}")
            # R:R is the agent's own gate: a card below the 2.0 minimum is
            # flagged where it is READ, never silently dressed. Emission
            # itself stays frozen until the round-1 verdict (filtering is a
            # pre-registered comparison arm, not a UX fix).
            # BOTH tails are suspect (Vincent 2026-08-07): a ratio of 15.8 is
            # a target too far to be credible, exactly as a ratio of 0.1 is a
            # target too close to pay for the risk. Flagging is display; the
            # 2.0 minimum is the standing rule, named once in the footer.
            risk = abs(entry - inv)
            rr = abs(target - entry) / risk if risk else None
            if rr is not None:
                detail += f" · R:R {rr:.1f}"
                if rr < 2 or rr > _RR_IMPLAUSIBLE:
                    detail += " ⚠"
            # The countdown only earns its width once it is short: "4d left"
            # on every line pushed the detail row past a phone column for no
            # decision (render audit 2026-08-07).
            exp = _ts_epoch(c.get("horizon_expiry") or "")
            if exp is not None and 0 < exp - now_ts <= 86400:
                detail += f" · {(exp - now_ts) / 3600:.0f}h left"
            out.append(head)
            out.append(detail)
        out.append("")

    if not filled and not waiting:
        return ""

    # 2. The cumulative record is a footer, not a headline (all three
    # vendors: "stats en bas", "record illisible"). The ⚠ threshold is
    # named there too — a reviewer read the flag as inconsistent because
    # nothing said what it meant (Gemini, 2026-08-07).
    foot = []
    if any("⚠" in ln for ln in out):
        foot.append(f"⚠ R:R outside 2–{_RR_IMPLAUSIBLE:.0f}")
    resolved = [s for s in states.values()
                if s.get("r") is not None and s["status"] != "no_fill"]
    if len(resolved) >= 3:
        rs = [s["r"] for s in resolved]
        wins = sum(1 for r in rs if r > 0)
        foot.append(f"Record: {wins}W/{len(rs) - wins}L, "
                    f"avg {sum(rs) / len(rs):+.2f}R")
    if foot:
        out.append("<i>" + " · ".join(foot) + "</i>")
    return "\n".join(out).rstrip()


def _is_billing_error(err) -> bool:
    """An exhausted balance is not a transient: no retry and no model swap
    fixes it, and the operator must be told what to DO (reader question
    2026-08-06: "que se passe-t-il quand je suis à court de crédit ?")."""
    s = f"{type(err).__name__}: {err}".lower()
    return any(w in s for w in ("credit", "billing", "quota", "insufficient",
                                "payment required", "402"))


def _cards_note(cards_path, timeframe: "str | None" = None,
                spot: "float | None" = None,
                asset: "str | None" = None,
                include_live: bool = False,
                include_record: bool = True,
                now_ts: int = 0) -> str:
    """Track record from the cards journal — what makes the brief credible
    over time (reader panel, 2026-07-30). Deterministic, $0, rides along the
    Telegram message like `Previous call`; never blocks the run.
    `timeframe` restricts the RECORD to one cohort — the day trade brief
    must not claim the swing cards' record, and vice versa; `asset` scopes
    it too (audit 2026-08-03: per-asset bots — the BTC bot's record must
    not include ETH outcomes). The live-card status lines cover BOTH
    cohorts of the asset (one bot per asset, both horizons — the reader
    follows all their open cards in one place)."""
    try:
        from openinterests.cards import journal as cards_journal
        all_states = cards_journal.cards_state(cards_journal.load_events(cards_path))
        states = all_states
        if timeframe:
            states = {k: s for k, s in all_states.items()
                      if (s.get("card") or {}).get("timeframe") == timeframe}
        if asset:
            states = {k: s for k, s in states.items()
                      if (s.get("card") or {}).get("asset") == asset}
        resolved = sorted((s for s in states.values() if s.get("resolved_ts")),
                          key=lambda s: s["resolved_ts"])
        live = sum(1 for s in states.values() if s["status"] in ("open", "filled"))
        note = ""
        # A full brief already opens on the scorecard (render_long_form's
        # track_record): repeating it in the trailing status block read as
        # duplication on mobile (reader screenshots 2026-08-06).
        if not include_record:
            resolved = []
            live = 0
        if resolved:
            parts = []
            for s in resolved[-3:]:
                r = s.get("r")
                parts.append(s["status"].replace("_", " ")
                             + (f" {r:+.2f}R" if r is not None else ""))
            note = "\nTrack record (last cards): " + " · ".join(parts) + "."
            if include_live:
                # The agent product shows the AGGREGATE plus the last
                # resolution; three "no fill" non-events in a row taught the
                # reader nothing (review 2026-08-06). The full history lives
                # in the weekly report.
                note = "\nRecord: " + parts[-1]
            # Aggregate the moment it means something (panel 2026-07-31:
            # a raw event list builds less trust than W/L + expectancy).
            rs = [s["r"] for s in resolved if s.get("r") is not None
                  and s["status"] != "no_fill"]
            if len(rs) >= 3:
                wins = sum(1 for r in rs if r > 0)
                note += (f" Overall {wins}W/{len(rs) - wins}L, "
                         f"avg {sum(rs) / len(rs):+.2f}R.")
            if live and not include_live:
                note += f" {live} live."
        elif live:
            note = ("\nCards: {n} live, none resolved yet — journal "
                    "hashed since Jul 28.").format(n=live)
        # Telegram only (include_live): the .md track-record line is
        # lint-exempt as ONE line — multi-line card statuses would put
        # journal prices in the linted narrative.
        if include_live:
            lines = _live_card_lines(all_states, spot, asset, now_ts=now_ts)
            if lines:
                # No explanatory aside in the header: on a dedicated bot the
                # ambiguity it defused no longer exists, and 90 characters of
                # parenthesis cost more than they bought (review 2026-08-06).
                note = "\n".join(lines).rstrip() + note
        return note
    except Exception:  # noqa: BLE001 — the note must never block delivery
        pass
    return ""


_EVENT_ICON = {"target_hit": "✅", "invalidated": "❌", "expired": "⌛",
               "no_fill": "⚪"}


def _excursion_line(status, mfe, mae) -> str:
    """One deterministic sentence on HOW the trade went — the cause→result
    link Grok's UX review found missing (2026-08-02). Excursions only, no
    invented narrative."""
    if mfe is None or mae is None:
        return ""
    if status == "invalidated":
        if mfe < 0.25:
            return (f"Never advanced (MFE {mfe:+.2f}R): the trigger broke "
                    "with no follow-through.")
        return (f"Advanced {mfe:+.2f}R before reversing all the way to "
                "the stop.")
    if status == "target_hit":
        if mae > -0.35:
            return (f"Clean run: shallow drawdown (MAE {mae:+.2f}R) on the "
                    "way to the target.")
        return (f"Survived a deep pullback (MAE {mae:+.2f}R) before "
                "reaching the target.")
    if status == "expired":
        return (f"No resolution either way (MFE {mfe:+.2f}R / MAE "
                f"{mae:+.2f}R) — the plan ran out of time.")
    return ""


def _after_exit_line(card, ev, poster, now_ts) -> str:
    """'What the market did next' — last close since the exit, from HL
    candles (VPS-side fetch; omitted silently anywhere it fails)."""
    try:
        from openinterests.cards.resolver import fetch_hl_candles, parse_iso
        exit_price = ev.get("exit_price")
        ts = ev.get("ts")
        if exit_price is None or not ts or poster is None:
            return ""
        start_ms = int(parse_iso(ts).timestamp() * 1000)
        if now_ts * 1000 - start_ms < 3600 * 1000:
            return ""  # too fresh to say anything
        candles = fetch_hl_candles(card.get("asset", "BTC"), "1h",
                                   start_ms, now_ts * 1000, poster=poster)
        if not candles:
            return ""
        last = float(candles[-1]["c"])
        pct = (last - exit_price) / exit_price * 100
        word = "up" if pct >= 0 else "down"
        return f"Since the exit: {word} {abs(pct):.1f}% to {last:,.10g}."
    except Exception:  # noqa: BLE001
        return ""


def _notify_card_events(events, cards_path, env, telegram_send,
                        poster=None, now_ts: int = 0) -> None:
    """A 3-line POST-MORTEM per card resolution, on the card's asset bot —
    outcome, how the trade actually travelled (MFE/MAE), and what the market
    did after the exit. Fills are silent (UX v2, 2026-08-02: in a learning
    phase only the outcome teaches; the Live cards block already tracks
    open positions). Deterministic, never blocks the run."""
    if not events:
        return
    try:
        from openinterests.cards import journal as cards_journal
        states = cards_journal.cards_state(cards_journal.load_events(cards_path))
        by_asset: dict = {}
        for ev in events:
            if ev.get("event") != "resolved":
                continue
            st = states.get(ev.get("card_id"))
            card = (st or {}).get("card") or {}
            if not card:
                continue
            asset = card.get("asset", "BTC")
            tf = {"swing": "swing", "intraday": "day"}.get(card.get("timeframe"), "?")
            side = "LONG" if card.get("direction") == "long" else "SHORT"
            entry = (card.get("entry_zone") or {}).get("min")
            head = f"{side} {entry:,.10g} [{tf}]" if entry is not None else side
            icon = _EVENT_ICON.get(ev.get("status"), "•")
            what = {"target_hit": "TP hit", "invalidated": "SL hit",
                    "expired": "expired", "no_fill": "expired, no fill"}.get(
                ev.get("status"), ev.get("status", ""))
            r = ev.get("r")
            lines = [f"{icon} Card {head} — {what}"
                     + (f" · {r:+.2f}R" if r is not None else "") + "."]
            exc = _excursion_line(ev.get("status"), ev.get("mfe_r"), ev.get("mae_r"))
            if exc:
                lines.append(exc)
            after = _after_exit_line(card, ev, poster, now_ts)
            if after:
                lines.append(after)
            by_asset.setdefault(asset, []).append("\n".join(lines))
        for asset, blocks in by_asset.items():
            token, chat = _agent_creds(env, asset)
            try:
                telegram_send(token, chat, "\n\n".join(blocks))
            except Exception as e:  # noqa: BLE001
                print(f"card notification send failed ({type(e).__name__})")
    except Exception as e:  # noqa: BLE001 — notifications never block the run
        print(f"card notifications failed ({type(e).__name__}); continuing")


def _live_entries(cards_path, asset: str, timeframe: str) -> list:
    """Entry lines for every OPEN card of the cohort — the agent chart draws
    the book, and a waiting card belongs to it (reader 2026-08-06)."""
    try:
        from openinterests.cards import journal as cards_journal
        states = cards_journal.cards_state(cards_journal.load_events(cards_path))
        out = []
        for s in states.values():
            c = s.get("card") or {}
            if (s.get("status") != "open" or c.get("asset") != asset
                    or c.get("timeframe") != timeframe):
                continue
            entry = (c.get("entry_zone") or {}).get("min")
            if entry is not None:
                out.append({"direction": c.get("direction"), "entry": entry,
                            "waiting": True})
        return out
    except Exception:  # noqa: BLE001 — the chart never blocks the message
        return []


def _filled_cards(cards_path, asset: str, timeframe: str) -> list:
    """Live FILLED cards of one asset+cohort, for the chart's IN lines."""
    try:
        from openinterests.cards import journal as cards_journal
        states = cards_journal.cards_state(cards_journal.load_events(cards_path))
        out = []
        for st in states.values():
            card = st.get("card") or {}
            if (st.get("status") == "filled" and card.get("asset") == asset
                    and card.get("timeframe") == timeframe):
                out.append({"direction": card.get("direction"),
                            "entry": (card.get("entry_zone") or {}).get("min"),
                            "ts": st.get("filled_ts")})
        return out
    except Exception:  # noqa: BLE001
        return []


def _send_plan_chart(state, read, token, chat_id, send_photo, out_path,
                     filled: "list | None" = None,
                     variant: str = "brief",
                     caption: "str | None" = None) -> None:
    """Render the plan as a TradingView-style PNG and send it (reader ask
    2026-08-02: 'un chart pour afficher le trade').

    One chart per PRODUCT since the split (2026-08-06): the BRIEF variant
    shows the plan a reader decides on plus the deterministic structure
    behind it (weekly value area, anchored VWAP) and no positions; the
    AGENT variant adds the IN lines of filled cards — the book. The PNGs
    are written side by side so neither overwrites the other.

    Best-effort at every step — no browser, no sender, any error: the brief
    already shipped, the chart never blocks."""
    if send_photo is None:
        return
    try:
        from openinterests.renderers.plan_chart import (
            plan_chart_html, plan_caption, screenshot_html)
        html = plan_chart_html(state, read, filled=filled, variant=variant)
        if html is None:
            return
        base = Path(out_path)
        png = (base.with_suffix(".png") if variant == "brief"
               else base.with_suffix(".agent.png"))
        if not screenshot_html(html, png):
            print("plan chart skipped (no headless browser on this host)")
            return
        # "Open cards on the plan of record" said nothing to anyone
        # (Vincent 2026-08-07). The agent caption now states what the
        # image shows, from the book itself; the brief keeps its plan.
        if caption is None:
            caption = (plan_caption(read) if variant == "brief"
                       else "Open cards.")
        send_photo(token, chat_id, png, caption=caption)
        print(f"plan chart sent ({variant})")
    except Exception as e:  # noqa: BLE001
        print(f"plan chart failed ({type(e).__name__}); continuing")


def _append_market_history(state: dict, date: str, ts: str, history_path,
                           asset: str = "BTC") -> None:
    """One deterministic market-fingerprint line per day, from the assembled
    state — the local archive the six-month analysis (and any future flow
    backtest) will need: analytics APIs only serve 30-90d of OI/positioning
    history, so what is not captured daily is unrecoverable. Dedupes by date
    (same-day regens keep the 06:30 snapshot); never blocks the run."""
    try:
        path = Path(history_path)
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                    if row.get("date") == date and row.get("asset", "BTC") == asset:
                        return
                except ValueError:
                    continue
        # One shared field list with card context (emit.market_fingerprint):
        # the capture audit (2026-08-03) found the two hand-maintained twins
        # one drift away from diverging — now they cannot.
        row = {
            **cards_emit.market_fingerprint(state),
            "date": date, "ts": ts, "asset": asset,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        print(f"market history: appended {date} {asset}")
    except Exception as e:  # noqa: BLE001 — archiving must never block the brief
        print(f"market history append failed ({type(e).__name__}); continuing")


def _freeze_session_levels(state: dict, cache_path: Path) -> dict:
    """Same-day regenerations reuse the session's decision levels (product
    decision 2026-07-30: freeze levels per session — a hashed card must
    resolve against the plan of record, not against levels that drift from
    run to run). Fresh data (spot, OI, funding, IV) stays live; only the
    level-bearing blocks are pinned to the day's first brief, and the derived
    distances are recomputed from the frozen levels at the new spot."""
    if not cache_path.exists():
        return state
    try:
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return state
    frozen = []
    if cached.get("levels"):
        state["levels"] = cached["levels"]
        frozen.append("levels")
    for key in ("vp_week", "vp_comp30"):
        if (cached.get("structure") or {}).get(key) and state.get("structure"):
            state["structure"][key] = cached["structure"][key]
            frozen.append(key)
    for key in ("flip_usd", "flip_display"):
        if (cached.get("options") or {}).get(key) is not None and state.get("options"):
            state["options"][key] = cached["options"][key]
            frozen.append(key)
    if (cached.get("series") or {}).get("avwap") and state.get("series"):
        state["series"]["avwap"] = cached["series"]["avwap"]
        frozen.append("avwap")
    if frozen:
        if state.get("structure") and state.get("levels"):
            try:
                state["derived"] = build_derived(state["structure"], state["levels"])
            except (KeyError, TypeError):
                pass
        print("levels frozen to the session's first brief: " + ", ".join(frozen))
    return state


def _health_summary() -> "str | None":
    """Last line of deploy/health_check.py ('health: N failure(s), ...') —
    the OPS line of the weekly dashboard. Best-effort, never raises."""
    try:
        import subprocess
        res = subprocess.run(
            [sys.executable, str(REPO / "deploy" / "health_check.py")],
            capture_output=True, text=True, timeout=60)
        tail = (res.stdout or "").strip().splitlines()
        return f"Health check: {tail[-1].removeprefix('health: ')}" if tail else None
    except Exception:  # noqa: BLE001
        return None


def _maybe_send_weekly(token, chat_id, telegram_send, now_ts, *,
                       metrics_path, outcomes_path,
                       cards_path, shadow_path=None, env) -> None:
    """Friday only (or OI_FORCE_WEEKLY=1): send the deterministic weekly report
    as a second Telegram message. Marker file dedupes same-day re-runs.
    Never blocks the daily run."""
    dt = datetime.fromtimestamp(now_ts, timezone.utc)
    if dt.weekday() != 4 and env.get("OI_FORCE_WEEKLY") != "1":
        return
    marker = Path(outcomes_path).parent / "last_weekly_report.txt"
    today = dt.strftime("%Y-%m-%d")
    try:
        if marker.exists() and marker.read_text(encoding="utf-8").strip() == today:
            return
    except OSError:
        pass
    try:
        text = weekly_report.build_report(
            metrics_path=metrics_path,
            outcomes_path=outcomes_path, cards_path=cards_path,
            shadow_path=shadow_path, health_line=_health_summary(),
            now_ts=now_ts)
        telegram_send(token, chat_id, text)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(today, encoding="utf-8")
        print("weekly report sent")
    except Exception as e:  # noqa: BLE001 — the report must never block the brief
        print(f"weekly report failed ({type(e).__name__}); continuing")


def run(*, getter, poster, client, telegram_send, now_ts, env,
        sleeper=None, metrics_path=METRICS_PATH, briefs_dir=BRIEFS,
        outcomes_path=OUTCOMES_PATH, cards_path=CARDS_PATH,
        history_path=HISTORY_PATH,
        send_photo=None, shadow_path=SHADOW_PATH) -> int:
    """Execute one daily run. Returns a process exit code."""
    missing = [k for k in ("ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
               if not env.get(k)]
    if missing:
        print("missing required env: " + ", ".join(missing) + " (no values shown)")
        return 2

    token = env["TELEGRAM_BOT_TOKEN"]
    chat_id = env["TELEGRAM_CHAT_ID"]
    date = datetime.fromtimestamp(now_ts, timezone.utc).strftime("%Y-%m-%d")
    ts = _iso(now_ts)
    assets = [a.strip().upper()
              for a in (env.get("OI_ASSETS") or DEFAULT_ASSETS).split(",") if a.strip()]

    # Setup-card resolver (SPEC §5): once per run — the journal spans all
    # assets and resolution is deterministic over candle history.
    try:
        new_events: list = []
        n_ev = cards_resolver.run_resolver(cards_path, poster=poster,
                                           now_ts=now_ts, events_out=new_events)
        if n_ev:
            print(f"cards: {n_ev} resolution event(s)")
            _notify_card_events(new_events, cards_path, env, telegram_send,
                                poster=poster, now_ts=now_ts)
    except Exception as e:  # noqa: BLE001
        print(f"card resolver failed ({type(e).__name__}); continuing")

    # Shadow control cohort (docs/SHADOW-CARDS.md): resolved silently — no
    # notifications, never published; read at round boundaries only.
    try:
        n_sh = cards_resolver.run_resolver(shadow_path, poster=poster, now_ts=now_ts)
        if n_sh:
            print(f"shadow cards: {n_sh} resolution event(s)")
    except Exception as e:  # noqa: BLE001
        print(f"shadow resolver failed ({type(e).__name__}); continuing")

    agent_spots: dict = {}
    for asset in assets:
        a_token, a_chat = _asset_creds(env, asset)
        try:
            _run_asset(asset, getter=getter, poster=poster, client=client,
                       telegram_send=telegram_send, now_ts=now_ts, env=env,
                       agent_out=agent_spots,
                       sleeper=sleeper, metrics_path=metrics_path,
                       briefs_dir=briefs_dir, outcomes_path=outcomes_path,
                       cards_path=cards_path, history_path=history_path,
                       token=a_token, chat_id=a_chat, date=date, ts=ts,
                       send_photo=send_photo, shadow_path=shadow_path)
        except Exception as e:  # noqa: BLE001 — one asset never blocks the next
            print(f"{asset}: asset run failed ({type(e).__name__}); continuing")
            # Project review 2026-08-02: gate and generation-API failures
            # already alert; a crash anywhere else was the one path where
            # the reader silently received nothing. Never raises.
            try:
                telegram_send(a_token, a_chat,
                              f"⚠️ OpenInterests {asset} — run crashed "
                              f"({type(e).__name__}). No brief or check-in "
                              "this run; next scheduled run will retry.")
            except Exception:  # noqa: BLE001
                pass

    # The trading-agent product speaks once per run, covering both assets —
    # the portfolio view its user needs, and one notification instead of two.
    book = _agent_book(cards_path, agent_spots, now_ts) if agent_spots else ""
    if book:
        digest = "<b>Trading agent</b>\n\n" + book
        try:
            ag_token, ag_chat = _agent_creds(env, assets[0])
            telegram_send(ag_token, ag_chat, digest)
        except Exception as e:  # noqa: BLE001 — never blocks the run
            print(f"agent digest send failed ({type(e).__name__})")
        try:
            # Persist what was SENT so the panel can review the agent product
            # too: a product without a measurement instrument drifts (the
            # trading-agent message had none until 2026-08-06). As READ, not
            # as sent on the wire — a reviewer handed markup reports markup.
            Path(briefs_dir).mkdir(parents=True, exist_ok=True)
            _persist_first(Path(briefs_dir) / f"{date}-agent.md",
                           _as_read(digest))
        except OSError as e:
            print(f"agent digest not saved ({type(e).__name__})")

    _maybe_send_weekly(token, chat_id, telegram_send, now_ts,
                       metrics_path=metrics_path,
                       outcomes_path=outcomes_path, cards_path=cards_path,
                       shadow_path=shadow_path, env=env)
    return 0



def _run_asset(asset: str, *, getter, poster, client, telegram_send, now_ts, env,
               agent_out: "dict | None" = None,
               sleeper, metrics_path, briefs_dir, outcomes_path, cards_path,
               history_path, token, chat_id, date, ts,
               send_photo=None, shadow_path=SHADOW_PATH) -> None:
    """One asset's full flow: state -> (check-in | cached | generate) -> send.

    Extracted 2026-07-30 for the ETH cohort: the pipeline is asset-agnostic,
    the loop in run() drives one call per asset in OI_ASSETS. A failure here
    must never block the other assets (caller catches).
    """
    # 2. Generate (reuse the generate path). Cost tracked across the whole run.
    # Same-day cache: a re-run today (format iteration from mobile, a crashed
    # send, a manual re-trigger) reuses this morning's saved state and read
    # instead of re-fetching the data and re-paying Opus + the judge.
    # OI_FORCE_FRESH=1 bypasses both caches.
    tracked = CostTracker(client)
    force_fresh = env.get("OI_FORCE_FRESH") == "1"
    weekday = datetime.fromtimestamp(now_ts, timezone.utc).weekday()
    gen_profile = env.get("OI_PROFILE") or "swing"
    product = "intraday" if gen_profile == "intraday" else "swing"
    # `not env.get(...)` (not `is None`): an EMPTY OI_PROFILE= in the .env
    # must behave like an absent one — it used to force a full generation
    # on every check-in day (audit 2026-08-03).
    checkin_day = (not env.get("OI_PROFILE") and not force_fresh
                   and weekday not in SWING_DAYS)
    # Intraday artifacts carry a "-tactical" suffix: the 13:00 tactical run
    # must never collide with the swing session's caches/briefs, and the
    # swing-only tooling (check-ins, event check, panel) globs "*-{asset}.*"
    # which the suffix deliberately does not match.
    stem = f"{date}-{asset}" + ("-tactical" if gen_profile == "intraday" else "")
    out_path = briefs_dir / f"{stem}.md"
    read_cache_path = out_path.with_suffix(".read.json")
    state_cache_path = out_path.with_suffix(".state.json")
    tmp_state_path = briefs_dir / f".{stem}-state.tmp.json"

    state_path = env.get("OI_STATE_PATH")
    if state_path:
        state = json.loads(Path(state_path).read_text(encoding="utf-8"))
    else:
        state = None
        if not force_fresh:
            # The .tmp state survives a gate-failed run, so even the retry-later
            # path skips the re-fetch and pays for the LLM only.
            for cand in (state_cache_path, tmp_state_path):
                if cand.exists():
                    try:
                        state = json.loads(cand.read_text(encoding="utf-8"))
                        state_path = str(cand)
                        print(f"state cache hit: {cand.name} (no data re-fetch)")
                        break
                    except ValueError:
                        state = None
        if state is None:
            state = assemble_state(now_ts=now_ts, getter=getter, poster=poster, sleeper=sleeper,
                                   trigger_profile="swing" if gen_profile == "swing" else "tactical",
                                   asset=asset)
            # Same-day regen (force_fresh with an existing session cache):
            # pin the decision levels to the day's first brief.
            state = _freeze_session_levels(state, state_cache_path)
            tmp_state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            state_path = str(tmp_state_path)

    present = _blocks_present(state)
    gap_list = state.get("_gaps") or []
    print(f"assembled blocks={present} gaps={len(gap_list)}")

    # Data-integrity guard: NEVER generate a confident brief from a starved
    # state. If the core market blocks are missing (e.g. Binance geo-blocks the
    # runner → HTTP 451 → no price/OI/levels), send a clear "no brief today"
    # notice and stop — a professional-looking read with no data is worse than
    # none, and cheaper too (no LLM spend).
    _CORE = ("structure", "spot", "perps")
    missing_core = [b for b in _CORE if b not in present]
    if missing_core:
        note = (f"⚠️ OpenInterests {asset} — no brief today. Core market data unavailable "
                f"(missing: {', '.join(missing_core)}; {len(gap_list)} source(s) failed). "
                "Likely a data-source geo-block on the runner.")
        try:
            telegram_send(token, chat_id, note)
        except Exception as e:  # noqa: BLE001
            print(f"telegram notice send failed ({type(e).__name__})")
        append_metrics({
            "ts": ts, "date": date, "asset": asset, "run_id": f"{date}-{asset}",
            "product": product,
            "judge_accuracy": None, "judge_recipe": None, "judge_voice": None,
            "passed": False, "lint_pass": False, "cost_usd": 0.0, "attempts": 0,
            "blocks_present": present, "gaps": len(gap_list),
            "aborted": "core-data-missing",
        }, path=metrics_path)
        print(f"ABORTED: {asset} core data missing {missing_core}; {len(gap_list)} gaps")
        return

    # Daily market-fingerprint archive (runs on check-in days too — that is
    # the point: an unbroken daily series regardless of brief cadence).
    _append_market_history(state, date, ts, history_path, asset)

    # Level-outcome tracking: score the PREVIOUS brief's triggers against the
    # 4h candle closes that actually printed (the exact rule its guardrail
    # states — a wick doesn't count). Deterministic, $0, appended once per
    # brief to data/levels_outcomes.jsonl; the verdict rides along in today's
    # Telegram message. Never blocks the run.
    map_note = ""
    try:
        outcome_rec = levels_tracker.track(briefs_dir, date, state, now_ts, outcomes_path,
                                           asset=asset)
        if outcome_rec:
            map_note = "\n\n" + levels_tracker.outcome_line(outcome_rec)
            print(f"map check: {outcome_rec['outcome']} "
                  f"follow={outcome_rec['follow_pct']}")
    except Exception as e:  # noqa: BLE001 — tracking must never block delivery
        print(f"level tracking failed ({type(e).__name__}); continuing")

    # Each product cites its own cohort's record only.
    card_tf = "swing" if gen_profile == "swing" else "intraday"
    # Product split (2026-08-06): the cards block leaves the brief message.
    # It ships to the AGENT bot instead — one message, one product. When no
    # agent bot is configured it rides the brief exactly as before.
    agent_token, agent_chat = _agent_creds(env, asset)
    if not env.get("OI_TG_TOKEN_AGENT"):
        map_note += _cards_note(cards_path, timeframe=card_tf, asset=asset,
                                spot=(state.get("structure") or {}).get("spot_usd"),
                                include_live=True, include_record=False,
                                now_ts=now_ts)

    def _send_agent_note(read_for_chart=None):
        """The trading-agent product: this asset's CHART, plus its spot for
        the single book the caller sends once every asset has run.

        The book itself is built at the end, from the journal and the spots
        collected here — the waiting queue is sorted across assets, so it
        cannot be assembled one asset at a time (panel 2026-08-07: the
        nearest trigger was buried under the asset it happened to belong
        to). Called at the END of the asset's run: today's cards are emitted
        after the brief is generated, so anything read earlier described
        yesterday's book.
        """
        if not env.get("OI_TG_TOKEN_AGENT"):
            return
        spot = (state.get("structure") or {}).get("spot_usd")
        if agent_out is not None and spot:
            agent_out[asset] = spot
        note = _cards_note(cards_path, timeframe=card_tf, asset=asset,
                           spot=spot, include_live=True, now_ts=now_ts)
        if not note.strip():
            return
        try:
            # A chart whenever the book has ANY live card, not only a fill
            # (Vincent 2026-08-06): a waiting card is a decision pending, and
            # seeing where it sits on the tape is the point of the chart.
            held = _filled_cards(cards_path, asset, card_tf)
            live = held or _live_entries(cards_path, asset, card_tf)
            if live and read_for_chart is not None:
                # Say what the image shows, in the book's own terms.
                n_wait = len(_live_entries(cards_path, asset, card_tf))
                bits = []
                if held:
                    bits.append(f"{len(held)} in position")
                if n_wait > 0:
                    bits.append(f"{n_wait} waiting")
                _send_plan_chart(state, read_for_chart, agent_token, agent_chat,
                                 send_photo, out_path, filled=held,
                                 variant="agent",
                                 caption=f"{asset} · " + (", ".join(bits)
                                                          or "open cards"))
            # One notification for the whole book, not one per asset
            # (reader 2026-08-06 on notification count): the caller sends
            # the book once, after every asset has run.
            if agent_out is not None:
                return
            telegram_send(agent_token, agent_chat,
                          f"<b>Trading agent · {asset}</b>\n" + note.strip())
        except Exception as e:  # noqa: BLE001 — never blocks the brief
            print(f"agent note send failed ({type(e).__name__})")

    # Non-swing weekday: deterministic $0 check-in — one line if the standing
    # swing bias holds; falls through to a fresh full brief when there is no
    # swing brief yet or a daily candle close broke a trigger.
    if checkin_day:
        note = _swing_checkin(briefs_dir, date, state, now_ts, asset=asset)
        if note is not None:
            # The cards line is the continuity proof — it rides EVERY
            # artefact, checks included (panel 2026-07-31).
            # Check-ins are the BRIEF product too: the cards block rides
            # the agent bot when one is configured (product split
            # 2026-08-06), and the check-in stays a single clean line.
            # The STANDING plan's read drives both charts on a check-in
            # day: the plan has not changed, only the distance to it — and
            # that is exactly what a chart answers in one second (reader
            # 2026-08-07: "je ne vois aucun chart avec le swing Check et
            # l'agent de trading, est-ce normal ?" — it was not).
            standing = levels_tracker.latest_prior_read(
                briefs_dir, date, asset=asset, include_today=True)
            standing_read = None
            if standing is not None:
                try:
                    standing_read = read_from_dict(standing)
                except Exception:  # noqa: BLE001 — a chart never blocks
                    standing_read = None
            if env.get("OI_TG_TOKEN_AGENT"):
                _send_agent_note(standing_read)
            else:
                note += _cards_note(cards_path, timeframe="swing", asset=asset,
                                    spot=(state.get("structure") or {}).get("spot_usd"),
                                    include_live=True, now_ts=now_ts)
            sent_ok = False
            try:
                if standing_read is not None:
                    _send_plan_chart(state, standing_read, token, chat_id,
                                     send_photo,
                                     briefs_dir / f"{date}-{asset}-checkin.md")
                telegram_send(token, chat_id, note)
                sent_ok = True
            except Exception as e:  # noqa: BLE001
                print(f"telegram send failed ({type(e).__name__})")
            try:
                # Persist the check-in so the panel can review it: it is the
                # artefact the reader gets FIVE days a week, and it had no
                # instrument at all (Vincent 2026-08-07: "le check-in aussi
                # doit être évalué par le panel"). Persist what the reader
                # SEES, not the wire format: the first review reported the
                # HTML entities as a mobile bug, but Telegram renders them —
                # the reviewers were reading the source (2026-08-07).
                briefs_dir.mkdir(parents=True, exist_ok=True)
                _persist_first(briefs_dir / f"{date}-{asset}-checkin.md",
                               _as_read(note))
            except OSError as e:
                print(f"check-in not saved ({type(e).__name__})")
            append_metrics({
                "ts": ts, "date": date, "asset": asset, "run_id": f"{date}-{asset}-checkin",
                "product": product,
                "judge_accuracy": None, "judge_recipe": None, "judge_voice": None,
                "passed": True, "lint_pass": True, "cost_usd": 0.0, "attempts": 0,
                "blocks_present": present, "gaps": len(gap_list), "checkin": True,
            }, path=metrics_path)
            print(f"{asset}: swing check-in sent={sent_ok} cost=$0.0000")
            return

    # Read cache: today's read already exists (it passed the gate when it was
    # generated) — re-render it with the current code and re-send. $0 LLM spend:
    # no generation, no judge. This is the loop that makes format iteration
    # from mobile free.
    if not force_fresh and read_cache_path.exists():
        cached_read = None
        try:
            cached_read = read_from_dict(
                json.loads(read_cache_path.read_text(encoding="utf-8")))
        except Exception as e:  # noqa: BLE001 — corrupt cache -> regenerate
            print(f"read cache unreadable ({type(e).__name__}); regenerating")
        if cached_read is not None:
            brief_md = render_long_form(cached_read, state,
                                        track_record=_brief_track_record(cards_path, card_tf, asset, env))
            briefs_dir.mkdir(parents=True, exist_ok=True)
            out_path.write_text(brief_md, encoding="utf-8")
            sent_ok = False
            try:
                # Chart FIRST (reader 2026-08-06, from a post he understood in
                # 10 seconds): the image is the entry point, the text explains
                # it. _send_plan_chart never raises, so it cannot cost the send.
                _send_plan_chart(state, cached_read, token, chat_id,
                                 send_photo, out_path,
                                 filled=_filled_cards(cards_path, asset, card_tf))
                telegram_send(token, chat_id, brief_to_telegram(brief_md) + map_note)
                sent_ok = True
                _send_agent_note(cached_read)
            except Exception as e:  # noqa: BLE001
                print(f"telegram send failed ({type(e).__name__}); brief saved")
            append_metrics({
                "ts": ts, "date": date, "asset": asset,
                "run_id": cached_read.meta.timestamp, "product": product,
                "judge_accuracy": None, "judge_recipe": None, "judge_voice": None,
                "passed": True, "lint_pass": True, "cost_usd": 0.0, "attempts": 0,
                "blocks_present": present, "gaps": len(gap_list), "cached": True,
            }, path=metrics_path)
            print(f"{asset}: cached read reused, sent={sent_ok} cost=$0.0000 "
                  f"wrote {out_path.name}")
            return

    cadence = {"swing": "swing-2x-week",
               "intraday": "intraday-pre-newyork"}.get(gen_profile, "daily-pre-asia")
    system_blocks, user_text = build_prompts_for(
        state, state_path, asset=asset, cadence=cadence, profile=gen_profile)

    def _generate():
        """One generation attempt, resilient to transient API failures
        (529 Overloaded, 5xx): up to 3 tries with 30/60s backoff. An
        uncaught API error used to crash the whole run with no Telegram
        notice at all (observed 2026-07-30 08:49Z). An exhausted balance
        is NOT transient: it breaks out immediately (no 90s of pointless
        waiting) and the notice names the fix.
        """
        g0 = len(tracked.usages)
        last_err = None
        for delay in (30, 60, None):
            if last_err is not None and _is_billing_error(last_err):
                break
            try:
                res = generate_read(
                    state, state_path, client=tracked, system_blocks=system_blocks,
                    user_text=user_text, model=GEN_MODEL, effort=GEN_EFFORT,
                    profile=gen_profile,
                )
                return res, _cost(tracked.usages[g0:], model=GEN_MODEL)
            except Exception as e:  # noqa: BLE001 — API transients must not kill the run
                last_err = e
                if delay is None:
                    break
                print(f"generation API error ({type(e).__name__}); "
                      f"retrying in {delay}s")
                (sleeper or time.sleep)(delay)
        raise last_err

    try:
        result, gen_cost = _generate()
        total_cost = gen_cost
        if not result.ok:
            result, gen_cost2 = _generate()  # retry once, fresh
            total_cost += gen_cost2
    except Exception as e:  # noqa: BLE001 — last resort: notify, never silence
        if read_cache_path.exists():
            note = (f"⚠️ OpenInterests {asset} — regeneration failed (generation API "
                    f"kept failing: {type(e).__name__}). This morning's brief "
                    "stands.")
        else:
            note = (f"⚠️ OpenInterests {asset} — no brief today: the generation API kept "
                    f"failing ({type(e).__name__}). Will retry at the next run.")
        if _is_billing_error(e):
            note += (" API credits look exhausted — recharge the Anthropic "
                     "console; the deterministic layer (check-ins, card "
                     "resolution, journals) keeps running meanwhile.")
        try:
            telegram_send(token, chat_id, note)
        except Exception:  # noqa: BLE001
            pass
        append_metrics({
            "ts": ts, "date": date, "asset": asset, "run_id": f"{date}-{asset}",
            "product": product,
            "judge_accuracy": None, "judge_recipe": None, "judge_voice": None,
            "passed": False, "lint_pass": False, "cost_usd": 0.0, "attempts": 0,
            "blocks_present": _blocks_present(state),
            "gaps": len(state.get("_gaps") or []),
            "aborted": f"generation-api:{type(e).__name__}",
        }, path=metrics_path)
        print(f"ABORTED: {asset} generation API failed after retries ({type(e).__name__})")
        return

    blocks = _blocks_present(state)
    gaps = len(state.get("_gaps") or [])

    if not result.ok:
        first = result.violations[0] if result.violations else "unknown"
        warn = f"⚠️ OpenInterests {asset} brief failed the quality gate today: {first}"
        try:
            telegram_send(token, chat_id, warn)
        except Exception as e:  # noqa: BLE001
            print(f"telegram warn send failed ({type(e).__name__})")
        append_metrics({
            "ts": ts, "date": date, "asset": asset, "run_id": f"{date}-{asset}",
            "product": product,
            "judge_accuracy": None, "judge_recipe": None, "judge_voice": None,
            "passed": False, "lint_pass": False, "cost_usd": round(total_cost, 4),
            "attempts": result.attempts, "blocks_present": blocks, "gaps": gaps,
        }, path=metrics_path)
        print(f"{asset}: GATE FAILED after retry: {first}  cost=${total_cost:.4f}")
        return

    read = result.read
    run_id = read.meta.timestamp

    # 3. Render + persist the brief (.md plus read/state siblings for the $0 dev loop).
    brief_md = render_long_form(read, state,
                                track_record=_brief_track_record(cards_path, card_tf, asset, env))
    briefs_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(brief_md, encoding="utf-8")
    out_path.with_suffix(".read.json").write_text(
        json.dumps(result.transcript[-1], ensure_ascii=False, indent=2), encoding="utf-8")
    out_path.with_suffix(".state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # Setup cards (SPEC §8.2): derived deterministically from the gated read,
    # validated, hashed and journaled. A bad card never blocks the narrative.
    try:
        n_cards, card_errors = cards_emit.emit_cards(read, brief_md, GEN_MODEL,
                                                     cards_path, ts, state=state)
        msg = f"cards: emitted {n_cards}"
        if card_errors:
            msg += ", rejected: " + " | ".join(card_errors)
        print(msg)
    except Exception as e:  # noqa: BLE001
        print(f"card emission failed ({type(e).__name__}); continuing")

    # Shadow control pair (docs/SHADOW-CARDS.md): same state, no LLM —
    # the forward baseline the round verdict compares against.
    try:
        from openinterests.cards import shadow as cards_shadow
        n_sc = cards_shadow.emit_control_cards(
            state, asset=asset, timeframe=card_tf, now_iso=ts,
            lexicon_version=read.meta.lexicon_version, shadow_path=shadow_path)
        if n_sc:
            print(f"shadow: emitted {n_sc} control card(s)")
    except Exception as e:  # noqa: BLE001
        print(f"shadow emission failed ({type(e).__name__}); continuing")

    # 4. Judge with Sonnet for the quality score. The judge is a scorer, not a
    # gate: any failure here (truncated JSON, API hiccup) must NEVER block the
    # delivery — the read already passed the real gate (validate + lint).
    gold = load_read(SWING_EXEMPLAR_READ if gen_profile == "swing" else EXEMPLAR_READ)
    j0 = len(tracked.usages)
    try:
        verdict = judge_read(read, state, gold, client=tracked, model=JUDGE_MODEL,
                             profile=gen_profile)
        acc, rec, voi = verdict.accuracy, verdict.recipe, verdict.voice
        notes = verdict.notes
        passed = verdict_passed(verdict)
    except Exception as e:  # noqa: BLE001 — judge failure: send anyway, score as unknown
        print(f"judge failed ({type(e).__name__}); sending anyway")
        acc = rec = voi = None
        notes = None
        passed = None
    total_cost += _cost(tracked.usages[j0:], model=JUDGE_MODEL)

    # 5. Send the narrative (best-effort; still log metrics on failure).
    sent_ok = False
    try:
        # Chart first, then the narrative (reader UX 2026-08-06).
        _send_plan_chart(state, read, token, chat_id, send_photo, out_path,
                         filled=_filled_cards(cards_path, asset, card_tf))
        telegram_send(token, chat_id, brief_to_telegram(brief_md) + map_note)
        sent_ok = True
        _send_agent_note(read)
    except Exception as e:  # noqa: BLE001
        print(f"telegram send failed ({type(e).__name__}); brief saved, metrics logged")

    # 6. Metrics.
    append_metrics({
        "ts": ts, "date": date, "asset": asset, "run_id": run_id, "product": product,
        "judge_accuracy": acc, "judge_recipe": rec,
        "judge_voice": voi, "judge_notes": notes, "passed": passed, "lint_pass": True,
        "cost_usd": round(total_cost, 4), "attempts": result.attempts,
        "blocks_present": blocks, "gaps": gaps,
    }, path=metrics_path)

    outcome = "PASS" if passed else ("JUDGE-FAILED" if passed is None else "FAIL")
    print(
        f"{asset}: sent={sent_ok} judge acc={acc} recipe={rec} voice={voi} {outcome}  "
        f"cost=${total_cost:.4f}  wrote {out_path.name}"
    )


def main(argv=None) -> int:
    env = dict(os.environ)
    # Build the real client only when the key is present; run() reports any
    # missing env (all three) and exits 2 before touching the network.
    client = None
    if env.get("ANTHROPIC_API_KEY"):
        import anthropic
        client = anthropic.Anthropic()
    return run(
        getter=_default_getter, poster=_default_poster, client=client,
        telegram_send=telegram.send_message,
        now_ts=int(time.time()), env=env, sleeper=time.sleep,
        send_photo=telegram.send_photo,
    )


if __name__ == "__main__":
    raise SystemExit(main())
