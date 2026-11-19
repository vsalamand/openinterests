"""ISOLATED MARGIN FOR EVERY NEW POSITION (Vincent, 2026-10-08, re-confirmed 2026-10-12).

Every new Testnet position opens in isolated margin, never cross: its loss is bounded by the margin
given to it, and its liquidation does not touch the rest of the account. Positions already open are
not converted. A market's existing setting is never reused: the setting is sent before every order,
then read back.

THE LEVERAGE (Vincent, 2026-10-13): the HIGHEST whole leverage, at most `MAX_LEVERAGE` (10×) and the
contract's maximum, whose estimated liquidation at the order's limit lies strictly BEYOND the stop on the
losing side — under a long's stop, above a short's: the stop always comes first. None puts it beyond, even
1×: no trade. Then the margin: `notional / L ≤ free × HEADROOM`, 2 % of the free margin kept for the entry's
fee and the price moving before the fill — else no trade; the leverage never rises to fit the margin.

THE FILLED POSITION is held to the same criterion: isolated, and the liquidation Hyperliquid reports
strictly beyond the stop. A position without it is closed.

THE ESTIMATE is Hyperliquid's published isolated liquidation formula (docs, « Liquidations »):

    liq = price − side × margin_available / size / (1 − l × side)

side 1 for a long, −1 for a short; `margin_available` the isolated margin less the maintenance
margin; `l = 1 / maintenance leverage`, the maintenance margin being half the initial margin at the
contract's max leverage: `l = 1 / (2 × max_leverage)`. THE ISOLATED MARGIN IS THE INITIAL MARGIN LESS
THE ENTRY'S FEE (Vincent's standard account, 2026-11-19: ETH 0.0101 at 1795.93, 19×, maximum 25×, its
`rawUsd` −17.192421 — Hyperliquid's `liquidationPx` 1736.959, the estimate without the fee 1736.10,
0.05 % optimistic for a long): `price × size × (1/L − SPENT)`, so that
`margin_available / size = price × (1/L − SPENT − l)`:

    a long:  liq = price × (1 − 1/L + SPENT) / (1 − l)
    a short: liq = price × (1 + 1/L − SPENT) / (1 + l)

`SPENT`, 0.1 % of the position's value, is the entry's fee at its highest — Hyperliquid's taker,
0.045 % on its own markets, 0.09 % on a builder's at fee scale 1 — and, beyond it, A SAFETY MARGIN:
0.055 % of the value on Hyperliquid's own markets (≈ 0.056 % of the price at 19× on ETH: 1737.96 for
1736.96), for what the estimate cannot know at the order — the funding paid while the position is
held, the margin taken at a price a little off the fill's (the real case: 0.00004 USD of 0.0082 left
unexplained). A long's estimate is never under Hyperliquid's, a short's never above it — WITHIN TWO
BOUNDS (Codex adversarial review of 91761438), CHECKED AT EVERY ORDER THAT SIZES OR SENDS AN ENTRY (Vincent,
2026-11-19, « ok go pour le refus »: refused, the reason on the order's button — `choose`, `bounds_refusal`):

- THE MARKET'S TAKER AT MOST 0.1 % (`FEES_ABOVE`): every Mainnet market (the highest 0.09 %, xyz at fee
  scale 1); on Testnet a few builders' dexes publish more (rawr 0.27 %, wgts 0.18 %, purr 0.135 %).
- THE POSITION UNDER ITS FIRST MARGIN TIER (`ABOVE_TIER`; docs, « Margin tiers »: the maintenance used is
  the first tier's): on Mainnet $3 000 000 at least on Hyperliquid's own; on Testnet $10 000 for BTC,
  $20 000 for ETH. Above it the maintenance is higher, the estimate optimistic. The trader's filled
  position (`position_fault`) is still closed when its liquidation is not beyond the stop.

Both read from the market's own published `meta` (`market_bounds`), as kept with the rest of it; a bound not read
refuses (`TIERS_UNREAD`, `FEES_UNREAD`): unknown is never « within ».

Pure: the trader passes what it read and its two Testnet verbs (`isolate`).
"""
from __future__ import annotations

import re
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

