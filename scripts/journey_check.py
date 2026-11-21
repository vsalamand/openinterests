"""THE SERVED PRODUCT WALKED BY A BROWSER, AFTER EACH DEPLOYMENT AND EACH NIGHT (Vincent, 2026-11-21: « fais ce qu'il faut
pour déclencher les règles automatiquement à travers les sessions et les chantiers »; the rule it carries:
docs/LIVRAISON.md, « Les contrôles de parcours, systématiques » — « Après un déploiement […] les parcours relus sur le
produit, en lecture seule »).

    python scripts/journey_check.py run OUT [--base http://127.0.0.1:8787/] [--widths 400,1280] [--idle 60]
    python scripts/journey_check.py compare BEFORE AFTER

`run` opens every page a visitor reaches, at each width, as a reader: GET only — any other request is refused before
it leaves (never a gesture, never a write) —, and records per page:
- `errors`: the page's script errors and `console.error`s;
- `failed`: requests answered 5xx or not answered, and 4xx other than a visitor's expected 401/403;
- `shifts`: layout shifts after the first paint (their elements);
- `flashes`: links or buttons of the top bar and the tabs shown at the first paint and gone once settled — what a reader
  sees appear then disappear (2026-11-21: the Portfolio tab of a visitor's page);
- `empty`: skeletons still waiting, or « — », once settled;
- `settle_ms`: the time until the page says its part is in place and no skeleton waits;
- on the asset's page, kept open `--idle` seconds: `asks` — each `/api/*` path's requests and the most in flight at
  once (`piled` when a path had two at once: 2026-11-21, « sans requêtes qui s'accumulent »).
Written to OUT/journeys.json with a screenshot of each page settled. Exit 1 when a page has errors, failures, flashes,
piled asks or a shift of SHIFT_BAD or more; empty places are listed only (« — » is often the designed state).

`compare` says what is new in AFTER against BEFORE — a page's new errors, failures, flashes, shifts, empty places,
asks per minute doubled, settling 50 % slower and above 3 s —; exit 1 when anything is new. What a run cannot see: a
session's pages (no account here: their states are the pinned references, `capture_screens.py refs`), Hyperliquid's own
pace, a phone's real network."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

PAGES = (("markets", "markets/"), ("watchlist", "watchlist/"), ("library", "watchlist/library/"),
         ("search", "search.html"), ("asset-btc", "asset/btc/"), ("asset-eth", "asset/eth/"),
         ("portfolio", "portfolio/"), ("journal", "portfolio/journal/"), ("risk", "portfolio/risk/"),
         ("settings", "portfolio/settings/"))
#: THE ASSET'S PAGE KEPT OPEN, its asks counted
IDLE_PAGE = "asset/btc/"
#: WHAT A VISITOR'S PAGE ASKS AND IS REFUSED, AS DESIGNED: its account's part, its asset's view, its no-stop banner,
#: Markets' own columns; an account's page itself answers 401 with its Connect frame (`ui.connect_page`)
VISITOR_REFUSED = ("/api/account/part", "/api/asset/view", "/api/nostop", "/api/account/me", "/api/markets/columns")
ACCOUNT_PAGES = ("/portfolio/", "/portfolio/journal/", "/portfolio/risk/", "/portfolio/settings/")
#: A SHIFT BELOW THIS IS NO MOVE A READER SEES (layout-shift's own score)
SHIFT_SEEN = 0.001
#: A SHIFT A READER FEELS (half web.dev's « needs improvement » line for a whole page, in one move): it fails a walk
SHIFT_BAD = 0.05
SETTLED = ("() => document.documentElement.getAttribute('data-oi-part') !== 'wait'"
           " && !document.querySelector('.oi-sk')")
#: THE TOP BAR'S AND THE TABS' CONTROLS A READER SEES: their words, visible
CONTROLS = ("() => [].filter.call(document.querySelectorAll('.top a, .top button, nav.desk a, nav.tabs a'),"
            " function (e) { var r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0"
            " && getComputedStyle(e).visibility !== 'hidden'; })"
            ".map(function (e) { return (e.textContent || e.getAttribute('aria-label') || '').trim(); })"
            ".filter(Boolean)")
WATCH = """(() => { window.__shifts = []; window.__first = null;
  new PerformanceObserver(l => l.getEntries().forEach(e => { if (e.hadRecentInput) return;
    window.__shifts.push((e.sources || []).map(x => x.node && (x.node.className || x.node.nodeName)).join(' ')
      + ' ' + e.value.toFixed(3)); })).observe({type: 'layout-shift', buffered: true});
  //: THE FIRST PAINT'S CONTROLS, read at the first frame the body exists
  (function first() { if (!document.body) return requestAnimationFrame(first);
    requestAnimationFrame(() => { window.__first = (CONTROLS)(); }); })();
})();""".replace("CONTROLS", CONTROLS)


def _api(url: str) -> "str | None":
    i = url.find("/api/")
    return url[i:].split("?")[0] if i >= 0 else None


def walk(p, base: str, path: str, *, idle_s: int = 0, shot: "Path | None" = None) -> dict:
    errors, failed, asks, flight, most, logos = [], [], {}, {}, {}, set()
    p.on("pageerror", lambda e: errors.append(str(e)[:200]))
    #: THE NETWORK'S OWN REFUSALS ARE `failed`'s, judged there — never counted twice as script errors
    p.on("console", lambda m: m.type == "error" and not m.text.startswith("Failed to load resource")
         and errors.append(m.text[:200]))

    def started(r):
        a = _api(r.url)
        if a:
            asks[a] = asks.get(a, 0) + 1
            flight[a] = flight.get(a, 0) + 1
            most[a] = max(most.get(a, 0), flight[a])

    def ended(r, ok=True):
        a = _api(r.url)
        if a and not ok:
            flight[a] = max(0, flight.get(a, 1) - 1)          # never answered: out of flight all the same
        if not ok and r.resource_type == "image" and not r.url.startswith(base):
            #: ANOTHER SITE'S IMAGE REFUSED (a market's logo, Hyperliquid's): the logos' own finding, never the product's
            #: failure — counted apart (the walk of 2026-11-21: its markets change, its refusals with them)
            logos.add(r.url.rsplit("/", 1)[-1])
            return
        if not ok:
            failed.append(f"{r.method} {r.url.replace(base, '/')}: no answer ({r.failure})")

    def answered(resp):
        #: A REQUEST IS IN FLIGHT UNTIL ITS ANSWER ARRIVES — never until its body is read: a page that asks its next read
        #: once the last one answered (the asset's view, then its ideas) piles nothing
        if a0 := _api(resp.url):
            flight[a0] = max(0, flight.get(a0, 1) - 1)
        s, a = resp.status, a0
        page = resp.url.replace(base, "/").split("?")[0]
        expected = s in (401, 403) and (a in VISITOR_REFUSED or page in ACCOUNT_PAGES)
        if s >= 500 or 400 <= s < 500 and not expected:
            failed.append(f"{resp.request.method} {resp.url.replace(base, '/')}: {s}")
    p.on("request", started)
    p.on("requestfinished", ended)
    #: A REQUEST THE BROWSER ITSELF CANCELLED (a page left, a read aborted by its own timer) is no failure of the product
    p.on("requestfailed", lambda r: ended(r, ok="ERR_ABORTED" in (r.failure or "")))
    p.on("response", answered)
    import time
    t0 = time.monotonic()
    p.goto(base + path, wait_until="domcontentloaded")
    try:
        p.wait_for_function(SETTLED, timeout=15_000)
    except Exception:                                   # noqa: BLE001 — never settled: said by `empty` and its time
        pass
    settle_ms = int((time.monotonic() - t0) * 1000)
    p.wait_for_timeout(1500)
    first = p.evaluate("window.__first") or []
    now = p.evaluate(CONTROLS)
    flashes = sorted(set(first) - set(now))
    empty = p.evaluate("[].map.call(document.querySelectorAll('.oi-sk, [data-px].abs, .abs'), function (e) {"
                       " return (e.className || '').toString().slice(0, 40) + ':' + (e.textContent || '').trim(); })"
                       ".slice(0, 20)")
    if shot is not None:
        p.screenshot(path=str(shot), full_page=False)
    if idle_s:
        p.wait_for_timeout(idle_s * 1000)
    shifts = [x for x in p.evaluate("window.__shifts") if float(x.rsplit(" ", 1)[-1]) >= SHIFT_SEEN]
    return {"errors": sorted(set(errors)), "failed": sorted(set(failed)), "shifts": shifts, "logos": len(logos),
            "flashes": flashes, "empty": empty, "settle_ms": settle_ms,
            **({"asks": {a: {"n": n, "most": most.get(a, 0)} for a, n in sorted(asks.items())},
                "idle_s": idle_s} if idle_s else {})}


def run(out: Path, base: str, widths, idle_s: int) -> int:
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    got, bad = {}, []
    with sync_playwright() as pw:
        exe = os.environ.get("OI_CHROMIUM")
        b = pw.chromium.launch(**({"executable_path": exe} if exe else {}))
        for w in widths:
            #: ONE VISITOR'S BROWSER PER WIDTH, its pages one after another — the next page as a reader reaches it
            ctx = b.new_context(viewport={"width": w, "height": 860 if w < 900 else 900})
            #: A READER ONLY: nothing but GET reaches the product — Hyperliquid's public reads (POST `/info`) pass
            #: (skill `deployer-testnet`: without them the chart falls back and the walk reports a false defect)
            ctx.route("**/*", lambda r: r.abort() if r.request.method not in ("GET", "HEAD")
                      and r.request.url.startswith(base) else r.continue_())
            ctx.add_init_script(WATCH)
            for name, path in PAGES:
                p = ctx.new_page()
                try:
                    got[f"{name}-{w}"] = r = walk(p, base, path, idle_s=idle_s if path == IDLE_PAGE else 0,
                                                  shot=out / f"{name}-{w}.png")
                except Exception as exc:                # noqa: BLE001 — a page that fails to open is a finding
                    got[f"{name}-{w}"] = r = {"errors": [f"not walked: {type(exc).__name__}: {exc}"[:200]],
                                              "failed": [], "shifts": [], "flashes": [], "empty": [], "settle_ms": None}
                p.close()
                piled = [a for a, x in (r.get("asks") or {}).items() if x["most"] > 1]
                #: EVERY FINDING A READER SEES FAILS THE WALK (Codex review of a129f33b: a first walk's flashes became the
                #: reference) — an empty place excepted: « — » is often the designed state, listed for the review only
                big = [x for x in r["shifts"] if float(x.rsplit(" ", 1)[-1]) >= SHIFT_BAD]
                if r["errors"] or r["failed"] or r["flashes"] or piled or big:
                    bad.append(f"{name}-{w}")
                print(f"{name}-{w}: {len(r['errors'])} errors, {len(r['failed'])} failed, {len(r['flashes'])} flashes,"
                      f" {len(r['shifts'])} shifts, {len(r['empty'])} empty, {r['settle_ms']} ms"
                      + (f", piled {piled}" if piled else ""), flush=True)
            ctx.close()
        b.close()
    (out / "journeys.json").write_text(json.dumps({"base": base, "pages": got}, indent=1, sort_keys=True))
    print("with findings:", bad or "none")
    return 1 if bad else 0


def compare(before: Path, after: Path) -> int:
    a = json.loads((before / "journeys.json").read_text())["pages"]
    b = json.loads((after / "journeys.json").read_text())["pages"]
    new = []
    for page, x in sorted(b.items()):
        y = a.get(page, {})
        for k in ("errors", "failed", "flashes", "shifts", "empty"):
            more = sorted(set(map(str, x.get(k) or [])) - set(map(str, y.get(k) or [])))
            if more:
                new.append(f"{page}: new {k}: {more[:5]}")
        s0, s1 = y.get("settle_ms"), x.get("settle_ms")
        #: ONE LOAD'S TIME IS NOISY (Testnet's own pace: the same page 0.4 s then 3.5 s, 2026-11-21): slower only beyond 5 s
        #: and twice the last walk's
        if s0 and s1 and s1 > 5000 and s1 > 2 * s0:
            new.append(f"{page}: settles in {s1} ms (was {s0})")
        for api, n in (x.get("asks") or {}).items():
            was = (y.get("asks") or {}).get(api) or {}
            m = was.get("n", 0)
            if n["n"] > max(2 * m, m + 2):
                new.append(f"{page}: {api} asked {n['n']} times (was {m})")
            #: PILED NOW, NOT BEFORE (Codex review of b52f90f8: two at once without twice the asks went unsaid)
            if n.get("most", 0) > 1 >= was.get("most", 0):
                new.append(f"{page}: {api} piled, {n['most']} at once (was {was.get('most', 0)})")
    print("\n".join(new) or "nothing new")
    return 1 if new else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("run")
    s.add_argument("out", type=Path)
    s.add_argument("--base", default="http://127.0.0.1:8787/")
    s.add_argument("--widths", default="400,1280")
    s.add_argument("--idle", type=int, default=60)
    s = sub.add_parser("compare")
    s.add_argument("before", type=Path)
    s.add_argument("after", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "run":
        return run(a.out, a.base.rstrip("/") + "/", [int(x) for x in a.widths.split(",")], a.idle)
    return compare(a.before, a.after)


if __name__ == "__main__":
    sys.exit(main())
