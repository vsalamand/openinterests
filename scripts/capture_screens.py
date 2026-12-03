"""REPRODUCIBLE SCREENSHOTS (overall review 52, 2026-11-10): the pages a validation shows, taken the same way each time.

    python scripts/capture_screens.py live OUT [--base http://127.0.0.1:8787/] [--widths 400,1440]
        the pages the dashboard serves now (through the tunnel), with the menus opened where a page has one
    python scripts/capture_screens.py refs OUT [--widths 400,1280]
        every pinned reference page (tests/fixtures/**) with this tree's oi.css and oi.js, the browser clock frozen; a
        page's `/api/*` answered from its scene's double (`<stem>.part.json`), the page shot once its account's part is
        in place, then once more with each of its menus open (`<page>-<width>-<menu>.png`)
    python scripts/capture_screens.py diff BEFORE AFTER [BEFORE2]
        each AFTER image identical, pixel for pixel, to its BEFORE (or BEFORE2: a page with a live element varies
        between two runs); exit 1 on any difference

Needs Playwright's Chromium and Pillow (the local render venv); `OI_CHROMIUM` names another Chromium when set."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFS = ("tests/fixtures/momentum/web", "tests/fixtures/manual/web", "tests/fixtures/strategies/web",
        "tests/fixtures/momentum/journeys", "tests/fixtures/strategies_ideas/web", "tests/fixtures/ideas/web",
        "tests/fixtures/home/web")
#: A PAGE'S ACCOUNT PART AND ITS ASSET'S VIEW, AS ITS SCENE WROTE THEM (plan A3, lot 0): beside each reference, its
#: `/api/*` answers — `{"/api/account/part": {…}, …}` —; a route it does not name is not found
DOUBLE = ".part.json"
#: THE PAGE SAYS IT WAITS FOR ITS ACCOUNT'S PART (`<html data-oi-part="wait">`): shot once the attribute is gone
WAITING = "document.documentElement.getAttribute('data-oi-part')==='wait'"
#: THE MENUS A PAGE OFFERS, EACH SHOT OPEN — the first one visible at the width; a column's on Markets (an asset's left
#: pane opens its menu once the whole facts are read from the desk, `columns.PANE_SCRIPT`: no double holds them)
#: ON A PHONE, A COLUMN'S EDITOR IS ITS OPEN CHIP'S ▾ (Markets M2): the first visible of the two
MENUS = (("chip", ".achip"), ("filters", "#oifilters button"),
         ("column", '.gfh ~ .board [data-act="menu"], #oichips button.on'))
#: A MENU OPEN: the app's one menu and sheet (`.cpop`: the chip's sheet, the filters', a column's)
OPEN = ".cpop"
#: THE RUN'S RECORD, beside its images: complete or not, the images it took — `diff` compares complete runs only
MANIFEST = "MANIFEST.json"
LIVE = (("home", "home/", None), ("markets", "markets/", None), ("markets-filters", "markets/", "filters"),
        ("asset-btc", "asset/btc/", None),
        ("asset-btc-stop", "asset/btc/", "stop"), ("search", "search.html", None), ("portfolio", "portfolio/", None),
        ("portfolio-menu", "portfolio/", "menu"), ("journal", "portfolio/journal/", None),
        ("risk", "portfolio/risk/", None), ("set-q1", "portfolio/risk/set/?q=1", None),
        ("settings", "portfolio/settings/", None),
        ("notifications", "profile/notifications/", None))
FROZEN_MS = 1_794_300_000_000
SITE = "http://oi.test/"
#: A WHOLE-PAGE IMAGE IS STITCHED, ITS FIXED BAR LEFT AT THE FIRST SCREEN'S BOTTOM: the bar's background that goes on
#: below it for Safari (`ui.CSS`, « nav.tabs::after ») would hide the page there — no user ever sees that state
STITCHED = "nav.tabs::after{display:none!important}"


#: ONE RASTER FROM PASS TO PASS (plan A3, lot 0: two passes of the same tree differed by antialiased edges): software
#: raster, whole, no subpixel text
STEADY = ("--disable-gpu", "--disable-partial-raster", "--disable-lcd-text", "--font-render-hinting=none")


def _browser(pw, args=()):
    exe = os.environ.get("OI_CHROMIUM")
    return pw.chromium.launch(args=list(args), **({"executable_path": exe} if exe else {}))


def live(out: Path, base: str, widths) -> int:
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = _browser(pw)
        for w in widths:
            p = b.new_page(viewport={"width": w, "height": 860 if w < 900 else 900})
            for name, path, act in LIVE:
                p.goto(base + path)
                p.add_style_tag(content=STITCHED)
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


def doubles(page: Path) -> dict:
    """The reference's `/api/*` answers, its scene's (`<stem>.part.json`), or none."""
    f = page.with_name(page.stem + DOUBLE)
    return json.loads(f.read_text()) if f.exists() else {}


def answer(path: str, html: str, api: dict, assets: dict) -> tuple:
    """`(status, body, content type)` for a path the page asks: itself, the tree's style and script, its double's
    `/api/*` answers; anything else not found."""
    if path in ("", "index.html"):
        return 200, html, "text/html"
    if path.startswith("api/"):
        got = api.get("/" + path)
        return (200, json.dumps(got), "application/json") if got is not None else (404, "", "application/json")
    kind = {"css": "text/css", "js": "application/javascript"}.get(path.rsplit(".", 1)[-1], "text/html")
    body = assets.get(path.split("/")[-1])
    return (200, body, kind) if body is not None else (404, "", kind)


def refs(out: Path, widths, *, folders=REFS, patience_s: float = 5.0) -> int:
    """Every reference shot filled, then with each of its menus open; 1 when a page never says its part is in place."""
    #: A FRESH FOLDER ONLY (Codex on b34ff2c8): an earlier run's image never stands for one this run did not take
    if out.is_dir() and (any(out.glob("*.png")) or (out / MANIFEST).exists()):
        print(f"{out} holds earlier screenshots: name a new folder")
        return 2
    from playwright.sync_api import sync_playwright
    sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
    from openinterests.app import ui
    out.mkdir(parents=True, exist_ok=True)
    pages = sorted(p for d in folders for p in (ROOT / d).glob("*.html"))
    assets = ui.assets()
    unfilled, shots = [], []
    with sync_playwright() as pw:
        b = _browser(pw, STEADY)
        for w in widths:
            p = b.new_page(viewport={"width": w, "height": 900}, reduced_motion="reduce")
            #: EACH PAGE OPENS ON AN EMPTY DEVICE: nothing a former page kept (a tab, a filter, a scroll) read by the next
            p.add_init_script("try{localStorage.clear();sessionStorage.clear();}catch(e){}")
            p.clock.install(time=FROZEN_MS)
            p.clock.pause_at(FROZEN_MS)
            cur = {}

            def route(r):
                status, body, kind = answer(r.request.url[len(SITE):].split("?")[0], cur["html"], cur["api"], assets)
                r.fulfill(status=status, body=body, content_type=kind)
            p.route(SITE + "**", route)
            p.route(re.compile(r"https?://(?!oi\.test).*"), lambda q: q.abort())
            p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)

            def show() -> bool:
                p.mouse.move(w - 1, 899)                  # never over a control: a menu's click leaves it hovered
                p.goto(SITE)
                p.add_style_tag(content="*{animation:none!important;transition:none!important;"
                                        "caret-color:transparent!important}" + STITCHED)
                #: THE PAGE'S CLOCK IS PAUSED: its part waited for from here, never by the page's own timers
                end = time.monotonic() + patience_s
                while p.evaluate(WAITING):
                    if time.monotonic() > end:
                        return False
                    time.sleep(0.05)
                p.wait_for_timeout(250)
                return True
            for f in pages:
                cur["html"], cur["api"] = f.read_text(), doubles(f)
                stem = f"{f.parent.name}-{f.stem}-{w}"
                #: NEVER AN UNFILLED PAGE SHOT (Codex on b34ff2c8): none of its images, its menus' included
                if not show():
                    unfilled.append(stem)
                    continue
                p.screenshot(path=str(out / f"{stem}.png"), full_page=True)
                shots.append(f"{stem}.png")
                for name, sel in MENUS:
                    if not p.locator(sel + " >> visible=true").count():
                        continue
                    if not show():
                        unfilled.append(f"{stem}-{name}")
                        continue
                    p.locator(sel + " >> visible=true").first.click()
                    p.wait_for_timeout(250)
                    #: A TRIGGER CLICKED IS NO MENU OPEN (Codex on 82f1c89d): its menu seen, or no image and a failed run
                    if not p.locator(OPEN + " >> visible=true").count():
                        unfilled.append(f"{stem}-{name}")
                        continue
                    p.screenshot(path=str(out / f"{stem}-{name}.png"), full_page=True)
                    shots.append(f"{stem}-{name}.png")
            p.close()
        b.close()
    print(len(shots), "screenshots in", out)
    for stem in unfilled:
        print("  never filled or never opened:", stem)
    (out / MANIFEST).write_text(json.dumps({"complete": not unfilled, "images": sorted(shots), "failed": unfilled},
                                           indent=1))
    return 1 if unfilled else 0


def _run(folder: Path) -> "list | None":
    """A run's images as its record lists them, when it completed and holds each of them; None otherwise."""
    try:
        got = json.loads((folder / MANIFEST).read_text())
    except (OSError, ValueError):
        return None
    images = got.get("images") or []
    if got.get("complete") is not True or not images or any(not (folder / n).is_file() for n in images):
        return None
    return sorted(images)


