import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"


def _load_module():
    spec = importlib.util.spec_from_file_location("eval_copywriter", REPO / "scripts" / "eval_copywriter.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_build_prompts_for_assembles_cached_system_and_user():
    mod = _load_module()
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
    system_blocks, user_text = mod.build_prompts_for(state, str(FIX / "2026-07-16-1228Z-state.json"))
    assert system_blocks[-1].get("cache_control")           # cached prefix
    assert "structure.vp_week.poc = 64100" in user_text     # pointer index present
    assert "auction-market" in user_text
