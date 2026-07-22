from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read
from openinterests.renderers.long_form import render_long_form
from openinterests.renderers.interactive import render_interactive_html


def _write_html_sibling(read, state, out_path: Path) -> None:
    """Write the interactive charted brief next to the .md output."""
    if state is None:
        return
    html_path = out_path.with_suffix(".html")
    html_path.write_text(render_interactive_html(read, state), encoding="utf-8")
    print(f"WROTE {html_path}")
from openinterests import rating
from openinterests.data.assemble import assemble_state
from openinterests.data.http import get_json as _default_getter, post_json as _default_poster
from openinterests.copywriter import build_prompts_for, generate_read
from openinterests.judge import judge_read, verdict_passed
from openinterests.cost import CostTracker, cost as _cost

REPO = Path(__file__).resolve().parent.parent.parent  # openinterests/ root
LINT = REPO / "scripts" / "brief_lint.py"
EXEMPLAR_READ = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"

_MODEL_ALIASES = {"opus": "claude-opus-4-8", "sonnet": "claude-sonnet-5"}
_JUDGE_MODEL = "claude-opus-4-8"  # judge always runs on Opus, regardless of --model


def _cmd_render(args, input_fn) -> int:
    read = load_read(args.read)
    state = json.loads(Path(args.state).read_text(encoding="utf-8"))

    violations = validate_read(read, state)
    if violations:
        print("READ INVALID:")
        for v in violations:
            print("  -", v)
        return 1

    brief = render_long_form(read, state)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(brief, encoding="utf-8")

    res = subprocess.run(
        [sys.executable, str(LINT), str(out), "--state", args.state],
        capture_output=True, text=True,
    )
    print(res.stdout.strip())
    if res.returncode != 0:
        print("LINT FAILED — brief not marked ready")
        out.unlink(missing_ok=True)
        return 1

    if not args.no_rate:
        rec = rating.prompt_read_rating(
            read.meta.timestamp, read.meta.asset, read.meta.cadence, input_fn=input_fn,
        )
        rating.append_rating(rec, path=REPO / "data" / "ratings.jsonl")

    _write_html_sibling(read, state, out)
    print(f"READY: {out}")
    return 0


def _cmd_fetch(args, getter, poster, sleeper) -> int:
    if args.asset.upper() != "BTC":
        print(f"unsupported asset {args.asset!r}: only BTC is available in this MVP")
        return 2
    now_ts = args.now if args.now is not None else int(time.time())
    state = assemble_state(now_ts=now_ts, getter=getter, poster=poster, sleeper=sleeper)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    gaps = state.get("_gaps") or []
    print(f"WROTE {args.out}  blocks={[k for k in state if not k.startswith('_') and k!='ts']}  gaps={len(gaps)}")
    for g in gaps:
        print("  -", g)
    return 0


def _cmd_generate(args, getter, poster, client, sleeper) -> int:
    if not args.state and args.asset.upper() != "BTC":
        print(f"unsupported asset {args.asset!r}: only BTC is available in this MVP")
        return 2

    # Check API key BEFORE any network I/O (like assemble_state)
    if client is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print(
                "ANTHROPIC_API_KEY is not set — generate needs it to call the "
                "Anthropic API. Set the env var (or `ant auth login`) and retry."
            )
            return 1
        import anthropic
        client = anthropic.Anthropic()

    tmp_state_path = None
    try:
        if args.state:
            state_path = args.state
            state = json.loads(Path(state_path).read_text(encoding="utf-8"))
        else:
            now_ts = int(time.time())
            state = assemble_state(now_ts=now_ts, getter=getter, poster=poster, sleeper=sleeper)
            tmp = tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False, encoding="utf-8",
            )
            tmp.write(json.dumps(state, ensure_ascii=False))
            tmp.close()
            tmp_state_path = tmp.name
            state_path = tmp_state_path

        model = _MODEL_ALIASES[args.model]
        # Effort resolution: an explicit --effort always wins; otherwise lite
        # defaults to "low" (its cheaper thinking) and full to "medium".
        effort = args.effort or ("low" if args.profile == "lite" else "medium")
        tracked = CostTracker(client)
        system_blocks, user_text = build_prompts_for(
            state, state_path, asset=args.asset, profile=args.profile)

        g0 = len(tracked.usages)
        result = generate_read(
            state, state_path, client=tracked, system_blocks=system_blocks,
            user_text=user_text, model=model, effort=effort, profile=args.profile,
        )
        gen_cost = _cost(tracked.usages[g0:], model=model)

        if not result.ok:
            print("GENERATE FAILED:")
            for v in result.violations:
                print("  -", v)
            print(f"cost=${gen_cost:.4f}")
            return 1

        brief = render_long_form(result.read, state)
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(brief, encoding="utf-8")
        _write_html_sibling(result.read, state, out_path)
        # Persist read + state next to the brief so it can be re-rendered for
        # $0 (no fetch, no LLM) via `render <out>.read.json --state <out>.state.json`
        # — the dev loop for iterating on renderers/charts against real data.
        out_path.with_suffix(".read.json").write_text(
            json.dumps(result.transcript[-1], ensure_ascii=False, indent=2), encoding="utf-8")
        out_path.with_suffix(".state.json").write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"generate: ok=True attempts={result.attempts}  cost=${gen_cost:.4f}")

        if not args.no_judge:
            gold = load_read(EXEMPLAR_READ)
            j0 = len(tracked.usages)
            verdict = judge_read(result.read, state, gold, client=tracked, model=_JUDGE_MODEL)
            judge_cost = _cost(tracked.usages[j0:], model=_JUDGE_MODEL)
            passed = "PASS" if verdict_passed(verdict) else "FAIL"
            print(
                f"judge: accuracy={verdict.accuracy} recipe={verdict.recipe} "
                f"voice={verdict.voice}  {passed}  cost=${judge_cost:.4f}"
            )

        print(f"WROTE {args.out}")
        return 0
    finally:
        if tmp_state_path:
            Path(tmp_state_path).unlink(missing_ok=True)


def main(argv=None, input_fn=input, getter=_default_getter, poster=_default_poster,
         client=None, sleeper=None) -> int:
    parser = argparse.ArgumentParser(prog="openinterests")
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render")
    r.add_argument("read")
    r.add_argument("--state", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--no-rate", action="store_true")
    f = sub.add_parser("fetch")
    f.add_argument("--asset", default="BTC")
    f.add_argument("--out", required=True)
    f.add_argument("--now", type=int, default=None)
    g = sub.add_parser("generate")
    g.add_argument("--asset", default="BTC")
    g.add_argument("--state", default=None)
    g.add_argument("--out", required=True)
    g.add_argument("--model", choices=sorted(_MODEL_ALIASES), default="opus")
    # default None so _cmd_generate can tell "not passed" from an explicit choice
    # and resolve the profile-dependent default (full->medium, lite->low).
    g.add_argument("--effort", choices=["high", "medium", "low"], default=None)
    g.add_argument("--profile", choices=["full", "lite"], default="full")
    g.add_argument("--no-judge", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "render":
        return _cmd_render(args, input_fn)
    if args.cmd == "fetch":
        return _cmd_fetch(args, getter, poster, sleeper)
    if args.cmd == "generate":
        return _cmd_generate(args, getter, poster, client, sleeper)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
