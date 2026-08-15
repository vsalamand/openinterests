"""STAGE 5 — the simulated execution book.

docs/INTRADAY-CYCLE.md stage 5, arbitrated by Vincent on 2026-08-12
(*« Ok pour ta recommandation 1 »*): the agent TAKES the cards stage 4
selected, and cumulative R becomes the day's metric. Zero capital, which
is what CAPITAL-RULES.md already demanded before any euro; the "execution
is a separate app" clause still governs REAL capital.

WHY THIS EXISTS AT ALL
----------------------
Portfolio rules are a lever on R that is INDEPENDENT OF EDGE. Refusing
the third correlated trade of the day changes cumulative R without any
detector changing, and that is measurable from the first day by running
the same flow with and without each rule. On a lab whose families are
all negative, a lever that does not need an edge is the only one
available.

WHAT IT DOES NOT DO
-------------------
It does not decide the thresholds. Every number below that REFUSES
something is Vincent's to set (CLAUDE.md, 2026-08-12: *« si les règles
ou filtres sont trop restrictifs je veux trancher moi-même »*), which is
why they arrive here as `POLICIES` — several complete rule sets applied
in PARALLEL to the same flow, never one chosen in advance. The book
measures what each would have done; the choice comes after the evidence,
from him.

That parallel shape is also the only honest one: with a single live rule
set, "what the cap cost us" is a counterfactual nobody can check. With
every policy scored on the same touches, the cost of each restriction is
an arithmetic difference.
"""
from __future__ import annotations

from datetime import datetime, timezone

#: Rule sets, applied in parallel to the SAME flow. `unlimited` is the
#: reference arm and must never be removed: it is what makes every other
#: policy's cost a subtraction rather than a story.
#:
#: The numbers here are DELIBERATELY not a recommendation. They span a
#: plausible range so the readout can show where R turns, and Vincent
#: sets the live one once the curve exists.
POLICIES = {
    "unlimited": {"max_open": None, "max_per_direction": None,
                  "max_daily_risk_r": None},
    "cap3": {"max_open": 3, "max_per_direction": None,
             "max_daily_risk_r": None},
    "cap2": {"max_open": 2, "max_per_direction": None,
             "max_daily_risk_r": None},
    "one_per_side": {"max_open": None, "max_per_direction": 1,
                     "max_daily_risk_r": None},
    "risk3r": {"max_open": None, "max_per_direction": None,
               "max_daily_risk_r": 3.0},
    # LA PROPOSITION DE VINCENT DU 2026-08-15 : « max 5R toutes
    # positions confondues ». Une carte vaut 1R de risque par
    # construction de son stop, donc « 5R portés en même temps » EST
    # « 5 positions ouvertes » — la règle se dit déjà entièrement avec
    # `max_open`, et la machinerie existait. Ajoutée ici pour être
    # CHIFFRÉE en parallèle ; elle ne devient vive que sur son mot.
    "cap5": {"max_open": 5, "max_per_direction": None,
             "max_daily_risk_r": None},
}

#: LA POLITIQUE VIVE — celle dont le R est celui de l'agent.
#:
#: Vincent, 2026-08-15, en deux temps : d'abord *« Décision arbitrage =
#: sans limite »*, puis, après avoir proposé un plafond de 5R et vu
#: qu'il était déjà exprimable, *« on suit ta recommandation cap5 »*.
#: C'est le niveau auquel une règle mord, donc sa décision et pas celle
#: de l'agent (clause du 2026-08-12) ; l'agent chiffre, il ne choisit
#: pas.
#:
#: CE QUE ÇA VEUT DIRE, CONCRÈTEMENT : l'agent porte au maximum CINQ
#: positions en même temps. Une carte valant 1R de risque par
#: construction de son stop, « max 5R toutes positions confondues » et
#: « 5 positions ouvertes » sont la même règle — et une position qui se
#: ferme rend sa place, contrairement à un budget quotidien.
#:
#: CE QUE ÇA NE VEUT PAS DIRE : que la question est fermée. Les autres
#: politiques continuent de tourner EN PARALLÈLE sur le même flux,
#: `unlimited` en tête comme bras de référence obligatoire — donc « ce
#: que le plafond a coûté » reste une soustraction et jamais une
#: histoire, et le jour où une autre le bat, le chiffre existe déjà.
LIVE_POLICY = "cap5"


