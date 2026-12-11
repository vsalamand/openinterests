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


@pytest.mark.parametrize("go", [_trial(B), _none()], ids=["a trial for another account", "no GO in force"])
def test_disable_trading_ends_even_when_the_go_no_longer_lets_the_account_enter(t, go):
    """Adversarial review of #1706 (2026-12-11): « Disable trading » ends on the approve path, which `_not_open` refused
    by its path alone — an account enabled under the opening, then left out of a trial (or any account once no GO is in
    force), could not disable: its agent stayed approved. The approval of a « Disable trading » is never refused; the
    approval of an « Enable trading » still is."""
    from tests.test_orders_relay import disable
    t.desk = Desk()
    enable(t)                                                # enabled under the opening
    t._go = go
    out, (status, got, _) = disable(t)
    assert (status, got) == (200, {"agent": None})
    assert t.hl_.sent[-1]["action"]["agentAddress"] == out["typed"]["message"]["agentAddress"]
    assert call(t, RL.APPROVAL_PATH, {})[0] == 403          # enabling again stays refused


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


def test_mainnet_trading_starts_only_on_a_proven_release(tmp_path):
    with pytest.raises(ValueError, match="mainnet"):
        RL.Trading(tmp_path, net="mainnet", signer=SIGNER, hl=None)     # this checkout: no release's manifest
    assert RL.Trading(tmp_path, net="mainnet", signer=SIGNER, hl=None, go=_trial(A))._go is not None
    with pytest.raises(ValueError, match="mainnet"):
        RL.network({"OI_TRADING": "mainnet", "OI_NETWORK": "mainnet", "OI_PUBLIC_ORIGIN": "https://openinterests.trade"})


from tests.test_orders_relay import fetch, sign  # noqa: E402
from tests.test_orders_sequences import kinds, run  # noqa: E402


def _to_the_entry_step(t):
    """« Place order » played to its entry's own step, prepared: its leverage and protections done."""
    step(t, "enter"), step(t, "enter")
    status, x, _ = call(t, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32})
    assert status == 200 and x.get("id"), x
    return x


def test_an_entry_prepared_under_a_go_is_never_fetched_once_it_ended(t):
    """Codex adversarial review of b9c44969: prepared before the GO ended, fetched and relayed after it."""
    t.desk = Desk()
    enable(t)
    t._go = _trial(A)
    x = _to_the_entry_step(t)
    t._go = _none()
    assert fetch(t, x["id"])[0] == 404                       # never given to sign
    assert "order/na" not in kinds(t) and t.hl_.position == 0


def test_the_go_is_asked_before_hyperliquid_is_read_an_entry_it_no_longer_allows_reads_nothing(t):
    """THE GO ASKED FIRST, THEN LAST (the campaign of 2026-11-25, rank 1441: the first ask was taken for a copy of the
    last, `_go_last`). The first ask refuses before the entry's checks read Hyperliquid — an entry the GO no longer allows
    spends nothing of the account's reads (fail-fast: the economic precondition before the reads); the last guards the
    instant after them."""
    t.desk = Desk()
    enable(t)
    t._go = _trial(A)
    x = _to_the_entry_step(t)
    t._go = _none()
    seen, info = [], t.hl_.info
    t.hl_.info = lambda body: (seen.append(body.get("type")), info(body))[1]
    assert fetch(t, x["id"])[0] == 404
    assert seen == []


def test_an_entry_fetched_under_a_go_is_never_relayed_once_it_ended(t):
    t.desk = Desk()
    enable(t)
    t._go = _trial(A)
    x = _to_the_entry_step(t)
    assert fetch(t, x["id"])[0] == 200
    t._go = _none()
    call(t, RL.RELAY_PATH, {"id": x["id"], "signature": sign(t, x["id"])})
    t.clock_.t += 27
    assert run(t, "enter")[1]["say"] == "Trading is not open."
    assert "order/na" not in kinds(t) and t.hl_.position == 0


def test_a_bound_lowered_between_the_press_and_the_relay_refuses_the_entry(t):
    t.desk = Desk()
    enable(t)
    t._go = _trial(A, bound="1000")
    x = _to_the_entry_step(t)
    assert fetch(t, x["id"])[0] == 200
    t._go = _trial(A, bound="1")                             # a GO replaced by a lower bound meanwhile
    call(t, RL.RELAY_PATH, {"id": x["id"], "signature": sign(t, x["id"])})
    t.clock_.t += 27
    assert run(t, "enter")[1]["say"] == "Above $1 an order"
    assert "order/na" not in kinds(t) and t.hl_.position == 0


def test_modify_order_is_asked_to_the_go_like_an_entry(t):
    """« Modify order » replaces the resting limit — possibly larger: a trial not naming the account refuses it."""
    t.desk = Desk()
    enable(t)
    t._go = _trial(B)
    status, out, _ = call(t, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "gid": "f" * 32, "price": "10.3"})
    assert (status, out) == (403, {"say": "Trading is not open for this account."})
