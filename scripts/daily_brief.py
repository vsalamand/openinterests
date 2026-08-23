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
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests import levels_tracker
from openinterests import weekly_report
from openinterests.cards import emit as cards_emit
from openinterests.cards import resolver as cards_resolver
from openinterests.cards.ruleset import X_SETUPS_RULESET
from openinterests.metrics import append_metrics
from openinterests import gen_budget
from openinterests import shadow
from openinterests.cost import CostTracker, cost as _cost
from openinterests.data.assemble import assemble_state
from openinterests.data.levels import build_derived
from openinterests.data.http import get_json as _default_getter, post_json as _default_poster
from openinterests.copywriter import build_prompts_for, generate_read
from openinterests.judge import judge_read, verdict_passed
from openinterests.read import load_read, read_from_dict
from openinterests.validate import gate_failure_class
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
#: Filtered arm (ruleset swing-2.0, 2026-08-09): cards the emission filter
#: keeps out of the product — journaled next to the product journal, resolved
#: identically, never published. Published-vs-filtered is the filter's
#: comparison, at full N. Derived from cards_path so tests get a tmp sibling.
FILTERED_NAME = "filtered_cards.jsonl"


def _filtered_path(cards_path):
    return Path(cards_path).with_name(FILTERED_NAME)

EXEMPLAR_READ = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"
SWING_EXEMPLAR_READ = REPO / "exemplars" / "BTC-swing-2026-07-16-1228Z.read.json"

# Generation moved Opus 4.8 -> Sonnet 5 (2026-08-10, Vincent's go on the
# cost arbitration): Sonnet 5 is a generation NEWER than Opus 4.8 at ~1/5
# the effective price for constrained-JSON generation against a tight
# spec. The cohort key includes model_id, so the switch opens a new
# cohort — timed deliberately at swing-2.2's launch (first card Monday
# 2026-08-11): zero evidence lost, the 2.2 record starts clean under the
# new model. Guardrail: the judge scores every brief — a sustained drop
# vs the Opus-era baseline reverts this in one line.
GEN_MODEL = "claude-sonnet-5"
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


