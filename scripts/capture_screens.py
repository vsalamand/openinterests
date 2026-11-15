"""REPRODUCIBLE SCREENSHOTS (overall review 52, 2026-11-10): the pages a validation shows, taken the same way each time.

    python scripts/capture_screens.py live OUT [--base http://127.0.0.1:8787/] [--widths 400,1440]
        the pages the dashboard serves now (through the tunnel), with the menus opened where a page has one
    python scripts/capture_screens.py refs OUT [--widths 400,1280]
        every pinned reference page (tests/fixtures/**) with this tree's oi.css and oi.js, the browser clock frozen
    python scripts/capture_screens.py diff BEFORE AFTER [BEFORE2]
        each AFTER image identical, pixel for pixel, to its BEFORE (or BEFORE2: a page with a live element varies
        between two runs); exit 1 on any difference

Needs Playwright's Chromium and Pillow (the local render venv); `OI_CHROMIUM` names another Chromium when set."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFS = ("tests/fixtures/momentum/web", "tests/fixtures/manual/web", "tests/fixtures/strategies/web",
        "tests/fixtures/momentum/journeys")
LIVE = (("markets", "", None), ("markets-filters", "", "filters"), ("asset-btc", "asset/btc/", None),
        ("asset-btc-stop", "asset/btc/", "stop"), ("search", "search.html", None), ("portfolio", "portfolio/", None),
        ("portfolio-menu", "portfolio/", "menu"), ("journal", "portfolio/journal/", None),
        ("risk", "portfolio/risk/", None), ("set-q1", "portfolio/risk/set/?q=1", None),
        ("library", "strategies/library/?followed=1", None), ("settings", "portfolio/settings/", None),
        ("notifications", "profile/notifications/", None))
FROZEN_MS = 1_794_300_000_000
SITE = "http://oi.test/"


def _browser(pw):
    exe = os.environ.get("OI_CHROMIUM")
    return pw.chromium.launch(**({"executable_path": exe} if exe else {}))


def live(out: Path, base: str, widths) -> int:
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = _browser(pw)
        for w in widths:
            p = b.new_page(viewport={"width": w, "height": 860 if w < 900 else 900})
            for name, path, act in LIVE:
                p.goto(base + path)
                p.wait_for_timeout(2500)
                try:
                    if act == "menu":
                        p.click(".pfmenu" if w < 900 else ".achip")
                    elif act == "filters":
                        p.click("#oifilters button >> nth=0")
                    elif act == "stop":
                        p.click('[data-menu="stop"]')
                    if act:
                        p.wait_for_timeout(500)
                except Exception as exc:                      # noqa: BLE001 — a page without the control: shot as is
                    print("no", act, "on", name, w, type(exc).__name__)
                p.screenshot(path=str(out / f"{name}-{w}.png"), full_page=w < 900)
            p.close()
        b.close()
    print(len(LIVE) * len(widths), "screenshots in", out)
    return 0


def refs(out: Path, widths) -> int:
    from playwright.sync_api import sync_playwright
    sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
    from openinterests.research.momentum_breakout import ui
    out.mkdir(parents=True, exist_ok=True)
    pages = sorted(p for d in REFS for p in (ROOT / d).glob("*.html"))
    assets = ui.assets()
    kinds = {"css": "text/css", "js": "application/javascript"}
    with sync_playwright() as pw:
        b = _browser(pw)
        for w in widths:
            p = b.new_page(viewport={"width": w, "height": 900}, reduced_motion="reduce")
            p.clock.install(time=FROZEN_MS)
            p.clock.pause_at(FROZEN_MS)
            cur = {}

            def route(r):
                path = r.request.url[len(SITE):].split("?")[0]
                body = cur["html"] if path in ("", "index.html") else assets.get(path.split("/")[-1])
                r.fulfill(status=200 if body is not None else 404, body=body or "",
                          content_type=kinds.get(path.rsplit(".", 1)[-1], "text/html"))
            p.route(SITE + "**", route)
            p.route(re.compile(r"https?://(?!oi\.test).*"), lambda q: q.abort())
            p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
            for f in pages:
                cur["html"] = f.read_text()
                p.goto(SITE)
                p.add_style_tag(content="*{animation:none!important;transition:none!important;"
                                        "caret-color:transparent!important}")
                p.wait_for_timeout(250)
                p.screenshot(path=str(out / f"{f.parent.name}-{f.stem}-{w}.png"), full_page=True)
            p.close()
        b.close()
    print(len(pages) * len(widths), "screenshots in", out)
    return 0


def diff(before: Path, after: Path, before2: "Path | None") -> int:
    from PIL import Image, ImageChops

    def same(x: Path, y: Path) -> bool:
        if not x.exists():
            return False
        a, b = Image.open(x).convert("RGB"), Image.open(y).convert("RGB")
        return a.size == b.size and ImageChops.difference(a, b).getbbox() is None
    shots = sorted(after.glob("*.png"))
    bad = [f.name for f in shots if not (same(before / f.name, f) or (before2 and same(before2 / f.name, f)))]
    missing = sorted({f.name for f in before.glob("*.png")} - {f.name for f in shots})
    print(f"{len(shots)} compared, {len(bad)} different, {len(missing)} missing")
    for n in bad + missing:
        print(" ", n)
    return 1 if bad or missing else 0


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = a.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("live")
    s.add_argument("out", type=Path)
    s.add_argument("--base", default="http://127.0.0.1:8787/")
    s.add_argument("--widths", default="400,1440")
    s = sub.add_parser("refs")
    s.add_argument("out", type=Path)
    s.add_argument("--widths", default="400,1280")
    s = sub.add_parser("diff")
    s.add_argument("before", type=Path)
    s.add_argument("after", type=Path)
    s.add_argument("before2", type=Path, nargs="?")
    x = a.parse_args(argv)
    widths = [int(w) for w in getattr(x, "widths", "").split(",") if w]
    if x.cmd == "live":
        return live(x.out, x.base, widths)
    if x.cmd == "refs":
        return refs(x.out, widths)
    return diff(x.before, x.after, x.before2)


if __name__ == "__main__":
    sys.exit(main())
