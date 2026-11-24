"""THE SIMULATED LOAD OF THE BETA, ITS PARTS (beta Mainnet mandate §11.3.4; `scripts/load/hlsim.py`, `clients.py`,
`charge.py`): the fake Hyperliquid applies Hyperliquid's per-IP minute, its nonces, an action's expiry, the agent's
signature, fills and triggers as an account's book; its audit names a nonce or a cloid sent twice and a second entry on a
market held; the REAL relay (`orders.relay.Trading`) closes a position through it — the fake's answers are the shapes
the relay reads. The whole run — a hundred accounts, the service in its own process — is `heavy` (last test); the
numbers are measured on a machine, never here."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from decimal import Decimal as D
from email.message import Message
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "load"))
import charge  # noqa: E402
import clients  # noqa: E402
import fake  # noqa: E402
import hlsim  # noqa: E402

A = "0x" + "a1" * 20
AGENT = "0x" + "c3" * 20


def _market(tmp_path) -> Path:
    from openinterests.market import capture
    root = tmp_path / "market"
    root.mkdir()
    capture.append(root, {"t_ms": int(time.time() * 1000) - 60_000, "prev_day": {},
                          "ctx": {"AVAX": ["1", "10.5", "10.5", "0", "1"], "BTC": ["1", "100000", "100000", "0", "1"]}})
    return root


def _ex(tmp_path, **faults) -> hlsim.Exchange:
    return hlsim.Exchange(fake.Market(_market(tmp_path)), signatures=hlsim.Signatures("table"),
                          faults=hlsim.Faults(1, **faults))


def _sig(digest: bytes, address: str) -> dict:
    return {"r": hex(hlsim.Signatures.table_r(digest, address)), "s": hex(int(address, 16)), "v": 27}


def _approve(ex, account=A, agent=AGENT, nonce=None):
    from openinterests.account import agent as AG
    nonce = nonce or int(time.time() * 1000)
    action, typed = AG.approval(agent, chain_id=42161, network="testnet", now_ms=nonce)
    return ex.exchange({"action": action, "nonce": nonce, "signature": _sig(hlsim.Signatures.typed_digest(typed), account),
                        "vaultAddress": None, "expiresAfter": None})


def _send(ex, action, *, nonce=None, expires=None, agent=AGENT):
    nonce = nonce or int(time.time() * 1000)
    expires = expires if expires is not None else nonce + 25_000
    return ex.exchange({"action": action, "nonce": nonce, "expiresAfter": expires, "vaultAddress": None,
                        "signature": _sig(hlsim.Signatures.l1_digest(action, nonce, expires), agent)})


def _ioc(asset=0, buy=True, size="10", px="11", cloid=None, reduce=False):
    return {"type": "order", "grouping": "na", "orders": [
        {"a": asset, "b": buy, "p": px, "s": size, "r": reduce, "t": {"limit": {"tif": "Ioc"}},
         **({"c": cloid} if cloid else {})}]}


def test_the_fake_applies_hyperliquid_s_per_ip_minute_each_ip_its_own(tmp_path):
    ex = _ex(tmp_path)
    for _ in range(60):
        ex.charge(hlsim.VPS, 20)                             # 1 200: the minute full
    with pytest.raises(hlsim.Limited):
        ex.charge(hlsim.VPS, 2)
    ex.charge("browser-1", 20)                               # a browser's own budget
    assert ex.report()["weight"]["vps_max"] == 1200 and ex.counts["429:vps"] == 1


def test_an_agent_approved_trades_for_its_account_and_every_nonce_is_used_once(tmp_path):
    ex = _ex(tmp_path)
    assert _approve(ex)[0]["status"] == "ok"
    assert ex.info({"type": "extraAgents", "user": A})[0][0]["address"] == AGENT
    n = int(time.time() * 1000)
    got, user = _send(ex, _ioc(cloid="0x" + "01" * 16), nonce=n)
    assert user == A and "filled" in got["response"]["data"]["statuses"][0]
    assert ex.truth(A)["positions"] == {"AVAX": "10"}
    #: THE SAME NONCE AGAIN: refused, audited — sent twice
    got, _ = _send(ex, _ioc(size="1", cloid="0x" + "02" * 16), nonce=n)
    assert got["status"] == "err" and ex.report()["audit_counts"]["nonce_twice"] == 1
    #: PAST ITS EXPIRY: refused, audited; BY AN AGENT NEVER APPROVED: refused, audited
    got, _ = _send(ex, _ioc(size="1"), nonce=n + 1, expires=n - 1)
    assert got == {"status": "err", "response": "Action expired"}
    assert _send(ex, _ioc(size="1"), nonce=n + 2, agent="0x" + "e9" * 20)[0]["status"] == "err"
    counts = ex.report()["audit_counts"]
    assert counts["expired"] == 1 and counts["unknown_agent"] == 1


def test_a_noop_marks_its_nonce_used_as_hyperliquid_documents_it(tmp_path):
    """« Invalidate Pending Nonce » (exchange endpoint): on a nonce unused, `ok` and the nonce used — the action later
    signed with it refused, nothing applied; on a nonce used, refused. Neither is « a nonce sent twice » by the service.
    `noop_refused` (an agent not allowed, undocumented): refused, nothing marked — the action still applies."""
    ex = _ex(tmp_path)
    _approve(ex)
    n = int(time.time() * 1000)
    assert _send(ex, {"type": "noop"}, nonce=n)[0] == {"status": "ok", "response": {"type": "default"}}
    assert _send(ex, _ioc(cloid="0x" + "03" * 16), nonce=n)[0]["status"] == "err"
    assert ex.truth(A)["positions"] == {}
    assert _send(ex, _ioc(cloid="0x" + "04" * 16), nonce=n + 1)[0]["status"] == "ok"
    assert _send(ex, {"type": "noop"}, nonce=n + 1)[0]["status"] == "err"         # used by its action: refused
    ex.faults.set(noop_refused=True)
    assert _send(ex, {"type": "noop"}, nonce=n + 2)[0]["status"] == "err"
    assert _send(ex, _ioc(size="1", cloid="0x" + "05" * 16), nonce=n + 2)[0]["status"] == "ok"
    counts = ex.report()["audit_counts"]
    assert "nonce_twice" not in counts and counts["after_noop"] == 1 and counts["noop_on_used"] == 1


def test_a_cloid_twice_and_a_second_entry_on_a_market_held_are_audited(tmp_path):
    ex = _ex(tmp_path)
    _approve(ex)
    n = int(time.time() * 1000)
    _send(ex, _ioc(cloid="0x" + "0a" * 16), nonce=n)
    _send(ex, _ioc(cloid="0x" + "0a" * 16), nonce=n + 1)
    _send(ex, _ioc(size="2", cloid="0x" + "0b" * 16), nonce=n + 2)
    counts = ex.report()["audit_counts"]
    assert counts["cloid_twice"] == 1 and counts["second_entry"] == 1


def test_an_immediate_order_may_fill_in_part(tmp_path):
    ex = _ex(tmp_path, partial_rate=1.0)
    _approve(ex)
    got, _ = _send(ex, _ioc(size="10"))
    filled = D(got["response"]["data"]["statuses"][0]["filled"]["totalSz"])
    assert D("3") <= filled <= D("7") and ex.truth(A)["positions"] == {"AVAX": f"{filled:f}"}


def test_nobody_there_a_limit_fills_then_its_stop_triggers(tmp_path):
    ex = _ex(tmp_path)
    _approve(ex)
    n = int(time.time() * 1000)
    stop = {"type": "order", "grouping": "positionTpsl", "orders": [
        {"a": 0, "b": False, "p": "9", "s": "0", "r": True, "t": {"trigger": {"isMarket": True, "triggerPx": "10",
                                                                             "tpsl": "sl"}}}]}
    assert _send(ex, stop, nonce=n)[0]["response"]["data"]["statuses"] == ["waitingForTrigger"]
    limit = {"type": "order", "grouping": "na", "orders": [
        {"a": 0, "b": True, "p": "10.3", "s": "5", "r": False, "t": {"limit": {"tif": "Gtc"}}}]}
    assert "resting" in _send(ex, limit, nonce=n + 1)[0]["response"]["data"]["statuses"][0]
    assert ex.tick("AVAX", "10.29") == 1 and ex.truth(A)["positions"] == {"AVAX": "5"}
    assert ex.tick("AVAX", "9.95") == 1 and ex.truth(A)["positions"] == {}
    assert [f["dir"] for f in ex.info({"type": "userFillsByTime", "user": A, "startTime": 0})[0]] == [
        "Open Long", "Close Long"]


def test_a_limit_s_attached_target_left_without_a_position_is_cancelled_as_hyperliquid_does(tmp_path):
    """Hyperliquid's `reduceOnlyCanceled`: a reduce-only order that would no longer reduce a position is cancelled — the
    limit's attached Target, once its stop closed the position, never left resting (lot L4, B-2 bench, 2026-11-20)."""
    ex = _ex(tmp_path)
    _approve(ex)
    n = int(time.time() * 1000)
    stop = {"type": "order", "grouping": "positionTpsl", "orders": [
        {"a": 0, "b": False, "p": "9", "s": "0", "r": True, "t": {"trigger": {"isMarket": True, "triggerPx": "10",
                                                                             "tpsl": "sl"}}}]}
    _send(ex, stop, nonce=n)
    limit = {"type": "order", "grouping": "normalTpsl", "orders": [
        {"a": 0, "b": True, "p": "10.3", "s": "5", "r": False, "t": {"limit": {"tif": "Gtc"}}, "c": "0x" + "a" * 32},
        {"a": 0, "b": False, "p": "12", "s": "5", "r": True, "t": {"trigger": {"isMarket": True, "triggerPx": "12",
                                                                              "tpsl": "tp"}}, "c": "0x" + "b" * 32}]}
    _send(ex, limit, nonce=n + 1)
    assert ex.tick("AVAX", "10.29") == 1 and "0x" + "b" * 32 in ex.truth(A)["orders"]      # filled: its Target active
    assert ex.tick("AVAX", "9.95") == 1 and ex.truth(A) == {"positions": {}, "orders": []}
    got = ex.info({"type": "orderStatus", "user": A, "oid": "0x" + "b" * 32})[0]
    assert got["order"]["status"] == "reduceOnlyCanceled"


