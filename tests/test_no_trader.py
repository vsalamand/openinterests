"""NO TRADER (Testnet switch, lot B): one setting, `OI_NO_TRADER=1`, read with the account mode — off unless said, « session »
mode only. On, no account is the trader's: its routes are refused to every account, the operator's included, which takes
the signed path as any other (the trader's process is stopped by the switch, so a « Place order » of today's path would
write approvals nobody executes); the history owner keeps its trader history (lot P2); Notifications is served by session
to the operator's account, rendered by the strategy editor; the security review's M4 refusal applies to no one. Off,
nothing changes — the trader's account keeps today's path, byte for byte (mandate §6.7, « Le compte de Vincent »)."""
from __future__ import annotations

import functools
import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.account import request as R
from openinterests.orders import relay as RL
from openinterests.account import files as af, profile
from openinterests.app import web_decide as W
from tests.test_account_routes import (DESK, GET, POST, A, B, _call, _dashboard_module, _desk_body,  # noqa: F401
                                       _desk_path, _page, dashboard, desk_scene, sdk_types)
from tests.test_orders_relay import A as RA, call, t  # noqa: F401 — the relay's fixture

pytestmark = pytest.mark.real_account
NOTIFICATIONS = "/profile/notifications/"
IMMEDIATE = "Orders, fills, protections, alerts"


@pytest.fixture
def no_trader(monkeypatch):
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")


# -- the setting -------------------------------------------------------------------------------------------------------

def test_the_setting_is_off_unless_said_and_never_read_misspelled_or_in_single_mode(monkeypatch):
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.delenv(R.NO_TRADER_ENV, raising=False)
    assert R.no_trader() is False
    for off in ("", "0"):
        monkeypatch.setenv(R.NO_TRADER_ENV, off)
        assert R.no_trader() is False and R.mode() == R.SESSION
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    assert R.no_trader() is True
    for wrong in ("yes", "true", "2", " 1"):
        monkeypatch.setenv(R.NO_TRADER_ENV, wrong)
        with pytest.raises(ValueError):
            R.mode()
    #: « SINGLE » MODE IS THE CONFIGURED ACCOUNT'S, THE TRADER'S: no trader there is a misconfiguration, no start
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    monkeypatch.delenv(R.MODE_ENV)
    with pytest.raises(ValueError):
        R.mode()


def test_on_no_account_is_the_trader_s_off_the_state_s_account_is(tmp_path, monkeypatch):
    (tmp_path / "testnet").mkdir()
    (tmp_path / "testnet" / "state.json").write_text(json.dumps({"account": A}))
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    assert R.trader(tmp_path) == A.lower() and R.is_trader(A, tmp_path) and not R.is_trader(B, tmp_path)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    assert R.trader(tmp_path) is None and not R.is_trader(A, tmp_path) and not R.is_trader(B, tmp_path)


# -- the desk: every trader's route refused to all, the trader's account on the signed path ----------------------------

@pytest.mark.parametrize("route", sorted(r for r, k in DESK.items() if k == R.TRADER), ids=lambda r: f"{r[0]} {r[1]}")
def test_on_every_trader_s_route_is_refused_to_the_trader_s_account_too(desk_scene, no_trader, route):
    s, (method, path) = desk_scene, route
    status, text = _call(s.port, method, _desk_path(method, path, s.pid), cookie=s.cookies["A"], body=_desk_body(s, path))
    assert status == 403 and s.pid not in text, (status, text[:200])


def test_on_the_trader_s_account_trades_by_its_own_signature_off_today_s_path(desk_scene, monkeypatch):
    desk = desk_scene.tn.sc.service.web
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    with af.serving(A):
        assert desk._signed() is False                       # off: the trader's path, as today
        monkeypatch.setenv(R.NO_TRADER_ENV, "1")
        assert desk._signed() is True
    #: ITS ASSET'S VIEW AND PREPARATION ANSWERED, NOT REFUSED (the signed path's routes, `SIGNED_ROUTES`)
    for method, path in ((GET, W.ASSET_VIEW_PATH), (POST, W.PREPARE_PATH)):
        url, body = _desk_path(method, path, desk_scene.pid), _desk_body(desk_scene, path)
        assert _call(desk_scene.port, method, url, cookie=desk_scene.cookies["A"], body=body)[0] not in (401, 403)


def test_on_the_server_reads_no_account_s_display_for_anyone(desk_scene, no_trader):
    desk = desk_scene.tn.sc.service.web
    with af.serving(A):
        assert not [b for b in desk._page_bodies(None) if "user" in b]


