"""THE EIGHT PAPER MESSAGES — English, rendered from the model, nothing else.

Pure: values already read become text. The approval service renders the
signal card (initial, confirmation and final screens) through
`machine/l4/rendering.py`, which calls `card` for any fiche whose network is
`paper`; the pilot sends the event messages. Both print numbers through the
display helpers of `model`, so a value reads the same in Telegram and on the
dashboard.

The catalogue: 1 signal card · 2 position opened · 3 closed · 4 rejected
(optional reason) · 5 expired · 6 invalidated · 7 status unknown · 8 system
paused. Every message starts with PAPER; a test signal says TEST as well.
"""
from __future__ import annotations

import re
from html import escape

from openinterests.simulation.engine import stop_price
from .model import (CONFIRM_S, DEMO, DISPLAY, EMA_FAST, EMA_SLOW, MARKET, MINUS,
                    REASONS, RULE, SIDES, STOP, TARGET, TIME, WON, D, fmt_cash,
                    fmt_int, fmt_r, fmt_size, fmt_usd, label, local_time,
                    parse_utc, signal_number, usd)

#: HOW THE TARGET TRAVELS IN THE SEALED FICHE. `objective` is written by
#: `derive.fiche_of` in exactly this shape when the driver has a take profit,
#: and holds the plain sentence of a version without one. Reading it back is
#: what keeps the fiche's closed whitelist untouched.
CIBLE = re.compile(r"^(?:take profit|target) (?P<px>[0-9.]+) \((?P<r>[0-9.]+) R\)")

#: LE PRIX DE RÉFÉRENCE, RELU DANS `reason`. La liste blanche de la fiche
#: est fermée (`l4/intention.py`, « tout champ hors liste est un refus ») :
#: le prix ne s'y ajoute pas. Il y est déjà, écrit par `signal_reason` et
#: `test_reason`, et on le relit — le même procédé que pour la cible.
CLOTURE = re.compile(r"1h close (?P<px>[\d\u202f\u00a0 ]+)$")

#: THE STATE DOMINATES EVERY SCREEN (Vincent, 2026-09-24). A message opens
#: with one word — what this signal IS right now — and the rest follows in
#: single facts. No sentence explains the screen.
#:
#: PLUS AUCUN MOT DE CONTEXTE (Vincent, 2026-09-24) : « PREVIEW » a quitté
#: le dashboard, puis les cartes. Que rien ne soit réel — aucun ordre,
#: aucune clé, aucun capital — n'est plus écrit dans l'interface : cela
#: vit dans les journaux, dans la fiche scellée (`account`, `order_type`,
#: `funded_capital`) et dans le contrat.
A_APPROUVER, A_CONFIRMER = "TO APPROVE", "TO CONFIRM"
APPROUVE, OUVERT, FERME, NON_PRIS = "APPROVED", "OPEN", "CLOSED", "NOT TAKEN"

#: HOW A RESULT IS QUALIFIED, in the three words of the Journal (Vincent,
#: 2026-09-24): a running position carries a CURRENT result, a closed trade
#: a FINAL one, and a signal nobody took a SIMULATED one, which is never a
#: P&L of yours.
COURANT, FINAL, SIMULE = "current", "final", "simulated"

#: WHEN AN APPROVED SIGNAL OPENS (Vincent, 2026-09-24): in plain time, not
#: in the vocabulary of the machine. The pilot runs every minute
#: (`openinterests-paper.timer`, `OnCalendar=*:*:10`), so an approval is
#: acted on within a minute. When the market gives no closed candle, nothing
#: opens and the pilot says so on its own screen (`status_unknown`).
#:
#: TEXTE PROVISOIRE — LE PRODUIT EST MAINNET (Vincent, 2026-09-24, §0 du
#: contrat produit) : cette phrase décrit le cycle du banc d'essai. Elle
#: tient jusqu'à ce que le contrat mainnet dise si l'on envoie un ordre
#: market ou limit et quels états réels sont montrés entre la décision et
#: l'exécution. Aucun texte d'ici ne dit « filled » d'un ordre non envoyé,
#: et aucune position ne se déclare ouverte sur la foi d'un timer : ce qui
#: ouvre une position est un fait observé — le prix lu par le moteur.
OPENS = "Opening in about a minute."
NOT_DURABLE = "Not established as durable yet. Nothing is open."
#: A SPECIALIST'S APPROVAL IS A DECISION, NOT AN OPENING (contract MVP 2 §5):
#: the price is checked against the plan at the next run of the pilot.
FOLLOWS = "Decided. In progress within a minute if the price is still in the entry zone."
FOLLOWS_DEMO = "Decided. The demonstration starts from its setup close within a minute."

