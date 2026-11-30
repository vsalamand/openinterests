#!/usr/bin/env python3
"""THE VERSIONED LIST OF BINANCE USDⓈ-M EQUIVALENTS (mandate §7): each Hyperliquid contract mapped to the Binance
USDⓈ-M perpetual of the same instrument. Written once, read by the code; never a live search. Two sections:

- `symbols`, THE STRATEGIES' LIST (v1 of 2026-10-07, unchanged by this script's `markets` mode): the first market's
  contracts, `<COIN>USDT` (or `1000<COIN>USDT` for Hyperliquid's k-prefixed thousands), a USDT perpetual, marks within
  2 % — what the Builder's divergence criterion reads (`binance.symbol`);
- `markets`, MARKETS' SECTION (framing 83, `openinterests-reviews/83-couverture-flux/ETAT.md` §6 step 1; Vincent's GO of
  2026-11-30 and his O73): the contracts of the HIP-3 dexes, crypto and TradFi alike, read by Markets' hourly facts pass
  alone (`binance.facts_symbol`) — the strategies never read it.

A MARKETS' MAPPING RESTS ON WHAT BOTH VENUES PUBLISH ABOUT THE INSTRUMENT (O73), the price only a control:
- the kind: Hyperliquid's category (`perpConciseAnnotations`) against Binance's `contractType` and `underlyingType`
  (`exchangeInfo`) — crypto a `PERPETUAL` on a `COIN`, stocks and pre-IPO a `TRADIFI_PERPETUAL` on an `…EQUITY`,
  commodities a `TRADIFI_PERPETUAL` on a `COMMODITY`; indices, FX and rates have none;
- the instrument: for TradFi, Hyperliquid's own description (`perpAnnotation`) names it — one unit (« references 1 share
  of … », « 1 troy ounce »), and its listing (« (Nasdaq: NVDA) », « (KRX: 000660) ») —, and Binance's index constituents
  (`/fapi/v1/constituents`) must name that listing's code, or read this very Hyperliquid market; a description without
  a listing is matched on Hyperliquid's market name as the ticker, only for one share; for crypto, Binance's base asset
  is the coin (1000 of it for a k-prefixed thousand);
- the price: Binance's mark within 2 % of Hyperliquid's, read at generation.
Anything else — a category Binance has no kind for, more than one unit, no listing named on Binance's side, a price
apart — is left out and listed with its reason (`excluded`), each mapping kept with its proofs (`proofs`).

    python3 scripts/strategies/binance_usdm_map.py markets <version>
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from decimal import Decimal
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "src" / "openinterests" / "market" / "binance_usdm.json"
GAP = Decimal("0.02")
HL = "https://api.hyperliquid.xyz/info"
FAPI = "https://fapi.binance.com/fapi/v1"
#: HYPERLIQUID'S NAME → BINANCE'S BASE ASSET, where they differ (ETAT.md §5): each still proved by the instrument
ALIAS = {"GOLD": "XAU", "SILVER": "XAG", "BRENTOIL": "BZ", "SKHX": "SKHYNIX", "SMSN": "SAMSUNG"}
#: HYPERLIQUID'S CATEGORY → (Binance's contract type, its underlying type's test)
KIND = {"crypto": ("PERPETUAL", lambda u: u == "COIN"),
        "stocks": ("TRADIFI_PERPETUAL", lambda u: str(u).endswith("EQUITY")),
        "preipo": ("TRADIFI_PERPETUAL", lambda u: str(u).endswith("EQUITY")),
        "commodities": ("TRADIFI_PERPETUAL", lambda u: u == "COMMODITY")}
LISTING = re.compile(r"\(([^():]+):\s*([A-Za-z0-9.]+)\)")
ONE_UNIT = re.compile(r"\b(?:references (?:the [\w .$/-]*?price of )?(?:1|one)|tracks the value of one share)\b", re.I)
ONE_SHARE = re.compile(r"\b(?:references (?:1|one) share|tracks the value of one share)\b", re.I)
#: HYPERLIQUID'S CATEGORY WORDS AS ITS DEXES WRITE THEM (« stock » on para:)
CATEGORY = {"stock": "stocks"}


def _get(url, body=None):
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None,
                                 {"Content-Type": "application/json", "User-Agent": "openinterests"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def bases(coin: str, display: "str | None") -> list:
    """`[(Binance base asset, scale)]` tried for a contract: its name without the dex, the k of Hyperliquid's thousands
    (1000 of it), the alias, Hyperliquid's display name."""
    b = coin.split(":")[-1]
    out = [(b[1:], 1000)] if b[:1] == "k" and b[1:2].isupper() else []
    out += [(b, 1)] + ([(ALIAS[b], 1)] if b in ALIAS else []) + ([(display, 1)] if display else [])
    return list(dict.fromkeys(out))


