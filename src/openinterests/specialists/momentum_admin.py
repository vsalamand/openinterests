"""THE ADMIN'S MOMENTUM BREAKOUT SECTION — reference capital and declared
execution. Mandate §3 (capital entered here, no default) and §7 (the
execution, declared in the Journal fiche's link).

A plan approved in Telegram waits for its execution. Time, entry price and
size are SUGGESTED from the plan; they become a declared execution only on
an explicit confirmation, after a review page that shows the risk actually
taken at the stop, computed from the declared entry and size — never
assumed equal to the plan's 0.75 %. Every write goes through the fiche
store's locked update; every POST carries the admin's token (checked by
`Admin.post` before it reaches here).
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from html import escape
from zoneinfo import ZoneInfo

from openinterests.research.momentum_breakout import record

PARIS = ZoneInfo("Europe/Paris")
CENT = Decimal("0.01")


def h(x) -> str:
    return escape(str(x), quote=True)


def paris_text(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, PARIS).strftime("%a %-d %b, %H:%M")


def field_time(ms: int) -> str:
    """The form's time: YYYY-MM-DD HH:MM, Paris."""
    return datetime.fromtimestamp(ms / 1000, PARIS).strftime("%Y-%m-%d %H:%M")


class Refused(ValueError):
    """A declaration or a capital that cannot be recorded, with its reason."""


def awaiting(fiche) -> bool:
    return (fiche["decision"]["choice"] == "approved"
            and fiche["execution"]["state"] == "not entered")


def parse_declaration(fiche, at_text: str, price_text: str, size_text: str, *,
                      now_ms: int) -> dict:
    """The declared values, checked; `Refused` with the reason otherwise."""
    try:
        local = datetime.strptime(at_text.strip(), "%Y-%m-%d %H:%M").replace(tzinfo=PARIS)
    except ValueError:
        raise Refused("The time must read YYYY-MM-DD HH:MM, Paris time.") from None
    at_ms = int(local.timestamp() * 1000)
    if at_ms > now_ms:
        raise Refused("The time is in the future.")
    #: THE FORM READS THE MINUTE: an execution in the plan's own minute is
    #: declared as that minute, which begins before the issuance instant.
    if at_ms < record.ms(fiche["scan_at"]) // 60_000 * 60_000:
        raise Refused("The time is before the plan was issued.")
    try:
        price, size = Decimal(price_text.strip()), Decimal(size_text.strip())
    except InvalidOperation:
        raise Refused("The entry price and the size must be numbers.") from None
    if not size.is_finite() or size <= 0:
        raise Refused("The size must be a positive number.")
    stop = Decimal(fiche["initial_stop"])
    if not price.is_finite() or price <= stop:
        raise Refused(f"The declared entry must be above the stop ({fiche['initial_stop']}).")
    risk = ((price - stop) * size).quantize(CENT)
    pct = (risk / Decimal(fiche["reference_capital_usd"]) * 100).quantize(CENT)
    return {"at_ms": at_ms, "entry_price": str(price), "size": str(size),
            "risk_taken_usd": str(risk), "risk_taken_pct": str(pct)}


def declare(store, plan_id: str, values: dict, *, now_ms: int) -> dict:
    """Record the confirmed execution under the fiche's lock."""
    def change(fiche):
        if not awaiting(fiche):
            raise Refused("This plan has no execution to declare.")
        at = record.iso(values["at_ms"])
        fiche["execution"] = dict(
            fiche["execution"], state="declared",
            declared={"at": at, "entry_price": values["entry_price"], "size": values["size"],
                      "confirmed_at": record.iso(now_ms), "venue": record.EXECUTION_VENUE},
            risk_taken_usd=values["risk_taken_usd"], risk_taken_pct=values["risk_taken_pct"])
        fiche["events"] = fiche["events"] + [{
            "kind": "execution_declared", "at": record.iso(now_ms),
            "detail": f"{values['entry_price']} × {values['size']} at {at}"}]
        if fiche["trade_result"] is None and record.measured(fiche):
            fiche["trade_result"] = {
                "state": "open", "exit": None, "gross_r": None, "fees_usd": None,
                "funding_usd": None, "net_usd": None, "final_r_net": None, "missing": [],
                "incomplete_from": None, "incomplete_reason": None}
        return fiche
    return store.update(plan_id, change)


