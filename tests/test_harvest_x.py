"""The X source (docs/INTRADAY-CYCLE.md stage 1).

Every test drives an injected caller — this file never touches the
network. The tests that matter assert what the source REFUSES: a single
account, an unspecifiable mechanism, a model that answers with prose. A
harvester that turns every model reply into a captured idea is a way of
laundering an LLM's output into the research record.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

import harvest_x as hx  # noqa: E402


def _idea(mechanism="quand le funding passe sous zéro le spot absorbe",
          accounts=3, specifiable=True, trigger="funding < 0 sur 3 bougies"):
    return {"mechanism": mechanism, "trigger": trigger,
            "instruments": ["BTC"], "accounts": accounts,
            "specifiable": specifiable}


def _caller(payload):
    return lambda prompt, question: payload


def test_a_bare_json_array_parses():
    assert len(hx.parse(json.dumps([_idea()]))) == 1


def test_a_fenced_json_block_parses():
    """A model that wraps its answer in a code fence has still answered;
    throwing that away pays for a call and reports nothing."""
    text = "Voici:\n```json\n" + json.dumps([_idea()]) + "\n```\nVoilà."
    assert len(hx.parse(text)) == 1


def test_prose_around_the_array_parses():
    text = "Bien sûr !\n" + json.dumps([_idea()]) + "\nJ'espère que ça aide."
    assert len(hx.parse(text)) == 1


def test_a_row_without_a_mechanism_is_dropped():
    """A mechanism is the only thing this source exists to produce."""
    rows = hx.parse(json.dumps([{"trigger": "x", "accounts": 5},
                                _idea()]))
    assert len(rows) == 1


def test_unparseable_output_yields_nothing_rather_than_guessing():
    assert hx.parse("je n'ai rien trouvé aujourd'hui") == []
    assert hx.parse("") == []


def test_one_account_is_refused_with_its_reason():
    kept, refused = hx.qualify([_idea(accounts=1)])
    assert kept == []
    assert "1 compte" in refused[0][1]


def test_an_unspecifiable_mechanism_is_refused():
    kept, refused = hx.qualify([_idea(specifiable=False)])
    assert kept == []
    assert "non spécifiable" in refused[0][1]


def test_two_accounts_and_specifiable_qualifies():
    kept, refused = hx.qualify([_idea(accounts=2)])
    assert len(kept) == 1 and refused == []


def test_a_missing_account_count_is_zero_not_a_pass():
    """A model that omits the field must not slip through the filter."""
    row = _idea()
    del row["accounts"]
    kept, _ = hx.qualify([row])
    assert kept == []


def test_the_same_mechanism_reworded_keeps_one_id():
    """Captured on two days, an idea must be ONE pool entry: five ideas
    from one mechanism are one bet wearing five hats."""
    a = hx.to_anomalies([_idea()])[0]
    b = hx.to_anomalies([_idea(trigger="autre formulation du trigger")])[0]
    assert a["id"] == b["id"]
    c = hx.to_anomalies([_idea(mechanism="tout autre mécanisme ici")])[0]
    assert c["id"] != a["id"]


def test_harvest_end_to_end_with_an_injected_caller():
    result = hx.harvest_x(_caller(json.dumps([
        _idea(), _idea(mechanism="un deuxième mécanisme distinct",
                       accounts=1)])))
    assert result["seen"] == 2
    assert len(result["kept"]) == 1
    assert len(result["refused"]) == 1


def test_an_empty_day_is_reported_as_data(tmp_path):
    result = hx.harvest_x(_caller("[]"))
    text = hx.render(result, tmp_path / "pool.jsonl")
    assert "journée vide est une donnée" in text


def test_a_quiet_day_and_an_unreadable_answer_are_told_apart(tmp_path):
    """The first live run returned nothing and the render said "empty
    day" — which made two entirely different facts identical: the source
    was quiet, or it answered in a shape `parse` drops. Same defect class
    as a gate ruling on an unstamped population."""
    quiet = hx.render(hx.harvest_x(_caller("[]")), tmp_path / "p.jsonl")
    garbled = hx.render(hx.harvest_x(_caller("Je pense que BTC va monter.")),
                        tmp_path / "p.jsonl")
    assert quiet != garbled
    assert "aucune idée n'a été extraite" in garbled
    # The raw prefix has to be shown, or the reader cannot tell which.
    assert "Je pense que BTC va monter." in garbled


def test_a_dead_call_is_a_breakdown_not_a_quiet_day(tmp_path):
    """An empty response body is not a market fact about X."""
    text = hx.render(hx.harvest_x(_caller("")), tmp_path / "p.jsonl")
    assert "rien renvoyé du tout" in text
    assert "panne" in text


def test_refusals_are_rendered_with_their_motive(tmp_path):
    """Without a trace, a refusal is indistinguishable from an idea never
    captured — and the sequence of refusals is what measures the source."""
    result = hx.harvest_x(_caller(json.dumps([_idea(accounts=1)])))
    text = hx.render(result, tmp_path / "pool.jsonl")
    assert "Refusées, avec leur motif" in text


def test_the_question_is_fixed_and_carries_no_market_state():
    """A prompt that changes with the market is a selection rule in
    disguise: nobody could tell afterwards whether the flow changed or
    the question did."""
    flat = " ".join(hx.QUESTION.split()).lower()
    assert "mécanisme causal" in flat
    # The three exclusions that keep this a mechanism source and not a
    # trade source: no price, no direction, no deadline.
    assert "sans niveau de prix" in flat
    assert "sans direction" in flat
    assert "sans échéance" in flat
    for leak in ("aujourd'hui le marché", "actuellement", "$"):
        assert leak not in flat


def _responses(text, *, searches=(), annotations=()):
    """A Responses-API payload: an `output` LIST of items — reasoning,
    tool calls, then the message — not a single choice."""
    out = [{"type": "reasoning", "summary": []}]
    out += [{"type": "custom_tool_call", "name": n} for n in searches]
    out.append({"type": "message", "role": "assistant",
                "content": [{"type": "output_text", "text": text,
                             "annotations": list(annotations)}]})
    return {"output": out}


def test_the_tool_calls_are_the_proof_that_the_search_ran(tmp_path):
    """The proof is the TOOL CALL, not a citation list. A citation list
    can be empty for a dozen reasons; a tool call that ran is a fact.
    Two earlier versions of this file could not tell "X was quiet" from
    "we were never plugged into X"."""
    ran = _responses("[]", searches=["x_keyword_search",
                                     "x_semantic_search"])
    text = hx.render(hx.harvest_x(lambda p, q: ran), tmp_path / "p.jsonl")
    assert "2 appel(s) X" in text
    assert "x_keyword_search" in text

    blind = _responses("[]")
    text = hx.render(hx.harvest_x(lambda p, q: blind), tmp_path / "p.jsonl")
    assert "ZÉRO recherche X" in text
    assert "pas celle qu'on croit" in text


def test_the_request_asks_for_the_x_search_tool():
    """`x_search` was established by making the API enumerate its own
    accepted set — not by reading docs (a JS shell curl cannot read) and
    not by asking Grok (which named a tool that does not exist)."""
    assert hx.TOOLS == [{"type": "x_search"}]
    assert hx.RESPONSES_URL.endswith("/v1/responses")
    # /v1/chat/completions is dead for search: the deprecation gate sits
    # downstream of deserialization, so no body gets past it.
    assert "chat/completions" not in hx.RESPONSES_URL


def test_unpack_reads_the_responses_api_shape():
    resp = _responses("hello", searches=["x_keyword_search"],
                      annotations=[{"url": "https://x.com/a/1"}])
    text, searches, annotations = hx.unpack(resp)
    assert text == "hello"
    assert searches == ["x_keyword_search"]
    assert annotations == [{"url": "https://x.com/a/1"}]
    assert hx.unpack({}) == ("", [], [])
    assert hx.unpack(None) == ("", [], [])


def test_unpack_takes_the_message_not_the_reasoning_block():
    """The output list carries a reasoning item first; taking the first
    text found would publish the model's scratchpad as the answer."""
    resp = {"output": [
        {"type": "reasoning",
         "summary": [{"type": "summary_text", "text": "je réfléchis"}]},
        {"type": "message", "content": [{"type": "output_text",
                                         "text": "la réponse"}]}]}
    assert hx.unpack(resp)[0] == "la réponse"


def test_a_broken_source_is_not_a_quiet_day(monkeypatch, capsys, tmp_path):
    """xAI returned 410 Gone with its replacement API named in the body.
    A traceback in a daily cron is noise, and noise is how a broken
    source survives unnoticed — but the count of quiet days must NOT
    advance on a breakdown, or the source looks sterile when it is
    merely unplugged."""
    def boom():
        raise RuntimeError("HTTP Error 410: Gone — Live search is deprecated")
    monkeypatch.setattr(hx, "harvest_x", boom)
    monkeypatch.setattr(sys, "argv", ["harvest_x.py", "--pool",
                                      str(tmp_path / "p.jsonl")])
    assert hx.main() == 1
    out = capsys.readouterr().out
    assert "LA SOURCE EST EN PANNE" in out
    # The vendor's own body carries the diagnosis — 410 named the
    # replacement API — so it has to survive to the page.
    assert "410" in out
    assert "PAS une journée calme" in out