def test_the_table_signatures_of_the_simulated_browser_are_the_fake_s(tmp_path):
    b = clients.Browser(3, api=1, origin="http://localhost:1", signer="http://localhost:2", fake=3, crypto="table",
                        timings=clients.Timings())
    action = _ioc()
    sig = b.sign_l1(action, 5, 6)
    assert hlsim.Signatures("table").l1(action, 5, 6, sig) == b.agent
    assert hlsim.Signatures("table").l1(dict(action, type="cancel"), 5, 6, sig) is None
    from openinterests.account import agent as AG
    action, typed = AG.approval(b.agent, chain_id=42161, network="testnet", now_ms=7)
    joined = b.sign_typed(typed)
    split = AG.split(joined)
    assert hlsim.Signatures("table").approval(action, split) == b.address


def test_an_answer_naming_another_simulated_account_is_a_leak():
    t = clients.Timings()
    a, b = (clients.Browser(i, api=1, origin="o", signer="s", fake=2, crypto="table", timings=t) for i in (1, 2))
    text = json.dumps({"x": b.address})
    import re
    others = {x for x in re.findall(r"0x[0-9a-f]{40}", text) if t.owners.get(x, a.i) != a.i}
    assert others == {b.address} and t.owners[a.agent] == 1


def test_the_verdict_judges_each_threshold_on_what_was_seen():
    rows = [{"gesture": "close", "label": "burst", "ms": ms, "outcome": "done", "say": "Closed"} for ms in
            (100, 200, 6000)] + [{"gesture": "move_stop", "label": "burst", "ms": 300, "outcome": "refused",
                                  "say": "Not done"}]
    result = {"gesture_rows": rows, "leaks": [], "fake": {"audit_counts": {"nonce_twice": 1},
                                                          "weight": {"vps_max": 1300}},
              "reconcile": {"sequence_left": [], "held_without_record": [{"account": 1}],
                            "record_without_position": []},
              "processes": {"service": {"rss_peak_mb": 120}}, "scenes": {"silent": {"flat_claims": []}}}
    v = charge.verdict(result)
    assert v["close_protect_refused"] == {"limit": 0, "seen": 1, "ok": False}
    assert v["close_protect_p95_ms"]["ok"] is False and v["nonce_twice"]["ok"] is False
    assert v["state_vs_exchange"]["seen"] == 1 and v["vps_weight_per_min"]["ok"] is False
    assert v["leaks"]["ok"] is True and v["service_rss_mb"]["ok"] is True


