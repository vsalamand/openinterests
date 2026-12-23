"""BUILD THE REVIEW'S PACKAGED CATALOGUE (epic-pre-order-review, technical design 2.0.0, AD-62, AD-68): the rows of the
validated `97-pre-order-review/CATALOGUE.md` (its « Catalogue » table, in `openinterests-reviews`) that a slice serves,
written as `src/openinterests/preorder/catalogue/v<NNNN>.json`. Every word is the table's: a row's left and right words,
long and short, are kept as the table writes them (`text`), and the figures of its example become named slots
(`left`, `right`, `example`) so that the review fills them with computed figures; the builder fails when a slot does not
give back the table's words exactly. `tests/test_preorder_catalogue.py` holds the JSON equal to the table.

Each version is the rows of the slices it serves (`VERSIONS`): `v0001` S1's, `v0002` S1's and S2's (design 2.1.0, §9),
`v0003` S3's words (design 2.3.0, AD-80, AD-82; PRD 4.5): G1 « Target too close » with its two proofs, T2 naming its
average without « % along », and PROFILE; `v0004` S5's rows (design 2.7.0, AD-99, AD-100), G7 and T3 recorded only
(`TRACE_V0004`), I5 intraday only, the thresholds it packages (`THRESHOLDS_V0004`) and the predicted rate read;
`v0006` S8's (design 2.9.0, AD-123): G14 and C1 in Momentum after Trend, C1 white, G13 shown, G4 over D2 and G13,
the words of G14, C1 and the tick as round 29 validated them after the table (`WORDS_V0006`); `v0007` S9's (design 2.10.0,
AD-124): I4, shown. A version once packaged is built again equal from the same table, the table
at its own commit (`SOURCES`; the record names the version).

Usage: python3 scripts/catalogue_build.py [--catalogue <CATALOGUE.md>] [--version vNNNN] [--check]"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEWS = Path.home() / ".cache" / "openinterests" / "reviews-repo"
SOURCE = Path("97-pre-order-review") / "CATALOGUE.md"
OUT = ROOT / "src" / "openinterests" / "preorder" / "catalogue"

#: THE FACTS OF S1 (PRD 4.3 « Slices », technical design §1), then the status rows (AD-62: a fact not served yet is absent
#: from the version, never « not read »)
S1 = ("I1", "I2", "I3", "I7", "G12", "T1", "T2", "T5", "NO-TARGET", "D7", "G10", "G5", "D3", "G6", "G11", "Y1", "G1",
      "UR-1", "UR-2", "UR-3", "UR-4")
#: THE FACTS OF S2 (PRD 4.4 « Slices », design 2.1.0 §9): flows and positioning from the served series; D11 moves to S5
#: (Markets keeps no per-candle taker volume)
S2 = ("D1", "D4", "D8", "D9", "G3", "G4", "D2", "D6", "G2")
STATUS = ("NOT-READ", "CHECKING", "NOTHING")
#: THE FACTS OF S3 (design 2.3.0, AD-80): PROFILE, the costliest matched profile of What costs
S3 = ("PROFILE",)
#: THE FACTS OF S5 (design 2.5.0 to 2.7.0, AD-100): the market hours (G7, G9), the flow's divergence (D11), the book
#: (I5, D5, T3)
S5 = ("G7", "G9", "D11", "I5", "D5", "T3")
#: THE FACTS OF S6 (design 2.8.0, AD-113): the profiles' I6 and T6 (I5 swing and T1's node obstacles on served rows)
S6 = ("I6", "T6")
#: THE FACTS OF S7 (design 2.8.0, AD-117 to AD-120): Hyperliquid's own flow, the accounts ratio, DVOL, the releases
S7 = ("D10", "G13", "I8", "G8")
#: THE FACTS OF S8 (design 2.9.0, AD-123; PRD 4.6): the RSI divergence against the order (G14) and on its side (C1)
S8 = ("G14", "C1")
#: THE FACT OF S9 (design 2.10.0, AD-124): the liquidations near the stop, read since the OI levels are collected
S9 = ("I4",)
#: EACH PACKAGED VERSION, THE FACTS IT SERVES
VERSIONS = {"v0001": S1, "v0002": S1 + S2, "v0003": S1 + S2 + S3, "v0004": S1 + S2 + S3 + S5,
            "v0005": S1 + S2 + S3 + S5 + S6 + S7, "v0006": S1 + S2 + S3 + S5 + S6 + S7 + S8,
            "v0007": S1 + S2 + S3 + S5 + S6 + S7 + S8 + S9}
#: THE TABLE EACH VERSION IS BUILT FROM: its commit in `openinterests-reviews` (a version is never built from a later
#: table: the words a record names stay its own)
SOURCES = {"v0001": "88eba377445c0e201f25eb60cb9818bb8561e84d", "v0002": "88eba377445c0e201f25eb60cb9818bb8561e84d",
           "v0003": "65be3bd9f9a0e1f709b3419aeee3290434b7074d", "v0004": "65be3bd9f9a0e1f709b3419aeee3290434b7074d",
           "v0005": "65be3bd9f9a0e1f709b3419aeee3290434b7074d", "v0006": "6e77d7dc2deb3f477ef13a5e9444542a9521bd47",
           "v0007": "6e77d7dc2deb3f477ef13a5e9444542a9521bd47"}
#: THE VERSION THE REVIEW SERVES (`preorder.catalogue.PACKAGED`)
VERSION = "v0007"
#: v0004'S SETTINGS (design 2.7.0, AD-99, AD-100; the project lead's decisions of 2026-12-20 on Mary's measure,
#: `97-pre-order-review/FIRE-RATES-S5.md`): the new rows that miss Mary's targets with no setting inside their words
#: enter trace only (recorded, never shown), coloured « trace » as the table's trace rows and as his answer « trace »
#: sets one (`catalogue.apply_decided`; his « shown » makes it amber, the table's colour); I5 serves intraday alone until a 24 h depth
#: is kept (S6); the version's own thresholds; D2 and G4 read the predicted rate
TRACE_V0004 = ("G7", "T3")
ONLY_V0004 = {"I5": ["intraday"]}
THRESHOLDS_V0004 = {"I1_ATR_1H@swing": "0.45", "I7_VOLATILITY_X@intraday": "2.0", "I7_VOLATILITY_X@swing": "2.0"}
READS_V0004 = {"predicted_funding": True}
#: v0005'S SETTINGS (design 2.8.0, AD-121): v0004's rows as served, I5 on both horizons (the depth kept 24 hours, S6),
#: T1's left words by obstacle; the new rows off Mary's target (shown on more than a third of a month's alerts of one
#: kind or of his entries, `97-pre-order-review/FIRE-RATES-S6-S7.md`) recorded only, beside v0004's G7 and T3 (D10 and
#: G13 are the table's own trace rows); its reads: the profiles' fine candles, Hyperliquid's flow, the ratio, DVOL
#: Mary's measure (2026-12-21, reviews e27d3e75): I6 shown on 55 % of the month's break/hold alerts and 40 % of the
#: short flips, G8 on 45 % of break/hold (a 7-day window holds a release most weeks): both off target, recorded only
#: (the list is by fact: their intraday rows too); I8 within target, shown. T1 swing's node obstacles dropped
#: (AD-122, 2026-12-21, the project lead's decision on Mary's proposal): T6 swing then takes the Target slot on 34 % of
#: the reclaims, over a third, and is recorded only by the same rule
TRACE_V0005 = TRACE_V0004 + ("G8", "I6", "T6")
READS_V0005 = dict(READS_V0004, profiles=True, hl_flow=True, ratio=True, dvol=True)
#: v0006'S SETTINGS (design 2.9.0, AD-123; PRD 4.6, the table at 6e77d7dc): v0005's rows as served but G13, amber by
#: the table (Vincent, 2026-12-22, the standards rule, PO-REQ-120); G14 and C1 in Momentum, after Trend; C1 SHOWN, white
#: as the table writes it, since Vincent validated its mock-up (round 29, « ok », 2026-12-22): no row added to v0005's
#: trace list
TRACE_V0006 = TRACE_V0005
#: v0007'S SETTINGS (design 2.10.0, AD-124): v0006's rows as served and I4, shown on both horizons: on his 80 kept stops
#: it fires on 3 to 10 % intraday and 11 to 17 % swing, on the month's alerts on 2 to 19 % by kind
#: (`97-pre-order-review/FIRE-RATES-I4.md`), under the third that keeps a row recorded only; its read, the liquidations by
#: price
TRACE_V0007 = TRACE_V0006
READS_V0007 = dict(READS_V0005, liquidations=True)
#: v0006'S WORDS VALIDATED AFTER THE TABLE (round 29, `97-pre-order-review/round-29-rsi-divergence/VALIDATION.md` at
#: `WORDS_SOURCE_V0006`; PRD 4.7 rules 1 and 2): G14 and C1 « {Bearish|Bullish} RSI div {unit} | {Higher high|Lower low}
#: {price} », the side first, then the indicator, then the unit, the proof the second pivot by its standard word; the
#: tick « ✓ Nothing against your long » (« your short »). Each replaces the table's words of its row, examples the
#: round's figures (the swing ones the table's own)
WORDS_SOURCE_V0006 = {"file": "97-pre-order-review/round-29-rsi-divergence/VALIDATION.md",
                      "commit": "d15ab3cac9092776fb8db9512d304a6485227cc3"}
_BEARISH = lambda unit, price: (f"Bearish RSI div {unit}", f"Higher high {price}")  # noqa: E731
_BULLISH = lambda unit, price: (f"Bullish RSI div {unit}", f"Lower low {price}")  # noqa: E731


def _sides(long: tuple, short: tuple) -> dict:
    return {"long_left": long[0], "long_right": long[1], "short_left": short[0], "short_right": short[1]}


WORDS_V0006 = {("G14", "intraday"): _sides(_BEARISH("4h", "$655.76"), _BULLISH("4h", "$612.62")),
               ("G14", "swing"): _sides(_BEARISH("1D", "$673.20"), _BULLISH("1D", "$650.80")),
               ("C1", "intraday"): _sides(_BULLISH("4h", "$612.62"), _BEARISH("4h", "$655.76")),
               ("C1", "swing"): _sides(_BULLISH("1D", "$650.80"), _BEARISH("1D", "$673.20")),
               ("NOTHING", "both"): _sides(("✓ Nothing against your long", ""), ("✓ Nothing against your short", ""))}
#: THE FAMILIES' FIXED ORDER ON SCREEN (PRD « The selection », step 6; PO-REQ-08)
FAMILIES = ("Stop", "Target", "Flow", "Positioning", "Volatility", "Trend", "Levels", "Liquidations", "Session",
            "Your day", "Your habits", "Rules", "Profile")
#: FROM v0006 (PO-REQ-08 as amended by PRD 4.6): Momentum after Trend, before Levels
FAMILIES_V0006 = FAMILIES[:FAMILIES.index("Trend") + 1] + ("Momentum",) + FAMILIES[FAMILIES.index("Trend") + 1:]
#: STEP 2: A COMBINED FACT AND THE SIMPLE FACTS IT IS BUILT OVER (PO-REQ-75); STEP 3: A FACT WHOSE PROOF A TILE OR A
#: TICKET ROW ALREADY STATES (PO-REQ-72). Rules of the selection at this version, whether their facts are served or not.
COMBINED = {"G4": ["D2"], "D1": ["D4", "D10"], "D8": ["D4"]}
#: FROM v0006 (PO-REQ-75 as amended by PRD 4.6): G4 over D2 and G13, G4 carrying the crowd with money
COMBINED_V0006 = dict(COMBINED, G4=["D2", "G13"])
REPEATS = ["D2"]
#: A LEVEL'S SHORT NAME ON A ROW (PO-REQ-14), as the table's examples write them (« Yesterday's high », « Weekly low »,
#: « 6 lows »), each key level by its period and each pivot by its kind; a single 1h pivot counts only as the 72-hour
#: extreme, « 3-day low » or « 3-day high », never « Swing low » (the table's « Pools and obstacles », 2026-12-18)
LEVELS = {"PDH": "Yesterday's high", "PDL": "Yesterday's low", "PWH": "Weekly high", "PWL": "Weekly low",
          "PMH": "Monthly high", "PML": "Monthly low", "pivot_high": "3-day high", "pivot_low": "3-day low",
          "equal_high": "{n} highs", "equal_low": "{n} lows"}

_PX = r"\$[\d,]+(?:\.\d+)?"
_USD = r"−?\$[\d,]+(?:\.\d+)?"
_X = r"\d+(?:\.\d+)?"
_SIGNED_USD = r"[+−]\$[\d,]+(?:\.\d+)?[KMB]?"
#: THE SLOTS OF EACH ROW'S WORDS: a pattern per id (and per side when the sides differ) whose named groups are the
#: figures; the rest of the words stays as the table writes it
RIGHT = {
    "I1": rf"(?P<x>{_X})× an hour's move",
    "I2": rf"(?P<level>.+) at (?P<price>{_PX})",
    "I3": rf"(?P<level>.+) at (?P<price>{_PX})",
    "T1": rf"(?P<price>{_PX}), (?P<along>\d+)% along",
    "T2": rf"(?P<price>{_PX}), (?P<along>\d+)% along",
    "T5": rf"(?P<x>{_X})× (?:what's left|a week's move)",
    "I7": rf"(?:Stop )?(?P<x>{_X})× (?:a usual hour|a day)",
    "G12": rf"(?P<x>{_X})× a usual hour",
    "G5": rf"(?P<x>{_X})× (?:a 4h move|a day's move) (?:above|below)",
    "D3": rf"(?P<level>.+) (?P<price>{_PX})",
    "G6": rf"Held (?:under|over) (?P<price>{_PX})",
    "G11": rf"At (?P<price>{_PX})",
    "Y1": rf"(?P<usd>{_USD}) today if stopped",
    "G1": rf"(?P<x>{_X})× a day's move",
    "UR-1": rf"(?P<usd>{_USD}) on (?P<n>\d+) trades",
    "UR-3": rf"(?P<usd>{_USD}) on (?P<n>\d+) adds",
    "UR-4": r"(?P<count>\d+) of (?P<limit>\d+) today",
    "NOT-READ": r"(?P<series>.+)",
    #: S2: the dollars added or removed to the open interest, the shares, the moves, the funding in R, the premium
    "D1": rf"(?P<usd>{_SIGNED_USD}) in (?:4h|24h)",
    "D4": r"Net (?P<share>[+−]\d+(?:\.\d+)?%) (?:this hour|in 24h)",
    "D9": rf"(?:Down|Up) (?P<x>{_X})× (?:an hour's|a day's) move",
    "G4": rf"(?P<usd>{_SIGNED_USD}) in (?:4h|24h), (?:longs|shorts) pay",
    "D2": rf"(?P<r>{_X}) R (?:an hour|a day)",
    "D6": rf"Perp (?P<pct>{_X})% (?:over|under) spot",
    "G2": rf"(?P<usd>{_SIGNED_USD}) (?:this hour|in 24h)",
}
LEFT = {"Y1": r"(?P<nth>\d+(?:st|nd|rd|th)) order today"}
#: THE PROOF IN R OVER A SET OF HIS TRADES (S3: G1's, PROFILE's; PRD 4.5): « −4.5R on 8 trades »
_R_ON = r"(?P<r>[+−]?\d+(?:\.\d+)?)R on (?P<n>\d+) trades"
#: FROM v0003 (PRD 4.5, the table's « Words changed, 2026-12-18 »): T2's proof is the obstacle's price alone, its swing
#: title names the average (« 200-day average before target »); PROFILE's title is the profile's name, its proof What
#: costs' dollars
RIGHT_3 = {"T2": rf"(?P<price>{_PX})", "PROFILE": rf"(?P<usd>{_USD}) on (?P<n>\d+) trades"}
LEFT_3 = {"PROFILE": r"(?P<name>.+)"}
#: FROM v0004 (S5): the book's dollars (« $42K », « $1.1M »), its price; the market hours; D11's words hold no figure
_MONEY = r"\$[\d,]+(?:\.\d+)?[KMB]?"
RIGHT_4 = {"I5": rf"(?P<usd>{_MONEY}) (?:bids|asks) for (?P<order>{_MONEY})",
           "D5": rf"(?P<x>{_X})× the (?:bids|asks)",
           "T3": rf"(?P<usd>{_MONEY}) (?:sell|buy) at (?P<price>{_PX})",
           "G7": r"Closes in (?P<h>\d+)h",
           "G9": r"US open in (?P<min>\d+) min"}
#: FROM v0005 (S6, S7): the profile's range and share; Hyperliquid's own CVD share as D4's; DVOL's implied move by the
#: horizon's unit (« 0.6% an hour », the table's swing « 3.0% a day »); the release and its distance
RIGHT_5 = {"I6": rf"(?P<low>{_PX}) to (?P<high>{_PX}) (?:today|this week)",
           "T6": r"(?P<pct>\d+)% in busy prices",
           "D10": r"Net (?P<share>[+−]\d+(?:\.\d+)?%) (?:this hour|in 24h)",
           "I8": r"(?P<pct>\d+(?:\.\d+)?)% (?P<per>an hour|a day)",
           "G8": r"(?P<event>.+?) in (?P<when>\d+(?:h| days))"}
#: FROM v0006 (S8, round 29): the unit said in the name (« Bearish RSI div 4h »), its second pivot's price in the proof
#: (« Higher high $655.76 »); the side and the pivot's kind fixed by the row's side
_RSI_NAME = r"(?:Bearish|Bullish) RSI div (?P<unit>1h|4h|1D)"
_RSI_PIVOT = rf"(?:Higher high|Lower low) (?P<price>{_PX})"
RIGHT_6 = {"G14": _RSI_PIVOT, "C1": _RSI_PIVOT}
LEFT_6 = {"G14": _RSI_NAME, "C1": _RSI_NAME}
#: FROM v0007 (S9): the fullest row of liquidations, its dollars at its price
RIGHT_7 = {"I4": rf"(?P<usd>{_MONEY}) at (?P<price>{_PX})"}
T2_AVERAGE_3 = r"(?P<days>\d+)-day average before target"
#: G1'S PROOF IN S1 IS ITS MARKET FIGURE (PO-REQ-83): the table's « S1: … » part of its right words; FROM S3 its R over
#: the set, the « from S3: … » part (v0003)
G1_S1 = re.compile(r"S1: (?P<s1>[^;]+);")
G1_S3 = re.compile(r"from S3: (?P<s3>[^(]+?)\s*(?:\(|$)")


class CatalogueError(ValueError):
    """The table does not give what this version needs, or a slot does not give its words back."""


def _cells(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def table(text: str) -> list:
    """The « Catalogue » table's rows, `{family, id, horizon, long_left, long_right, short_left, short_right, colour,
    order}`, in the table's order (`order` from 1)."""
    lines = text.splitlines()
    try:
        start = next(i for i, x in enumerate(lines) if x.strip() == "## Catalogue")
    except StopIteration:
        raise CatalogueError("no « ## Catalogue » section") from None
    rows, head = [], None
    for x in lines[start + 1:]:
        if x.startswith("## "):
            break
        if not x.startswith("|"):
            continue
        cells = _cells(x)
        if head is None:
            head = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        if len(cells) != len(head):
            raise CatalogueError(f"a row of {len(cells)} cells under a head of {len(head)}: {x[:60]}")
        got = dict(zip(head, cells))
        rows.append({"family": got["Family"], "id": got["Id"], "horizon": got["Horizon"],
                     "long_left": got["Long left"], "long_right": got["Long right"],
                     "short_left": got["Short left"], "short_right": got["Short right"],
                     "colour": got["Colour"], "order": len(rows) + 1})
    if not rows:
        raise CatalogueError("the « Catalogue » table has no row")
    return rows


def slotted(words: str, pattern: "str | None") -> tuple:
    """`(template, example)`: the words with each named group of `pattern` as `{name}`, and the figures it held."""
    if pattern is None or words == "":
        return words, {}
    m = re.fullmatch(pattern, words)
    if m is None:
        raise CatalogueError(f"« {words} » does not read as {pattern}")
    out, last = [], 0
    spans = sorted((m.span(g), g) for g in m.groupdict() if m.group(g) is not None)
    for (a, b), g in spans:
        out.append(words[last:a].replace("{", "{{").replace("}", "}}"))
        out.append("{" + g + "}")
        last = b
    out.append(words[last:].replace("{", "{{").replace("}", "}}"))
    template = "".join(out)
    example = {g: m.group(g) for g in m.groupdict() if m.group(g) is not None}
    if template.format(**example) != words:
        raise CatalogueError(f"« {words} » not given back by its slots")
    return template, example


def _horizons(cell: str) -> list:
    if cell == "both":
        return ["intraday", "swing"]
    if cell in ("intraday", "swing"):
        return [cell]
    raise CatalogueError(f"not a horizon of the table: {cell!r}")


def _right_words(r: dict, side: str) -> str:
    words = r[f"{side}_right"]
    if r["id"] == "G1":
        m = G1_S1.search(words)
        if m is None:
            raise CatalogueError("G1's right words hold no « S1: … » part")
        return m.group("s1").strip()
    return words


def _g1_r_words(r: dict, side: str) -> str:
    """G1's proof from S3, the table's « from S3: … » part (v0003)."""
    m = G1_S3.search(r[f"{side}_right"])
    if m is None:
        raise CatalogueError("G1's right words hold no « from S3: … » part")
    return m.group("s3").strip()


def _third(version: str) -> bool:
    return int(version[1:]) >= 3


def build(text: str, *, source_commit: "str | None" = None, version: str = VERSION) -> dict:
    """THE PACKAGED VERSION `version` from the table's text: the rows of its facts (`VERSIONS`) and the status rows, each
    with its words."""
    if version not in VERSIONS:
        raise CatalogueError(f"not a packaged version: {version!r}")
    served = VERSIONS[version] + STATUS
    found = table(text)
    known = {r["id"] for r in found}
    missing = [i for i in served if i not in known]
    if missing:
        raise CatalogueError(f"ids of {version} missing from the table: {missing}")
    third, fourth, fifth = _third(version), int(version[1:]) >= 4, int(version[1:]) >= 5
    sixth = int(version[1:]) >= 6
    right_of, left_of = (dict(RIGHT, **RIGHT_3), dict(LEFT, **LEFT_3)) if third else (RIGHT, LEFT)
    if fourth:
        right_of = dict(right_of, **RIGHT_4)
    if fifth:
        right_of = dict(right_of, **RIGHT_5)
    if sixth:
        right_of, left_of = dict(right_of, **RIGHT_6), dict(left_of, **LEFT_6)
        found = [dict(r, **WORDS_V0006.get((r["id"], r["horizon"]), {})) for r in found]
    seventh = int(version[1:]) >= 7
    if seventh:
        right_of = dict(right_of, **RIGHT_7)
    trace, only = ((TRACE_V0007, {}) if seventh else (TRACE_V0006, {}) if sixth else (TRACE_V0005, {}) if fifth else
                   (TRACE_V0004, ONLY_V0004) if fourth else ((), {}))
    families = FAMILIES_V0006 if sixth else FAMILIES
    rows = []
    for r in found:
        if r["id"] not in served:
            continue
        if r["family"] not in families + ("Checks",):
            raise CatalogueError(f"{r['id']}: not a family of the PRD: {r['family']!r}")
        if r["colour"] not in ("red", "amber", "white", "trace"):
            raise CatalogueError(f"{r['id']}: not a colour of the PRD: {r['colour']!r}")
        row = {"id": r["id"], "family": r["family"], "horizons": only.get(r["id"]) or _horizons(r["horizon"]),
               "colour": "trace" if r["id"] in trace else r["colour"],
               "trace_only": r["colour"] == "trace" or r["id"] in trace, "order": r["order"],
               "left": {}, "right": {}, "example": {}, "text": {}}
        if r["id"] == "I2":
            #: I2'S TWO BANDS (the table's trigger): red within 0.25 ATR 1h of its pool, amber beyond
            row["bands"] = ["red", "amber"]
        left_pattern = T2_AVERAGE_3 if third and r["id"] == "T2" and r["horizon"] == "swing" else left_of.get(r["id"])
        for side in ("long", "short"):
            left_words, right_words = r[f"{side}_left"], _right_words(r, side)
            lt, lx = slotted(left_words, left_pattern)
            rt, rx = slotted(right_words, right_of.get(r["id"]))
            row["left"][side], row["right"][side] = lt, rt
            row["example"][side] = {**lx, **rx}
            row["text"][side] = {"left": left_words, "right": right_words}
            if third and r["id"] == "G1":
                #: G1'S TWO PROOFS (PO-REQ-83): the market figure while his set is empty, then his R over it
                r_words = _g1_r_words(r, side)
                r_t, r_x = slotted(r_words, _R_ON)
                row.setdefault("right_by", {"market": {}, "r": {}})
                row["right_by"]["market"][side], row["right_by"]["r"][side] = rt, r_t
                row.setdefault("example_by", {"r": {}})["r"][side] = r_x
                row.setdefault("text_by", {"r": {}})["r"][side] = r_words
        rows.append(row)
    #: T2'S LEFT WORDS BY ITS OBSTACLE (the table's T2 trigger): « High/Low before target » for a level (T1's words),
    #: « Busy prices » for a volume node (T2 intraday's), « Average » for an average (T2 swing's; from v0003 the
    #: average's own name, « 200-day average before target »)
    by = {(x["id"], h): x for x in rows for h in x["horizons"]}
    for x in rows:
        if x["id"] == "T2":
            h = x["horizons"][0]
            x["left_by"] = {"level": dict(by[("T1", h)]["left"]), "node": dict(by[("T2", "intraday")]["left"]),
                            "average": dict(by[("T2", "swing")]["left"])}
        if fifth and x["id"] == "T1" and x["horizons"] == ["intraday"]:
            #: T1'S LEFT WORDS BY ITS OBSTACLE FROM v0005 (design 2.8.0, AD-114): a level's as served, a profile node's
            #: T2's « Busy prices before target » (the T1 intraday row: « a POC reads « Busy prices before target » »).
            #: T1 swing keeps v0004's row and its levels only: the week's POC and VAH were shown on 44 % of the month's
            #: reclaims, off Mary's target, and a served row cannot be traced (AD-122, 2026-12-21)
            x["left_by"] = {"level": dict(x["left"]), "node": dict(by[("T2", "intraday")]["left"])}
        if x["id"] == "PROFILE":
            #: PROFILE'S PROOF IN R (AD-80, PO-REQ-45): G1's words for his R over a set, only when the profile's n is
            #: What costs' count; else the table's dollars
            x["right_by"] = {"usd": dict(x["right"]), "r": dict(by[("G1", "swing")]["right_by"]["r"])}
    source = {"file": str(SOURCE), "commit": source_commit}
    if sixth:
        source["words"] = dict(WORDS_SOURCE_V0006)
    doc = {"version": version, "source": source,
           "families": list(families), "combined": COMBINED_V0006 if sixth else COMBINED, "repeats": REPEATS,
           "levels": LEVELS,
           "max_chars": 40, "rows": rows}
    if fourth:
        doc.update(thresholds_packaged=dict(THRESHOLDS_V0004),
                   reads=dict(READS_V0007 if seventh else READS_V0005 if fifth else READS_V0004))
    return doc


def _commit(path: Path) -> "str | None":
    try:
        return subprocess.run(["git", "-C", str(path.parent), "log", "-1", "--format=%H", "--", path.name],
                              capture_output=True, text=True, check=True).stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def source_text(version: str, reviews: Path = REVIEWS) -> "str | None":
    """THE TABLE `version` IS BUILT FROM, at its commit (`SOURCES`) in the reviews clone; None when the clone or that
    commit is not here."""
    try:
        return subprocess.run(["git", "-C", str(reviews), "show", f"{SOURCES[version]}:{SOURCE.as_posix()}"],
                              capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--catalogue", type=Path, default=None, help="a table to build from (default: the version's commit)")
    p.add_argument("--version", default=VERSION, choices=sorted(VERSIONS))
    p.add_argument("--check", action="store_true", help="fail when the packaged version differs from the table")
    a = p.parse_args(argv)
    if a.catalogue is None:
        text, commit = source_text(a.version), SOURCES[a.version]
        if text is None:
            print(f"the table at {commit} is not in {REVIEWS}", file=sys.stderr)
            return 2
    else:
        text, commit = a.catalogue.read_text(encoding="utf-8"), _commit(a.catalogue)
    doc = build(text, source_commit=commit, version=a.version)
    out = OUT / f"{a.version}.json"
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    if a.check:
        kept = json.loads(out.read_text(encoding="utf-8"))
        same = {k: v for k, v in kept.items() if k != "source"} == {k: v for k, v in doc.items() if k != "source"}
        print("equal" if same else f"{out.name} differs from {a.catalogue}")
        return 0 if same else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"{out.relative_to(ROOT)}: {len(doc['rows'])} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
