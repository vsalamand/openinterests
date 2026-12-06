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


#: THE TAKER'S FEE A CLOSE ESTIMATES ON EACH LEG (Hyperliquid, verified 2026-08-31: 0.045 %)
TAKER = Decimal("0.00045")


def _money(x) -> str:
    """« +$1,234.56 », « −$6.16 » — the product's money, rounded half up (`market_page.money`)."""
    from decimal import ROUND_HALF_UP
    x = D(str(x)).quantize(D("0.01"), rounding=ROUND_HALF_UP)
    return f'{"+" if x > 0 else "−" if x < 0 else ""}${abs(x):,.2f}'


def close_estimates(facts: dict, part: Decimal) -> list:
    """A CLOSE'S ESTIMATES (mandate §0quinquies.9; independent review of UX-M2, objection 5), for `part` of the position
    at the mark its panel shows (`facts`, the same read): « Est. net » its P&L less the round trip's taker fees, the
    funding not read said so; « Est. fees » those fees. No mark: none — never a guess. « Est. » says the estimate, never a
    « ≈ » before the figure (rule of 2026-11-30; mock-up 1796555864-7b22, Close)."""
    mark, entry = facts.get("mark"), facts.get("entry")
    if mark is None or entry is None:
        return [["Est. net", "—", ""]]
    qty = abs(Decimal(str(facts["qty"]))) * part
    mark, entry = Decimal(str(mark)), Decimal(str(entry))
    pnl = qty * (mark - entry) * (-1 if facts["short"] else 1)
    fees = qty * (entry + mark) * TAKER
    net = pnl - fees
    return [["Est. net", f"{_money(net)} · excl. funding", "pos" if net > 0 else "neg" if net < 0 else ""],
            ["Est. fees", f"${fees.quantize(Decimal('0.01')):,}", ""]]


def close_review(name: str, size: Decimal, short: bool, facts: dict) -> list:
    """A SIGNED CLOSE'S REVIEW (`ui.SIGNED_JS`, `review`): what it closes — the whole position, `name` its market's
    short name, Hyperliquid's limit SLIPPAGE from the mid —, then its estimates (`close_estimates`). The position's
    block and its line in the account's positions (framing 74, lot 3) draw the same review."""
    from openinterests.execution.hl_transport import SLIPPAGE
    return [["Close", f"{size.normalize():f} {name} · {'Short' if short else 'Long'} · "
             f"limit {Decimal(str(SLIPPAGE)) * 100:.0f}% from mid", ""]] + close_estimates(facts, Decimal(1))


def free_to_trade(rows) -> "D | None":
    """The free margin of the perp DEXes, the sum — None while one is not read: never a part shown as the whole. A
    unified account's, its one USDC balance's (`balances`: no perps line, its free on « Spot USDC »)."""
    perps = [r for r in rows or () if r[0].endswith(" perps")]
    if not perps:
        return next((r[2] for r in rows or () if r[0] == "Spot USDC" and r[2] is not None), None)
    if any(r[2] is None for r in perps):
        return None
    return sum((r[2] for r in perps), D(0))
