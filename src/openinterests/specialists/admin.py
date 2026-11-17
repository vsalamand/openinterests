"""THE ADMIN TOOL — create, tune, preview, dossier, activate, suspend, demonstrate.

An internal page for the team (contract MVP 2 §6), served on 127.0.0.1 only
and read through the SSH tunnel, like the dashboard. It knows a family only
through its declaration: the form is drawn from the declared parameters,
the preview is the family's own verdict on real candles, and the card shown
is rendered by the very code that renders the Telegram card.

It writes the agent store and one demonstration request, nothing else: it
holds no key, no bot token, sends no message and reads no approval
registry. Every POST carries a token drawn when the process starts, and a
request whose Host is not the loopback is refused: a page open in the Mac's
browser cannot drive the tunnel.
"""
from __future__ import annotations

import os
import secrets
import time
from decimal import Decimal
from pathlib import Path
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from openinterests.research.momentum_breakout import pages as mb_pages

from . import families, preview, replay, scenario, store
from .availability import decide
from .momentum_admin import MomentumSection
from .family import DOSSIER_LABELS as KIND_LABELS
from .family import REPLAY, example_candles, example_funding, exit_text
from .replay import ReplayFailed, funding_since

CSS = """
*{box-sizing:border-box}body{margin:0;background:#f6f5f2;color:#1d1d1b;
font:16px/1.45 system-ui,-apple-system,sans-serif}main{max-width:760px;margin:0 auto;
padding:16px}h1{font-size:22px;margin:8px 0 16px}h2{font-size:17px;margin:24px 0 8px}
.card{background:#fff;border:1px solid #e3e1db;border-radius:10px;padding:14px;margin:8px 0}
.tg{white-space:pre-wrap;font:15px/1.45 system-ui;background:#eef4fb;border-radius:10px;
padding:12px}label{display:block;margin:10px 0 2px;font-weight:600;font-size:14px}
input,select{width:100%;padding:9px;font-size:16px;border:1px solid #cfccc4;border-radius:8px}
.help{color:#6b6860;font-size:13px}button{padding:10px 14px;font-size:15px;border-radius:8px;
border:1px solid #1d1d1b;background:#1d1d1b;color:#fff;margin:8px 8px 0 0}
button.sec{background:#fff;color:#1d1d1b}.msg{padding:10px;border-radius:8px;margin:8px 0}
.err{background:#fbe9e7;color:#8a1c0e}.ok{background:#e8f5e9;color:#1b5e20}
table{border-collapse:collapse;width:100%}td{padding:4px 6px;border-bottom:1px solid #eee}
.row{display:flex;gap:8px;flex-wrap:wrap}.muted{color:#6b6860}a{color:#1d1d1b}
"""

DOSSIER_LABELS = {
    "symbol": "Symbol backtested", "period": "Period", "commission": "Commission",
    "slippage": "Slippage", "fill_setting": "Fill setting", "trades": "Trades",
    "hit_rate_pct": "Hit rate (%)", "avg_r": "Average R", "worst_streak": "Worst losing streak",
    "script_fingerprint": "Script fingerprint"}


def replay_ok(module) -> bool:
    """Does this family accept a replay pass as a version's dossier?"""
    return REPLAY in module.DOSSIER_KINDS


def h(x) -> str:
    return escape(str(x), quote=True)


TOKEN_FILE = ".admin-form-token"


def form_token(agents_dir: Path) -> str:
    """The token every form of the admin carries: drawn once and kept in the
    agent store (600), so a restart never turns an open page into a refusal
    (bug of 2026-09-28)."""
    Path(agents_dir).mkdir(parents=True, exist_ok=True)
    chemin = Path(agents_dir) / TOKEN_FILE
    try:
        fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return chemin.read_text().strip()
    with os.fdopen(fd, "w") as f:
        f.write(secrets.token_urlsafe(24))
    return chemin.read_text().strip()


_FROM_ENVIRONMENT = object()


