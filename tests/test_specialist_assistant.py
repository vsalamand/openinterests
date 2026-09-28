"""THE ASSISTANT'S LOOP AND ITS SEVEN TOOLS (mandate MVP 2 T3 §2, §3.7, §9, §11).

A scripted model plays the session of the fixed case through the REAL tools
(the tool runner is replaced by a double that calls them as the SDK does):
catalogue, method and scenes, the wait for "Build this method", code,
conformance, replay, the change 8 h → 24 h, the replay of both, the preview
with funding withheld, the save. Then the open-interest request is refused,
building without the press is refused, and the cost cap stops the loop.
What is proved is the plumbing, not the model: the model's own work is
judged in the session with Vincent."""
from __future__ import annotations

import json

from anthropic.types.beta import BetaMessage

from openinterests.specialists import assistant as A
from openinterests.specialists import drafts, replay
from openinterests.specialists import session as S
from tests.draft_scene import (NOTE, SOURCE, T, VALUES, H, funding, local_sandbox,
                               scenes)
from tests.test_specialist_drafts import _entrees

__all__ = ["local_sandbox"]
MAINTENANT = T + 12 * H


class Marche:
    def __init__(self, coin):
        self.coin, self.e = coin, _entrees()

    def candles(self, now, lookback):
        return {"closed": [c for c in self.e["closed"] if c[0] + H <= now],
                "current_open": None, "t_read": now, "source": "x"}

    def funding(self, depuis):
        return {"rates": [r for r in self.e["funding"] if r[0] >= depuis][:500],
                "t_read": MAINTENANT, "source": "x"}


def _msg(*blocs, stop="end_turn", tokens=(2000, 500)):
    contenu = []
    for k, b in enumerate(blocs):
        if isinstance(b, str):
            contenu.append({"type": "text", "text": b})
        else:
            nom, entree = b
            contenu.append({"type": "tool_use", "id": f"toolu_{nom}_{k}", "name": nom,
                            "input": entree})
    return BetaMessage.model_validate({
        "id": "msg", "type": "message", "role": "assistant", "model": A.MODEL,
        "content": contenu, "stop_reason": stop, "stop_sequence": None,
        "usage": {"input_tokens": tokens[0], "output_tokens": tokens[1],
                  "cache_creation_input_tokens": 0, "cache_read_input_tokens": 1000}})


class Runner:
    """The SDK's tool runner, as far as `turn` relies on it."""

    def __init__(self, params, script):
        self.params, self.script = params, script
        self.tools = {t.name: t for t in params["tools"]}
        self.dernier = self.cache = None

    def __iter__(self):
        while self.script:
            m = self.script.pop(0)
            self.dernier, self.cache = m, None
            yield m
            if m.stop_reason != "tool_use":
                return
            self.generate_tool_call_response()

    def generate_tool_call_response(self):
        if self.cache is None:
            self.cache = {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": b.id,
                 "content": self.tools[b.name].call(b.input)}
                for b in self.dernier.content if b.type == "tool_use"]}
        return self.cache


class Client:
    def __init__(self):
        self.script, self.appels = [], []
        self.beta = self
        self.messages = self

    def tool_runner(self, **params):
        self.appels.append(params)
        return Runner(params, self.script)


def _methode(values, sc):
    return ("write_draft_family", {"name": "Funding persistence · BTC", "note": json.dumps(NOTE),
                                   "values": json.dumps(values), "scenes": json.dumps(sc)})


def _source(values, sc):
    return ("write_draft_family", {"name": "Funding persistence · BTC", "note": json.dumps(NOTE),
                                   "values": json.dumps(values), "scenes": json.dumps(sc),
                                   "source": SOURCE})


def _v2():
    sc = scenes()
    sc[0] = {**sc[0], "funding": funding("0.00002", hours=24)}
    sc[1] = {**sc[1], "funding": funding("0.00001", hours=24)}
    sc[2] = {**sc[2], "funding": funding("0.00002", hours=24) + [[T, "0.0000001"]]}
    return {**VALUES, "persist_h": "24"}, sc


def _press(racine, sid, n):
    s = S.load(racine, sid)
    S.update(racine, sid, build_approved=s.get("build_approved", []) + [n])


def _roles(racine, sid):
    return [(l["role"], l.get("tool")) for l in S.transcript(racine, sid)]


