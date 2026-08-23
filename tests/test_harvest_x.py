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


def _acct(handle, status="1"):
    return {"handle": "@" + handle,
            "post_url": f"https://x.com/{handle}/status/{status}"}


def _idea(mechanism="quand le funding passe sous zéro le spot absorbe",
          handles=("alice", "bob", "carol"), specifiable=True,
          trigger="funding < 0 sur 3 bougies"):
    return {"mechanism": mechanism, "trigger": trigger,
            "instruments": ["BTC"],
            "accounts": [_acct(h, str(i)) for i, h in enumerate(handles, 1)],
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


def test_there_is_no_popularity_bar():
    """One account is a captured idea, full stop. Counting how many
    strangers repeat a mechanism measures the crowd, not the edge — and
    for a trading edge a crowded mechanism is the WRONG sign. The real
    filter is downstream: a deterministic detector against the null arm.
    """
    kept, refused = hx.qualify([_idea(handles=["alice"])])
    assert refused == []
    item = hx.to_anomalies(kept)[0]
    assert item["n"] == 1
    assert "ready" not in item


def test_an_unspecifiable_mechanism_is_refused():
    kept, refused = hx.qualify([_idea(specifiable=False)])
    assert kept == []
    assert "non spécifiable" in refused[0][1]


def test_an_idea_that_names_nobody_is_refused():
    """Attribution is what capture requires: an idea nobody can be traced
    to cannot be audited, and the register exists to be auditable."""
    row = _idea()
    del row["accounts"]
    kept, refused = hx.qualify([row])
    assert kept == []
    assert "aucun compte nommé" in refused[0][1]


def test_the_count_is_derived_from_the_accounts_not_asserted():
    """An asserted "9 comptes distincts" is unfalsifiable. A model that
    claims nine while naming two must be treated as naming two."""
    row = _idea(handles=["alice", "bob"])
    row["n_accounts"] = 9
    assert hx.to_anomalies(hx.qualify([row])[0])[0]["n"] == 2


def test_a_bare_count_in_place_of_accounts_does_not_crash():
    """A model answering the OLD shape — `accounts: 9` — must not take
    the harvest down. It attributes nothing, so it validates to nothing,
    which is also the correct verdict."""
    assert hx.validate_accounts(9) == ([], [], [])
    assert hx.validate_accounts(None) == ([], [], [])
    assert hx.validate_accounts("@alice") == ([], [], [])


def test_the_same_trader_listed_twice_is_one_trader():
    """The recorded count must be of PEOPLE, not of citations: the
    per-trader quality signal is worthless if one author under three
    spellings reads as three."""
    row = _idea(handles=["alice"])
    # The same post, and the same author under three spellings.
    row["accounts"] = [_acct("alice"), {"handle": "alice",
                                        "post_url": "https://x.com/alice/status/1"},
                       {"handle": "@Alice",
                        "post_url": "https://x.com/Alice/status/1"}]
    kept, refused = hx.qualify([row])
    assert refused == []
    assert hx.to_anomalies(kept)[0]["n"] == 1


def test_the_handles_reach_the_pool_row():
    """Vincent: record the trader behind the idea. The register keeps the
    names, which is what makes a source cuttable without cutting the
    channel."""
    import harvest as hv
    item = hx.to_anomalies(hx.qualify([_idea()])[0])[0]
    row = hv.entry(item, "2026-08-12")
    assert row["handles"] == ["alice", "bob", "carol"]
    assert row["posts"][0] == "https://x.com/alice/status/1"


def test_a_journal_anomaly_carries_no_empty_author_list():
    """Writing `[]` for a source that has no author would make "nobody
    said this" look like "we lost the name"."""
    import harvest as hv
    row = hv.entry({"id": "x", "kind": "frontier_paid", "scope": "t3",
                    "observation": "o", "n": 6, "mean_r": 1.0}, "2026-08-12")
    assert "handles" not in row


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
                       handles=["solo"], specifiable=False)])))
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
    result = hx.harvest_x(_caller(json.dumps([
        _idea(handles=["solo"], specifiable=False)])))
    text = hx.render(result, tmp_path / "pool.jsonl")
    assert "Refusées, avec leur motif" in text