D = Decimal
#: The share of the free margin an entry may use — 2 % is kept for the entry's fee and the move
#: before the fill.
HEADROOM = D("0.98")
#: WHAT THE ISOLATED MARGIN LOSES BEFORE ANY MOVE, as a share of the position's value (2026-11-19): the entry's fee
#: Hyperliquid takes from it, at its highest (a builder's market's taker, 0.09 %), and a safety margin (module's text)
SPENT = D("0.001")
ISOLATED = "isolated"
#: A LEVERAGE CHOSEN WHOSE LIQUIDATION COMES BEFORE THE STOP: the block's button says it (Portfolio mandate §1.6)
LIQUIDATION_FIRST = "Liquidation before stop"
#: THE ESTIMATE'S TWO BOUNDS REFUSED AT THE ORDER, SAID BY ITS BUTTON (Vincent, 2026-11-19, « ok go pour le refus »)
ABOVE_TIER, FEES_ABOVE = "Above this market's first margin tier", "Fees above 0.1 % on this market"
TIERS_UNREAD, FEES_UNREAD = "This market's margin tiers could not be read", "This market's fees could not be read"
#: THE HIGHEST TAKER THE ESTIMATE COVERS: `SPENT` itself — the entry's fee within it, never above
MAX_TAKER = SPENT
#: HYPERLIQUID'S TAKER AT ITS BASE TIER (docs, « Fees »), the highest of its tiers: no discount assumed
BASE_TAKER = D("0.00045")
#: A MARGIN TABLE UNDER THIS ID IS ONE TIER, ITS MAXIMUM LEVERAGE THE ID (docs, « Margin tiers »: « For IDs less
#: than 50, there is a single tier with max leverage equal to the ID »): no second tier, no bound
SINGLE_TIER_IDS = 50
NO_TIER = D("Infinity")


def beyond(stop, liq, *, short: bool = False) -> bool:
    """The liquidation strictly beyond the stop on the losing side: under a long's, above a short's."""
    stop, liq = D(str(stop)), D(str(liq))
    return liq > stop if short else liq < stop


def leverage(limit, stop, max_leverage, *, short: bool = False) -> "int | None":
    """The highest whole leverage, at most the contract's `max_leverage` — Hyperliquid's, for each asset, never one of
    ours (Vincent, 2026-11-10: « le plus haut, ça vient de la plateforme ») —, whose estimated liquidation at `limit`
    lies beyond `stop`; None when even 1× does not (or the maximum is unread)."""
    top = int(max_leverage or 0)
    for lev in range(top, 0, -1):
        if beyond(stop, liquidation(limit, lev, top, short=short), short=short):
            return lev
    return None


def _listing(meta, coin) -> "dict | None":
    try:
        got = [a for a in meta["universe"] if isinstance(a, dict) and a.get("name") == coin]
    except (TypeError, KeyError):
        return None
    return got[0] if len(got) == 1 else None


def _first_tier(listing: dict, tables) -> "Decimal | None":
    """Where the market's first margin tier ends: the second tier's `lowerBound` in its table (`marginTableId` among
    `meta`'s `marginTables`), `NO_TIER` for a single tier, None when not read — a table not found, a first tier not
    from zero, or one whose maximum leverage is under the market's (the maintenance the estimate takes is the market's
    maximum's)."""
    ident, top = listing.get("marginTableId"), listing.get("maxLeverage")
    if type(ident) is not int or ident < 0 or type(top) is not int or top < 1:
        return None
    if ident < SINGLE_TIER_IDS:
        return NO_TIER
    try:
        found = [t[1] for t in tables if t[0] == ident]
        if len(found) != 1:
            return None
        tiers = sorted(((D(str(x["lowerBound"])), int(x["maxLeverage"])) for x in found[0]["marginTiers"]),
                       key=lambda x: x[0])
    except (TypeError, KeyError, IndexError, ValueError, ArithmeticError):
        return None
    if not tiers or tiers[0][0] != 0 or tiers[0][1] < top or any(not b.is_finite() for b, _ in tiers):
        return None
    return tiers[1][0] if len(tiers) > 1 else NO_TIER


def _taker(listing: dict, coin: str) -> "Decimal | None":
    """THE MARKET'S TAKER AT ITS HIGHEST (docs, « Fees », `feeRates`): Hyperliquid's own `BASE_TAKER`; a builder's
    (HIP-3) scaled by its published `deployerFeeScale` — × (scale + 1) under 1, × 2 × scale from 1 —, growth mode's ×0.1
    NOT counted (its deployer may end it), nor any discount. None when a builder's scale is not read."""
    if ":" not in coin:
        return BASE_TAKER
    try:
        scale = D(str(listing["deployerFeeScale"]))
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return None
    if not scale.is_finite() or scale < 0:
        return None
    return BASE_TAKER * (scale + 1 if scale < 1 else 2 * scale)


