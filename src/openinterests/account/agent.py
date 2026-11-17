"""« ENABLE TRADING », THE MAIN WALLET'S SECOND SIGNATURE — trading plan, lot L1; beta Mainnet mandate rev. 3 §5.

The wallet is asked twice in all: to prove the address (`siwe`), and here, to approve the agent key the signer holds
for this account — a NAMED agent, `openinterests`, valid 180 days. The server builds the approval exactly as the
official SDK 0.24.0 (`hyperliquid.utils.signing.sign_agent`, `user_signed_payload`; `Exchange.approve_agent`), with one
difference the SDK allows (« signatureChainId … can be any chain »): it is signed on the session's chain — the wallet's,
the only one a wallet signs typed data on —, while Hyperliquid's network is carried apart (`hyperliquidChain`). The
server checks the signer is the session's address before anything is sent; the page never chooses what is approved
beyond the agent's address, which the signer gave it. « Disable trading » approves, under the same name, an address
whose key exists nowhere (`throwaway`): the agent it replaces stops."""
from __future__ import annotations

import secrets

from .sessions import address_of

#: ONE NAME (plan §3.3): a second browser enabling trading replaces the first's agent — Hyperliquid keeps one per name
NAME = "openinterests"
#: AT MOST 180 DAYS (Hyperliquid: « valid_until {timestamp} after the name … at most 180 days in the future »), less an
#: hour so that a clock ahead of Hyperliquid's never asks more
VALID_MS = 180 * 86_400_000 - 3_600_000
TYPES = [{"name": "hyperliquidChain", "type": "string"}, {"name": "agentAddress", "type": "address"},
         {"name": "agentName", "type": "string"}, {"name": "nonce", "type": "uint64"}]
PRIMARY = "HyperliquidTransaction:ApproveAgent"
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141


def valid_until(now_ms: int) -> int:
    return int(now_ms) + VALID_MS


def throwaway() -> str:
    """An address whose key was never made: twenty random bytes."""
    return "0x" + secrets.token_hex(20)


def approval(agent, *, chain_id: int, network: str, now_ms: int) -> "tuple[dict, dict]":
    """(the action Hyperliquid receives, the EIP-712 typed data the wallet signs) — the SDK's, field for field."""
    if network not in ("testnet", "mainnet"):
        raise ValueError(network)
    action = {"type": "approveAgent", "agentAddress": address_of(agent),
              "agentName": f"{NAME} valid_until {valid_until(now_ms)}", "nonce": int(now_ms),
              "signatureChainId": hex(int(chain_id)), "hyperliquidChain": network.capitalize()}
    typed = {"domain": {"name": "HyperliquidSignTransaction", "version": "1", "chainId": int(chain_id),
                        "verifyingContract": "0x" + "0" * 40},
             "types": {PRIMARY: TYPES, "EIP712Domain": [
                 {"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                 {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}]},
             "primaryType": PRIMARY,
             #: WHAT THE WALLET SHOWS: the four fields signed, nothing else
             "message": {k["name"]: action[k["name"]] for k in TYPES}}
    return action, typed


def split(signature) -> dict:
    """A wallet's 65-byte signature as Hyperliquid takes it, {r, s, v} written as the SDK writes them — one canonical
    form only (r, s in range, s low, v 27 or 28), else ValueError."""
    if not isinstance(signature, str) or len(signature) != 132 or not signature.startswith("0x"):
        raise ValueError("signature")
    raw = bytes.fromhex(signature[2:])
    r, s, v = int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:64], "big"), raw[64]
    v = v + 27 if v in (0, 1) else v
    if not (1 <= r < _N and 1 <= s <= _N // 2 and v in (27, 28)):
        raise ValueError("signature")
    return {"r": hex(r), "s": hex(s), "v": v}


def recover(typed: dict, signature: dict) -> str:
    """The lower-case address that signed `typed` (`eth_account`, pinned in deploy/probe-requirements.txt)."""
    from eth_account import Account
    from eth_account.messages import encode_typed_data
    vrs = (signature["v"], int(signature["r"], 16), int(signature["s"], 16))
    return Account.recover_message(encode_typed_data(full_message=typed), vrs=vrs).lower()


def read_back(agents, agent: str) -> "dict | None":
    """THE AGENT AS HYPERLIQUID LISTS IT (`extraAgents`): ours — its address and our name — with its end, else None."""
    for a in agents if isinstance(agents, list) else ():
        name = str(a.get("name") or "").split(" valid_until ", 1)[0] if isinstance(a, dict) else ""
        if name == NAME and str(a.get("address") or "").lower() == agent and isinstance(a.get("validUntil"), int):
            return {"address": agent, "valid_until": a["validUntil"]}
    return None
