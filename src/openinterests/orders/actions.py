"""THE PRODUCT'S HYPERLIQUID ACTIONS, BUILT EXACTLY — beta Mainnet mandate rev. 3, §6.3 (an entry's protections),
§5 (every signed request expires), §10.1 (« the exact action »), code home §10.3.

Pure functions: each returns the action a signer hashes (msgpack, then the nonce and the `expiresAfter`, under the
« phantom agent ») and its `expiresAfter`, which is REQUIRED — no builder makes an action without its expiry. The
shapes are the official SDK's (`hyperliquid-python-sdk` 0.24.0, `utils/signing.py`: `order_request_to_order_wire`,
`order_type_to_wire`, `float_to_wire`; `exchange.py`: `bulk_orders`, `bulk_modify_orders_new`, `bulk_cancel`,
`bulk_cancel_by_cloid`, `update_leverage`), key order included, since msgpack keeps it; the tests hold the hash of
every action byte for byte against that SDK. The conventions are the trader's (`execution/hl_transport.py`,
`l4/approved_order.py`): a stop is a reduce-only trigger at market whose limit is its trigger; the window of a signed
request is `SIGNED_REQUEST_WINDOW_MS`.

Every protection (stop, take-profit, the §6.3 fallback) is reduce-only by construction: no argument can make it open.
Numbers are `Decimal`, `int` or decimal strings, never floats: a price is sent as written, or refused.

WIRED THROUGH ONE DOOR (trading plan, lot L1): the decisions service's routes, `orders.relay`, which prepares each action
for the browser's signer; `tests/test_orders_actions.py` fails if any other module of the product imports this package.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import NamedTuple

from openinterests.execution.l4.approved_order import SIGNED_REQUEST_WINDOW_MS

GROUPINGS = ("na", "normalTpsl", "positionTpsl")
TIFS = ("Gtc", "Ioc", "Alo")
_CLOID = re.compile(r"0x[0-9a-fA-F]{32}")
_EIGHT = Decimal("1e-8")                      # the SDK's `float_to_wire` refuses what 8 decimals do not hold


class Prepared(NamedTuple):
    """An action and the instant (ms) after which Hyperliquid must refuse it."""
    action: dict
    expires_after: int


def expiry(now_ms: int, window_ms: int = SIGNED_REQUEST_WINDOW_MS) -> int:
    """The `expiresAfter` of a request signed at `now_ms`: the trader's window unless one is named."""
    return _expires(int(now_ms) + int(window_ms))


def _expires(ms) -> int:
    if isinstance(ms, bool) or not isinstance(ms, int) or ms <= 0:
        raise ValueError(f"expiresAfter {ms!r}: a positive integer of milliseconds is required")
    return ms


def _wire(x, *, zero=False) -> str:
    """The SDK's `float_to_wire`, on an exact number: normalized, at most 8 decimals, positive (zero only if said)."""
    if isinstance(x, bool) or not isinstance(x, (int, str, Decimal)):
        raise TypeError(f"{x!r}: a Decimal, an int or a decimal string, never a float")
    try:
        d = Decimal(x)
    except InvalidOperation:
        raise ValueError(f"{x!r} is not a number") from None
    if not d.is_finite() or d < 0 or (d == 0 and not zero) or d != d.quantize(_EIGHT):
        raise ValueError(f"{x!r}: out of the wire (positive, at most 8 decimals)")
    return "0" if d == 0 else f"{d.normalize():f}"


def _asset(asset) -> int:
    if isinstance(asset, bool) or not isinstance(asset, int) or asset < 0:
        raise ValueError(f"asset {asset!r}: the exchange's index of the market")
    return asset


def _side(b) -> bool:
    if not isinstance(b, bool):
        raise TypeError(f"{b!r}: a side is a bool")
    return b


def _cloid(c) -> str:
    if not isinstance(c, str) or not _CLOID.fullmatch(c):
        raise ValueError(f"cloid {c!r}: 0x and 32 hex digits")
    return c


def _order(asset, is_buy, px, sz, reduce_only, kind, cloid) -> dict:
    wire = {"a": _asset(asset), "b": _side(is_buy), "p": px, "s": sz, "r": reduce_only, "t": kind}
    if cloid is not None:
        wire["c"] = _cloid(cloid)
    return wire


def limit_order(asset, *, is_buy, size, limit_px, tif="Gtc", reduce_only=False, cloid=None) -> dict:
    """One limit order's wire. An entry is not reduce-only; a closing limit says so."""
    if tif not in TIFS:
        raise ValueError(f"tif {tif!r}")
    return _order(asset, is_buy, _wire(limit_px), _wire(size), _side(reduce_only), {"limit": {"tif": tif}}, cloid)


def trigger_order(asset, *, is_buy, size, trigger_px, tpsl, limit_px=None, cloid=None) -> dict:
    """One trigger's wire, ALWAYS reduce-only. `limit_px` None: at market, its limit is its trigger (the trader's
    stop); given: at that limit price (a Target at limit). `size` 0: the position's TP/SL (« the whole position »)."""
    if tpsl not in ("sl", "tp"):
        raise ValueError(f"tpsl {tpsl!r}")
    kind = {"trigger": {"isMarket": limit_px is None, "triggerPx": _wire(trigger_px), "tpsl": tpsl}}
    return _order(asset, is_buy, _wire(trigger_px if limit_px is None else limit_px), _wire(size, zero=True), True,
                  kind, cloid)


