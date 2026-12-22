"""MARKETS' TABLE IN A REAL BROWSER (framing 107, validated by Vincent on 2026-12-22): the script draws what the server
writes, for every list and period; an address opens what it names and nothing it does not know; each gesture kept in one
save, refused or failed said with « Try again »; a visitor's change opens Connect; the stars are the account's watchlist;
the order never moves under the pointer; no name kept ever becomes markup; Hyperliquid never asked."""
from __future__ import annotations

import json
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from openinterests.app import columns, ui
from tests import home_scene as S
from tests.ports import free_port
from tests.test_markets_columns_browser import ICON, SVG, browser  # noqa: F401

pytestmark = pytest.mark.part_unwaited

EVIL = '"><img src=x onerror=alert(1)>'
CAP, BASES, FACTS = S.real()
NOW = CAP["t_ms"] + 60_000
CODES = ("0Kz5Ab", "zzz000", "UUUUUU")
#: A CURVE FOR EVERY OTHER MARKET, some periods only
CURVES = {c: {w: CODES[(i + k) % 3] for k, w in enumerate(columns.TIMEFRAMES) if (i + k) % 4}
          for i, c in enumerate(CAP["ctx"]) if i % 2}


class Scene:
    """Markets rendered at the setting kept in `root`, served with the desk's endpoints. `answer`: another answer to the
    next saves (« down », 401), `asked`: each save received; `watch`: the account's watchlist."""

    def __init__(self, tmp_path, *, config=None, scope=None):
        from openinterests.app.web_decide import Desk
        self.root, self.site = tmp_path / "root", tmp_path / "site"
        self.root.mkdir()
        self.site.mkdir()
        self.cap, self.facts = CAP, dict(FACTS, curves=CURVES)
        self.answer, self.asked, self.watch = None, [], {"ok": True, "coins": ["BTC"], "v": 1}
        if config:
            columns.save_views(self.root, config, at_ms=1)
        if scope:
            columns.save_scope(self.root, scope, at_ms=1)
        self.desk = Desk.__new__(Desk)
        self.desk.service = type("S", (), {"_momentum": self.root})()
        self.desk.clock = lambda: NOW / 1000
        self.render()

    def render(self) -> str:
        for k, v in ui.pages([], capture=self.cap, now_ms=NOW, held={}, bases=BASES, config=columns.load(self.root),
                             extra=self.facts).items():
            (self.site / k).parent.mkdir(parents=True, exist_ok=True)
            (self.site / k).write_text(v)
        return (self.site / "markets" / "index.html").read_text()

    def post(self, path, body) -> tuple:
        self.asked.append((path.rsplit("/", 1)[1], body))
        if self.answer:
            return self.answer, {"ok": False}
        if path.endswith("/watchlist"):
            if body["v"] != self.watch["v"]:
                return 409, dict(self.watch, ok=False, stale=True)
            coins = [c for c in self.watch["coins"] if c != body["coin"]] + ([body["coin"]] if body["on"] else [])
            self.watch = {"ok": True, "coins": coins, "v": body["v"] + 1}
            return 200, self.watch
        return self.desk.set_scope(body) if path.endswith("/scope") else self.desk.set_columns(body)

    def serve(self) -> str:
        scene = self

        class H(SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=str(scene.site), **k)

            def log_message(self, *a):
                return

            def _json(self, code, out):
                data = json.dumps(out).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path.startswith("/api/markets/columns"):
                    return self._json(200, {"ok": True, **columns.load(scene.root)})
                if self.path.startswith("/api/watchlist"):
                    return self._json(200, scene.watch)
                if self.path.startswith("/asset/"):
                    return self._json(200, {})
                return super().do_GET()

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path.startswith("/api/usage"):
                    return self._json(200, {})
                if scene.answer == "down":
                    scene.asked.append((self.path.rsplit("/", 1)[1], body))
                    return self.connection.close()
                self._json(*scene.post(self.path, body))

        port = free_port()
        self.server = ThreadingHTTPServer(("127.0.0.1", port), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{port}/markets/"


def _open(browser, url, width=1280, query=""):  # noqa: F811
    p = browser.new_page(viewport={"width": width, "height": 900 if width >= 900 else 844})
    p.set_default_timeout(5000)
    p.errors, p.out = [], []
    p.on("pageerror", lambda e: p.errors.append(str(e)))
    p.on("request", lambda r: None if r.url.startswith("http://127.0.0.1") else p.out.append(r.url))
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(ICON, lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=SVG))
    #: THE PAGE'S CLOCK AT THE CAPTURE'S: on today's date the page would call it late
    p.add_init_script(f"{{const d=Date.now;const o={NOW}-d();Date.now=()=>d()+o;}}")
    p.goto(url + query)
    return p


