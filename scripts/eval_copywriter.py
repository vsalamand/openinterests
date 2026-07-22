#!/usr/bin/env python3
"""Dev scorecard: generate a read from a state, judge it vs the elevated gold. Needs ANTHROPIC_API_KEY."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.read import load_read                        # noqa: E402
from openinterests.pointer_index import flatten_state           # noqa: E402
from openinterests.prompt import (                              # noqa: E402
    build_system_prompt, build_user_prompt, format_pointer_index,
)
from openinterests.copywriter import generate_read             # noqa: E402
from openinterests.judge import judge_read, verdict_passed     # noqa: E402

REPO = Path(__file__).resolve().parent.parent
LEXICON = (REPO / "docs" / "LEXICON.md").read_text(encoding="utf-8")
RUBRIC = (REPO / "docs" / "voice-rubric.md").read_text(encoding="utf-8")
EXEMPLAR_STATE = (REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")
EXEMPLAR_READ = (REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json").read_text(encoding="utf-8")


def build_prompts_for(state: dict, state_path: str):
    system_blocks = build_system_prompt(LEXICON, RUBRIC, EXEMPLAR_STATE, EXEMPLAR_READ)
    index_text = format_pointer_index(flatten_state(state))
    user_text = build_user_prompt(
        json.dumps(state, ensure_ascii=False), index_text,
        asset="BTC", cadence="daily-pre-asia", lens="auction-market",
    )
    return system_blocks, user_text


# Opus 4.8 rates ($/1M tokens): input, cache-write (1.25x), cache-read (0.1x), output.
_RATES = (5.0, 6.25, 0.5, 25.0)


def _cost(usages) -> float:
    total = 0.0
    for u in usages:
        ci = getattr(u, "cache_creation_input_tokens", 0) or 0
        cr = getattr(u, "cache_read_input_tokens", 0) or 0
        total += (u.input_tokens * _RATES[0] + ci * _RATES[1]
                  + cr * _RATES[2] + u.output_tokens * _RATES[3]) / 1e6
    return total


class _CostTracker:
    """Wraps an Anthropic client, recording each call's usage for cost accounting."""
    def __init__(self, real):
        self._real, self.usages = real, []

    def __getattr__(self, name):
        return getattr(self._real, name)

    @property
    def messages(self):
        outer = self

        class _M:
            def parse(self, **kw):
                r = outer._real.messages.parse(**kw); outer.usages.append(r.usage); return r

            def create(self, **kw):
                r = outer._real.messages.create(**kw); outer.usages.append(r.usage); return r
        return _M()


def main(argv=None) -> int:
    import anthropic

    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print("usage: eval_copywriter.py <state.json>")
        return 2
    state_path = args[0]
    state = json.loads(Path(state_path).read_text(encoding="utf-8"))
    client = _CostTracker(anthropic.Anthropic())

    system_blocks, user_text = build_prompts_for(state, state_path)
    g0 = len(client.usages)
    result = generate_read(state, state_path, client=client,
                           system_blocks=system_blocks, user_text=user_text)
    gen_cost = _cost(client.usages[g0:])
    print(f"generate: ok={result.ok} attempts={result.attempts}  cost=${gen_cost:.4f}/read")
    if not result.ok:
        for v in result.violations:
            print("  -", v)
        return 1

    gold = load_read(REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json")
    j0 = len(client.usages)
    verdict = judge_read(result.read, state, gold, client=client)
    judge_cost = _cost(client.usages[j0:])
    print(f"judge: accuracy={verdict.accuracy} recipe={verdict.recipe} voice={verdict.voice} "
          f"pass={verdict_passed(verdict)}  cost=${judge_cost:.4f} (dev-only)")
    print("notes:", verdict.notes)
    print(f"\n>>> per-read production cost (generation only): ${gen_cost:.4f}  (~${gen_cost*30:.2f}/mo at 1/day)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
