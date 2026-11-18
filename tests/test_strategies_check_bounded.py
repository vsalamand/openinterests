"""THE BUILDER'S CHECK, ONE AT A TIME FOR THE MACHINE (plan A6, lot 6, simplified 2026-11-17).

« Check » (`/api/strategies/ideas-preview`) judges a simple strategy on every market the facts pass keeps. With every
account able to ask it, the editor runs one at a time for the whole machine: a second asked meanwhile, from any
account, is refused at once with its reason — never queued, never run beside the first —, as the composed preview
already is (`strategy_editor.previewer`). The next one asked after it runs."""
from __future__ import annotations

import importlib.util
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _editor():
    spec = importlib.util.spec_from_file_location("strategy_editor", ROOT / "scripts" / "machine" / "strategy_editor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_second_check_meanwhile_is_refused_at_once_and_the_next_one_runs(tmp_path):
    se = _editor()
    from openinterests.research.strategies import editor as ed
    started, release, ran = threading.Event(), threading.Event(), []

    def slow(body, now_ms):
        ran.append(body["who"])
        started.set()
        release.wait(5)
        return {"ok": body["who"]}
    check = se.checker(tmp_path, check=slow)
    first = threading.Thread(target=lambda: check({"who": "A"}))
    first.start()
    assert started.wait(5)
    with pytest.raises(ed.Refused, match="^Check busy · try again in a moment$"):
        check({"who": "B"})
    release.set()
    first.join(5)
    assert check({"who": "C"}) == {"ok": "C"} and ran == ["A", "C"]


def test_a_check_never_reads_a_strategy_its_account_may_not(tmp_path, monkeypatch):
    """Codex adversarial review of the opening: Check (`ideas.check`) read the id it was sent — another account's archived
    strategy lent its production, an id that does not exist none. An id the account may not read is no id."""
    import json
    from openinterests.account import request as R
    from openinterests.research.momentum_breakout import account_files as af
    from openinterests.research.strategies import starting, store
    from tests.test_account_routes import SIMPLE
    se = _editor()
    A, B, now = "0x" + "a1" * 20, "0x" + "b7" * 20, "2026-11-18T00:00:00.000Z"
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    (tmp_path / af.OPERATOR).write_text(json.dumps({"address": A}))
    with af.serving(A):
        for ident in ("a-pub", "a-arch"):
            store.create(tmp_path, ident=ident, name=ident, rules=starting.simple_rules(SIMPLE), now=now)
            store.save(tmp_path, ident, now=now)
        store.archive(tmp_path, "a-arch", now=now)
    check = se.checker(tmp_path, check=lambda body, now_ms: {"id": body.get("id")})
    with af.serving(B):
        assert [check({"id": i}) for i in ("a-arch", "never-was", "a-pub")] == [{"id": None}, {"id": None}, {"id": "a-pub"}]
    with af.serving(A):
        assert check({"id": "a-arch"}) == {"id": "a-arch"}


def test_a_check_that_fails_frees_its_place(tmp_path):
    se = _editor()

    def broken(body, now_ms):
        raise RuntimeError("no data")
    check = se.checker(tmp_path, check=broken)
    for _ in range(2):
        with pytest.raises(RuntimeError):
            check({})


from tests.test_markets_columns_browser import browser  # noqa: E402,F401

#: THE REFUSAL CHANGES NOTHING BUT ITS WORDS (UX-B2, 2026-11-18, on #1401; an independent review): « Check busy » produced
#: no new evaluation — Run stays emphasised to invite the retry, the earlier result stays as it was, « Outdated » with it
#: when it was, and no fresh result is suggested
BUSY_SEEN = """() => { const run = document.getElementById('brun'), pv = document.getElementById('bpv');
  return {pri: run.classList.contains('pri'), outdated: !!pv.querySelector('.d-wait'),
          steps: pv.querySelectorAll('.bstep').length, busy: pv.innerText.includes('Check busy · try again in a moment')}; }"""


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [1280, 400])
def test_after_check_busy_run_stays_emphasised_and_the_earlier_result_stays_as_it_was(tmp_path, monkeypatch, browser,
                                                                                       width):
    import json
    import re
    from openinterests.research import ideas
    from openinterests.research.momentum_breakout import ui
    from openinterests.research.strategies import builder_simple, starting
    from tests.test_ideas_judge import C, PREVIEW, _preview_root
    at = C + 20 * 60_000
    _preview_root(tmp_path, monkeypatch, at)
    starting.install(tmp_path, now="2026-11-12T12:00:00.000Z")
    got = ideas.check(tmp_path, {"fields": PREVIEW, "id": "spot-bid-breakout"}, now_ms=at)
    html = ui.shell("Builder", "Watchlist", builder_simple.page(
        tmp_path, "spot-bid-breakout", starting.STARTING[0][2], name="Spot bid · Breakout", active=True))
    assets, answers = ui.assets(), []
    p = browser.new_page(viewport={"width": width, "height": 900})

    def serve(r):
        path = r.request.url.split("http://oi.test/", 1)[-1].split("?")[0]
        if path == "api/strategies/ideas-preview":
            status, body = answers.pop(0)
            return r.fulfill(status=status, content_type="application/json", body=json.dumps(body))
        if path in assets:
            return r.fulfill(status=200, body=assets[path], content_type="text/css" if path.endswith(".css")
                             else "application/javascript")
        if path == "watchlist/x/simple/":
            return r.fulfill(status=200, content_type="text/html", body=html)
        return r.abort()
    p.route(re.compile(r".*"), serve)
    p.goto("http://oi.test/watchlist/x/simple/")
    if width < 900:
        p.click("#bsheet")
    busy = (422, {"say": "Check busy · try again in a moment"})

    def run(answer, until):
        answers.append(answer)
        p.click("#brun")
        p.wait_for_function(until)
    said = "document.getElementById('bpv').innerText.includes('Check busy')"
    #: NOTHING CHECKED YET, REFUSED: its words, Run emphasised, no result
    run(busy, said)
    assert p.evaluate(BUSY_SEEN) == {"pri": True, "outdated": False, "steps": 0, "busy": True}
    #: A FRESH RESULT, THEN REFUSED: the result kept, never said outdated; Run emphasised
    run((200, got), "document.querySelectorAll('#bpv .bstep').length===2")
    assert p.evaluate(BUSY_SEEN) == {"pri": False, "outdated": False, "steps": 2, "busy": False}
    run(busy, said)
    assert p.evaluate(BUSY_SEEN) == {"pri": True, "outdated": False, "steps": 2, "busy": True}
    #: AN OUTDATED RESULT, THEN REFUSED: « Outdated » stays, the result with it
    run((200, got), "!" + said)
    p.click('[data-dir="short"]')                                          # the draft changes: outdated
    assert p.evaluate(BUSY_SEEN) == {"pri": True, "outdated": True, "steps": 2, "busy": False}
    run(busy, said)
    assert p.evaluate(BUSY_SEEN) == {"pri": True, "outdated": True, "steps": 2, "busy": True}
    p.close()