def market_bounds(meta, coin) -> dict:
    """THE MARKET'S TWO BOUNDS, FROM ITS DEX'S OWN `meta` (`universe` and `marginTables`, as kept with the rest of it):
    `{"tier": where its first margin tier ends (`NO_TIER` for one tier), "taker": its taker at its highest}`, each None
    when not read — a market not listed once, a field missing or not understood."""
    listing = _listing(meta, coin)
    if listing is None:
        return {"tier": None, "taker": None}
    tables = meta.get("marginTables") if isinstance(meta, dict) else None
    return {"tier": _first_tier(listing, tables if isinstance(tables, list) else []), "taker": _taker(listing, coin)}


def bounds_refusal(*, qty, limit, stop, bounds) -> str:
    """WHY THE ESTIMATE'S BOUNDS REFUSE AN ENTRY OF `qty` AT `limit` WITH ITS `stop` ON A MARKET OF `bounds`
    (`market_bounds`), "" within them. The taker first (`FEES_ABOVE`); then the position's value at its entry or at
    its stop, the higher — a short's grows toward its stop —, strictly under the first tier's end (`ABOVE_TIER`). A
    bound not read refuses."""
    taker = (bounds or {}).get("taker")
    if taker is None:
        return FEES_UNREAD
    if D(str(taker)) > MAX_TAKER:
        return f"{FEES_ABOVE}: its taker is {(D(str(taker)) * 100).normalize():f} %"
    tier = (bounds or {}).get("tier")
    if tier is None:
        return TIERS_UNREAD
    value = abs(D(str(qty))) * max(D(str(limit)), D(str(stop)))
    if value >= D(str(tier)):
        return f"{ABOVE_TIER}: the position's ${value:,.2f} reaches its ${D(str(tier)):,.0f}"
    return ""


def choose(*, notional, limit, stop, short: bool, free, max_leverage, at_most=None,
           bounds=None) -> "tuple[int | None, str]":
    """`(leverage, "")` by the rule — the leverage, then the margin it needs — or `(None, why)`. `at_most`: THE
    LEVERAGE CHOSEN FOR THE TRADE (Vincent, 2026-11-10: « on doit pouvoir changer le leverage »), up to the contract's
    maximum; one whose liquidation is not beyond the stop is refused (`LIQUIDATION_FIRST`), never lowered in silence.
    `bounds`: THE MARKET'S (`market_bounds`), the estimate's two bounds checked first (`bounds_refusal`) — not given,
    not read: refused."""
    notional, free = D(str(notional)), D(str(free))
    if int(max_leverage or 0) < 1:
        return None, "the contract's maximum leverage is unread"
    why = bounds_refusal(qty=notional / D(str(limit)), limit=limit, stop=stop, bounds=bounds)
    if why:
        return None, why
    lev = leverage(limit, stop, max_leverage, short=short)
    if at_most:
        chosen = max(1, min(int(at_most), int(max_leverage)))
        if lev is None or chosen > lev:
            return None, f"{LIQUIDATION_FIRST}: at {chosen}× isolated the liquidation is not beyond the stop {_px(stop)}"
        lev = chosen
    if lev is None:
        at_1x = liquidation(limit, 1, int(max_leverage), short=short)
        return None, (f"no leverage puts the liquidation beyond the stop {_px(stop)}: at 1× isolated it is "
                      f"{_px(at_1x)}, at or {'under' if short else 'above'} it")
    if notional <= 0 or free <= 0 or notional / lev > free * HEADROOM:
        #: THE FREE MARGIN NEVER ROUNDED UP (grouped validation, 2026-10-15): the figures read from this sentence
        #: (`figures`) refuse as the rule refused. « AVAILABLE » ITS ONE NAME (Vincent, 2026-11-19, « ok go »)
        return None, (f"the ${free.quantize(D('0.01'), rounding=ROUND_FLOOR):f} available to trade does not cover the "
                      f"${notional:.2f} position even at {lev}× isolated, 2% kept")
    return lev, ""


#: the sentence, and the one of before 2026-11-19 a record may keep (« the free margin $X does not cover … »)
_SHORT = re.compile(r"the (?:free margin \$([\d.]+)|\$([\d.]+) available to trade) does not cover the \$([\d.]+) "
                    r"position even at (\d+)× isolated")


