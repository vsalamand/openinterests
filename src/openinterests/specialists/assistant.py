"""THE ADMIN'S QUANT ASSISTANT — one conversation, seven tools (mandate MVP 2
T3 §0, §2, §3.7, §9, §11).

The model is reached through the Anthropic Python SDK's tool runner, model
`claude-opus-5`, adaptive thinking, the stable system prompt cached. The
tools act on components that exist: the data perimeter and its ledger, the
sandbox, the draft store, the replay, the preview. The transcript and the
API history are kept on disk after every step: they are the only memory.

It may contest the admin's premise with a visible computation; it never
decides admission, never touches risk, never activates anything. Building
starts only after the admin pressed "Build this method" on the note and
scenes the assistant recorded. The session's cost is counted from each
response's usage fields and the loop stops at the cap.

The API key is read by the SDK from the service's environment
(`/etc/openinterests/admin.env`, provisioned by Vincent); it is never
written here, and the sandbox never receives the environment.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import drafts, preview as pv, session as S
from .perimeter import OutsidePerimeter

MODEL = "claude-opus-5"
MAX_TOKENS = 16000
COIN = "BTC"
SHEETS_BLOCK = re.compile(r"```sheets\s*(.*?)```", re.S)

SYSTEM = """You are the quant assistant of OpenInterests' admin, on Hyperliquid.
You help one admin turn an idea into a draft specialist, or look for leads
under a research mandate. You write in English, briefly, for a trader.

What exists: a family contract (a Python module that decides at 1-hour or
4-hour boundaries from closed candles, and from hourly funding if it declares
it), a replay of the product's rules, a preview on recent data, a draft store.
A draft watches nothing: activation, admission to the catalogue and risk are
never yours.

Rules you keep:
- Data first. Call data_catalogue before anything. If a request needs a series
  this delivery does not integrate (open interest, liquidations, order-book
  depth...), answer with one line starting "Refused · missing series:" naming
  it as "not integrated in this delivery", never as nonexistent; say where it
  exists when the catalogue names it (a venue's open interest describes that
  venue only), then offer what exists here.
- You may contest the admin's premise, but only with a visible computation
  (examine) whose result you quote with its ledger identifier (E1, E2...).
- No parameter is searched. Values are chosen in the thesis note before any
  replay; a changed value is a new version, replayed and compared, never ranked.
- Building a method: first call write_draft_family WITHOUT source, with the
  thesis note (headings: rule — the method in plain words, if / then / silent
  when —, phenomenon, where_observed, what_data_do_not_prove,
  liquidity_and_costs, thesis, invalidation_before_entry,
  invalidation_after_entry, freshness, cadence, place_in_catalogue), the
  parameter values, and two or three oracle scenes written FROM THE RULE, by
  hand, never from a program's output: one that must yield a card (side, and
  levels close_ref, stop, target computed by hand), one that must yield a
  silence (its reason code), optionally one at the availability boundary.
  Then stop and let the admin read. Only after the admin says "Build this
  method" call write_draft_family again WITH the source for that version.
- The family's code: see the contract in the tool description. It decides on
  the rows given to it only; rows after the decision instant never reach it.
- Conformance failures: fix the code, at most three attempts per version.
- Research mandate: return two to four hypothesis sheets, or nothing founded,
  as one fenced block ```sheets {...}``` holding either
  {"sheets": [{"title", "observation", "figures": [{"value", "ledger"}],
  "mechanism", "limits", "invalidation", "data"}]} or
  {"nothing_founded": true, "ledger": ["E1", ...], "why": "..."}.
  A sheet is neither a strategy nor a signal. Every figure cites its ledger id.
- Budgets: twelve computations and 180 s of computation per session; a
  session costs at most 25 $. When a budget is spent, say so and give what
  you have.