def diff(before: Path, after: Path, before2: "Path | None") -> int:
    """Each image of a complete run AFTER identical to BEFORE's (or BEFORE2's), the two runs' lists the same — never a
    run without its record, incomplete, empty, or an image beyond its list (Codex on 82f1c89d)."""
    from PIL import Image, ImageChops

    def same(x: Path, y: Path) -> bool:
        if not x.exists():
            return False
        a, b = Image.open(x).convert("RGB"), Image.open(y).convert("RGB")
        return a.size == b.size and ImageChops.difference(a, b).getbbox() is None
    runs = {f: _run(f) for f in (before, after) + ((before2,) if before2 else ())}
    if any(v is None for v in runs.values()):
        print("not compared — a run incomplete, empty or without its record:",
              ", ".join(str(f) for f, v in runs.items() if v is None))
        return 1
    shots = runs[after]
    #: A SECOND BASELINE OF ANOTHER INVENTORY NEVER ANSWERS FOR THE FIRST (Codex on 347cbfc3)
    if before2 and runs[before2] != runs[before]:
        print("not compared — the two baselines hold different images")
        return 1
    bad = [n for n in shots if not (same(before / n, after / n) or (before2 and same(before2 / n, after / n)))]
    missing = sorted(set(runs[before]) - set(shots))
    extra = sorted(set(shots) - set(runs[before]))
    print(f"{len(shots)} compared, {len(bad)} different, {len(missing)} missing, {len(extra)} new")
    for n in bad + missing + extra:
        print(" ", n)
    return 1 if bad or missing or extra else 0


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
