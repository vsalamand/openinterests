"""THE PROOF TOOL TAKES BEFORE AND AFTER THE SAME WAY (plan A3, lot 0): `scripts/capture_screens.py refs` shoots every
pinned page — Strategies › Ideas' and the Playbook's too —, answers a page's `/api/*` from its scene's double
(`<stem>.part.json` beside the reference) instead of 404, waits until the page says its account's part is in place
(`<html data-oi-part="wait">` gone) and shoots each menu a page offers open — the account chip's, the filters', a
column's."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("capture_screens", ROOT / "scripts" / "capture_screens.py")
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)


def test_every_folder_of_pinned_pages_is_shot():
    """Every folder whose pages are pinned for Vincent (a `VALIDATED.json` beside its pages) that the plan names."""
    for folder in ("tests/fixtures/strategies_ideas/web", "tests/fixtures/ideas/web", "tests/fixtures/momentum/web",
                   "tests/fixtures/manual/web", "tests/fixtures/strategies/web", "tests/fixtures/momentum/journeys"):
        assert folder in cs.REFS, folder


def test_a_page_s_api_is_answered_from_its_double_and_404_without():
    api = {"/api/account/part": {"account": "0xa"}}
    assets = {"oi.css": "css", "oi.js": "js"}
    assert cs.answer("", "<p>page", api, assets) == (200, "<p>page", "text/html")
    assert cs.answer("oi.css", "<p>page", api, assets) == (200, "css", "text/css")
    status, body, kind = cs.answer("api/account/part", "<p>page", api, assets)
    assert (status, json.loads(body), kind) == (200, {"account": "0xa"}, "application/json")
    assert cs.answer("api/asset/view", "<p>page", api, assets)[0] == 404
    assert cs.answer("api/account/part", "<p>page", {}, assets)[0] == 404
    assert cs.answer("nothing.js", "<p>page", api, assets)[0] == 404


def test_a_double_is_its_reference_s_and_names_api_routes_only():
    """A double sits beside the page it answers for, a JSON object of `/api/…` routes; never an orphan."""
    for folder in cs.REFS:
        for f in (ROOT / folder).glob(f"*{cs.DOUBLE}"):
            assert f.with_name(f.name[:-len(cs.DOUBLE)] + ".html").exists(), f"{f} answers for no page"
            doc = json.loads(f.read_text())
            assert isinstance(doc, dict) and doc and all(k.startswith("/api/") for k in doc), f


def test_a_page_s_double_is_read_beside_it(tmp_path):
    page = tmp_path / "screener.html"
    page.write_text("<p>")
    assert cs.doubles(page) == {}
    (tmp_path / "screener.part.json").write_text(json.dumps({"/api/account/part": {"chip": ""}}))
    assert cs.doubles(page) == {"/api/account/part": {"chip": ""}}


#: A PAGE THAT WAITS FOR ITS PART: paints its body from the double once read, then says it is in place; a chip menu
PAGE = """<!doctype html><html data-oi-part="wait"><body style="margin:0;background:#fff">
<button class="achip" data-sheet="m" style="width:80px;height:30px">A</button><div id="menu" class="cpop" hidden
 style="height:200px;background:#00f"></div>
<script>
document.querySelector(".achip").addEventListener("click",function(){document.getElementById("menu").hidden=false;});
fetch("/api/account/part").then(function(r){return r.json();}).then(function(j){
  document.body.style.background=j.colour;document.documentElement.removeAttribute("data-oi-part");});
