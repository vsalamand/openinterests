import importlib.util
import json
import os
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"

pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY"),
    reason="live copywriter test needs ANTHROPIC_API_KEY (opt-in)",
)


def _eval_mod():
    spec = importlib.util.spec_from_file_location("eval_copywriter", REPO / "scripts" / "eval_copywriter.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_live_generate_passes_gates():
    import anthropic
    from openinterests.copywriter import generate_read

    state_path = str(FIX / "2026-07-16-1228Z-state.json")
    state = json.loads(Path(state_path).read_text(encoding="utf-8"))
    system_blocks, user_text = _eval_mod().build_prompts_for(state, state_path)

    result = generate_read(state, state_path, client=anthropic.Anthropic(),
                           system_blocks=system_blocks, user_text=user_text)
    assert result.ok, result.violations