def test_the_question_is_fixed_and_carries_no_market_state():
    """A prompt that changes with the market is a selection rule in
    disguise: nobody could tell afterwards whether the flow changed or
    the question did. The only thing that varies is the WINDOW."""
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
    def boom(**_kw):        # la vraie signature porte question_text=None
        raise RuntimeError("HTTP Error 410: Gone — Live search is deprecated")
    monkeypatch.setattr(hx, "harvest_x", boom)
    # LE JOUR EST ÉPINGLÉ, ET C'EST LE DÉFAUT QUE CE TEST PORTAIT.
    # Sans `--today`, `main()` retombait sur l'horloge : la garde
    # week-end sortait en 0 avant d'atteindre le chemin de panne, donc
    # ce test passait du lundi au vendredi et ROUGISSAIT le samedi. Une
    # suite dont le verdict dépend du calendrier est verte pour une
    # raison qui n'est pas celle qu'elle annonce — trouvé le
    # 2026-08-15, trois heures après un « 1318 passed » de vendredi.
    monkeypatch.setattr(sys, "argv", ["harvest_x.py", "--today",
                                      "2026-08-12",          # un mercredi
                                      "--pool",
                                      str(tmp_path / "p.jsonl")])
    assert hx.main() == 1
    out = capsys.readouterr().out
    assert "LA SOURCE EST EN PANNE" in out
    # The vendor's own body carries the diagnosis — 410 named the
    # replacement API — so it has to survive to the page.
    assert "410" in out
    assert "PAS une journée calme" in out


def test_the_weekend_does_not_run(monkeypatch, capsys, tmp_path):
    """Vincent: no weekend calls. Same reason the scan is weekday-only —
    the weekend tape is thin, so weekend ideas describe a market that
    will not be there on Monday, and every call costs a real amount."""
    monkeypatch.setattr(sys, "argv", ["harvest_x.py", "--today",
                                      "2026-08-15",  # a Saturday
                                      "--pool", str(tmp_path / "p.jsonl")])
    # Exit 0: a weekend is not a failure and must not alert a runner.
    assert hx.main() == 0
    assert "week-end" in capsys.readouterr().out


def test_the_weekday_guard_reads_the_calendar():
    assert hx.is_weekday("2026-08-12") is True    # Wednesday
    assert hx.is_weekday("2026-08-15") is False   # Saturday
    assert hx.is_weekday("2026-08-16") is False   # Sunday
    # An unreadable date must not silently swallow a run.
    assert hx.is_weekday("pas une date") is True


def test_a_post_attributed_to_the_wrong_trader_is_rejected():
    """The expensive error: a real post credited to somebody who did not
    write it puts an innocent name in the register — and makes two
    citations of ONE author look like two distinct accounts, which is
    exactly what the gate counts."""
    handles, posts, problems = hx.validate_accounts([
        {"handle": "@alice", "post_url": "https://x.com/bob/status/1"}])
    assert handles == []
    assert "attribué à un post de @bob" in problems[0]


def test_an_anonymous_i_status_url_does_not_attribute():
    """`x.com/i/status/<id>` is the form the API's own citations use: a
    valid post that names nobody. It cannot clear a gate that counts
    distinct people."""
    handles, _, problems = hx.validate_accounts([
        {"handle": "@alice", "post_url": "https://x.com/i/status/123"}])
    assert handles == []
    assert problems


def test_an_invented_handle_shape_is_rejected():
    handles, _, problems = hx.validate_accounts([
        {"handle": "@pas un handle !",
         "post_url": "https://x.com/x/status/1"}])
    assert handles == []
    assert "handle invalide" in problems[0]


def test_two_citations_of_one_post_are_one_account():
    """Deduped by status id, so quoting the same post twice cannot
    manufacture a second distinct account."""
    handles, _, _ = hx.validate_accounts([
        _acct("alice", "42"), _acct("alice", "42")])
    assert handles == ["alice"]


def test_a_handle_without_a_verifiable_post_is_refused_but_named():
    """Recorded, never counted: an unverifiable claim does not get to
    decide anything — but the refusal says who was claimed, so a wrong
    refusal is auditable."""
    row = _idea()
    del row["accounts"]
    row["handles"] = ["@alice", "@bob"]
    kept, refused = hx.qualify([row])
    assert kept == []
    assert "sans URL de post vérifiable" in refused[0][1]
    assert "alice" in refused[0][1]


def test_the_search_strategy_is_explicit_and_uncapped():
    """Grok's rewrite drops the four-search cap in favour of parallel
    keyword+semantic searches. That is a MEASURED cost trade, adopted
    knowingly: the cap took a call from 17 searches to 3, $0.226 to
    $0.040. It costs nothing in the app, where there is no per-call bill;
    it would restore ~$7/month on the API path, which is the number to
    weigh if that path is ever wired to a cron."""
    flat = " ".join(hx.QUESTION.split()).lower()
    assert "au plus trois appels" in flat
    assert "keyword" in flat
    # The concept vocabulary is what makes the searches land on
    # mechanisms rather than on price talk.
    for term in ("cvd", "order flow", "liquidity sweep", "volume profile"):
        assert term in flat


