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
    return out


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