</script></body></html>"""


@pytest.mark.render
def test_refs_shoots_the_page_filled_from_its_double_and_its_menu_open(tmp_path):
    from PIL import Image
    refs = tmp_path / "fixtures"
    refs.mkdir()
    (refs / "acct.html").write_text(PAGE)
    (refs / "acct.part.json").write_text(json.dumps({"/api/account/part": {"colour": "#ff0000"}}))
    (refs / "plain.html").write_text("<!doctype html><body style='background:#0f0'>plain")
    out = tmp_path / "out"
    assert cs.refs(out, [1280], folders=(str(refs),)) == 0
    shots = sorted(p.name for p in out.glob("*.png"))
    assert shots == ["fixtures-acct-1280-chip.png", "fixtures-acct-1280.png", "fixtures-plain-1280.png"]
    #: FILLED: the double's colour, never the page's common white
    assert Image.open(out / "fixtures-acct-1280.png").convert("RGB").getpixel((600, 400)) == (255, 0, 0)
    #: THE MENU OPEN in its own shot
    assert Image.open(out / "fixtures-acct-1280-chip.png").convert("RGB").getpixel((10, 100)) == (0, 0, 255)


@pytest.mark.render
def test_a_page_never_filled_fails_the_proof(tmp_path):
    refs = tmp_path / "fixtures"
    refs.mkdir()
    (refs / "acct.html").write_text(PAGE)                  # no double: the part never comes, the page waits
    assert cs.refs(tmp_path / "out", [1280], folders=(str(refs),), patience_s=0.5) == 1
    assert not list((tmp_path / "out").glob("*.png"))      # an unfilled page is never shot


#: FILLED AT ITS FIRST LOAD, NEVER AGAIN (Codex on b34ff2c8): a menu's reload that never fills is never shot as filled
ONCE = PAGE.replace('fetch("/api/account/part")', 'if(window.name==="seen")throw 0;window.name="seen";'
                    'fetch("/api/account/part")')
#: A PAGE THAT KEEPS A CHOICE ON THE DEVICE paints it: blue once a former page left it, white otherwise
KEEPS = ('<!doctype html><body style="margin:0"><script>try{if(localStorage.getItem("k")||sessionStorage.getItem("k"))'
         'document.body.style.background="#00f";localStorage.setItem("k","1");sessionStorage.setItem("k","1");}'
         'catch(e){}</script></body>')


@pytest.mark.render
def test_no_page_reads_what_a_former_page_left_on_the_device(tmp_path):
    from PIL import Image
    refs = tmp_path / "fixtures"
    refs.mkdir()
    for name in ("a", "b"):
        (refs / f"{name}.html").write_text(KEEPS)
    out = tmp_path / "out"
    assert cs.refs(out, [1280], folders=(str(refs),)) == 0
    for name in ("a", "b"):
        assert Image.open(out / f"fixtures-{name}-1280.png").convert("RGB").getpixel((5, 5)) == (255, 255, 255)


@pytest.mark.render
def test_a_menu_s_reload_never_filled_fails_the_proof_and_is_not_shot(tmp_path):
    refs = tmp_path / "fixtures"
    refs.mkdir()
    (refs / "acct.html").write_text(ONCE)
    (refs / "acct.part.json").write_text(json.dumps({"/api/account/part": {"colour": "#ff0000"}}))
    out = tmp_path / "out"
    assert cs.refs(out, [1280], folders=(str(refs),), patience_s=0.5) == 1
    assert sorted(p.name for p in out.glob("*.png")) == ["fixtures-acct-1280.png"]


@pytest.mark.render
def test_a_menu_that_does_not_open_fails_the_proof_and_is_not_shot(tmp_path):
    """A trigger clicked is no menu open (Codex on 82f1c89d): its open menu (`.cpop`) is seen, or the run fails."""
    refs = tmp_path / "fixtures"
    refs.mkdir()
    (refs / "acct.html").write_text(PAGE.replace('addEventListener("click"', 'addEventListener("dblclick"'))
    (refs / "acct.part.json").write_text(json.dumps({"/api/account/part": {"colour": "#ff0000"}}))
    out = tmp_path / "out"
    assert cs.refs(out, [1280], folders=(str(refs),)) == 1
    assert sorted(p.name for p in out.glob("*.png")) == ["fixtures-acct-1280.png"]


def _shots(folder: Path, names, *, complete=True) -> Path:
    folder.mkdir()
    for n in names:
        (folder / n).write_bytes(_png())
    (folder / cs.MANIFEST).write_text(json.dumps({"complete": complete, "images": sorted(names)}))
    return folder


def _png() -> bytes:
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (4, 4), (1, 2, 3)).save(b, "PNG")
    return b.getvalue()


@pytest.mark.render                                         # Pillow: the render lane's
def test_the_comparison_reads_only_complete_runs_and_their_every_image(tmp_path):
    """Two runs that failed alike, two empty folders, a run without its record: never « identical » (Codex on
    82f1c89d). A complete run's every image compared, none missing."""
    a = _shots(tmp_path / "a", ["web-x-1280.png", "web-y-1280.png"])
    assert cs.diff(a, _shots(tmp_path / "b", ["web-x-1280.png", "web-y-1280.png"]), None) == 0
    assert cs.diff(a, _shots(tmp_path / "c", ["web-x-1280.png"]), None) == 1                    # one image fewer
    assert cs.diff(a, _shots(tmp_path / "d", ["web-x-1280.png", "web-y-1280.png"], complete=False), None) == 1
    assert cs.diff(_shots(tmp_path / "e", [], complete=True), _shots(tmp_path / "f", []), None) == 1   # nothing compared
    g = tmp_path / "g"
    g.mkdir()
    (g / "web-x-1280.png").write_bytes(_png())
    (g / "web-y-1280.png").write_bytes(_png())
    assert cs.diff(a, g, None) == 1                                                             # no record of its run
    assert cs.diff(a, _shots(tmp_path / "h", ["web-x-1280.png", "web-y-1280.png"]), tmp_path / "nowhere") == 1
    #: A SECOND BASELINE OF ANOTHER INVENTORY never answers for the first (Codex on 347cbfc3)
    assert cs.diff(a, _shots(tmp_path / "i", ["web-x-1280.png", "web-y-1280.png"]),
                   _shots(tmp_path / "j", ["web-x-1280.png"])) == 1


@pytest.mark.render
def test_refs_records_its_run(tmp_path):
    refs = tmp_path / "fixtures"
    refs.mkdir()
    (refs / "plain.html").write_text("<!doctype html><body>plain")
    (refs / "acct.html").write_text(PAGE)                  # never filled
    out = tmp_path / "out"
    assert cs.refs(out, [1280], folders=(str(refs),), patience_s=0.5) == 1
    got = json.loads((out / cs.MANIFEST).read_text())
    assert got == {"complete": False, "images": ["fixtures-plain-1280.png"], "failed": ["fixtures-acct-1280"]}


def test_a_folder_holding_former_shots_is_refused(tmp_path):
    """An earlier run's image never stands for one this run did not take (Codex on b34ff2c8)."""
    out = tmp_path / "out"
    out.mkdir()
    (out / "web-screener-1280-chip.png").write_bytes(b"")
    assert cs.refs(out, [1280], folders=()) == 2