#: L'ÉTAT, PAS L'EXPLICATION DE LA SIMULATION (Vincent, 2026-09-24) : une
#: fin sans décision dit ce qui s'est passé, en une ligne. Que le signal
#: continue d'être simulé se lit dans le journal, pas ici.
NO_POSITION = "No position opened."

#: THE FOUR REPLIES TO A PRESS (`answerCallbackQuery`, 200 characters max).
#: They say what has happened, never what has been decided: the durable
#: state is the message itself. `RECEIVED` is answered BEFORE the write —
#: an honest « received, working on it » (Vincent, 2026-09-23).
RECEIVED = "Received — recording your decision…"
WINDOW_CLOSED = ("The 60 s confirmation window closed. Nothing was decided; "
                 "the card is back — press Approve again.")
NOT_WRITTEN = ("⚠ NOT RECORDED — nothing was decided and nothing is open. "
               "The approval service could not write the decision. Press "
               "Approve again, or check the service.")

#: The prefix of an `exposure_after` that carries no other open position.
NO_EXPOSURE = "none"
TEST_PREFIX = "TEST"
_SIDE = {"buy": 1, "sell": -1}


def received_approve(until_ts) -> str:
    """The reply to the first press: what it did, and the exact deadline."""
    return (f"Approve received — nothing decided yet. Confirm before "
            f"{local_time(until_ts, seconds=True)}.")


def _paper(test: bool) -> str:
    return "PAPER · TEST" if test else "PAPER"


def signal_reason(side: int, close) -> str:
    """The `reason` of a fiche born from an EMA cross."""
    sens = "above" if side == 1 else "below"
    return (f"EMA {EMA_FAST} crossed {sens} EMA {EMA_SLOW} · 1h close "
            f"{fmt_int(close)}")


def test_reason(close) -> str:
    return f"{TEST_PREFIX} — injected signal · last 1h close {fmt_int(close)}"


# -- the shapes every message is made of ---------------------------------------

def esc(valeur) -> str:
    """Any interpolated value, safe in an HTML message. Telegram refuses a
    message whose `<` is not escaped, and the message never arrives."""
    return escape(str(valeur), quote=False)


def _b(texte) -> str:
    return f"<b>{esc(texte)}</b>"


def _tete(etat: str, sig_label: str, quand: str = "", *, demo: bool = False) -> str:
    """The first line: the STATE, which signal, then when. Nothing else.
    A demonstration says so first (contract MVP 2 §8)."""
    return _b(("DEMO · " if demo else "") + f"{etat} · {sig_label}"
              + (f" · {quand}" if quand else ""))


def _demo_fiche(proposee) -> bool:
    return proposee.get("network") == DEMO


def _demo_sig(sig) -> bool:
    return sig.get("source") == DEMO


def _marche(side: int, strategie: bool = False) -> str:
    """The second line: the market and the side, and on a proposal the
    strategy that produced it. Nothing else."""
    return (f"{MARKET} · {SIDES[side]}"
            + (f" · EMA {EMA_FAST}/{EMA_SLOW} (1h)" if strategie else ""))


