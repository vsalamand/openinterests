"""SIGNED TRADING AGAINST THE OFFICIAL SDK 0.24.0, BYTE FOR BYTE (trading plan, lot L1) — every payload signed:
the agent's approval the wallet signs (`account.agent`), each action the browser's signer signs (`orders_signer_vectors`,
replayed in a real browser by `test_orders_signer.py`), and the two recoveries the server makes. Real SDK, real keys
made here, pinned environment (deploy/probe-requirements.txt): THE IMPORTS ARE MANDATORY, as `test_account_siwe.py`
says; the fast lane deselects these by their marker. `OI_SIGNER_VECTORS=write` rewrites the vectors file."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from openinterests.account import agent as AG
from openinterests.orders import actions as AC
from openinterests.orders import relay as RL

pytestmark = pytest.mark.sdk_contract
VECTORS = Path(__file__).with_name("orders_signer_vectors.json")
TEST_KEY = "0x" + "5a" * 31 + "01"                      # throwaway, never funded, never registered anywhere
E = 1_800_000_030_000
NONCE = E - 15_000


def _actions() -> dict:
    """Every builder of `orders.actions`, as `test_orders_actions` holds them against the SDK, and the leverage."""
    from tests.test_orders_actions import CASES
    out = {name: built.action for name, (built, _sdk) in CASES.items()}
    out["leverage_isolated"] = AC.update_leverage(4, 3, expires_after=E).action
    out["leverage_cross"] = AC.update_leverage(1, 20, cross=True, expires_after=E).action
    #: LOT H3: A BUILDER'S MARKET'S IDS, PAST 65535 (msgpack's four-byte integer) — Testnet's `scpe:SHAU` (120001) and
    #: its last dex's first market (rank 285, 2026-11-19: 2950000)
    for name, built in tuple(out.items()):
        if name in ("limit_with_target", "position_stop_and_target", "ioc_entry", "modify_by_oid", "cancel",
                    "leverage_isolated"):
            for asset in (120_001, 2_950_000):
                out[f"hip3_{asset}_{name}"] = _renumbered(built, asset)
    return out


def _renumbered(action: dict, asset: int) -> dict:
    """The same action on market `asset`."""
    a = json.loads(json.dumps(action))
    for w in a.get("orders", ()):
        w["a"] = asset
    for m in a.get("modifies", ()):
        m["order"]["a"] = asset
    for c in a.get("cancels", ()):
        c["a" if "a" in c else "asset"] = asset
    if "asset" in a:
        a["asset"] = asset
    return a


def vectors() -> dict:
    from eth_account import Account
    from hyperliquid.utils.signing import action_hash, sign_l1_action
    wallet = Account.from_key(TEST_KEY)
    return {"sdk": "hyperliquid-python-sdk 0.24.0", "key": TEST_KEY, "address": wallet.address.lower(), "vectors": [
        {"name": name, "action": action, "nonce": NONCE, "expiresAfter": E,
         "hash": "0x" + action_hash(action, None, NONCE, E).hex(),
         "signature": sign_l1_action(wallet, action, None, NONCE, E, False)} for name, action in _actions().items()]}


def test_the_signer_s_vectors_are_the_sdk_s_for_every_builder():
    got = vectors()
    if os.environ.get("OI_SIGNER_VECTORS") == "write":
        VECTORS.write_text(json.dumps(got, indent=1) + "\n")
    assert json.loads(VECTORS.read_text()) == got


@pytest.mark.parametrize("chain", (0x66EEE, 42161, 1))
def test_the_approval_hashes_and_signs_as_the_sdk_s_on_any_chain(chain):
    from eth_account import Account
    from eth_account.messages import encode_typed_data
    from hyperliquid.utils.signing import sign_agent, user_signed_payload
    wallet, agent = Account.create(), Account.create().address
    action, typed = AG.approval(agent, chain_id=chain, network="testnet", now_ms=E)
    sdk = {"type": "approveAgent", "agentAddress": agent, "agentName": action["agentName"], "nonce": E}
    if chain == 0x66EEE:                                  # the SDK's own chain: its signature, as it posts it
        ours = wallet.sign_message(encode_typed_data(full_message=typed))
        assert sign_agent(wallet, sdk, False) == {"r": hex(ours.r), "s": hex(ours.s), "v": ours.v}
        assert {**sdk, "agentAddress": agent.lower()} == action
    sdk.update(signatureChainId=hex(chain), hyperliquidChain="Testnet")
    sdk_data = user_signed_payload("HyperliquidTransaction:ApproveAgent", AG.TYPES, sdk)
    assert encode_typed_data(full_message=sdk_data).body == encode_typed_data(full_message=typed).body
    signed = wallet.sign_message(encode_typed_data(full_message=sdk_data))
    assert AG.recover(typed, AG.split("0x" + bytes(signed.signature).hex())) == wallet.address.lower()


def test_the_relay_recovers_the_agent_from_the_sdk_s_signature_and_nobody_else(tmp_path):
    from eth_account import Account
    from hyperliquid.utils.signing import sign_l1_action
    agent, other = Account.create(), Account.create()
    prep = {"action": AC.update_leverage(4, 3, expires_after=E).action, "nonce": NONCE, "end": E}
    t = RL.Trading(tmp_path, net="testnet", signer="http://localhost:8785", hl=None)
    sig = RL._agent_signature(sign_l1_action(agent, prep["action"], None, NONCE, E, False))
    assert t._recover_l1(prep, sig) == agent.address.lower()
    assert t._recover_l1({**prep, "nonce": NONCE + 1}, sig) != agent.address.lower()
    assert t._recover_l1(prep, RL._agent_signature(sign_l1_action(other, prep["action"], None, NONCE, E, False))) \
        != agent.address.lower()


#: A BUILDER'S DEX AS TESTNET LISTS ONE (`perpDexs`, 2026-11-19: Hyperliquid's own first, unnamed), ITS `meta`
HIP3_DEXES = [None, {"name": "test"}, {"name": "scpe"}]
HIP3_META = {"universe": [{"name": "scpe:SHCU", "szDecimals": 5}, {"name": "scpe:SHAU", "szDecimals": 4}],
             "collateralToken": 0}


def _exchange(coin):
    """The SDK's own `Exchange`, numbering the markets itself — a builder's from `perpDexs` and its dex's `meta`
    (`Info.__init__`, `perp_dexs`), answered here without the network."""
    from unittest import mock

    from eth_account import Account
    from hyperliquid.exchange import Exchange
    from hyperliquid.info import Info

    from tests.test_orders_actions import META
    spot = {"tokens": [{"index": 0, "name": "USDC", "szDecimals": 8}],
            "universe": [{"index": 0, "name": "USDC", "tokens": [0, 0]}]}
    answers = {("perpDexs", None): HIP3_DEXES, ("meta", "scpe"): HIP3_META}
    with mock.patch.object(Info, "post", lambda self, path, body: answers[(body["type"], body.get("dex"))]):
        return Exchange(Account.from_key("0x" + "11" * 32), "https://api.hyperliquid-testnet.xyz", meta=META,
                        spot_meta=spot, perp_dexs=["", "scpe"] if ":" in coin else None)


@pytest.mark.parametrize("coin", ("ETH", "scpe:SHAU"))
@pytest.mark.parametrize("step", ("leverage", "protect", "entry", "unprotect", "close",
                                  "limit stop", "limit entry", "rest", "cancel target", "set stop",
                                  "move stop", "move limit", "move target", "reduce"))
def test_each_step_of_place_order_and_close_is_the_sdk_s_action_byte_for_byte(step, coin):
    """Trading plan, lots L2, L3: every action a sequence prepares (`orders.sequences`) hashes as the SDK's for the same
    order — a limit's stop alone, its `Gtc` order and attached Target, « Cancel »'s rest and Target, « Set stop ». LOT H3:
    the same on a builder's market (`scpe:SHAU`), its id the relay's (`Trading._learn`) — the SDK's own numbering."""
    from decimal import Decimal as D

    from hyperliquid.utils.signing import action_hash
    from hyperliquid.utils.types import Cloid

    from openinterests.orders import sequences as SQ
    from tests.test_orders_actions import _lim, _trig
    seq = SQ.entry({"coin": "ETH", "long": True, "qty": "0.0068", "limit": "2500", "stop": "2400", "target": "2700",
                    "leverage": 3, "quote": "q"}, 0)
    c = seq["cloids"]
    ex = _exchange(coin)
    t = RL.Trading(Path("."), net="testnet", signer="http://localhost:8785", hl=None)
    asset = t._market(t._learn(coin, [HIP3_META, HIP3_DEXES]), coin)[0] if ":" in coin else 1
    assert asset == ex.info.coin_to_asset[coin] == (120_001 if ":" in coin else 1)
    f = {"asset": asset, "szd": 4, "position": D("0.0068"), "listed": {987: {"cloid": c["stop"], "pos": True}},
         "leverage": (3, False), "mark": D("2450")}
    rec = {"long": True, "target": "2700", "cloids": dict(c)}
    #: LOT L4: « Move stop » the position's stop (size 0, its cloid kept), « Modify order » the limit then its attached
    #: Target (a size of their own), « Reduce » a reduce-only `Ioc` of the part
    f["listed"].update({988: {"cloid": c["entry"], "pos": False, "sl": False, "px": "2500", "sz": "0.0068"},
                        989: {"cloid": c["target"], "pos": False, "sl": False, "tp": True, "px": "2700", "sz": "0.0068"}})
    f["listed"][987].update(sl=True, px="2400", sz="0.0")
    mods = {"move stop": ("stop", "2390", None), "move limit": ("entry", "2490", "0.0067"),
            "move target": ("target", "2750", "0.0067")}
    seq = (SQ.change("ETH", True, [dict(zip(("role", "px", "sz"), mods[step]))], 0, says=SQ.MOVED["order"], order=rec)
           if step in mods else SQ.reduce("ETH", D("0.0068"), D("0.0034"), 0) if step == "reduce" else
           SQ.close("ETH", 0) if step == "close" else
           dict(seq, gtc=True, guard=["stop"], step=step.split()[1].replace("stop", "protect")) if step.startswith("limit")
           else dict(SQ.cancel("ETH", dict(rec, cloids={**c, "entry": c["stop"]}), 0), step="protect")
           if step == "cancel target" else SQ.cancel("ETH", dict(rec, cloids={**c, "entry": c["stop"]}), 0)
           if step == "rest" else SQ.stop("ETH", True, "2400", 0) if step == "set stop"
           else dict(seq, step=step, placed=[c["stop"]]))
    made, seq = SQ.action(seq, f, expires_after=E)
    sent = []
    ex.post = lambda path, payload: sent.append(payload) or {"status": "ok"}
    ex.set_expires_after(E)
    k = Cloid.from_str
    {"leverage": lambda: ex.update_leverage(3, coin, False),
     "protect": lambda: ex.bulk_orders([_trig(coin, False, 0.0, 2400.0, "sl", k(c["stop"])),
                                        _trig(coin, False, 0.0, 2700.0, "tp", k(c["target"]))], None, "positionTpsl"),
     "entry": lambda: ex.bulk_orders([_lim(coin, True, 0.0068, 2500.0, "Ioc", k(c["entry"]))]),
     "unprotect": lambda: ex.cancel(coin, 987),
     "close": lambda: ex.bulk_orders([_lim(coin, False, 0.0068, 2425.5, "Ioc", k(seq["cloids"]["close"]), ro=True)]),
     "limit stop": lambda: ex.bulk_orders([_trig(coin, False, 0.0, 2400.0, "sl", k(c["stop"]))], None, "positionTpsl"),
     "limit entry": lambda: ex.bulk_orders([_lim(coin, True, 0.0068, 2500.0, "Gtc", k(c["entry"])),
                                            _trig(coin, False, 0.0068, 2700.0, "tp", k(c["target"]))], None, "normalTpsl"),
     "rest": lambda: ex.cancel(coin, 987),
     "cancel target": lambda: ex.bulk_orders([_trig(coin, False, 0.0, 2700.0, "tp", k(seq["cloids"]["target"]))], None,
                                             "positionTpsl"),
     "set stop": lambda: ex.bulk_orders([_trig(coin, False, 0.0, 2400.0, "sl", k(seq["cloids"]["stop"]))], None,
                                        "positionTpsl"),
     "move stop": lambda: ex.bulk_modify_orders_new([{"oid": 987, "order": _trig(coin, False, 0.0, 2390.0, "sl",
                                                                                   k(c["stop"]))}]),
     "move limit": lambda: ex.bulk_modify_orders_new([{"oid": 988, "order": _lim(coin, True, 0.0067, 2490.0, "Gtc",
                                                                                  k(c["entry"]))}]),
     "move target": lambda: ex.bulk_modify_orders_new([{"oid": 989, "order": _trig(coin, False, 0.0067, 2750.0, "tp",
                                                                                    k(c["target"]))}]),
     "reduce": lambda: ex.bulk_orders([_lim(coin, False, 0.0034, 2425.5, "Ioc", k(seq["cloids"]["close"]), ro=True)])
     }[step]()
    (payload,) = sent
    assert payload["action"] == made.action and payload["expiresAfter"] == made.expires_after
    assert action_hash(made.action, None, NONCE, E) == action_hash(payload["action"], None, NONCE, E)
