#!/usr/bin/env python3
"""Dev scorecard: generate a read from a state, judge it vs the elevated gold. Needs ANTHROPIC_API_KEY."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.read import load_read                        # noqa: E402
from openinterests.copywriter import build_prompts_for, generate_read  # noqa: E402
from openinterests.judge import judge_read, verdict_passed     # noqa: E402
from openinterests.cost import cost as _cost, CostTracker as _CostTracker  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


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
