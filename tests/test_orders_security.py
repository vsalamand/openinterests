"""THE SECURITY LOT OF SIGNED TRADING (independent security review, Fable, 2026-11-18: I1–I4 IMPORTANT, M1–M4 MINOR) —
each finding a test that fails without its fix, over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`).

I1 — an action is in flight once the signer has fetched it: its prepared id is served ONCE, the step's checks — an
entry's: the idea alive, sendable, one trade per market, the pause, its protections resting, its leverage — run BEFORE
it is served, the step marked sent before the action leaves; a step prepared again waits for the former one's expiry and
its read-back. A page script that signs what it is given and posts it to Hyperliquid itself gets ONE entry. LEVER A
(Vincent, 2026-11-23, « ok pour A »; framing 66): an entry's own step excepted — given to sign without the checks that
read Hyperliquid, all of them replayed at its relay, which alone decides the send (H7: the product's page never posts to
Hyperliquid); those that read nothing — the Mainnet GO — asked at its fetch still (the security review of lever A,
`test_orders_speed.test_lever_a_an_entry_s_step_is_never_given_to_sign_once_the_go_no_longer_covers_it`); its
protections' step and every exit keep all their checks at the fetch."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import sequences as SQ
from openinterests.orders import signer as SG
from tests.test_orders_relay import SIGNER as RS, A, KEY_A, call, fetch, sign, t, unsettled  # noqa: F401 — the fixture
from tests.test_orders_sequences import own, run, s, step  # noqa: F401 — the fixture

GID = "c" * 32
ENTER = {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": GID, "price": None}


def _direct(s, ident, got):
    """A PAGE SCRIPT'S WAY AROUND THE RELAY: the action its signer fetched, signed, posted to Hyperliquid by the page
    itself (as the review's probe: the double does not check signatures)."""
    s.hl_.exchange({"action": got["action"], "nonce": got["nonce"], "signature": sign(s, ident),
                    "vaultAddress": None, "expiresAfter": got["expiresAfter"]})


def test_i1_entries_prepared_again_and_again_give_one_entry_to_sign(s):
    step(s, "enter"), step(s, "enter")                         # the leverage, the protections: relayed as the page does
    ids = []
    for _ in range(4):                                         # the entry prepared four times, none fetched yet
        s.clock_.t += 1
        status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
        if status == 200 and x.get("id"):
            ids.append(x["id"])
    served = [(i, fetch(s, i)) for i in ids]
    for i, (status, got, _h) in served:
        if status == 200:
            _direct(s, i, got)
    assert [st for _i, (st, _g, _h) in served].count(200) == 1
    #: ITS CHECKS ITS RELAY'S (lever A): none asked at the fetch — a page posting it itself gets one entry, unchecked
    assert s.hl_.position == D("1.5") and s.desk.asked == []


def test_i1_an_entry_fetched_is_in_flight_a_page_looping_prepare_sign_post_gets_one(s):
    step(s, "enter"), step(s, "enter")
    for _ in range(4):                                         # the probe's loop: prepare, fetch, sign, post directly
        s.clock_.t += 1
        status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
        if status == 200 and x.get("id"):
            got = fetch(s, x["id"])
            if got[0] == 200:
                _direct(s, x["id"], got[1])
    assert s.hl_.position == D("1.5") and s.desk.asked == []          # lever A: its checks its relay's
    status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
    assert status == 200 and 0 < x["wait"] <= 26_000          # in flight: waited for, never prepared again
    s.clock_.t += 27                                           # past its expiry: read back — the position placed
    assert call(s, RL.PREPARE_PATH, ENTER)[:2] == (200, {"done": True, "say": None})
    assert own(s).sequence() is None and own(s).opened("AVAX")["stop"] == "10"
    again = dict(ENTER, gid="d" * 32)                          # a new gesture: one trade per market
    assert call(s, RL.PREPARE_PATH, again)[0] == 409 and s.hl_.position == D("1.5")


def test_i1_a_prepared_id_is_served_once_and_only_while_it_is_its_sequence_s_current_step(s):
    step(s, "enter")
    first = call(s, RL.PREPARE_PATH, ENTER)[1]                 # the protections
    second = call(s, RL.PREPARE_PATH, ENTER)[1]                # prepared again before being fetched: the first dead
    assert fetch(s, first["id"])[0] == 404
    status, got, _h = fetch(s, second["id"])
    assert status == 200 and got["action"]["grouping"] == "positionTpsl"
    assert fetch(s, second["id"])[0] == 404                    # once
    assert own(s).sequence()["sent"] is True                   # in flight from the fetch on, before any relay


def test_i1_a_leverage_prepared_is_given_once_too(s):
    """The first signed action of a new key (the market's leverage, unchanged), outside any sequence: given once."""
    ident = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]["id"]
    assert fetch(s, ident)[0] == 200 and fetch(s, ident)[0] == 404


