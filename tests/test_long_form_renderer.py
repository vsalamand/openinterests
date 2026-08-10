from __future__ import annotations
from pathlib import Path

from openinterests.read import load_read
from openinterests.renderers.long_form import render_long_form

FIX = Path(__file__).resolve().parent / "fixtures"


def test_renders_required_sections_and_content():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    assert md.startswith("# Edge Brief · BTC · Jul 16, 2026, 12:28 UTC (8:28am ET)")
    assert "## Bias: Balance into the print, map unchanged" in md
    assert "### Flow & structure" in md
    assert "### Trade plan" in md
    assert "<summary>Under the hood — full data</summary>" in md
    # verdict is the airy TL;DR (plain lines, no bold blob)
    assert "The auction spent the morning balancing" in md
    # trade-plan branch heads, verbatim shape
    # Every distance states its reference (panel 2026-08-07): the head
    # measures from SPOT, the risk/target line from the TRIGGER, and both
    # used to be bare percentages the reader read as an inconsistency.
    assert "**↑ Bullish · 65,450 (+2.0% from spot)**" in md
    assert "**↓ Bearish · 63,700 (-0.7% from spot)**" in md

    # change_note lives in the appendix now, not the narrative
    assert "**What changed.** Open interest trimmed 3.1% in 24h" in md
    assert md.index("<!-- FULL-DATA-TABLE -->") < md.index("**What changed.**")
    # footer carries lexicon version + state path (lint requirement)
    assert "Lexicon v0.6" in md
    assert "data/2026-07-16-1228Z-state.json" in md
    assert md.endswith("\n") and not md.endswith("\n\n")


def test_render_is_deterministic():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert render_long_form(read) == render_long_form(read)


def test_levels_render_before_the_story():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    assert md.index("### Trade plan") < md.index("### Flow & structure")


def test_story_is_visible_not_collapsed():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    # The story heading is a plain visible heading, not inside a <details>
    story_i = md.index("### Flow & structure")
    # v2: the story lives INSIDE the collapsed appendix (one tap away on
    # Telegram); the visible narrative is the Decision Box + verdict.
    assert md.index('<details class="appendix">') < story_i


def test_bias_check_and_data_are_collapsed():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert len(read.bias_check) >= 2
    md = render_long_form(read)
    # v2: the bias check is flattened inside the collapsed appendix (a
    # nested <details> would break the Telegram blockquote conversion).
    assert '<details class="appendix">' in md
    assert "**Bias check**" in md
    assert md.index('<details class="appendix">') < md.index("**Bias check**")
    assert "<details>\n<summary>Under the hood — full data</summary>" in md
    # bias-check content lives inside the appendix
    assert "The bear case: centralized funding still reads rich" in md
    # bias check comes AFTER the flow section, inside the appendix
    assert md.index("### Flow & structure") < md.index("**Bias check**")


def test_story_blocks_each_their_own_spaced_paragraph():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    b0, b1 = read.story[0].prose, read.story[1].prose
    # the two story blocks are separated by a blank line (own paragraphs)
    assert f"{b0}\n\n{b1}" in md


def test_bias_check_blocks_each_their_own_spaced_paragraph():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    b0, b1 = read.bias_check[0].prose, read.bias_check[1].prose
    assert f"{b0}\n\n{b1}" in md


def test_single_full_data_sentinel_before_the_table():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    # with state, the table renders after the sentinel
    import json
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
    md = render_long_form(read, state)
    assert md.count("<!-- FULL-DATA-TABLE -->") == 1
    assert md.index("<!-- FULL-DATA-TABLE -->") < md.index("### Full data")
    # frame line sits BELOW the sentinel — it's part of the excluded appendix,
    # so its IV/GEX/POC acronyms are never lint-scanned.
    assert md.index("<!-- FULL-DATA-TABLE -->") < md.index("**Frame.**")


def test_sentinel_present_even_when_state_is_none():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)  # state None
    assert md.count("<!-- FULL-DATA-TABLE -->") == 1
    assert "### Full data" not in md  # no false table claim


def test_frame_line_renders_inside_under_the_hood():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    assert "**Frame.**" in md
    assert "Auction-market holds: balance at the weekly POC" in md
    assert md.index("<summary>Under the hood — full data</summary>") < md.index("**Frame.**")