def test_the_prompt_does_not_ask_the_model_to_apply_our_gate():
    """The model reports, our code judges. The first version told it "un
    compte sans URL ne compte pas", which put OUR gate inside ITS job:
    ideas it saw but could not attribute never reached us, and the
    refusal ledger went blind — we could not count what we were losing.
    """
    flat = " ".join(hx.QUESTION.split()).lower()
    assert "ne filtre pas toi-même" in flat
    # An idea from a single account must still be reported: the
    # popularity bar is gone, and the prompt must not reintroduce it.
    assert "même s'il n'est exprimé que par un seul compte" in flat
    assert "un compte sans url de post ne compte pas" not in flat


def test_an_account_without_a_url_still_reaches_our_refusal_ledger():
    """A handle with `post_url: null` must arrive, be refused, and be
    NAMED — that is the difference between a traced refusal and an idea
    that silently never existed."""
    row = _idea(handles=["alice"])
    row["accounts"] = [{"handle": "@alice", "post_url": None},
                       {"handle": "@bob", "post_url": None}]
    kept, refused = hx.qualify([row])
    assert kept == []
    assert len(refused) == 1
    assert "alice" in refused[0][1] and "bob" in refused[0][1]


def test_the_cost_rides_the_same_call_as_the_result(tmp_path):
    """The probe used to make a SECOND paid call just to read usage —
    wasteful, and misleading on a source this variable: two calls are two
    experiments, and printing them side by side invites reading them as
    one. A day's cost and a day's yield must come from one invocation, or
    cost-per-idea cannot be computed at all."""
    resp = _responses("[]", searches=["x_keyword_search"])
    resp["usage"] = {"cost_in_usd_ticks": 400000000, "input_tokens": 15652}
    result = hx.harvest_x(lambda p, q: resp)
    assert result["usage"]["input_tokens"] == 15652
    text = hx.render(result, tmp_path / "p.jsonl")
    assert "0.040 $" in text
    assert "15652 tokens" in text


def test_a_pasted_answer_goes_through_the_same_validation(tmp_path,
                                                          monkeypatch,
                                                          capsys):
    """Grok's app answer, pasted, must reach the pool by the SAME path as
    the API call: one writer, one dedupe, one temporal lock. Two ways in
    with two validations would drift, and the drift would land in the
    register."""
    answer = tmp_path / "grok.json"
    answer.write_text(json.dumps([_idea(),
                                  _idea(mechanism="un mécanisme non codable",
                                        handles=["solo"],
                                        specifiable=False)]),
                      encoding="utf-8")
    pool = tmp_path / "pool.jsonl"
    monkeypatch.setattr(sys, "argv",
                        ["harvest_x.py", "--from", str(answer),
                         "--pool", str(pool), "--write",
                         "--captured", "2026-08-12"])
    assert hx.main() == 0
    out = capsys.readouterr().out
    assert "1 idée(s) ajoutée(s)" in out
    row = json.loads(pool.read_text(encoding="utf-8").splitlines()[0])
    assert row["source"] == "x"
    assert row["handles"] == ["alice", "bob", "carol"]
    # The temporal lock rides the pasted path too.
    assert row["captured"] == "2026-08-12"
    # And the solo idea is REFUSED, not silently dropped.
    assert "Refusées" in out


def test_the_pasted_path_ignores_the_weekend_guard(tmp_path, monkeypatch,
                                                   capsys):
    """A human who already asked Grok has already spent the effort;
    refusing to read their answer because it is Saturday would throw work
    away rather than save a call."""
    answer = tmp_path / "grok.json"
    answer.write_text(json.dumps([_idea()]), encoding="utf-8")
    monkeypatch.setattr(sys, "argv",
                        ["harvest_x.py", "--from", str(answer),
                         "--pool", str(tmp_path / "p.jsonl"),
                         "--today", "2026-08-15"])
    assert hx.main() == 0
    assert "week-end" not in capsys.readouterr().out


def test_the_prompt_can_be_printed_for_pasting(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["harvest_x.py", "--prompt"])
    assert hx.main() == 0
    assert "MÉCANISME CAUSAL" in capsys.readouterr().out


def test_the_same_mechanism_seen_twice_gains_its_second_author():
    """One entry per mechanism, whoever describes it: the id is stable,
    so a second trader adds a name rather than a duplicate row."""
    day1 = hx.to_anomalies(hx.qualify([_idea(handles=["alice"])])[0])[0]
    day2 = hx.to_anomalies(hx.qualify([_idea(handles=["alice", "bob"])])[0])[0]
    assert day1["id"] == day2["id"]
    assert day1["n"] == 1 and day2["n"] == 2