def figures(why) -> "tuple | None":
    """(free margin, margin needed, leverage) of `choose`'s margin refusal, or None for any other reason. THE MARGIN
    NEEDED IS WHAT THE FREE MARGIN MUST BE for the rule to take the order (grouped validation, 2026-10-15: PAXG #7
    read « free margin $50.24, $49.67 needed » — refused, the rule keeping 2 %): the position's value over the
    leverage and over `HEADROOM`, rounded up — the very comparison `choose` makes, never a smaller figure (the
    sentence's value, to the cent, may hide up to half a cent)."""
    m = _SHORT.search(why or "")
    if m is None:
        return None
    free, notional, lev = D(m.group(1) or m.group(2)), D(m.group(3)), int(m.group(4))
    return free, ((notional + D("0.005")) / lev / HEADROOM).quantize(D("0.01"), rounding=ROUND_CEILING), lev


#: THE PLATFORM A MARGIN IS ON (framing 61, « Où est l'argent »), as Portfolio's Balances name it: a perp DEX by its
#: name — Hyperliquid's main one, the builder's xyz, any other its own
PLATFORMS = {"": "Hyperliquid perps", "xyz": "XYZ perps"}


def platform(coin: "str | None") -> str:
    """« Hyperliquid perps » for a main market, « XYZ perps » for « xyz:HOOD », « ABC perps » for another DEX's."""
    dex = dex_of(coin or "") or ""
    return PLATFORMS.get(dex) or f"{dex.upper()} perps"


def short_line(why) -> "str | None":
    """THE MARGIN REFUSAL IN ONE SHORT LINE (Vincent, 2026-10-13, the trade page beside Approve), from `choose`'s
    own sentence and figures: « Available to trade $5.37 · $19.24 needed at 3× » — Risk's and Portfolio's name for the
    amount (Vincent, 2026-11-19, « ok go »: « available » everywhere); the margin needed is `figures`', the 2 % kept
    included; None for any other reason. Wording only: the rule unchanged."""
    got = figures(why)
    return None if got is None else f"Available to trade ${got[0]:,.2f} · ${got[1]:,.2f} needed at {got[2]}×"


def status_words(why) -> "str | None":
    """The same refusal in the decision header's words (v6, Vincent 2026-10-13): « available to trade $5.37, $39.64
    needed » (`figures`' margin needed); None for any other reason."""
    got = figures(why)
    return None if got is None else f"available to trade ${got[0]:,.2f}, ${got[1]:,.2f} needed"


def liquidation(entry, lev: int, max_leverage: int, *, short: bool = False) -> Decimal:
    """The estimated liquidation price of an isolated position opened at `entry`, its margin less `SPENT`."""
    l = D(1) / (2 * D(int(max_leverage)))
    entry, inv = D(str(entry)), D(1) / D(int(lev))
    if short:
        return entry * (1 + inv - SPENT) / (1 + l)
    return max(D(0), entry * (1 - inv + SPENT) / (1 - l))


def not_beyond(stop, liq, *, short: bool = False) -> "str | None":
    """Why the liquidation is not beyond the stop, or None when it is."""
    if beyond(stop, liq, short=short):
        return None
    return f"the liquidation {_px(liq)} is at or {'under' if short else 'above'} the stop {_px(stop)}"


def isolate(*, coin: str, notional, limit, stop, short: bool, free, max_leverage,
            set_leverage, read_leverage, confirmed=None, at_most=None, bounds=None) -> "tuple[dict | None, str]":
    """BEFORE THE ORDER: the leverage by the rule (`choose`: the highest whose estimated liquidation at the
    order's limit lies beyond the stop, then the margin it needs), then the setting sent
    (`set_leverage(coin, lev)`, isolated) and READ BACK (`read_leverage(coin) -> (mode, value)`).
    `(facts, "")` when the order may leave, else `(None, why)` — nothing is set when the rules refuse, no
    order without the read-back. `confirmed`: the leverage the confirmed quote showed — another one now is
    refused, never set (shown = sent, 2026-10-13). `at_most`: the leverage chosen for the trade (`choose`); `bounds`:
    the market's (`market_bounds`), nothing set beyond them."""
    notional, free = D(str(notional)), D(str(free))
    lev, why = choose(notional=notional, limit=limit, stop=stop, short=short, free=free,
                      max_leverage=max_leverage, at_most=at_most, bounds=bounds)
    if lev is None:
        return None, why
    if confirmed is not None and lev != int(confirmed):
        return None, f"the leverage is now {lev}× isolated, not {int(confirmed)}×"
    liq = liquidation(limit, lev, max_leverage, short=short)
    try:
        res = set_leverage(coin, lev) or {}
    except Exception as exc:                            # noqa: BLE001 — the read back decides
        res = {"why": type(exc).__name__}
    try:
        kind, value = read_leverage(coin)
        value = int(value)
    except Exception as exc:                            # noqa: BLE001
        return None, (f"isolated margin at {lev}× not confirmed: the setting could not be read "
                      f"back ({type(exc).__name__})")
    if (kind, value) != (ISOLATED, lev):
        said = f"; {res['why']}" if res.get("why") else ""
        return None, f"isolated margin at {lev}× not confirmed by Testnet: it reads {kind} {value}×{said}"
    return {"mode": ISOLATED, "leverage": lev, "liquidation": liq, "free": free,
            "notional": notional}, ""