def test_empty_dominant_block_omits_frame_line():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    read.meta.dominant_block = ""  # lite leaves it empty
    md = render_long_form(read)
    assert "**Frame.**" not in md


def test_nonempty_dominant_block_renders_frame_line():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert read.meta.dominant_block.strip()  # fixture has it set
    md = render_long_form(read)
    assert "**Frame.**" in md


def test_empty_bias_check_renders_no_details_block():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    read.bias_check = []
    md = render_long_form(read)
    assert "<summary>Bias check</summary>" not in md




import re as _re


def _has_row(text, price, label, pct=None, note=None):
    pat = _re.escape(price) + r"\s+" + _re.escape(label)
    if pct is not None:
        pat += r"\s+\(" + _re.escape(pct) + r"%\)"
    if note is not None:
        pat += r".*" + _re.escape(note)
    return _re.search(pat, text) is not None

def _fixture_state():
    import json
    return json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))


def test_key_levels_ladder_opens_the_brief_with_spot():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read, _fixture_state())
    assert "### Key levels" in md
    # spot is prominent (bold) and the ladder sits before the bias headline
    assert "**Spot 64,146**" in md
    assert md.index("## Bias: Balance into the print") < md.index("### Key levels")
    # hierarchy headers + named levels with a %-distance shown once, aligned
    assert "Resistance" in md and "Support" in md
    assert _has_row(md, "65,400", "weekly value-area high", "+2.0")
    # a non-trigger level hugging spot (weekly POC at -0.1%) is filtered as noise
    assert "weekly point of control" not in md.split("### Key levels")[1].split("\n\n")[0]
    assert _has_row(md, "63,400", "weekly value-area low", "-1.2")


def test_key_levels_ladder_includes_the_read_triggers():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read, _fixture_state())
    # fixture triggers match no named level -> rendered as their own rows
    # Mobile format 2026-08-06: triggers carry a ▲/▼ prefix, own rows read
    # "plan trigger"; the old "← up trigger" suffix pushed rows past the
    # phone <pre> width.
    assert "▲ 65,450 plan trigger (+2.0%)" in md
    assert "▼ 63,700 plan trigger (-0.7%)" in md


def test_key_levels_trigger_annotated_in_place_when_it_matches_a_level():
    from openinterests.renderers.long_form import render_key_levels
    from openinterests.read import load_read as _lr
    read = _lr(FIX / "2026-07-16-1228Z-read.json")
    read.levels[0].trigger.value = 65400  # == weekly VAH
    lines = render_key_levels(_fixture_state(), read)
    joined = "\n".join(lines)
    assert "▲ 65,400 weekly value-area high (+2.0%)" in joined
    # annotated in place: no duplicate 65,400 row (the down trigger keeps
    # its own row — it matches no named level)
    assert joined.count("65,400") == 1


def test_key_levels_ladder_sorted_descending():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read, _fixture_state())
    ladder = md.split("### Key levels", 1)[1].split("\n\n", 1)[0]
    prices = [float(p.replace(",", ""))
              for p in _re.findall(r"^\s*([\d,]+)  ", ladder, _re.M)]
    assert prices == sorted(prices, reverse=True)


def test_key_levels_ladder_absent_without_state_keeps_spot_display():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)  # no state
    assert "### Key levels" not in md
    # fallback: the validity line still carries the LLM's spot display
    assert "Spot $64,146 (Binance)." in md


def test_spot_display_dropped_from_validity_when_ladder_present():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read, _fixture_state())
    assert "Spot $64,146 (Binance)." not in md  # spot lives in the ladder now


def test_key_levels_ladder_dedupes_near_identical_levels():
    from openinterests.renderers.long_form import render_key_levels
    state = {"structure": {
        "spot_usd": 64000,
        "vp_week": {"vah": 65400, "poc": 64100, "val": 63400},
        "pdh": 65420,  # within 0.15% of the weekly VAH -> deduped away
    }}
    lines = render_key_levels(state)
    joined = "\n".join(lines)
    assert "weekly value-area high" in joined
    assert "prior day high" not in joined


def test_key_levels_ladder_caps_per_side():
    from openinterests.renderers.long_form import render_key_levels
    lines = render_key_levels(_fixture_state())
    rows = [l for l in lines if _re.match(r"\s*[\d,]+\s\s", l)]
    above = lines[lines.index("Resistance") + 1:lines.index("Support")]
    assert len(above) <= 4 and len(rows) <= 8