def _tokens(symbol: str) -> list:
    return [t for t in re.split(r"[^A-Za-z0-9]+", symbol.split("//")[0]) if t]


def _names_code(constituents: list, code: str) -> list:
    """The index constituents (`exchange:symbol`) whose symbol names the listing's code: an alphabetic ticker as a whole
    token (« dxfeed:NVDA:USLF24 »), a numeric code with its leading zeros and currency around it
    (« kaiko:KK_RFR_A000660KRW_USD », « pyth_pro:0100HK »)."""
    if code.isdigit():
        want = re.compile(rf"[A-Z]?0*{int(code)}[A-Z]*")
        hit = lambda t: bool(want.fullmatch(t))                                           # noqa: E731
    else:
        hit = lambda t: t.upper() == code.upper()                                         # noqa: E731
    #: NEVER BINANCE ITSELF, NOR ANOTHER HYPERLIQUID MARKET (« hyperliquid:xyz:UNITREE » names xyz's, not para's)
    return [f'{c["exchange"]}:{c["symbol"].split("//")[0]}' for c in constituents
            if c.get("exchange") not in ("binance_future", "hyperliquid") and any(hit(t) for t in _tokens(c["symbol"]))]


def identify(coin: str, *, category, display, description, info: dict, constituents, hl_mark, bn_mark,
             scale: int = 1) -> tuple:
    """`(proofs, None)` when Binance's contract `info` is the same instrument as Hyperliquid's `coin`, else
    `(None, reason)` (O73: the instrument first, the price a control)."""
    category = CATEGORY.get(category, category)
    kind = KIND.get(category)
    if kind is None:
        return None, f"no Binance contract kind for Hyperliquid's category {category!r}"
    if info.get("status") != "TRADING" or info.get("quoteAsset") != "USDT":
        return None, f"{info.get('symbol')} not a trading USDT contract"
    if info.get("contractType") != kind[0] or not kind[1](info.get("underlyingType")):
        return None, (f"{info['symbol']} is a {info.get('contractType')} on {info.get('underlyingType')}, "
                      f"Hyperliquid's {category} needs a {kind[0]}")
    proofs = {"binance": {k: info.get(k) for k in ("symbol", "contractType", "underlyingType", "baseAsset")},
              "hyperliquid": {"category": category, **({"displayName": display} if display else {})}}
    if category != "crypto":
        if scale != 1:
            return None, "a thousand-unit contract against a TradFi instrument"
        text = description or ""
        listing = LISTING.search(text)
        direct = [f'{c["exchange"]}:{c["symbol"].split("//")[0]}' for c in constituents or ()
                  if c.get("exchange") == "hyperliquid" and c["symbol"].split("//")[0] == coin]
        if not text:
            return None, "Hyperliquid publishes no description of the instrument"
        if not ONE_UNIT.search(text):
            return None, "Hyperliquid's description does not reference one unit of the instrument"
        if direct:
            proofs["identity"] = f"Binance's index reads {coin} itself ({', '.join(direct)})"
        elif listing:
            named = _names_code(constituents or (), listing.group(2))
            if not named:
                return None, f"Binance's index names no constituent of the listing {listing.group(0)}"
            proofs["hyperliquid"]["listing"] = f"{listing.group(1)}: {listing.group(2)}"
            proofs["identity"] = f"listing code {listing.group(2)} in Binance's index: {', '.join(named[:3])}"
        else:
            ticker = coin.split(":")[-1]
            named = _names_code(constituents or (), ticker)
            if not named or not ONE_SHARE.search(text):
                return None, "no listing named, and the market's name is not one share Binance's index names"
            proofs["identity"] = f"ticker {ticker} (Hyperliquid's market name, one share) in Binance's index: " \
                                 f"{', '.join(named[:3])}"
    else:
        base = info.get("baseAsset", "")
        want = coin.split(":")[-1]
        want = want[1:] if scale == 1000 else want
        if base not in (want, f"1000{want}"):
            return None, f"Binance's base asset {base} is not {want}"
        proofs["identity"] = f"base asset {base}"
    if not hl_mark or not bn_mark:
        return None, "a mark not read"
    gap = abs(Decimal(str(bn_mark)) * (1 if scale == 1 or info["symbol"].startswith("1000") else scale)
              / Decimal(str(hl_mark)) - 1)
    if gap > GAP:
        return None, f"marks {gap * 100:.2f} % apart (control: 2 %)"
    proofs["gap_pct"] = f"{gap * 100:.2f}"
    return proofs, None