# -- M4: the relay refuses the trader's account only while there is one ------------------------------------------------

def test_m4_on_the_trader_s_former_account_is_an_ordinary_signed_account(t, monkeypatch):  # noqa: F811
    (t.root / "testnet").mkdir(parents=True, exist_ok=True)
    (t.root / "testnet" / "state.json").write_text(json.dumps({"account": "0x" + RA[2:].upper()}))
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    assert call(t, RL.AGENT_PATH, method="GET")[0] == 403        # off: M4, as today
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    status, out, _h = call(t, RL.AGENT_PATH, method="GET")
    assert status == 200 and out["account"] == RA.lower() and t.hl_.sent == []
    assert call(t, RL.AGENT_PATH, method="GET", who="B")[0] == 200


# -- the dashboard: no minute's account page for anyone, Portfolio by session with the trader's history ---------------

def test_on_the_trader_s_account_gets_its_portfolio_by_session_never_the_minute_s_file(dashboard, no_trader):
    for path in ("/portfolio/", "/portfolio/journal/"):
        status, text = _page(dashboard.port, path, dashboard.cookies["A"])
        assert status == 200 and "page of A" not in text and profile.short_address(A) in text, (path, status, text[:200])
    for path in ("/trade-p1.html", "/order-9.html", "/rec-p1.html"):
        for who, code in (("A", 403), ("B", 403), (None, 401)):
            status, text = _page(dashboard.port, path, dashboard.cookies[who])
            assert status == code and "page of A" not in text, (path, who, status)


def test_on_the_history_owner_keeps_its_trader_s_closed_trades(desk_scene, no_trader):
    """Lot P2, `pages.trader_account`: the account the trader's files are about keeps their records — the setting changes
    who trades, never whose history they are."""
    from openinterests.app import portfolio_page as pf
    assert pf.history_owner(desk_scene.tn.sc.root) == A.lower()


# -- Notifications, by session, for the operator's account -------------------------------------------------------------