def _forged(s, ident):
    """A signature the test makes up for an action the signer was never given (the double's recovery set by hand)."""
    got = s._preps[ident]
    s.l1_signed[(got["nonce"], "0x5")] = got["agent"]
    return {"r": "0x5", "s": "0x5", "v": 28}


def test_i1_nothing_is_relayed_that_its_signer_was_not_given(s):
    """The relay posts a step only once given to sign and marked in flight: a leverage never fetched, a close step whose
    fetch was refused because another step is due (its sequence unchanged, never marked sent) — refused, nothing sent."""
    ident = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]["id"]
    assert call(s, RL.RELAY_PATH, {"id": ident, "signature": _forged(s, ident)})[0] == 409
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    x = call(s, RL.PREPARE_PATH, dict(ENTER, gesture="close", gid="e" * 32))[1]
    s.hl_.position = D("0.4")                                  # sold elsewhere: the close prepared is no longer due
    assert fetch(s, x["id"])[0] == 404 and own(s).sequence() is None
    s.hl_.sent.clear()
    assert call(s, RL.RELAY_PATH, {"id": x["id"], "signature": _forged(s, x["id"])})[0] == 409 and s.hl_.sent == []


@pytest.mark.parametrize("case", ("the stop gone", "a position opened elsewhere", "another market unprotected"))
def test_i1_an_entry_is_checked_at_its_relay_never_posted_by_us_once_refused(s, case):
    """Codex adversarial review of bf7fd6fa: the checks moved to the fetch, a stop removed or a position opened between
    the signer's fetch and the relay was posted. Checked at the relay (the desk's checks too — at the relay alone since
    lever A): refused, nothing posted by us — the signature is the page's, so the step stays in flight until its
    expiry, then is read back: what was placed removed, its reason said."""
    step(s, "enter"), step(s, "enter")
    x = call(s, RL.PREPARE_PATH, ENTER)[1]
    assert fetch(s, x["id"])[0] == 200
    if case == "the stop gone":
        s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v["tpsl"] != "sl"}
    elif case == "a position opened elsewhere":
        s.hl_.position, s.hl_.entry = D("1"), D("10.5")
    else:
        s.paused = lambda account: RL.PAUSED
    s.hl_.sent.clear()
    status, r, _h = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert status == 200 and 0 < r["wait"] <= 26_000 and s.hl_.sent == [] and s.desk.asked == [("AVAX", "q1")]
    if case == "a position opened elsewhere":
        return                                                 # read back: a position — never said « not placed »
    s.clock_.t += 27
    said = {"the stop gone": "Not placed", "another market unprotected": RL.PAUSED}[case]
    assert run(s, "enter", gid=GID) == (200, {"done": True, "say": said})
    assert s.hl_.position == 0 and s.hl_.resting == {} and "order/na" not in [
        p["action"]["type"] + "/" + p["action"].get("grouping", "") for p in s.hl_.sent]


@pytest.mark.parametrize("why", ("Not placed — the idea expired", "Your risk per trade is now $0.50 — confirm again.",
                                 "The ask $10.9 is above the confirmed limit $10.6"))