def _lien(url, sig, *, label_lien: str = "View position ›") -> str:
    """The page of this very trade, behind a plain call to action.

    UN CTA, PAS UNE CONDITION DE RÉSEAU (Vincent, 2026-09-24) : « same
    Wi-Fi » décrivait le tunnel, pas la destination. Le lien dit où il mène.
    """
    numero = sig.get("n") or str(sig.get("label", "")).lstrip("#")
    if not url or not numero:
        return ""
    #: UNE LIGNE VIDE AVANT LE LIEN : il se collait à la dernière puce.
    return (f'\n\n<a href="{esc(str(url).rstrip("/"))}/trade-{int(numero)}.html">'
            f'{esc(label_lien)}</a>')


# -- 1 · the signal card (the approval service renders it) -------------------

def target_of(proposee: dict) -> tuple:
    """`(target price, target in R)` of a fiche, or `(None, None)` when its
    driver version has no take profit."""
    lu = CIBLE.match(str(proposee.get("objective", "")))
    return (D(lu.group("px")), D(lu.group("r"))) if lu else (None, None)


def price_of(proposee: dict) -> str:
    """The market price the card was built on, read back from `reason`."""
    lu = CLOTURE.search(str(proposee.get("reason", "")))
    return lu.group("px").strip() if lu else ""


def _puces(proposee: dict) -> list:
    """The plan, one bullet per figure: the price it starts from, then
    entry, stop, take profit and size. Nothing that can be deduced from
    those figures (Vincent, 2026-09-24): no ratio, no cumulative risk."""
    side = _SIDE[proposee["side"]]
    fill = D(str(proposee["limit_px"]))
    quantite = D(str(proposee["quantity"]))
    risque = D(proposee["risk_to_stop"])
    cible, cible_r = target_of(proposee)
    prix = price_of(proposee)
    puces = [f"• Current price: {prix} (1h close)"] if prix else []
    puces += [f"• Entry: {fmt_int(fill)} (estimated)",
              f"• Stop: {fmt_int(stop_price(fill, side))} · "
              f"{fmt_usd(-risque)} (1 R)"]
    if cible is not None:
        gain = usd(quantite * abs(cible - fill))
        puces.append(f"• Take profit: {fmt_int(cible)} · {fmt_usd(gain)} "
                     f"({cible_r.normalize()} R)")
    puces.append(f"• Size: {fmt_size(quantite)} BTC "
                 f"(≈{fmt_cash(D(str(proposee['notional_estimate'])), 0)})")
    return puces


# -- a specialist's card (contract MVP 2 §5) ----------------------------------

#: The stop level, read back from `stop_rule` the way `CIBLE` reads the target.
STOP_LU = re.compile(r"^(?P<px>[0-9.]+) · ")
#: ADDENDUM 1 §7: a trade the test bench follows is IN PROGRESS, then ENDED;
#: « Opened » is said only after an observed opening.
SUIVI, TERMINE, REFUSE = "IN PROGRESS", "ENDED", "REFUSED"


def cause_of(sig: dict, engine_kind: str) -> str:
    """The words THE SIGNAL'S FAMILY gives this exit, for this side."""
    from openinterests.specialists import families
    from openinterests.specialists.family import exit_text
    return exit_text(families.get(sig["driver"]["family"]), engine_kind, sig["side"])


def specialist_of(proposee: dict) -> "tuple | None":
    """`(name line, Why-now lines)` of a specialist's fiche, or `None` for an
    EMA fiche, whose `reason` is a single line. The Why-now lines are the
    family's own sentences; an empty line is dropped."""
    lignes = str(proposee.get("reason", "")).split("\n")
    if len(lignes) < 3:
        return None
    return lignes[0], [x for x in lignes[1:] if x.strip()]


def _nom(tete: str) -> str:
    """`Value pullback · BTC · v2` → `Value pullback · BTC`: the version is
    in the journal and the detail, not in the card's market line."""
    return tete.rsplit(" · v", 1)[0]


#: The entry zone, read back from `objective` like the target.
ZONE = re.compile(r"entry zone (?P<lo>[0-9.]+)–(?P<hi>[0-9.]+)")
#: A demonstration's historical setup instant, read back the same way.
SETUP = re.compile(r"setup (?P<ts>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)")


