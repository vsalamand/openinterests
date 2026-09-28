"""THE ASSISTANT TAB of the admin page (mandate MVP 2 T3 §3.8, §9).

Server-rendered like the rest of the admin, no front-end library. The states
of §9, with their words: the two entries; the transcript with one line of
state per step and `Refused · <reason>`; the method before building and
its "Build this method" press; the replay's inspectable trade list, each
trade opening to its candles, levels, costs and arithmetic; v1 → v2 side by
side; `Card · 14:00 UTC` or `Silent · 14:00 UTC · <reason>` with the instant
of the read; `Draft saved · not watching`; the ledger of what was examined;
the sheets in three parts, Observed · Hypothesis · Unknown.

A turn of the model runs in a thread; the page refreshes itself while a
step is working. One conversation at a time.
"""
from __future__ import annotations

import json
import os
import threading
import time
import types
from decimal import Decimal
from html import escape

from . import assistant as A
from . import drafts, replay
from . import session as S


def h(x) -> str:
    return escape(str(x), quote=True)


def hhmm(ts) -> str:
    return time.strftime("%H:%M UTC", time.gmtime(int(ts)))


def day(ts) -> str:
    return time.strftime("%d %b %Y %H:%M UTC", time.gmtime(int(ts)))


CSS = """.who{font-size:12px;color:#6b6860;margin-top:10px}.admin{background:#1d1d1b;color:#fff;
border-radius:10px;padding:10px;white-space:pre-wrap}.said{white-space:pre-wrap}.state{color:#6b6860;
font-size:14px}.refusal{background:#fbe9e7;color:#8a1c0e;padding:8px;border-radius:8px}
details{margin:4px 0}summary{cursor:pointer;color:#6b6860;font-size:14px}pre{white-space:pre-wrap;
font-size:12px;background:#f0efeb;padding:8px;border-radius:6px;overflow-x:auto}
.part{font-weight:700;font-size:13px;text-transform:uppercase;letter-spacing:.04em;margin-top:8px}
textarea{width:100%;min-height:90px;padding:9px;font-size:16px;border:1px solid #cfccc4;
border-radius:8px}.diff{background:#fff3c4}.cols{display:flex;gap:12px;flex-wrap:wrap}
.cols>div{flex:1 1 300px;min-width:0}main{overflow-wrap:anywhere}
table{table-layout:fixed}td{vertical-align:top;font-size:14px}
@media (max-width:640px){.cols>div{flex-basis:100%}}"""