def _settled(p):
    p.wait_for_function("!oiColumns.saving()&&!oiFilters.busy()")


def _open_list(p) -> str:
    return p.inner_text('.mls [aria-pressed="true"] span')


def _coins(p) -> list:
    return p.eval_on_selector_all("#oitable tr[data-coin]", "l=>l.map(r=>r.dataset.coin)")


def _conds(p) -> list:
    return [x.strip() for x in p.locator("#oifilters [data-edit]").all_inner_texts()]


def _item(p, words):
    p.locator(".cpop .mit", has_text=re.compile(rf"^{re.escape(words)}")).first.click()


#: SETTINGS A USER MAKES, drawn alike too: a page's own RSI over Trend's 4h list; Movers left with one list; a list with its
#: head's filter and four conditions
FULL = {"metric": "volume_x", "order": "highest", "window": "24h", "name": "Busy", "filter": {"op": "at_least", "v": ["0.1"]},
        "where": [{"metric": m, "window": w, "op": "at_least", "v": [v]} for m, w, v in (
            ("volume_usd", "24h", "1M"), ("price_change", "24h", "-90"), ("oi_change", "24h", "-90"), ("funding", "%/yr", "-900"))]}
MADE = [{"view": "trend", "custom": {"trend": {"columns": [columns.PROPOSED["trend"][2]]}},
         "scope": {"tf": "7d", "types": [], "where": [{"metric": "rsi", "op": "at_least", "v": ["75"]}]}},
        {"view": "movers", "custom": {"movers": {"columns": [columns.PROPOSED["movers"][0]]}}, "scope": columns.INITIAL_SCOPE},
        {"view": "positioning", "custom": {"positioning": {"columns": [FULL]}}, "scope": columns.INITIAL_SCOPE}]
CASES = [(v, None, tf) for v in columns.VIEW_IDS for tf in columns.TIMEFRAMES] \
    + [(v, i, "24h") for v in columns.VIEW_IDS for i in range(4)]