def test_i1_the_desk_s_checks_are_replayed_at_the_relay_too(s, why):
    """Vincent's objection to #1417 (mandate §6.4): the desk's checks — the idea alive, the current Profile, the order
    still sendable on the book — replayed at the relay as well as before the action is given. Each changing between the
    signer's fetch and the relay: refused at the relay, nothing posted by us; the step left in flight until its expiry,
    then read back, what was placed removed, its reason said."""
    step(s, "enter"), step(s, "enter")
    x = call(s, RL.PREPARE_PATH, ENTER)[1]
    assert fetch(s, x["id"])[0] == 200
    s.desk.why = why                                           # the idea expired, the Profile lowered, the book moved
    s.hl_.sent.clear()
    status, r, _h = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert status == 200 and 0 < r["wait"] <= 26_000 and s.hl_.sent == []
    assert s.desk.asked == [("AVAX", "q1")]                    # at the relay (lever A: never at the fetch)
    s.clock_.t += 27
    assert run(s, "enter", gid=GID) == (200, {"done": True, "say": why})
    assert s.hl_.position == 0 and s.hl_.resting == {}


def test_i1_a_read_failing_before_a_step_is_given_is_not_given_and_the_page_asks_again(s):
    """Codex code review of 0da60ac1: a Hyperliquid read failing while a step's checks run before it is given escaped
    the route — the signer got a network error, which the page's loop does not take as « ask again ». Not given, said
    to the signer as any refusal (its CORS answer); the step asked again goes on once Hyperliquid answers."""
    step(s, "enter")                                           # the leverage: the protections' step, checked here
    x = call(s, RL.PREPARE_PATH, ENTER)[1]
    assert x["step"] == SQ.PROTECT
    s.hl_.down = True
    status, got, headers = fetch(s, x["id"])
    assert status == 404 and "action" not in got and ("Access-Control-Allow-Origin", RS) in headers
    assert own(s).sequence()["sent"] is False
    s.hl_.down = False
    assert run(s, "enter", gid=GID) == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")


def test_i1_a_close_stale_at_its_relay_is_not_posted_and_never_sent_on_another_position(s):
    """Sold in part elsewhere between the fetch and the relay: not posted; past its expiry the gesture ends « Position
    changed - confirm again » — never a close of a position its press did not confirm (O2)."""
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    x = call(s, RL.PREPARE_PATH, dict(ENTER, gesture="close", gid="e" * 32))[1]
    assert fetch(s, x["id"])[0] == 200
    s.hl_.position = D("0.4")                                  # sold elsewhere between the fetch and the relay
    assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]) and s.hl_.sent == []
    s.clock_.t += 27
    assert run(s, "close", gid="e" * 32) == (200, {"done": True, "say": SQ.POSITION_CHANGED})
    assert s.hl_.sent == [] and s.hl_.position == D("0.4")


@pytest.mark.parametrize("case", ("the leverage changed", "a sequence under way"))
def test_i1_a_standalone_leverage_is_given_only_while_it_is_still_the_one_held(s, case):
    """Codex adversarial review of bf7fd6fa: the first signed action (the leverage as held, re-sent) was given without
    any check — prepared at 5× cross, changed in Hyperliquid's app, the old one signed and posted by the page would put
    it back. Given only while still held, and never beside a sequence under way."""
    ident = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]["id"]
    if case == "the leverage changed":
        s.hl_.leverage = {"type": "isolated", "value": 2}
    else:
        assert call(s, RL.PREPARE_PATH, ENTER)[0] == 200          # begun, nothing sent: the leverage still held
    status, got, _h = fetch(s, ident)
    assert status == 404 and "action" not in got


