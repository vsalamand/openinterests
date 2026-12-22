"""THE PRODUCT'S HYPERLIQUID ACTIONS (`openinterests.orders.actions`) — the exact bytes, the expiry, reduce-only, and
wired to nothing (signed-trials gate, Vincent's GO of 2026-11-17).

`GOLDEN` is each action as the official SDK 0.24.0 builds it for the same order (captured from the SDK, key order
kept: msgpack keeps it). The fast lane, which has no SDK, compares the builders to it; the `sdk_contract` test
recomputes it from the real SDK and holds the action hash (msgpack + nonce + expiresAfter) and the phantom-agent
signature byte for byte — the SDK's imports are inside it, mandatory, as `test_wiring_sdk_contract.py` says."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from openinterests.orders import actions as A

E = 1_800_000_030_000
C1, C2, C3 = "0x" + "a1" * 16, "0x" + "b2" * 16, "0x" + "c3" * 16
ETH, SUI = 1, 2                                       # their indices in META below: an asset mixed up shows
META = {"universe": [{"name": "BTC", "szDecimals": 5}, {"name": "ETH", "szDecimals": 4},
                     {"name": "SUI", "szDecimals": 1}]}


def _trig(coin, buy, sz, trigger, tpsl, cloid, limit=None):
    return {"coin": coin, "is_buy": buy, "sz": sz, "limit_px": limit or trigger, "reduce_only": True, "cloid": cloid,
            "order_type": {"trigger": {"triggerPx": trigger, "isMarket": limit is None, "tpsl": tpsl}}}


def _lim(coin, buy, sz, px, tif, cloid, ro=False):
    return {"coin": coin, "is_buy": buy, "sz": sz, "limit_px": px, "order_type": {"limit": {"tif": tif}},
            "reduce_only": ro, "cloid": cloid}


#: name → (the builder's output, the SDK call that must make the same action; `c` turns a cloid into the SDK's Cloid)
CASES = {
    "position_stop": (A.position_protections(ETH, long=True, stop_px="2400.50", stop_cloid=C1, expires_after=E),
                      lambda ex, c: ex.bulk_orders([_trig("ETH", False, 0.0, 2400.5, "sl", c(C1))], None,
                                                   "positionTpsl")),
    "position_stop_short": (A.position_protections(SUI, long=False, stop_px="3.7125", expires_after=E),
                            lambda ex, c: ex.bulk_orders([_trig("SUI", True, 0.0, 3.7125, "sl", None)], None,
                                                         "positionTpsl")),
    "position_stop_and_target": (
        A.position_protections(ETH, long=True, stop_px="2400", target_px="2700.1", stop_cloid=C1, target_cloid=C2,
                               expires_after=E),
        lambda ex, c: ex.bulk_orders([_trig("ETH", False, 0.0, 2400.0, "sl", c(C1)),
                                      _trig("ETH", False, 0.0, 2700.1, "tp", c(C2))], None, "positionTpsl")),
    "position_target_at_limit": (
        A.position_protections(ETH, long=True, target_px="2699.9", target_limit_px="2700", target_cloid=C2,
                               expires_after=E),
        lambda ex, c: ex.bulk_orders([_trig("ETH", False, 0.0, 2699.9, "tp", c(C2), limit=2700.0)], None,
                                     "positionTpsl")),
    "limit_with_target": (
        A.limit_with_target(ETH, long=True, size="0.0068", limit_px="2500.5", target_px="2600", cloid=C1,
                            target_cloid=C2, expires_after=E),
        lambda ex, c: ex.bulk_orders([_lim("ETH", True, 0.0068, 2500.5, "Gtc", c(C1)),
                                      _trig("ETH", False, 0.0068, 2600.0, "tp", c(C2))], None, "normalTpsl")),
    "limit_with_target_at_limit": (
        A.limit_with_target(SUI, long=True, size="4.5", limit_px="3.75", target_px="3.89", target_limit_px="3.9",
                            cloid=C1, target_cloid=C2, expires_after=E),
        lambda ex, c: ex.bulk_orders([_lim("SUI", True, 4.5, 3.75, "Gtc", c(C1)),
                                      _trig("SUI", False, 4.5, 3.89, "tp", c(C2), limit=3.9)], None, "normalTpsl")),
    "fallback_stop": (A.fallback_stop(ETH, long=True, size="0.0068", stop_px="2425.5", cloid=C3, expires_after=E),
                      lambda ex, c: ex.bulk_orders([_trig("ETH", False, 0.0068, 2425.5, "sl", c(C3))], None, "na")),
    "ioc_entry": (A.orders([A.limit_order(ETH, is_buy=True, size="0.0068", limit_px="2500", tif="Ioc", cloid=C1)],
                           expires_after=E),
                  lambda ex, c: ex.bulk_orders([_lim("ETH", True, 0.0068, 2500.0, "Ioc", c(C1))], None, "na")),
    "reduce_only_close": (A.orders([A.limit_order(ETH, is_buy=False, size="0.0068", limit_px="2450", tif="Ioc",
                                                  reduce_only=True)], expires_after=E),
                          lambda ex, c: ex.bulk_orders([_lim("ETH", False, 0.0068, 2450.0, "Ioc", None, ro=True)],
                                                       None, "na")),
    "modify_by_oid": (A.modify(123456789, A.trigger_order(ETH, is_buy=False, size=0, trigger_px="2410", tpsl="sl",
                                                          cloid=C1), expires_after=E),
                      lambda ex, c: ex.bulk_modify_orders_new([{"oid": 123456789, "order": _trig(
                          "ETH", False, 0.0, 2410.0, "sl", c(C1))}])),
    "modify_by_cloid": (A.modify(C2, A.trigger_order(SUI, is_buy=False, size="4.5", trigger_px="3.95", tpsl="tp",
                                                     cloid=C2), expires_after=E),
                        lambda ex, c: ex.bulk_modify_orders_new([{"oid": c(C2), "order": _trig(
                            "SUI", False, 4.5, 3.95, "tp", c(C2))}])),
    "cancel": (A.cancel(ETH, 987654321, expires_after=E), lambda ex, c: ex.cancel("ETH", 987654321)),
    #: AN ENTRY'S STOP AND TARGET REMOVED IN ONE CANCEL (framing 66, revision 3): the SDK's `bulk_cancel`
    "cancel_two": (A.cancel(ETH, [987654321, 987654322], expires_after=E),
                   lambda ex, c: ex.bulk_cancel([{"coin": "ETH", "oid": 987654321}, {"coin": "ETH", "oid": 987654322}])),
    "cancel_by_cloid": (A.cancel_by_cloid(SUI, C3, expires_after=E), lambda ex, c: ex.cancel_by_cloid("SUI", c(C3))),
    "update_leverage": (A.update_leverage(ETH, 3, expires_after=E),
                        lambda ex, c: ex.update_leverage(3, "ETH", is_cross=False)),
    #: AN EXIT'S OUTCOME UNKNOWN, ITS NONCE MARKED USED (« Invalidate Pending Nonce », `relay._settle`)
    "noop": (A.noop(expires_after=E), lambda ex, c: ex.noop(E - 15_000)),
}

_T = '"t":{"trigger":{"isMarket":%s,"triggerPx":"%s","tpsl":"%s"}}'
_L = '"t":{"limit":{"tif":"%s"}}'
GOLDEN = {
    "position_stop": '{"type":"order","orders":[{"a":1,"b":false,"p":"2400.5","s":"0","r":true,'
                     + _T % ("true", "2400.5", "sl") + ',"c":"%s"}],"grouping":"positionTpsl"}' % C1,
    "position_stop_short": '{"type":"order","orders":[{"a":2,"b":true,"p":"3.7125","s":"0","r":true,'
                           + _T % ("true", "3.7125", "sl") + '}],"grouping":"positionTpsl"}',
    "position_stop_and_target": '{"type":"order","orders":[{"a":1,"b":false,"p":"2400","s":"0","r":true,'
                                + _T % ("true", "2400", "sl") + ',"c":"%s"},{"a":1,"b":false,"p":"2700.1","s":"0",'
                                '"r":true,' % C1 + _T % ("true", "2700.1", "tp")
                                + ',"c":"%s"}],"grouping":"positionTpsl"}' % C2,
    "position_target_at_limit": '{"type":"order","orders":[{"a":1,"b":false,"p":"2700","s":"0","r":true,'
                                + _T % ("false", "2699.9", "tp") + ',"c":"%s"}],"grouping":"positionTpsl"}' % C2,
    "limit_with_target": '{"type":"order","orders":[{"a":1,"b":true,"p":"2500.5","s":"0.0068","r":false,'
                         + _L % "Gtc" + ',"c":"%s"},{"a":1,"b":false,"p":"2600","s":"0.0068","r":true,' % C1
                         + _T % ("true", "2600", "tp") + ',"c":"%s"}],"grouping":"normalTpsl"}' % C2,
    "limit_with_target_at_limit": '{"type":"order","orders":[{"a":2,"b":true,"p":"3.75","s":"4.5","r":false,'
                                  + _L % "Gtc" + ',"c":"%s"},{"a":2,"b":false,"p":"3.9","s":"4.5","r":true,' % C1
                                  + _T % ("false", "3.89", "tp") + ',"c":"%s"}],"grouping":"normalTpsl"}' % C2,
    "fallback_stop": '{"type":"order","orders":[{"a":1,"b":false,"p":"2425.5","s":"0.0068","r":true,'
                     + _T % ("true", "2425.5", "sl") + ',"c":"%s"}],"grouping":"na"}' % C3,
    "ioc_entry": '{"type":"order","orders":[{"a":1,"b":true,"p":"2500","s":"0.0068","r":false,' + _L % "Ioc"
                 + ',"c":"%s"}],"grouping":"na"}' % C1,
    "reduce_only_close": '{"type":"order","orders":[{"a":1,"b":false,"p":"2450","s":"0.0068","r":true,'
                         + _L % "Ioc" + '}],"grouping":"na"}',
    "modify_by_oid": '{"type":"batchModify","modifies":[{"oid":123456789,"order":{"a":1,"b":false,"p":"2410",'
                     '"s":"0","r":true,' + _T % ("true", "2410", "sl") + ',"c":"%s"}}]}' % C1,
    "modify_by_cloid": '{"type":"batchModify","modifies":[{"oid":"%s","order":{"a":2,"b":false,"p":"3.95",' % C2
                       + '"s":"4.5","r":true,' + _T % ("true", "3.95", "tp") + ',"c":"%s"}}]}' % C2,
    "cancel": '{"type":"cancel","cancels":[{"a":1,"o":987654321}]}',
    "cancel_two": '{"type":"cancel","cancels":[{"a":1,"o":987654321},{"a":1,"o":987654322}]}',
    "cancel_by_cloid": '{"type":"cancelByCloid","cancels":[{"asset":2,"cloid":"%s"}]}' % C3,
    "update_leverage": '{"type":"updateLeverage","asset":1,"isCross":false,"leverage":3}',
    "noop": '{"type":"noop"}',
}


def _json(action) -> str:
    return json.dumps(action, separators=(",", ":"))


@pytest.mark.parametrize("name", sorted(CASES))
def test_each_action_is_the_sdk_action_and_carries_its_expiry(name):
    built = CASES[name][0]
    assert _json(built.action) == GOLDEN[name]
    assert built.expires_after == E


@pytest.mark.sdk_contract
@pytest.mark.parametrize("name", sorted(CASES))
def test_each_action_hashes_and_signs_byte_for_byte_as_the_real_sdk(name):
    from eth_account import Account
    from hyperliquid.exchange import Exchange
    from hyperliquid.utils.signing import action_hash, sign_l1_action
    from hyperliquid.utils.types import Cloid

    spot = {"tokens": [{"index": 0, "name": "USDC", "szDecimals": 8}],
            "universe": [{"index": 0, "name": "USDC", "tokens": [0, 0]}]}
    wallet = Account.from_key("0x" + "11" * 32)
    ex = Exchange(wallet, "https://api.hyperliquid-testnet.xyz", meta=META, spot_meta=spot)
    sent = []
    ex.post = lambda path, payload: sent.append(payload) or {"status": "ok"}
    ex.set_expires_after(E)
    built, sdk_call = CASES[name]
    sdk_call(ex, lambda raw: None if raw is None else Cloid.from_str(raw))
    (payload,) = sent
    assert _json(payload["action"]) == GOLDEN[name]
    assert payload["expiresAfter"] == built.expires_after
    nonce = payload["nonce"]
    assert action_hash(built.action, None, nonce, built.expires_after) == \
        action_hash(payload["action"], None, nonce, payload["expiresAfter"])
    assert sign_l1_action(wallet, built.action, None, nonce, built.expires_after, False) == payload["signature"]


def test_the_expiry_is_required_and_must_be_a_positive_millisecond():
    calls = [lambda **k: A.position_protections(ETH, long=True, stop_px="1", **k),
             lambda **k: A.limit_with_target(ETH, long=True, size="1", limit_px="2", target_px="3", **k),
             lambda **k: A.fallback_stop(ETH, long=True, size="1", stop_px="1", **k),
             lambda **k: A.orders([A.limit_order(ETH, is_buy=True, size="1", limit_px="1")], **k),
             lambda **k: A.modify(1, A.limit_order(ETH, is_buy=True, size="1", limit_px="1"), **k),
             lambda **k: A.cancel(ETH, 1, **k), lambda **k: A.cancel_by_cloid(ETH, C1, **k),
             lambda **k: A.update_leverage(ETH, 2, **k), lambda **k: A.noop(**k)]
    for call in calls:
        with pytest.raises(TypeError):
            call()
        for bad in (None, 0, -1, True, 1.5, "1800000030000"):
            with pytest.raises(ValueError):
                call(expires_after=bad)
        assert call(expires_after=E).expires_after == E
    assert A.expiry(1_800_000_000_000) == 1_800_000_030_000
    assert A.expiry(1_800_000_000_000, 3_000) == 1_800_000_003_000


def test_a_generator_of_protections_is_read_once_and_kept_whole():
    stop = A.trigger_order(ETH, is_buy=False, size=0, trigger_px="2400.5", tpsl="sl", cloid=C1)
    built = A.orders(iter([stop]), grouping="positionTpsl", expires_after=E)
    assert _json(built.action) == GOLDEN["position_stop"]
    with pytest.raises(ValueError):
        A.orders(iter([]), expires_after=E)


def test_every_protection_is_reduce_only_and_an_entry_is_not():
    for name, (built, _) in CASES.items():
        for wire in built.action.get("orders") or [m["order"] for m in built.action.get("modifies", [])]:
            if "trigger" in wire["t"]:
                assert wire["r"] is True, name
    entry = CASES["limit_with_target"][0].action["orders"][0]
    assert entry["r"] is False and entry["b"] is True


@pytest.mark.parametrize("call", [
    lambda: A.limit_order(ETH, is_buy=True, size=0.5, limit_px="1"),                 # a float, even exact
    lambda: A.limit_order(ETH, is_buy=True, size="0.000000001", limit_px="1"),       # a 9th decimal
    lambda: A.limit_order(ETH, is_buy=True, size="0", limit_px="1"),                 # an entry of nothing
    lambda: A.limit_order(ETH, is_buy=True, size="1", limit_px="-1"),
    lambda: A.limit_order(ETH, is_buy=1, size="1", limit_px="1"),
    lambda: A.limit_order(ETH, is_buy=True, size="1", limit_px="1", tif="Fok"),
    lambda: A.limit_order(ETH, is_buy=True, size="1", limit_px="1", cloid="0x12"),
    lambda: A.limit_order(True, is_buy=True, size="1", limit_px="1"),
    lambda: A.trigger_order(ETH, is_buy=False, size="1", trigger_px="1", tpsl="stop"),
    lambda: A.fallback_stop(ETH, long=True, size="0", stop_px="1", expires_after=E),  # the order's size, never zero
    lambda: A.position_protections(ETH, long=True, expires_after=E),                 # nothing to protect with
    lambda: A.orders([A.trigger_order(ETH, is_buy=False, size="1", trigger_px="1", tpsl="sl")],
                     grouping="positionTpsl", expires_after=E),                      # a sized position TP/SL
    lambda: A.orders([A.limit_order(ETH, is_buy=True, size="1", limit_px="1")], grouping="positionTpsl",
                     expires_after=E),
    lambda: A.orders([], expires_after=E),
    lambda: A.modify(-1, {}, expires_after=E),
    lambda: A.cancel(ETH, "1", expires_after=E),
    lambda: A.update_leverage(ETH, 0, expires_after=E),
])
def test_what_the_exchange_would_misread_is_refused_before_any_action(call):
    with pytest.raises((TypeError, ValueError)):
        call()


#: THE ORDERS' FIGURES, NO BUILDER (code organisation, step 4: docs/machine/ORG-STEP-4.md): the sizes and prices, the
#: quotes, the RR at entry, the gestures' checks, a prepared entry's state — moved from `momentum_breakout/`, read by the
#: trader and the pages as before; importing one wires nothing to the signed trading. Step 5 (docs/machine/ORG-STEP-5.md)
#: brought the plan's fiche (`record`), its reference fees, the funding before the order and a manual trade's record
#: `revision`: the capital contract's revision the code applies (framing 74, lot 4) — a constant, no trading
FIGURES = {"sizing", "quotes", "entry_rr", "moves", "prepared", "record", "fees", "funding", "manual", "revision"}
_FIGURES = {f"openinterests.orders.{m}" for m in FIGURES}


def _imports_orders(source: str, module: str) -> bool:
    """Does this module import `openinterests.orders`'s signed trading, in any form (aliased, parenthesized,
    relative)? The orders' figures alone (`FIGURES`) are not it."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            named = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = module.split(".")[:len(module.split(".")) - node.level] if node.level else []
            base = ".".join(base + ([node.module] if node.module else []))
            if base == "openinterests.orders":
                named = [f"{base}.{a.name}" for a in node.names]
            else:
                named = [base] + [f"{base}.{a.name}" for a in node.names]
        else:
            continue
        if any((n == "openinterests.orders" or n.startswith("openinterests.orders."))
               and not any(n == f or n.startswith(f + ".") for f in _FIGURES) for n in named):
            return True
    return False