@pytest.fixture
def editor(desk_scene):
    """The strategy editor over the desk's root, the dashboard's `--strategies`."""
    from openinterests.ideas.strategies import editor as ed
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(desk_scene.tn.sc.root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


def _recaps_of_a(root):
    from openinterests.ideas import recaps
    with af.account(A):
        recaps.write(root, {"mode": "times", "times": ["07:05"], "days": ["Mon"]}, at_ms=0)


def test_on_notifications_is_the_operator_s_own_rendered_now_without_the_immediate_line(dashboard, desk_scene, editor,
                                                                                       no_trader):
    """Decision 13 (Testnet switch §2), not yet Vincent's: the line « Orders, fills, protections, alerts · Immediate » is
    false once no trader sends a fill's message (§6.7) — absent from the page served by session, behind the setting."""
    _recaps_of_a(desk_scene.tn.sc.root)
    dashboard.handler.strategies_port = editor
    status, text = _page(dashboard.port, NOTIFICATIONS, dashboard.cookies["A"])
    assert status == 200 and "page of A" not in text and "07:05" in text, (status, text[:300])
    assert profile.short_address(A) in text and IMMEDIATE not in text and "Orders and alerts" not in text
    #: ANY OTHER ACCOUNT ITS OWN PAGE, ITS TELEGRAM CARD ALONE (spotting story 7.4, SP-REQ-49); NOBODY, none — nothing
    #: of A's either way
    for who, code in (("B", 200), (None, 401)):
        status, text = _page(dashboard.port, NOTIFICATIONS, dashboard.cookies[who])
        assert status == code and "07:05" not in text and "page of A" not in text, (who, status)
        assert profile.short_address(A) not in text
    assert 'class="pcard ncard"' in _page(dashboard.port, NOTIFICATIONS, dashboard.cookies["B"])[1]
    #: THE EDITOR DOWN: not available, never the minute's file
    dashboard.handler.strategies_port = 1
    status, text = _page(dashboard.port, NOTIFICATIONS, dashboard.cookies["A"])
    assert status == 403 and "page of A" not in text


def test_on_notifications_is_the_operator_s_alone_operator_json_names_it(dashboard, desk_scene, editor, no_trader):
    (desk_scene.tn.sc.root / af.OPERATOR).write_text(json.dumps({"address": B}))
    dashboard.handler.strategies_port = editor
    #: A, NO LONGER THE OPERATOR: its Telegram card alone, no recaps (spotting story 7.4)
    status, text = _page(dashboard.port, NOTIFICATIONS, dashboard.cookies["A"])
    assert status == 200 and "Opportunity recaps" not in text and 'class="pcard ncard"' in text
    status, text = _page(dashboard.port, NOTIFICATIONS, dashboard.cookies["B"])
    assert status == 200 and profile.short_address(B) in text and "07:05" not in text
    assert "Opportunity recaps" in text


def test_off_notifications_is_the_minute_s_file_for_the_trader_and_refused_to_others_byte_for_byte(
        dashboard, desk_scene, editor, monkeypatch):
    """Off, with the editor up and the operator another account: the trader's session the minute's file, any other
    account's the dashboard's refusal exactly as without an editor — the editor serves no Notifications."""
    monkeypatch.delenv(R.NO_TRADER_ENV, raising=False)
    (desk_scene.tn.sc.root / af.OPERATOR).write_text(json.dumps({"address": B}))
    before = {who: _page(dashboard.port, NOTIFICATIONS, dashboard.cookies[who]) for who in ("A", "B", None)}
    dashboard.handler.strategies_port = editor
    after = {who: _page(dashboard.port, NOTIFICATIONS, dashboard.cookies[who]) for who in ("A", "B", None)}
    assert after == before and before["A"] == (200, f"<!doctype html><p>{A} page of A") and before["B"][0] == 403
    c = http.client.HTTPConnection("127.0.0.1", editor, timeout=20)
    c.request(GET, "/api/strategies/page?path=" + NOTIFICATIONS,
              headers={"Cookie": dashboard.cookies["B"], R.MODE_HEADER: R.SESSION})
    r = c.getresponse()
    assert r.status == 403 and not (r.getheader("Content-Type") or "").startswith("text/html")


def test_the_page_keeps_its_immediate_line_unless_asked():
    from openinterests.app import notifications_page as P
    prefs = {"mode": "close", "times": [], "days": []}
    assert IMMEDIATE in P.page(prefs=prefs) and IMMEDIATE not in P.page(prefs=prefs, immediate=False)
    assert P.page(prefs=prefs).replace(P.IMMEDIATE_BLOCK, "") == P.page(prefs=prefs, immediate=False)


def test_the_dashboard_and_the_switch_name_the_seam_s_variable():
    """The switch's `deploy/` change sets `OI_NO_TRADER=1` beside `OI_ACCOUNT_MODE=session` on the decisions service and
    the strategy editor; the dashboard reads neither — it asks the desk, then the editor."""
    assert R.NO_TRADER_ENV == "OI_NO_TRADER"
    D = _dashboard_module()
    assert D.NOTIFICATIONS_FILE == "profile/notifications/index.html"


# -- the approval service's Telegram: no card of the stopped trader resumed, no press of one recorded ------------------

def _telegram_scene(tmp_path):
    from openinterests.execution.l4 import approval_click as AC
    from tests.test_l4_service import Scene
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [[scene.appui(AC.APPROUVER, proposee)], [scene.appui(AC.CONFIRMER, proposee)]]
    return scene, proposee


def _service(scene, tmp_path):
    service = scene.demarrer()
    service._momentum = tmp_path / "momentum"
    return service


def test_on_a_trader_s_card_pressed_in_telegram_answers_and_writes_nothing_off_it_decides(tmp_path, monkeypatch):
    """Codex adversarial review of 1be88f76: the approval service still answered the former trader's cards — an approval
    written for a stopped trader, executed by nobody, or by the trader if the switch were rolled back."""
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    scene, _proposee = _telegram_scene(tmp_path / "on")
    service = _service(scene, tmp_path / "on")
    assert service.tour() == 1 and service.tour() == 1
    assert scene.decisions() == [] and scene.double.appels.count("answer_callback_query") == 2
    service.fermer()
    monkeypatch.delenv(R.NO_TRADER_ENV)
    scene, _proposee = _telegram_scene(tmp_path / "off")
    service = _service(scene, tmp_path / "off")
    service.reprendre()
    assert service.tour() == 1 and service.tour() == 1
    assert scene.decisions() == ["approuvée", "publiée"]
    service.fermer()


def test_on_the_start_resumes_no_card_of_the_trader_off_it_does(tmp_path, monkeypatch):
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    scene, proposee = _telegram_scene(tmp_path)
    service = _service(scene, tmp_path)
    assert service.demarrer() == {"publiées": [], "expirées": [], "affichées": [], "réarmées": [], "échecs": []}
    service.fermer()
    monkeypatch.delenv(R.NO_TRADER_ENV)
    service = _service(scene, tmp_path)
    assert service.demarrer()["réarmées"] == [proposee["intention_id"]]
    service.fermer()