def test_a_scene_not_run_is_not_observed_and_the_service_s_own_peak_judges_its_memory():
    """Codex's review of 165c3e00: `--quick` (no silent scene) or a silent scene failed certified « unknown never flat »;
    a peak between two `ps` samples, or under macOS's compressor, left the memory green."""
    result = {"gesture_rows": [], "leaks": [], "fake": {"audit_counts": {}, "weight": {"vps_max": 0}},
              "reconcile": {"a": []}, "processes": {"service": {"rss_peak_mb": 120}, "service_self": {"maxrss_mb": 160}},
              "scenes": {}}
    v = charge.verdict(result)
    assert v["flat_on_unknown"] == {"limit": 0, "seen": None, "ok": None}
    assert v["service_rss_mb"] == {"limit": 150, "seen": 160, "ok": False}
    result["scenes"]["silent"] = {"error": "StopIteration: "}
    assert charge.verdict(result)["flat_on_unknown"]["ok"] is None


def test_the_fake_queues_a_burst_of_connections(tmp_path):
    srv = hlsim.server(_ex(tmp_path), None, port=0)
    try:
        assert srv.request_queue_size >= 256 and type(srv).request_queue_size >= 256
    finally:
        srv.server_close()


class _HL:
    """The relay's Hyperliquid, the fake's book in this process."""

    def __init__(self, ex):
        self.ex = ex

    def info(self, body):
        return json.loads(json.dumps(self.ex.info(body)[0]))

    def exchange(self, payload):
        return json.loads(json.dumps(self.ex.exchange(json.loads(json.dumps(payload)))[0]))