def test_the_script_draws_exactly_what_the_server_writes(tmp_path, browser):  # noqa: F811
    """Every theme at every period, every list alone: the two write one markup, or a figure changes with the first tap."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    rows = 0
    for config in [{"view": view, "custom": {} if i is None else {view: {"columns": [columns.PROPOSED[view][i]]}},
                    "scope": dict(columns.INITIAL_SCOPE, tf=tf)} for view, i, tf in CASES] + MADE:
        page = ui.pages([], capture=CAP, now_ms=NOW, held={}, bases=BASES, config=config, extra=scene.facts)["markets/index.html"]
        doc = json.loads(page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])
        #: THE BROWSER'S OWN WRITING OF BOTH: the server's markup parsed by it, the script's as it stands
        want, got = p.evaluate("""([html, d]) => {
          const box = m => { const c = m.cloneNode(true); c.querySelectorAll("script").forEach(x => x.remove());
            c.querySelectorAll("img").forEach(x => ["style","data-oi-first","data-oi-try"].forEach(a => x.removeAttribute(a)));
            c.querySelectorAll(".mstar").forEach(x => { x.removeAttribute("aria-pressed"); x.removeAttribute("aria-label"); });
            return c.innerHTML; };
          const D = oiColumns.ctx().D, C = oiColumns.config();
          D.config = d.config; D.stale = d.stale; C.view = d.config.view; C.custom = d.config.custom; C.scope = d.config.scope;
          C.v = C.scope_v = C.views_v = 0; C.phone = null; d.config.v = d.config.scope_v = d.config.views_v = 9;
          oiColumns.setView(C.view); oiColumns.refresh(d);
          return [box(new DOMParser().parseFromString(html, "text/html").querySelector(".oi-markets")), box(document.querySelector(".oi-markets"))]; }""",
                               [page, doc])
        assert got == want, config
        rows += got.count("<tr data-net")
    assert rows > 300 and p.errors == []


@pytest.mark.parametrize("query,view,name,tf", [
    ("?theme=trend&col=downtrend", "trend", "Downtrend 1d", None),
    ("?theme=movers&col=most-traded", "movers", "Most traded", "24h"),
    ("?theme=positioning&col=2&tf=7d", "positioning", "Longs pay", "7d"),
    ("?theme=levels&col=all", "levels", "All", "24h"),
    ("?theme=flows&type=Crypto,Gold<b>&tf=12h", "flows", None, "24h"),
    (f"?theme={EVIL}&col={EVIL}&tf={EVIL}&type={EVIL}", "levels", "All", "24h"),
    ("?theme=constructor&col=99", "levels", "All", "24h")])
def test_an_address_opens_what_it_names_only_known_words_nothing_saved(tmp_path, browser, query, view, name, tf):  # noqa: F811
    from urllib.parse import quote
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query=quote(query, safe="?&=,"))
    assert p.get_attribute("#oithemes .on", "data-view") == view
    assert name is None or _open_list(p) == name
    assert p.locator('#oictl [aria-pressed="true"]').all_inner_texts() == ([tf] if tf else [])
    assert scene.asked == [] and p.errors == [] and p.locator('.oi-markets img[src="x"]').count() == 0
    if "Crypto" in query:
        assert "Crypto" == p.inner_text('#oifilters [data-g="types"]').strip() and not [c for c in _coins(p) if ":" in c]


def test_a_name_kept_is_text_never_markup(tmp_path, browser):  # noqa: F811
    spec = dict(columns.PROPOSED["positioning"][2], name=EVIL)
    scene = Scene(tmp_path, config={"view": "positioning", "custom": {"positioning": {"columns": [spec]}}})
    p = _open(browser, scene.serve())
    p.evaluate("oiColumns.draw()")
    assert _open_list(p) == EVIL
    p.click('.mls [aria-pressed="true"]')
    _item(p, "Rename")
    assert p.input_value(".cpop input") == EVIL and p.locator('img[src="x"]').count() == 0 and p.errors == []


def test_all_changes_every_list_of_the_theme_in_one_save(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    before = p.inner_text('.mls [data-l="-1"] b')
    p.click('#oifilters [data-edit="level"]')
    _item(p, "Within 0.5%")
    _settled(p)
    kept = columns.load(scene.root)
    assert [c["pct"] for c in columns.view_columns(kept)] == ["0.5"] * 4
    #: THEIR NAMES KEPT, and « Within 0.5% » said once for all
    assert [c["name"] for c in columns.view_columns(kept)] == [c["name"] for c in columns.PROPOSED["levels"]]
    assert _conds(p)[0] == "Within 0.5%" and int(p.inner_text('.mls [data-l="-1"] b')) < int(before)
    assert [a for a, _ in scene.asked] == ["columns"]


def test_within_is_changed_never_cut_and_the_list_stays_itself(tmp_path, browser):  # noqa: F811
    """« Any distance » cannot be kept yet: no × on « Within 1% », in All as in a list; its value changed, the page read
    again shows the same list, its name, and Reset still gives the product's back."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=levels&col=1")
    for at in ("-1", "0", "1"):
        p.click(f'.mls [data-l="{at}"]')
        assert p.locator('#oifilters [data-edit="level"]').count() == 1 and p.locator('#oifilters [data-cut="level"]').count() == 0
    p.click('.mls [aria-pressed="true"]')
    assert p.locator(".cpop", has_text="Within 1%").locator('[aria-label^="Remove Within"]').count() == 0
    p.keyboard.press("Escape")
    p.click('#oifilters [data-edit="level"]')
    _item(p, "Within 0.5%")
    _settled(p)
    scene.render()
    p.reload()
    assert _open_list(p) == "Prev week" and _conds(p)[0] == "Within 0.5%"
    p.click('.mls [aria-pressed="true"]')
    _item(p, "Reset")
    _settled(p)
    assert "levels" not in columns.load(scene.root)["custom"]