def _plan_block(entree, stop, perte, cible, gain, ratio, taille, notionnel) -> str:
    """THE PLAN, in Telegram's one monospace block (mandate §1, Messages):
    the loss at the stop is marked ≈ — fees and slippage come on top."""
    lignes = [f"Entry   ≈ {fmt_int(entree)}",
              f"Stop      {fmt_int(stop)}   ≈ {fmt_usd(-D(perte))}",
              f"Target    {fmt_int(cible)}   {fmt_usd(gain)}",
              f"Ratio     {D(ratio).normalize()}",
              f"Size      {fmt_size(taille)} BTC ≈ {fmt_cash(D(str(notionnel)), 0)}"]
    return "<pre>" + esc("\n".join(lignes)) + "</pre>"


def _setup_of(ts) -> str:
    """A demonstration states the date of its historical setup apart from
    the message's own time (mandate §1, Messages)."""
    return esc(f"Setup of {local_time(ts, True)}")


def _card_agent(proposee: dict, note, specialiste) -> str:
    tete, pourquoi = specialiste
    side = _SIDE[proposee["side"]]
    fill = D(str(proposee["limit_px"]))
    quantite = D(str(proposee["quantity"]))
    stop = STOP_LU.match(proposee["stop_rule"]).group("px")
    cible, _r = target_of(proposee)
    gain = usd(quantite * abs(cible - fill))
    numero = signal_number(proposee["intention_id"])
    demo = _demo_fiche(proposee)
    #: A DEMONSTRATION CARD CARRIES ITS VERSION and its historical setup.
    nom = tete if demo else _nom(tete)
    setup = SETUP.search(str(proposee.get("objective", "")))
    date = [_setup_of(parse_utc(setup.group("ts")))] if demo and setup else []
    #: A PREVIEW (signal 0) HAS NO NUMBER: nothing was sent, nothing counted.
    tete_carte = (_tete(A_APPROUVER, label(numero), demo=demo) if numero else
                  _b(("DEMO · " if demo else "") + A_APPROUVER))
    lignes = ([note, ""] if note else []) + [
        tete_carte,
        esc(f"{MARKET} · {SIDES[side]} · {nom}"), *date, "",
        _b("Why now"), *[esc(x) for x in pourquoi], "",
        _plan_block(fill, stop, proposee["risk_to_stop"], cible, gain,
                    ratio_of(proposee), quantite, proposee["notional_estimate"])]
    zone = ZONE.search(str(proposee.get("objective", "")))
    limite = local_time(parse_utc(proposee["not_after"]))
    #: THE CARD'S VALIDITY, never merged with the trade's invalidation (in
    #: Why now) nor with the protective stop (in the plan).
    validite = (f"Card valid until {limite} while BTC stays between "
                f"{fmt_int(zone.group('lo'))} and {fmt_int(zone.group('hi'))}."
                if zone else f"Card valid until {limite}.")
    lignes += ["", f"<i>{esc(validite)}</i>"]
    return "\n".join(lignes)


def ratio_of(proposee: dict) -> D:
    """A specialist's planned ratio at the estimated entry: the one base the
    rule, the card, the entry zone and the replay share."""
    fill = D(str(proposee["limit_px"]))
    stop = D(STOP_LU.match(proposee["stop_rule"]).group("px"))
    cible, _r = target_of(proposee)
    return (abs(cible - fill) / abs(fill - stop)).quantize(D("0.01"))


def card_over(sig: dict, etat: str, ts, reason: str = None) -> str:
    """An expired or invalidated card, replaced by its state and its one
    reason: nothing of the proposal stays under it."""
    lignes = [_tete(etat, sig["label"], local_time(ts), demo=_demo_sig(sig)),
              _marche_sig(sig)]
    if reason:
        lignes += ["", esc(f"{reason[0].upper()}{reason[1:]}.")]
    return "\n".join(lignes)


def _marche_sig(sig) -> str:
    return esc(f"{MARKET} · {SIDES[sig['side']]} · {sig['driver']['display']}")