def test_key_levels_gamma_flip_and_walls_when_present():
    from openinterests.renderers.long_form import render_key_levels
    state = {
        "structure": {"spot_usd": 64000,
                      "vp_week": {"vah": 65400, "poc": 64100, "val": 63400}},
        "options": {"flip_display": 63000},
        "orderbook": {"top_bid_wall_price": 63500, "top_ask_wall_price": 66000},
        "series": {"avwap": {"from_swing_low": [None, 63800.4]}},
    }
    joined = "\n".join(render_key_levels(state))
    assert _has_row(joined, "63,000", "gamma flip")
    assert _has_row(joined, "63,500", "bid wall")
    assert _has_row(joined, "66,000", "ask wall")
    # display-rounded at BTC scale, label shortened for phone width
    assert _has_row(joined, "63,800", "vwap from swing low")


def test_track_record_line_opens_the_brief():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read, _fixture_state(),
                          track_record="Track record (last cards): target hit +1.20R.")
    assert "*Track record (last cards): target hit +1.20R.*" in md
    # It opens the brief: before the ladder, after the bias headline.
    assert md.index("## Bias:") < md.index("*Track record") < md.index("### Key levels")
    # Omitted cleanly when there is nothing to show.
    assert "Track record" not in render_long_form(read, _fixture_state())


def test_half_point_triggers_keep_their_precision():
    # ETH triggers live on a 2.5 grid: the plan said "above 1,872" while the
    # setup head said "1,872.5" — two triggers for one plan (panel
    # 2026-08-01). The execution paragraph is gone (compression 2026-08-10);
    # the guard now watches the compact plan line, whose first :,.0f draft
    # printed a rounded twin of the head's price at ETH scale.
    from pathlib import Path as _P
    from openinterests.renderers.long_form import _level_line
    read = load_read(_P(__file__).resolve().parent.parent / "exemplars"
                     / "BTC-swing-2026-07-16-1228Z.read.json")
    lv = [l for l in read.levels if l.direction == "up"][0]
    lv.trigger.value = 1872.5
    lv.trigger.display = "1,872.5"
    lv.first_target.value = 1950.5
    lv.invalidation.value = 1837.5
    line = _level_line(lv, friction=0.1, spot=1860.0)
    assert "1,872.5 (" in line                      # head keeps the grid
    assert "Target 1,950.5 · Stop 1,837.5" in line  # plan line keeps it too


def test_prior_week_levels_appear_in_the_swing_ladder():
    from openinterests.renderers.long_form import render_key_levels
    state = {
        "structure": {"spot_usd": 64000, "pwh": 66500, "pwl": 63666,
                      "vp_week": {"vah": 65400, "val": 63400}},
    }
    joined = "\n".join(render_key_levels(state, None, profile="swing"))
    assert _has_row(joined, "63,666", "prior week low")
    assert _has_row(joined, "66,500", "prior week high")


def test_the_action_line_no_longer_repeats_the_decision_box():
    # Reader review via Grok 2026-08-10 ("le même message répété sous
    # plusieurs formes"): the bold Action close restated the box's Action
    # row one paragraph later — cut. The box carries the action alone;
    # the candle rule appears exactly once (the box's Rule row).
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)  # tactical cadence fixture
    assert "**Action: flat inside" not in md
    body = md.split("<!-- FULL-DATA-TABLE -->")[0]
    assert body.count("4-hour candle close, UTC") == 1
    read.meta.cadence = "swing-2x-week"
    md_swing = render_long_form(read)
    assert "A daily candle close beyond a trigger" not in md_swing


def test_trigger_annotated_row_shows_the_exact_trigger_price():
    # Gamma flip display 62,900 vs trigger 62,877: the annotated ladder row
    # must carry the trigger's exact price, not the rounded display.
    from openinterests.renderers.long_form import render_key_levels
    from openinterests.read import load_read as _lr
    read = _lr(FIX / "2026-07-16-1228Z-read.json")
    for lv in read.levels:
        if lv.direction == "down":
            lv.trigger.value = 63377  # within 0.05% of the 63,400 weekly VAL
    state = _fixture_state()
    joined = "\n".join(render_key_levels(state, read))
    assert "▼ 63,377 weekly value-area low" in joined
    assert "63,400" not in joined