def test_all_says_only_what_every_row_answers(tmp_path, browser):  # noqa: F811
    """Movers' All is every market the page admits: « Change above 0% », asked by its one list left, is not said."""
    scene = Scene(tmp_path, config=MADE[1])
    p = _open(browser, scene.serve(), query="?theme=movers&col=all")
    assert _conds(p) == ["24h volume from $5M"]
    p.click('.mls [data-l="0"]')
    assert _conds(p) == ["Change above 0%", "24h volume from $5M"]


def test_a_list_with_its_head_s_filter_and_four_conditions_is_renamed_whole(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path, config=MADE[2])
    p = _open(browser, scene.serve())
    assert len(_conds(p)) == 6
    p.click('.mls [aria-pressed="true"]')
    _item(p, "Rename")
    p.fill(".cpop input", "Mine")
    p.keyboard.press("Enter")
    _settled(p)
    [kept] = columns.view_columns(columns.load(scene.root))
    assert p.locator(".mtoast").count() == 0 and kept["name"] == "Mine"
    assert kept["filter"] == FULL["filter"] and [c["metric"] for c in kept["where"]] == [c["metric"] for c in FULL["where"]]


@pytest.mark.parametrize("menu", [("Ranked by", "Volatility"), ("Order", "Lowest first"), ("Reset",)])
def test_what_a_list_s_menu_chooses_is_what_is_shown_the_head_s_sort_gone(tmp_path, browser, menu):  # noqa: F811
    scene = Scene(tmp_path, config={"view": "movers", "custom": {"movers": {"columns": [
        dict(columns.PROPOSED["movers"][0], order="largest"), *columns.PROPOSED["movers"][1:]]}}})
    p = _open(browser, scene.serve(), query="?theme=movers&col=0")
    p.click('#oitable [data-sort="oi"]')
    p.click('.mls [aria-pressed="true"]')
    for word in menu:
        _item(p, word)
    _settled(p)
    want = {"Ranked by": "volatility", "Order": "price_change", "Reset": "price_change"}[menu[0]]
    assert p.get_attribute("#oitable th.sorted [data-sort]", "data-sort") == want


def test_a_new_list_is_shown_in_its_own_order(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path, config={"view": "positioning", "custom": {"positioning": {"columns": list(columns.PROPOSED["positioning"][:3])}}})
    p = _open(browser, scene.serve(), query="?theme=positioning&col=0")
    p.click('#oitable [data-sort="oi"]')
    p.click('.mls [data-g="new"]')
    _item(p, "Ranked by")
    _item(p, "Volume")
    _settled(p)
    assert p.get_attribute("#oitable th.sorted [data-sort]", "data-sort") == "volume_usd"