def test_i1_no_gesture_begins_while_a_standalone_leverage_given_to_sign_is_alive(s):
    """Codex adversarial re-pass on 9b65e7be: the leverage given to sign reserved nothing — an entry began, set its own
    leverage and opened, then the old signature, posted by the page, would change the position's leverage. Given, it
    holds the account until its nonce is spent by our relay, or until its expiry: meanwhile a gesture waits."""
    ident = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]["id"]
    assert fetch(s, ident)[0] == 200
    status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
    assert status == 200 and 0 < x["wait"] <= 26_000 and own(s).sequence() is None and s.hl_.sent == []
    s.clock_.t += 27                                           # its expiry past: the account free
    assert run(s, "enter", gid=GID) == (200, {"done": True, "say": None})


def test_i1_the_hold_and_a_sequence_exclude_each_other_in_one_write(tmp_path):
    """The account's hold and its sequence, each refused while the other is there — in the same locked write, never by
    a read before (two requests between the read and the write)."""
    from openinterests.orders import state as ST
    own_ = ST.State(tmp_path, A, "testnet")
    seq = dict(SQ.entry({"coin": "AVAX", "long": True, "qty": "1", "limit": "10", "stop": "9", "target": "12",
                         "leverage": 3, "quote": "q"}, 0), gid="a" * 32)
    assert own_.hold_lone("a" * 32, 1_000, now_ms=0)
    assert not own_.begin(seq, 1_000) and own_.sequence() is None
    assert own_.begin(seq, 1_001) and not own_.hold_lone("b" * 32, 5_000, now_ms=1_001)
    assert own_.lone(now_ms=0) == 1_000


def test_i1_each_standalone_leverage_given_holds_on_its_own(s):
    """Security review of b971b164 (two MEDIUM): one hold for the account — the first relay accepted released it while a
    second leverage given was still alive, and a later hold overwrote an earlier one. Each given holds by its own id:
    relaying one frees only it; the account is free once none is alive."""
    first, second = (call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]["id"] for _ in range(2))
    assert fetch(s, first)[0] == 200
    s.clock_.t += 5
    assert fetch(s, second)[0] == 200
    assert call(s, RL.RELAY_PATH, {"id": second, "signature": sign(s, second)})[:2] == (200, {"ok": True})
    status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
    assert status == 200 and 0 < x["wait"] <= 21_000 and own(s).sequence() is None    # the first still alive
    s.clock_.t += 22                                           # past the first one's expiry and grace
    assert call(s, RL.PREPARE_PATH, ENTER)[1].get("id")


def test_i1_a_later_shorter_hold_never_shortens_an_earlier_one(tmp_path):
    from openinterests.orders import state as ST
    own_ = ST.State(tmp_path, A, "testnet")
    assert own_.hold_lone("a" * 32, 9_000, now_ms=0) and own_.hold_lone("b" * 32, 2_000, now_ms=0)
    assert own_.lone(now_ms=3_000) == 9_000 and own_.lone(now_ms=1_000) == 9_000      # the latest alive
    own_.release_lone("a" * 32)
    assert own_.lone(now_ms=3_000) == 0 and own_.lone(now_ms=1_000) == 2_000


def test_i1_a_standalone_leverage_relayed_frees_the_account_at_once(s):
    """The first signed action relayed by us — its nonce spent at Hyperliquid —: « Place order » right after, no wait."""
    ident = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]["id"]
    assert fetch(s, ident)[0] == 200
    assert call(s, RL.RELAY_PATH, {"id": ident, "signature": sign(s, ident)})[:2] == (200, {"ok": True})
    status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
    assert status == 200 and x.get("id") and not x.get("wait")