# --- Mobile render audit (reader screenshots 2026-08-06) -------------------
# The Decision Box and the ladder are monospace blocks: Telegram renders them
# as <pre>, which does NOT reflow — a row wider than the phone viewport wraps
# mid-number and destroys the alignment the monospace was for. The reader saw
# a 70-char decision row wrap twice. This is the mechanical guard: every line
# inside a fenced block must fit a phone column budget.
PHONE_COLS = 40


def _fenced_lines(md):
    out, inside = [], False
    for ln in md.splitlines():
        if ln.startswith("```"):
            inside = not inside
            continue
        if inside:
            out.append(ln)
    return out


def _too_wide(md):
    return [(len(l), l) for l in _fenced_lines(md) if len(l) > PHONE_COLS]


def test_monospace_blocks_fit_a_phone_column_budget():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    for profile_state in (_fixture_state(), None):
        md = render_long_form(read, profile_state)
        assert not _too_wide(md), _too_wide(md)


def test_monospace_budget_holds_for_eth_scale_prices():
    # ETH keeps half-point precision (longer labels + decimals) — the widest
    # realistic case. Coherent ETH-scale state, not BTC levels under an ETH spot.
    from openinterests.read import load_read as _lr
    read = _lr(FIX / "2026-07-16-1228Z-read.json")
    read.meta.asset = "ETH"
    for lv in read.levels:
        lv.trigger.value = 1872.5 if lv.direction == "down" else 1905.5
        if lv.first_target:
            lv.first_target.value = 1955.5 if lv.direction == "up" else 1820.5
        if lv.invalidation:
            lv.invalidation.value = 1865.5 if lv.direction == "up" else 1912.5
    state = {"structure": {"spot_usd": 1880.5,
                           "vp_week": {"vah": 1905.5, "poc": 1880.0, "val": 1872.5},
                           "vp_comp30": {"vah": 1955.5, "poc": 1850.5, "val": 1790.5},
                           "pwh": 1962.5, "pwl": 1780.5},
             "options": {"flip_display": 1845.5}}
    md = render_long_form(read, state)
    assert not _too_wide(md), _too_wide(md)


def test_trap_block_leads_the_appendix_once():
    """The failure path is the first thing worth reading once the reader
    taps through (ten-second base, 2026-08-07). Moved, never duplicated."""
    from openinterests.read import load_read as _lr, Block
    read = _lr(FIX / "2026-07-16-1228Z-read.json")
    trap = Block(prose="The trap: a push above the trigger that rejects "
                       "and rotates straight back into value.", atoms=[])
    read.story.append(trap)
    md = render_long_form(read, _fixture_state())
    assert md.count("The trap:") == 1
    body, appendix = md.split('<details class="appendix">', 1)
    # the ten-second base carries the decision only; the why is one tap down
    assert "The trap:" not in body and "The trap:" in appendix
    assert appendix.index("The trap:") < appendix.index("### Key levels")


def test_ten_second_base_holds_only_the_decision():
    """Reader 2026-08-07: "le message de base doit permettre de lire le
    marché en 10s" — hook, decision box, action. The verdict prose that
    explains WHY sits one tap down."""
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read, _fixture_state())
    base, appendix = md.split('<details class="appendix">', 1)
    # The decision lives in the box's Action row; the bold "Action:" close
    # that restated it was cut (reader review via Grok 2026-08-10).
    assert "Action  Flat" in base
    assert read.verdict.prose[:40] not in base
    assert read.verdict.prose[:40] in appendix
    assert len([l for l in base.splitlines() if l.strip()]) <= 22


# --- B-02: the machine picks the catalyst, not the prose ------------------
def test_the_decision_box_names_the_nearest_catalyst_from_state():
    """Three rounds running the prose named tomorrow's payrolls while the
    day's own claims print was nine hours away. The events string is
    chronological; a model picks from it freely, a renderer cannot."""
    import json
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(
        encoding="utf-8"))
    state["macro"]["next_event"] = ("Aug 07 12:30 UTC Unemployment Claims "
                                    "(cons 203K, prior 197K)")
    md = render_long_form(read, state)
    box = md.split("```")[1]
    assert "Next    Claims 12:30 UTC" in box, box
    # …and the box still fits a phone column
    assert max(len(l) for l in box.splitlines()) <= 40, box