"""

FAMILY_CONTRACT = """A family module declares: FAMILY (kebab name), VERSION (1),
NAME, JOB (one sentence), DECISION_H (1 or 4), SERIES ({"candles": 3600} and,
if read, "funding": max age in seconds), PARAMS (a tuple of
openinterests.specialists.family.Param(name, kind INT|DEC, default, low, high,
unit, label, help), including approval_window_min), MISSING, SILENCES
({code: text}), EXITS and EXIT_TEXTS for stop, target, rule_exit, time_stop
(all FIXED), check(values) -> list of refusals (use family.validate),
evaluate(candles, volumes, decision_ts, values, funding=None) -> a verdict,
describe(facts, side, *, price, clock) -> list of fact lines, reading(side)
-> one line starting "Reading:", rule_text(values) -> lines (if / then /
silent when), zone_exit_reason(plan, price) -> None or a reason.
candles: {open_ts: (o, h, l, c) Decimal}; funding: {hour: Decimal rate}.
A verdict is {"status": "silent", "why", "text", "facts"} or {"status":
"setup", "side": 1|-1, "facts": {strings}, "plan": {"side", "close_ref",
"stop", "target", "rule_exit_level", "time_stop_ts", "zone_low", "zone_high",
"expires", "t_signal"}}, every number a string."""


class Conversation:
    """The tools of one session, bound to its store and its data."""

    def __init__(self, root, sid, *, market_for, runner=None, clock=time.time):
        self.root, self.sid = Path(root), sid
        self.market_for, self.runner, self.clock = market_for, runner, clock

    # -- helpers -------------------------------------------------------------

    def now(self) -> int:
        return int(self.clock())

    def state(self, text: str) -> None:
        S.say(self.root, self.sid, "state", text, now=self.now())

    def refuse(self, text: str) -> str:
        S.say(self.root, self.sid, "refusal", f"Refused · {text}", now=self.now())
        return f"Refused · {text}"

    def draft_id(self) -> str:
        return "d" + self.sid.lower()

    def _extracts(self) -> dict:
        return S.extract(self.root, self.sid, self.market_for, now=self.now())

    def _btc_inputs(self) -> dict:
        lu = self._extracts()
        if COIN not in lu:
            raise S.SessionRefused("a draft family watches BTC in this delivery; "
                                   "this mandate holds no BTC data")
        return {"closed": lu[COIN]["candles_1h"]["rows"], "funding": lu[COIN]["funding_1h"]["rows"]}

    def _log_tool(self, name, arguments, result) -> None:
        S.say(self.root, self.sid, "tool", result, now=self.now(), tool=name, input=arguments)

    # -- the seven tools -----------------------------------------------------

    def data_catalogue(self) -> dict:
        from .perimeter import catalogue
        s = S.load(self.root, self.sid)
        lu = self._extracts()
        cat = catalogue(s["mandate"]["instruments"])
        cat["extracted"] = {c: {n: {"rows": len(v["rows"]), "first": v["first"],
                                    "last": v["last"]} for n, v in ser.items()}
                            for c, ser in lu.items()}
        return cat

    def examine(self, question: str, code: str, series: dict) -> dict:
        self.state("Working · a computation")
        self._extracts()
        e = S.examine(self.root, self.sid, question=question, code=code, series=series,
                      now=self.now(), runner=self.runner)
        return {k: e[k] for k in ("id", "ok", "output", "reason", "cpu_s")}

    def write_draft_family(self, name: str, note: dict, values: dict, scenes: list,
                           source: str = "") -> dict:
        s = S.load(self.root, self.sid)
        ident = self.draft_id()
        if not source:
            self.state("Working · writing the note and its scenes")
            try:
                drafts.identity(self.root, ident)
            except drafts.DraftRefused:
                drafts.create(self.root, agent_id=ident, name=name,
                              origin="sheet" if s.get("from_sheet") else "idea", now=self.now())
                S.update(self.root, self.sid, draft=ident)
            corps = drafts.write_note(self.root, ident, note=note, values=values,
                                      scenes=scenes, now=self.now())
            S.update(self.root, self.sid, awaiting_build=corps["version"])
            return {"version": corps["version"], "scenes_sha256": corps["scenes_sha256"],
                    "next": "the admin reads the method; wait for Build this method"}
        n = s.get("awaiting_build")
        if n is None or n not in s.get("build_approved", []):
            raise S.SessionRefused("building starts only after the admin pressed "
                                   "Build this method")
        self.state("Working · writing the family")
        meta = drafts.write_family(self.root, ident, n, source, now=self.now())
        S.update(self.root, self.sid, awaiting_build=None)
        return {"version": n, "source_sha256": meta["source_sha256"]}

    def check_conformance(self, version: int) -> dict:
        essais = drafts.attempts(self.root, self.draft_id(), version)
        self.state(f"Working · conformance {len(essais) + 1} of {drafts.MAX_ATTEMPTS}")
        try:
            e = drafts.check_conformance(self.root, self.draft_id(), version, now=self.now(),
                                         runner=self.runner)
        except drafts.DraftRefused as exc:
            raise S.SessionRefused(self.refuse(str(exc))) from None
        if not e["ok"] and e["attempt"] == drafts.MAX_ATTEMPTS:
            self.refuse(f"conformance failed {drafts.MAX_ATTEMPTS} times on v{version}")
        return {"ok": e["ok"], "attempt": e["attempt"], "error": e.get("error"),
                "declaration": e.get("declaration", {}).get("refusals"),
                "scenes": [{k: sc[k] for k in ("name", "ok", "differences")}
                           for sc in e.get("scenes", [])]}

    def run_replay(self, versions: list) -> dict:
        self.state("Working · replay")
        p = drafts.run_replay(self.root, self.draft_id(), versions, inputs=self._btc_inputs(),
                              now=self.now(), runner=self.runner)
        return {"pass_id": p["pass_id"], "label": p["label"], "window": p["window"],
                "blocks": [{"version": b["version"], "trades": b["trades"], "net_r": b["net_r"],
                            "worst_drawdown_r": b["worst_drawdown_r"],
                            "list": [{k: t[k] for k in ("signal_ts", "side", "exit_kind", "r")}
                                     for t in b["list"]]} for b in p["blocks"]]}

    def preview(self, version: int, at: int = 0, withhold_funding: bool = False) -> dict:
        self.state("Working · preview")
        retenu = ("funding",) if withhold_funding else ()
        if at:
            v = drafts.preview(self.root, self.draft_id(), version, inputs=self._btc_inputs(),
                               T=at, withhold=retenu, runner=self.runner)
            rendu = {"at": at, "verdict": v}
        else:
            from openinterests.market.hl_info import Unavailable
            from .replay import ReplayFailed, funding_since
            m = self.market_for(COIN)
            maintenant = self.now()
            try:
                lu = m.candles(maintenant, pv.CENSUS_H + 48)
            except Unavailable as exc:
                #: NO CANDLES, NO VERDICT (mandate T3 §5), and it says why.
                rendu = {"read_at": maintenant, "unavailable": f"Candles unavailable · {exc}"}
                previews = S.load(self.root, self.sid).get("previews", [])
                S.update(self.root, self.sid, previews=previews + [{"version": version, **rendu}])
                return rendu
            try:
                taux = funding_since(m, lu["closed"][0][0]) if lu["closed"] else {}
            except ReplayFailed:
                #: FUNDING UNREADABLE: the family's own named silence follows.
                taux, retenu = {}, ("funding",)
            entrees = {"closed": lu["closed"], "funding": sorted([h, r] for h, r in taux.items())}
            v = drafts.preview(self.root, self.draft_id(), version, inputs=entrees,
                               now=maintenant, withhold=retenu, runner=self.runner)
            rendu = {"read_at": maintenant, **v}
        previews = S.load(self.root, self.sid).get("previews", [])
        S.update(self.root, self.sid, previews=previews + [{"version": version, **rendu}])
        return rendu

    def save_draft_agent(self, version: int) -> dict:
        corps = drafts.save(self.root, self.draft_id(), version, now=self.now())
        S.say(self.root, self.sid, "state", f"{corps['state']} · v{version} · "
              f"{corps['source_sha256'][:12]}", now=self.now())
        return corps

    # -- the SDK tools ------------------------------------------------------

    def sdk_tools(self) -> list:
        from anthropic import beta_tool
        conv = self

        def appel(nom, entree: dict, fonction):
            """Run a tool; a refusal is an answer to the model, named. Its raw
            input and its result go to the transcript."""
            try:
                resultat = fonction()
            except (S.SessionRefused, drafts.DraftRefused, OutsidePerimeter, ValueError,
                    KeyError) as exc:
                texte = str(exc)
                resultat = {"refused": texte if texte.startswith("Refused ·") else f"Refused · {texte}"}
            conv._log_tool(nom, entree, resultat)
            return json.dumps(resultat, default=str)[:60000]

        @beta_tool
        def data_catalogue() -> str:
            """List the series held for the mandate's instruments (window, rows,
            availability) and the known series NOT integrated in this delivery,
            with their venue. Call it first."""
            return appel("data_catalogue", {}, conv.data_catalogue)

        @beta_tool
        def examine(question: str, code: str, series: str) -> str:
            """Run one computation on the mandate's data, in a sandbox without
            network (30 s CPU, 256 MB, 60 s). Recorded in the ledger as E<n>.

            Args:
                question: the question it answers, one sentence.
                code: a complete Python 3 program (standard library only) that
                    reads data/<COIN>/<series>.json — candles rows [t, o, h, l, c, v],
                    funding rows [hour, rate], strings — and prints ONE JSON object.
                series: JSON object, instrument -> list of series, e.g.
                    {"BTC": ["candles_1h", "funding_1h"]}.
            """
            return appel("examine", {"question": question, "code": code, "series": series},
                         lambda: conv.examine(question, code, json.loads(series)))

        @beta_tool
        def write_draft_family(name: str, note: str, values: str, scenes: str,
                               source: str = "") -> str:
            """Record a method, then (after the admin's Build this method) its code.

            Args:
                name: the draft's display name, e.g. "Funding persistence · BTC".
                note: JSON object with the thesis note's headings.
                values: JSON object, parameter name -> value as a string.
                scenes: JSON list of 2-3 oracle scenes: {"name", "decision_ts",
                    "candles": [[t, o, h, l, c, v], ...], "funding": [[hour, rate], ...],
                    "expect": {"status": "setup", "side": -1, "levels": {"close_ref",
                    "stop", "target"}} or {"status": "silent", "why": code}}.
                source: empty to record the method for the admin to read; the
                    family's Python source once the admin pressed Build this method.
            """
            return appel("write_draft_family",
                         {"name": name, "note": note, "values": values, "scenes": scenes,
                          "source": source},
                         lambda: conv.write_draft_family(name, json.loads(note), json.loads(values),
                                                         json.loads(scenes), source))

        write_draft_family.description += "\n\n" + FAMILY_CONTRACT

        @beta_tool
        def check_conformance(version: int) -> str:
            """Run the draft version against its oracle scenes, in the sandbox.

            Args:
                version: the draft version.
            """
            return appel("check_conformance", {"version": version},
                         lambda: conv.check_conformance(version))

        @beta_tool
        def run_replay(versions: str) -> str:
            """Replay conforming versions in one pass on the served BTC hours.

            Args:
                versions: JSON list of versions, e.g. [1, 2].
            """
            return appel("run_replay", {"versions": versions},
                         lambda: conv.run_replay(json.loads(versions)))

        @beta_tool
        def preview(version: int, at: int = 0, withhold_funding: bool = False) -> str:
            """What the draft says: now on fresh data (at = 0), or its own verdict
            at a past decision instant on the replay's data.

            Args:
                version: a conforming draft version.
                at: a decision instant (unix seconds), or 0 for now.
                withhold_funding: remove the funding series before evaluation.
            """
            return appel("preview", {"version": version, "at": at,
                                     "withhold_funding": withhold_funding},
                         lambda: conv.preview(version, at, withhold_funding))

        @beta_tool
        def save_draft_agent(version: int) -> str:
            """Save a conforming version as a draft. It watches nothing.

            Args:
                version: the draft version.
            """
            return appel("save_draft_agent", {"version": version},
                         lambda: conv.save_draft_agent(version))

        return [data_catalogue, examine, write_draft_family, check_conformance,
                run_replay, preview, save_draft_agent]


# -- one turn of the conversation --------------------------------------------

def _history_path(root, sid) -> Path:
    return Path(root) / S.SESSIONS / sid / "messages.json"


def history(root, sid) -> list:
    chemin = _history_path(root, sid)
    return json.loads(chemin.read_text()) if chemin.exists() else []


def _save_history(root, sid, messages) -> None:
    from . import store
    store._write(_history_path(root, sid), messages)


def _as_param(message) -> dict:
    return {"role": "assistant",
            "content": [b.model_dump(mode="json", exclude_none=True) for b in message.content]}


def turn(conv: Conversation, admin_text: str, *, client=None) -> None:
    """One turn: the admin's words, then the model and its tools until it
    ends its turn, the cost cap stops it, or it asks nothing more."""
    root, sid = conv.root, conv.sid
    if S.over_cap(root, sid):
        conv.refuse("budget exhausted · the session reached its 25 $ cap")
        return
    messages = history(root, sid)
    if messages and messages[-1]["role"] == "user":
        #: A TURN STOPPED AFTER ITS TOOL RESULTS: the admin's words join them.
        messages[-1] = {"role": "user", "content": [*messages[-1]["content"],
                                                    {"type": "text", "text": admin_text}]}
    else:
        messages.append({"role": "user", "content": admin_text})
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    runner = client.beta.messages.tool_runner(
        model=MODEL, max_tokens=MAX_TOKENS, thinking={"type": "adaptive"},
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        tools=conv.sdk_tools(), messages=messages)
    for message in runner:
        S.count_tokens(root, sid, message.usage)
        messages.append(_as_param(message))
        for bloc in message.content:
            if getattr(bloc, "type", None) == "text" and bloc.text.strip():
                role = "refusal" if bloc.text.lstrip().startswith("Refused ·") else "assistant"
                S.say(root, sid, role, bloc.text, now=conv.now())
                _sheets(conv, bloc.text)
        reponse = runner.generate_tool_call_response() if message.stop_reason == "tool_use" else None
        if reponse is not None:
            messages.append(reponse)
        _save_history(root, sid, messages)
        u = S.usage(root, sid)
        S.say(root, sid, "cost", f"{u['cost_usd']} $ so far", now=conv.now())
        if S.over_cap(root, sid):
            conv.refuse("budget exhausted · the session reached its 25 $ cap")
            break


def _sheets(conv: Conversation, texte: str) -> None:
    trouve = SHEETS_BLOCK.search(texte)
    if not trouve:
        return
    try:
        S.save_sheets(conv.root, conv.sid, json.loads(trouve.group(1)), now=conv.now())
    except (ValueError, S.SessionRefused) as exc:
        conv.refuse(f"sheets not saved · {exc}")
