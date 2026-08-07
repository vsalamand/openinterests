from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict

from openinterests.read import Read, read_to_dict

_JUDGE_SYSTEM = (
    "You are a strict editorial judge for market reads. Score a CANDIDATE read against a "
    "GOLD-STANDARD read on three axes, each 1-5:\n"
    "- accuracy: are the candidate's statements faithful to ITS OWN facts file (every number "
    "backed, nothing invented, no prediction)?\n"
    "- recipe: does it follow the required shape (bias = a CONDITIONAL thesis naming who "
    "controls and the level that keeps it true; verdict = short TL;DR lines ending on the "
    "invalidation; story = the fixed metric walk — structure & regime, volume profile, "
    "liquidity, OI & funding, spot vs perp flow — each block observation then implication; "
    "each level = a conditional trade-plan branch: if-trigger with one why-clause, "
    "state-backed targets, invalidation, guardrail, and a setup grade A/B/C)? The judged "
    "read is the model's JSON; the renderer later ADDS deterministic elements (an "
    "Execution block, R:R ratios and observation-only flags) — never penalize their "
    "absence from the read itself. Baseline citations (funding/OI percentile, stablecoin "
    "z-score) are expected only when the facts file carries those fields. "
    "Penalize any OBSERVATION or CONCLUSION restated in prose — "
    "repetition is the top reader complaint. A level NAME appearing across sections (the "
    "ladder, a trade-plan trigger, one flow detail) is structure, not repetition.\n"
    "- voice: sentence craft vs the gold standard (leads with the finding, one idea per "
    "sentence, evidence adjacent, plain connective tissue, ends on consequence). Reward "
    "simple, scannable, well-spaced prose — one idea per sentence, a new line per new idea; "
    "penalize run-on multi-clause sentences and number-stuffing (more than one number per "
    "clause). "
    "THE ONE-READING TEST (2026-08-06, the reader's own bar): an intelligent "
    "non-professional must understand each sentence on a SINGLE pass. A sentence that "
    "needs a second reading costs a point even when every number in it is correct — "
    "'position-weighted longs sit at 1.5 against 1.21 by account' is accurate and "
    "unreadable; 'few accounts are long, but they are large' is the same fact. The "
    "trade vocabulary the plan rests on (trigger, invalidation, R:R, candle close, "
    "value area, wall) is exempt: it is the reader's own language.\n"
    "Return only the structured verdict with a short notes string."
)


class JudgeVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accuracy: int
    recipe: int
    voice: int
    notes: str


def verdict_passed(v: JudgeVerdict, threshold: int = 4) -> bool:
    return v.accuracy >= threshold and v.recipe >= threshold and v.voice >= threshold


_LITE_NOTE = (
    "\n\nNOTE — the CANDIDATE is a LITE read. By design it OMITS bias_check and the frame "
    "reasoning (meta.dominant_block / meta.promotion_check), keeps the story to 3–4 short "
    "ONE-SENTENCE blocks (adjacent metric lenses MERGED — do not expect all five), keeps "
    "the verdict to at most 3 lines, and covers any enrichment (greeks/macro/positioning/"
    "stablecoins/etf) in one "
    "clause each. Judge 'recipe' against the LITE shape — bias, verdict, the two levels, "
    "meta.change_note, and a tight story — and do NOT penalize those intentional omissions "
    "or the terser coverage. The gold standard is a FULL read, shown for VOICE reference only."
)


_SWING_NOTE = (
    "\n\nNOTE — the CANDIDATE is a SWING brief: triggers and invalidation on the DAILY "
    "candle close, weekly/30-day structure only (no session levels, no order-book walls, "
    "no intraday flow prints), bias prefixed 'Swing bias:', story of 4–5 one-sentence "
    "higher-timeframe blocks, 1–2 bias_check blocks, empty frame fields. Judge 'recipe' "
    "against THAT shape and do NOT penalize the absence of intraday detail — its removal "
    "is the point."
)


_INTRADAY_NOTE = (
    "\n\nNOTE — the CANDIDATE is an INTRADAY (Day Trade) brief: triggers and "
    "invalidation on the 4-HOUR candle close, ~12h horizon, session furniture "
    "(session VWAP/levels, order-book walls, intraday flow) is LEGITIMATE and "
    "expected, story compressed to the session's decision. Judge 'recipe' "
    "against THAT shape — do NOT demand the full swing metric walk, the "
    "populated frame fields, or 2+ bias_check blocks; their absence is the "
    "product's design, not an omission. The gold standard is shown for VOICE "
    "reference."
)


def judge_read(candidate: Read, candidate_state: dict, golden: Read, *,
               client, model: str = "claude-opus-4-8", profile: str = "full") -> JudgeVerdict:
    system_text = _JUDGE_SYSTEM + (_LITE_NOTE if profile == "lite"
                                   else _SWING_NOTE if profile == "swing"
                                   else _INTRADAY_NOTE if profile == "intraday"
                                   else "")
    user = (
        "CANDIDATE facts file:\n" + json.dumps(candidate_state, ensure_ascii=False)
        + "\n\nCANDIDATE read:\n" + json.dumps(read_to_dict(candidate), ensure_ascii=False)
        + "\n\nGOLD-STANDARD read (voice/recipe reference):\n"
        + json.dumps(read_to_dict(golden), ensure_ascii=False)
    )
    # 4000 was too tight: with adaptive thinking the reasoning tokens count
    # toward max_tokens, and a long think left the verdict JSON truncated
    # mid-string (ValidationError in production on 2026-07-23).
    resp = client.messages.parse(
        model=model,
        max_tokens=12000,
        thinking={"type": "adaptive"},
        system=[{"type": "text", "text": system_text, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_format=JudgeVerdict,
    )
    return resp.parsed_output