def _ratio(rec) -> D:
    return (D(rec["target_gain_gross"]) / D(rec["stop_loss_gross"])).quantize(D("0.01"))


def followed(sig: dict, *, url=None) -> str:
    """IN PROGRESS (a demonstration: SCENARIO IN PROGRESS), with the same
    plan block as the card, at the price actually followed."""
    rec = sig["recorded"]
    demo = _demo_sig(sig)
    etat = "SCENARIO IN PROGRESS" if demo else SUIVI
    lignes = [_tete(etat, sig["label"], local_time(sig["decided_at"]), demo=demo),
              _marche_sig(sig)]
    if demo:
        lignes.append(_setup_of(sig["t_signal"]))
    lignes += ["", _plan_block(rec["fill"], rec["stop"], rec["stop_loss_gross"],
                               rec["target"], rec["target_gain_gross"], _ratio(rec),
                               rec["size"], rec["notional"])]
    return "\n".join(lignes) + _lien(url, sig)


def ended(sig: dict, *, url=None) -> str:
    """ENDED · <cause> (a demonstration: SCENARIO ENDED · <cause>)."""
    rec = sig["recorded"]
    demo = _demo_sig(sig)
    cause = cause_of(sig, rec["exit_kind"])
    etat = f"{'SCENARIO ENDED' if demo else TERMINE} · {cause}"
    lignes = [_tete(etat, sig["label"], demo=demo), _marche_sig(sig)]
    if demo:
        lignes.append(_setup_of(sig["t_signal"]))
    if rec["net"] is None:
        resultat = "Result: pending — fee rate or funding not recorded yet"
    else:
        resultat = f"Result: {fmt_usd(rec['net'])} ({fmt_r(rec['r'])})"
    lignes += ["", esc(resultat),
               esc(f"{cause} at {fmt_int(rec['exit'])} · "
                   f"{local_time(rec['exit_ts'], seconds=True)} · held {_held(rec['held_s'])}")]
    return "\n".join(lignes) + _lien(url, sig, label_lien="View trade ›")


def refused(sig: dict) -> str:
    """REFUSED at the second press: one short reason, nothing followed."""
    raison = str(sig["not_consumed"] or "not followed")
    return "\n".join([_tete(REFUSE, sig["label"], local_time(sig["decided_at"]),
                             demo=_demo_sig(sig)),
                       _marche_sig(sig), "",
                       esc(f"{raison[0].upper()}{raison[1:]}. Nothing followed.")])


def card(proposee: dict, *, note: str = None) -> str:
    """The card of a paper fiche, from its sealed fields only."""
    specialiste = specialist_of(proposee)
    if specialiste is not None:
        return _card_agent(proposee, note, specialiste)
    side = _SIDE[proposee["side"]]
    numero = label(signal_number(proposee["intention_id"]))
    cible, _r = target_of(proposee)
    #: LA SORTIE FAIT PARTIE DU PLAN (Vincent, 2026-09-24) : le croisement
    #: inverse ne se déduit ni de l'entrée, ni du stop, ni de la cible. Une
    #: ligne, sur la proposition seulement — aucun autre état ne la répète.
    sortie = ("target · stop · opposite EMA cross" if cible is not None
              else "stop · opposite EMA cross")
    #: LA PREMIÈRE CARTE NE PORTE QUE LE PLAN (Vincent, 2026-09-24) : le
    #: ratio se déduit des deux montants, et le risque cumulé appartient à
    #: l'écran où la décision se confirme — il n'y est pas retiré.
    puces = [esc(p) for p in _puces(proposee)]
    lignes = ([note, ""] if note else []) + [
        _tete(A_APPROUVER, numero), _marche(side, strategie=True), "",
        *puces, f"Exit: {esc(sortie)}"]
    lignes += ["", f"⏰ Approve by "
                   f"{_b(local_time(parse_utc(proposee['not_after'])))}."]
    return "\n".join(lignes)