def test_the_prompt_carries_no_account_whitelist():
    """Grok proposed naming priority handles to search first. Refused:
    it would make the distinct-accounts signal circular — agreement
    among accounts we pre-selected — and the whitelist itself was chosen
    by looking at data, which is the forking-paths class the temporal
    lock exists to close."""
    flat = " ".join(hx.QUESTION.split()).lower()
    for handle in ("doctororderflow", "fin_cryptoace", "mooncakexbt"):
        assert handle not in flat
    # And no STYLE priority either. Steering toward "orderflow traders"
    # is the same pre-selection in looser clothes: a mechanism from a
    # macro trader, an options specialist or someone who does not use
    # this vocabulary would be buried, and discovery is being surprised
    # by what you did not plan to look at.
    assert "priorise les comptes" not in flat
    assert "n'écarte aucun compte" in flat


def test_the_prompt_asks_for_grouping_and_threads():
    flat = " ".join(hx.QUESTION.split()).lower()
    assert "regroupe les posts" in flat
    assert "threads et les réponses" in flat


def test_monday_reaches_back_past_the_weekend():
    """"The last 24 hours" is wrong on a Monday: it would harvest Sunday,
    and the thin weekend tape is exactly what the weekday-only guard
    exists to avoid."""
    assert "vendredi" in hx.window_phrase("2026-08-17")   # a Monday
    assert "24 heures" in hx.window_phrase("2026-08-12")  # a Wednesday
    assert "vendredi" in hx.question("2026-08-17")


def test_strength_and_notes_are_recorded_and_never_decide():
    """`strength` is the model's own judgement, so it may not gate
    anything — but stored beside the outcome it stops being a hidden
    opinion and becomes a testable one."""
    import harvest as hv
    strong = _idea(handles=["alice"])
    strong["strength"] = "STRONG"
    strong["notes"] = "thread important"
    weak = _idea(mechanism="un mécanisme faible", handles=["bob"])
    weak["strength"] = "weak"
    kept, refused = hx.qualify([strong, weak])
    # Both captured: strength decides nothing.
    assert len(kept) == 2 and refused == []
    rows = [hv.entry(i, "2026-08-12") for i in hx.to_anomalies(kept)]
    assert rows[0]["strength"] == "strong"   # normalised, not judged
    assert rows[0]["notes"] == "thread important"
    assert rows[1]["strength"] == "weak"
    assert "notes" not in rows[1]


def test_an_idea_without_strength_still_captures():
    """The field is optional: a model that omits it must not lose the
    idea."""
    kept, refused = hx.qualify([_idea(handles=["alice"])])
    assert refused == []
    assert hx.to_anomalies(kept)[0]["strength"] is None


def test_the_prompt_carries_no_engagement_filter():
    """`min_faves:3` on the search is the two-account popularity rule
    wearing a search operator: it saves money by narrowing the aperture,
    which is the one thing this source must not do."""
    flat = " ".join(hx.QUESTION.split()).lower()
    for leak in ("min_faves", "min_replies", "min_retweets"):
        assert leak not in flat
    # "engagement" survives ONLY inside the strength criteria, where it
    # describes a label that decides nothing. It must never reach the
    # search itself, which is where it would silence quiet accounts.
    assert "engagement" not in flat.split("critères de strength")[0]


def test_strength_is_not_a_stopping_rule():
    """Grok proposed "stop searching once you have 3+ strong mechanisms".
    That uses the model's own score to DECIDE, which is the refusal that
    keeps `strength` recordable in the first place."""
    flat = " ".join(hx.QUESTION.split()).lower()
    assert "arrête" not in flat or "strength" not in flat.split("arrête")[1]


def test_a_pasted_answer_still_requires_its_capture_date(tmp_path,
                                                         monkeypatch, capsys):
    """A pasted answer was produced BEFORE — possibly days before — so
    clocking it would post-date the idea and silently move the window it
    will be measured on. That is the garden of forking paths with extra
    steps, and it is what the lock exists for."""
    answer = tmp_path / "grok.json"
    answer.write_text(json.dumps([_idea()]), encoding="utf-8")
    pool = tmp_path / "pool.jsonl"
    monkeypatch.setattr(sys, "argv",
                        ["harvest_x.py", "--from", str(answer),
                         "--pool", str(pool), "--write"])
    assert hx.main() == 2
    assert "exige --captured" in capsys.readouterr().out
    assert not pool.exists()


