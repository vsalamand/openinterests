#!/usr/bin/env python3
"""Render audit: see what the reader's PHONE sees, without waiting for a run.

Reader screenshots 2026-08-06 showed a Decision Box whose rows wrapped twice
on mobile — the tests were all green because nothing tested WIDTH. This is
the eyeball half of the fix (the mechanical half lives in
tests/test_long_form_renderer.py: every fenced-block line must fit
PHONE_COLS). Run it after any renderer change:

    python3 scripts/dev/render_preview.py                 # golden fixture
    python3 scripts/dev/render_preview.py briefs/2026-08-06-BTC.read.json \\
        --state briefs/2026-08-06-BTC.state.json          # a real read

Prints every monospace block against a column ruler, flags over-budget rows,
and echoes the Telegram-converted body so blockquote/appendix breakage shows
up too. $0, no network.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.read import load_read  # noqa: E402
from openinterests.renderers.long_form import render_long_form  # noqa: E402
from openinterests.notify.format import brief_to_telegram  # noqa: E402

#: Conservative phone budget for a Telegram <pre> block (it does not reflow).
PHONE_COLS = 40


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("read", nargs="?",
                    default=str(REPO / "tests/fixtures/2026-07-16-1228Z-read.json"))
    ap.add_argument("--state",
                    default=str(REPO / "tests/fixtures/2026-07-16-1228Z-state.json"))
    ap.add_argument("--telegram", action="store_true",
                    help="also print the Telegram-converted body")
    args = ap.parse_args()

    read = load_read(args.read)
    state = json.loads(Path(args.state).read_text(encoding="utf-8"))
    md = render_long_form(read, state)

    print("=" * PHONE_COLS + f"  <- {PHONE_COLS}-column phone budget")
    over, inside = [], False
    for ln in md.splitlines():
        if ln.startswith("```"):
            inside = not inside
            print("-" * PHONE_COLS)
            continue
        if inside:
            flag = ""
            if len(ln) > PHONE_COLS:
                flag = f"   <-- {len(ln)} cols, WRAPS"
                over.append(ln)
            print(ln + flag)
    if args.telegram:
        print("\n=== Telegram body ===\n")
        print(brief_to_telegram(md))
    print(f"\nrender audit: {len(over)} row(s) over {PHONE_COLS} columns")
    return 1 if over else 0


if __name__ == "__main__":
    raise SystemExit(main())