def confirmation(proposee: dict, *, until_ts=None) -> str:
    """The second screen: what this decision costs and pays, the exposure it
    adds to, and the exact second the 60 s window closes."""
    side = _SIDE[proposee["side"]]
    numero = label(signal_number(proposee["intention_id"]))
    fill = D(str(proposee["limit_px"]))
    quantite = D(str(proposee["quantity"]))
    cible, cible_r = target_of(proposee)
    puces = [f"• Loss at stop: {fmt_usd(-D(proposee['risk_to_stop']))} (1 R)"]
    if cible is not None:
        gain = usd(quantite * abs(cible - fill))
        ratio = ratio_of(proposee) if specialist_of(proposee) else cible_r
        puces.append(f"• Gain at target: {fmt_usd(gain)} "
                     f"({ratio.normalize()} R)")
    expo = str(proposee["exposure_after"])
    if not expo.startswith(NO_EXPOSURE):
        puces.append(f"• {expo}")
    lignes = [_tete(A_CONFIRMER, numero, demo=_demo_fiche(proposee)), _marche(side), "",
              *[esc(p) for p in puces]]
    limite = (local_time(until_ts, seconds=True) if until_ts is not None
              else f"{CONFIRM_S} s")
    rien = ("Nothing is followed" if specialist_of(proposee) else "Nothing is open")
    lignes += ["", f"⏰ Confirm by {_b(limite)}.", esc(f"{rien} for {numero} yet.")]
    return "\n".join(lignes)


def decided(proposee: dict, *, approved: bool, durable: bool, at_ts=None) -> str:
    """The acknowledgement: short, and true — an approval is not a position."""
    numero = label(signal_number(proposee["intention_id"]))
    side = _SIDE[proposee["side"]]
    quand = local_time(at_ts, seconds=True) if at_ts is not None else ""
    if not durable:
        return _tete("NOT RECORDED", numero, quand) + "\n" + esc(NOT_DURABLE)
    if approved:
        suite = (FOLLOWS_DEMO if _demo_fiche(proposee) else
                 FOLLOWS if specialist_of(proposee) else OPENS)
        return "\n".join([_tete(APPROUVE, numero, quand, demo=_demo_fiche(proposee)),
                           _marche(side), "", esc(suite)])
    return "\n".join([_tete(NON_PRIS, numero, quand), _marche(side), "",
                       esc(f"Rejected. {NO_POSITION}")])


def card_note_expired(ts) -> str:
    return _b(f"{NON_PRIS} · expired {local_time(ts)}")


def card_note_invalidated(ts) -> str:
    return _b(f"{NON_PRIS} · invalidated {local_time(ts)}")


# -- 2 to 8 · the event messages (the pilot sends them) ------------------------

def opened(sig: dict, *, next_decision_ts: int, url=None) -> str:
    """The position, and its plan. Nothing about the rest of the book."""
    rec = sig["recorded"]
    side = sig["side"]
    puces = [f"• Entry: {fmt_int(rec['fill'])}",
             f"• Stop: {fmt_int(rec['stop'])} · "
             f"{fmt_usd(-D(rec['stop_loss_gross']))} (1 R)"]
    if rec.get("target") is not None:
        cible_r = D(rec["target_r"])
        puces.append(f"• Take profit: {fmt_int(rec['target'])} · "
                     f"{fmt_usd(rec['target_gain_gross'])} "
                     f"({cible_r.normalize()} R)")
    puces.append(f"• Size: {fmt_size(rec['size'])} BTC "
                 f"(≈{fmt_cash(rec['notional'], 0)})")
    #: NI LE NOMBRE DE POSITIONS, NI LA PERTE CUMULÉE (Vincent,
    #: 2026-09-24) : la position ouverte parle d'elle-même.
    return "\n".join([_tete(OUVERT, sig["label"]), _marche(side), "",
                       *[esc(p) for p in puces]]) + _lien(url, sig)


def _held(seconds: int) -> str:
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} min"
    return f"{round(seconds / 3600)} h"


#: What closed a trade, in plain words.
CAUSES = {TARGET: "take profit", STOP: "stop", "exit rule": "opposite EMA cross"}