class MomentumSection:
    """GET /momentum, /momentum/<id>/declare; POST /momentum/capital,
    /momentum/<id>/review, /momentum/<id>/confirm."""

    def __init__(self, admin, root):
        self.admin, self.root = admin, root
        self.store = record.Store(root) if root else None

    # -- pages -----------------------------------------------------------------

    def home(self, message=None, erreur=None) -> str:
        a = self.admin
        if self.root is None:
            return a.page("Momentum Breakout", '<p class="muted">Momentum Breakout is not '
                                               'installed on this machine.</p>')
        capital = record.read_capital(self.root)
        if capital:
            current = (f'<p>Reference capital: <b>${Decimal(capital["reference_usd"]):,.0f}'
                       f'</b>, set {h(paris_text(record.ms(capital["set_at"])))}. Each plan '
                       f'freezes the value it was issued with.</p>')
        else:
            current = ('<p><b>No reference capital.</b> Until one is entered, no priced plan '
                       'is issued.</p>')
        form = a.form("/momentum/capital",
                      '<label for="capital">Reference capital (US dollars)</label>'
                      '<input id="capital" name="capital" value="" inputmode="decimal">',
                      "Save the reference capital")
        waiting = [f for f in self.store.all() if awaiting(f)]
        rows = "".join(
            f'<tr><td>{h(f["instrument"])}</td><td>approved '
            f'{h(paris_text(record.ms(f["decision"]["at"])))}</td>'
            f'<td><a href="/momentum/{h(f["plan_id"])}/declare">Declare execution ›</a></td></tr>'
            for f in waiting)
        plans = (f'<table>{rows}</table>' if rows
                 else '<p class="muted">No approved plan waits for its execution.</p>')
        return a.page("Momentum Breakout",
                      f'<h2>Reference capital</h2><div class="card">{current}{form}</div>'
                      f'<h2>Executions to declare</h2><div class="card">{plans}</div>',
                      message, erreur)

    def declare_form(self, fiche, values=None, erreur=None) -> str:
        a = self.admin
        s = fiche["execution"]["suggested"]
        v = values or {"at": field_time(record.ms(s["at"])), "entry_price": s["entry_price"],
                       "size": s["size"]}
        champs = (f'<p class="help">Suggested from the plan — not an execution until you '
                  f'confirm. Correct what differs from what was executed.</p>'
                  f'<label for="at">Time (Paris)</label>'
                  f'<input id="at" name="at" value="{h(v["at"])}">'
                  f'<label for="entry_price">Entry price</label>'
                  f'<input id="entry_price" name="entry_price" value="{h(v["entry_price"])}" '
                  f'inputmode="decimal">'
                  f'<label for="size">Size ({h(fiche["instrument"])})</label>'
                  f'<input id="size" name="size" value="{h(v["size"])}" inputmode="decimal">')
        corps = (f'<div class="card"><p>{h(fiche["instrument"])} LONG · entry '
                 f'{h(fiche["entry"]["price"])} · stop {h(fiche["initial_stop"])} · approved '
                 f'{h(paris_text(record.ms(fiche["decision"]["at"])))}</p>'
                 + a.form(f"/momentum/{fiche['plan_id']}/review", champs, "Review") + "</div>")
        return a.page(f"Declare execution · {fiche['instrument']}", corps, erreur=erreur)

    def review(self, fiche, values, raw) -> str:
        a = self.admin
        hidden = "".join(f'<input type="hidden" name="{k}" value="{h(raw[k])}">'
                         for k in ("at", "entry_price", "size"))
        corps = (f'<div class="card"><p>Executed on <b>{h(record.EXECUTION_VENUE)}</b>, '
                 f'{h(paris_text(values["at_ms"]))} · '
                 f'{h(values["entry_price"])} × {h(values["size"])} '
                 f'{h(fiche["instrument"])}</p>'
                 f'<p>Risk taken at stop: <b>{h(values["risk_taken_pct"])} % of reference '
                 f'capital · ${Decimal(values["risk_taken_usd"]):,.2f}</b>, before fees, '
                 f'funding and gaps '
                 f'<span class="muted">(plan: {h(fiche["risk_pct"])} % · '
                 f'${Decimal(fiche["risk_ref_usd"]):,.2f})</span></p>'
                 + a.form(f"/momentum/{fiche['plan_id']}/confirm", hidden, "Confirm execution")
                 + f'<p><a href="/momentum/{h(fiche["plan_id"])}/declare">Change</a></p></div>')
        return a.page(f"Confirm execution · {fiche['instrument']}", corps)

    # -- dispatch ------------------------------------------------------------------

    def _fiche(self, plan_id):
        try:
            return self.store.load(plan_id)
        except (OSError, ValueError):
            return None

    def get(self, path) -> tuple:
        if path == "/momentum":
            return 200, self.home()
        parts = path.strip("/").split("/")
        if self.root is None or len(parts) != 3 or parts[2] != "declare":
            return 404, self.admin.page("Not found", "")
        fiche = self._fiche(parts[1])
        if fiche is None:
            return 404, self.admin.page("Not found", "")
        if not awaiting(fiche):
            return 400, self.home(erreur="This plan has no execution to declare.")
        return 200, self.declare_form(fiche)

    def post(self, path, form, now_ms: int) -> tuple:
        if self.root is None:
            return 404, self.admin.page("Not found", "")
        if path == "/momentum/capital":
            texte = form.get("capital", [""])[0].strip().replace(",", "")
            try:
                record.write_capital(self.root, texte, at_ms=now_ms)
            except (ValueError, InvalidOperation, ArithmeticError):
                return 400, self.home(erreur="The reference capital is a positive amount "
                                             "in US dollars.")
            return 303, "/momentum"
        parts = path.strip("/").split("/")
        if len(parts) != 3 or parts[2] not in ("review", "confirm"):
            return 404, self.admin.page("Not found", "")
        fiche = self._fiche(parts[1])
        if fiche is None:
            return 404, self.admin.page("Not found", "")
        if not awaiting(fiche):
            return 400, self.home(erreur="This plan has no execution to declare.")
        raw = {k: form.get(k, [""])[0] for k in ("at", "entry_price", "size")}
        try:
            values = parse_declaration(fiche, raw["at"], raw["entry_price"], raw["size"],
                                       now_ms=now_ms)
            if parts[2] == "review":
                return 200, self.review(fiche, values, raw)
            declare(self.store, fiche["plan_id"], values, now_ms=now_ms)
        except Refused as exc:
            return 400, self.declare_form(fiche, values=raw, erreur=str(exc))
        return 303, "/momentum"
