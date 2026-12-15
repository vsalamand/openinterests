"""THE EDITOR (mandate §1.3–§1.5, lot 5): the single admin's writes on the strategy store,
as small operations on a strategy's one draft — set a criterion, add one, remove one,
move one, set the result or a risk rule — then save it as the next version, or discard
it. Every operation is validated as an editor's (`document.validate(editable=True)`):
nothing outside the catalogue or the risk bounds is ever written. Nothing here runs a
strategy, sizes an order or sends a message.

`Editor` is pure but for the store's files; `handler` wraps it as the editor process's
JSON API (`/api/strategies/…`), every write behind the dashboard's press header.
"""
from __future__ import annotations

import copy
import json
import logging
import re
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler

from openinterests.account import limits

from . import composition, configuration
from . import document as doc
from . import momentum, store, words

log = logging.getLogger(__name__)
HEADER = "X-OI-Decide"
MAX_BODY = 4096
RISK_FIELDS = ("risk_per_plan", "stop_max", "r_at_limit", "validity_hours",
               "capital_base", "min_rr_at_entry")
#: OPTIONAL RISK RULES: emptied, the field leaves the draft — no control (Vincent, 2026-10-16)
OPTIONAL_RISK = ("min_rr_at_entry",)
EXPOSURE_FIELDS = ("per_instrument", "book", "mode")
#: A NEW STRATEGY STARTS AS A WATCH on the liquid universe, no criterion yet.
NEW_RULES = {"selection": {"universe": {"markets": "all", "notional_24h_floor": "5000000"}, "criteria": []},
             #: EVERY NEW STRATEGY AIMS AT A TRADE PLAN (Builder v3 §8.7): composed, from the exploration defaults
             "result": {"kind": "plan:composed", "template": {}, "composition": copy.deepcopy(configuration.DEFAULTS)},
             "risk": {"capital_base": "reference", "risk_per_plan": "0.01", "stop_max": "0.10",
                      "r_at_limit": "2", "validity_hours": 48,
                      "exposure": {"per_instrument": "0.015", "book": "0.03", "mode": "alert"}},
             #: EVERY VERSION WRITTEN NOW IS ON ITS UNITS' CLOSES (timeframe mandate §6)
             "clock": doc.LAST_CLOSED}


def _builder(ident: str, d: dict, root=None) -> dict:
    """What the builder page reads beside the words: each criterion's builder twin (None when it
    has none: kept as it is) and the version in service."""
    from . import catalogue
    running = store.running(root).get(ident) if root is not None else None
    latest = (store.versions(root, ident) or [{}])[-1].get("version") if root is not None else None
    #: THE VERSION IN SERVICE when a newer one is saved (Vincent, 2026-10-12): « Not live », Apply
    live = store.load(root, ident, running) if running is not None and latest is not None and running != latest else None
    from . import roles, trade_top
    #: OBSERVED (swing product mandate, lot 3): the version under observation and since when, or None
    observed = store.observation(root, ident) if root is not None else None
    #: AN ABSTENTION'S TWIN IS ITS ABSTENTION CONDITION (Vincent, 2026-10-14): the sheet edits what the author set
    return {"builder": [catalogue.as_builder(roles.flip(c) if c.get("role") == roles.ABSTAIN else c)
                        for c in d["selection"]["criteria"]], "running": running,
            "latest": latest, "live": live, "observed": observed,
            #: THE ROLES each criterion may take, and their words (lot 6a)
            "roles": [list(roles.allowed(c, doc.last_closed(d))) if c.get("element") in roles.ELEMENTS else []
                      for c in d["selection"]["criteria"]],
            #: the words of the version's own roles: Setup and Entry on its units' closes, Trigger before
            "role_words": {k: roles.WORDS[k] for k in (roles.ROLES_V2 if doc.last_closed(d) else roles.ROLES)},
            #: CONFIGURATION → ENTRY (timeframe mandate): the version's configuration and entry as the reader reads
            #: them, and what it still lacks to be activated
            "configuration": configuration.read(d), "incomplete": configuration.incomplete(d),
            #: an abstention's card reads what makes the strategy abstain, never the rule it stores
            "abstains": [trade_top.abstain_rule(c) if c.get("role") == roles.ABSTAIN else None
                         for c in d["selection"]["criteria"]]}


class Refused(Exception):
    """An operation refused, nothing written; its message says why, for the page."""


def _as_stored(given: dict, role) -> dict:
    """THE CRITERION AS THE VERSION STORES IT, from the one the Builder sends — always as its author reads it. An
    abstention is sent as its ABSTENTION CONDITION (« 24h change above 30 % », Vincent 2026-10-14) and stored as
    its exact complement (« at most 30 % »), the criterion that must pass: the evaluation never changes."""
    from . import roles
    c = {k: given[k] for k in ("element", "params", "comparison", "values")}
    if role == roles.ABSTAIN:
        if c["comparison"] not in roles.COMPLEMENT:
            raise Refused("an abstention is above, below, at most or at least a value")
        c = roles.flip(c)
    return dict(c, role=role) if role is not None else c


def _v2(rules: dict) -> dict:
    comp = rules["result"].get("composition")
    if not (doc.last_closed(rules) and configuration.is_v2(comp)):
        raise Refused("only a version on its units' closes has a configuration and an entry")
    return comp


