"""THE RULE AFTER THE FILL, AS A RECOMMENDATION CARRIES IT (swing product mandate, revision 4, lot 6b; §0bis.8:
frozen in the strategy's version, visible before Approve, `hold` by default, no automatic close without a rule
declared in the approved version).

A recommendation records its rule at issue (`exit_rule`), resolved to figures — never re-read from the strategy:

- `hold` (or no rule at all: every recommendation issued before lot 6b): kept until the stop or the Target;
- `time_exit`: closed at the N-th close of the entry's timeframe after the fill, the first close after the
  fill counted as candle 1 (4h and Daily only: the engine runs at 4h closes);
- `structural_exit`: closed after a CLOSE of the entry's timeframe beyond a named level, frozen at issue — never a
  wick. The strategies engine writes « thesis invalid » on the recommendation at that close; the circuit alone
  closes.

THE APPROVAL CARRIES THE RULE: the order's sealed proposal says it (`sealed`), and the circuit acts on a rule only
when the proposal it sends says it — a trade approved before the rule existed, or without one, is held as before.
Pure: no read, no write, no order."""
from __future__ import annotations

from decimal import Decimal as D

HOLD, TIME, STRUCTURAL = "hold", "time_exit", "structural_exit"
STEP_MS = {"1h": 3_600_000, "4h": 14_400_000, "Daily": 86_400_000}
#: THE EXIT'S REASON, as the circuit records it
REASONS = {TIME: "time exit", STRUCTURAL: "thesis exit"}
INVALID = "thesis_invalid"
#: THE THESIS READ AND HOLDING at a close of its unit (swing trader experience mandate, lot 3)
CHECKED = "thesis_checked"


def kind(rule) -> str:
    """The rule's kind; none recorded is `hold`."""
    return (rule or {}).get("kind") or HOLD


def sealed(rule) -> str:
    """The words the order's sealed proposal adds for a rule — empty for `hold`, so a held trade's proposal is the
    one sent before lot 6b, byte for byte."""
    k = kind(rule)
    if k == TIME:
        return f"; or closed at the {rule['timeframe']} close {rule['n']} candles after the fill"
    if k == STRUCTURAL:
        return (f"; or closed after a {rule['timeframe']} close {'under' if rule['side'] == 'below' else 'above'} "
                f"{rule['name']} {rule['price']}")
    return ""


UNIT_WORDS = {"1h": "1H", "4h": "4H", "1d": "Daily", "Daily": "Daily"}


def text(rule) -> str:
    """THE RULE, AS A ROW SHOWS IT (UX-1 mock-up, lot 6b): « Stop · Target » for a hold, « 12 × 4h » for a time exit,
    « 4h close < C 1.9728 » for a structural exit — a value, never a sentence."""
    k = kind(rule)
    #: ONE WORD FOR A UNIT IN THE APP AND TELEGRAM (Vincent, 2026-10-18): « 4H », as the units' couple says it
    unit = UNIT_WORDS.get(rule.get("timeframe"), rule.get("timeframe")) if isinstance(rule, dict) else ""
    if k == TIME:
        return f"{rule['n']} × {unit}"
    if k == STRUCTURAL:
        return f"{unit} close {'<' if rule['side'] == 'below' else '>'} {rule['name']} {rule['price']}"
    return "Stop · Target"


def time_due_ms(rule, fill_ms: int) -> int:
    """The instant of the N-th close of the timeframe after the fill — candle 1 is the FIRST CLOSE AFTER the fill
    (Vincent, 2026-10-14, revision 2): a fill at 12:57 reads 16:00 as close 1; a fill at 16:00:00.000 exactly, 20:00."""
    step = STEP_MS[rule["timeframe"]]
    return (int(fill_ms) // step + int(rule["n"])) * step


def remaining(rule, fill_ms: int, now_ms: int) -> "int | None":
    """Closes left before a time exit, 0 once due; None for another rule."""
    if kind(rule) != TIME:
        return None
    step = STEP_MS[rule["timeframe"]]
    return max(0, (time_due_ms(rule, fill_ms) - int(now_ms) + step - 1) // step)


def beyond(rule, close) -> bool:
    """A CLOSE beyond the rule's level, against the trade: under it for a long, above it for a short."""
    c, level = D(str(close)), D(str(rule["price"]))
    return c < level if rule["side"] == "below" else c > level


def first_beyond(rule, candles: list, fill_ms: int, now_ms: int) -> "dict | None":
    """The first candle of the rule's timeframe CLOSED after the fill and by `now_ms` whose close is beyond the level,
    or None. Its wick is never read."""
    step = STEP_MS[rule["timeframe"]]
    for k in sorted(candles, key=lambda x: x["t"]):
        if int(fill_ms) < k["t"] + step <= int(now_ms) and beyond(rule, k["c"]):
            return k
    return None


def due(rule, *, proposal_text: str, fill_ms: int, now_ms: int, events=(), intention: str) -> "str | None":
    """The exit's reason when the rule asks the circuit to close now, else None. A `hold` never; a rule the sealed
    proposal does not say never (a trade approved without it); a time exit from its N-th close on; a structural
    exit once the engine wrote « thesis invalid » for this trade at a close after its fill."""
    k = kind(rule)
    if k == HOLD or not sealed(rule) or sealed(rule) not in str(proposal_text or ""):
        return None
    if k == TIME:
        return REASONS[TIME] if int(now_ms) >= time_due_ms(rule, fill_ms) else None
    if k == STRUCTURAL and any(e.get("kind") == INVALID and e.get("intention_id") == intention
                               and int(e.get("close_ms") or 0) > int(fill_ms) for e in events):
        return REASONS[STRUCTURAL]
    return None