def test_i1_an_entry_whose_checks_fail_is_given_to_sign_never_posted_what_was_placed_removed(s):
    """Lever A: its checks failing, the entry's step is given to sign all the same — its relay refuses it, nothing posted
    by us; past its expiry, what was placed removed, its reason said."""
    step(s, "enter"), step(s, "enter")
    s.desk.why = "Not placed — the idea ended"
    status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
    status, got, _h = fetch(s, x["id"])
    assert status == 200 and s.desk.asked == []
    status, r, _h = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert status == 200 and 0 < r["wait"] <= 26_000 and s.desk.asked == [("AVAX", "q1")]
    s.clock_.t += 27
    assert run(s, "enter", gid=GID) == (200, {"done": True, "say": "Not placed — the idea ended"})
    assert "order/na" not in [p["action"]["type"] + "/" + p["action"].get("grouping", "") for p in s.hl_.sent]
    assert s.hl_.position == 0 and s.hl_.resting == {}


def test_i1_the_page_s_loop_still_places_an_entry_each_step_next_prepared_by_the_relay(s):
    """The speed-ups kept (L4 speed): each relay's answer carries the next step prepared; it is fetched, checked and
    relayed as any other — three sends, the desk asked at the entry's relay (lever A: never at its fetch)."""
    assert run(s, "enter") == (200, {"done": True, "say": None})
    assert [p["action"]["type"] for p in s.hl_.sent] == ["updateLeverage", "order", "order"]
    assert s.hl_.position == D("1.5") and s.desk.asked == [("AVAX", "q1")]
    assert SQ.ENTRY == "entry"


# -- I3: the agent's address never carried by the page -----------------------------------------------------------------

EVIL = "0x" + "e6" * 20                                          # a key a page script holds


def _from(t, who, body, *, origin, site="same-site"):
    """A POST as a browser sends it: its session's cookie, its `Origin`, its `Sec-Fetch-Site`."""
    from email.message import Message
    m = Message()
    if who:
        m["Cookie"] = t.cookies[who]
    m["Origin"] = origin
    if site:
        m["Sec-Fetch-Site"] = site
    return t.answer("POST", RL.REGISTER_PATH, {}, body, m, t.store)


def test_i3_the_approval_is_of_the_agent_the_signer_registered_never_one_the_page_names(t):  # noqa: F811
    """Security review 2026-11-18, I3: the approval took the agent's address from the page — a page script swapped in its
    own and held an approved key for 180 days, page closed. The signer registers its own address itself, from its own
    origin, with the session's cookie; the approval is built from that registration alone, whatever the page names."""
    assert call(t, RL.APPROVAL_PATH, {"agent": EVIL})[0] == 409                      # nothing registered
    app = "http://localhost:8786"
    for who, body, origin, site in (("A", {"account": A, "agent": EVIL}, app, "same-origin"),  # the page's own script
                                    ("A", {"account": A, "agent": EVIL}, app, None),          # a browser without the site
                                    ("A", {"account": A, "agent": EVIL}, "http://localhost:8787", "same-site"),
                                    ("A", {"account": A, "agent": EVIL}, "https://evil.example", "cross-site"),
                                    ("A", {"account": A, "agent": EVIL}, RS, "cross-site"),
                                    ("A", {"account": "0x" + "b7" * 20, "agent": KEY_A}, RS, "same-site"),
                                    ("A", {"account": A, "agent": "0xnot"}, RS, "same-site"),
                                    (None, {"account": A, "agent": EVIL}, RS, "same-site")):
        assert _from(t, who, body, origin=origin, site=site)[0] in (401, 409), (who, origin, site)
    assert call(t, RL.APPROVAL_PATH, {"agent": EVIL})[0] == 409
    status, out, headers = _from(t, "A", {"account": A, "agent": KEY_A}, origin=RS)
    assert status == 200 and ("Access-Control-Allow-Origin", RS) in headers \
        and ("Access-Control-Allow-Credentials", "true") in headers
    assert call(t, RL.APPROVAL_PATH, {"agent": EVIL}, who="A2")[0] == 409            # another session's: never
    out = call(t, RL.APPROVAL_PATH, {"agent": EVIL})[1]
    assert out["typed"]["message"]["agentAddress"] == KEY_A                          # the signer's, the page's ignored
    assert call(t, RL.APPROVAL_PATH, {})[0] == 409                                   # once: a new approval, a new key
    _from(t, "A", {"account": A, "agent": KEY_A}, origin=RS)
    t.clock_.t += 301                                                                # five minutes, as a sign-in
    assert call(t, RL.APPROVAL_PATH, {})[0] == 409