def test_the_wiring_guard_sees_every_form_of_import():
    for source, module in (("import openinterests.orders.actions as a", "x"),
                           ("from openinterests import (\n    orders as builders,\n)", "x"),
                           ("from openinterests.orders import actions", "x"),
                           ("from ..orders import actions", "openinterests.ideas.trade_ideas"),
                           ("from .. import orders", "openinterests.ideas.trade_ideas"),
                           ("from . import orders", "openinterests.__init__")):
        assert _imports_orders(source, module), source
    assert not _imports_orders("from openinterests.ideas import trade_ideas", "x")
    # the orders' figures are not the signed trading; a builder beside one still is
    assert not _imports_orders("from openinterests.orders import quotes, sizing", "x")
    assert not _imports_orders("from openinterests.orders.sizing import size_at", "x")
    assert _imports_orders("from openinterests.orders import quotes, relay", "x")
    assert _imports_orders("from . import actions", "openinterests.orders.quotes")
    assert not _imports_orders("from . import orders", "openinterests.ideas.__init__")


#: WIRED THROUGH ONE DOOR (trading plan, lot L1): the decisions service's routes (`orders.relay`), and the command that
#: serves the Testnet scene on this Mac — no trader, no other service, nothing under deploy/; lot L8: the decisions
#: service's hourly journal pass (`orders.journal`, read only, its own test of imports); Testnet switch, lot P2: a
#: session's Portfolio, Journal and asset History reading the account's journal and trading state (`orders.journal`,
#: `orders.state`, read only — no builder), rendered by the decisions service; Testnet switch, the signer's page on the
#: VPS (`scripts/machine/signer_server.py`): it serves the two committed files of `orders.signer` — no builder, no key;
#: the simulated load (`scripts/load/serve.py`, mandate §11.3.4): the Mac's Testnet scene behind the bench's guard, its
#: Hyperliquid the fake on loopback — no key, nothing beyond loopback; the Mainnet environment's settings check
#: (`scripts/machine/mainnet_settings_check.py`): `signer.origin` and `relay.network` read on a settings file, to refuse
#: trading — no builder, no key, no request; the Testnet trial of « Move » and « Remove » (`scripts/machine/testnet_moves.py`):
#: the relay itself and a third hand's orders, on Testnet alone, $20 an order at most, launched by hand with `--send`;
#: Portfolio's lines (`app.account_bar`, framing 107): the relay's own choice of a stop and a Target read on an order book
#: already read (its own test below) — no builder, no request
WIRED = {"openinterests.app.web_decide", "scripts.wallet.serve_local",
         "openinterests.execution.l4.service", "openinterests.app.pages",
         "openinterests.app.portfolio_page", "scripts.machine.signer_server", "scripts.load.serve",
         "scripts.machine.mainnet_settings_check", "scripts.machine.testnet_moves", "openinterests.app.account_bar"}


