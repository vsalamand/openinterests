"""PROFILE › NOTIFICATIONS (Notifications framing, reviews 40-notifications rev 2.1; GO Vincent 2026-10-29): found from the
account menu under Capital and risk, the page sets when the opportunity recaps leave — At each close or At chosen
times, a time changed by tapping it, the weekdays, the strategies in the recaps — saved into profile.json only, through
its endpoint; the summary the page writes is the sender's own (`recaps.summary`)."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.research import recaps
from tests.test_momentum_profile import _call, _desk

SITE = "http://oi.test/"


def _site(tmp_path, *names):
    from openinterests.research.momentum_breakout import ui
    from openinterests.research.strategies import notifications_page
    act = tmp_path / "strategies" / "activations.jsonl"
    for sid, name in names:
        (tmp_path / "strategies" / sid).mkdir(parents=True, exist_ok=True)
        (tmp_path / "strategies" / sid / "strategy.json").write_text(json.dumps({"id": sid, "name": name}))
        with act.open("a") as f:
            f.write(json.dumps({"strategy": sid, "version": 1, "event": "activate", "at": "2026-10-29T08:00:00Z"}) + "\n")
    return {**notifications_page.render(tmp_path), **ui.assets()}


def test_the_account_menu_names_notifications_under_capital_and_risk():
    from openinterests.research.momentum_breakout import ui
    menu = ui.account_menu("Testnet")
    assert menu.index('href="profile/capital/">Capital and risk') < menu.index('href="profile/notifications/">Notifications')


def test_the_page_says_the_saved_preference_s_summary_and_no_sentence(tmp_path):
    from openinterests.research.strategies import notifications_page as P
    recaps.write(tmp_path, {"mode": "times", "times": ["18:00", "08:00"], "days": ["Mon", "Tue", "Wed", "Thu", "Fri"]},
                 at_ms=0)
    text = P.page(prefs=recaps.read(tmp_path), strategies=[{"id": "fade", "name": "Divergence fade"}])
    assert "Up to 2 recaps a day · Mon–Fri · 08:00, 18:00 · Paris" in text
    shown = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", text, flags=re.S)
    assert not re.search(r"[a-z]\. [A-Z]", shown)                          # never an explanatory sentence


REFS = {"profile-notifications-close": {"mode": "close"},
        "profile-notifications-times": {"mode": "times", "times": ["08:00", "13:00", "18:00"],
                                        "days": ["Mon", "Tue", "Wed", "Thu", "Fri"], "excluded": ["pullback"]}}


@pytest.mark.parametrize("state", sorted(REFS))
def test_the_page_reads_exactly_as_its_reference(state, tmp_path):
    """Its two states pinned beside Capital and risk's (tests/fixtures/momentum/web), candidates until Vincent's
    grouped validation of the built Notifications."""
    import os
    from pathlib import Path
    from openinterests.research.strategies import notifications_page as P
    recaps.write(tmp_path, REFS[state], at_ms=0)
    text = P.page(prefs=recaps.read(tmp_path), strategies=[{"id": "fade", "name": "Divergence fade"},
                                                           {"id": "pullback", "name": "Pullback in a trend"}])
    path = Path(__file__).parent / "fixtures" / "momentum" / "web" / f"{state}.html"
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.write_text(text, encoding="utf-8")
    assert text == path.read_text(encoding="utf-8"), f"« {state} » changed — Vincent's validation"


def test_the_endpoint_writes_profile_json_only_and_never_an_activation(tmp_path):
    from openinterests.research.momentum_breakout import web_decide as W
    act = tmp_path / "strategies" / "activations.jsonl"
    act.parent.mkdir(parents=True)
    act.write_text('{"strategy": "fade", "state": "active"}\n')
    server = W.serve(_desk(tmp_path), 0)
    try:
        port = server.server_address[1]
        status, got = _call(port, "/api/profile/notifications",
                            {"mode": "times", "times": ["13:00", "08:00"], "days": ["Mon"], "excluded": ["fade"]})
        assert status == 200 and got["ok"] and got["summary"] == "Up to 2 recaps a day · Mon · 08:00, 13:00 · Paris"
        assert recaps.read(tmp_path)["excluded"] == ["fade"]
        assert _call(port, "/api/profile/notifications", {"mode": "times", "times": ["08:03"]})[0] == 400
        assert _call(port, "/api/profile/notifications", {"mode": "times", "times": []}, header=False)[0] == 403
    finally:
        server.shutdown()
    assert act.read_text() == '{"strategy": "fade", "state": "active"}\n'
    assert set(json.loads((tmp_path / "profile.json").read_text())) == {"notifications"}


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_configure_change_a_time_by_tapping_it_and_save(width, tmp_path):
    """At chosen times, a time added, 13:00 changed by tapping it (its sheet pre-filled), Sat and Sun left out, a
    strategy out of the recaps: the summary is the sender's, Save posts exactly that, then reads Saved."""
    from playwright.sync_api import sync_playwright
    files = _site(tmp_path, ("fade", "Divergence fade"))
    posted = []

    def site(route):
        path = route.request.url[len(SITE):].split("?")[0]
        if path == "api/profile/notifications":
            posted.append(json.loads(route.request.post_data))
            return route.fulfill(status=200, content_type="application/json", body='{"ok": true}')
        body = files.get(path + "index.html" if path.endswith("/") else path)
        route.fulfill(status=200 if body is not None else 404, body=body or "",
                      content_type={"js": "application/javascript", "css": "text/css"}.get(path.rsplit(".", 1)[-1],
                                                                                         "text/html"))
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": width, "height": 900})
        p.route(SITE + "**", site)
        p.route(re.compile(r"https://.*"), lambda q: q.abort())
        p.goto(SITE + "profile/notifications/")
        assert p.inner_text(".nsum") == "After each close · every day · Paris" and p.is_disabled("#nfsave")
        p.click("text=At chosen times")
        p.click("#nfadd")
        p.fill("#nft", "13:00")
        p.click("#nfok")
        p.click(".nt >> text=13:00")
        assert p.input_value("#nft") == "13:00" and p.inner_text(".sheeth h3") == "Change time"
        p.fill("#nft", "13:30")
        p.click("#nfok")
        p.click(".ndays >> text=Sat")
        p.click(".ndays >> text=Sun")
        p.click('.sw[data-s="fade"]')
        want = {"mode": "times", "times": ["08:00", "13:30", "18:00"], "days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
                "excluded": ["fade"]}
        assert p.inner_text(".nsum") == recaps.summary(recaps.clean(want))
        p.click("#nfsave")
        p.wait_for_function("document.getElementById('nfsave').textContent === 'Saved'")
        b.close()
    assert posted == [want]