def test_a_live_call_clocks_its_own_capture_date(tmp_path, monkeypatch,
                                                 capsys):
    """The production defect: with the date required on BOTH paths, the
    daily runner harvested every morning and wrote nothing — a cron has
    no human to supply one. The pool did not exist on the box.

    A live call harvests X at this instant, so the clock IS the capture
    date and reading it back-dates nothing."""
    pool = tmp_path / "pool.jsonl"
    kept, refused = hx.qualify([_idea()])
    monkeypatch.setattr(hx, "harvest_x",
                        lambda *a, **k: {"seen": 1,
                                         "kept": hx.to_anomalies(kept),
                                         "refused": refused, "raw_len": 20,
                                         "raw_prefix": "[]",
                                         "searches": ["x_keyword_search"],
                                         "citations": ["u"], "usage": {}})
    monkeypatch.setattr(sys, "argv",
                        ["harvest_x.py", "--pool", str(pool), "--write",
                         "--today", "2026-08-13"])
    assert hx.main() == 0
    out = capsys.readouterr().out
    assert "horodatée" in out          # it says the date was clocked
    assert pool.exists()
    row = json.loads(pool.read_text(encoding="utf-8").splitlines()[0])
    assert row["captured"] and row["source"] == "x"


# ------------------------------------ la moisson week-end (2026-08-23)

def test_the_weekend_question_is_a_second_fixed_question():
    """Vincent, 2026-08-23 : « il y a probablement des setups spéciales
    week-end à chercher ». Une SECONDE question figée, jamais une
    mutation de la première : modifier la question quotidienne rendrait
    tout changement de rendement inattribuable, et sa fenêtre du lundi
    (décision de Vincent du 2026-08-12, le saut du week-end) doit rester
    intacte — les deux décisions coexistent explicitement."""
    assert "Focalisation week-end" in hx.WEEKEND_QUESTION
    assert "week-end qui vient de s'écouler" in hx.WEEKEND_QUESTION
    assert "CME" in hx.WEEKEND_QUESTION
    # la question QUOTIDIENNE n'a pas bougé
    assert "Focalisation week-end" not in hx.QUESTION
    assert "ignore le week-end" in hx.question("2026-08-24")  # un lundi
    # même contrat : attribution, budget de recherche, pas de pilotage
    for clause in ("post_url", "TROIS appels", "N'écarte AUCUN compte"):
        assert clause in hx.WEEKEND_QUESTION, clause


def test_the_weekend_focus_reaches_the_caller_verbatim():
    seen = {}

    def caller(question, followup):
        seen["q"], seen["f"] = question, followup
        return json.dumps([])

    hx.harvest_x(caller=caller, question_text=hx.WEEKEND_QUESTION)
    assert seen["q"] == hx.WEEKEND_QUESTION
    assert "week-end" in seen["f"]
    hx.harvest_x(caller=caller)
    assert seen["q"] == hx.QUESTION
    assert "24 heures" in seen["f"]


def test_the_weekend_harvest_fires_on_mondays_only(capsys, monkeypatch):
    """Le lundi est le seul jour où la fenêtre week-end est à la fois
    complète et fraîche. Les autres jours : sortie 0 et un message —
    jamais un appel, jamais une alerte."""
    calls = []
    monkeypatch.setattr(hx, "harvest_x",
                        lambda **k: calls.append(k) or {
                            "seen": 0, "kept": [], "refused": [],
                            "raw_len": 0, "raw_prefix": "",
                            "searches": [], "citations": [], "usage": {}})
    monkeypatch.setattr(sys, "argv",
                        ["harvest_x", "--focus", "weekend",
                         "--today", "2026-08-25"])       # un mardi
    assert hx.main() == 0
    assert calls == []
    assert "pas un lundi" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv",
                        ["harvest_x", "--focus", "weekend",
                         "--today", "2026-08-24"])       # un lundi
    assert hx.main() == 0
    assert len(calls) == 1
    assert calls[0].get("question_text") == hx.WEEKEND_QUESTION


def test_the_runner_fires_the_weekend_harvest_on_mondays():
    """Le câblage, pas seulement la fonction : run-daily.sh porte la
    ligne du lundi, gardée sur `date -u +%u -eq 1`, en `|| true` comme
    toute découverte — une moisson morte ne coûte rien au brief."""
    sh = (Path(__file__).resolve().parent.parent
          / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    i = sh.index("--focus weekend")
    block = sh[max(0, i - 400):i + 100]
    assert '-eq 1' in block
    assert "|| true" in sh[i:i + 200]
