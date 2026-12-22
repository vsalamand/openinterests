"""A SIGNED ACCOUNT NEVER READS THE TRADER'S MANUAL RECORDS AS ITS OWN TRADE (Testnet switch, live 2026-11-19).

The operator's account holds the trader's manual records (plan A2, lot L2: its history migrated). The trader's BTC trade
was closed on Hyperliquid's app just before the switch; the trader, stopped, never wrote its end — so its record stays
« under way » forever (`manual.live`, unknown is never « ended »). On the signed path a trade is the relay's and
Hyperliquid's, never a manual record: the asset's preparation, its visit's reset and its view read none of them. The
trader's own path — its routes, its account while there is a trader — keeps refusing a second preparation, byte for byte.
"""
from __future__ import annotations

import json

import pytest

from openinterests.account import request as R
from openinterests.orders import manual
from openinterests.ideas import recommendations as recs
from openinterests.account import files as af
from openinterests.app import web_decide as W
from tests.test_account_routes import POST, A, _call, desk_scene, sdk_types  # noqa: F401

pytestmark = pytest.mark.real_account
COIN = "COINA"


def _trader_record_left_open(s) -> dict:
    """The trader's manual trade on the asset, in the operator's folder, its end never written."""
    desk = s.tn.sc.service.web
    with af.serving(A):
        root = desk.service._momentum
        m = manual.create(root, coin=COIN, direction="long", entry={"kind": "market", "price": "3.45"}, stop="3.2",
                          target="3.9", now_ms=s.tn.sc.t * 1000, approval_dir=desk.service._approval_dir)
        assert manual.live(root, COIN, desk.service._approval_dir) is not None
    return m


def _prepare(s, changes):
    status, text = _call(s.port, POST, W.PREPARE_PATH, cookie=s.cookies["A"], body={"coin": COIN, "changes": changes})
    assert status == 200, (status, text[:300])
    return json.loads(text)


@pytest.mark.parametrize("kind", ["market", "limit"])
def test_a_signed_account_prepares_over_the_trader_s_record_left_open(desk_scene, monkeypatch, kind):
    s = desk_scene
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    m = _trader_record_left_open(s)
    out = _prepare(s, {"kind": kind})
    assert out["ok"] is True and out.get("say") != "Nothing to prepare.", out.get("say")
    st = out["state"]
    #: ITS PREPARATION, NEVER THE TRADER'S TRADE UNDER WAY
    assert st.get("signed") is True and st.get("panel") == "prepare" and not st.get("plan_id"), st
    assert (st.get("draft") or {}).get("kind") == kind
    if kind == "limit":
        #: A LIMIT'S PRICE ROW « PRICE » (framing 106, lot 6)
        assert "<span>Price</span>" in out["panel"], out["panel"][:600]
    #: THE VISIT'S RESET NEVER TOUCHES THE TRADER'S RECORD: nothing revoked, nothing pressed
    status, text = _call(s.port, POST, W.LEAVE_PATH, cookie=s.cookies["A"], body={"coin": COIN, "base": st["rev"]})
    assert status == 200 and json.loads(text)["ok"] is True, text
    with af.serving(A):
        root = s.tn.sc.service.web.service._momentum
        assert not recs.revoked(root, m["id"]) and manual.draft(root, COIN) is None


def test_the_trader_s_own_path_still_refuses_a_second_preparation(desk_scene, monkeypatch):
    s = desk_scene
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.delenv(R.NO_TRADER_ENV, raising=False)
    _trader_record_left_open(s)
    out = _prepare(s, {"kind": "limit"})
    assert out["ok"] is False and out["say"] == "Nothing to prepare.", out