def dex_of(coin: str) -> "str | None":
    """The builder's DEX a market trades on — « xyz » for « xyz:HOOD » —, None for Hyperliquid's main one."""
    return coin.split(":")[0] if ":" in coin else None


def state_query(user: str, coin: str) -> dict:
    """THE ACCOUNT ON THE ORDER'S DEX (swing trader experience mandate, lot 1a): `clearinghouseState` names the DEX a
    builder's market trades on — its free margin and positions are that DEX's, never the main one's."""
    dex = dex_of(coin)
    return {"type": "clearinghouseState", "user": user, **({"dex": dex} if dex else {})}


def orders_query(user: str, coin: str) -> dict:
    """ITS ORDERS ON THE ORDER'S DEX (lot H3): `frontendOpenOrders` lists one dex's — a builder's market's are there only."""
    dex = dex_of(coin)
    return {"type": "frontendOpenOrders", "user": user, **({"dex": dex} if dex else {})}


#: THE ACCOUNT MODES SERVED, AS `userAbstraction` NAMES THEM (beta Mainnet mandate §8; the switch preflight's
#: `check_mode`, PR #1426): unified, and standard — chosen (« disabled ») or never chosen (« default », which behaves as
#: standard). Portfolio margin, the discontinued « DEX abstraction » and any other answer are refused: unknown is never
#: accepted, never read as standard.
UNIFIED = "unifiedAccount"
SERVED_MODES = {UNIFIED: "unified", "disabled": "standard", "default": "standard"}


def mode_query(user: str) -> dict:
    return {"type": "userAbstraction", "user": user}


def served_mode(mode) -> str:
    """The mode as read, when it is served; else raises (`ValueError`), naming it."""
    if not isinstance(mode, str) or mode not in SERVED_MODES:
        raise ValueError(f"account mode {mode!r} is not served")
    return mode


def free_margin(mode, spot, perps) -> Decimal:
    """THE ACCOUNT'S FREE MARGIN, AS ITS MODE STATES IT (beta Mainnet mandate §8, its « Marge libre » row) — the one
    reader of every account but the trader's. Unified: one USDC balance backs every perps dex and spot, and Hyperliquid
    states it in the spot clearinghouse state only (« Individual perp dex user states are not meaningful », account
    abstraction modes) — its USDC available after maintenance (`spot`, `spotClearinghouseState`). Standard: the perps
    dex's own `withdrawable` (`perps`, its `clearinghouseState`). Any other mode, or a field missing, raises — never a
    zero for what is not read."""
    if served_mode(mode) == UNIFIED:
        return D(str(dict((int(t), v) for t, v in spot["tokenToAvailableAfterMaintenance"]).get(0, "0")))
    return D(str(perps["withdrawable"]))


def position_fault(position: dict, *, stop, short: bool = False) -> "str | None":
    """AFTER THE FILL, on a position as `clearinghouseState` states it: why it must be closed (cross
    margin, or the liquidation Hyperliquid reports at or inside the stop), or None when it holds.
    Raises (KeyError, ValueError…) when it cannot be judged — read again, never assumed safe: a
    long without a liquidation price has none above zero; a short always has one."""
    kind = position["leverage"]["type"]
    if kind != ISOLATED:
        return f"the position is in {kind} margin, not isolated"
    liq = position.get("liquidationPx")
    if liq is None:
        if short:
            raise ValueError("a short's liquidation price is not reported")
        #: only a long at 1× has no liquidation above zero (review of #894): above it, read again
        if int(position["leverage"].get("value") or 0) > 1:
            raise ValueError(f"a long at {position['leverage']['value']}× has a liquidation price; it is not reported")
        return None
    return not_beyond(stop, liq, short=short)


def _px(x) -> str:
    """A price at six significant digits, as the exchange shows one."""
    return f"{D(f'{D(str(x)):.6g}').normalize():f}"

