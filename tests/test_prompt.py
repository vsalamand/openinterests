from openinterests.prompt import (
    RECIPE, SCHEMA_GUIDE, ROLE, WORD_RULES, LITE_OVERRIDE,
    format_pointer_index, build_system_prompt, build_user_prompt, build_repair_message,
)


def test_lite_profile_appends_override_full_does_not():
    lite = "".join(b["text"] for b in build_system_prompt("L", "R", "{}", "{}", profile="lite"))
    assert "OMIT bias_check" in lite
    assert LITE_OVERRIDE in lite
    # full (explicit) and default carry no lite override
    full = "".join(b["text"] for b in build_system_prompt("L", "R", "{}", "{}", profile="full"))
    default = "".join(b["text"] for b in build_system_prompt("L", "R", "{}", "{}"))
    assert "OMIT bias_check" not in full
    assert LITE_OVERRIDE not in full
    assert "OMIT bias_check" not in default
    assert LITE_OVERRIDE not in default


def test_word_rules_surface_the_bare_close_lint_trap():
    # The copywriter must be told the mechanical bans the lint enforces, or it
    # produces bare 'close' and burns money on failed self-repair.
    blocks = build_system_prompt("LEX", "RUB", "{}", "{}")
    joined = "".join(b["text"] for b in blocks)
    assert WORD_RULES in joined
    assert "candle close" in WORD_RULES
    assert "closes" in WORD_RULES and "closed" in WORD_RULES


def test_repair_message_names_the_close_fix():
    m = build_repair_message(["[close] bare «closes»: say «4-hour candle close»"])
    assert "candle close" in m


def test_system_prompt_has_single_trailing_cache_breakpoint():
    blocks = build_system_prompt("LEXICON-TEXT", "RUBRIC-TEXT", '{"s": 1}', '{"r": 2}')
    assert isinstance(blocks, list) and blocks
    caches = [i for i, b in enumerate(blocks) if b.get("cache_control")]
    assert caches == [len(blocks) - 1], "exactly one cache_control, on the last block"
    joined = "".join(b["text"] for b in blocks)
    for needle in (ROLE, RECIPE, SCHEMA_GUIDE, "LEXICON-TEXT", "RUBRIC-TEXT", '{"s": 1}', '{"r": 2}'):
        assert needle in joined


def test_format_pointer_index_lists_paths():
    txt = format_pointer_index({"a.b": 1, "c": 2.5})
    assert "a.b = 1" in txt and "c = 2.5" in txt


def test_user_prompt_carries_state_index_and_directive():
    u = build_user_prompt('{"ts": "x"}', "a.b = 1", "BTC", "daily-pre-asia", "auction-market")
    assert '{"ts": "x"}' in u and "a.b = 1" in u
    assert "BTC" in u and "daily-pre-asia" in u and "auction-market" in u


def test_repair_message_lists_violations():
    m = build_repair_message(["[provenance] bad", "[reconcile] worse"])
    assert "[provenance] bad" in m and "[reconcile] worse" in m
    assert "keep everything else" in m.lower()


def test_recipe_teaches_bias_check_and_frame_reasoning():
    assert "bias_check" in RECIPE
    assert "at least 2 counter-arguments" in RECIPE
    assert "meta.dominant_block" in RECIPE
    assert "meta.promotion_check" in RECIPE


def test_schema_guide_lists_bias_check_block():
    assert "bias_check:[Block]" in SCHEMA_GUIDE


def test_schema_guide_lists_change_note_in_meta():
    assert "change_note" in SCHEMA_GUIDE


def test_recipe_carries_etf_conditional_instruction():
    assert "`etf`" in RECIPE
    low = RECIPE.lower()
    assert "etf net flow" in low
    assert "not scored" in low
    # honesty: never invent a number when the flow is not scored
    assert "never invent a number" in low
    # present in the assembled system prompt too
    blocks = build_system_prompt("LEX", "RUB", "{}", "{}")
    joined = "".join(b["text"] for b in blocks)
    assert "ETF net flow" in joined


def test_recipe_carries_change_note_and_voice_contract():
    assert "meta.change_note" in RECIPE
    low = RECIPE.lower()
    assert "simple sentences" in low
    assert "one idea per sentence" in low
    assert "start each new idea on a new line" in low
    assert "keep it tight" in low


def test_copywriter_view_strips_chart_series_and_buckets():
    # The copywriter never narrates chart series / VP buckets — stripping them
    # keeps the facts + pointer index small (the main per-call cost driver).
    from openinterests.copywriter import copywriter_view
    state = {
        "series": {"candles_4h": [{"t": 1, "o": 2}], "avwap": {"from_swing_low": [1, 2]}},
        "structure": {"vp_week": {"poc": 64100, "vah": 66100, "val": 63700,
                                  "buckets": [{"price": 64000, "vol": 9}]}},
        "perps": {"oi_btc": 100000},
    }
    v = copywriter_view(state)
    assert "series" not in v                          # chart series gone
    assert "buckets" not in v["structure"]["vp_week"]  # VP histogram gone
    assert v["structure"]["vp_week"]["poc"] == 64100   # scalars kept
    assert v["perps"]["oi_btc"] == 100000              # other blocks untouched
    assert "series" in state                            # original not mutated
