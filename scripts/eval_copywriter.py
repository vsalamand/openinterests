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


def main(argv=None) -> int:
    import anthropic

    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print("usage: eval_copywriter.py <state.json>")
        return 2
    state_path = args[0]
    state = json.loads(Path(state_path).read_text(encoding="utf-8"))
    client = anthropic.Anthropic()

    system_blocks, user_text = build_prompts_for(state, state_path)
    result = generate_read(state, state_path, client=client,
                           system_blocks=system_blocks, user_text=user_text)
    print(f"generate: ok={result.ok} attempts={result.attempts}")
    if not result.ok:
        for v in result.violations:
            print("  -", v)
        return 1

    gold = load_read(REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json")
    verdict = judge_read(result.read, state, gold, client=client)
    print(f"judge: accuracy={verdict.accuracy} recipe={verdict.recipe} voice={verdict.voice} "
          f"pass={verdict_passed(verdict)}")
    print("notes:", verdict.notes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