def test_above_nothing_from_the_menu_is_above_as_gainers(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers")
    for typed in (False, True):
        p.click('#oifilters [data-g="add"]')
        _item(p, "Change")
        if typed:
            p.fill(".cpop input >> nth=0", "")
            p.fill(".cpop input >> nth=1", "0")
            p.keyboard.press("Enter")
        else:
            _item(p, "Above 0%")
        _settled(p)
        c = columns.load(scene.root)["scope"]["where"][-1]
        assert (c["op"], c["v"]) == ("below" if typed else "above", ["0"])


@pytest.mark.parametrize("width", [1280, 400])
def test_the_home_s_links_open_their_list_at_their_period(tmp_path, browser, width):  # noqa: F811
    """`tf` and `col=all` as the Home writes them; a list without All, or an unknown word, opens as without."""
    scene = Scene(tmp_path, scope=dict(columns.INITIAL_SCOPE, tf="4h"))
    url = scene.serve()
    for query, name, tf in (("?theme=levels&col=all&tf=7d", "All", "7d"), ("?theme=movers&col=all&tf=1h", "All", "1h"),
                            ("?theme=movers&col=losers&tf=30d", "Losers", "4h")):
        p = _open(browser, url, width=width, query=query)
        assert _open_list(p) == name
        assert p.inner_text(('#oictl' if width > 900 else '#oicbar') + ' [aria-pressed="true"]') == tf
        p.close()
    p = _open(browser, url, width=width, query="?theme=positioning&col=all")
    assert _open_list(p) != "All" and scene.asked == []


def test_a_period_visited_is_not_kept_by_a_filter_changed_later(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers&col=all&tf=7d&type=Crypto")
    p.click('#oifilters [data-g="add"]')
    _item(p, "Open interest")
    _item(p, "From $20M")
    _settled(p)
    kept = columns.load(scene.root)["scope"]
    assert kept["tf"] == "24h" and kept["types"] == [] and len(kept["where"]) == 2
    #: THE WHOLE SETTING IS SENT, the kept period and types with the filter: a former release reads it whole
    assert {k: scene.asked[0][1][k] for k in ("tf", "types", "where")} == {k: kept[k] for k in ("tf", "types", "where")}
    #: THE VISIT GOES ON
    assert p.inner_text('#oictl [aria-pressed="true"]') == "7d" and p.inner_text('#oifilters [data-g="types"]').strip() == "Crypto"
    p.click('#oictl [data-tf="1h"]')
    _settled(p)
    assert columns.load(scene.root)["scope"]["tf"] == "1h" and columns.load(scene.root)["scope"]["types"] == []
    assert scene.asked[1][1]["where"] == kept["where"] and scene.asked[1][1]["types"] == []


def test_a_range_s_dot_keeps_off_the_figure_beside_it_on_a_phone(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), width=400, query="?theme=levels&col=all")
    gaps = p.evaluate("""[...document.querySelectorAll('#oitable tr[data-coin]')].map(r=>{const d=r.querySelector('.m-rg b'),f=r.querySelector('.fb');
      return d&&f?f.getBoundingClientRect().right-76-d.getBoundingClientRect().right:99})""")
    assert gaps and min(gaps) >= 8


def test_a_list_changed_from_its_menu_is_kept_and_reset_gives_it_back(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers&col=gainers")
    p.click('.mls [aria-pressed="true"]')
    _item(p, "Ranked by")
    _item(p, "Volatility")
    _item(p, "Order")
    _item(p, "Lowest first")
    p.keyboard.press("Escape")
    _settled(p)
    first = columns.load(scene.root)["custom"]["movers"]["columns"][0]
    assert (first["metric"], first["order"], first["window"]) == ("volatility", "lowest", "1D")
    assert "Volatility" in p.inner_text("#oitable thead") and first["where"] == columns.PROPOSED["movers"][0]["where"]
    p.click('.mls [aria-pressed="true"]')
    _item(p, "Reset")
    _settled(p)
    assert "movers" not in columns.load(scene.root)["custom"]


def test_a_list_removed_comes_back_from_new_list(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=positioning&col=2")
    p.click('.mls [aria-pressed="true"]')
    _item(p, "Remove")
    _settled(p)
    assert [c["name"] for c in columns.view_columns(columns.load(scene.root))] == [
        "OI rising as price rises", "OI rising as price falls", "Shorts pay"]
    p.click('.mls [data-g="new"]')
    _item(p, "Longs pay")
    _settled(p)
    assert _open_list(p) == "Longs pay" and len(columns.view_columns(columns.load(scene.root))) == 4


def test_a_page_filter_typed_is_kept_a_word_is_refused(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers")
    p.click('#oifilters [data-g="add"]')
    _item(p, "Open interest")
    p.fill(".cpop input >> nth=0", "a lot")
    p.keyboard.press("Enter")
    assert p.get_attribute(".cpop input >> nth=0", "aria-invalid") == "true" and scene.asked == []
    p.fill(".cpop input >> nth=0", "1,5M")
    p.fill(".cpop input >> nth=1", "$2B")
    p.keyboard.press("Enter")
    _settled(p)
    assert columns.load(scene.root)["scope"]["where"][-1] == {"metric": "oi", "op": "between", "v": ["1.5M", "2B"]}
    assert "OI $1.5M to $2B" in _conds(p)
    p.click('#oifilters [data-cut="page:1"]')
    _settled(p)
    assert columns.load(scene.root)["scope"]["where"] == [columns.FLOOR]


def test_trend_reads_the_day_whatever_the_period_kept_and_leaves_it(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path, scope=dict(columns.INITIAL_SCOPE, tf="7d"))
    p = _open(browser, scene.serve(), query="?theme=trend&col=uptrend")
    f = p.evaluate("()=>{const F=oiColumns.ctx().F,c=document.querySelector('#oitable [data-coin]').dataset.coin;"
                   "return [document.querySelector('#oitable .m-ch:not(th)').textContent,F[c].t['price_change|24h']]}")
    assert f[0] == f[1] and p.locator("#oictl [data-tf]").count() == 0
    p.click('#oithemes [data-view="movers"]')
    assert p.inner_text('#oictl [aria-pressed="true"]') == "7d"


@pytest.mark.parametrize("answer", ["down", 500])
def test_a_change_not_saved_comes_back_and_try_again_makes_it(tmp_path, browser, answer):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers")
    scene.answer = answer
    p.click('#oictl [data-tf="1h"]')
    p.wait_for_selector(".mtoast")
    assert p.inner_text(".mtoast span") == "Not saved" and p.inner_text('#oictl [aria-pressed="true"]') == "24h"
    scene.answer = None
    p.click(".mtoast button")
    _settled(p)
    assert columns.load(scene.root)["scope"]["tf"] == "1h" and p.inner_text('#oictl [aria-pressed="true"]') == "1h"


def test_a_change_over_another_page_s_is_said_the_kept_setting_shown(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers")
    columns.save_scope(scene.root, dict(columns.INITIAL_SCOPE, tf="4h"), at_ms=NOW + 5)
    p.click('#oictl [data-tf="1h"]')
    p.wait_for_selector(".mtoast")
    assert p.inner_text(".mtoast span") == "Changed on another page" and p.inner_text('#oictl [aria-pressed="true"]') == "4h"
    #: NOTHING TO WRITE OVER IT WITH: he does it again, on what the other page kept
    assert p.locator(".mtoast button").count() == 0
    p.click('#oictl [data-tf="1h"]')
    _settled(p)
    assert columns.load(scene.root)["scope"]["tf"] == "1h"


def _renamed_elsewhere(scene):
    """Another page renames Losers « Falling »."""
    now = columns.load(scene.root)
    cols = [dict(c) for c in columns.PROPOSED["movers"]]
    cols[1]["name"] = "Falling"
    columns.save(scene.root, {"view": "movers", "custom": {"movers": {"columns": cols}}, "views_v": now.get("views_v")}, at_ms=NOW)


def _drop_the_condition(p):
    p.click('#oifilters [data-cut="own:0"]')


def test_a_list_changed_over_another_page_s_never_erases_it(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers&col=0")
    _renamed_elsewhere(scene)
    _drop_the_condition(p)
    p.wait_for_selector(".mtoast")
    assert p.inner_text(".mtoast span") == "Changed on another page" and p.locator(".mtoast button").count() == 0
    assert "Falling" in p.inner_text(".mls") and "Change above 0%" in _conds(p)
    _drop_the_condition(p)
    _settled(p)
    got = columns.view_columns(columns.load(scene.root))
    assert got[1]["name"] == "Falling" and not got[0].get("where")


def test_a_second_change_that_fails_leaves_the_first_as_saved(tmp_path, browser):  # noqa: F811
    """Two changes in a row, the first saved, the second refused by the network: the first stays on screen, and « Try
    again » is sent with the version its save returned."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers&col=0")
    p.evaluate("""()=>{const f=window.fetch;let n=0;window.fetch=(u,o)=>{if(!o||!/markets.columns/.test(u)||o.method!=='POST')return f(u,o);
      n++;return n===1?new Promise(r=>setTimeout(r,300)).then(()=>f(u,o)):n===2?Promise.reject(new Error('down')):f(u,o)}}""")
    _drop_the_condition(p)
    p.click('.mls [data-l="1"]')
    _drop_the_condition(p)
    p.wait_for_selector(".mtoast button")
    where = lambda: [bool(c.get("where")) for c in p.evaluate("oiColumns.config().columns")][:2]       # noqa: E731
    assert where() == [False, True]
    p.click(".mtoast button")
    _settled(p)
    assert p.locator(".mtoast").count() == 0 and where() == [False, False]
    assert [bool(c.get("where")) for c in columns.view_columns(columns.load(scene.root))][:2] == [False, False]


@pytest.mark.parametrize("what", ["list", "period"])
def test_try_again_after_a_failure_never_writes_over_what_another_page_kept_since(tmp_path, browser, what):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers&col=0")
    scene.answer = 500
    _drop_the_condition(p) if what == "list" else p.click('#oictl [data-tf="1h"]')
    p.wait_for_selector(".mtoast button")
    scene.answer = None
    _renamed_elsewhere(scene) if what == "list" else columns.save_scope(scene.root, dict(columns.INITIAL_SCOPE, tf="4h"), at_ms=NOW)
    #: THE MINUTE BROUGHT THE OTHER'S VERSION before he taps « Try again »
    page = scene.render()
    p.evaluate("d=>oiColumns.refresh(d)", json.loads(page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0]))
    p.click(".mtoast button")
    _settled(p)
    kept = columns.load(scene.root)
    if what == "list":
        assert columns.view_columns(kept)[1]["name"] == "Falling"
    else:
        assert kept["scope"]["tf"] == "4h"


def test_a_visitor_s_change_opens_connect_and_changes_nothing(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers")
    scene.answer = 401
    p.evaluate("window.oiAsked=0;window.oiWalletLoad=f=>f();window.oiWallet={open:()=>{window.oiAsked++}}")
    p.click('#oictl [data-tf="1h"]')
    p.wait_for_function("oiAsked===1")
    assert p.inner_text('#oictl [aria-pressed="true"]') == "24h" and p.locator(".mtoast").count() == 0
    p.locator(".mstar").first.click()
    p.wait_for_function("oiAsked===2")
    assert p.locator('.mstar[aria-pressed="true"]').count() == 0
    #: READING IS FREE: a theme, a list, a head sorted ask nothing
    p.click('#oithemes [data-view="flows"]')
    p.click('.mls [data-l="1"]')
    p.click('#oitable [data-sort="volume_usd"]')
    assert p.evaluate("oiAsked") == 2 and _open_list(p) == "Spot selling"


def test_a_star_adds_to_the_watchlist_again_on_a_list_changed_elsewhere(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers&col=most-traded")
    p.wait_for_selector('.mstar[data-star="BTC"][aria-pressed="true"]')
    assert p.get_attribute('.mstar[data-star="ETH"]', "aria-label") == "Add ETH to watchlist"
    scene.watch = {"ok": True, "coins": ["BTC", "SOL"], "v": 7}
    p.click('.mstar[data-star="ETH"]')
    p.wait_for_selector('.mstar[data-star="SOL"][aria-pressed="true"]')
    assert scene.watch["coins"] == ["BTC", "SOL", "ETH"]
    assert p.get_attribute('.mstar[data-star="ETH"]', "aria-label") == "Remove ETH from watchlist"
    #: A STAR IS NOT THE ROW: the page stays
    assert p.url.endswith("/markets/")


def test_the_agent_s_market_has_an_empty_star_and_one_tap_keeps_it(tmp_path, browser):  # noqa: F811
    """Story 8.2, AW-REQ-34: filled for his own only; the tap asks for the star, never for a removal."""
    scene = Scene(tmp_path)
    scene.watch = {"ok": True, "coins": ["BTC", "ETH"], "v": 1, "agent": {"ETH": {"criterion": "results"}}}
    p = _open(browser, scene.serve(), query="?theme=movers&col=most-traded")
    p.wait_for_selector('.mstar[data-star="BTC"][aria-pressed="true"]')
    eth = '.mstar[data-star="ETH"]'
    assert (p.get_attribute(eth, "aria-pressed"), p.get_attribute(eth, "aria-label")) == ("false", "Keep ETH on watchlist")
    p.click(eth)
    p.wait_for_selector(eth + '[aria-pressed="true"]')
    p.wait_for_function("!oiColumns.saving()")
    assert [x[1]["on"] for x in scene.asked if x[1].get("coin") == "ETH"] == [True] and p.errors == []


def test_stars_tapped_while_one_is_written_are_all_kept(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers&col=most-traded")
    p.wait_for_selector('.mstar[data-star="BTC"][aria-pressed="true"]')
    p.evaluate("""()=>{const f=window.fetch;window.fetch=(u,o)=>o&&/watchlist/.test(u)?new Promise(r=>setTimeout(r,150)).then(()=>f(u,o)):f(u,o);
      for(const c of ['ETH','SOL','BTC'])document.querySelector(`.mstar[data-star="${c}"]`).click()}""")
    assert p.locator('.mstar[aria-pressed="true"]').count() == 2
    for _ in range(60):
        if len(scene.asked) == 3 and scene.watch["v"] == 4:
            break
        p.wait_for_timeout(50)
    p.wait_for_timeout(200)
    assert scene.watch["coins"] == ["ETH", "SOL"] and p.locator('.mstar[aria-pressed="true"]').count() == 2


def test_a_head_sorts_for_the_visit_then_the_other_way_then_the_list_s_own(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=positioning&col=0")
    own = _coins(p)
    for said in ("descending", "ascending"):
        p.click('#oitable [data-sort="volume_usd"]')
        assert p.get_attribute("#oitable th.sorted", "aria-sort") == said and sorted(_coins(p)) == sorted(own)
    p.click('#oitable [data-sort="volume_usd"]')
    assert _coins(p) == own and scene.asked == []


def test_the_order_never_moves_under_the_pointer(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=movers&col=most-traded")
    was = _coins(p)
    p.hover(f'#oitable tr[data-coin="{was[3]}"]', force=True)
    p.evaluate("""c=>{const x=oiColumns.ctx(),d=JSON.parse(JSON.stringify({facts:x.F,states:{},hrefs:{},config:oiColumns.config()}));
      d.facts[c].v['volume_usd|24h']=9e15;d.facts[c].t['volume_usd|24h']='$9000T';oiColumns.refresh(d)}""", was[3])
    assert _coins(p) == was and "$9000T" in p.inner_text(f'tr[data-coin="{was[3]}"]')      # the figure at once
    p.mouse.move(5, 5)
    p.wait_for_function("c=>document.querySelector('#oitable [data-coin]').dataset.coin===c", arg=was[3])


def test_back_from_an_asset_the_list_its_sort_and_its_rows_as_left(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), width=400, query="?theme=movers&col=most-traded")
    p.click(".mcb [data-g=sort]")
    _item(p, "Funding APR")
    p.click('[data-g="more"]')
    seen, n = _coins(p)[:5], len(_coins(p))
    assert n > columns.TOP
    p.evaluate("window.scrollTo(0,1500)")
    p.wait_for_timeout(300)
    p.reload()
    p.wait_for_function("Math.abs(scrollY-1500)<4")
    assert _open_list(p) == "Most traded" and len(_coins(p)) == n and _coins(p)[:5] == seen


def test_the_keyboard_opens_a_menu_moves_in_it_and_comes_back(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.focus('#oifilters [data-g="types"]')
    p.keyboard.press("Enter")
    assert p.evaluate("!!document.activeElement.closest('.cpop')")
    p.keyboard.press("Escape")
    assert p.locator(".cpop").count() == 0 and p.evaluate("document.activeElement.dataset.g") == "types"


def test_nothing_is_asked_of_hyperliquid_but_the_logos(tmp_path, browser):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    for v in columns.VIEW_IDS:
        p.click(f'#oithemes [data-view="{v}"]')
    p.wait_for_timeout(300)
    assert [u for u in p.out if not ICON.match(u) and "api.hyperliquid" in u and "/info" in u] == []


@pytest.mark.parametrize("width", [360, 400, 900, 1024, 1280, 1440])
def test_no_theme_scrolls_sideways(tmp_path, browser, width):  # noqa: F811
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), width=width)
    for v in columns.VIEW_IDS:
        p.click(f'#oithemes [data-view="{v}"]')
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (v, width)
        assert p.evaluate("(()=>{const t=document.querySelector('.mt').getBoundingClientRect();return t.right<=innerWidth+1})()"), (v, width)