def test_the_fixed_case_through_the_seven_tools(tmp_path, local_sandbox):
    racine = tmp_path / "agents"
    sid = S.start(racine, entry="idea", text="(fixed case)", now=MAINTENANT)["sid"]
    conv = A.Conversation(racine, sid, market_for=Marche, runner=local_sandbox,
                          clock=lambda: MAINTENANT)
    client = Client()
    #: 1 · THE METHOD, RECORDED, THEN THE WAIT.
    client.script += [_msg(("data_catalogue", {}), stop="tool_use"),
                      _msg(_methode(VALUES, scenes()), stop="tool_use"),
                      _msg("Here is the method as a rule. Press Build this method.")]
    A.turn(conv, "When BTC longs have paid a high funding rate for several hours and the "
                 "price no longer makes a new 4-hour high, sell the move back down.",
           client=client)
    s = S.load(racine, sid)
    assert s["awaiting_build"] == 1 and s["draft"] == conv.draft_id()
    assert client.appels[0]["model"] == "claude-opus-5"
    assert client.appels[0]["thinking"] == {"type": "adaptive"}
    assert client.appels[0]["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert len(client.appels[0]["tools"]) == 7
    #: BUILDING WITHOUT THE PRESS IS REFUSED.
    client.script += [_msg(_source(VALUES, scenes()), stop="tool_use"), _msg("Waiting.")]
    A.turn(conv, "go on", client=client)
    dernier_outil = [l for l in S.transcript(racine, sid) if l["role"] == "tool"][-1]
    assert "Build this method" in dernier_outil["content"]["refused"]
    #: 2 · THE PRESS, THE CODE, CONFORMANCE, THE REPLAY.
    _press(racine, sid, 1)
    client.script += [_msg(_source(VALUES, scenes()), stop="tool_use"),
                      _msg(("check_conformance", {"version": 1}), stop="tool_use"),
                      _msg(("run_replay", {"versions": "[1]"}), stop="tool_use"),
                      _msg("v1 replayed.")]
    A.turn(conv, "Build this method.", client=client)
    etats = [l["content"] for l in S.transcript(racine, sid) if l["role"] == "state"]
    assert {"Working · writing the family", "Working · conformance 1 of 3",
            "Working · replay"} <= set(etats)
    #: 3 · THE CHANGE IN PLAIN WORDS: 8 h → 24 h, a new version, pressed, built.
    v2, sc2 = _v2()
    client.script += [_msg(_methode(v2, sc2), stop="tool_use"), _msg("v2 is the same rule at 24 h.")]
    A.turn(conv, "Require the funding condition for 24 hours instead of 8.", client=client)
    _press(racine, sid, 2)
    client.script += [_msg(_source(v2, sc2), stop="tool_use"),
                      _msg(("check_conformance", {"version": 2}), stop="tool_use"),
                      _msg(("run_replay", {"versions": "[1, 2]"}), stop="tool_use"),
                      _msg(("preview", {"version": 2}), stop="tool_use"),
                      _msg(("preview", {"version": 2, "withhold_funding": True}), stop="tool_use"),
                      _msg(("save_draft_agent", {"version": 2}), stop="tool_use"),
                      _msg("Saved.")]
    A.turn(conv, "Build this method.", client=client)
    passes = replay.passes(racine, conv.draft_id())
    deux = next(p for p in passes if len(p["blocks"]) == 2)
    un, deuxieme = deux["blocks"]
    assert [t["signal_ts"] for t in un["list"]] != [t["signal_ts"] for t in deuxieme["list"]]
    apercus = S.load(racine, sid)["previews"]
    assert apercus[-1]["now"]["verdict"]["text"] == \
        "a series needed by the rule is missing: funding"
    assert any(l["content"].startswith("Draft saved · not watching · v2 · ")
               for l in S.transcript(racine, sid) if l["role"] == "state")
    #: THE API HISTORY IS ON DISK and alternates as the API requires.
    h = A.history(racine, sid)
    assert all(a["role"] != b["role"] for a, b in zip(h, h[1:]))
    assert S.usage(racine, sid)["input"] > 0
    #: NOTHING WAS ACTIVATED: no store version, no active pointer.
    assert not (racine / "active.json").exists()


def test_the_open_interest_request_is_refused_in_the_transcript(tmp_path):
    racine = tmp_path / "agents"
    sid = S.start(racine, entry="idea", text="x", now=MAINTENANT)["sid"]
    conv = A.Conversation(racine, sid, market_for=Marche, clock=lambda: MAINTENANT)
    client = Client()
    client.script += [_msg("Refused · missing series: open interest history is not integrated "
                           "in this delivery. Binance publishes its own, which describes "
                           "Binance, not Hyperliquid. Here: funding and candles.")]
    A.turn(conv, "Only if open interest rose over the last 24 hours.", client=client)
    assert _roles(racine, sid)[-2] == ("refusal", None)


def test_the_cost_cap_stops_the_loop(tmp_path):
    racine = tmp_path / "agents"
    sid = S.start(racine, entry="idea", text="x", now=MAINTENANT)["sid"]
    conv = A.Conversation(racine, sid, market_for=Marche, clock=lambda: MAINTENANT)
    client = Client()
    #: ONE RESPONSE WORTH 26 $: the loop stops before any further call.
    client.script += [_msg(("data_catalogue", {}), stop="tool_use", tokens=(1_000_000, 900_000)),
                      _msg("never reached")]
    A.turn(conv, "go", client=client)
    assert client.script == [_msg("never reached")] or len(client.script) == 1
    assert S.transcript(racine, sid)[-1]["content"] == \
        "Refused · budget exhausted · the session reached its 25 $ cap"
    A.turn(conv, "again", client=client)
    assert len(client.appels) == 1


def test_sheets_are_saved_from_the_answer_or_refused(tmp_path, local_sandbox):
    racine = tmp_path / "agents"
    sid = S.start(racine, entry="leads", text="Crowded longs on BTC.", now=MAINTENANT,
                  mandate={"instruments": ["BTC"]})["sid"]
    conv = A.Conversation(racine, sid, market_for=Marche, runner=local_sandbox,
                          clock=lambda: MAINTENANT)
    code = ("import json\nr = json.load(open('data/BTC/funding_1h.json'))\n"
            "print(json.dumps({'hours': len(r)}))\n")
    fiche = {"title": "t", "observation": "o", "figures": [{"value": "n", "ledger": "E1"}],
             "mechanism": "m", "limits": "l", "invalidation": "i", "data": "d"}
    client = Client()
    client.script += [_msg(("examine", {"question": "How many hours?", "code": code,
                                        "series": json.dumps({"BTC": ["funding_1h"]})}),
                           stop="tool_use"),
                      _msg("Two leads.\n```sheets " + json.dumps({"sheets": [fiche, fiche]})
                           + "\n```")]
    A.turn(conv, "go", client=client)
    assert S.sheets(racine, sid)["sheets"][0]["figures"][0]["ledger"] == "E1"
    client.script += [_msg("```sheets " + json.dumps({"sheets": [fiche]}) + "```")]
    A.turn(conv, "again", client=client)
    assert S.transcript(racine, sid)[-2]["content"].startswith("Refused · sheets not saved")