# -- I4: one network ---------------------------------------------------------------------------------------------------


def test_i4_trading_starts_only_on_the_network_the_desk_reads():
    """Security review 2026-11-18, I4: `OI_NETWORK` (the desk's book, quotes, folders) and `OI_TRADING` (where actions
    go) were never compared — figures read on one network sent to the other. One network, or no start."""
    assert RL.network({}) is None and RL.network({"OI_NETWORK": "mainnet"}) is None
    assert RL.network({"OI_TRADING": "testnet", "OI_NETWORK": "testnet"}) == "testnet"
    for env in ({"OI_TRADING": "testnet"}, {"OI_TRADING": "testnet", "OI_NETWORK": "mainnet"},
                {"OI_TRADING": "mainnet", "OI_NETWORK": "mainnet"}):
        with pytest.raises(ValueError):
            RL.network(env)


def test_i4_the_signer_is_served_for_that_network_and_no_other_setting(monkeypatch):
    """The signer's network was a third setting (`serve(…, mainnet=False)`): it is now the trading network itself —
    none configured, or two networks, no signer page."""
    app = "http://localhost:8786"
    monkeypatch.delenv("OI_TRADING", raising=False)
    monkeypatch.setenv("OI_NETWORK", "testnet")
    with pytest.raises(ValueError):
        SG.files(app)
    monkeypatch.setenv("OI_TRADING", "testnet")
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    with pytest.raises(ValueError):
        SG.files(app)
    monkeypatch.setenv("OI_NETWORK", "testnet")
    page = SG.files(app)["/"][1].decode()
    assert 'data-app="http://localhost:8786" data-mainnet="false"' in page


# -- M3: the signer's origin -------------------------------------------------------------------------------------------


def test_m3_the_signer_s_origin_is_https_on_another_host_outside_this_machine():
    app = "https://app.example.com"
    assert SG.origin({"OI_SIGNER_ORIGIN": "https://signer.example.com", "OI_PUBLIC_ORIGIN": app}) == \
        "https://signer.example.com"
    for bad in ("http://signer.example.com", "https://app.example.com:8443", "https://app.example.com",
                "http://localhost:8785"):
        with pytest.raises(ValueError):
            SG.origin({"OI_SIGNER_ORIGIN": bad, "OI_PUBLIC_ORIGIN": app})
    local = "http://localhost:8786"                              # this Mac's scenes: two ports of one machine
    assert SG.origin({"OI_SIGNER_ORIGIN": "http://localhost:8785", "OI_PUBLIC_ORIGIN": local}) == "http://localhost:8785"
    with pytest.raises(ValueError):
        SG.origin({"OI_SIGNER_ORIGIN": local, "OI_PUBLIC_ORIGIN": local})


# -- M4: the trader's account ------------------------------------------------------------------------------------------


def test_m4_the_trader_s_account_is_refused_on_every_signed_route(t):  # noqa: F811
    """Security review 2026-11-18, M4: the account whose trader this service drives keeps today's path — never an agent
    of its own beside its trader's, never a signed action."""
    (t.root / "testnet").mkdir(parents=True, exist_ok=True)
    (t.root / "testnet" / "state.json").write_text(json.dumps({"account": "0x" + A[2:].upper()}))
    for path in (RL.AGENT_PATH, RL.NOSTOP_PATH):
        assert call(t, path, method="GET")[0] == 403, path
    for path in (RL.APPROVAL_PATH, RL.APPROVE_PATH, RL.PREPARE_PATH, RL.RELAY_PATH):
        assert call(t, path, {"coin": "AVAX", "agent": "0x" + "c3" * 20})[0] == 403, path
    assert call(t, RL.AGENT_PATH, method="GET", who="B")[0] == 200 and t.hl_.sent == []
