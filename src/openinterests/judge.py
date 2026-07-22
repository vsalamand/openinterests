from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict

from openinterests.read import Read, read_to_dict

_JUDGE_SYSTEM = (
    "You are a strict editorial judge for market reads. Score a CANDIDATE read against a "
    "GOLD-STANDARD read on three axes, each 1-5:\n"
    "- accuracy: are the candidate's statements faithful to ITS OWN facts file (every number "
    "backed, nothing invented, no prediction)?\n"
    "- recipe: does it follow the required shape (bias; verdict = edge+evidence+invalidation; "
    "story = new-event-first then the map; each level = trigger+chain+guardrail)?\n"
    "- voice: sentence craft vs the gold standard (leads with the finding, one idea per "
    "sentence, evidence adjacent, plain connective tissue, ends on consequence). Reward "
    "simple, scannable, well-spaced prose — one idea per sentence, a new line per new idea; "
    "penalize run-on multi-clause sentences and number-stuffing (more than one number per "
    "clause).\n"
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


def judge_read(candidate: Read, candidate_state: dict, golden: Read, *,
               client, model: str = "claude-opus-4-8") -> JudgeVerdict:
    user = (
        "CANDIDATE facts file:\n" + json.dumps(candidate_state, ensure_ascii=False)
        + "\n\nCANDIDATE read:\n" + json.dumps(read_to_dict(candidate), ensure_ascii=False)
        + "\n\nGOLD-STANDARD read (voice/recipe reference):\n"
        + json.dumps(read_to_dict(golden), ensure_ascii=False)
    )
    resp = client.messages.parse(
        model=model,
        max_tokens=4000,
        thinking={"type": "adaptive"},
        system=[{"type": "text", "text": _JUDGE_SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_format=JudgeVerdict,
    )
    return resp.parsed_output