def test_the_builders_are_wired_to_the_desk_s_routes_only():
    root = Path(__file__).resolve().parents[1]
    files = [(p, p.relative_to(root / "src" if top == "src" else root).with_suffix("").parts)
             for top in ("src", "scripts", "deploy") for p in (root / top).rglob("*.py")]
    found = {".".join(m) for p, m in files                   # a package keeps `__init__`: `.` is itself
             #: inside `orders/`, the signed trading's own modules are skipped; the figures never wired to it
             if (m[:2] != ("openinterests", "orders") or (len(m) == 3 and m[2] in FIGURES))
             and _imports_orders(p.read_text(encoding="utf-8"), ".".join(m))}
    assert found == WIRED


def test_portfolio_s_lines_only_read_the_relay_s_choice():
    """`app.account_bar` is wired to `orders` for a reading alone: the names it takes there, no other — never a builder, a
    request nor a signature."""
    text = (Path(__file__).resolve().parents[1] / "src/openinterests/app/account_bar.py").read_text(encoding="utf-8")
    names = {"P", "relay", "sequences"}
    nodes = list(ast.walk(ast.parse(text)))
    taken = {(a.asname or a.name) for n in nodes if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("openinterests.orders")
             for a in n.names}
    used = {ast.unparse(n) for n in nodes if isinstance(n, ast.Attribute) and ast.unparse(n).split(".")[0] in names}
    assert taken == names
    assert used == {"P.stops", "P.state", "P.ACTIVE", "relay._tp", "relay.Trading", "relay.Trading._listed",
                    "relay.order_shown", "sequences.find"}