def constituents(symbol: str) -> list:
    """Binance's index constituents of a contract; [] when it serves none (HTTP 400 for a symbol off its index)."""
    import urllib.error
    try:
        return _get(f"{FAPI}/constituents?symbol={symbol}").get("constituents") or []
    except urllib.error.HTTPError as exc:
        if exc.code == 400:
            return []
        raise


def markets(version: int):
    """MARKETS' SECTION, written into the list beside the strategies' `symbols`, which it never changes."""
    doc = json.loads(OUT.read_text())
    infos = {s["symbol"]: s for s in _get(f"{FAPI}/exchangeInfo")["symbols"]}
    marks = {m["symbol"]: m["markPrice"] for m in _get(f"{FAPI}/premiumIndex")}
    notes = dict(_get(HL, {"type": "perpConciseAnnotations"}))
    dexes = [d["name"] for d in _get(HL, {"type": "perpDexs"}) if d]
    symbols, proofs, excluded = {}, {}, {}
    for dex in dexes:
        meta, ctxs = _get(HL, {"type": "metaAndAssetCtxs", "dex": dex})
        for asset, ctx in zip(meta["universe"], ctxs):
            coin = asset["name"]
            if asset.get("isDelisted"):
                continue
            note = notes.get(coin) or {}
            tries = [(f"{'1000' if sc == 1000 else ''}{b}USDT", sc) for b, sc in bases(coin, note.get("displayName"))]
            tries = [(s, sc) for s, sc in tries if s in infos]
            if not tries:
                continue                                    # Binance lists no contract of that name: nothing to prove
            desc = None
            if note.get("category") != "crypto":
                desc = (_get(HL, {"type": "perpAnnotation", "coin": coin}) or {}).get("description")
                time.sleep(0.25)
            why = []
            for s, sc in tries:
                cons = constituents(s) if note.get("category") != "crypto" else []
                got, reason = identify(coin, category=note.get("category"), display=note.get("displayName"),
                                       description=desc, info=infos[s], constituents=cons, hl_mark=ctx.get("markPx"),
                                       bn_mark=marks.get(s), scale=sc)
                if got:
                    symbols[coin], proofs[coin] = s, got
                    break
                why.append(f"{s}: {reason}")
            else:
                excluded[coin] = "; ".join(why)
    doc["markets"] = {"version": version, "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                      "method": "HIP-3 dexes' contracts → Binance USDⓈ-M, by the instrument both venues publish "
                                "(Hyperliquid's category, description and listing; Binance's contract type, underlying "
                                "type, base asset and index constituents), marks within 2 % as a control; read by "
                                "Markets' facts pass alone",
                      "symbols": dict(sorted(symbols.items())), "proofs": dict(sorted(proofs.items())),
                      "excluded": dict(sorted(excluded.items()))}
    OUT.write_text(layout(doc))
    print(OUT, len(symbols), "mapped,", len(excluded), "excluded")


def layout(doc: dict) -> str:
    """The list's text: the strategies' part as before, Markets' section one contract a line."""
    head = {k: v for k, v in doc.items() if k != "markets"}
    text = json.dumps(head, indent=1, ensure_ascii=False)
    m = doc.get("markets")
    if not m:
        return text + "\n"
    lines = lambda d: ",\n".join(f"   {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items())  # noqa: E731
    top = {k: v for k, v in m.items() if k not in ("symbols", "proofs", "excluded")}
    body = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in top.items())
    parts = [f'  "{k}": {{\n{lines(m[k])}\n  }}' for k in ("symbols", "proofs", "excluded")]
    return text[:-2] + ',\n "markets": {\n' + body + ",\n" + ",\n".join(parts) + "\n }\n}\n"


if __name__ == "__main__":
    if sys.argv[1:2] == ["markets"]:
        markets(int(sys.argv[2]))
    else:
        sys.exit("the strategies' list (symbols) is v1 and kept; this script writes Markets' section: markets <version>")
