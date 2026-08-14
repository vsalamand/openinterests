#!/usr/bin/env python3
"""Edge Brief generation lint (v11). The lexicon lives in docs/LEXICON.md.

Rounding rule (declared, unique): a body number matches the state if some
state number (absolute value) is within HALF A UNIT of the body number's
displayed precision. Precision = decimals if any, else trailing zeros
(61,400 -> hundreds). Direction is carried by words, not signs.

Checks, in order:
  1. BAN terms (lexicon registers + global bans + v11.1 "tradeable")
  2. Predictive / first-person phrasing (lexicon section 8-9)
  3. Out-of-lexicon domain acronyms — ADVISORY since 2026-08-10
     (Vincent: "on ne peut pas se permettre de générer une erreur à
     cause d'un mot qui n'est pas dans un dictionnaire. Au pire on le
     flag" — four consecutive generations died on «CPI», ~$4 of credit
     for zero briefs). An unknown acronym now prints a WARN line and
     never blocks; the BLACKLIST (check 1, the BAN register) is the
     hard gate — exactly the "dictionnaire des mots blacklistés" he
     named. The whitelist keeps steering the GENERATOR via the prompt;
     it no longer kills the product at the door.
  4. "initiative" outside explicit auction framing (amt register, v11 rule 3)
  5. Bridge terms: mandatory translation in same sentence, max 2 per brief
  6. Bare "close" without "candle" (v9)
  7. Temporal referents verbatim in state.referentiels (v8)
  8. NARRATIVE-vs-STATE NUMBER DIFF: every number in the body must exist in
     the state. Rounding rule (declared, unique): a body number matches if
     some state number is within HALF A UNIT of the body number's displayed
     precision. Divergence = block.
  9. Footer must carry the lexicon version and the state path.
 10. An implied-volatility claim about a named catalyst, when the front
     expiry settles BEFORE that catalyst (the option cannot price it).


Usage: python3 scripts/brief_lint.py <file.html|md> [--state <state.json>]
Body = everything before the <!-- FULL-DATA-TABLE --> sentinel. Exit 1 on any
violation.
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LEXICON_PATH = REPO / "docs" / "LEXICON.md"

# Renderer emits this immediately before the Full-data table (renderers/
# long_form.FULL_DATA_SENTINEL). The lint body is everything before it.
FULL_DATA_SENTINEL = "<!-- FULL-DATA-TABLE -->"


def load_lexicon():
    text = LEXICON_PATH.read_text(encoding="utf-8")
    version = re.search(r"LEXICON v([\d.]+)", text).group(1)
    reg = {"core": set(), "amt": set(), "bridge": set(), "flag": set(), "BAN": set()}
    for m in re.finditer(r"^\|\s*([^|]+?)\s*\|[^|]*\|\s*(core|amt|bridge|flag|BAN)\s*\|", text, re.M):
        cell, register = m.group(1), m.group(2)
        for t in re.split(r"[/,]", cell):
            t = re.sub(r"\(.*?\)", "", t).strip().lower()
            if t and t not in ("term",):
                reg[register].add(t)
    bans = set(reg["BAN"])
    for m in re.finditer(r"^- BAN: (.+)$", text, re.M):
        for t in re.findall(r'"([^"]+)"', m.group(1)):
            bans.add(t.lower())
    # known lexicon acronyms (abbreviation rule + tables)
    acronyms = set(re.findall(r"\b([A-Z]{2,5})\b", text))
    return version, reg, bans, acronyms


PREDICTIVE = [r"\bwill break\b", r"\bgoing to\b", r"\bshould\b", r"\bprobably\b",
              r"\bhigh probability\b", r"\bexpect a sweep\b", r"\bstop hunt\b"]
FIRST_PERSON = [r"\bI lean\b", r"\bI'm leaning\b", r"\bmy bias\b", r"\bI am leaning\b", r"\bfavor (?:longs|shorts)\b"]
EXTRA_BAN = ["tradeable"]  # v11.1 rule 8: signal-drift word

BARE_CLOSE = re.compile(r"(?<!candle )(?<!candle-)\bclose[sd]?\b", re.I)
TEMPORAL_PATTERNS = [
    r"(?:past|last) (?:\w+ )?(?:months?|weeks?|days?|quarters?|years?)",
    r"all (?:week|month|year)", r"this (?:week|month|quarter|year)", r"since \w+",
    r"(?:richest|cheapest|highest|lowest|biggest|largest|first|worst) [\w% ]{0,25}?(?:of the (?:past|last) [\w ]+)",
]

# number diff: skips for times/dates/durations/windows
NUM_SKIP = [
    # ISO date: one token, not the three quantities «2026», «-08», «-14».
    # The year skip below eats only the year; without this the month and
    # day survive as body numbers that must be found in the state, and
    # they only ever were by accident — some unrelated 8 or 14 in the
    # facts file. Mirrors pointers._NUM_SKIP (2026-08-14).
    r"\b\d{4}-\d{2}-\d{2}\b",
    r"\d{1,2}:\d{2}", r"\d{1,2}(?::\d{2})?\s*(?:am|pm)", r"\b20\d\d\b",
    r"\d+[\-‑]?(?:hour|day|week|month|minute)s?\b", r"\b\d+[hdwm]\b",
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}",
    r"\b\d{1,2}[dD]\b", r"\bv\d[\d.]*\b", r"\b\d+x\b",
    # Ladder distances: parenthesized signed %, computed by the renderer
    # from two state prices (deterministic, never LLM-invented).
    r"\([+\-−]\d+(?:\.\d+)?%\)",
    # R:R ratio: renderer-computed from two state-backed distances.
    r"R:R \(\d+(?:\.\d+)?\)",
    r"net \(-?\d+(?:\.\d+)?\)",  # renderer-computed net-of-friction ratio
    # Entry cap: renderer-solved from target/invalidation ((T + 2I) / 3).
    r"Entry cap:[^\n]*",
    # Management rule (ruleset swing-2.0): rendered in code from the ruleset
    # constants the resolver applies — not a state fact.
    r"If filled: take \d+% off at \+\d+(?:\.\d+)?R[^\n]*",
    # swing-2.2 Execution line: renderer-computed ruleset constants
    # (15m entry close, BE offset, BE trigger, scratch threshold/window).
    # Anchored on the prefix only: the "15m"/"48h" tokens are already
    # masked by the duration skip above by the time this pattern runs.
    r"Execution: entry on the first\b[^\n]*",
    # Track record scorecard: rendered in code from the cards journal —
    # its numbers are card outcomes (W/L, ±R), not state facts.
    r"Track record[^\n]*", r"Cards: \d+ live[^\n]*",
]
NUM_RE = re.compile(r"[±$+\-]?\d[\d,]*(?:\.\d+)?k?%?")


def body_numbers(txt):
    masked = txt
    for pat in NUM_SKIP:
        masked = re.sub(pat, " ", masked, flags=re.I)
    out = []
    for m in NUM_RE.finditer(masked):
        raw = m.group(0)
        s = raw.lstrip("±$+-").rstrip("%")
        mult = 1000 if s.endswith("k") else 1
        s = s.rstrip("k").replace(",", "")
        if not s or s == ".":
            continue
        try:
            val = float(s) * mult
        except ValueError:
            continue
        if "." in s:
            unit = 10 ** -len(s.split(".")[1])
        else:
            tz = len(s) - len(s.rstrip("0")) if s.rstrip("0") else 0
            unit = 10 ** tz
        out.append((raw, abs(val), (unit * mult) / 2))
    return out


def state_numbers(state_text):
    # Drop the raw candle/AVWAP series before harvesting numbers (audit
    # 2026-08-03): ~120 candles × OHLCV ≈ 600 price values made the
    # every-number-must-exist check nearly a no-op — any 4-6 digit price
    # matched SOMETHING within half-unit tolerance. The narrative may only
    # cite decision values (structure/perps/levels...), which all live
    # outside `series`; its scalars (AVWAP, last closes) are mirrored into
    # `structure` at assemble time precisely so they are citable.
    try:
        obj = json.loads(state_text)
        if isinstance(obj, dict) and "series" in obj:
            obj = {k: v for k, v in obj.items() if k != "series"}
            state_text = json.dumps(obj, ensure_ascii=False)
    except ValueError:
        pass
    vals = set()
    for m in re.finditer(r"-?\d[\d,]*(?:\.\d+)?", state_text):
        try:
            vals.add(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return vals


def sentences(txt):
    return re.split(r"(?<=[.!?])\s+", txt)


_IV_WORDS = ("implied volatility", "front iv", " iv ", "iv at")


def _state_obj(state_text):
    try:
        return json.loads(state_text) if state_text else None
    except ValueError:
        return None


def _iv_after_expiry(body_txt, state_text):
    st = _state_obj(state_text)
    if not st:
        return []
    exp = ((st.get("options") or {}).get("front_expiry_date"))
    ev_ts = ((st.get("macro") or {}).get("next_event_ts"))
    if not exp or not ev_ts:
        return []
    try:
        from datetime import datetime, timezone
        exp_ts = datetime.strptime(exp, "%Y-%m-%d").replace(
            hour=8, tzinfo=timezone.utc).timestamp()
    except ValueError:
        return []
    if exp_ts >= ev_ts:
        return []
    out = []
    for sent in sentences(body_txt):
        low = sent.lower()
        if not any(w in low for w in _IV_WORDS):
            continue
        if not re.search(r"\b(priced|price|event|catalyst|print|report|"
                         r"payroll|cpi|fomc|claims|nfp)\b", low):
            continue
        out.append(
            f"[iv-expiry] the front expiry settles {exp}, BEFORE the next "
            f"catalyst: this option cannot price it\n      …{sent.strip()[:90]}…")
    return out


def lint(path, state_text):
    version, reg, bans, lex_acronyms = load_lexicon()
    text = open(path, encoding="utf-8").read()
    content = re.sub(r"<style>.*?</style>", "", text, flags=re.S)
    # Scan everything BEFORE the Full-data-table sentinel: verdict + levels +
    # change_note + story + the bias-check <details> body. Everything from the
    # sentinel onward (coverage + frame line + raw table) is excluded. If the
    # sentinel is absent, fail safe and scan the whole content.
    body = content.split(FULL_DATA_SENTINEL)[0] if FULL_DATA_SENTINEL in content else content
    # Tags start with a letter or slash and never span lines: a raw "<" in
    # prose (the Decision Box's "Candle close < 63,700") must NOT open a
    # "tag" that swallows everything to the next ">" — that blinded the
    # BAN/number scans to the whole verdict (caught 2026-08-05).
    body_txt = re.sub(r"</?[A-Za-z][^>\n]*>", " ", body)
    low = body_txt.lower()
    v, w = [], []

    # 1-2. bans + predictive + first person
    for t in sorted(bans | set(EXTRA_BAN)) + ["percentile", "decile", "quartile"]:
        if re.search(rf"\b{re.escape(t)}\b", low):
            v.append(f"[BAN] «{t}» in body (lexicon register BAN / global bans)")
    for pat in PREDICTIVE + FIRST_PERSON:
        m = re.search(pat, body_txt, re.I)
        if m:
            v.append(f"[style] banned phrasing «{m.group(0)}» (predictive / first-person)")

    # 3. out-of-lexicon domain acronyms — WARN, never a violation
    # (2026-08-10, Vincent). Covered-asset tickers are exempt: the brief
    # must be able to name its own asset (multi-asset 2026-08-01 — the
    # first ETH event-driven brief burned two generations on «ETH»).
    for ac in sorted(set(re.findall(r"\b([A-Z]{2,5})\b", body_txt))):
        if ac in ("UTC", "ET", "BTC", "ETH", "USD", "US") or ac in lex_acronyms:
            continue
        w.append(f"[lexicon] acronym «{ac}» not in docs/LEXICON.md: "
                 "flagged for human review (advisory — never blocks)")

    # 4. "initiative" needs auction framing in the sentence (amt register)
    for s in sentences(body_txt):
        sl = s.lower()
        if "initiative" in sl and not any(w in sl for w in ("auction", "value", "poc", "balance", "responsive", "rotation")):
            v.append(f"[register] «initiative» outside auction framing (amt only; default: pressure/aggression/in control)\n      …{s.strip()[:90]}…")

    # 5. bridge terms: translation in same sentence + max 2 per brief
    used_bridges = []
    for bt in sorted(reg["bridge"]):
        for s in sentences(body_txt):
            if bt in s.lower():
                used_bridges.append(bt)
                if "(" not in s and ":" not in s:
                    v.append(f"[bridge] «{bt}» without mechanical translation in the sentence")
                break
    if len(set(used_bridges)) > 2:
        v.append(f"[bridge] {len(set(used_bridges))} bridge terms used, max 2 per brief")

    # 6. bare close
    for m in BARE_CLOSE.finditer(body_txt):
        seg = body_txt[max(0, m.start() - 20):m.end() + 20].replace("\n", " ")
        v.append(f"[close] bare «{m.group(0)}»: say «4-hour candle close»\n      …{seg}…")

    # 7. temporal referents
    found = set()
    for pat in TEMPORAL_PATTERNS:
        for m in re.finditer(pat, low):
            found.add(m.group(0).strip())
    for ref in sorted(found):
        if state_text is None:
            v.append(f"[referent] «{ref}» unverifiable: pass --state")
        elif ref not in state_text.lower():
            v.append(f"[referent] «{ref}» missing from state.referentiels")

    # 8. narrative-vs-state number diff
    if state_text is not None:
        svals = state_numbers(state_text)
        for raw, val, tol in body_numbers(body_txt):
            if not any(abs(abs(s) - val) <= tol for s in svals):
                v.append(f"[state-diff] «{raw}» not found in state (half-unit rule at displayed precision): "
                         "every body number must live in state.json")
    # 10. IV cannot price an event that lands after its own expiry.
    # Four rounds running the brief argued "front IV 23.3% sits below the
    # 30-day, so the payrolls report is not priced" — from an option that
    # settled 28 hours BEFORE the print (panel 2026-08-04→07). This is not
    # a matter of degree: the instrument is dead by then.
    v += _iv_after_expiry(body_txt, state_text)
    # NOT here: flow-sign coherence ("spot buying" against a negative CVD,
    # panel 2026-08-07). Written and removed the same hour: every keyword
    # form of it fired on CORRECT prose — a sentence that reads both sides
    # ("perp CVD +11.3k while spot sold -3.6k") names two directions on
    # purpose. A lint that blocks good briefs is worse than the bug it
    # hunts, so that one stays with the judge and the panel, and says so in
    # the register instead of pretending to be mechanical.
    # 9. footer: lexicon version + state path
    if f"Lexicon v{version}" not in content and f"LEXICON v{version}" not in content:
        v.append(f"[footer] missing lexicon version reference «Lexicon v{version}»")
    if "state.json" not in content and not re.search(r"data/[\w\-]+state\.json", content):
        v.append("[footer] missing state path reference")
    return v, w, version


if __name__ == "__main__":
    args = sys.argv[1:]
    state_text = None
    if "--state" in args:
        i = args.index("--state")
        state_text = open(args[i + 1], encoding="utf-8").read()
        args = args[:i] + args[i + 2:]
    if not args:
        sys.exit("usage: brief_lint.py <file> [--state <state.json>]")
    failed = False
    for path in args:
        errs, warns, version = lint(path, state_text)
        if errs:
            failed = True
            print(f"FAIL {path} ({len(errs)} violation(s), LEXICON v{version}):")
            for x in errs:
                print("  -", x)
        else:
            print(f"PASS {path} (LEXICON v{version})")
        # Advisory lines use a distinct prefix on purpose: the gate's
        # parser (copywriter.run_lint) collects "- " violations only, so
        # a WARN can never re-enter the blocking path by formatting.
        for x in warns:
            print("  ~ WARN", x)
    sys.exit(1 if failed else 0)
