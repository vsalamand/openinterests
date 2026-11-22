"""THE GO AT EVERY REQUEST THAT ENABLES TRADING OR ENTERS (Vincent, 2026-11-22: « mon essai privé, limité au compte et aux
bornes de mon futur GO […] Le mot de passe ne doit pas être la seule restriction de l'essai privé »).

The relay reads the GO in force (`orders.mainnet_go.read_go`, here a double of it) at each « Enable trading » and each
« Place order »: none, or a trial's that does not name the account — refused, said; the trial's bound on an entry's value
applied. An exit, a read, « Disable trading » are never refused by it: a position is always closed.

Over Hyperliquid's double (`tests/test_orders_relay`), the page's loop played step by step."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import mainnet_go as G
from openinterests.orders import relay as RL
from tests.test_orders_relay import A, B, KEY_A, SIGNER, _headers, call, enable, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, step


def _trial(*accounts, bound="1000"):
    return lambda: {"scope": "trial", "accounts": {a.lower() for a in accounts}, "max_order_usd": D(bound),
                    "not_after": 2e9}


def _opening():
    return lambda: {"scope": "opening", "accounts": None, "max_order_usd": None, "not_after": 2e9}


def _none():
    def go():
        raise G.NotAuthorized("no GO: /etc/openinterests-mainnet/go.json")
    return go


def _register(t, who="A"):
    m = _headers(t.cookies.get(who), SIGNER)
    m["Sec-Fetch-Site"] = "same-site"
    return t.answer("POST", RL.REGISTER_PATH, {}, {"account": {"A": A, "B": B}[who], "agent": KEY_A}, m, t.store)


def test_a_trial_refuses_enabling_trading_to_an_account_it_does_not_name(t):
    t.desk, t._go = Desk(), _trial(B)
    assert _register(t)[:2] == (403, {"say": "Trading is not open for this account."})
    assert call(t, RL.APPROVAL_PATH, {})[:2] == (403, {"say": "Trading is not open for this account."})
    assert t.hl_.sent == []


def test_a_trial_enables_the_account_it_names_and_bounds_its_entries(t):
    t.desk, t._go = Desk(), _trial(A, bound="1")
    enable(t)                                                # registered, approved: its agent listed
    t.hl_.sent.clear()
    status, out = step(t, "enter")
    assert status == 409 and out["say"] == "Above $1 an order" and t.hl_.sent == []


def test_an_entry_of_an_account_the_trial_does_not_name_is_refused(t):
    t.desk = Desk()
    enable(t)                                                # enabled before (on Testnet, say)
    t._go = _trial(B)
    assert step(t, "enter")[:2] == (403, {"say": "Trading is not open for this account."})


def test_no_go_in_force_no_entry_and_no_enabling_but_every_exit_and_read(t):
    t.desk = Desk()
    enable(t)
    t.hl_.position, t.hl_.entry = D("2"), D("10.5")
    t._go = _none()
    assert step(t, "enter")[:2] == (403, {"say": "Trading is not open."})
    assert call(t, RL.APPROVAL_PATH, {})[:2] == (403, {"say": "Trading is not open."})
    assert call(t, RL.AGENT_PATH, method="GET")[0] == 200
    status, out = step(t, "close", gid="e" * 32)
    assert status == 200 and "Trading is not open" not in str(out)


def test_an_opening_go_names_no_account_and_leaves_entries_to_their_own_checks(t):
    t.desk, t._go = Desk(), _opening()
    enable(t)
    t.hl_.sent.clear()
    status, out = step(t, "enter")
    assert status == 200 and "Trading is not open" not in str(out) and "Above $" not in str(out)


def test_mainnet_trading_starts_only_with_a_go_and_never_without(tmp_path):
    with pytest.raises(ValueError, match="mainnet"):
        RL.Trading(tmp_path, net="mainnet", signer=SIGNER, hl=None)     # this checkout: no release, no GO
    assert RL.Trading(tmp_path, net="mainnet", signer=SIGNER, hl=None, go=_trial(A))._go is not None
    with pytest.raises(ValueError, match="mainnet"):
        RL.network({"OI_TRADING": "mainnet", "OI_NETWORK": "mainnet", "OI_PUBLIC_ORIGIN": "https://openinterests.trade"})
