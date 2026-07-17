from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read
from openinterests.renderers.long_form import render_long_form
from openinterests import rating

REPO = Path(__file__).resolve().parent.parent.parent  # openinterests/ root
LINT = REPO / "scripts" / "brief_lint.py"


def _cmd_render(args, input_fn) -> int:
    read = load_read(args.read)
    state = json.loads(Path(args.state).read_text(encoding="utf-8"))

    violations = validate_read(read, state)
    if violations:
        print("READ INVALID:")
        for v in violations:
            print("  -", v)
        return 1

    brief = render_long_form(read)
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

    print(f"READY: {out}")
    return 0


def main(argv=None, input_fn=input) -> int:
    parser = argparse.ArgumentParser(prog="openinterests")
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render")
    r.add_argument("read")
    r.add_argument("--state", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--no-rate", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "render":
        return _cmd_render(args, input_fn)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