class Admin:
    """The pages, without HTTP: `get(path, query)` and `post(path, form)`
    return `(status, html or redirect)`. Market and clock are injected."""

    def __init__(self, *, agents_dir, paper_dir, market, clock=time.time,
                 momentum_root=_FROM_ENVIRONMENT):
        self.agents, self.paper = Path(agents_dir), paper_dir
        self.market, self.clock = market, clock
        self.token = form_token(self.agents)
        #: THE ASSISTANT TAB (mandate MVP 2 T3 §3.8), set by the launcher.
        self.assistant = None
        #: MOMENTUM BREAKOUT (its mandate §3, §7): the reference capital and
        #: the declared executions, in its directory when it exists here.
        if momentum_root is _FROM_ENVIRONMENT:
            momentum_root = mb_pages.momentum_root(os.environ)
        self.momentum = MomentumSection(self, momentum_root)

    # -- shell -------------------------------------------------------------

    def page(self, titre, corps, message=None, erreur=None) -> str:
        bandeau = ""
        if message:
            bandeau = f'<div class="msg ok">{h(message)}</div>'
        if erreur:
            bandeau = f'<div class="msg err">{h(erreur)}</div>'
        return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
                f'<meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<title>{h(titre)} · Specialists admin</title><style>{CSS}</style></head>'
                f'<body><main><p class="muted"><a href="/">Specialists admin</a> · '
                f'<a href="/assistant">Assistant</a> · <a href="/momentum">Momentum Breakout'
                f'</a> · internal</p><h1>{h(titre)}</h1>'
                f'{bandeau}{corps}</main></body></html>')

    def form(self, action, champs, bouton, classe="") -> str:
        return (f'<form method="post" action="{h(action)}">'
                f'<input type="hidden" name="t" value="{h(self.token)}">{champs}'
                f'<button class="{classe}">{h(bouton)}</button></form>')

    # -- pieces --------------------------------------------------------------

    def params_fields(self, module, valeurs) -> str:
        champs = []
        for p in module.PARAMS:
            champs.append(
                f'<label for="p_{p.name}">{h(p.label)} ({h(p.unit)})</label>'
                f'<input id="p_{p.name}" name="p_{p.name}" value="{h(valeurs.get(p.name, p.default))}">'
                f'<div class="help">{h(p.help)} Default {h(p.default)}, from {h(p.low)} '
                f'to {h(p.high)}.</div>')
        return "".join(champs)

    def universe_fields(self, choisis) -> str:
        return "".join(
            f'<label><input type="checkbox" name="u" value="{h(c)}" style="width:auto"'
            f'{" checked" if c in choisis else ""}> {h(c)}</label>'
            for c in store.SUPPORTED_COINS)

    def card_preview(self, identite, verdict, instant, demo=False, n=0, module=None) -> str:
        """The Telegram card this setup would produce, rendered by the card's
        own code from a fiche built by the pilot's own code."""
        from openinterests.simulation import derive as dv
        from ..research.paper import telegram_text as tt
        sig = {"n": n, "source": "live", "side": verdict["side"],
               "driver": {**identite, "l4": f"paper:{identite['strategy']}"},
               "plan": verdict["plan"], "facts": verdict["facts"],
               "close_ref": verdict["plan"]["close_ref"],
               "expires": verdict["plan"]["expires"]}
        if demo:
            sig = {**sig, "source": "demo", "t_signal": verdict["plan"]["t_signal"],
                   "expires": instant + int(verdict["plan"]["expires"]) - int(
                       verdict["plan"]["t_signal"])}
            fiche = dv._fiche_agent(sig, now_ts=instant, fees=None, network="demo",
                                    prefix="demo")
            return f'<div class="tg">{tt.card(fiche)}</div>'
        fiche = dv._fiche_agent(sig, now_ts=instant, fees=None, module=module)
        note = tt._b(f"PREVIEW · setup at {tt.local_time(verdict['plan']['t_signal'], True)}"
                     f" · not sent")
        return f'<div class="tg">{tt.card(fiche, note=note)}</div>'

    def preview_block(self, identite, valeurs) -> str:
        module = families.get(identite["family"])
        maintenant = int(self.clock())
        try:
            lu = self.market.candles(maintenant, preview.CENSUS_H + 48)
        except Exception as exc:                               # noqa: BLE001
            return f'<div class="msg err">Candles unavailable: {h(exc)}</div>'
        #: FUNDING, only for a family that reads it; unreadable, it is the
        #: family's named silence, never an error page (mandate T3 §5).
        taux = None
        if "funding" in getattr(module, "SERIES", {}) and lu["closed"]:
            try:
                taux = funding_since(self.market, lu["closed"][0][0])
            except ReplayFailed:
                taux = None
        try:
            rendu = preview.census(module, *preview.from_market(lu), valeurs, maintenant,
                                   funding=taux)
        except ValueError as exc:
            return f'<div class="msg err">{h(exc)}</div>'
        corps = []
        now = rendu["now"]
        if now is None:
            corps.append('<p class="muted">No candle served.</p>')
        elif now["verdict"]["status"] == "setup":
            corps.append("<p>A setup now:</p>" + self.card_preview(
                identite, now["verdict"], maintenant))
        else:
            corps.append(f'<p>Now: silent — {h(now["verdict"]["text"])}.</p>')
        dernier = rendu["latest_setup"]
        if dernier and (now is None or dernier["t"] != now["t"]):
            corps.append("<p>Latest setup it would have sent:</p>" + self.card_preview(
                identite, dernier["verdict"], dernier["t"]))
        elif dernier is None:
            corps.append('<p class="muted">No setup in the candles served.</p>')
        silences = ", ".join(f"{module.SILENCES.get(k, k)}: {n}"
                             for k, n in rendu["silences"].items())
        corps.append(f'<p class="muted">Last 14 days: {rendu["setups"]} setup(s) · '
                     f'silent hours — {h(silences) or "none"}.</p>')
        return "".join(corps)

    def rule_block(self, module, valeurs, titre) -> str:
        """The readable rule, if / then / else, with these values."""
        try:
            lignes = module.rule_text(valeurs)
        except (KeyError, ValueError) as exc:
            return f'<div class="msg err">{h(exc)}</div>'
        return (f"<h2>{h(titre)}</h2><div class=\"card\">"
                + "".join(f"<p>{h(x)}</p>" for x in lignes) + "</div>")

    def example_verdict(self, module, identite, valeurs, ex) -> str:
        """The family's verdict on its recorded example, with these values:
        the card it would send, or its silence and the reason."""
        try:
            verdict = decide(module, ex["decision_ts"], *example_candles(ex), valeurs,
                             example_funding(ex))
        except ValueError as exc:
            return f'<div class="msg err">{h(exc)}</div>'
        if verdict["status"] == "setup":
            return self.card_preview({**identite, "params": valeurs}, verdict,
                                     ex["decision_ts"] + 70)
        ratio = verdict["facts"].get("ratio")
        detail = f" (target/risk {Decimal(ratio).normalize()})" if ratio else ""
        return (f'<div class="card"><b>Silent</b> — {h(verdict["text"])}{h(detail)}.'
                f'</div>')

    def example_block(self, module, identite, sauvees, essai=None, n=None) -> str:
        """THE SAME EXAMPLE at the saved values and at the values being tried
        (mandate MVP 2 T2, Result 2.4): the effect of a change, before saving."""
        ex = module.EXAMPLES["card"]
        quand = time.strftime("%d %b %Y, the 4h candle closing %H:%M UTC"
                              if module.DECISION_H == 4 else
                              "%d %b %Y, the 1h candle closing %H:%M UTC",
                              time.gmtime(ex["decision_ts"]))
        colonnes = [(f"v{n} as saved", sauvees)] + ([("These settings", essai)] if essai else [])
        blocs = "".join(f'<div style="flex:1 1 260px"><h3>{h(t)}</h3>'
                        f'{self.example_verdict(module, identite, vals, ex)}</div>'
                        for t, vals in colonnes)
        return (f"<h2>The same example</h2><p class=\"muted\">{h(quand)}.</p>"
                f'<div class="row">{blocs}</div>')

    def _bloc_passe(self, agent_id, module, passe, b) -> str:
        """One version of a pass: four figures, one line for the open or
        incomplete trades, the folded trade list — no ranking, no merge."""
        lignes = "".join(
            f"<tr><td>{h(time.strftime('%d %b %H:%M', time.gmtime(t['signal_ts'])))}</td>"
            f"<td>{'Long' if t['side'] == 1 else 'Short'}</td>"
            f"<td>{h(exit_text(module, t['exit_kind'], t['side']) if t['exit_kind'] else 'open')}</td>"
            f"<td>{h(t['r'] if t['r'] is not None else '—')}</td></tr>" for t in b["list"])
        lier = ""
        if replay_ok(module):
            lier = self.form(f"/agent/{agent_id}/bind?v={b['version']}&pass={passe['pass_id']}",
                             "", f"Use as v{b['version']}'s dossier", "sec")
        return (f'<div class="card" style="flex:1 1 260px"><h3>v{b["version"]}</h3>'
                f'<p class="muted">{h(KIND_LABELS["replay"])}</p>'
                f'<table><tr><td>Trades</td><td><b>{b["trades"]}</b></td></tr>'
                f'<tr><td>Net</td><td><b>{h(b["net_r"])} R</b></td></tr>'
                f'<tr><td>Worst drawdown</td><td><b>{h(b["worst_drawdown_r"])} R</b></td></tr></table>'
                f'<p class="muted">Open at the end: {b["open"]} · incomplete: {b["incomplete"]}</p>'
                f'<details><summary>Trades ({len(b["list"])})</summary><table>'
                f'<tr><td>Signal UTC</td><td>Side</td><td>Exit</td><td>R</td></tr>{lignes}'
                f'</table></details>{lier}</div>')

    def _provenance(self, passe) -> str:
        e = passe["engine"]
        empreintes = " · ".join(f"v{b['version']} {b['sha'][:10]}" for b in passe["blocks"])
        fen = " → ".join(time.strftime("%d %b %Y %H:%M", time.gmtime(t)) for t in passe["window"])
        return (f'<details><summary>Data and assumptions</summary><p class="muted">'
                f'{h(empreintes)} · candles {h(fen)} UTC ({passe["candles"]}, sha '
                f'{passe["candles_sha256"][:12]}) · funding {passe["funding_hours"]} h (sha '
                f'{passe["funding_sha256"][:12]}) · fees {h(passe["assumptions"]["fees"])} · '
                f'slippage {h(e["entry_slip"])} entry, {h(e["stop_slip"])} stop · '
                f'fills {h(passe["assumptions"]["fills"])}; not simulated: '
                f'{h(passe["assumptions"]["not_simulated"])} · code {h(passe["code_revision"])} · '
                f'{h(passe["family"])} v{passe["family_version"]}</p></details>')

    def replay_block(self, agent_id, module, versions) -> str:
        """REPLAY VERSIONS (mandate MVP 2 T2, Result 2.6–2.9)."""
        choix = [x["version"] for x in versions]
        a, b = (choix[-2], choix[-1]) if len(choix) > 1 else (choix[-1], choix[-1])
        def select(nom, defaut):
            return (f'<select name="{nom}">' + "".join(
                f'<option{" selected" if n == defaut else ""}>{n}</option>' for n in choix)
                + "</select>")
        corps = ["<h2 id=\"replay\">Replay versions</h2>" + self.form(
            f"/agent/{agent_id}/replay", f'<div class="row"><label>First {select("a", a)}</label>'
            f'<label>Second {select("b", b)}</label></div>', "Replay versions", "sec")]
        toutes = replay.passes(self.agents, agent_id)
        if toutes:
            derniere = toutes[0]
            corps.append('<div class="row">' + "".join(
                self._bloc_passe(agent_id, module, derniere, bloc)
                for bloc in derniere["blocks"]) + "</div>" + self._provenance(derniere))
            actuel = (replay.code_revision(), module.VERSION)
            for p in toutes[1:]:
                change = ("" if (p["code_revision"], p["family_version"]) == actuel
                          else " · code or family changed since")
                corps.append(f'<details><summary>Earlier pass · '
                             f'{h(time.strftime("%d %b %Y %H:%M", time.gmtime(p["created_at"])))} · '
                             f'{" vs ".join("v" + str(x["version"]) for x in p["blocks"])}{h(change)}'
                             f'</summary><div class="row">' + "".join(
                                 self._bloc_passe(agent_id, module, p, bloc)
                                 for bloc in p["blocks"]) + "</div>"
                             + self._provenance(p) + "</details>")
        return "".join(corps)

    def next_demo_number(self) -> int:
        """The number the next demonstration card will carry: one more than
        the signals its journal already holds."""
        from ..research.machine.l4 import registry
        from openinterests.simulation import derive as dv
        lu = registry.read(Path(self.paper) / "demo" / "paper.jsonl")
        st = dv.State()
        for ligne in lu.get("lines", []):
            dv.apply(st, ligne)
        return len(st.signals) + 1

    def demo_block(self, agent_id, module, identite, v) -> str:
        """RUN THE DEMONSTRATION of this version: the card it will send,
        shown before sending, or the reason it cannot run (Result 3)."""
        nom = getattr(module, "SCENARIO", None)
        if not nom:
            return ("<h2>Demonstration</h2><p class=\"muted\">Sends this version's latest "
                    "setup to Telegram, marked DEMO, in its own journal.</p>"
                    + self.form(f"/agent/{agent_id}/demo?v={v['version']}", "",
                                "Send a demonstration", "sec"))
        titre = f"<h2>Run the demonstration of v{v['version']}</h2>"
        try:
            scen = scenario.load(nom, network=scenario.DEMO)
            verdict = scenario.play(module, v["params"], scen)
        except scenario.ScenarioRefused as exc:
            return titre + f'<div class="msg err">Cannot run: {h(exc)}.</div>'
        carte = self.card_preview({**identite, "params": v["params"]}, verdict,
                                  int(time.time()), demo=True, n=self.next_demo_number())
        return (titre + "<p>The card that will be sent:</p>" + carte
                + self.form(f"/agent/{agent_id}/demo?v={v['version']}", "",
                            "Send to Telegram"))

    # -- routes ----------------------------------------------------------------

    def home(self, message=None, erreur=None) -> str:
        suivi = store.followed(self.agents)
        lignes = []
        for a in store.agents(self.agents):
            versions = store.versions(self.agents, a["agent_id"])
            etat = "draft"
            if suivi and suivi["strategy"] == a["agent_id"]:
                etat = f"{suivi['status']} · v{suivi['version']}"
            lignes.append(f'<tr><td><a href="/agent/{h(a["agent_id"])}">{h(a["name"])}</a></td>'
                          f'<td>{h(a["family"])}</td><td>v{versions[-1]["version"]}</td>'
                          f'<td>{h(etat)}</td></tr>')
        table = (f'<table>{"".join(lignes)}</table>' if lignes
                 else '<p class="muted">No specialist yet.</p>')
        actions = '<p><a href="/new">New specialist ›</a></p>'
        if suivi and suivi["status"] == "active":
            actions += self.form("/suspend", "", f"Suspend {suivi['display']}", "sec")
        return self.page("Specialists", f'<div class="card">{table}</div>{actions}',
                         message, erreur)

    def family_note(self, module) -> str:
        note = getattr(module, "ADMIN_NOTE", "")
        return f'<div class="msg err">{h(note)}</div>' if note else ""

    def new(self, valeurs=None, erreur=None, family=None) -> str:
        """The creation form of THE CHOSEN FAMILY: its parameters, bounds and
        help (mandate MVP 2 T2, Result 1). Choosing a family redraws it."""
        valeurs = valeurs or {}
        nom = family if family in families.FAMILIES else next(iter(families.FAMILIES))
        module = families.get(nom)
        options = "".join(f'<option value="{h(k)}"{" selected" if k == nom else ""}>'
                          f'{h(m.NAME)}</option>' for k, m in families.FAMILIES.items())
        choix = (f'<form method="get" action="/new"><label for="family">Family</label>'
                 f'<select id="family" name="family" onchange="this.form.submit()">'
                 f'{options}</select><button class="sec">Show its settings</button></form>'
                 f'<div class="help">{h(module.JOB)}</div>{self.family_note(module)}')
        champs = (f'<input type="hidden" name="family" value="{h(nom)}">'
                  f'<label>Name</label><input name="name" value="{h(valeurs.get("name", ""))}">'
                  f'<label>Identifier</label><input name="agent_id" value="{h(valeurs.get("agent_id", ""))}">'
                  f'<div class="help">Lowercase letters, digits and hyphens: it names every '
                  f'recommendation.</div><h2>Universe</h2>'
                  f'{self.universe_fields(valeurs.get("u", ["BTC"]))}<h2>Parameters</h2>'
                  f'{self.params_fields(module, valeurs.get("params", {}))}')
        return self.page("New specialist", choix + self.form("/new", champs, "Create as draft"),
                         erreur=erreur)

    def agent_page(self, agent_id, n=None, valeurs=None, message=None, erreur=None) -> str:
        a = store.agent(self.agents, agent_id)
        module = families.get(a["family"])
        versions = store.versions(self.agents, agent_id)
        v = store.load(self.agents, agent_id, n or versions[-1]["version"])
        essai = valeurs is not None
        valeurs = valeurs if essai else v["params"]
        identite = store.followed_version(self.agents, agent_id, v["version"], status="draft")
        identite["params"] = valeurs
        suivi = store.followed(self.agents)
        etat = ("active" if suivi and suivi["strategy"] == agent_id and suivi["version"] ==
                v["version"] and suivi["status"] == "active" else "not active")
        liens = " · ".join(f'<a href="/agent/{h(agent_id)}?v={x["version"]}">v{x["version"]}</a>'
                           for x in versions)
        corps = [f'<p class="muted">{h(module.NAME)} · versions {liens} · '
                 f'showing v{v["version"]} ({etat})</p>' + self.family_note(module)]
        if essai:
            corps.append(self.rule_block(module, valeurs, "The rule with these settings"))
            corps.append(self.example_block(module, identite, v["params"], valeurs,
                                            v["version"]))
        else:
            corps.append(self.rule_block(module, valeurs, f"The rule of v{v['version']}"))
            corps.append(self.example_block(module, identite, v["params"], n=v["version"]))
        corps.append("<h2>Settings</h2>" + self.form(
            f"/agent/{agent_id}/preview", "<h2>Universe</h2>" + self.universe_fields(
                v["universe"]) + "<h2>Parameters</h2>" + self.params_fields(module, valeurs),
            "Preview these settings", "sec"))
        if essai:
            cachees = "".join(f'<input type="hidden" name="p_{h(k)}" value="{h(x)}">'
                              for k, x in valeurs.items())
            cachees += "".join(f'<input type="hidden" name="u" value="{h(c)}">'
                               for c in v["universe"])
            corps.append(self.form(f"/agent/{agent_id}/save", cachees,
                                   "Save as a new version"))
        corps.append(f'<h2>On the latest candles{" with these settings" if essai else ""}'
                     f'</h2>' + self.preview_block(identite, valeurs))
        if not essai:
            corps.append(self.replay_block(agent_id, module, versions))
            corps.append(self.dossier_block(agent_id, v))
            corps.append(self.demo_block(agent_id, module, identite, v))
        return self.page(a["name"], "".join(corps), message, erreur)

    def dossier_block(self, agent_id, v) -> str:
        d = store.dossier(self.agents, agent_id, v["version"])
        champs = []
        for k, genre in store.DOSSIER.items():
            valeur = (d or {}).get("fields", {}).get(k, "")
            if genre == "choice":
                options = "".join(f'<option{" selected" if o == valeur else ""}>{h(o)}</option>'
                                  for o in store.FILL_SETTINGS)
                champs.append(f'<label>{h(DOSSIER_LABELS[k])}</label><select name="{k}">'
                              f'{options}</select>')
            else:
                champs.append(f'<label>{h(DOSSIER_LABELS[k])}</label>'
                              f'<input name="{k}" value="{h(valeur)}">')
        refus = store.activation_refusal(self.agents, agent_id, v["version"])
        activer = (self.form(f"/agent/{agent_id}/activate?v={v['version']}", "",
                             f"Activate v{v['version']}") if refus is None else
                   f'<p class="muted">Activation: {h(refus)}</p>')
        forme = (f'<p class="muted">Bound to v{v["version"]}: '
                 f'{h(KIND_LABELS[d["kind"]])}.</p>' if d else "")
        return (f"<h2>Backtest summary of v{v['version']}</h2>{forme}<p class=\"muted\">Typed from a "
                f"one-off backtest run outside production; bound to this version.</p>"
                + self.form(f"/agent/{agent_id}/dossier?v={v['version']}", "".join(champs),
                            "Save the summary", "sec") + f"<h2>Activation</h2>{activer}")

    # -- dispatch ----------------------------------------------------------------

    def get(self, path, query) -> tuple:
        if self.assistant and (path == "/assistant" or path.startswith("/assistant/")):
            return self.assistant.get(path, query)
        if path == "/":
            return 200, self.home()
        if path == "/momentum" or path.startswith("/momentum/"):
            return self.momentum.get(path)
        if path == "/new":
            return 200, self.new(family=query.get("family", [None])[0])
        if path.startswith("/agent/"):
            n = query.get("v", [None])[0]
            return 200, self.agent_page(path.split("/")[2], int(n) if n else None)
        return 404, self.page("Not found", "")

    def post(self, path, query, form) -> tuple:
        if form.get("t", [""])[0] != self.token:
            return 403, self.page("Refused", '<p><a href="/">Reload the admin</a> and send '
                                  'again.</p>', erreur="This form was not sent by this admin.")
        maintenant = int(self.clock())
        if self.assistant and path.startswith("/assistant/"):
            return self.assistant.post(path, {**query, **form}, maintenant)
        if path.startswith("/momentum/"):
            return self.momentum.post(path, form, int(self.clock() * 1000))
        parts = path.strip("/").split("/")
        valeurs = {k[2:]: x[0] for k, x in form.items() if k.startswith("p_")}
        univers = form.get("u", [])
        n = int(query["v"][0]) if "v" in query else None
        try:
            if path == "/new":
                v = store.create(self.agents, agent_id=form.get("agent_id", [""])[0],
                                 name=form.get("name", [""])[0],
                                 family=form.get("family", [""])[0], universe=univers,
                                 params=valeurs, now=maintenant)
                return 303, f"/agent/{v['agent_id']}"
            if path == "/suspend":
                store.suspend(self.agents, now=maintenant)
                return 303, "/"
            agent_id, action = parts[1], parts[2]
            if action == "preview":
                return 200, self.agent_page(agent_id, valeurs=valeurs)
            if action == "save":
                v = store.save(self.agents, agent_id, universe=univers, params=valeurs,
                               now=maintenant)
                return 303, f"/agent/{agent_id}?v={v['version']}"
            if action == "dossier":
                champs = {k: form.get(k, [""])[0] for k in store.DOSSIER}
                store.set_dossier(self.agents, agent_id, n, champs, now=maintenant)
                return 303, f"/agent/{agent_id}?v={n}"
            if action == "activate":
                store.activate(self.agents, agent_id, n, now=maintenant)
                return 303, "/"
            if action == "replay":
                choix = sorted({int(form.get("a", ["0"])[0]), int(form.get("b", ["0"])[0])})
                try:
                    replay.run_pass(self.agents, agent_id, choix, market=self.market,
                                    now=maintenant)
                except replay.ReplayFailed as exc:
                    return 502, self.agent_page(agent_id, erreur=(
                        f"The replay could not read its data ({exc}); no pass was stored."))
                return 303, f"/agent/{agent_id}#replay"
            if action == "bind":
                pass_id = query.get("pass", [""])[0]
                store.set_dossier(self.agents, agent_id, n, {"pass": pass_id},
                                  now=maintenant, kind="replay")
                return 303, f"/agent/{agent_id}?v={n}"
            if action == "demo":
                module = families.get(store.agent(self.agents, agent_id)["family"])
                nom = getattr(module, "SCENARIO", None)
                if nom:
                    scenario.play(module, store.load(self.agents, agent_id, n)["params"],
                                  scenario.load(nom, network=scenario.DEMO))
                store.request_demo(self.paper, agent_id, n, scenario=nom)
                return 200, self.agent_page(agent_id, n, message=(
                    "Demonstration requested: it reaches Telegram at the pilot's next "
                    "run, within a minute."))
        except (store.StoreRefusal, scenario.ScenarioRefused, ValueError, KeyError) as exc:
            if path == "/new":
                return 400, self.new(family=form.get("family", [""])[0], valeurs={
                                      "agent_id": form.get("agent_id", [""])[0],
                                      "name": form.get("name", [""])[0], "u": univers,
                                      "params": valeurs}, erreur=str(exc))
            if len(parts) > 1:
                return 400, self.agent_page(parts[1], n, erreur=str(exc))
            return 400, self.home(erreur=str(exc))
        return 404, self.page("Not found", "")


def handler_for(admin: Admin):
    class Handler(BaseHTTPRequestHandler):
        def _local(self) -> bool:
            hote = self.headers.get("Host", "").split(":")[0]
            return hote in ("localhost", "127.0.0.1")

        def _reply(self, status, corps):
            if status == 303:
                self.send_response(303)
                self.send_header("Location", corps)
                self.end_headers()
                return
            donnees = corps.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(donnees)))
            self.end_headers()
            self.wfile.write(donnees)

        def do_GET(self):
            if not self._local():
                return self._reply(403, "refused")
            u = urlparse(self.path)
            self._reply(*admin.get(u.path, parse_qs(u.query)))

        def do_POST(self):
            if not self._local():
                return self._reply(403, "refused")
            u = urlparse(self.path)
            taille = min(int(self.headers.get("Content-Length", 0)), 65536)
            form = parse_qs(self.rfile.read(taille).decode("utf-8"))
            self._reply(*admin.post(u.path, parse_qs(u.query), form))

        def log_message(self, *args):
            pass
    return Handler


def serve(admin: Admin, port: int = 8788) -> None:
    ThreadingHTTPServer(("127.0.0.1", port), handler_for(admin)).serve_forever()