def _derive(rules: dict) -> list:
    """THE SETUP'S KIND FOLLOWS ITS RULES (Vincent, checkpoint A, 2026-10-17): a structure when an A–B–C (a short's
    A′–B′–C′) is among the Setup rules, a signal otherwise — never chosen apart from them. What depended on the kind
    left behind is replaced and said: the stop beyond C or beyond the signal candle, an exit at C or at the signal
    candle. Returns what changed, in words."""
    comp = rules["result"].get("composition")
    if not (doc.last_closed(rules) and configuration.is_v2(comp)):
        return []
    abc = any(c.get("role") == "setup" and c.get("enabled") is not False
              and c["element"] in ("m.structure_abc", "m.structure_abc_short") for c in rules["selection"]["criteria"])
    kind, said = "structure" if abc else "signal", []
    if comp["configuration"]["kind"] == kind:
        return said
    comp["configuration"]["kind"] = kind
    if kind == "signal" and "invalidation" in comp["configuration"]:
        kept = [x for x in comp["configuration"]["invalidation"] if x.get("of") != "b"]
        if len(kept) != len(comp["configuration"]["invalidation"]):
            said.append("the invalidation at B removed")
        comp["configuration"]["invalidation"] = kept
    if kind == "signal" and comp["stop"].get("kind") == "c":
        comp["stop"] = {"kind": "signal_extreme"}
        said.append("the stop now beyond the signal candle")
    if kind == "structure" and comp["stop"].get("kind") == "signal_extreme":
        comp["stop"] = {"kind": "c"}
        said.append("the stop now beyond C")
    level = (comp.get("after_fill") or {}).get("level")
    if (kind == "signal" and level == "c") or (kind == "structure" and level == "signal_candle"):
        comp["after_fill"] = {"kind": "hold"}
        said.append("the exit rule now Stop · Target")
    return [("A-B-C added to the setup" if abc else "A-B-C no longer in the setup")] + said


def _confirmation_follows(rules: dict) -> None:
    """THE CONFIRMATION IS ITS RULES (Builder cadrage 42, § 1, in the contract's form): optional — none, the trade is
    proposed at the Setup's close; one rule or more, all true at one close of its unit, the trade proposed at that close.
    The entry's kind follows them, never chosen apart; their unit is the first rule's."""
    comp = (rules.get("result") or {}).get("composition")
    if not configuration.is_v2(comp) or comp.get("ends") != configuration.CONTRACT:
        return
    on = [c for c in rules["selection"]["criteria"] if c.get("role") == "entry" and c.get("enabled") is not False]
    e = comp["entry"]
    keep = {k: e[k] for k in ("max_over",) if k in e}
    if on and e["kind"] != "trigger":
        tf = configuration.unit(on[0]) or comp["configuration"]["timeframe"]
        comp["entry"] = {"kind": "trigger", "timeframe": tf, "max_over": keep.get("max_over", configuration.DEFAULT_MAX_OVER)}
    elif not on and e["kind"] == "trigger":
        order = e.get("order")
        comp["entry"] = {"kind": "confirmation", "max_over": keep.get("max_over", configuration.DEFAULT_MAX_OVER),
                         **({"order": order} if order and order.get("price") != "breakout_level" else {})}


def _configure(rules: dict, cfg: dict) -> None:
    """THE SETUP'S UNIT AND WRITTEN INVALIDATIONS SET AT ONCE (timeframe mandate §1): its rules moved to its unit; a
    trigger on a unit longer than the new one brought to it. Its kind follows its rules (`_derive`)."""
    comp = _v2(rules)
    comp["configuration"] = {"kind": comp["configuration"]["kind"], "timeframe": cfg["timeframe"]}
    if cfg.get("invalidation"):
        comp["configuration"]["invalidation"] = list(cfg["invalidation"])
    w = {"1h": "1h", "4h": "4h", "Daily": "1D"}[cfg["timeframe"]]
    crit = rules["selection"]["criteria"]
    from . import registry
    for c in crit:
        if c.get("role") == "setup" and registry.generic(c["element"]) and configuration.unit(c) is not None:
            c["params"]["candle" if c["element"] == "level.condition" else "window"] = (
                {"1h": "1H", "4h": "4H", "Daily": "1D"}[cfg["timeframe"]] if c["element"] == "level.condition" else w)
    e = comp["entry"]
    if e["kind"] == "trigger" and configuration.STEP[e["timeframe"]] > configuration.STEP[cfg["timeframe"]]:
        _enter(rules, dict(e, timeframe=cfg["timeframe"]), None)


def _enter(rules: dict, entry: dict, criterion: "dict | None") -> None:
    """THE ENTRY SET AT ONCE: at the confirmation — its Entry criteria removed — or a trigger, its criterion (given,
    or the one it has) on the entry's unit, its wait written (proposed 10 a structure, 3 a signal)."""
    comp = _v2(rules)
    crit = rules["selection"]["criteria"]
    #: HOW TO ENTER (Mainnet readiness plan, M3, lot P4): a limit's rule, or at once — the attribute's absence
    order = {"order": dict(entry["order"])} if entry.get("order") else {}
    if entry["kind"] == "confirmation":
        comp["entry"] = {"kind": "confirmation", "max_over": str(entry.get("max_over", configuration.DEFAULT_MAX_OVER)),
                         **order}
        crit[:] = [c for c in crit if c.get("role") != "entry"]
        return
    tf = entry["timeframe"]
    comp["entry"] = {"kind": "trigger", "timeframe": tf,
                     "wait": str(entry.get("wait") or configuration.PROPOSED_WAIT[comp["configuration"]["kind"]]),
                     "max_over": str(entry.get("max_over", configuration.DEFAULT_MAX_OVER)), **order}
    if criterion is not None:
        crit[:] = [c for c in crit if c.get("role") != "entry"]
        crit.append(_as_stored(criterion, "entry"))
    from . import registry
    for c in crit:
        if c.get("role") == "entry" and registry.generic(c["element"]):
            if c["element"] == "level.condition":
                c["params"]["candle"] = {"1h": "1H", "4h": "4H", "Daily": "1D"}[tf]
            elif "window" in c["params"]:
                c["params"]["window"] = {"1h": "1h", "4h": "4h", "Daily": "1D"}[tf]


_CRIT = re.compile(r"^\$\.selection\.criteria\[(\d+)\](?:\.(\S+))?: (.*)$")
_RISK = re.compile(r"^\$\.risk\.(?:exposure\.)?(\w+): (.*)$")