def _headers(cookie=None, origin=None, site=None):
    m = Message()
    if cookie:
        m["Cookie"] = cookie
    if origin:
        m["Origin"] = origin
    if site:
        m["Sec-Fetch-Site"] = site
    return m


@pytest.mark.parametrize("relay_once", ("sends", "refuses its first send", "sends in the opening's millisecond"))
def test_the_real_relay_closes_a_position_through_the_fake(tmp_path, monkeypatch, relay_once):
    """THE FAKE'S SHAPES ARE THE RELAY'S: « Enable trading » and « Close » through `Trading.answer`, its recoveries the
    bench's (`serve.table_crypto`), the fake's book the truth. Its relay refusing its first send (« Changed. », the
    page holding its signature: under a full suite's load, the book moved between its fetch and its relay), the noop on
    its nonce is offered, signed and relayed as the page does it, the close prepared again: « Closed » all the same."""
    from openinterests.account import sessions as S
    from openinterests.orders import relay as RL
    monkeypatch.setenv("OI_NETWORK", "testnet")
    ex = _ex(tmp_path)
    signer = "http://localhost:8785"
    b = clients.Browser(5, api=1, origin="o", signer=signer, fake=2, crypto="table", timings=clients.Timings())
    store = S.SessionStore(tmp_path / "s.json")
    cookie = f"{S.COOKIE_NAME}={store.open(b.address, chain_id=42161)}"
    t = RL.Trading(tmp_path / "data", net="testnet", signer=signer, hl=_HL(ex))
    sig = hlsim.Signatures("table")
    t._recover_typed = lambda typed, s: sig._table(hlsim.Signatures.typed_digest(typed), s) or ""
    t._recover_l1 = lambda p, s: sig._table(hlsim.Signatures.l1_digest(p["action"], p["nonce"], p["end"]), s) or ""
    call = lambda path, body, **h: t.answer("POST", path, {}, body, _headers(cookie, **h), store)  # noqa: E731
    assert call(RL.REGISTER_PATH, {"account": b.address, "agent": b.agent}, origin=signer, site="same-site")[0] == 200
    status, x, _ = call(RL.APPROVAL_PATH, {})
    assert status == 200
    status, got, _ = call(RL.APPROVE_PATH, {"id": x["id"], "signature": b.sign_typed(x["typed"])})
    assert status == 200 and got["agent"]["address"] == b.agent
    #: A POSITION THE ACCOUNT HOLDS, its agent's own order at the fake — ITS NONCE GIVEN BY THE RELAY'S OWN ALLOCATOR
    #: (`State.nonce`), as every nonce of an agent is in the product (H7: only the relay sends): never one the relay's
    #: next action could take again in the same millisecond
    n = t._state(b.address).nonce(b.agent, int(time.time() * 1000))
    action = _ioc()
    ex.exchange({"action": action, "nonce": n, "expiresAfter": n + 25_000, "vaultAddress": None,
                 "signature": b.sign_l1(action, n, n + 25_000)})
    assert ex.truth(b.address)["positions"] == {"AVAX": "10"}
    if relay_once == "sends in the opening's millisecond":
        #: THE RELAY'S FIRST NONCE IN THE OPENING'S MILLISECOND (the flake: « {'next': True, 'wait': 25997} » — the
        #: close refused « duplicate nonce », its noop on that used nonce refused too, the expiry waited for; 3 runs in 40
        #: on a Mac): the clock held there
        t.clock = lambda: n / 1000
    gid = hashlib.sha256(b"close").hexdigest()[:32]
    if relay_once == "refuses its first send":
        refusal, refused = t._refusal, []

        def once(p, seq):
            if p["step"] == "close" and len(refused) < 2:    # at its signer's fetch, given; at its relay, refused
                refused.append(p["step"])
                return ("", None) if len(refused) == 1 else ("Changed.", None)
            return refusal(p, seq)
        t._refusal = once
    status, step, _ = call(RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "close", "gid": gid})
    assert status == 200 and step.get("id"), step
    #: EACH STEP THE RELAY OFFERS FOLLOWED AS THE PAGE FOLLOWS IT (`wallet.js`, `clients.Browser.run`): fetched by the
    #: signer, signed by the agent, relayed — a noop on an exit's nonce when its answer came too late (`relay.SETTLE`;
    #: under a full suite's load, an answer past `EXIT_ANSWER_S`) among them. Its end, whatever the path: « Closed »
    kinds = []
    for _ in range(6):
        status, p, _ = t.answer("GET", RL.PREPARED_PATH, {"id": [step["id"]]}, {}, _headers(origin=signer), store)
        assert status == 200, p
        kinds.append(p["action"]["type"])
        status, out, _ = call(RL.RELAY_PATH, {"id": step["id"], "signature": b.sign_l1(p["action"], p["nonce"],
                                                                                       p["expiresAfter"])})
        assert status == 200, out
        if not out.get("id"):
            break
        step = out
    assert out == {"done": True, "say": "Closed"}, (out, kinds)
    assert kinds == (["order", "noop", "order"] if relay_once == "refuses its first send" else ["order"]), kinds
    assert ex.truth(b.address)["positions"] == {}
    assert not ex.report()["audit_counts"]


@pytest.mark.heavy
def test_the_whole_run_holds_its_invariants(tmp_path):
    """THE RUN ITSELF, SMALL (`--quick`, a dozen accounts, the bench's signatures): the service in its own process, the
    fake in its own; every nonce and cloid once, no second entry, no answer naming another account, each account's
    record what the exchange holds. Its numbers are not the trial's: those are measured on a machine of the VPS's size."""
    out = tmp_path / "run"
    subprocess.run([sys.executable, str(REPO / "scripts/load/charge.py"), "--out", str(out), "--accounts", "12",
                    "--crypto", "table", "--quick", "--ip-budget", "1000000", "--port", "8930"], check=True,
                   timeout=900)
    r = json.loads((out / "result.json").read_text())
    v = r["verdict"]
    for k in ("leaks", "second_entry", "nonce_twice", "cloid_twice", "expired_or_unknown_agent", "state_vs_exchange"):
        assert v[k]["ok"], (k, v[k], r["reconcile"])
    assert r["scenes"]["onboard"]["enabled"] == 11 and r["scenes"]["restart"]["killed"]