def _key(card: dict) -> tuple:
    return (card.get("asset"), card.get("direction"))


class Book:
    """One policy's position book over one day.

    A card is 1R of risk by construction (the project's unit since
    2026-08-07: no euro figure, because no euro moves). So exposure is a
    COUNT, and the daily risk budget is a count too — which is what makes
    this measurable at zero capital rather than a simulation of money.
    """

    def __init__(self, policy: dict):
        self.policy = policy
        self.open: list = []
        self.taken: list = []
        self.refused: list = []
        self.day_risk = 0.0

    def offer(self, card: dict) -> bool:
        """Take the card, or refuse it WITH ITS REASON.

        The reason is the point. A refusal without one is a silent
        capacity loss, and the whole reason stage 5 exists is to price
        what the refusals cost — which is impossible if nobody knows why
        a trade was not taken.
        """
        p = self.policy
        if p["max_open"] is not None and len(self.open) >= p["max_open"]:
            self.refused.append((card, f"livre plein ({p['max_open']})"))
            return False
        if p["max_per_direction"] is not None:
            same = sum(1 for c in self.open if _key(c) == _key(card))
            if same >= p["max_per_direction"]:
                self.refused.append(
                    (card, f"{card.get('asset')} {card.get('direction')} "
                           f"déjà porté ({p['max_per_direction']})"))
                return False
        if p["max_daily_risk_r"] is not None \
                and self.day_risk + 1.0 > p["max_daily_risk_r"]:
            self.refused.append(
                (card, f"budget de risque du jour épuisé "
                       f"({p['max_daily_risk_r']}R)"))
            return False
        self.open.append(card)
        self.taken.append(card)
        self.day_risk += 1.0
        return True

    def close(self, card_id: str) -> None:
        self.open = [c for c in self.open if c.get("card_id") != card_id]

    def exposure_r(self) -> float:
        """Open risk, in R. One card is one unit — never a euro figure."""
        return float(len(self.open))


def replay(cards: list, resolutions: dict) -> dict:
    """Every policy over the same flow, IN TIME. Returns {name: result}.

    `cards` are the SELECTED cards, each carrying its emission `ts`;
    `resolutions` maps card_id -> {"r": float, "ts": int}.

    TIME IS THE POINT, and the first draft of this function got it wrong: it
    offered each card and closed it immediately if it had ever resolved,
    so no card ever blocked another and every cap measured as free. A
    slot is held from emission until resolution — capacity is an OVERLAP
    property, not a sequence one — and a test caught that before any
    number was reported.

    A card that never resolved holds its slot to the end of the flow.
    That is not a modelling convenience: an open position really does
    consume capacity, and releasing it would price the caps too cheaply.
    """
    ordered = sorted(cards, key=lambda c: c.get("ts") or 0)
    out = {}
    for name, policy in POLICIES.items():
        book = Book(policy)
        for card in ordered:
            now = card.get("ts") or 0
            # Free every slot whose card resolved at or before this
            # moment — and only those.
            for held in list(book.open):
                done = resolutions.get(held.get("card_id"))
                if done and (done.get("ts") or 0) <= now:
                    book.close(held.get("card_id"))
            book.offer(card)
        taken_r = sum((resolutions.get(c.get("card_id")) or {}).get("r", 0.0)
                      for c in book.taken)
        missed_r = sum((resolutions.get(c.get("card_id")) or {}).get("r", 0.0)
                       for c, _ in book.refused)
        out[name] = {
            "taken": len(book.taken), "refused": len(book.refused),
            "cumulative_r": taken_r,
            # What the rule COST: the R of the trades it refused. Positive
            # means the refusals would have made money — the restriction
            # is expensive. This is the number that goes to Vincent.
            "refused_r": missed_r,
            "reasons": [reason for _, reason in book.refused],
        }
    return out