def orders(wires, *, grouping="na", expires_after) -> Prepared:
    """An `order` action: the wires in their order, one grouping."""
    wires = list(wires)                                       # read once: a generator checked is a generator spent
    if grouping not in GROUPINGS or not wires:
        raise ValueError(f"grouping {grouping!r} with {len(wires)} orders")
    if grouping == "positionTpsl" and any("trigger" not in w["t"] or w["s"] != "0" for w in wires):
        raise ValueError("a position's TP/SL is triggers of size 0 only")
    return Prepared({"type": "order", "orders": wires, "grouping": grouping}, _expires(expires_after))


def position_protections(asset, *, long, expires_after, stop_px=None, target_px=None, target_limit_px=None,
                         stop_cloid=None, target_cloid=None) -> Prepared:
    """The POSITION's stop, take-profit, or both (`positionTpsl`, size 0): they protect whatever the position becomes.
    The stop alone is step 1 of the mandate's limit (§6.3); the pair, the immediate entry's protections."""
    closing = not _side(long)
    wires = []
    if stop_px is not None:
        wires.append(trigger_order(asset, is_buy=closing, size=0, trigger_px=stop_px, tpsl="sl", cloid=stop_cloid))
    if target_px is not None:
        wires.append(trigger_order(asset, is_buy=closing, size=0, trigger_px=target_px, tpsl="tp",
                                   limit_px=target_limit_px, cloid=target_cloid))
    return orders(wires, grouping="positionTpsl", expires_after=expires_after)


def limit_with_target(asset, *, long, size, limit_px, target_px, expires_after, target_limit_px=None, tif="Gtc",
                      cloid=None, target_cloid=None) -> Prepared:
    """The entry limit and its ONLY attached take-profit (`normalTpsl`), of the order's size, on the closing side."""
    return orders([limit_order(asset, is_buy=_side(long), size=size, limit_px=limit_px, tif=tif, cloid=cloid),
                   trigger_order(asset, is_buy=not long, size=size, trigger_px=target_px, tpsl="tp",
                                 limit_px=target_limit_px, cloid=target_cloid)],
                  grouping="normalTpsl", expires_after=expires_after)


def fallback_stop(asset, *, long, size, stop_px, expires_after, cloid=None) -> Prepared:
    """The §6.3 fallback: an ordinary reduce-only stop of the ORDER's size, alone (`na`)."""
    _wire(size)                                               # a size of its own: zero is the position's, not this
    return orders([trigger_order(asset, is_buy=not _side(long), size=size, trigger_px=stop_px, tpsl="sl",
                                 cloid=cloid)], expires_after=expires_after)


def modify(oid, order, *, expires_after) -> Prepared:
    """`batchModify` of one order, named by its oid or its cloid, sent whole as it must become (« Move stop »,
    « Move target »)."""
    if isinstance(oid, str):
        _cloid(oid)
    elif isinstance(oid, bool) or not isinstance(oid, int) or oid < 0:
        raise ValueError(f"oid {oid!r}")
    return Prepared({"type": "batchModify", "modifies": [{"oid": oid, "order": dict(order)}]}, _expires(expires_after))


def cancel(asset, oid, *, expires_after) -> Prepared:
    """`cancel` of one order by its oid — or of SEVERAL ON ONE MARKET in one action (`oid` a list: an entry's stop and
    Target removed together, the normal entry's speed, Vincent 2026-11-23), each with its own outcome."""
    oids = list(oid) if isinstance(oid, (list, tuple)) else [oid]
    if not oids or any(isinstance(o, bool) or not isinstance(o, int) or o < 0 for o in oids) or len(set(oids)) < len(oids):
        raise ValueError(f"oid {oid!r}")
    return Prepared({"type": "cancel", "cancels": [{"a": _asset(asset), "o": o} for o in oids]}, _expires(expires_after))


def cancel_by_cloid(asset, cloid, *, expires_after) -> Prepared:
    return Prepared({"type": "cancelByCloid", "cancels": [{"asset": _asset(asset), "cloid": _cloid(cloid)}]},
                    _expires(expires_after))


def noop(*, expires_after) -> Prepared:
    """Hyperliquid's « Invalidate Pending Nonce » (exchange endpoint): signed with a nonce, it marks that nonce used — an
    action signed by the same key with it can never apply after it (`orders.relay._settle`)."""
    return Prepared({"type": "noop"}, _expires(expires_after))


def update_leverage(asset, leverage, *, expires_after, cross=False) -> Prepared:
    """The next opening's leverage; isolated unless said (Vincent, 2026-10-08: every new position is isolated)."""
    if isinstance(leverage, bool) or not isinstance(leverage, int) or leverage < 1:
        raise ValueError(f"leverage {leverage!r}")
    return Prepared({"type": "updateLeverage", "asset": _asset(asset), "isCross": _side(cross), "leverage": leverage},
                    _expires(expires_after))