class AssistantPages:
    """The tab, drawn by the admin; `conversation(sid)` builds the tools."""

    def __init__(self, admin, *, market_for, runner=None, client_factory=None):
        self.admin, self.market_for = admin, market_for
        self.runner, self.client_factory = runner, client_factory
        self.working = {}

    @property
    def root(self):
        return self.admin.agents

    def conversation(self, sid) -> A.Conversation:
        return A.Conversation(self.root, sid, market_for=self.market_for, runner=self.runner,
                              clock=self.admin.clock)

    def busy(self, sid) -> bool:
        t = self.working.get(sid)
        return t is not None and t.is_alive()

    def _run(self, sid, texte):
        conv = self.conversation(sid)
        if self.client_factory is None and not os.environ.get("ANTHROPIC_API_KEY"):
            #: THE KEY IS VINCENT'S TO PROVISION (mandate T3 §12): until then,
            #: said plainly, and nothing is sent anywhere.
            conv.refuse("no API key is provisioned on this server")
            return
        try:
            client = self.client_factory() if self.client_factory else None
            A.turn(conv, texte, client=client)
        except Exception as exc:                            # noqa: BLE001
            #: THE MODEL OR THE NETWORK FAILED: named by its kind, never with
            #: a request's headers or the key.
            conv.refuse(f"the assistant could not answer · {type(exc).__name__}")

    def launch(self, sid, texte, *, wait=False) -> None:
        if self.busy(sid):
            raise S.SessionRefused("the assistant is still working on the last step")
        t = threading.Thread(target=self._run, args=(sid, texte), daemon=True)
        self.working[sid] = t
        t.start()
        if wait:
            t.join()

    # -- pages ---------------------------------------------------------------

    def page(self, titre, corps, **kw) -> str:
        html = self.admin.page(titre, corps, **kw)
        return html.replace("</style>", CSS + "</style>", 1)

    def entries(self, erreur=None) -> str:
        f = self.admin.form
        idee = f("/assistant/start",
                 '<input type="hidden" name="entry" value="idea">'
                 '<label for="ti">Your idea, in your words</label>'
                 '<textarea id="ti" name="text"></textarea>', "I have an idea")
        pistes = f("/assistant/start",
                   '<input type="hidden" name="entry" value="leads">'
                   '<label for="tl">Your mandate, in one or two sentences</label>'
                   '<textarea id="tl" name="text"></textarea>'
                   '<label for="ins">Instruments, at most three</label>'
                   '<input id="ins" name="instruments" value="BTC">'
                   '<div class="help">Among the instruments we hold data for, comma-separated.'
                   '</div>', "Propose me leads")
        passees = sorted((p.name for p in (self.root / S.SESSIONS).glob("*-*")
                          if (p / "session.json").exists()), reverse=True)[:10] \
            if (self.root / S.SESSIONS).exists() else []
        liste = "".join(f'<li><a href="/assistant/{h(s)}">{h(s)}</a></li>' for s in passees)
        return self.page("Assistant",
                         f'<div class="card">{idee}</div><div class="card">{pistes}</div>'
                         + (f'<h2>Earlier conversations</h2><ul>{liste}</ul>' if liste else ""),
                         erreur=erreur)

    def conversation_page(self, sid, erreur=None) -> str:
        s = S.load(self.root, sid)
        corps = [f'<p class="muted">{h(s["entry_label"])} · started {h(day(s["started_at"]))}'
                 f' · {h(S.usage(self.root, sid)["cost_usd"])} $ spent</p>']
        for ligne in S.transcript(self.root, sid)[1:]:
            corps.append(self.line(ligne))
        if s.get("awaiting_build") and s["awaiting_build"] not in s.get("build_approved", []):
            corps.append(self.method_block(s))
        corps.append(self.results(s))
        corps.append(self.ledger_block(sid))
        occupe = self.busy(sid)
        if s["state"] == "open":
            if occupe:
                corps.append('<p class="state">Working · the assistant is on a step; '
                             'this page refreshes.</p>')
            else:
                corps.append(self.admin.form(f"/assistant/{sid}/send",
                                             '<label for="m">Your message</label>'
                                             '<textarea id="m" name="text"></textarea>', "Send"))
            corps.append(self.admin.form(f"/assistant/{sid}/close", "", "Close the conversation",
                                         "sec"))
        html = self.page("Assistant", "".join(corps), erreur=erreur)
        if occupe:
            html = html.replace("<head>", '<head><meta http-equiv="refresh" content="4">', 1)
        return html

    def line(self, ligne) -> str:
        role, contenu = ligne["role"], ligne["content"]
        if role == "admin":
            return f'<div class="who">You</div><div class="admin">{h(contenu)}</div>'
        if role == "assistant":
            return f'<div class="who">Assistant</div><div class="said">{h(contenu)}</div>'
        if role == "state":
            return f'<p class="state">{h(contenu)}</p>'
        if role == "refusal":
            return f'<p class="refusal">{h(contenu)}</p>'
        if role == "tool":
            entree = {k: v for k, v in (ligne.get("input") or {}).items() if k != "source"}
            return (f'<details><summary>{h(ligne.get("tool"))}</summary>'
                    f'<pre>{h(json.dumps(entree, ensure_ascii=False)[:4000])}</pre>'
                    f'<pre>{h(json.dumps(contenu, ensure_ascii=False, default=str)[:4000])}</pre>'
                    f'</details>')
        if role == "cost":
            return f'<p class="state" style="font-size:12px">{h(contenu)}</p>'
        return ""

    def method_block(self, s) -> str:
        """Before building: the rule in plain words, its values, its scenes."""
        n = s["awaiting_build"]
        note = drafts.note(self.root, s["draft"], n)
        valeurs = "".join(f"<tr><td>{h(k)}</td><td>{h(v)}</td></tr>"
                          for k, v in sorted(note["values"].items()))
        scenes = []
        for sc in note["scenes"]:
            e = sc["expect"]
            if e["status"] == "setup":
                niveaux = ", ".join(f"{k} {v}" for k, v in e.get("levels", {}).items())
                attendu = f"Card · {'short' if e['side'] < 0 else 'long'} · {niveaux}"
            else:
                attendu = f"Silent · {e['why']}"
            scenes.append(f"<li>{h(sc['name'])} — at {h(day(sc['decision_ts']))}: "
                          f"<b>{h(attendu)}</b></li>")
        return (f'<h2>The method, v{n}</h2><div class="card"><p>{h(note["note"]["rule"])}</p>'
                f'<table>{valeurs}</table><div class="part">Scenes and the answers expected'
                f'</div><ul>{"".join(scenes)}</ul></div>'
                + self.admin.form(f"/assistant/{s['sid']}/build", "", "Build this method"))

    # -- results: passes, previews, saves, sheets ------------------------------

    def results(self, s) -> str:
        blocs = []
        if s.get("draft"):
            for p in reversed(replay.passes(self.root, s["draft"])):
                blocs.append(self.pass_block(s["sid"], s["draft"], p))
            for ap in s.get("previews", []):
                blocs.append(self.preview_line(s, ap))
        f = S.sheets(self.root, s["sid"])
        if f:
            blocs.append(self.sheets_block(f, s["sid"] if s["state"] == "open" else None))
        return "".join(blocs)

    def pass_block(self, sid, draft, p) -> str:
        colonnes = []
        for b in p["blocks"]:
            lignes = []
            for i, t in enumerate(b["list"]):
                fait = (t.get("card") or {}).get("facts", [""])[0]
                plan = t["plan"]
                net = f'{Decimal(t["net"]).quantize(Decimal("0.01"))} $' if t.get("net") else "open"
                lignes.append(
                    f'<tr><td><a href="/assistant/{h(sid)}/trade?pass={h(p["pass_id"])}'
                    f'&v={b["version"]}&i={i}">{h(day(t["signal_ts"]))}</a><br>'
                    f'<span class="muted">{h(fait)}</span></td>'
                    f'<td>{"short" if t["side"] < 0 else "long"} {h(plan["close_ref"])} · stop '
                    f'{h(plan["stop"])} · target {h(plan["target"])}</td>'
                    f'<td>{h(t.get("exit_kind") or "open")}</td><td>{h(net)}</td></tr>')
            colonnes.append(f'<div><h3>v{b["version"]} · {b["trades"]} trades · '
                            f'{h(b["net_r"])} R</h3>{self.rule_diff(draft, p, b)}'
                            f'<table>{"".join(lignes)}</table></div>')
        entete = (f'Replay · {h(day(p["window"][0]))} → {h(day(p["window"][1]))}'
                  + (f' · <b>{h(p["label"])}</b>' if p.get("label") else ""))
        difference = ""
        if len(p["blocks"]) == 2:
            a, b = ([t["signal_ts"] for t in x["list"]] for x in p["blocks"])
            difference = ('<p>v{} differs from v{}: other trades ({} against {}).</p>'.format(
                p["blocks"][1]["version"], p["blocks"][0]["version"], len(b), len(a))
                if a != b else '<p class="refusal">The two versions give the same trades: '
                'the change made no difference here.</p>')
        return (f'<h2>{entete}</h2>{difference}<div class="cols">{"".join(colonnes)}</div>'
                f'<p class="muted">Fees 0.045 % per side, hourly funding, the engine\'s '
                f'slippage. No ranking.</p>')

    def rule_diff(self, draft, p, b) -> str:
        """The rule's values of this version, those changed from the other
        version of the pass marked."""
        autres = [x for x in p["blocks"] if x is not b]
        lignes = []
        for k, v in sorted(b["params"].items()):
            change = autres and autres[0]["params"].get(k) != v
            lignes.append(f'<span class="{"diff" if change else ""}">{h(k)} {h(v)}</span>')
        return f'<p class="muted">{" · ".join(lignes)}</p>'

    def preview_line(self, s, ap) -> str:
        if ap.get("unavailable"):
            return f'<h2>{h(ap["unavailable"])}</h2><p class="muted">v{ap["version"]} · no verdict</p>'
        verdict = ap.get("verdict") or (ap.get("now") or {}).get("verdict")
        instant = ap.get("at") or (ap.get("now") or {}).get("t")
        if not verdict or instant is None:
            return '<h2>Candles unavailable · no candle served</h2>'
        lu = f' · read {h(day(ap["read_at"]))}' if ap.get("read_at") else " · on the replay's data"
        if verdict["status"] == "setup":
            carte = self.draft_card(s, ap["version"], verdict, instant)
            return f'<h2>Card · {h(hhmm(instant))}</h2><p class="muted">v{ap["version"]}{lu}</p>{carte}'
        return (f'<h2>Silent · {h(hhmm(instant))} · {h(verdict.get("text", ""))}</h2>'
                f'<p class="muted">v{ap["version"]}{lu}</p>')

    def draft_card(self, s, n, verdict, instant) -> str:
        texte = verdict.get("card") or {"facts": [], "reading": ""}
        doublure = types.SimpleNamespace(
            describe=lambda facts, side, **k: texte["facts"],
            reading=lambda side: texte["reading"])
        ident = {"strategy": s["draft"], "display": drafts.identity(self.root, s["draft"])["name"],
                 "version": n, "family": "draft"}
        return self.admin.card_preview(ident, verdict, instant, module=doublure)

    def sheets_block(self, f, sid=None) -> str:
        if f.get("nothing_founded"):
            return (f'<h2>Nothing founded</h2><div class="card"><p>{h(f.get("why", ""))}</p>'
                    f'<p class="muted">Examined: {h(", ".join(f["ledger"]))}</p></div>')
        cartes = []
        for k, fiche in enumerate(f["sheets"], 1):
            chiffres = "".join(f"<li>{h(c['value'])} <span class='muted'>({h(c['ledger'])})"
                               f"</span></li>" for c in fiche["figures"])
            cartes.append(
                f'<div class="card"><h3>{h(fiche.get("title", ""))}</h3>'
                f'<div class="part">Observed</div><p>{h(fiche["observation"])}</p><ul>{chiffres}</ul>'
                f'<div class="part">Hypothesis</div><p>{h(fiche["mechanism"])}</p>'
                f'<p>Invalidation: {h(fiche["invalidation"])}</p>'
                f'<div class="part">Unknown</div><p>{h(fiche["limits"])}</p>'
                f'<p>{h(fiche["data"])}</p>'
                + (self.admin.form(f"/assistant/{sid}/lead?k={k}", "", "Build this lead", "sec")
                   if sid else "") + '</div>')
        return "<h2>Leads</h2>" + "".join(cartes)

    def ledger_block(self, sid) -> str:
        lignes = []
        for e in S.ledger(self.root, sid):
            if e["kind"] == "extraction":
                series = "; ".join(f"{c}: " + ", ".join(
                    f"{n} {v['rows']} rows" for n, v in ser.items()) for c, ser in e["series"].items())
                lignes.append(f'<li><b>{h(e["id"])}</b> · data of the mandate · {h(series)}</li>')
            else:
                resultat = json.dumps(e["output"], ensure_ascii=False)[:300] if e["ok"] else \
                    f'failed · {e["reason"][-160:]}'
                entrees = ", ".join(f"{k.split('/', 1)[1]} {v[:8]}" for k, v in e["inputs"].items())
                lignes.append(
                    f'<li><b>{h(e["id"])}</b> · {h(e["question"])} · {h(entrees)} · '
                    f'{h(e["cpu_s"])} s<br><span class="muted">{h(resultat)}</span>'
                    f'<details><summary>code</summary><pre>{h(e["code"])}</pre></details></li>')
        if not lignes:
            return ""
        return f'<h2>What was examined</h2><ul>{"".join(lignes)}</ul>'

    def trade_page(self, sid, pass_id, v, i) -> str:
        """ONE TRADE, RE-CHECKABLE: candles from decision to exit, levels,
        costs and the arithmetic of its net result."""
        s = S.load(self.root, sid)
        p = replay.load_pass(self.root, s["draft"], pass_id)
        b = next(x for x in p["blocks"] if x["version"] == v)
        t = b["list"][i]
        entrees = replay.load_inputs(self.root, s["draft"], p["inputs_sha256"])
        ex = replay.explain(t, entrees)
        faits = "".join(f"<li>{h(x)}</li>" for x in (t.get("card") or {}).get("facts", []))
        bougies = "".join(f"<tr><td>{h(day(c[0]))}</td><td>{h(c[1])}</td><td>{h(c[2])}</td>"
                          f"<td>{h(c[3])}</td><td>{h(c[4])}</td></tr>" for c in ex["candles"])
        accord = ("The arithmetic reproduces the recorded net result to the cent."
                  if ex["matches"] else "The arithmetic does NOT reproduce the recorded result.")
        corps = (f'<p class="muted">v{v} · decided {h(day(t["signal_ts"]))} · '
                 f'{h(t.get("exit_kind") or "open")}</p><h2>Why</h2><ul>{faits}</ul>'
                 f'<h2>Arithmetic</h2><div class="card">'
                 + "".join(f"<p>{h(x)}</p>" for x in ex["lines"])
                 + f'<p><b>{h(accord)}</b></p></div><h2>Candles</h2><table><tr><td>hour</td>'
                 f'<td>open</td><td>high</td><td>low</td><td>close</td></tr>{bougies}</table>'
                 f'<p><a href="/assistant/{h(sid)}">‹ Back to the conversation</a></p>')
        return self.page("A trade of the replay", corps)

    # -- routes --------------------------------------------------------------

    def get(self, path, query) -> tuple:
        parts = path.strip("/").split("/")
        if len(parts) == 1:
            actif = S.active(self.root)
            return (303, f"/assistant/{actif['sid']}") if actif else (200, self.entries())
        sid = parts[1]
        if len(parts) == 3 and parts[2] == "trade":
            return 200, self.trade_page(sid, query["pass"][0], int(query["v"][0]),
                                        int(query["i"][0]))
        return 200, self.conversation_page(sid)

    def post(self, path, form, now) -> tuple:
        parts = path.strip("/").split("/")
        texte = form.get("text", [""])[0].strip()
        try:
            if parts[1] == "start":
                entree = form.get("entry", [""])[0]
                mandat = {"instruments": [c for c in form.get("instruments", ["BTC"])[0].split(",")]}
                if not texte:
                    raise S.SessionRefused("write your idea or your mandate first")
                s = S.start(self.root, entry=entree, text=texte, now=now, mandate=mandat)
                self.launch(s["sid"], texte)
                return 303, f"/assistant/{s['sid']}"
            sid, action = parts[1], parts[2]
            if action == "send":
                if not texte:
                    raise S.SessionRefused("an empty message")
                S.say(self.root, sid, "admin", texte, now=now)
                self.launch(sid, texte)
            elif action == "build":
                s = S.load(self.root, sid)
                n = s.get("awaiting_build")
                if n is None:
                    raise S.SessionRefused("no method is waiting to be built")
                S.update(self.root, sid, build_approved=s.get("build_approved", []) + [n])
                S.say(self.root, sid, "admin", "Build this method.", now=now)
                self.launch(sid, "Build this method.")
            elif action.startswith("lead"):
                #: A PICKED SHEET ENTERS THE BUILDING PATH at the note step; its
                #: draft and its replays carry the exploratory label (§1, §7).
                k = int(form.get("k", ["0"])[0] or 0)
                fiches = (S.sheets(self.root, sid) or {}).get("sheets") or []
                if not 1 <= k <= len(fiches):
                    raise S.SessionRefused("no such lead")
                if S.load(self.root, sid).get("draft"):
                    raise S.SessionRefused("this conversation already built a draft")
                S.update(self.root, sid, from_sheet=k)
                texte = f"Build lead {k}: {fiches[k - 1].get('title', '')}. Write its note and scenes."
                S.say(self.root, sid, "admin", texte, now=now)
                self.launch(sid, texte)
            elif action == "close":
                S.close(self.root, sid, now=now)
                return 303, "/assistant"
            return 303, f"/assistant/{sid}"
        except (S.SessionRefused, ValueError) as exc:
            if len(parts) > 2:
                return 400, self.conversation_page(parts[1], erreur=str(exc))
            return 400, self.entries(erreur=str(exc))