def _epoch(ts) -> int:
    """An ISO instant as seconds, or 0 when the row does not carry one.

    The book compares instants, so it must hold ONE type. Rows arriving
    from the journal carry ISO strings and the unit tests carry small
    integers; normalising here keeps `replay` from comparing a string to
    an int at the first badly-stamped card.
    """
    if isinstance(ts, (int, float)):
        return int(ts)
    if not isinstance(ts, str) or not ts:
        return 0
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%MZ", "%Y-%m-%d"):
        try:
            return int(datetime.strptime(ts, fmt)
                       .replace(tzinfo=timezone.utc).timestamp())
        except ValueError:
            continue
    return 0


def flow(rows: list, arm: str) -> tuple:
    """`(cards, resolutions)` for one arm, from the R-chain's own rows.

    An ADAPTER, deliberately: `r_attribution.load_rows` is the single
    journal parser and this reshapes what it already produced. A second
    walk over the same file to recover timestamps would be the twin that
    drifts.

    Only RESOLVED cards reach here, because the journal row IS a
    resolution — so the book replayed this way never sees a still-open
    card. That understates what the caps cost (an open position holds
    capacity too), and the understatement is the safe direction: it can
    only make a restriction look CHEAPER than it was, never dearer.
    """
    cards, resolutions = [], {}
    for row in rows:
        if row.get("arm") != arm:
            continue
        cid = row.get("card_id")
        if not cid:
            continue
        cards.append({"card_id": cid, "asset": row.get("asset"),
                      "direction": row.get("direction"),
                      "ts": _epoch(row.get("created_at"))})
        resolutions[cid] = {"r": float(row.get("r") or 0.0),
                            "ts": _epoch(row.get("res_ts"))}
    return cards, resolutions


def render(result: dict) -> str:
    out = ["# Étape 5 — ce que chaque règle de portefeuille aurait fait",
           "",
           "Toutes les politiques tournent EN PARALLÈLE sur le même flux. "
           "`unlimited` est le bras de référence : sans lui, « ce que le "
           "plafond a coûté » serait un contrefactuel invérifiable.",
           "",
           "| politique | pris | refusés | R cumulé | R refusé |",
           "|---|---|---|---|---|"]
    for name in POLICIES:
        r = result.get(name)
        if not r:
            continue
        live = " ← **VIVE**" if name == LIVE_POLICY else ""
        out.append(f"| `{name}`{live} | {r['taken']} | {r['refused']} | "
                   f"{r['cumulative_r']:+.2f}R | {r['refused_r']:+.2f}R |")
    out.append("")
    out.append(f"La politique VIVE est `{LIVE_POLICY}` — Vincent, "
               "2026-08-15. L'agent porte au maximum CINQ positions en "
               "même temps ; une position fermée rend sa place. "
               "`unlimited` reste le bras de référence, donc ce que le "
               "plafond coûte se lit par soustraction.")
    out.append("")
    out.append("**`R refusé` positif = la règle a coûté de l'argent.** "
               "C'est le seul chiffre qui doit décider d'un plafond, et "
               "il n'appartient pas à l'agent : le niveau auquel une "
               "règle mord se tranche par Vincent (CLAUDE.md, 2026-08-12). "
               "Les quatre autres politiques continuent de tourner en "
               "parallèle, donc le jour où l'une bat la vive, le chiffre "
               "existe déjà — la décision est réversible sans rien avoir "
               "perdu.")
    return "\n".join(out) + "\n"