def _act_of(prior: dict, act: str,
            prior_state: "dict | None" = None) -> str:
    """The action a close triggers, in the standing brief's OWN terms.

    "Triggers the short" on a branch the brief renders "No swing entry
    under current risk parameters" would announce a setup the plan of
    record does not offer — the coherence defect this repo keeps paying
    for, found by `/code-review` the hour K-23 was reversed. The flag is
    recomputed the way `effective_grade` computes it: net R:R under 2.0
    is observation only, whatever the declared grade says. Since
    swing-2.0 the emission FILTER is the second cause (same review
    class, found by `/code-review` the day the filter shipped): a
    filtered branch has no product card, so the check-in must not
    announce it either — recomputed from the PRIOR brief's own state
    (the emission-time decision, not today's regime).
    """
    want = "up" if act == "long" else "down"
    for lv in (prior or {}).get("levels") or []:
        if lv.get("direction") != want:
            continue
        try:
            trig = float(lv["trigger"]["value"])
            tgt = float(lv["first_target"]["value"])
            inv = float(lv["invalidation"]["value"])
            from openinterests.read import friction_for
            rr = abs(tgt - trig) / abs(trig - inv)
            cadence = ((prior.get("meta") or {}).get("cadence")) or ""
            if rr - friction_for(cadence) < 2.0:
                return f"{act} (observation only)"
            if prior_state is not None:
                from types import SimpleNamespace
                from openinterests.cards import emit as cards_emit
                from openinterests.cards.ruleset import emission_filter_reason
                shim = SimpleNamespace(direction=want,
                                       trigger=SimpleNamespace(value=trig))
                if emission_filter_reason(
                        "swing", cards_emit._setup_type(prior_state, shim),
                        cards_emit._regime_from_state(prior_state)):
                    return f"{act} (observation only)"
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            pass
        return act
    return act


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
    # The prior brief's OWN state — the emission-time filter decision lives
    # there, next to the read cache. Best-effort: absent, the R:R flag
    # still guards the announcement.
    prior_state = None
    try:
        sp = levels_tracker.latest_prior_path(briefs_dir, date, asset=asset,
                                              include_today=True)
        if sp is not None:
            prior_state = json.loads(Path(
                str(sp).replace(".read.json", ".state.json"))
                .read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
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
    up, dn = trig.get("up"), trig.get("down")
    have_spot = isinstance(spot, (int, float))

    breach = None  # (side, breached level) when spot is past a trigger intraday
    if have_spot:
        if up is not None and spot > up:
            breach = ("above", up)
        elif dn is not None and spot < dn:
            breach = ("below", dn)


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
    # THE NEAREST TRIGGER AND ITS DISTANCE, computed ONCE, for EVERY
    # branch. Computing it inside the quiet branch is exactly how two of
    # the three ended up saying nothing about it: K-20 came back as a
    # regression on BOTH assets and K-19 on ETH, because the round-10 fix
    # touched one branch and this function has three. A partial sweep is
    # the defect class the register named the day before (A-37) and it
    # recurred inside twenty-four hours.
    edges = [(abs(v - spot), w, v)
             for v, w in ((dn, "bearish"), (up, "bullish"))
             if v is not None and have_spot]
    gap, way, lvl = min(edges) if edges else (None, "", None)
    reach = _daily_range(candles)
    near_side = ("below" if lvl < spot else "above") if gap is not None else ""
    # WHERE THE LEVEL IS and WHICH WAY IT BREAKS are two different facts,
    # and they diverge when spot sits exactly on a trigger: the breach
    # tests are strict, so an equal price is not a breach, and `near_side`
    # then says "above" for a level a close BELOW would break. The break
    # side reads off the trigger's own direction (found by
    # `/code-review`).
    break_side = ("below" if way == "bearish" else "above") if way else ""
    near = (f"{px(lvl)} ({_pct_mag_html(100 * gap / spot)}% {near_side} spot)"
            if gap is not None else "")

    if breach:
        side, level = breach
        # NO BIAS CLAUSE. "sellers no longer in control intraday" is a
        # reading, and readings are the BRIEF's job — the arbitration that
        # made this an alert removed it, and it had crept back.
        # ITS REFERENCE TOO. This branch measures against the LEVEL that
        # was breached — the one number the sentence is about — so the
        # percentage is of that level, and the level is named right after
        # it. The other two anchor on spot and say so. Every branch names
        # what its distance is measured from; that was the whole of K-20.
        by = (f"{_pct_mag_html(abs(spot - level) / level * 100)}% "
              if have_spot and spot and level else "")
        # THE BOLD IS THE POSTURE, in every branch. C-06 came back at
        # round 16 because two of the three put the trigger sentence in
        # bold and the posture in plain, inverting the rule on the very
        # branches that fire when something is happening.
        action = "Watch tonight's 00:00 UTC close."
        # NO ADVERB. "already 0.07% above" reads as an escape under way
        # when the number says the opposite — the level is a hair away
        # (round 17). The distance speaks; the narration inverted it.
        # …BUT SAY WHAT THE CLOSE DOES. Dropping the adverb also dropped
        # the only clause on this branch that named a consequence, and
        # K-25 came back as a regression at round 19: "« above 64,900 »
        # situe le spot sans dire quelle clôture déclenche". The other two
        # branches say it; this one — the branch that fires when it is
        # ALREADY happening — had stopped.
        # THE DIRECTION, NAMED. "a close there" left the reader to infer
        # which way, on the branch where price is already past the level
        # (K-25, round 20). Vincent's arbitration the same day settles
        # what this clause IS: the check-in MAY say what a close
        # triggers, because that is mechanical — it reads off the
        # standing plan — where C-07 forbids a market READING.
        # K-23 REVERSED (Vincent, 2026-08-08): the clause names the ACTION
        # a close triggers — "triggers the long" — not a plan-state
        # metaphor. The reader still does not execute during calibration;
        # naming the setup that goes live is mechanical, ordering an entry
        # would not be, and the sentence does the first.
        act = _act_of(prior, "long" if side == "above" else "short", prior_state)
        after = (f"Spot is {by}{side} {px(level)}; a close {side} it "
                 f"triggers the {act}.")
    elif gap is not None and reach and gap <= reach / 2:
        # THE EVENING LEADS, and it is NOT nothing. Four rounds pushed this
        # sentence between "nothing to do" (true of the hands, false of the
        # day) and "tonight decides" (true of the day, silent on the
        # hands). This branch EXISTS because a trigger is within half a
        # daily range, so the honest form states the one thing there is,
        # then the posture until then.
        # WHICH close: "tonight's close" could be the daily one or a 4h
        # candle, and for a level 1% away the hour changes everything.
        # THE PERCENTAGE NAMES ITS REFERENCE: "(0.8% above)" reads as 0.8%
        # above the LEVEL, not above the price — filed on both assets. And
        # it never rounds to zero: this branch fires BECAUSE the level is
        # close, so `0.0%` is the one number it cannot afford to lose.
        # AND THIS BRANCH TOO. "Below 63,700 (0.7% below spot) the plan
        # turns bearish" names no close, so on the branch where price is
        # CLOSEST to the level it read as a touch rule — against the
        # product's own candle-close semantics (found by `/code-review`
        # sweeping what the arbitration left half-applied).
        action = "Flat until tonight's 00:00 UTC close."
        act = _act_of(prior, "long" if way == "bullish" else "short", prior_state)
        after = (f"A close {break_side} {near} triggers the {act}.")
    else:
        # AND THE QUIET BRANCH TOO. "Nothing to do today" is what three
        # voices called a regression on ETH: every daily close decides, and
        # a level being far is a REASON to stay flat, not a reason to say
        # the day is empty. Same two facts as the branch above, in the
        # order the distance deserves when it is large.
        # ONE PRINT PER LEVEL. "Flat between 63,700 and 65,450" followed
        # by "Nearest 63,700 (1.2% below spot)" put the same number on the
        # message twice — "une info, deux impressions" (round 19). The
        # range is what the posture is ABOUT, so it keeps both bounds; the
        # second sentence drops the price it just printed and keeps what
        # it adds, which is the distance and the close.
        # THE LEVEL EARNS ITS SECOND PRINT. Round 19 filed the range and
        # the nearest level as "une info, deux impressions" and round 20
        # filed the nearest level as unnamed — the two asks are opposite,
        # and what settles them is Vincent's arbitration (2026-08-08):
        # the check-in MAY say what a close triggers. The second sentence
        # now carries something the range does not — which level is
        # nearest, how far, and what a close through it does — so naming
        # it again is information, not repetition.
        action = "Flat" + (f" between {zone}." if zone else ".")
        act = _act_of(prior, "long" if way == "bullish" else "short", prior_state)
        after = (f"Nearest {near} — tonight's 00:00 UTC close {break_side} "
                 f"it triggers the {act}." if near else "")

    # K-10 REVERSED (Vincent, 2026-08-08 — the 2026-08-07 subtraction had
    # removed the event line entirely). ONE mention, only when the event
    # lands BEFORE the close this message points at: that timing is its
    # consequence, and an event past the close belongs to the next
    # check-in. Deterministic — `macro.next_event` is chosen by the
    # renderer (the machine cannot name tomorrow's payrolls over today's
    # claims, which is the defect that got the model-picked line removed).
    ev = ((state.get("macro") or {}).get("next_event"))
    ev_ts = ((state.get("macro") or {}).get("next_event_ts"))
    next_close = (int(now_ts // 86400) + 1) * 86400
    if ev and isinstance(ev_ts, (int, float)) and now_ts < ev_ts < next_close:
        after = (after + " " if after else "") + f"Before the close: {ev}."

    # THE CHECK-IN IS AN ALERT, NOT A SMALL BRIEF (Vincent, 2026-08-07,
    # arbitrating a divergence the reviewers repeated four rounds running:
    # one scored the full version 4,5/5 and asked for MORE, the other 2/5
    # and asked for a single sentence). The ruling is the minimal shape:
    # the posture, the distance to the nearest trigger, the next brief.
    # Gone with it: the Status block, the spot line and the two-row
    # Triggers block. The event-risk line came BACK on 2026-08-08 (K-10
    # reversed, Vincent) in the one-mention form built above. What each side of the range means is
    # the BRIEF's job — the tail says which brief, and the reader opens it.
    # The cost is stated and accepted: the other side of the range is no
    # longer summarised here.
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
    # WITH ITS DATE: "Monday" read on a Friday leaves three days of
    # check-ins to count through (round-5 review).
    nxt = _next_swing_day_name(dt.weekday())
    ahead = (["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
              "Saturday", "Sunday"].index(nxt) - dt.weekday()) % 7 or 7
    when = (dt + timedelta(days=ahead)).strftime("%b %d")
    # The tail POINTS instead of only citing: "if it triggers, the plan is
    # in the Aug 06 brief" is a reference, not an execution instruction —
    # which matters, because the reader does not execute during
    # calibration. Asked for three rounds running.
    tail = f"{from_}Next full brief: {nxt} {when}."
    if from_:
        src_name = from_.split("Plan from ")[1].split(" ·")[0]
        # K-25 IS CLOSED IN THE BODY, NOT HERE. Naming the level and the
        # close in the tail as well printed the same two facts twice —
        # "deux phrases pour une seule information" (round 17), which is
        # the fix overshooting into the defect next door. Every branch's
        # body now carries the level, the direction and the close; the
        # tail is a POINTER and nothing else.
        # …EXCEPT with no spot, where the body has no qualifier at all:
        # the removed clause was the only thing naming a condition on
        # that path, and dropping it left a message with neither a level
        # nor a close (found by `/code-review`).
        lead = ("The plan is in" if gap is not None
                else "If it triggers, the plan is in")
        tail = (f"{lead} {src_name} · "
                f"Next full brief: {nxt} {when}.")
    # Two weights, one job each: the title names the product, the ACTION is
    # the only bold sentence. Everything that justified it moved back to
    # the brief.
    # ONE SENTENCE, not one <b>. C-06 came back as a regression the morning
    # the quiet branch gained its second sentence: "emphasis that is
    # everywhere is emphasis nowhere" is about SENTENCES, and a bold span
    # covering two of them dilutes exactly as much as bolding the whole
    # message. So every branch returns the posture (bold) and what
    # qualifies it (plain), and the qualifier rides the same line — the
    # alert stays three lines tall.
    body = f"<b>{action}</b>" + (f" {after}" if after else "")
    parts = [f"<b>Swing Check · {asset} · {dt.strftime('%b %d %H:%M')} UTC</b>",
             "", body, "", tail]
    return "\n".join(parts)


def _pct_mag_html(v: float) -> str:
    """An UNSIGNED distance that never rounds to zero, HTML-escaped.

    The `_html` in the name is the contract: the bound it can return
    carries a `<`, and every current caller writes into a Telegram body
    sent with parse_mode=HTML. A `.md` or caption consumer would print the
    entity literally — it needs its own unescaped formatter, not this one.

    Every surface that prints one exists to say how close a level is, so
    `0.0%` is the one value it must never produce (A-25, round 10 — filed on
    the book and live in the check-in on the branch that fires *because* the
    level is close). Tenths normally, hundredths when tenths would read as
    zero, and a bound when even hundredths would.
    """
    v = abs(v)
    if v < 0.005:
        # ESCAPED. These strings go into hand-built HTML sent with
        # parse_mode=HTML: a raw "<" makes Telegram 400, `send_message`
        # falls back to stripping the markup, and the whole book ships with
        # every header flattened. It is exactly the bug that made the
        # check-in escape its comparators; `_as_read` unescapes it again for
        # the review artefact, so the reviewers still read "<0.01%".
        return "&lt;0.01"
    return f"{v:.2f}" if v < 0.1 else f"{v:.1f}"


def _pct_html(v: float) -> str:
    """The same distance, signed. Below a hundredth the sign says nothing
    worth a character, so it goes."""
    mag = _pct_mag_html(v)
    return (f"{mag}%" if mag.startswith("&lt;")
            else f"{'+' if v >= 0 else '-'}{mag}%")


def _card_rr(c: dict) -> "float | None":
    """One implementation, shared (`cards.ratio`): three surfaces compute
    this and three copies drift the first time one is edited alone."""
    from openinterests.cards.ratio import card_rr
    return card_rr(c)


def _rel_time(expiry: str, now_ts: int) -> str:
    """`⏳18h` / `⏳4d` — a human tracks a countdown, not an absolute UTC
    timestamp (reader 2026-08-06).

    Empty once the horizon is past: its twin on surface 5 suppresses the
    countdown there, and the word this used to print (`expiring`) put the
    row over the phone column on the one surface that had no width test.
    A card past its horizon belongs to the resolver, and the next run
    moves it to the TODAY block.
    """
    try:
        exp = datetime.strptime(expiry[:19], "%Y-%m-%dT%H:%M:%S").replace(
            tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return ""
    hours = (exp.timestamp() - now_ts) / 3600
    if hours <= 0:
        return ""
    # `\u23f3` because "21h" beside a position reads as its AGE as easily as
    # its expiry, and " left" does not fit the 44-column row (A-23). Not
    # `\u231b`, which `_EVENT_ICON` already uses for "expired". One form on
    # every surface that shows a countdown.
    return (f"\u23f3{hours / 24:.0f}d" if hours >= 48
            else f"\u23f3{hours:.0f}h")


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
        out.append(f"<b>{title}</b>"
                   + (" · % from spot" if title == "WAITING" else ""))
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
                # SAME FORMS AS THE AGENT BOOK. This is the no-agent-bot
                # fallback, so it renders the same facts on a different
                # surface — and SURFACES.md pins each of them to one shape.
                # Including WHERE the distance is measured from, which the
                # header now says once for the whole block: " to entry"
                # named the destination and left the reference implicit,
                # which is the B-14 defect in its other half.
                dd = (entry - spot) / spot * 100
                head += f"   {_pct_html(dd)}"
            left = _rel_time(c.get("horizon_expiry") or "", now_ts)
            rr = _card_rr(c)
            out.append(head)
            out.append(f"   TP {d(target)} \u00b7 SL {d(inv)}"
                       + (f" \u00b7 \u2192 +{rr:.1f}R" if rr is not None else "")
                       + (f" {left}" if left else ""))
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
    first review. Unescape it; never touch what is sent.

    EMPHASIS IS TRANSLATED, NOT STRIPPED. Removing `<b>` flattened the
    artefact, and both reviewers then filed "aucune phrase en gras" as a
    C-06 REGRESSION on both assets (2026-08-07, round 12) — against a
    message that has exactly one bold sentence and a test counting it. The
    same defect as the `&gt;` one, mirrored: a reviewer handed a format the
    reader never sees reports the format, not the product. Markdown is
    what this artefact is, so bold becomes bold.
    """
    import html
    out = re.sub(r"<b>(.*?)</b>", r"**\1**", text, flags=re.S)
    out = re.sub(r"<i>(.*?)</i>", r"*\1*", out, flags=re.S)
    return html.unescape(re.sub(r"</?(?:b|i|u|s|code|pre|blockquote"
                                r"(?: expandable)?)>", "", out))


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


def _relation(card: dict, entry: float, held: list,
              waiting: bool = True) -> str:
    """How a waiting order relates to what is already ON — the two things a
    book must never leave the reader to work out (panel 2026-08-07).

    CONFLICT: the order fills while the open position is still live — its
    entry sits STRICTLY inside that position's stop→target span — so
    triggering it means being long and short the same move. Both ENDS are
    excluded, and for the same reason: at its stop or at its target the
    position is closed at that very price, so what follows is a
    succession, not an overlap (found by `/code-review`, which caught the
    target end still counting as a conflict after the stop end stopped). Grok's "SHORT
    BTC 63,300 quasi au stop du LONG 64,000".
    SUCCESSION: opposite side, same asset, but BEYOND the open position's
    stop — the stop is hit first and the two are never carried together.
    Filed as a missing conflict on three rounds running (D-08 again in
    round 16, on a LONG 64,900 stopping at 64,000 against SHORTs waiting at
    63,300 and 62,500) — and the reviewers are right that the book said
    nothing, and wrong that it is a conflict. What it is, is an ORDER: the
    row says so instead of leaving the reader to work out why no flag.
    ADD-ON: an order on the SAME side sitting at an open position's
    TARGET, so it is the same trade continued, not a second one — Gemini's "le WAITING ETH LONG 1,955
    correspond exactement au Target du LONG actif".
    """
    # THE STRONGEST RELATION WINS, over ALL the open cards — never the
    # first one that matches. Returning from inside the loop let a
    # succession against one position hide a real CONFLICT with another
    # (two open shorts, a waiting long inside the second's stop→target
    # span, and the row printed `↷ after SL`) — which also dropped it from
    # EXPOSURE's count and silenced the emission alert. Found by
    # `/code-review`.
    asset = card.get("asset")
    found = set()
    for h in held:
        c = (h.get("card") or {})
        if c.get("asset") != asset:
            continue
        e = (c.get("entry_zone") or {}).get("min")
        inv, tgt = c.get("invalidation"), (c.get("targets") or [None])[0]
        if e is None:
            continue
        if c.get("direction") == card.get("direction"):
            pass
        elif (inv is not None and tgt is not None
              and entry != inv and entry != tgt
              and min(inv, tgt) < entry < max(inv, tgt)):
            # WITH WHAT (round-4 and round-5 reviews, three filings):
            # "conflict" alone is a flag the reader cannot act on. What it
            # DOES is stated once in the footer — the cards are
            # independent falsifiability instruments, so both resolve on
            # their own; there is no position to net.
            # No price: the open card it names is listed directly above,
            # and "⚠ vs LONG 64,900  ← next" together ran 52 characters
            # against a 44-column phone budget — and the two markers
            # co-occur by construction, since a conflicting order is the
            # nearest one.
            # `⚠ vs LONG` on a SHORT row, with the open LONG listed
            # directly above: one glyph, one meaning, and the counterparty
            # named. That is what makes the legend unnecessary.
            found.add(f"⚠ vs {(c.get('direction') or '?').upper()}")
        elif (waiting and inv is not None and inv != e
              and ((entry - inv) * (inv - e) >= 0 or entry == tgt)):
            # Beyond the stop, on the far side of it: this order can only
            # fill after that position is closed. Ten columns of the phone
            # budget to end a finding on its fourth round — and `SL` is
            # the word the row below already uses for that price.
            # WAITING ONLY. A card that has already FILLED is carried
            # right now, so "after SL" would state the opposite of the
            # truth on its own row while EXPOSURE says `2 open` two lines
            # above (found by `/code-review`).
            # AT the stop counts, and it is the purest case of all: an
            # order whose entry IS the open position's stop fills exactly
            # when that stop is hit. A strict `>` silently dropped it —
            # "succession ETH SHORT→ETH LONG (SL 1,882.5 = entrée) sans
            # marqueur relationnel", round 18, on the real book.
            found.add("↷ after SL")
        # SAME SIDE ONLY. "The same trade continued" is what an add-on
        # means — Gemini's "le WAITING ETH LONG 1,955 correspond exactement
        # au Target du LONG actif". An OPPOSITE order at that target is
        # the reverse: the position closes there and this one starts, a
        # succession. The check never looked at the direction, so it
        # outranked the succession marker on exactly that case.
        if (c.get("direction") == card.get("direction") and tgt is not None
                and abs(entry - tgt) / max(abs(tgt), 1e-9) < 0.001):
            found.add("↳ add-on")
    # A conflict outranks a succession, and a succession an add-on: the
    # reader needs the one that changes what happens, not the first match.
    for marker in ("⚠ vs LONG", "⚠ vs SHORT", "↳ add-on", "↷ after SL"):
        if marker in found:
            return marker
    return ""


def _agent_book(cards_path, spots: dict, now_ts: int, *,
                include_events: bool = True) -> str:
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
    # What changed — resolutions of the last 24h, placed after the
    # positions (see below): what is carried decides, what closed is
    # history.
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
    # The resolutions are the "what changed today" block — two floating
    # lines before the positions read as noise without a title (round-4
    # review, both voices). Named, and placed AFTER the positions: what
    # is carried decides, what closed is history, and the first reviewer
    # explicitly allowed either placement while the second asked for this
    # one (round-6).
    # The 24h resolutions belong to the DAILY surface. On the weekly they
    # would restate a week-old event next to a live book.
    today_block = (["<b>TODAY</b>"] + changed[:2] + [""]) \
        if (changed and include_events) else []

    live = [s for s in states.values() if s["status"] in ("open", "filled")]
    filled = [s for s in live if s["status"] == "filled"]

    def dist(s):
        c = s.get("card") or {}
        entry = (c.get("entry_zone") or {}).get("min")
        sp = spot_of(s)
        return abs(entry - sp) / sp if (entry and sp) else 9e9

    waiting = sorted((s for s in live if s["status"] != "filled"), key=dist)

    # NO SILENT CAP. The queue shows five, but EXPOSURE counts them all —
    # so a reader who added the visible ratios got 12.5R against a stated
    # 28.4R and called the total unverifiable, which it was (round 11).
    # Either the aggregate lies or the list says what it left out.
    # Counted on the cards the book can actually SHOW and EXPOSURE actually
    # SUMS — a card missing an entry, a target or a stop is skipped by both,
    # and counting it here would re-create the arithmetic this line exists
    # to close.
    countable = [w for w in waiting if _card_rr(w.get("card") or {}) is not None]
    shown_wait = waiting[:5]
    hidden = max(0, len(countable)
                 - len([w for w in shown_wait if w in countable]))
    # B-14, ON THE ARTEFACT THAT IS ACTUALLY REVIEWED. I closed it on the
    # HTML page in round 14 and the panel filed it again the next round,
    # because the reviewed dashboard is `{date}-dashboard.md` — the weekly
    # report with THIS book inside it. Two kinds of percentage travel in
    # these rows: a P&L measured from the FILL on what is carried, a
    # distance measured from SPOT on what is waiting, and a bare number
    # beside the other kind has two plausible anchors.
    # NAMED ONCE, IN THE BLOCK HEADER (Vincent, 2026-08-08). Per row it
    # costs 11 of the 44 columns a phone has — the budget that already
    # decided `TP`/`SL` over the words and cost the middot on the distance.
    # A block is one kind of row by construction, so the header is the
    # honest place: it says it once and every row under it inherits it.
    refs = {"IN POSITION": "% from fill", "WAITING": "% from spot"}
    for group, title in ((filled, "IN POSITION"), (shown_wait, "WAITING")):
        if not group:
            continue
        out.append(f"<b>{title}</b> · {refs[title]}")
        shown = 0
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
            # A forward-experiment card (intraday-2.x, e.g. the funding_fade
            # candidate — CLAUDE.md: "cards ride the agent bot with an
            # unmissable EXPLORATORY flag") must not blend into product
            # EXPOSURE at a glance: the emission-time send() already flags
            # it, but the book is a second surface the same fact has to
            # reach (weekly review, 2026-08-09 — currently latent, since no
            # arm is wired to publish a candidate yet, but the marker must
            # exist before one is).
            if (c.get("ruleset") or "").startswith("intraday-2."):
                head = "🧪 " + head
            if s["status"] == "filled":
                ref = s.get("entry_ref") or entry
                pnl = _unrealised(c, ref, sp) if sp else None
                if sp:
                    head += f" → {_fmt_px(sp, entry)}"
                if pnl:
                    # `-0.0R` is a rounding artefact, not a number — and
                    # `+0.0R` on a position that is DOWN is worse than the
                    # artefact it replaced. Zero wears no sign at all.
                    z = (lambda v, u: f"0.0{u}" if abs(v) < 0.05
                         else f"{v:+.1f}{u}")
                    head += f" ({z(pnl[0], '%')} · {z(pnl[1], 'R')})"
            elif sp:
                # A distance that rounds to `+0.0%` hides the very thing
                # the row exists for — how far the trigger is (round 10).
                # Under a tenth of a percent, print the tenths that are
                # actually there.
                # The signed number is its own separator, and the middot
                # cost the two columns the hundredths need: the worst row
                # (a near order, a conflict marker and the `next` flag at
                # once) is exactly at the phone budget.
                head += f" {_pct_html((entry - sp) / sp * 100)}"
            rel = _relation(c, entry, filled, waiting=title == "WAITING")
            if rel:
                head += f" {rel}"
            # Sorted by proximity since #126, but the reader still had to
            # compare percentages to find the next thing to happen
            # (round-4 and round-5). Name it.
            if title == "WAITING" and shown == 0:
                head += " ← next"
            shown += 1
            # ONE space of indent, not two: every column is spoken for.
            # `TP` / `SL`, not the words. BTC crossed into six figures and
            # the row carries four facts: at ` target 107,000 · stop
            # 103,000 · → +2.8R ⏳4d` it is 45 display columns against a
            # 44-column phone, with ORDINARY values — the words are where
            # the eight columns are. This is the TRADING layer, whose user
            # is the agent and whose native vocabulary this is; the brief
            # and its caption keep "target/stop", which is the reader's.
            detail = (f" TP {_fmt_px(target, entry)} · "
                      f"SL {_fmt_px(inv, entry)}")
            # R:R is the agent's own gate: a card below the 2.0 minimum is
            # flagged where it is READ, never silently dressed. Emission
            # itself stays frozen until the round-1 verdict (filtering is a
            # pre-registered comparison arm, not a UX fix).
            # BOTH tails are suspect (Vincent 2026-08-07): a ratio of 15.8 is
            # a target too far to be credible, exactly as a ratio of 0.1 is a
            # target too close to pay for the risk. Flagging is display; the
            # 2.0 minimum is the standing rule, named once in the footer.
            rr = _card_rr(c)
            if rr is not None:
                # `2.2R`, the same unit the EXPOSURE block uses — "R:R
                # 2.2" cost four characters the phone column needed once
                # the countdown became unconditional.
                # `2.2R` alone sat between two readings — the risk
                # carried or the gain aimed at (round 10). An arrow and a
                # sign settle it: this is what the card is going FOR.
                detail += f" · → +{rr:.1f}R"
            # On EVERY row or on none: shown on some orders only, it read
            # as an inconsistency rather than as information (round-5
            # review, both voices). Compact enough to keep the row inside
            # a phone column — the reason it was conditional before.
            exp = _ts_epoch(c.get("horizon_expiry") or "")
            if exp is not None and exp > now_ts:
                # "21h" beside a position could be its AGE as easily as
                # its expiry (round 10). The hourglass says which, and it
                # is the only form that says it inside a phone column:
                # " left" costs five characters the row does not have, and
                # a glyph everyone already reads needs no legend to earn
                # its place.
                # `⏳`, sand still falling — NOT `⌛`, which already means
                # "expired" in the TODAY block (`_EVENT_ICON`). A glyph that
                # means both "time left" and "time up" in one message is the
                # ambiguity A-23 was filed about, moved rather than fixed.
                left = (exp - now_ts) / 3600
                detail += (f" ⏳{left:.0f}h" if left < 48
                           else f" ⏳{left / 24:.0f}d")
            out.append(head)
            out.append(detail)
        if title == "WAITING" and hidden:
            # WITH THEIR NUMBERS. Naming the omission was not enough: the
            # reader still could not reconcile 12.5R of listed cards with a
            # stated +28.4R, and BOTH voices filed it again (A-38, round
            # 12, one of them citing the ID). The hidden rows carry what
            # the aggregate counts them for, so the arithmetic closes.
            rest = [w for w in countable if w not in shown_wait]
            gain = sum(_card_rr(w["card"]) for w in rest)
            out.append(f"+{hidden} more, further out \u00b7 "
                       f"risk {hidden}R \u2192 +{gain:.1f}R")
        out.append("")

    if not filled and not waiting:
        return ""
    out += today_block

    # 2. The cumulative record is a footer, not a headline (all three
    # vendors: "stats en bas", "record illisible"). The ⚠ threshold is
    # named there too — a reviewer read the flag as inconsistent because
    # nothing said what it meant (Gemini, 2026-08-07).
    # EXPOSURE, in the only unit this product has (Vincent's arbitration
    # 2026-08-07, on three findings across two reviewers all asking for
    # position size and total risk). There is no capital by design during
    # calibration, so euros would be a fiction — but a card IS one unit of
    # risk: it is defined by its stop, and every outcome is journalled in
    # R. So the book states what is engaged and what is at stake, honestly
    # and without inventing a euro: open cards cost 1R each if every stop
    # is hit, waiting cards would add theirs, and the upside is the sum of
    # the ratios actually on the table.
    # Only cards the book can actually SHOW: a card missing an entry, a
    # target or a stop is skipped by the loop above, and counting it here
    # would advertise exposure against an empty section. And ALL of them,
    # not the five that fit on screen — a truncated risk figure is worse
    # than none.
    def _shown(group):
        return [s for s in group if _card_rr(s.get("card") or {}) is not None]

    rows, printed = [], []
    for group, word in ((_shown(filled), "open"), (_shown(waiting), "waiting")):
        if not group:
            continue
        gain = sum(_card_rr(s["card"]) for s in group)
        # THE ARITHMETIC CLOSES ON THE PRINTED NUMBERS, not on the ones
        # behind them: the rows show `+2.2R` and `+16.6R`, so a total of
        # `+18.9R` — right to the cent, wrong on the page — invites
        # exactly the addition D-01 was filed for.
        printed.append(round(gain, 1))
        # ONE sign convention: risk is stated as risk, upside carries the
        # plus. "+3R if filled" next to "+7.5R more" read as two gains.
        # `risk N` / `target +N`: the label carries the meaning and the
        # sign carries nothing else. "+3R if filled" next to "+7.5R more"
        # read as two gains, and a phone column is 44 characters.
        # ENGAGED vs CONDITIONAL. "risk 7R" over a queue of orders that
        # may never fill reads as risk already taken (round 10) — which
        # is the one number a risk line must not overstate.
        risk = (f"risk {len(group)}R" if word == "open"
                else f"risk {len(group)}R if filled")
        # `→ +N R` is the same "what it is going for" arrow the card rows
        # carry, and it buys back the characters the condition costs.
        rows.append(f"{len(group)} {word} · {risk} → +{gain:.1f}R")
    if rows:
        # WHAT THE TOTAL HIDES. "+20.5R" with 15.8R of it on one card is an
        # aggregate that conceals its own distribution, and the reader
        # prices the book as diversified when it is one bet (round 15).
        # Named only when it is true — half the total on a single card —
        # and with both numbers, so the claim is checkable without
        # recomputing anything.
        gains = sorted((round(_card_rr(s["card"]), 1) for s in
                        _shown(filled) + _shown(waiting)), reverse=True)
        # 60%, not "more than half": two cards of 2.0R each are exactly
        # half and are not concentrated at all, so the honest line there is
        # no line. What the finding describes is DOMINANCE — 15.8R of a
        # 20.5R total, 77% on one card.
        if len(gains) > 1 and gains[0] >= 0.6 * sum(gains):
            # SAY WHAT THE TOTAL IS OF. "+15.8R of +22.7R" sums the open
            # cards and the waiting ones, and a line that does not say so
            # invites the reader to check it against one group and find
            # it wrong (round 20) — the same arithmetic-that-does-not-
            # close defect D-01 was filed for.
            scope = ("open + waiting" if _shown(filled) and _shown(waiting)
                     else "open" if _shown(filled) else "waiting")
            rows.append(f"Top card +{gains[0]:.1f}R of +{sum(printed):.1f}R "
                        f"{scope}")
        # A CONFLICT IS AN EXPOSURE FACT, not only a row marker. `⚠ vs
        # LONG` states it per order; the block that answers "what am I
        # carrying" said nothing, so a reviewer read one open LONG and two
        # waiting SHORTs as three independent bets (round 15). What it
        # MEANS is unchanged and stated in the footer — the cards resolve
        # independently, there is no capital to net — but the reader is no
        # longer left to derive the count from the rows.
        # COUNTED ON THE ROWS THE READER CAN CHECK. `⚠ vs LONG` renders
        # on the five orders the queue shows, so counting the hidden ones
        # too would state a number the book cannot account for — the
        # A-38 unverifiable-aggregate class, which is what this line
        # exists to avoid rather than to repeat.
        clash = sum(1 for w in _shown(shown_wait)
                    if _relation(w["card"],
                                 (w["card"].get("entry_zone") or {}).get("min"),
                                 filled).startswith("⚠"))
        if clash:
            rows.append(f"{clash} waiting opposite an open card")
        # The spot prices come FIRST: every distance in the book is
        # measured against them and they were nowhere on the message
        # ("distances invérifiables", round-5 review).
        px_line = " · ".join(f"{a} {_fmt_px(s, s)}"
                             for a, s in sorted(spots.items()))
        # At the very top: the one line that answers "what am I carrying"
        # before anything else. Short rows, not one wide one — a phone
        # column is 44 characters.
        out[:0] = ["<b>EXPOSURE</b>"] + rows + [px_line, ""]

    foot = []
    # WHAT THE FLAGS MEAN, once. Both were filed as unactionable three
    # rounds running, and both have the same honest answer: nothing is
    # executed. A card is a falsifiability instrument, not a position —
    # two opposite cards resolve independently because there is no
    # capital to net, and an out-of-band ratio stays in the book because
    # EMISSION is frozen until the round-1 verdict (filtering is one of
    # the pre-registered comparison arms, not a UX fix).
    # NO LEGEND. Vincent, 2026-08-07: *"a-t-on vraiment besoin de cette
    # légende à chaque fois ?"* — and the honest answer is that a legend
    # is the symptom of a symbol that does not say what it means. `⚠`
    # carried TWO meanings, which is exactly why it needed explaining:
    # "opposite to an open card" (actionable — the reader is looking at
    # two cards that contradict) and "R:R outside 2-8" (not actionable —
    # nothing is filtered, emission is frozen until the round-1 verdict).
    # The first now says `⚠ opposite LONG` and explains itself. The
    # second is gone from the daily book: the ratio is printed on the row
    # for anyone who wants it, and EMISSION QUALITY is a weekly-dashboard
    # question, not something to re-read every morning with no action
    # attached to it.
    # "\u26a0 vs LONG sans r\u00e8gle de r\u00e9solution \u2014 hedge ou fermeture ?" comes
    # back every round, and it is NOT a legend question: nothing is
    # executed during calibration, so there is no resolution rule to
    # state. A clause saying so would be a legend for the one marker
    # Vincent ruled must speak for itself (A-21). Refused in the register,
    # and stated in the reviewers' brief so it stops costing a slot.
    # The RECORD is an events-surface footer. On the dashboard the AGENT
    # section already carries W/L per cohort — and it applies the intraday
    # count restart, which this total does not, so the two lines could
    # never add up (D-01, "record 6W/16L ≠ somme des produits").
    resolved = [s for s in states.values()
                if s.get("r") is not None and s["status"] != "no_fill"]
    if include_events and len(resolved) >= 3:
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
               "no_fill": "⚪", "scratched": "➖"}


def _excursion_line(status, mfe, mae, partial: bool = False,
                    be: bool = False, mgmt: "dict | None" = None) -> str:
    """One deterministic sentence on HOW the trade went — the cause→result
    link Grok's UX review found missing (2026-08-02). Excursions only, no
    invented narrative. A managed break-even exit (swing-2.0 partial or
    swing-2.2 BE-only) tells ITS story: the stop that was hit sat at
    entry, not at the invalidation — "reversed all the way to the stop"
    would misstate every one of them."""
    if mfe is None or mae is None:
        return ""
    if status == "scratched":
        # Constants from the CARD's hashed management rule, never
        # hardcoded twins: a grid promotion (48→72h, +0.5→+0.4R) must not
        # leave the reader-facing story stating the old rule.
        m = mgmt or {}
        return (f"{m.get('scratch_hours', 48)}h without a "
                f"{m.get('interval', '15m')} close at "
                f"+{m.get('scratch_min_r', 0.5):g}R (MFE {mfe:+.2f}R) — "
                "the time scratch cut the round-trip.")
    if status == "invalidated":
        if partial:
            return (f"Advanced {mfe:+.2f}R — 50% banked at the partial, "
                    "the rest exited at break-even.")
        if be:
            return (f"Advanced {mfe:+.2f}R — the stop had moved to "
                    "break-even and the pullback filled it.")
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
                    "expired": "expired", "no_fill": "expired, no fill",
                    "scratched": "time scratch"}.get(
                ev.get("status"), ev.get("status", ""))
            partial = bool(ev.get("partial_ts"))
            be = bool(ev.get("be_exit"))
            if partial and ev.get("status") == "invalidated":
                # The stop that filled was the break-even stop, not the
                # invalidation — a red "SL hit" beside a positive R read
                # as a contradiction (swing-2.0 management).
                icon, what = "➖", "BE exit after the partial"
            elif be and ev.get("status") == "invalidated":
                # swing-2.2 BE-only: same logic, no partial was taken.
                icon, what = "➖", "BE exit (stop had moved to entry)"
            if ev.get("drift_cap_exceeded"):
                what = "no fill — runaway close beyond the drift cap"
            r = ev.get("r")
            lines = [f"{icon} Card {head} — {what}"
                     + (f" · {r:+.2f}R" if r is not None else "") + "."]
            exc = _excursion_line(ev.get("status"), ev.get("mfe_r"),
                                  ev.get("mae_r"), partial=partial, be=be,
                                  mgmt=card.get("management"))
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


def _eth_witness_reason(asset: str, card_tf: str, state,
                        briefs_dir, date: str) -> "str | None":
    """swing-2.2 correlated-exposure guard (§7): ETH swing cards route to
    the witness arm SYSTEMATICALLY while the 20-period BTC/ETH daily-return
    correlation exceeds 0.85. Unavailable correlation (no same-day BTC
    state cache, short series) is witness-side — the pre-registered bias
    is toward the cap, never a silent pass. The asset gate sits OUTSIDE
    the try: an exception must degrade to witness for ETH only — never
    route a BTC product card (review 2026-08-09)."""
    if asset != "ETH" or card_tf != "swing":
        return None
    try:
        from openinterests.cards.emit import btc_eth_corr20
        from openinterests.cards.ruleset import ETH_CORR_MAX, active_swing_ruleset
        if active_swing_ruleset(f"{date}T00:00:00Z") != "swing-2.2":
            return None
        btc_path = Path(briefs_dir) / f"{date}-BTC.state.json"
        corr = None
        if btc_path.exists():
            corr = btc_eth_corr20(
                state, json.loads(btc_path.read_text(encoding="utf-8")))
        if corr is None:
            return "ETH witness: BTC/ETH correlation unavailable"
        if corr > ETH_CORR_MAX:
            return f"ETH witness: BTC/ETH 20d corr {corr:.2f} > {ETH_CORR_MAX}"
        return None
    except Exception:  # noqa: BLE001 — the guard must never block emission
        return "ETH witness: BTC/ETH correlation unavailable"


def _emit_retriggers(cards_path, filtered_path,
                     poster=None, now_ts: int = 0) -> int:
    """swing-2.2 re-trigger, WITNESS-FIRST (§3 demoted by §7): a product
    card stopped at BREAK-EVEN (never at the invalidation) leaves the plan
    armed — one virtual re-entry card per parent, same levels, parent's
    expiry, journaled in the filtered arm with `retrigger_of`/`plan_id`
    lineage so the readout reports R per PLAN alongside R per card.
    Forbidden when the regime has flipped to ranging (consistency with the
    emission filter, judged on a fresh HL 4h fetch). Its first 20 triggers
    stay virtual; product entry only on an EV-positive review at that N,
    with its own kill criterion (R per plan < R per lone card → dead).

    IDEMPOTENT FROM JOURNAL STATE (review 2026-08-09): the pass re-derives
    childless BE exits from the cards journal every run — a crash between
    the resolver's be_exit write and this pass loses nothing; the next run
    heals it (bounded naturally by the parent-expiry check)."""
    from openinterests.cards import journal as cards_journal
    from openinterests.cards.emit import regime_from_candles_4h
    from openinterests.cards.resolver import fetch_hl_candles
    from openinterests.cards.schema import new_card_id, parse_iso

    events = cards_journal.load_events(cards_path)
    be_exits = [ev for ev in events
                if ev.get("event") == "resolved" and ev.get("be_exit")]
    if not be_exits:
        return 0
    states = cards_journal.cards_state(events)
    f_events = cards_journal.load_events(filtered_path)
    already = {e.get("retrigger_of") for e in f_events if e.get("retrigger_of")}
    n = 0
    for ev in be_exits:
        parent = (states.get(ev.get("card_id")) or {}).get("card") or {}
        if not (parent.get("ruleset") or "").startswith("swing-2.2"):
            continue
        if parent["card_id"] in already:
            continue  # max one re-entry per parent
        expiry = parse_iso(parent["horizon_expiry"]).timestamp()
        if expiry - now_ts < 900:
            continue  # not even one 15m candle left before the plan dies
        try:
            candles = fetch_hl_candles(parent["asset"], "4h",
                                       (now_ts - 25 * 86400) * 1000,
                                       now_ts * 1000, poster=poster)
        except Exception:  # noqa: BLE001
            candles = []
        regime = regime_from_candles_4h(candles)
        if regime == "ranging":
            print(f"re-trigger suppressed ({parent['asset']}): regime "
                  "flipped to ranging since the parent")
            continue
        child = {**parent, "card_id": new_card_id(), "created_at": _iso(now_ts)}
        cards_journal.emit_raw(
            child, _iso(now_ts), filtered_path,
            reason="re-trigger witness (parent BE exit)",
            extra={"retrigger_of": parent["card_id"],
                   "plan_id": parent["card_id"]})
        already.add(parent["card_id"])
        n += 1
        print(f"re-trigger witness card emitted ({parent['asset']}, "
              f"plan {parent['card_id'][:8]})")
    return n


def _agent_events(cards_path, date: str, spots: dict,
                  seen: "set | None" = None) -> tuple:
    """What HAPPENED to the book today — nothing else.

    The resolutions already have their own channel (`_notify_card_events`
    sends a post-mortem per card, which is the thing that teaches). What
    had no channel was the OTHER event: a card emitted today that
    contradicts one already carried. It used to be a `⚠` marker inside the
    daily state message, re-announced every morning whether or not
    anything had changed — a state fact wearing an event's clothes.

    Returns ("", set()) on a quiet day, and a quiet day sends nothing at
    all. `seen` carries the card ids already announced: a conflict is an
    event about a CARD, so it is announced once and never again — the
    06:30 pass, the 13:00 pass and any manual re-run share a UTC date, and
    keying on the rendered text would also re-fire when the 13:00 run
    prices BTC alone.
    """
    try:
        from openinterests.cards import journal as cards_journal
        states = cards_journal.cards_state(
            cards_journal.load_events(cards_path))
    except Exception:  # noqa: BLE001 — never blocks the run
        return "", set()
    seen = seen or set()
    states = {k: s for k, s in states.items()
              if (s.get("card") or {}).get("asset") in (spots or {})}
    held = [s for s in states.values() if s["status"] == "filled"]
    out, fresh = [], set()
    for cid, s in states.items():
        c = s.get("card") or {}
        if cid in seen or s["status"] != "open" \
                or not str(c.get("created_at", "")).startswith(date):
            continue
        entry = (c.get("entry_zone") or {}).get("min")
        if entry is None:
            continue
        rel = _relation(c, entry, held)
        if not rel.startswith("⚠"):
            continue
        arrow = "▲" if c.get("direction") == "long" else "▼"
        fresh.add(cid)
        out.append(f"{arrow} New {(c.get('direction') or '?').upper()} "
                   f"{c.get('asset', '?')} {_fmt_px(entry, entry)} "
                   f"{rel} already carried.")
    if out:
        # WHAT IT DOES, once and only when the marker is on screen: the
        # question ("hedge or close?") was filed four rounds running, and
        # the honest answer is that nothing is executed — two opposite
        # cards resolve independently because there is no capital to net.
        out.append("Both resolve on their own — nothing is netted.")
    return "\n".join(out), fresh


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
            target = (c.get("targets") or [None])[0]
            # The chart draws a POSITION, so a waiting card needs its whole
            # geometry too — without it the pending box cannot be drawn and
            # a waiting-only book shipped a bare candle chart.
            if entry is not None and target is not None \
                    and c.get("invalidation") is not None:
                out.append({"direction": c.get("direction"), "entry": entry,
                            "target": target, "stop": c.get("invalidation"),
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
                # The chart draws a POSITION, not a line: TradingView's
                # long/short tool needs the whole trade — entry, target,
                # stop — so the geometry travels with the card.
                out.append({"direction": card.get("direction"),
                            "entry": (card.get("entry_zone") or {}).get("min"),
                            "target": (card.get("targets") or [None])[0],
                            "stop": card.get("invalidation"),
                            "ts": st.get("filled_ts")})
        return out
    except Exception:  # noqa: BLE001
        return []


def _book_chart_cards(cards_path, spots: dict) -> dict:
    """The book's cards, in the book's own order, ONE PER CHART.

    Vincent, 2026-08-08: *"si trop compliqué d'avoir plusieurs trades sur
    un seul, alors peut-être envisager 1 chart par trade ?"* — and he is
    right about where the complexity comes from. Packing N trades into one
    picture is what produced the cells, the shrinking pill, the three-card
    cap, the label truncation and V-89, and half of V-85 with them: two
    cards can only print the same price twice if they share a frame.

    Nothing is lost, because the PORTFOLIO view was never in the image.
    EXPOSURE, the conflicts, `↷ after SL`, the totals in R — the text book
    answers "am I carrying two correlated bets". The picture answers "what
    does this trade look like", one question per card.

    ONE QUEUE, ACROSS ASSETS, exactly like `_agent_book`: what is carried
    first, then the five nearest orders whichever asset they belong to.
    Capping five PER ASSET published seven pictures under a text listing
    five and saying `+2 more, further out` — an invariant contradicted on
    the same page (found by `/code-review`).
    """
    out, waiting = {a: [] for a in spots}, []
    for asset, spot in spots.items():
        for tf in ("swing", "intraday"):
            for c in (_filled_cards(cards_path, asset, tf)
                      + _live_entries(cards_path, asset, tf)):
                if not all(c.get(k) is not None
                           for k in ("entry", "target", "stop")):
                    continue
                c = dict(c, asset=asset)
                if c.get("waiting"):
                    d = (abs(c["entry"] - spot) / spot if spot else 9e9)
                    waiting.append((d, asset, c))
                else:
                    out[asset].append(c)
    for _, asset, c in sorted(waiting, key=lambda t: t[0])[:5]:
        out[asset].append(c)
    return {a: v for a, v in out.items() if v}


def _card_label(c: dict, scale: float) -> str:
    """How a single-card chart names itself — the pill's own words, so the
    caption and the picture cannot drift."""
    from openinterests.renderers.plan_chart import _fmt_px
    return (("WAITING " if c.get("waiting") else "IN ")
            + _fmt_px(float(c["entry"]), scale))


def _write_x_post(read, state, out_path) -> None:
    """X-ready one-post version (reader review via Grok 2026-08-10):
    deterministic twin of the Decision Box, persisted as {stem}-x.md next
    to the brief — nothing publishes it (journal private during
    calibration; copy-paste is the delivery). Best-effort: never blocks
    the brief."""
    try:
        from openinterests.renderers.long_form import render_x_post
        x_post = render_x_post(read, state)
        if x_post:
            out_path.with_name(out_path.stem + "-x.md").write_text(
                x_post, encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        print(f"x-post render failed ({type(e).__name__}); continuing")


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
            caption = (plan_caption(read, state) if variant == "brief"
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


def _research_state() -> "list | None":
    """The research state rows for the dashboard (docs/
    RESEARCH-INTEGRITY.md §4). Best-effort like every other dashboard
    input: `analysis/` is not importable from every checkout, and a page
    that fails because a research module moved would be worse than a
    page without the block.

    Its own justification is the CDO's round-1 finding — "un registre
    qu'on ne lit pas régresse en silence" — which is precisely how a
    field disappeared from an aggregate for two passes."""
    try:
        import sys
        analysis = Path(__file__).resolve().parent.parent / "analysis"
        if str(analysis) not in sys.path:
            sys.path.insert(0, str(analysis))
        import research_state
        return research_state.rows() or None
    except Exception:  # noqa: BLE001
        return None


#: (libellé, suffixe de nom de fichier) pour les trois lectures
#: dominicales. Dans l'ordre où un lecteur voudrait les voir : le cycle
#: complet d'abord, puis pourquoi la sélection est ce qu'elle est,
#: puis les indices par axe qui pourraient la faire bouger.
_CYCLE_ARTEFACTS = (
    ("Étape 7 — lecture du cycle", "stage7"),
    ("Recensement de la sélection (étape 4)", "selection"),
    ("Calibration par axe (exploratoire)", "calibration"),
)


def _cycle_reports(briefs_dir) -> "list | None":
    """[(libellé, date, texte)] du DERNIER fichier de chaque artefact
    dominical — lu verbatim, jamais recalculé (même doctrine que la
    roadmap : une lecture rejoue le rapport scellé, elle ne le
    réimplémente pas). Vincent, 2026-08-16 : « il manque surtout un
    moyen de suivi. Tracking des étapes ». Best-effort comme tout
    intrant du dashboard : un rapport absent (pas encore dimanche) ou
    illisible coûte une ligne, jamais la page.
    """
    # Pas de try/except autour de la boucle (constat [Q1/Q5] du gate :
    # un except qui ne peut jamais s'exécuter laisse croire à une
    # protection qui ne joue aucun rôle) : `glob` sur un dossier absent
    # rend un itérable vide, il ne lève pas. La seule opération qui
    # peut échouer est la LECTURE, gardée ci-dessous.
    out = []
    d = Path(briefs_dir)
    for label, suffix in _CYCLE_ARTEFACTS:
        files = sorted(d.glob(f"*-{suffix}.md"))
        if not files:
            continue
        latest = files[-1]
        date = latest.name[: -(len(suffix) + 4)].rstrip("-")
        try:
            text = latest.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            # CONSTAT [Q2] DU GATE QA : un fichier mal encodé (BOM,
            # écriture partielle) faisait remonter l'exception jusqu'à
            # `_write_dashboard` en entier — « illisible coûte une
            # ligne » était faux pour ce cas précis, elle coûtait la
            # page. Un artefact ne bloque plus les deux autres.
            continue
        out.append((label, date, text))
    return out or None


def _roadmap_status() -> "str | None":
    """The Statut section of docs/GALAXY-ROADMAP.md — the plan's single
    source of truth, rendered verbatim on the dashboard so "où on en
    est" is answerable at the URL, any time. Best-effort."""
    try:
        text = (Path(__file__).resolve().parent.parent
                / "docs" / "GALAXY-ROADMAP.md").read_text(encoding="utf-8")
        _, _, tail = text.partition("## Statut")
        _, _, tail = tail.partition("\n")
        body = tail.split("\n## ")[0].strip()
        return body or None
    except Exception:  # noqa: BLE001
        return None


def _ruleset_changelog(n: int = 5) -> list:
    """First line of each of the last `n` docs/RULESET.md changelog
    entries — the dashboard's "what changed and when" (360 plan §B.4).
    Best-effort: an unreadable file renders no section, never an error."""
    try:
        text = (Path(__file__).resolve().parent.parent
                / "docs" / "RULESET.md").read_text(encoding="utf-8")
        _, _, tail = text.partition("## Changelog")
        out = []
        for ln in tail.splitlines():
            if ln.startswith("- "):
                if len(out) >= n:
                    break
                out.append(ln[2:].strip())
            elif out and ln.startswith("  ") and not out[-1].endswith("…"):
                out[-1] += "…"
        return out
    except Exception:  # noqa: BLE001
        return []


def _write_dashboard(ctx: dict, cards_path, *, metrics_path, outcomes_path,
                     shadow_path, now_ts: int, public_dir=None,
                     briefs_dir=None, health_line: "str | None" = None,
                     shadow_banner: "str | None" = None,
                     ) -> "Path | None":
    """Write the state page. EVERY run, not only Friday.

    Vincent, 2026-08-08: the state half lives on a page, not in a message —
    it has no cadence during calibration, because no capital moves, and a
    page is read when the reader wants it. Writing it daily costs nothing
    and removes the one accepted cost of the previous arbitration: no view
    of the open cards between Fridays.

    Best-effort at every step: the dashboard never blocks a product.
    """
    if not ctx:
        # A run where every asset aborted on missing data has NOTHING to
        # say about the state — and replacing the page with "Rien en cours"
        # while cards are open is worse than leaving yesterday's, which is
        # at least true of a moment.
        print("dashboard left as it was (no asset priced this run)")
        return None
    try:
        from openinterests.dashboard import render_dashboard
        from openinterests.cards import journal as cards_journal
        # `/var/www/openinterests` on the VPS (outside $HOME, so serving it
        # relaxes nothing in there); otherwise a sibling of the briefs dir,
        # which in a test is the tmp tree and never the real home.
        pub = Path(public_dir or (Path(briefs_dir).parent / "public"
                                  if briefs_dir else "/var/www/openinterests"))
        pub.mkdir(parents=True, exist_ok=True)
        states = list(cards_journal.cards_state(
            cards_journal.load_events(cards_path)).values())
        spots = {a: c["spot"] for a, c in (ctx or {}).items() if c.get("spot")}
        # The SAME deterministic report the Friday message sends, verbatim —
        # a second implementation of those numbers is the twin-drift defect
        # this project keeps paying for.
        report = weekly_report.build_report(
            metrics_path=metrics_path, outcomes_path=outcomes_path,
            cards_path=cards_path, shadow_path=shadow_path,
            health_line=health_line,
            # WITH the book, like the Friday message: "verbatim" has to be
            # true of the arguments too, or the page and the message state
            # the same section differently.
            book=(_agent_book(cards_path, spots, now_ts,
                              include_events=False).splitlines()
                  if spots else None),
            now_ts=now_ts)
        # THE PAGE DRAWS ITS OWN. Copying `{date}-{ASSET}.agent.png` could
        # never work: that file is written inside the Friday-only weekly
        # send, which runs AFTER this — so the chart list was empty every
        # day of the week, silently.
        charts, shots = [], []
        book_charts = _book_chart_cards(cards_path, spots)
        for asset, c in sorted((ctx or {}).items()):
            if c.get("read") is None or not c.get("out"):
                continue
            # ONE CHART PER CARD (Vincent, 2026-08-08). A page stacks them
            # at full width; packing them into one frame is what produced
            # every collision finding the book charts ever collected.
            for i, card in enumerate(book_charts.get(asset) or []):
                png = pub / f"{asset}.agent{i}.png"
                try:
                    from openinterests.renderers.plan_chart import (
                        plan_chart_html)
                    doc = plan_chart_html(c["state"], c["read"],
                                          filled=[card], variant="agent")
                    if doc:
                        shots.append((doc, png))
                        charts.append((png.name, f"Livre · {asset} · "
                                       + _card_label(card, c.get("spot")
                                                     or card["entry"])))
                except Exception as e:  # noqa: BLE001 — a chart never blocks
                    print(f"dashboard chart failed for {asset} "
                          f"({type(e).__name__})")
        # ONE BROWSER for the whole page. A launch per card turned a page
        # written on every run into a dozen Chromium starts — and a chart
        # that fails drops its own row rather than the others.
        if shots:
            from openinterests.renderers.plan_chart import screenshot_many
            screenshot_many(shots)
            charts = [(n, lb) for n, lb in charts if (pub / n).exists()]
        fpath = _filtered_path(cards_path)
        filtered_states = (list(cards_journal.cards_state(
            cards_journal.load_events(fpath)).values())
            if fpath.exists() else [])
        html = render_dashboard(states=states, spots=spots, report=report,
                                charts=charts, now_ts=now_ts,
                                filtered_states=filtered_states,
                                changelog=_ruleset_changelog(),
                                roadmap=_roadmap_status(),
                                research=_research_state(),
                                cycle_reports=_cycle_reports(briefs_dir)
                                if briefs_dir else None,
                                shadow_banner=shadow_banner)
        (pub / "index.html").write_text(html, encoding="utf-8")
        print(f"dashboard written ({len(states)} card(s), {len(charts)} chart(s))")
        return pub / "index.html"
    except Exception as e:  # noqa: BLE001 — never blocks a product
        print(f"dashboard not written ({type(e).__name__}); continuing")
        return None


def _maybe_send_weekly(token, chat_id, telegram_send, now_ts, *,
                       metrics_path, outcomes_path,
                       cards_path, shadow_path=None, env,
                       spots: "dict | None" = None,
                       ctx: "dict | None" = None,
                       cards_path_for_chart=None, send_photo=None,
                       briefs_dir=None, health_line=None) -> None:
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
            shadow_path=shadow_path,
            health_line=health_line if health_line is not None
            else _health_summary(),
            book=(_agent_book(cards_path, spots or {}, now_ts,
                              include_events=False).splitlines()
                  if spots else None),
            now_ts=now_ts)
        telegram_send(token, chat_id, text)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(today, encoding="utf-8")
        print("weekly report sent")
        # PERSISTED, like every other product: the dashboard now carries
        # the trading agent's whole state half, and a reader-facing surface
        # with no review instrument is the gap the guardrails forbid.
        if briefs_dir is not None:
            try:
                Path(briefs_dir).mkdir(parents=True, exist_ok=True)
                _persist_first(Path(briefs_dir) / f"{today}-dashboard.md",
                               _as_read(text))
            except OSError as e:
                print(f"dashboard not saved ({type(e).__name__})")
        # THE BOOK'S PICTURE rides the dashboard now, one per asset that
        # has something to show. It used to go out daily on the agent bot,
        # which is the notification channel: a chart of what is carried is
        # state, and state has no deadline while no capital moves.
        # THE CHART FOLLOWS ITS TEXT. Two halves of one artefact in two
        # different chats is the split the product decision did not ask
        # for: the dashboard goes out on the default bot, so its picture
        # does too.
        # BOTH cohorts, and ONE queue across assets — the same set the
        # text book above lists, so the pictures and the rows can never
        # contradict each other about what is carried.
        book_charts = _book_chart_cards(cards_path_for_chart, spots or {})
        for asset, c in sorted((ctx or {}).items()):
            if c.get("read") is None:
                continue
            # ONE PICTURE PER CARD, in the book's order — what is carried
            # first, then the nearest orders. The portfolio view is in the
            # TEXT above (exposure, conflicts, totals); a picture answers
            # "what does this trade look like", which is one question per
            # card and was never answerable for three at once.
            cards = book_charts.get(asset) or []
            for i, card in enumerate(cards):
                # A REAL PER-CARD PATH. `c["out"]` is the brief's `.md`,
                # so replacing ".png" in it changed nothing and every card
                # overwrote one `{date}-{ASSET}.agent.png` — the panel's
                # own glob then reviewed an arbitrary one (found by
                # `/code-review`).
                base = Path(c["out"])
                out = base.with_name(base.stem + f".{i}" + base.suffix)
                try:
                    _send_plan_chart(c["state"], c["read"], token, chat_id,
                                     send_photo, out, filled=[card],
                                     variant="agent",
                                     caption=f"{asset} · "
                                     + _card_label(card, c.get("spot")
                                                   or card["entry"])
                                     + f" · {i + 1}/{len(cards)}")
                except Exception as e:  # noqa: BLE001 — never blocks the report
                    print(f"weekly book chart failed ({type(e).__name__})")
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

    # LE SHADOW EST POSÉ ICI, UNE FOIS (Vincent 2026-08-15, « Ok avec A »
    # sur la recommandation unanime du comex). L'enveloppe remplace la
    # fonction d'envoi elle-même : aucun des ~15 sites d'appel n'a de
    # condition à porter, donc aucun ne peut la manquer — et un envoi
    # ajouté demain est couvert sans que personne y pense. La coupure est
    # par DESTINATION : le bot BRIEF se tait, le bot AGENT continue,
    # parce que ce sont les faits de mesure et que le comex demande
    # précisément qu'ils restent visibles.
    if shadow.is_shadow(env):
        # LE CALCUL VIT DANS `shadow`, PAS ICI. En ligne, aucun test ne
        # pouvait l'exercer avec les vraies fonctions de résolution —
        # et c'est ainsi qu'un shadow armé pouvait ne rien couper du
        # tout sur une configuration à un seul bot (constat [Q1/Q6] du
        # gate). `wrap_send` refuse désormais de tourner dans ce cas
        # plutôt que de publier ce qu'il prétend taire.
        muted = shadow.brief_tokens(env, assets,
                                    asset_creds=_asset_creds,
                                    agent_creds=_agent_creds)
        # AUCUN `return` ICI. La première version arrêtait le run entier
        # quand rien n'était coupable — donc plus aucune carte émise ni
        # résolue, ce qui contredisait la promesse même du shadow
        # (constat [Q2] du gate). `wrap_send` coupe tout dans ce cas et
        # le dit ; le pipeline continue.
        telegram_send = shadow.wrap_send(telegram_send, env,
                                         muted_tokens=muted)
        # LE CHART DU PLAN A SA PROPRE FONCTION D'ENVOI, DONC SA PROPRE
        # ENVELOPPE (revue hebdo 2026-08-23) : `wrap_send` ne couvrait
        # que `telegram_send`, si bien que `_send_plan_chart` envoyait
        # encore l'image (légende entrée/cible/invalidation) sur le bot
        # BRIEF à chaque check-in et resend, texte muet ou pas.
        send_photo = shadow.wrap_send_photo(send_photo, env,
                                            muted_tokens=muted)
        print(f"[shadow] {shadow.BANNER}")
        print(f"[shadow] {shadow.EXIT_CONDITION}")

    # Setup-card resolver (SPEC §5): once per run — the journal spans all
    # assets and resolution is deterministic over candle history.
    # at_signal cards (the 2.x scan's, resolved on Binance — the venue
    # their replays used) are never the pipeline's to resolve: the HL
    # fetcher must not touch them (RULESET.md venue clause). Keyed on the
    # management SEMANTICS so a version bump cannot silently re-expose
    # them (review 2026-08-09).
    def not_scan(c):
        # x-setups-1.0 aussi : ces cartes se résolvent sur les bougies
        # Binance 5m locales du scan (la venue de leur whitelist), jamais
        # sur le fetcher HL du pipeline — même clause de venue que les
        # cartes at_signal, portée par le ruleset.
        return ((c.get("management") or {}).get("entry") != "at_signal"
                and c.get("ruleset") != X_SETUPS_RULESET)
    try:
        new_events: list = []
        n_ev = cards_resolver.run_resolver(cards_path, poster=poster,
                                           now_ts=now_ts, events_out=new_events,
                                           card_filter=not_scan)
        if n_ev:
            print(f"cards: {n_ev} resolution event(s)")
            _notify_card_events(new_events, cards_path, env, telegram_send,
                                poster=poster, now_ts=now_ts)
    except Exception as e:  # noqa: BLE001
        print(f"card resolver failed ({type(e).__name__}); continuing")

    # Re-trigger witness pass (swing-2.2 §3, demoted to witness-first §7):
    # a BE stop-out leaves the plan armed — ONE virtual re-entry card per
    # parent, in the filtered arm, unless the regime flipped to ranging.
    # Journal-derived and idempotent: runs every run, heals missed passes.
    try:
        _emit_retriggers(cards_path, _filtered_path(cards_path),
                         poster=poster, now_ts=now_ts)
    except Exception as e:  # noqa: BLE001
        print(f"re-trigger pass failed ({type(e).__name__}); continuing")

    # Shadow control cohort (docs/SHADOW-CARDS.md): resolved silently — no
    # notifications, never published; read at round boundaries only.
    try:
        n_sh = cards_resolver.run_resolver(shadow_path, poster=poster, now_ts=now_ts)
        if n_sh:
            print(f"shadow cards: {n_sh} resolution event(s)")
    except Exception as e:  # noqa: BLE001
        print(f"shadow resolver failed ({type(e).__name__}); continuing")

    # Filtered arm (ruleset swing-2.0): resolved silently, same machinery —
    # the emission filter's counterfactual. Never published, never notified.
    try:
        fpath = _filtered_path(cards_path)
        if fpath.exists():
            n_f = cards_resolver.run_resolver(fpath, poster=poster,
                                              now_ts=now_ts,
                                              card_filter=not_scan)
            if n_f:
                print(f"filtered cards: {n_f} resolution event(s)")
    except Exception as e:  # noqa: BLE001
        print(f"filtered resolver failed ({type(e).__name__}); continuing")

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

    # EVENTS ONLY (Vincent, 2026-08-07, arbitrating a split the reviewers had
    # been fighting over for four rounds): the trading-agent bot fires when
    # something HAPPENED — a card resolved, a conflict appeared. What is
    # CARRIED has no deadline during calibration, because no capital moves,
    # so it lives in the weekly dashboard, which already existed for it.
    # Quiet day, no message: one reviewer scored the merged version as a
    # notification and found it bloated, the other as a dashboard and found
    # it under-instrumented — both right, about two different products.
    spots = {a: c["spot"] for a, c in agent_spots.items()}
    # ONCE PER CARD, ever. The 06:30 pass, the 13:00 pass and any manual
    # re-run share a UTC date, so the same conflict went out three times —
    # and a notification that repeats itself is the thing a reader learns
    # to ignore. Keyed on the CARD, not on the rendered text: the 13:00 run
    # prices BTC alone, so the text differs while the event is the same.
    announced = Path(outcomes_path).parent / "agent_events_seen.txt"
    try:
        seen = set(announced.read_text(encoding="utf-8").split())
    except OSError:
        seen = set()
    events, fresh = _agent_events(cards_path, date, spots, seen)
    if events:
        digest = "<b>Trading agent</b>\n\n" + events
        try:
            ag_token, ag_chat = _agent_creds(env, assets[0])
            telegram_send(ag_token, ag_chat, digest)
        except Exception as e:  # noqa: BLE001 — never blocks the run
            print(f"agent digest send failed ({type(e).__name__})")
        try:
            # AFTER the send, like the weekly's marker: written first, a
            # failed delivery would suppress the event permanently and
            # never persist the artefact for the panel either.
            announced.parent.mkdir(parents=True, exist_ok=True)
            announced.write_text("\n".join(sorted(seen | fresh)),
                                 encoding="utf-8")
        except OSError as e:
            print(f"agent events marker not saved ({type(e).__name__})")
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

    # ONCE. `_health_summary` spawns health_check.py; computing it in the
    # page AND in the weekly ran it twice every Friday and once on every
    # check-in day, for one line of text.
    health_line = _health_summary()
    _write_dashboard(agent_spots, cards_path, metrics_path=metrics_path,
                     outcomes_path=outcomes_path, shadow_path=shadow_path,
                     now_ts=now_ts, briefs_dir=briefs_dir,
                     health_line=health_line,
                     shadow_banner=(shadow.BANNER if shadow.is_shadow(env)
                                    else None),
                     public_dir=env.get("OI_PUBLIC_DIR"))
    _maybe_send_weekly(token, chat_id, telegram_send, now_ts,
                       metrics_path=metrics_path,
                       outcomes_path=outcomes_path, cards_path=cards_path,
                       shadow_path=shadow_path, env=env, spots=spots,
                       ctx=agent_spots, cards_path_for_chart=cards_path,
                       send_photo=send_photo, briefs_dir=briefs_dir,
                       health_line=health_line)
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
        spot = (state.get("structure") or {}).get("spot_usd")
        # THE CHART IS STATE, so it travels with the state: the book's
        # picture answers "what am I carrying", which is the dashboard's
        # question, not the notification's (Vincent 2026-08-07). What is
        # collected here is what the weekly needs to DRAW it — the daily
        # run is the only place the state and the read exist together.
        if agent_out is not None and spot:
            agent_out[asset] = {"spot": spot, "state": state,
                                "read": read_for_chart, "tf": card_tf,
                                "out": out_path}
        # The COLLECTION is unconditional: the dashboard goes out on the
        # default bot, so gating it on the agent bot's token silently cost
        # the weekly its EXPOSURE block, its book rows and its chart on any
        # install without one.
        if agent_out is not None or not env.get("OI_TG_TOKEN_AGENT"):
            return
        note = _cards_note(cards_path, timeframe=card_tf, asset=asset,
                           spot=spot, include_live=True, now_ts=now_ts)
        if not note.strip():
            return
        try:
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
            # The cached path IS the format-iteration loop — the X twin
            # must re-render here too or a resend ships a stale one.
            _write_x_post(cached_read, state, out_path)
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
            except Exception as e:  # noqa: BLE001
                print(f"telegram send failed ({type(e).__name__}); brief saved")
            # OUTSIDE the send try, like the fresh path: this call COLLECTS
            # the asset's state for the book and its chart, and a Telegram
            # hiccup must not delete another product's input.
            _send_agent_note(cached_read)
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

    # LE CRAN ZÉRO DU SHADOW (Vincent, 2026-08-16 : « je veux qu'on
    # passe à zéro à moins que ça empêche de faire tourner l'agent de
    # trading »). Le shadow coupait la PUBLICATION ; la génération, le
    # judge et les panels continuaient de payer pour des briefs sans
    # destinataire. Le garde vit ICI, au seuil de la génération — même
    # emplacement que le plafond budget — donc il couvre tous les
    # appelants du pipeline : le run de 06:30, le 13:00 intraday et la
    # régénération de nuit d'event_check. Tout ce qui précède a déjà
    # tourné et coûte 0 $ : état assemblé, market_history archivée,
    # cartes résolues, suivi des niveaux. Le book du dashboard garde son
    # entrée via le plan de référence, comme un jour de check-in.
    if shadow.zero_cost(env):
        standing = levels_tracker.latest_prior_read(
            briefs_dir, date, asset=asset, include_today=True)
        standing_read = None
        if standing is not None:
            try:
                standing_read = read_from_dict(standing)
            except Exception as e:  # noqa: BLE001 — le book ne bloque jamais
                # Trace obligatoire (constat [Q3] du gate) : un plan de
                # référence illisible prive le dashboard de son book, et
                # avalé sans un mot il resterait invisible derrière un
                # run rapporté réussi.
                print(f"shadow zéro : plan de référence illisible "
                      f"({type(e).__name__}) — book du dashboard sans "
                      f"entrée pour {asset}")
        _send_agent_note(standing_read)
        append_metrics({
            "ts": ts, "date": date, "asset": asset,
            "run_id": f"{date}-{asset}-shadow0", "product": product,
            "judge_accuracy": None, "judge_recipe": None,
            "judge_voice": None,
            "passed": True, "lint_pass": True, "cost_usd": 0.0,
            "attempts": 0, "blocks_present": present,
            "gaps": len(gap_list), "shadow_zero": True,
        }, path=metrics_path)
        print(f"{asset}: shadow zéro — pas de génération, pas de judge, "
              f"pas de panel ; cost=$0.0000")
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

    # LE PLAFOND JOURNALIER (Vincent, 2026-08-14 : « capper à 2 »). Le cap
    # par run existait déjà — une génération, une reprise. Ce qui manquait
    # est le cap par JOUR : le run suivant repartait à zéro, et le 14 août
    # un actif a payé quatre générations en six heures pour zéro brief.
    budget_path = gen_budget.path_beside(metrics_path)
    ok_budget, why_budget = gen_budget.allowed(date, asset, product,
                                               budget_path)
    if not ok_budget:
        note = (f"⚠️ OpenInterests {asset} — pas de brief : {why_budget}. "
                "Le plafond protège le budget ; les check-ins, la "
                "résolution des cartes et le dashboard continuent.")
        try:
            telegram_send(token, chat_id, note)
        except Exception:                    # noqa: BLE001
            pass
        append_metrics({
            "ts": ts, "date": date, "asset": asset, "run_id": f"{date}-{asset}",
            "product": product,
            "judge_accuracy": None, "judge_recipe": None, "judge_voice": None,
            "passed": False, "lint_pass": False, "cost_usd": 0.0, "attempts": 0,
            "blocks_present": _blocks_present(state),
            "gaps": len(state.get("_gaps") or []),
            "aborted": "gen-budget-exhausted",
        }, path=metrics_path)
        print(f"{asset}: BUDGET STOP — {why_budget}")
        return

    try:
        result, gen_cost = _generate()
        gen_budget.charge(date, asset, product, path=budget_path)
        total_cost = gen_cost
        if not result.ok:
            result, gen_cost2 = _generate()  # retry once, fresh
            gen_budget.charge(date, asset, product, path=budget_path)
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
        # LA VIOLATION ENTRE DANS LE JOURNAL. Elle n'y était pas : la ligne
        # de métriques disait `passed: False` et rien d'autre, donc le seul
        # endroit où la CAUSE existait était cron.log — un fichier que rien
        # ne sauvegarde et que personne ne relit. « Comprendre pourquoi il y
        # a des erreurs » (Vincent, 2026-08-14) demandait d'abord de les
        # écrire quelque part de durable.
        klass = gate_failure_class(result.violations)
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
            "gate_violation": first[:300],
            "gate_class": klass,
            "gate_violations_n": len(result.violations or []),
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
    _write_x_post(read, state, out_path)

    # Setup cards (SPEC §8.2): derived deterministically from the gated read,
    # validated, hashed and journaled. A bad card never blocks the narrative.
    try:
        n_cards, card_errors = cards_emit.emit_cards(
            read, brief_md, GEN_MODEL, cards_path, ts, state=state,
            filtered_path=_filtered_path(cards_path),
            witness_reason=_eth_witness_reason(asset, card_tf, state,
                                               briefs_dir, date))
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
    except Exception as e:  # noqa: BLE001
        print(f"telegram send failed ({type(e).__name__}); brief saved, metrics logged")
    # OUTSIDE that try: this call is what COLLECTS the asset's state for the
    # book and its chart, and a Telegram hiccup on the brief would otherwise
    # suppress the conflict event permanently — events fire on the card's
    # creation date only — and, on a Friday, the whole book with it.
    _send_agent_note(read)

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