def test_no_catalyst_line_when_the_calendar_is_empty():
    import json
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(
        encoding="utf-8"))
    state["macro"]["next_event"] = None
    assert "Next    " not in render_long_form(read, state).split("```")[1]


def test_every_distance_states_its_reference():
    """The head measures from SPOT and says so; the risk/target line now
    carries ABSOLUTE prices (compression 2026-08-10) — a price needs no
    reference, which closes the original bare-percentage finding for good.
    No bare 'Risk (x%)' distance may return without naming its base."""
    from pathlib import Path as _P
    read = load_read(_P(__file__).resolve().parent.parent / "exemplars"
                     / "BTC-swing-2026-07-16-1228Z.read.json")
    md = render_long_form(read)
    assert "% from spot)" in md
    assert " · Stop " in md                 # absolute-price plan line
    assert "Risk (" not in md               # the bare form stays dead


def test_confluence_is_named_on_the_ladder_row():
    """Three names on one price is the strongest thing a level can say, and
    the ladder silently ate it: the dedupe dropped the extra names as
    duplicates (panel 2026-08-07, ETH: "triple confluence at 1,882.5 never
    named")."""
    from openinterests.renderers.long_form import render_key_levels
    state = {"structure": {"spot_usd": 1900.0,
                           "vp_week": {"vah": 1882.5, "val": 1800.0,
                                       "poc": 1850.0},
                           "pwh": 1883.0},          # same price, second name
             "series": {"avwap": {"from_swing_high": [1882.4]}},
             "options": {}, "orderbook": {}}
    rows = "\n".join(render_key_levels(state, None, "swing"))
    conf = [l for l in rows.splitlines() if "1,882" in l or "1,883" in l]
    # A PREFIX, not a suffix: the first form appended "+2" to the label and
    # the next panel read it as a display artefact ("prior day high +1") —
    # fair, a bare number glued to a name looks like a bug.
    assert conf and any(l.startswith("◆") for l in conf), rows
    assert "◆ several levels at this price" in rows
    assert "+2" not in rows and "+1 " not in rows


def test_a_lone_level_carries_no_confluence_marker():
    from openinterests.renderers.long_form import render_key_levels
    state = {"structure": {"spot_usd": 1900.0,
                           "vp_week": {"vah": 1950.0, "val": 1800.0,
                                       "poc": 1850.0}},
             "options": {}, "orderbook": {}}
    rows = "\n".join(render_key_levels(state, None, "swing"))
    assert "◆" not in rows, rows


# --- X post (reader review via Grok 2026-08-10, 2/5 on X fit) --------------

EXEMPLAR = (Path(__file__).resolve().parent.parent / "exemplars"
            / "BTC-swing-2026-07-16-1228Z.read.json")


def test_x_post_is_a_decision_box_twin():
    """The X version composes from the SAME atoms as the Decision Box —
    trigger, target, stop, net R:R — so the two surfaces cannot drift.
    The honesty rules travel with the format: the branch the brief flags
    "observation only" is flagged on X too, never dressed as tradable."""
    from openinterests.renderers.long_form import render_x_post
    read = load_read(EXEMPLAR)
    x = render_x_post(read)
    assert "No-trade zone: 63,700–65,450" in x
    assert "▲ Long > 65,450" in x
    assert "Target 66,000 | Stop 64,100 | R:R 0.3 — observation only" in x
    assert "▼ Short < 63,700" in x
    assert "Target 60,300 | Stop 64,100 | R:R 8.4" in x
    assert "Triggers on daily candle close (wicks ignored)." in x
    assert "Descriptive, not advice." in x
    # The same numbers the plan line prints — twin by construction.
    md = render_long_form(read)
    assert "Target 66,000 · Stop 64,100" in md
    assert "Target 60,300 · Stop 64,100" in md


def test_x_post_persisted_next_to_the_brief(tmp_path):
    """daily_brief writes {stem}-x.md beside the brief on BOTH the fresh
    and cached paths — persisted only, nothing publishes it (journal
    private during calibration; copy-paste is the delivery)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "db_xpost", Path("scripts/daily_brief.py"))
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    read = load_read(EXEMPLAR)
    out = tmp_path / "2026-08-10-BTC.md"
    db._write_x_post(read, None, out)
    x = (tmp_path / "2026-08-10-BTC-x.md").read_text(encoding="utf-8")
    assert x.startswith("BTC Swing Brief")
    assert "No-trade zone:" in x