@pytest.mark.render
def test_saved_is_only_what_was_sent_an_edit_during_the_save_stays_to_save(tmp_path):
    """13:00 added and Save pressed; while the answer is on its way, 18:00 is typed in: the answer acknowledges what
    was sent — Save stays « Save », active —, and pressing it again sends the 18:00 too."""
    from playwright.sync_api import sync_playwright
    files = _site(tmp_path, ("fade", "Divergence fade"))
    held, posted = [], []

    def site(route):
        path = route.request.url[len(SITE):].split("?")[0]
        if path == "api/profile/notifications":
            posted.append(json.loads(route.request.post_data))
            return held.append(route)                                    # answered later
        body = files.get(path + "index.html" if path.endswith("/") else path)
        route.fulfill(status=200 if body is not None else 404, body=body or "",
                      content_type={"js": "application/javascript", "css": "text/css"}.get(path.rsplit(".", 1)[-1],
                                                                                         "text/html"))
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 400, "height": 900})
        p.route(SITE + "**", site)
        p.route(re.compile(r"https://.*"), lambda q: q.abort())
        p.goto(SITE + "profile/notifications/")
        p.click("text=At chosen times")
        p.click("#nfadd"), p.fill("#nft", "13:00"), p.click("#nfok")
        p.click("#nfsave")
        while not held:
            p.wait_for_timeout(20)
        p.click("#nfadd"), p.fill("#nft", "17:00"), p.click("#nfok")       # typed while the save is in flight
        held.pop().fulfill(status=200, content_type="application/json", body='{"ok": true}')
        p.wait_for_timeout(200)
        assert p.inner_text("#nfsave") == "Save" and p.is_enabled("#nfsave")
        p.click("#nfsave")
        while not held:
            p.wait_for_timeout(20)
        held.pop().fulfill(status=200, content_type="application/json", body='{"ok": true}')
        p.wait_for_function("document.getElementById('nfsave').textContent === 'Saved'")
        b.close()
    assert [x["times"] for x in posted] == [["08:00", "13:00", "18:00"], ["08:00", "13:00", "17:00", "18:00"]]