def plain(message: str, rules: dict) -> str:
    """A refusal in the words of what to fix, never the document's structure (UX review
    2026-10-09): « RSI 14: enter a number », not « $.selection.criteria[1].values: … »."""
    from openinterests.ideas.strategies import catalogue
    from openinterests.app import edit_page
    out = []
    for part in message.split("; "):
        m = _CRIT.match(part)
        if m:
            i, field, said = int(m.group(1)), m.group(2) or "", m.group(3)
            crit = rules["selection"]["criteria"]
            label = words.LABELS.get(crit[i]["element"], ("This criterion",))[0] if i < len(crit) else "This criterion"
            if field == "values" and said == "a list of decimal strings":
                said = "enter a number"
            elif field == "values" and " takes " in said:
                n = said.rsplit(" ", 1)[-1]
                said = "no value" if n == "0" else f"enter {n} value{'s' if n != '1' else ''}"
            elif field.startswith("params."):
                k = field.split(".", 1)[1]
                said = f"{catalogue.PARAM_LABELS.get(k, k)}: " + re.sub(r"^'[^']*' (is )?", "", said)
            out.append(f"{label}: {said}")
            continue
        m = _RISK.match(part)
        if m:
            name = {r[0]: r[1] for r in edit_page.RISK}.get(m.group(1), m.group(1).replace("_", " "))
            out.append(f"{name}: " + re.sub(r"^'[^']*' ", "", m.group(2)))
            continue
        out.append(re.sub(r"^\$\.[\w.\[\]]+: ", "", part))
    return "; ".join(out)


