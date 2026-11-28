"""WHERE THE MONEY IS, PER PLATFORM, AND WHAT IS FREE TO TRADE (framing 61, « Où est l'argent »): Portfolio's Balances and
the top bar's Available read alike (framing 74, lot 1) — apart from Portfolio's page, so that the decisions service's
account route (`orders.relay.Trading.account_read`, `app.account_bar`) reaches no renderer."""
from __future__ import annotations

from decimal import Decimal

D = Decimal


def usd(x, *, sign: bool = False) -> str:
    """$1,234.56, its sign when asked (« +$13.22 », « −$6.16 »)."""
    q = D(str(x)).quantize(D("0.01"))
    s = f"${abs(q):,.2f}"
    return ("+" if q > 0 else "−" if q < 0 else "") + s if sign else ("−" if q < 0 else "") + s


def balances(book, spot) -> "list | None":
    """WHERE THE MONEY IS, PER PLATFORM: each perp DEX the book read (`trades.book`, its `clearinghouseState`: its value
    and its free margin as the account's mode states it), then the spot USDC (`spotClearinghouseState`) — `[(label, value, free)]`, a
    value not read None, never 0; None without a book (no account, no read)."""
    if not book:
        return None
    from openinterests.execution import margin
    out = []
    #: A UNIFIED ACCOUNT HAS ONE USDC BALANCE (beta Mainnet mandate §8; Hyperliquid's account abstraction modes: its
    #: perps dexes' states « are not meaningful »): no perps line, its free margin said on its USDC — the book's, one
    #: figure for every DEX (`margin.free_margin`)
    unified = book.get("mode") == margin.UNIFIED
    #: A MODE UNREAD OR NOT SERVED (Codex adversarial review of e3ef38d0): its perps lines « — », never its perps state
    #: read as a standard account's
    known = book.get("mode") in margin.SERVED_MODES
    for d in sorted(book.get("dexes") or {}, key=lambda d: (d != "", d != "xyz", d)):
        x = book["dexes"][d]
        read = known and x.get("positions") and x.get("value") is not None
        if not unified:
            out.append((margin.platform(f"{d}:" if d else ""), x["value"] if read else None,
                        x.get("usable") if read else None))
    usdc = None if spot is None else next((D(str(b["total"])) for b in spot.get("balances") or () if b.get("coin") == "USDC"),
                                          D(0))
    main = (book.get("dexes") or {}).get("") or {}
    out.append(("Spot USDC", usdc, main.get("usable") if unified and usdc is not None and main.get("positions") else None))
    #: THE OTHER SPOT TOKENS (independent review of lot 3: Portfolio's value counts them): their prices are not read
    #: here — « — », never a figure that would look like their value; no line when the account holds none
    held = [str(b["coin"]) for b in (spot or {}).get("balances") or ()
            if b.get("coin") != "USDC" and D(str(b.get("total") or 0)) > 0]
    if spot is not None and held:
        #: WHAT IT HOLDS, NAMED (second review of lot 3): « Other spot · HYPE, PURR », four names at most
        names = ", ".join(held[:4]) + (f" +{len(held) - 4}" if len(held) > 4 else "")
        out.append((f"Other spot · {names}", None, None))
    return out


def free_to_trade(rows) -> "D | None":
    """The free margin of the perp DEXes, the sum — None while one is not read: never a part shown as the whole. A
    unified account's, its one USDC balance's (`balances`: no perps line, its free on « Spot USDC »)."""
    perps = [r for r in rows or () if r[0].endswith(" perps")]
    if not perps:
        return next((r[2] for r in rows or () if r[0] == "Spot USDC" and r[2] is not None), None)
    if any(r[2] is None for r in perps):
        return None
    return sum((r[2] for r in perps), D(0))