#: L'ISSUE, EN UN COUP D'ŒIL (Vincent, 2026-09-24) : une pastille de
#: couleur et un mot, à la place d'un état — « CLOSED » n'apprenait rien
#: qu'un résultat final ne dise déjà.
WON_MARK, LOST_MARK = "🟢 WON", "🔴 LOST"


def closed(sig: dict, *, url=None) -> str:
    """A close speaks for its own position, and for nothing else.

    Its four lines: what it gave in dollars, the same in R, where and when
    it went out, how long it was held. No state word, no qualifier, and
    nothing about the rest of the book (Vincent, 2026-09-24).
    """
    rec = sig["recorded"]
    gagne = sig.get("result") == WON
    #: `capitalize()` abaisserait le reste et rendrait « Opposite ema
    #: cross » : seule la première lettre monte.
    motif = CAUSES[rec["exit_kind"]]
    sortie = f"{motif[0].upper()}{motif[1:]} at {fmt_int(rec['exit'])}"
    if rec["net"] is None:
        puces = ["• Result: pending — fee rate or funding not recorded yet"]
    else:
        puces = [f"• Result: {fmt_usd(rec['net'])}", f"• {fmt_r(rec['r'])}"]
    puces.append(f"• {sortie}")
    #: L'HEURE DE CLÔTURE A SA LIGNE (Vincent, 2026-09-24) : elle se
    #: collait au motif, et c'est un fait à part — quand la position a été
    #: fermée, et de quel côté elle l'était.
    if rec.get("exit_ts"):
        puces.append(f"• Closed {SIDES[sig['side']]} at "
                     f"{local_time(rec['exit_ts'], seconds=True)}")
    puces.append(f"• Held: {_held(rec['held_s'])}")
    tete = _tete(f"{WON_MARK if gagne else LOST_MARK}", sig["label"])
    return "\n".join([tete, _marche(sig["side"]), "",
                       *[esc(p) for p in puces]]
                      ) + _lien(url, sig, label_lien="View trade ›")


def rejected_prompt(sig: dict) -> str:
    return "\n".join([
        _tete(NON_PRIS, sig["label"]),
        esc("Rejected. Why? (optional) — it never changes the strategy or "
            "its simulated outcome.")])


def rejected_with_reason(sig_label: str, reason: str, *, test: bool) -> str:
    return "\n".join([_tete(NON_PRIS, sig_label),
                       esc(f"Rejected · {reason}.")])


def reason_keyboard(nonce: str) -> dict:
    boutons = [{"text": motif, "callback_data": f"m:{nonce}:{k}"}
               for k, motif in enumerate(REASONS)]
    return {"inline_keyboard": [boutons[i:i + 2] for i in range(0, len(boutons), 2)]}


def expired(sig: dict) -> str:
    return "\n".join([
        _tete(NON_PRIS, sig["label"], f"expired {local_time(sig['decided_at'])}"),
        esc(NO_POSITION)])


def invalidated(sig: dict) -> str:
    raison = sig.get("invalid_reason")
    corps = (f"{raison[0].upper()}{raison[1:]}." if raison
             else "The opposite cross came first.")
    return "\n".join([
        _tete(NON_PRIS, sig["label"], "invalidated"),
        esc(f"{corps} {NO_POSITION}")])


def status_unknown(*, streak: int, positions: list, next_attempt_ts: int) -> str:
    noms = ", ".join(p["label"] for p in positions)
    tete = _b(f"NO PRICE DATA{(' · ' + noms) if noms else ''}")
    corps = ("Positions and stops kept, nothing closed." if positions
             else "No new signal until data returns.")
    return "\n".join([tete, esc(f"No closed candle for {streak} decisions. "
                                 f"{corps}"),
                       f"Next attempt {_b(local_time(next_attempt_ts))}."])


def paused(*, reason: str) -> str:
    return "\n".join([
        _b("PAUSED"), esc(f"{reason}."),
        esc("No proposal and no simulation until the maintainer repairs it. "
            "Positions are neither evaluated nor closed.")])
