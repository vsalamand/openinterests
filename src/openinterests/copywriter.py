from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from openinterests.read import Read
from openinterests.read_model import ReadModel, read_from_model
from openinterests.validate import validate_read
from openinterests.renderers.long_form import render_long_form
from openinterests.pointer_index import flatten_state
from openinterests.prompt import (
    build_repair_message, build_system_prompt, build_user_prompt, format_pointer_index,
)

REPO = Path(__file__).resolve().parent.parent.parent
LINT = REPO / "scripts" / "brief_lint.py"
LEXICON_PATH = REPO / "docs" / "LEXICON.md"
RUBRIC_PATH = REPO / "docs" / "voice-rubric.md"
EXEMPLAR_STATE_PATH = REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json"
EXEMPLAR_READ_PATH = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"
SWING_EXEMPLAR_READ_PATH = REPO / "exemplars" / "BTC-swing-2026-07-16-1228Z.read.json"


@dataclass
class CopywriterResult:
    read: "Read | None"
    ok: bool
    attempts: int
    violations: list = field(default_factory=list)
    transcript: list = field(default_factory=list)


def run_lint(read: Read, state_path: str, state: "dict | None" = None) -> list:
    # Render WITH the state so the lint scans the brief actually delivered —
    # including the deterministic key-levels ladder built from the facts file.
    brief = render_long_form(read, state)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(brief)
        tmp = f.name
    try:
        res = subprocess.run(
            [sys.executable, str(LINT), tmp, "--state", state_path],
            capture_output=True, text=True,
        )
    finally:
        Path(tmp).unlink(missing_ok=True)
    # Advisory lines (out-of-lexicon acronyms since 2026-08-10) surface in
    # the run log — "au pire on le flag" only holds if the flag is visible
    # somewhere a human reads (cron.log, the report dump).
    for ln in res.stdout.splitlines():
        if ln.strip().startswith("~ WARN"):
            print(f"lint {ln.strip()}")
    if res.returncode == 0:
        return []
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip().startswith("- ")]
    return lines or [res.stdout.strip() or "lint failed"]


def gate(read: Read, state: dict, state_path: str, profile: str = "full") -> list:
    return validate_read(read, state, profile) + run_lint(read, state_path, state)


def copywriter_view(state: dict) -> dict:
    """The state minus chart-only bulk the copywriter never narrates.

    The `series` block (120 candles + OI/funding/CVD/AVWAP arrays) and the
    volume-profile `buckets` exist for the chart renderer, not the read. Left
    in, they explode the facts JSON and — worse — the pointer index into
    thousands of `series.candles_4h.N.o = ...` lines, roughly tripling the
    per-call input tokens for data the copywriter ignores. Strip them here so
    the prompt stays small and cheap; the chart renderer still gets the full
    state elsewhere. The copywriter narrates only scalars (vp_week.poc, etc.),
    so no atom ever points into what we drop.
    """
    st = {k: v for k, v in state.items() if k != "series"}
    struct = st.get("structure")
    if isinstance(struct, dict):
        struct = dict(struct)
        for vpk in ("vp_week", "vp_session", "vp_comp30"):
            vp = struct.get(vpk)
            if isinstance(vp, dict) and "buckets" in vp:
                struct[vpk] = {k: v for k, v in vp.items() if k != "buckets"}
        st["structure"] = struct
    return st


def build_prompts_for(state: dict, state_path: str, *, asset: str = "BTC",
                      cadence: str = "daily-pre-asia", lens: str = "auction-market",
                      profile: str = "full"):
    """Assemble (system_blocks, user_text) for a copywriter call from a facts file.

    Single source of truth for both the `generate` CLI and scripts/eval_copywriter.py —
    reads the lexicon, voice rubric, and gold-standard exemplar (state + read) off disk
    and builds the cached system prompt plus the per-request user prompt (facts file +
    pointer index). The facts/pointer-index are built from the copywriter_view (chart
    series stripped) to keep the call small and cheap.
    """
    lexicon = LEXICON_PATH.read_text(encoding="utf-8")
    rubric = RUBRIC_PATH.read_text(encoding="utf-8")
    exemplar_state = EXEMPLAR_STATE_PATH.read_text(encoding="utf-8")
    read_path = SWING_EXEMPLAR_READ_PATH if profile == "swing" else EXEMPLAR_READ_PATH
    exemplar_read = read_path.read_text(encoding="utf-8")
    system_blocks = build_system_prompt(lexicon, rubric, exemplar_state, exemplar_read,
                                         profile=profile)
    view = copywriter_view(state)
    index_text = format_pointer_index(flatten_state(view))
    user_text = build_user_prompt(
        json.dumps(view, ensure_ascii=False), index_text,
        asset=asset, cadence=cadence, lens=lens, state=state,
    )
    return system_blocks, user_text


def generate_read(state: dict, state_path: str, *, client, system_blocks, user_text,
                  model: str = "claude-sonnet-5", effort: "str | None" = None,
                  max_attempts: int = 3, profile: str = "full") -> CopywriterResult:
    # The facts message (state.json + pointer index) is large and identical
    # across every self-repair attempt, so mark it as a cache breakpoint: the
    # system prompt is already cached (prompt.build_system_prompt), and caching
    # the facts too means attempts 2..N read both the system AND the facts at
    # 0.1x instead of re-paying full input price on each repair round.
    messages = [{"role": "user", "content": [
        {"type": "text", "text": user_text, "cache_control": {"type": "ephemeral"}},
    ]}]
    best: "Read | None" = None
    violations: list = []
    transcript: list = []
    for attempt in range(1, max_attempts + 1):
        kwargs = dict(
            model=model,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            system=system_blocks,
            messages=messages,
            output_format=ReadModel,
        )
        if effort is not None:
            # output_config.effort is merged with output_format's schema by
            # client.messages.parse() (see anthropic SDK's Messages.parse) — the two
            # kwargs compose cleanly, they don't conflict.
            kwargs["output_config"] = {"effort": effort}
        resp = client.messages.parse(**kwargs)
        model_out: ReadModel = resp.parsed_output
        read = read_from_model(model_out)
        best = read
        transcript.append(model_out.model_dump())
        violations = gate(read, state, state_path, profile)
        if not violations:
            return CopywriterResult(read=read, ok=True, attempts=attempt,
                                    violations=[], transcript=transcript)
        messages.append({"role": "assistant", "content": model_out.model_dump_json()})
        messages.append({"role": "user", "content": build_repair_message(violations)})
    return CopywriterResult(read=best, ok=False, attempts=max_attempts,
                            violations=violations, transcript=transcript)