def _now(clock) -> str:
    return datetime.fromtimestamp(clock(), timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class Editor:
    def __init__(self, root, *, clock=time.time):
        self.root, self.clock = root, clock

    def catalogue(self) -> dict:
        out, lib = [], {}
        on = store.following(self.root)
        from openinterests.app import idea_list
        shown = idea_list.allowed(self.root)
        for s in store.strategies(self.root):
            #: A STRATEGY NOT SAVED YET, OR ARCHIVED, IS ITS OWNER'S (plan A2, lot L3; plan A4, lot 1, Codex adversarial
            #: review of ef8c6a33): the catalogue is the public one and the account's own — the operator's too (plan A6,
            #: lot 1, Codex adversarial review of 74749e88), its ids and names included
            if s["id"] not in shown:
                continue
            if store.simple(self.root, s["id"]):        # the four parts' Builder's (Trade Ideas, lot F)
                #: THE LIBRARY'S STATES NOW (lot 4): the minute's page corrected at once after a follow or an archive
                lib[s["id"]] = {"followed": s["id"] in on, "archived": "archived_at" in s}
                continue
            vs = store.versions(self.root, s["id"])
            d = store.draft(self.root, s["id"])             # its owner's only (`store.owner_asks`)
            out.append({"id": s["id"], "name": s["name"], "versions": [v["version"] for v in vs],
                        "running": store.running(self.root).get(s["id"]), "draft": d is not None,
                        "observed": store.observed(self.root).get(s["id"]),
                        "archived": "archived_at" in s})
        #: THE OWNER'S STRATEGIES NEVER SAVED, rows for the library everybody reads (plan A3, lot 2)
        from openinterests.ideas.strategies import library
        rows = library.own_rows(self.root)
        #: THE ACCOUNT IT ANSWERS FOR (plan A3, lot 2; Codex on 3611a104): the page never puts it beside another's part
        from openinterests.account import files as account_files
        who = account_files.asking(self.root)
        return {"strategies": out, "library": lib, **({"rows": rows} if any(rows.values()) else {}),
                "account": who.lower() if isinstance(who, str) else None}

    def _owner(self, ident) -> None:
        """A STRATEGY'S DRAFT, ITS PREVIEW, ITS SCANS AND WHAT IT PRODUCED ARE ITS OWNER'S (plan A2, lot L3; plan A6,
        lot 2: strategy by strategy, `store.owns`): not found for any other account, as one that does not exist."""
        try:
            if store.owns(self.root, ident):
                return
        except store.StoreRefusal:
            pass
        raise Refused("not found")

    def _base(self, ident) -> dict:
        self._owner(ident)
        d = store.draft(self.root, ident)
        if d is not None:
            return d
        vs = store.versions(self.root, ident)
        if not vs:
            raise Refused(f"{ident} has neither a version nor a draft")
        return vs[-1]

    def draft(self, ident) -> dict:
        """The strategy's draft as it stands, or its latest version to start one from — with
        its words, so the page never words a criterion itself."""
        self._owner(ident)
        if store.simple(self.root, ident):
            raise Refused("a simple strategy opens in the Builder of its four parts")
        d = store.draft(self.root, ident)
        shown = d or self._base(ident)
        return {"draft": d, "base": None if d else shown, "words": words.of(shown), **_builder(ident, shown, self.root),
                "archived": store.archived(self.root, ident), "name": store.name(self.root, ident),
                "scannable": self._scannable(ident),
                #: WHAT SAVE AND APPLY WOULD CONVERT (Playbook v15 review): said where they adopt it, never silent
                "converts": self._converts(ident, d) if d is not None else [],
                "applies_converts": self._applies_converts(ident)}

    def _converts(self, ident, rules) -> list:
        """The behaviour a draft on its units' closes changes against the latest saved version, when that one is a
        version before (`configuration.upgrade_effects`); none otherwise."""
        vs = store.versions(self.root, ident)
        if not vs or not doc.last_closed(rules):
            return []
        return configuration.upgrade_effects(vs[-1])

    def _applies_converts(self, ident) -> list:
        """The same against the version in service, when Apply would replace a version before by a newer one."""
        running = store.running(self.root).get(ident)
        vs = store.versions(self.root, ident)
        if running is None or not vs or vs[-1].get("version") == running or not doc.last_closed(vs[-1]):
            return []
        return configuration.upgrade_effects(store.load(self.root, ident, running))

    def _scannable(self, ident) -> bool:
        """The Scan button only where the server takes a scan: an active strategy, Momentum included."""
        return store.running(self.root).get(ident) is not None

    def edit(self, ident, op: dict) -> dict:
        """One operation on the draft (made from the latest version when none exists). EVERY VERSION WRITTEN AFTER
        THE TIMEFRAME MANDATE IS ON ITS UNITS' CLOSES (§6): a draft of a version before is upgraded at its first edit
        (`configuration.upgrade`) — the version before itself is never rewritten, and keeps its behaviour until an
        explicit Apply of the new one."""
        before = copy.deepcopy(doc.rules(self._base(ident)))
        converting = ((before.get("result") or {}).get("composition") or {}).get("ends") != configuration.CONTRACT
        rules = configuration.upgrade(before)
        crit = rules["selection"]["criteria"]
        kind = op.get("op")
        try:
            if kind == "set":
                c = crit[int(op["index"])]
                for k in ("comparison", "values", "params"):
                    if k in op:
                        c[k] = op[k]
            elif kind == "add":
                crit.insert(int(op.get("index", len(crit))), _as_stored(op["criterion"], op["criterion"].get("role")))
            elif kind == "replace":                     # the builder rewrites a criterion whole
                i = int(op["index"])
                was_off, was = crit[i].get("enabled") is False, crit[i].get("role")
                #: ITS ROLE (lot 6a): the one chosen, else the one it had
                crit[i] = _as_stored(op["criterion"], op["criterion"].get("role", was))
                if was_off:                                 # rewriting an inactive one keeps it inactive
                    crit[i]["enabled"] = False
            elif kind == "toggle":                      # inactive, its settings kept; or on again
                c = crit[int(op["index"])]
                if op["enabled"]:
                    c.pop("enabled", None)
                else:
                    c["enabled"] = False
            elif kind == "remove":
                crit.pop(int(op["index"]))
            elif kind == "move":
                crit.insert(int(op["to"]), crit.pop(int(op["index"])))
            elif kind == "result":
                template = op.get("template")
                if template is None:
                    #: A PLAN CARRIES ITS OWN TEMPLATE (activation mandate §2.1b): no strategy is built
                    #: from Momentum's; a structure plan without one is refused
                    template = rules["result"]["template"]
                    if not template and op["kind"] == "plan:4h-structure-long":
                        raise Refused("a structure plan carries its own template: compose the plan instead")
                rules["result"] = {"kind": op["kind"], "template": dict(template)}
                if op["kind"] == "plan:composed":            # the exploration defaults, labelled as such
                    defaults = configuration.DEFAULTS if doc.last_closed(rules) else composition.DEFAULTS
                    rules["result"] = {"kind": "plan:composed", "template": {},
                                       "composition": copy.deepcopy(op.get("composition") or defaults)}
            elif kind == "compose":                         # one module of a composed plan
                comp = rules["result"].get("composition")
                if comp is None:
                    raise Refused("only a composed plan has modules to set")
                #: one module, or several at once — an entry changed with the stop it needs
                changes = op.get("modules") or {op["module"]: op["value"]}
                for module, value in changes.items():
                    if module not in ("direction", "configuration", "entry", "stop", "target", "validity", "after_fill"):
                        raise Refused(f"{module!r} is not a module of a plan")
                    comp[module] = value
            elif kind == "configure":                       # CONFIGURATION → ENTRY: the configuration and its Setup
                _configure(rules, op["configuration"])
            elif kind == "enter":                           # the entry and its Entry criterion, at once
                _enter(rules, op["entry"], op.get("criterion"))
            elif kind == "risk":
                if op["field"] in OPTIONAL_RISK and op["value"] in (None, ""):
                    rules["risk"].pop(op["field"], None)
                elif op["field"] in EXPOSURE_FIELDS:
                    rules["risk"]["exposure"][op["field"]] = op["value"]
                elif op["field"] in RISK_FIELDS:
                    rules["risk"][op["field"]] = op["value"]
                else:
                    raise Refused(f"{op['field']!r} is not a risk rule")
            elif kind == "universe":
                if op["field"] not in ("markets", "notional_24h_floor", "allow"):
                    raise Refused(f"{op['field']!r} is not a universe field")
                if op["field"] == "allow" and op["value"] is None:
                    rules["selection"]["universe"].pop("allow", None)       # every market again
                elif op["field"] == "allow":
                    names = [a.strip() for a in op["value"]]
                    rules["selection"]["universe"]["allow"] = [
                        a if ":" in a else a.upper() for a in dict.fromkeys(x for x in names if x)]
                else:
                    rules["selection"]["universe"][op["field"]] = op["value"]
            else:
                raise Refused(f"unknown operation {kind!r}")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise Refused(f"operation {kind!r} malformed ({type(exc).__name__})") from None
        #: A PLAN OF THEN SENT FOR A VERSION BEFORE (its page shown before the first edit): read in this draft's form,
        #: its configuration its entry of then, entered at the confirmation, its other modules as chosen
        rules = configuration.upgrade(rules)
        if converting:
            #: A VERSION BEFORE, CONVERTED BY THIS EDIT (Builder cadrage 42, § 4, § 7): its definition's invalidation,
            #: implied until now, kept written — whatever the operation sends
            configuration.keep_definition(rules)
        #: ONE ROLE CHOSEN, every other criterion takes its default (lot 6a); none chosen, nothing changes — a version
        #: on its units' closes reads its Setup and Entry: each criterion takes its role (timeframe mandate)
        from . import roles
        roles.fill(crit, v2=doc.last_closed(rules))
        _confirmation_follows(rules)
        changed = _derive(rules)
        #: A DRY RUN (Vincent, checkpoint A): what the operation would change, said in the sheet before it is confirmed
        if op.get("dry"):
            try:
                store.edit(self.root, ident, rules=rules, now=_now(self.clock), dry=True)
            except store.StoreRefusal as exc:
                raise Refused(plain(str(exc), rules)) from None
            seen = dict(self._base(ident), **rules)
            return {"changed": changed, "incomplete": configuration.incomplete(seen), "dry": True,
                    "converts": self._converts(ident, rules)}
        try:
            d = store.edit(self.root, ident, rules=rules, now=_now(self.clock))
            return {"draft": d, "words": words.of(d), **_builder(ident, d, self.root), "changed": changed,
                    "converts": self._converts(ident, d)}
        except store.StoreRefusal as exc:
            raise Refused(plain(str(exc), rules)) from None

    def save(self, ident) -> dict:
        try:
            v = store.save(self.root, ident, now=_now(self.clock))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        return {"version": v}

    def archive(self, ident) -> dict:
        try:
            return {"archived": store.archive(self.root, ident, now=_now(self.clock))}
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None

    #: ACTIVATION, Vincent's act from the Builder (activation mandate §2.1)
    def activate(self, ident) -> dict:
        try:
            store.activate(self.root, ident, now=_now(self.clock))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        return self.draft(ident)

    def apply(self, ident) -> dict:
        try:
            store.apply(self.root, ident, now=_now(self.clock))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        return self.draft(ident)

    def deactivate(self, ident) -> dict:
        try:
            store.deactivate(self.root, ident, now=_now(self.clock))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        return self.draft(ident)

    # -- the library's acts (Strategies, lot 4): none reads or touches an order or a position ------------------------
    def _owner_only(self, ident, act: str) -> None:
        """ONLY ITS OWNER (plan A6, lot 1): told so of a public strategy; any other not its own — never saved, archived —
        answered as one that does not exist (Codex adversarial review of 74749e88)."""
        from openinterests.app import idea_list
        try:
            if not store.owns(self.root, ident):
                if ident in idea_list.public(self.root):
                    raise Refused(f"only its owner can {act} it: duplicate it to make your own")
                raise Refused(f"no strategy {ident!r}")
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None

    def follow(self, ident) -> dict:
        try:
            #: ITS SERVICE SAID WITH IT (lot 4 review, IMPORTANT 5): a strategy followed but inactive gives no idea
            return {"id": ident, "followed": ident in store.follow(self.root, ident, now=_now(self.clock)),
                    "active": ident in store.observed(self.root)}
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None

    def unfollow(self, ident) -> dict:
        try:
            return {"id": ident, "followed": ident in store.unfollow(self.root, ident, now=_now(self.clock))}
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None

    def delete(self, ident) -> dict:
        try:
            from openinterests.ideas.strategies.library import history
            return store.delete(self.root, ident, now=_now(self.clock), history=history(self.root, ident))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None

    def counts(self, body: dict) -> dict:
        """The picker's « markets now » (`picker.counts`): read only."""
        from openinterests.ideas.strategies import picker
        return picker.counts(self.root, body.get("items") or [], now_ms=int(self.clock() * 1000))

    #: OBSERVATION, Vincent's act from the Builder (swing product mandate, lot 3)
    def observe(self, ident) -> dict:
        if store.simple(self.root, ident):              # a simple strategy's service is its owner's (lot 4)
            self._owner_only(ident, "change")
        try:
            store.observe(self.root, ident, now=_now(self.clock))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        if store.simple(self.root, ident):              # the Playbook's switch (Trade Ideas mandate §6.1)
            return {"id": ident, "observed": store.observed(self.root).get(ident)}
        return self.draft(ident)

    def unobserve(self, ident) -> dict:
        if store.simple(self.root, ident):
            self._owner_only(ident, "change")
        try:
            store.unobserve(self.root, ident, now=_now(self.clock))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        if store.simple(self.root, ident):              # the Playbook's switch (Trade Ideas mandate §6.1)
            return {"id": ident, "observed": store.observed(self.root).get(ident)}
        return self.draft(ident)

    def observed(self, ident) -> dict:
        """WHAT THE OBSERVED VERSION PRODUCED since its observation started, newest first, each with its reasons
        in the Builder's words: a plan's passing criteria, or why a market it selected gave none."""
        self._owner(ident)
        from openinterests.ideas import observed as obs
        o = store.observation(self.root, ident)
        if o is None:
            return {"observed": None, "records": []}
        rows = []
        for r in obs.read(self.root, ident, since=o["since"]):
            row = {"kind": r["kind"], "instrument": r["instrument"], "close": r["close"]}
            if r["kind"] == "plan":
                row.update(direction=r["direction"], entry=r["entry"]["worst_entry"], stop=r["stop"],
                           target=r["target"]["price"],
                           #: THE CRITERIA THAT PASSED, by their names: the engine's raw values wait for lot 1's words
                           reasons=[" · ".join(dict.fromkeys(v.get("label") or v["element"] for v in r["verdicts"]))])
            else:
                head, _, rest = r["why"].partition(": ")
                label = words.LABELS.get(head)
                row["reasons"] = [f"{label[0]} · {rest}" if label and rest else r["why"]]
            rows.append(row)
        #: BY MARKET (UX-1, Vincent 2026-10-14): its newest line first, the markets by their newest line
        markets = {}
        for row in rows:
            markets.setdefault(row["instrument"], []).append(row)
        return {"observed": o, "records": rows,
                "markets": [{"instrument": k, "records": v} for k, v in markets.items()]}

    def restore(self, ident) -> dict:
        try:
            return {"restored": store.restore(self.root, ident)}
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None

    def rename(self, ident, body: dict) -> dict:
        try:
            store.rename(self.root, ident, str(body.get("name", "")))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        return self.draft(ident)

    def scan_state(self, ident) -> dict:
        self._owner(ident)
        from . import engine
        return {"pending": engine.pending(self.root, ident), "last": engine.last_scan(self.root, ident)}

    def scan(self, ident, body: dict) -> dict:
        """SCAN NOW (Vincent, 2026-10-10): an admin's test on the markets named — a request only,
        the engine's unit scans; no read here."""
        from . import engine
        try:
            coins = body.get("coins") if isinstance(body.get("coins"), list) else []
            engine.request_scan(self.root, ident, coins, now=_now(self.clock), telegram=body.get("telegram") is not False)
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        return self.scan_state(ident)

    def discard(self, ident) -> dict:
        store.discard(self.root, ident)
        return {"discarded": True}

    def simple(self, ident, body: dict) -> dict:
        """A SIMPLE STRATEGY SAVED FROM ITS BUILDER (Trade Ideas mandate §6.4): its rules from its fields
        (`starting.simple_rules`), created when new — then active and followed by its author (decision 7) —, else its
        draft then « Save »: a new version, which an active strategy serves at once, its ideas already born keeping theirs
        (§6.3), and a paused one does not."""
        from . import starting
        try:
            rules = starting.simple_rules(body.get("fields") or {})
        except ValueError as exc:
            raise Refused(str(exc)) from None
        #: 60 CHARACTERS, the store's rename (lot 4: « Short build-up · Breakdown (copy) » is 33)
        name = " ".join(str(body.get("name") or "").split())[:60] or starting.default_name(body.get("fields") or {})
        known = {s["id"] for s in store.strategies(self.root)}
        #: ITS OWN NAMES ONLY (plan A6, lot 3): another account's never refuses one, never says it exists
        taken = store.own_names(self.root, but=None if body.get("new") else ident)
        if name.casefold() in taken:
            #: ONE NAME, ONE STRATEGY (`store.rename`'s rule): a name the Builder wrote takes the next free one (« · 2 »);
            #: a name the user wrote is refused — before anything is written (re-review of UX-I2)
            if not body.get("auto"):
                raise Refused(f"another strategy is already named {name}")
            base, k = name[:28], 2
            while f"{base} {k}".casefold() in taken:
                k += 1
            name = f"{base} {k}"
        if body.get("new"):
            #: A NEW STRATEGY IS NEW (independent review, UX-I2): « + New strategy » and « Duplicate » never change one that
            #: exists — its id the server's, whatever the page sends (plan A6, lot 3)
            ident = store.new_id(self.root, name)
        elif ident not in known:
            raise Refused("no such strategy")
        else:
            #: ONLY ITS OWNER EDITS IT (Vincent, 2026-11-13); anyone duplicates it, the copy theirs
            self._owner_only(ident, "edit")
            #: EVERYTHING CHECKED BEFORE ANYTHING IS WRITTEN (lot 4 review, IMPORTANT 4: a second tab's Save over an
            #: archived strategy wrote its version 2, then refused): archived, and a version saved since the edit began
            if store.archived(self.root, ident):
                raise Refused("this strategy was archived: restore it first")
            vs = store.versions(self.root, ident)
            if body.get("base") is not None and vs and vs[-1]["version"] != body["base"]:
                raise Refused(f"changed elsewhere since you opened it (version {vs[-1]['version']}): reload")
        why = store.contradiction(rules)
        #: A NEW STRATEGY SAVED IS ACTIVE; AN EDIT NEVER SWITCHES THE SERVICE (decision 7, Vincent, 2026-11-21: « Oui ; une
        #: modification ne réactive pas une stratégie en pause »): an active one serves its new version, a paused one
        #: stays paused — whatever a page sends (a former Builder's « active »); the strategy's page pauses and resumes
        serve = bool(body.get("new")) or ident in store.observed(self.root)
        why = why or (store.cadence(rules) if serve else None)
        if why:
            raise Refused(why)
        try:
            if ident not in known:
                store.create(self.root, ident=ident, name=name, rules=rules, now=_now(self.clock))
            else:
                store.edit(self.root, ident, rules=rules, now=_now(self.clock))
                if store.name(self.root, ident) != name:
                    store.rename(self.root, ident, name)
            v = store.save(self.root, ident, now=_now(self.clock))
            if ident in store.observed(self.root) and store.observed(self.root)[ident] != v["version"]:
                store.unobserve(self.root, ident, now=_now(self.clock))
                store.observe(self.root, ident, now=_now(self.clock))
            if ident not in known:
                #: ONCE SAVED, ACTIVE AND FOLLOWED BY ITS AUTHOR (decision 7): its ideas born and notified to them
                store.observe(self.root, ident, now=_now(self.clock))
                store.follow(self.root, ident, now=_now(self.clock))
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None
        return {"id": ident, "version": v["version"], "name": name}

    def create(self, ident, name) -> dict:
        try:
            return {"draft": store.create(self.root, ident=ident, name=name, rules=copy.deepcopy(NEW_RULES),
                                          now=_now(self.clock))}
        except store.StoreRefusal as exc:
            raise Refused(str(exc)) from None


ROUTE = re.compile(r"^/api/strategies(?:/(?P<id>[a-z0-9-]+)(?:/(?P<verb>draft|edit|save|discard|preview|archive|restore|activate|deactivate|observe|unobserve|observed|apply|rename|scan|simple|follow|unfollow|delete))?)?$")
#: A STRATEGY'S READS AND ACTS, BY METHOD; THE EDITOR'S OWN ROUTES
GET_VERBS = ("draft", "preview", "scan", "observed")
POST_VERBS = ("edit", "save", "discard", "archive", "restore", "activate", "deactivate", "apply", "rename", "scan",
              "observe", "unobserve", "simple", "follow", "unfollow", "delete")
POST_PATHS = ("new", "preview", "ideas-preview", "levels", "assisted", "counts", "key-levels")


#: THE OPENING (plan A6, lot 9): what any signed-in account does with simple strategies — follow and unfollow anyone's
#: public one; make one, new or a copy, and save it — its name with it —, switch it on and off, archive, restore, delete
#: its own (each judged strategy by strategy, `store.owns`); the Builder's Check and its counts. The composed strategies'
#: routes, in pause, stay the trader's — `rename` among them, the former Builder's (a simple one is renamed at its Save).
#: A MANUAL TRADE'S PROPOSED PRICES (`manual_assist`, read only) any account's too (scene S-A rehearsal, 2026-11-19: a beta
#: account's Stop and Target windows said « Not read »; UX-B1's inventory: the price windows « same »)
OPEN_VERBS = ("follow", "unfollow", "simple", "observe", "unobserve", "archive", "restore", "delete")
OPEN_PATHS = ("ideas-preview", "counts", "assisted")
#: THE CHART'S KEY LEVELS ANYONE'S, A VISITOR TOO (Vincent, 2026-12-15, « oui » to « rendre les key levels visibles sans
#: connexion »: signed out since the day before, his asset page drew the candles and none of the levels, each minute's
#: read answered 401): market data, as the candles; the market named alone reaches `manual_assist`
MARKET_PATHS = ("key-levels",)


def _routes() -> dict:
    """EVERY ROUTE OF THE EDITOR AND WHOM IT ANSWERS (plan A2, lot L3; `openinterests.account.request`): a strategy's
    page anyone, a visitor too, as it may read it (plan A6, lots 9 and 10); the catalogue and the simple strategies'
    acts any signed-in account, as its own (`OPEN_VERBS`, `OPEN_PATHS`); every other read and write — the composed
    strategies' — only the trader's account. A route this table does not name is not found."""
    from openinterests.account.request import MARKET, OWN, TRADER
    get = {"/api/strategies/page": MARKET, "/api/strategies": OWN, "/api/strategies/<id>": TRADER,
           **{f"/api/strategies/<id>/{v}": TRADER for v in GET_VERBS}}
    post = {**{f"/api/strategies/{p}": MARKET if p in MARKET_PATHS else OWN if p in OPEN_PATHS else TRADER
               for p in POST_PATHS},
            **{f"/api/strategies/<id>/{v}": OWN if v in OPEN_VERBS else TRADER for v in POST_VERBS}}
    return {**{("GET", p): k for p, k in get.items()}, **{("POST", p): k for p, k in post.items()}}


ROUTES = _routes()


def route_of(method: str, path: str) -> "str | None":
    """The table's route a request's path is, `<id>` for a strategy's id; None, none."""
    if "<" not in path and (method, path) in ROUTES:
        return path
    m = ROUTE.match(path)
    if m is None:
        return None
    key = ("/api/strategies/<id>" + (f"/{m['verb']}" if m["verb"] else "")) if m["id"] else "/api/strategies"
    return key if (method, key) in ROUTES else None


def page(root, path: str) -> "str | None":
    """A page of Strategies at `path`, rendered now, with the account chip and its risk dot as the minute's render
    sets them (`scripts/machine/paper.py`): read only."""
    import contextlib
    from openinterests.app import ui
    from openinterests.app import playbook
    try:
        from openinterests.account import files as account_files, profile as mb_profile
        #: THE REQUEST'S ACCOUNT (plan A2, lot L3), never read in the trader's state
        ctx = ui.account(account_files.asking(root), lambda: mb_profile.risk_steps(root))
    except Exception:                                   # noqa: BLE001 — no chip rather than no page
        ctx = contextlib.nullcontext()
    with ctx:
        return playbook.page_at(root, path)


#: THE ROUTES THAT WRITE A STRATEGY (its rules, its name, its draft, its service, its archive, its scan), its owner's
OWNED = frozenset({"edit", "save", "discard", "archive", "restore", "activate", "deactivate", "apply", "rename", "scan",
                   "observe", "unobserve", "simple", "delete"})


def handler(editor: Editor, *, preview=None, levels=None, assisted=None, ideas_preview=None):
    """The editor process's HTTP handler: reads open, every write behind the press header."""

    class API(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            return

        def _serve(self, method: str, run):
            """EACH REQUEST NAMES ITS ACCOUNT, ITS FOLLOWS AND ITS PROFILE WITH IT, BEFORE ANYTHING IS READ (plan A2, lots
            L2–L3): the one seam (`openinterests.account.request.ask`), or the route refused — not found, 401 without an
            account, 403 for the store's owner's route asked by another account; and who owns a strategy here: the
            store's owner, the trader's account, alone."""
            from openinterests.account import request
            from openinterests.account import files as af
            kind = ROUTES.get((method, route_of(method, self.path.split("?")[0])))
            if kind is None:
                return self._send(404, {"say": "Not found."})
            who, refused = request.ask(self.headers, editor.root, kind)
            if refused is not None:
                return self._send(refused, {"say": "Not signed in." if refused == 401 else "Refused."})
            with af.serving(who):
                return run()

        def do_GET(self):
            return self._serve("GET", self._get)

        def do_POST(self):
            return self._serve("POST", self._post)

        def _send(self, code, body):
            data = json.dumps(body, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _page(self):
            """A PAGE OF STRATEGIES, NOW (lot 4 review, BLOCKER 1): `?path=watchlist/<id>/` — the copy just saved, the
            library after an archive — rendered from the store at once (`playbook.page_at`). No such page: 410 for a
            strategy deleted or an archived one's Builder, 404 otherwise, each sending on (`playbook.missing`) — the
            dashboard serves its answer, never the minute's old file; 503 when it cannot render (the file then)."""
            from urllib.parse import parse_qs, urlsplit
            from openinterests.app import ui
            from openinterests.app import notifications_page, playbook
            path = (parse_qs(urlsplit(self.path).query).get("path") or [""])[0]
            try:
                if playbook.rel_of(path) == notifications_page.HREF.strip("/") + "/":
                    #: NOTIFICATIONS BY SESSION (Testnet switch, lot B): the operator's without a trader; else refused
                    #: in JSON, never a page — the dashboard then answers as it does without an editor
                    html, status = notifications_page.for_session(editor.root), 200
                    if html is None:
                        return self._send(403, {"say": "Refused."})
                else:
                    html, status = page(editor.root, path), 200
                if html is None:
                    status, href = playbook.missing(editor.root, path)
                    html = ui.redirect(href)
            except Exception:                           # noqa: BLE001 — the minute's file is served instead
                log.exception("page %s", path)
                return self._send(503, {"say": "Not rendered."})
            data = html.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            #: A STRATEGY'S PAGE, ITS BUILDER, ITS COPY'S ARE AN ACCOUNT'S (plan A3, §7): never kept by the browser; the
            #: library everybody's (`playbook.COMMON`), revalidated — an address's public profile too
            rel = playbook.rel_of(path)
            common = status == 200 and (rel in playbook.COMMON or playbook._PROFILE.match(rel) is not None)
            self.send_header("Cache-Control", "no-cache" if common else "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                return {}
            try:
                got = json.loads(self.rfile.read(n))
            except ValueError:
                return {}
            return got if isinstance(got, dict) else {}

        def _get(self):
            path = self.path.split("?")[0]
            if path == "/api/strategies/page":
                return self._page()
            m = ROUTE.match(path)
            if not m or m["verb"] not in (None, *GET_VERBS):
                return self._send(404, {"say": "Not found."})
            try:
                if m["verb"] == "observed":                 # OBSERVED: what it produced since its start
                    return self._send(200, editor.observed(m["id"]))
                if m["verb"] == "scan":                     # SCAN NOW: waiting, and the last one
                    return self._send(200, editor.scan_state(m["id"]))
                if m["verb"] == "preview":                  # the last preview and whether it is outdated
                    return self._send(200, store.preview_state(editor.root, m["id"]))
                return self._send(200, editor.draft(m["id"]) if m["id"] else editor.catalogue())
            except (Refused, store.StoreRefusal) as exc:
                return self._send(404, {"say": str(exc)})

        def _post(self):
            if self.headers.get(HEADER) != "1":
                return self._send(403, {"say": "Refused."})
            path, body = self.path.split("?")[0], self._body()
            try:
                if path == "/api/strategies/new":
                    return self._send(200, editor.create(str(body.get("id", "")), str(body.get("name", ""))))
                if path == "/api/strategies/preview" and preview is not None:
                    return self._send(200, preview(body))
                #: THE IDEAS A SIMPLE STRATEGY WOULD GIVE NOW (Trade Ideas mandate §6.4): read only, never saved
                if path == "/api/strategies/ideas-preview" and ideas_preview is not None:
                    return self._send(200, ideas_preview(body))
                if path == "/api/strategies/levels" and levels is not None:
                    return self._send(200, levels(body))
                #: A MANUAL TRADE'S ASSISTED PRICES (`manual_assist`): read only, nothing written
                if path == "/api/strategies/assisted" and assisted is not None:
                    #: ITS PROFILER (`profile`), FROM THIS MACHINE ONLY (amendment 3.7: the route is open to anyone)
                    if "profile" in body and not limits.from_machine(self.client_address[0], self.headers):
                        body = {k: v for k, v in body.items() if k != "profile"}
                    return self._send(200, assisted(body))
                #: THE CHART'S KEY LEVELS (`MARKET_PATHS`): its market alone asked, nothing else of the body read
                if path == "/api/strategies/key-levels" and assisted is not None:
                    #: ON THE PRODUCT'S DEXES ONLY (security review of daaf6d09: a visitor naming any dex had each read
                    #: of the market and kept it): another answered as unlisted, nothing read
                    from openinterests.app.trades import DEXES
                    coin = str(body.get("coin") or "")
                    if (coin.split(":")[0] if ":" in coin else "") not in DEXES:
                        return self._send(200, {"key_levels": [], "unknown": "not listed"})
                    return self._send(200, assisted({"coin": coin, "key_levels": 1}))
                #: THE PICKER'S « MARKETS NOW » (lot 4): read only, nothing written
                if path == "/api/strategies/counts":
                    return self._send(200, editor.counts(body))
                m = ROUTE.match(path)
                if not m or not m["id"] or m["verb"] not in POST_VERBS:
                    return self._send(404, {"say": "Not found."})
                #: EVERY ROUTE THAT WRITES A STRATEGY IS ITS OWNER'S, CHECKED BEFORE ANY WRITE (lot 4 review, IMPORTANT 3:
                #: /rename wrote a platform strategy's name, then refused); Follow is anyone's, a new strategy the user's
                if m["verb"] in OWNED and not (m["verb"] == "simple" and body.get("new")):
                    editor._owner_only(m["id"], m["verb"])
                out = {"follow": lambda: editor.follow(m["id"]), "unfollow": lambda: editor.unfollow(m["id"]),
                       "delete": lambda: editor.delete(m["id"]),
                       "edit": lambda: editor.edit(m["id"], body), "save": lambda: editor.save(m["id"]),
                       "discard": lambda: editor.discard(m["id"]), "archive": lambda: editor.archive(m["id"]),
                       "restore": lambda: editor.restore(m["id"]), "activate": lambda: editor.activate(m["id"]), "apply": lambda: editor.apply(m["id"]),
                       "deactivate": lambda: editor.deactivate(m["id"]),
                       "observe": lambda: editor.observe(m["id"]), "unobserve": lambda: editor.unobserve(m["id"]),
                       "rename": lambda: editor.rename(m["id"], body),
                       "simple": lambda: editor.simple(m["id"], body),
                       "scan": lambda: editor.scan(m["id"], body)}[m["verb"]]()
                return self._send(200, out)
            except Refused as exc:
                return self._send(422, {"say": str(exc)})
            except Exception as exc:                        # noqa: BLE001
                log.exception("editor %s", path)
                return self._send(500, {"say": f"Nothing written: {type(exc).__name__}."})

    return API
