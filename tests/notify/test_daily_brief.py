from __future__ import annotations

import importlib.util
import json
import pytest
from pathlib import Path
from types import SimpleNamespace

from openinterests.judge import JudgeVerdict
from openinterests.read_model import ReadModel
from openinterests import metrics as metrics_mod

FIX = Path(__file__).resolve().parent.parent / "fixtures"
STATE_PATH = str(FIX / "2026-07-16-1228Z-state.json")
GOLDEN = json.loads((FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8"))
NOW = 1784701800  # 2026-07-22 06:30 UTC


def _load_daily_brief():
    path = Path(__file__).resolve().parent.parent.parent / "scripts" / "daily_brief.py"
    spec = importlib.util.spec_from_file_location("daily_brief", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _usage(**over):
    base = dict(input_tokens=100, output_tokens=50,
                cache_creation_input_tokens=0, cache_read_input_tokens=0)
    base.update(over)
    return SimpleNamespace(**base)


class _SeqMessages:
    def __init__(self, seq):
        self.seq = list(seq)
        self.calls = []

    def parse(self, **kw):
        self.calls.append(kw)
        obj = self.seq[len(self.calls) - 1]
        return SimpleNamespace(parsed_output=obj, usage=_usage())


class _FakeClient:
    def __init__(self, seq):
        self.messages = _SeqMessages(seq)


def _env(**over):
    base = {
        "ANTHROPIC_API_KEY": "sk-test",
        "TELEGRAM_BOT_TOKEN": "123:SECRET-token",
        "TELEGRAM_CHAT_ID": "42",
        "OI_STATE_PATH": STATE_PATH,
        "OI_ASSETS": "BTC",  # single-asset harness; multi-asset has its own test
    }
    base.update(over)
    return base


def _run_kwargs(tmp_path, client, sends, updates=None):
    # `updates` kept for call-site compatibility; the rating ingest that
    # consumed it was removed 2026-08-03 (manual ratings retired).
    def telegram_send(token, chat_id, text):
        sends.append((token, chat_id, text))
        return {"ok": True}

    return dict(
        getter=None, poster=None, client=client,
        telegram_send=telegram_send,
        sleeper=lambda _s: None,  # retry sleeps must not slow the suite
        now_ts=NOW, env=_env(),
        metrics_path=tmp_path / "metrics.jsonl",
        cards_path=tmp_path / "cards.jsonl",
        briefs_dir=tmp_path / "briefs",
        history_path=tmp_path / "market_history.jsonl",
        shadow_path=tmp_path / "shadow_cards.jsonl",
        outcomes_path=tmp_path / "levels_outcomes.jsonl",
    )


def test_happy_path_sends_logs_metrics(tmp_path):
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    rc = db.run(**_run_kwargs(tmp_path, client, sends))
    assert rc == 0

    # Sent a message (captured): the narrative, no rate footer (manual
    # ratings retired 2026-08-03).
    assert len(sends) == 1
    _, chat_id, text = sends[0]
    assert chat_id == "42"
    assert "Rate 1-5" not in text

    # Metrics line logged and well-formed.
    rows = metrics_mod.load_metrics(tmp_path / "metrics.jsonl")
    assert len(rows) == 1
    assert rows[0]["passed"] is True and rows[0]["lint_pass"] is True
    assert rows[0]["judge_accuracy"] == 5

    # Brief written.
    assert (tmp_path / "briefs" / "2026-07-22-BTC.md").exists()


def test_full_brief_run_emits_shadow_control_pair(tmp_path):
    """End-to-end wiring of the shadow cohort (audit 2026-08-03: the
    emission call site was untested — a broken kwarg would have silently
    cost unbackfillable control data). A fresh full-brief run must journal
    the mechanical control pair alongside the product cards."""
    from openinterests.cards import journal as journal_mod
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    rc = db.run(**_run_kwargs(tmp_path, client, []))
    assert rc == 0
    states = journal_mod.cards_state(
        journal_mod.load_events(tmp_path / "shadow_cards.jsonl"))
    cards = [s["card"] for s in states.values()]
    assert len(cards) == 2
    assert {c["direction"] for c in cards} == {"long", "short"}
    assert all(c["source"]["model_id"] == "control-2R" for c in cards)
    # 2R geometry: |target - entry| == 2 * |entry - stop| on both sides.
    for c in cards:
        entry, stop = c["entry_zone"]["min"], c["invalidation"]
        assert abs(c["targets"][0] - entry) == pytest.approx(
            2 * abs(entry - stop), rel=1e-9)


def test_daily_run_uses_swing_profile_and_low_effort(tmp_path):
    # No prior swing read in briefs_dir -> even a non-swing weekday generates
    # a full Swing Brief (the check-in has nothing to check against).
    from openinterests.prompt import SWING_OVERRIDE
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    rc = db.run(**_run_kwargs(tmp_path, client, [], []))
    assert rc == 0
    gen_call = client.messages.calls[0]  # first call is the generate call
    system_text = "".join(b["text"] for b in gen_call["system"])
    assert SWING_OVERRIDE in system_text  # the operate run is the swing brief
    assert gen_call["output_config"] == {"effort": "low"}


def _swing_read_dict(up=65450, dn=63700):
    d = json.loads(json.dumps(GOLDEN))
    d["meta"]["cadence"] = "swing-2x-week"
    d["levels"][0]["trigger"]["value"] = up
    d["levels"][1]["trigger"]["value"] = dn
    return d


def _candles_4h_full_day(day_start, close):
    return [{"t": day_start + i * 14400, "o": close, "h": close, "l": close,
             "c": close, "v": 1.0} for i in range(6)]


def test_checkin_day_with_valid_swing_bias_sends_one_liner_no_llm(tmp_path):
    """A check-in day costs zero: no LLM call, one Telegram send, and the
    artefact persisted for the panel is what the READER sees — the first
    review filed the HTML entities as a mobile bug, reading the wire."""
    db = _load_daily_brief()
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "2026-07-20-BTC.read.json").write_text(
        json.dumps(_swing_read_dict()), encoding="utf-8")
    state = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    # Jul 21 full UTC day of closes INSIDE the triggers -> bias intact.
    state["series"] = {"candles_4h": _candles_4h_full_day(1784592000, 64500)}
    state["structure"]["spot_usd"] = 64500.0
    st = tmp_path / "state.json"
    st.write_text(json.dumps(state), encoding="utf-8")
    client = _FakeClient([])  # any LLM call would IndexError
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])  # NOW = Wednesday
    kwargs["env"] = _env(OI_STATE_PATH=str(st))
    kwargs["outcomes_path"] = tmp_path / "o.jsonl"
    assert db.run(**kwargs) == 0
    assert client.messages.calls == []
    assert len(sends) == 1
    txt = sends[0][2]
    # The action is the ONLY bold sentence: emphasis that is everywhere is
    # emphasis nowhere (Vincent 2026-08-07, "rien ne ressort").
    import re as _re
    bolds = _re.findall(r"<b>(.*?)</b>", txt)
    assert sum(1 for b in bolds if b.endswith(".")) == 1, bolds
    saved = (briefs / "2026-07-22-BTC-checkin.md").read_text(encoding="utf-8")
    assert "Swing Check" in saved and "&gt;" not in saved and "<b>" not in saved


def test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day(tmp_path):
    """"Nothing to do today" was called "trop catégorique" when a trigger
    sat 1.1% away (preview review 2026-08-07). The decision does not
    change — still flat — but the posture does, and the yardstick is the
    typical daily range, not a fixed percentage: a trigger inside one
    day's range is a trigger tonight's close can reach.

    The twin case (a trigger out of reach keeps the categorical wording)
    is `test_checkin_day_with_valid_swing_bias_sends_one_liner_no_llm`,
    whose flat fixture series has no range at all."""
    db = _load_daily_brief()
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "2026-07-20-BTC.read.json").write_text(
        json.dumps(_swing_read_dict()), encoding="utf-8")
    state = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    # A day that ranges 1,000 points (so half a day's move is 500),
    # closing inside the 63,700–65,450 triggers, with spot 450 (0.7%)
    # above the bearish one — within reach of tonight.
    state["series"] = {"candles_4h": [
        {"t": 1784592000 + i * 14400, "o": 64250, "c": 64250,
         "h": 64750, "l": 63750, "v": 1.0} for i in range(6)]}
    state["structure"]["spot_usd"] = 64150.0
    st = tmp_path / "state.json"
    st.write_text(json.dumps(state), encoding="utf-8")
    sends = []
    kwargs = _run_kwargs(tmp_path, _FakeClient([]), sends, [])
    kwargs["env"] = _env(OI_STATE_PATH=str(st))
    kwargs["outcomes_path"] = tmp_path / "o.jsonl"
    assert db.run(**kwargs) == 0
    txt = sends[0][2]
    # THE BOLD IS THE POSTURE, in every branch. C-06 came back at round
    # 16 because this branch and the breach one put the trigger sentence
    # in bold and the posture in plain — inverting the rule exactly where
    # something is happening.
    assert txt.split("\n")[2] == (
        "<b>Flat until tonight's 00:00 UTC close.</b> "
        # THE CLOSE, ON THIS BRANCH TOO: "Below 63,700 … the plan turns
        # bearish" named none, so on the branch where price is CLOSEST
        # it read as a touch rule — against the product's own semantics.
        # K-23 REVERSED (Vincent, 2026-08-08): the clause names the ACTION
        # — "triggers the short" — not a plan-state metaphor.
        "A close below 63,700 (0.7% below spot) triggers the short.")
    # The percentage names WHAT it is measured from. "0.7% below" alone
    # reads as 0.7% below 63,700 — the level, not the price (round 10,
    # both reviewers, both assets).
    assert "% below spot" in txt
    # It must not claim the day is empty: this branch fires BECAUSE a
    # trigger is within half a daily range (round-9, both voices).
    assert "Nothing" not in txt.split("\n")[2]
    # Still one bold sentence, still the same triggers underneath.
    import re as _re
    assert sum(1 for b in _re.findall(r"<b>(.*?)</b>", txt)
               if b.endswith(".")) == 1


def test_checkin_intraday_breach_switches_to_watching_wording(tmp_path):
    # Spot ABOVE the up trigger intraday but daily closes still inside:
    # the check-in must acknowledge the breach, not claim "Still valid".
    db = _load_daily_brief()
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    read = _swing_read_dict()
    read["bias"] = ("sellers hold the edge below 65,450, "
                    "into tomorrow's FOMC decision")
    (briefs / "2026-07-20-BTC.read.json").write_text(
        json.dumps(read), encoding="utf-8")
    state = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    state["series"] = {"candles_4h": _candles_4h_full_day(1784592000, 64500)}
    state["structure"]["spot_usd"] = 65830.0  # intraday above 65,450
    st = tmp_path / "state.json"
    st.write_text(json.dumps(state), encoding="utf-8")
    client = _FakeClient([])  # still $0: no LLM call
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])
    kwargs["env"] = _env(OI_STATE_PATH=str(st))
    kwargs["outcomes_path"] = tmp_path / "o.jsonl"
    assert db.run(**kwargs) == 0
    assert client.messages.calls == []
    txt = sends[0][2]
    # The alert shape holds under pressure too: one sentence carries the
    # posture AND why, because the day something is happening is the worst
    # day to make the reader assemble it from four blocks.
    assert txt.split("\n")[2] == (
        "<b>Watch tonight's 00:00 UTC close.</b> "
        # NO ADVERB: "already 0.6% above" reads as an escape under way
        # when the number says the level is a hair off (round 17). But
        # the branch must still say what the close DOES — dropping the
        # adverb dropped the only clause naming a consequence, and K-25
        # came back as a regression on it (round 19).
        # THE DIRECTION, NAMED: "a close there" left the reader to infer
        # which way, on the branch where price is already past the level.
        "Spot is 0.6% above 65,450; a close above it triggers the long.")
    assert "Still valid" not in txt
    assert "Status:" not in txt and "Triggers" not in txt


def test_checkin_day_with_broken_trigger_generates_full_brief(tmp_path):
    db = _load_daily_brief()
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "2026-07-20-BTC.read.json").write_text(
        json.dumps(_swing_read_dict(up=64800, dn=63700)), encoding="utf-8")
    state = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    # Jul 21 daily close ABOVE the prior brief's 64,800 up trigger -> bias
    # broke -> fresh full brief. The fresh (GOLDEN) read's triggers at
    # 65,450/63,700 straddle that close, so the integrity gate passes — a
    # regenerated plan must look forward of the breaking close.
    state["series"] = {"candles_4h": _candles_4h_full_day(1784592000, 64900)}
    st = tmp_path / "state.json"
    st.write_text(json.dumps(state), encoding="utf-8")
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])
    kwargs["env"] = _env(OI_STATE_PATH=str(st))
    kwargs["outcomes_path"] = tmp_path / "o.jsonl"
    assert db.run(**kwargs) == 0
    assert len(client.messages.calls) == 2  # full generation + judge
    assert sends  # the fresh full brief went out


def test_no_secret_token_in_captured_output(tmp_path, capsys):
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    db.run(**_run_kwargs(tmp_path, client, sends, []))
    out = capsys.readouterr().out
    assert "SECRET-token" not in out


def test_missing_env_returns_2(tmp_path, capsys):
    db = _load_daily_brief()
    client = _FakeClient([ReadModel(**GOLDEN)])
    kwargs = _run_kwargs(tmp_path, client, [], [])
    kwargs["env"] = {"ANTHROPIC_API_KEY": "sk-test"}  # missing telegram creds
    rc = db.run(**kwargs)
    assert rc == 2
    out = capsys.readouterr().out
    assert "TELEGRAM_BOT_TOKEN" in out
    assert "sk-test" not in out


def test_starved_state_aborts_without_calling_the_llm(tmp_path):
    # Core blocks missing (e.g. Binance geo-blocked -> HTTP 451) => no brief:
    # send a "data unavailable" notice, log an aborted metric, never spend on the LLM.
    import json as _json
    starved = tmp_path / "starved-state.json"
    starved.write_text(_json.dumps({
        "ts": NOW, "stablecoins": {"supply_usd": 3e11}, "etf": {"status": "unavailable"},
        "_gaps": ["candles_4h: HTTP Error 451", "oi: HTTP Error 451", "spot: HTTP Error 451"],
    }), encoding="utf-8")
    db = _load_daily_brief()
    client = _FakeClient([])  # if the LLM is called, _SeqMessages will IndexError
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])
    kwargs["env"] = _env(OI_STATE_PATH=str(starved))
    rc = db.run(**kwargs)
    assert rc == 0
    assert client.messages.calls == []                    # never called the model
    assert any("no brief" in s[2].lower() for s in sends)  # notice was sent
    metrics = (tmp_path / "metrics.jsonl").read_text(encoding="utf-8")
    assert '"aborted": "core-data-missing"' in metrics


def test_gate_failure_sends_warning_logs_fail_exits_0(tmp_path):
    db = _load_daily_brief()
    bad = json.loads(json.dumps(GOLDEN))
    bad["verdict"]["atoms"][0]["display"] = "63,000"  # wrong pointer -> gate rejects
    client = _FakeClient([ReadModel(**bad)] * 6)  # exhausts both generate attempts
    sends = []
    rc = db.run(**_run_kwargs(tmp_path, client, sends, []))
    assert rc == 0
    assert len(sends) == 1
    assert "failed the quality gate" in sends[0][2]
    rows = metrics_mod.load_metrics(tmp_path / "metrics.jsonl")
    assert rows[0]["passed"] is False and rows[0]["lint_pass"] is False
    assert not (tmp_path / "briefs" / "2026-07-22-BTC.md").exists()


def test_telegram_send_failure_still_logs_metrics(tmp_path):
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])

    def boom_send(token, chat_id, text):
        raise RuntimeError("telegram down")

    kwargs = _run_kwargs(tmp_path, client, [], [])
    kwargs["telegram_send"] = boom_send
    rc = db.run(**kwargs)
    assert rc == 0  # a Telegram outage doesn't crash the schedule
    rows = metrics_mod.load_metrics(tmp_path / "metrics.jsonl")
    assert len(rows) == 1
    assert rows[0]["passed"] is True  # brief was generated + judged fine


def test_second_run_same_day_reuses_read_and_spends_zero(tmp_path):
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    sends = []
    # First run: pays generate + judge (2 LLM calls), writes the read cache.
    client1 = _FakeClient([ReadModel(**GOLDEN), verdict])
    assert db.run(**_run_kwargs(tmp_path, client1, sends, [])) == 0
    assert len(client1.messages.calls) == 2
    assert (tmp_path / "briefs" / "2026-07-22-BTC.read.json").exists()
    # Second run same day: an empty client — any LLM call would IndexError.
    client2 = _FakeClient([])
    assert db.run(**_run_kwargs(tmp_path, client2, sends, [])) == 0
    assert client2.messages.calls == []          # $0: no generate, no judge
    assert len(sends) == 2                       # still re-sent to Telegram
    rows = metrics_mod.load_metrics(tmp_path / "metrics.jsonl")
    assert len(rows) == 2
    assert rows[1].get("cached") is True
    assert rows[1]["cost_usd"] == 0.0


def test_force_fresh_bypasses_the_read_cache(tmp_path):
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client1 = _FakeClient([ReadModel(**GOLDEN), verdict])
    assert db.run(**_run_kwargs(tmp_path, client1, [], [])) == 0
    # Re-run with OI_FORCE_FRESH=1: the model IS called again.
    client2 = _FakeClient([ReadModel(**GOLDEN), verdict])
    kwargs = _run_kwargs(tmp_path, client2, [], [])
    kwargs["env"] = _env(OI_FORCE_FRESH="1")
    assert db.run(**kwargs) == 0
    assert len(client2.messages.calls) == 2


def test_state_cache_skips_data_refetch_on_rerun(tmp_path):
    import shutil
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    # Seed today's state cache; no OI_STATE_PATH — assemble_state would need a
    # real getter, so getter=None crashing proves the cache was used instead.
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    shutil.copy(STATE_PATH, briefs / "2026-07-22-BTC.state.json")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    kwargs = _run_kwargs(tmp_path, client, [], [])
    env = _env(); env.pop("OI_STATE_PATH")
    kwargs["env"] = env
    assert db.run(**kwargs) == 0                 # no crash: never re-fetched
    assert len(client.messages.calls) == 2       # generated from cached state


def test_judge_failure_never_blocks_the_send(tmp_path):
    # The judge is a scorer, not a gate: a crash there (e.g. truncated JSON ->
    # pydantic ValidationError) must still deliver the brief to Telegram.
    db = _load_daily_brief()

    class _JudgeBoomMessages(_SeqMessages):
        def parse(self, **kw):
            self.calls.append(kw)
            if len(self.calls) == 1:
                return SimpleNamespace(parsed_output=ReadModel(**GOLDEN), usage=_usage())
            raise ValueError("Invalid JSON: EOF while parsing a string")

    client = _FakeClient([])
    client.messages = _JudgeBoomMessages([])
    sends = []
    rc = db.run(**_run_kwargs(tmp_path, client, sends, []))
    assert rc == 0
    assert len(sends) == 1                       # brief WAS sent
    rows = metrics_mod.load_metrics(tmp_path / "metrics.jsonl")
    assert rows[0]["judge_accuracy"] is None and rows[0]["passed"] is None


def test_previous_call_line_rides_along_in_telegram(tmp_path):
    # Yesterday's saved read gets scored against today's 4h closes and the
    # verdict line is appended to the Telegram message (before the footer).
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "2026-07-21-BTC.read.json").write_text(json.dumps(GOLDEN), encoding="utf-8")
    # State with candles after GOLDEN's snapshot (2026-07-16T12:28Z): one 4h
    # candle closing above the 65,450 up trigger.
    state = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    state["series"] = {"candles_4h": [
        {"t": 1784205600, "o": 65000, "h": 65700, "l": 64900, "c": 65600, "v": 1.0},
        {"t": 1784220000, "o": 65600, "h": 66100, "l": 65500, "c": 66000, "v": 1.0},
    ]}  # opens Jul 16 14:00Z / 18:00Z — both closed long before NOW (Jul 22)
    st_path = tmp_path / "state-with-candles.json"
    st_path.write_text(json.dumps(state), encoding="utf-8")

    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])
    kwargs["env"] = _env(OI_STATE_PATH=str(st_path))
    kwargs["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    assert db.run(**kwargs) == 0
    assert len(sends) == 1
    text = sends[0][2]
    assert "Previous call: 65,450 up trigger broke" in text
    rows = (tmp_path / "levels_outcomes.jsonl").read_text().splitlines()
    assert len(rows) == 1
    assert json.loads(rows[0])["outcome"] == "up_break"


FRIDAY = 1785479400  # 2026-07-31 06:30 UTC (a Friday)


def test_friday_sends_the_weekly_report_once(tmp_path):
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])
    kwargs["now_ts"] = FRIDAY
    kwargs["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    assert db.run(**kwargs) == 0
    assert len(sends) == 2                       # brief + weekly report
    assert "📊 System weekly ·" in sends[1][2]
    # same-day re-run (cache): brief resent, weekly deduped by the marker
    client2 = _FakeClient([])
    kwargs2 = _run_kwargs(tmp_path, client2, sends, [])
    kwargs2["now_ts"] = FRIDAY
    kwargs2["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    assert db.run(**kwargs2) == 0
    assert len(sends) == 3                       # only the cached brief
    assert "Weekly report" not in sends[2][2]


def test_non_friday_sends_no_weekly_report(tmp_path):
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])  # NOW = a Wednesday
    kwargs["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    assert db.run(**kwargs) == 0
    assert len(sends) == 1


def test_freeze_session_levels_pins_levels_recomputes_derived(tmp_path):
    db = _load_daily_brief()
    cache = tmp_path / "2026-07-30-BTC.state.json"
    cache.write_text(json.dumps({
        "levels": {"bull_trigger_usd": 64800, "bear_trigger_usd": 63100},
        "structure": {"vp_week": {"poc": 64300, "val": 63100, "vah": 64800}},
        "options": {"flip_usd": 63200, "flip_display": 63200},
        "series": {"avwap": {"from_swing_low": 63920}},
    }), encoding="utf-8")
    fresh = {
        "levels": {"bull_trigger_usd": 64900, "bear_trigger_usd": 63000},
        "structure": {"spot_usd": 64500.0, "day_low": 63900,
                      "vp_week": {"poc": 64100, "val": 63000, "vah": 64900}},
        "options": {"flip_usd": 63300, "flip_display": 63300, "iv_front_pct": 26.2},
        "series": {"avwap": {"from_swing_low": 63990}},
    }
    out = db._freeze_session_levels(fresh, cache)
    # Decision levels pinned to the session's first brief...
    assert out["levels"]["bull_trigger_usd"] == 64800
    assert out["structure"]["vp_week"]["vah"] == 64800
    assert out["options"]["flip_usd"] == 63200
    assert out["series"]["avwap"]["from_swing_low"] == 63920
    # ...while live data stays fresh and derived is recomputed at the new spot.
    assert out["options"]["iv_front_pct"] == 26.2
    assert out["structure"]["spot_usd"] == 64500.0
    assert out["derived"]["dist_up_usd"] == 300   # 64,800 - 64,500
    assert out["derived"]["dist_dn_usd"] == 1400  # 64,500 - 63,100


def test_freeze_session_levels_noop_without_cache(tmp_path):
    db = _load_daily_brief()
    fresh = {"levels": {"bull_trigger_usd": 64900, "bear_trigger_usd": 63000}}
    out = db._freeze_session_levels(dict(fresh), tmp_path / "absent.json")
    assert out["levels"]["bull_trigger_usd"] == 64900


def test_generation_api_failure_notifies_and_never_crashes(tmp_path):
    # A client that raises on every generate call (e.g. 529 Overloaded):
    # the run must send a clear notice, log an aborted metrics row, exit 0.
    db = _load_daily_brief()

    class _Boom:
        def __init__(self):
            self.calls = []

        def parse(self, **kw):
            self.calls.append(kw)
            raise RuntimeError("overloaded")

    class _BoomClient:
        def __init__(self):
            self.messages = _Boom()

    sleeps = []
    sends = []
    kwargs = _run_kwargs(tmp_path, _BoomClient(), sends, [])
    kwargs["sleeper"] = sleeps.append
    assert db.run(**kwargs) == 0
    assert any("no brief today" in s[2] for s in sends)
    assert sleeps == [30, 60]  # backoff attempted before giving up
    rows = metrics_mod.load_metrics(tmp_path / "metrics.jsonl")
    assert rows[-1]["aborted"].startswith("generation-api:")


def test_market_history_one_line_per_day(tmp_path):
    # A full run appends the day's fingerprint; a same-day re-run (cached
    # read, $0) must NOT duplicate it — the archive keeps the 06:30 snapshot.
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    kwargs = _run_kwargs(tmp_path, client, [], [])
    kwargs["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    assert db.run(**kwargs) == 0
    hp = tmp_path / "market_history.jsonl"
    rows = [json.loads(l) for l in hp.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["date"] == "2026-07-22"
    assert rows[0]["spot"] == json.loads(
        Path(STATE_PATH).read_text(encoding="utf-8"))["structure"]["spot_usd"]
    assert "funding_pctile_90d" in rows[0] and "regime" in rows[0]

    # Second run same day: cached-read path, still exactly one line.
    kwargs2 = _run_kwargs(tmp_path, _FakeClient([]), [], [])
    kwargs2["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    assert db.run(**kwargs2) == 0
    assert len(hp.read_text(encoding="utf-8").splitlines()) == 1


def test_market_history_never_blocks(tmp_path, capsys):
    # An unwritable path must be swallowed with a notice, never raised.
    db = _load_daily_brief()
    blocker = tmp_path / "blocker"
    blocker.write_text("", encoding="utf-8")  # a FILE where a dir is needed
    db._append_market_history({}, "2026-07-22", "2026-07-22T06:30:00Z",
                              blocker / "market_history.jsonl")
    assert "market history append failed" in capsys.readouterr().out


def test_multi_asset_run_produces_one_brief_per_asset(tmp_path):
    # OI_ASSETS="BTC,ETH": two full flows off the same seams — two briefs,
    # two sends, two metrics rows, one market-history row per asset.
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict,
                          ReadModel(**GOLDEN), verdict])
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])
    kwargs["env"] = _env(OI_ASSETS="BTC,ETH")
    kwargs["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    assert db.run(**kwargs) == 0
    assert (tmp_path / "briefs" / "2026-07-22-BTC.md").exists()
    assert (tmp_path / "briefs" / "2026-07-22-ETH.md").exists()
    assert len(sends) == 2
    rows = metrics_mod.load_metrics(tmp_path / "metrics.jsonl")
    assert [r["asset"] for r in rows] == ["BTC", "ETH"]
    hist = [json.loads(l) for l in
            (tmp_path / "market_history.jsonl").read_text().splitlines()]
    assert [h["asset"] for h in hist] == ["BTC", "ETH"]


def test_one_asset_failure_never_blocks_the_next(tmp_path, capsys):
    # BTC's generation crashing (empty client seq -> IndexError) must not
    # prevent ETH from running.
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    # First read raises (IndexError past the end); provide only ETH's pair.
    client = _FakeClient([])
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends, [])
    kwargs["env"] = _env(OI_ASSETS="BTC,ETH")
    kwargs["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    kwargs["sleeper"] = lambda s: None
    assert db.run(**kwargs) == 0
    out = capsys.readouterr().out
    # Both assets attempted; each aborted through the retry path, notified,
    # and neither killed the run.
    assert out.count("ABORTED") == 2
    assert any("BTC" in s[2] and "no brief today" in s[2] for s in sends)
    assert any("ETH" in s[2] and "no brief today" in s[2] for s in sends)


def test_friday_expiry_checkin_flow_delta_weekend_and_cards(tmp_path):
    # Friday Jul 31 2026 = the month's last Friday: the check must carry the
    # Deribit monthly expiry, the flow deltas vs the brief's cached state,
    # the weekend coverage rule and the cards line (panel 2026-07-31).
    db = _load_daily_brief()
    now_fri = 1785479400  # 2026-07-31 06:30 UTC
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    read = _swing_read_dict(up=64800, dn=63100)
    read["bias"] = "Swing bias: balance between 63,100 and 64,800"
    (briefs / "2026-07-30-BTC.read.json").write_text(
        json.dumps(read), encoding="utf-8")
    state = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    prior = json.loads(json.dumps(state))
    prior["perps"]["funding_8h_pct"] = 0.0085
    prior["perps"]["oi_btc"] = 104300.0
    prior["positioning"] = {"ls_global": 1.56}
    (briefs / "2026-07-30-BTC.state.json").write_text(
        json.dumps(prior), encoding="utf-8")
    # Jul 30 full UTC day of closes inside the triggers -> bias intact.
    state["series"] = {"candles_4h": _candles_4h_full_day(1785369600, 64400)}
    state["structure"]["spot_usd"] = 64424.0
    state["perps"]["funding_8h_pct"] = 0.0071
    state["perps"]["oi_btc"] = 103100.0
    state["positioning"] = {"ls_global": 1.42}
    st = tmp_path / "state.json"
    st.write_text(json.dumps(state), encoding="utf-8")

    # A live card in the journal -> the check carries the cards line.
    from openinterests.cards import journal as cards_journal
    from openinterests.cards.schema import CardSource, EntryZone, SetupCard, new_card_id
    card = SetupCard(
        card_id=new_card_id(), created_at="2026-07-30T06:30:00Z",
        source=CardSource(brief_id="2026-07-30T06:30Z", brief_hash="x" * 64,
                          lexicon_version="0.6", model_id="claude-opus-4-8"),
        asset="BTC", timeframe="swing", direction="long",
        entry_zone=EntryZone(min=64800.0, max=64800.0), invalidation=64300.0,
        targets=[66200.0], horizon_expiry="2026-08-04T06:30:00Z",
        confidence="mod")
    cards_journal.emit_event(card, "2026-07-30T06:30Z", tmp_path / "cards.jsonl")

    sends = []
    kwargs = _run_kwargs(tmp_path, _FakeClient([]), sends, [])
    kwargs["now_ts"] = now_fri
    kwargs["env"] = _env(OI_STATE_PATH=str(st))
    kwargs["outcomes_path"] = tmp_path / "o.jsonl"
    assert db.run(**kwargs) == 0
    # Friday: the check-in AND the weekly report both go out.
    assert len(sends) == 2
    txt = sends[0][2]
    # No bias line on a quiet day (preview review 2026-08-07).
    assert "Bias:" not in txt and "Swing bias:" not in txt
    # The flow deltas left the check-in (panel 2026-08-07, unanimous): raw
    # uninterpreted moves turned a continuity message into a small brief.
    assert "Flow since brief" not in txt
    # The monthly-expiry note went with the rest of the furniture when the
    # check-in became an alert (Vincent's arbitration 2026-08-07). A gamma
    # flip that can shift after settlement is a BRIEF fact; the check-in
    # says what to do today and which brief holds.
    assert "Deribit" not in txt
    # One tail line, always the same shape: the weekend variant said
    # nothing "next full brief" did not already say (preview 2026-08-07).
    assert "Next full brief: Monday Aug 03." in txt
    assert "Checks continue daily" not in txt
    assert "Cards: 1 live, none resolved yet" in txt


def test_per_asset_bots_route_sends(tmp_path):
    # OI_TG_TOKEN_ETH/OI_TG_CHAT_ETH set: ETH traffic moves to its own bot;
    # BTC stays on the default bot.
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict,
                          ReadModel(**GOLDEN), verdict])
    sends = []

    def telegram_send(token, chat_id, text):
        sends.append((token, chat_id))
        return {"ok": True}

    kwargs = _run_kwargs(tmp_path, client, [])
    kwargs["telegram_send"] = telegram_send
    kwargs["env"] = _env(OI_ASSETS="BTC,ETH",
                         OI_TG_TOKEN_ETH="999:ETH-token", OI_TG_CHAT_ETH="77")
    kwargs["outcomes_path"] = tmp_path / "levels_outcomes.jsonl"
    assert db.run(**kwargs) == 0
    # BTC brief on the default bot/chat, ETH brief on its own.
    assert ("123:SECRET-token", "42") in sends
    assert ("999:ETH-token", "77") in sends


def test_intraday_profile_routes_to_tactical_artifacts(tmp_path):
    """OI_PROFILE=intraday (Tactical Brief v1, 2026-08-01): '-tactical'
    artifact suffix (never collides with the swing session's caches), no
    check-in short-circuit, Tactical Brief title, intraday cards cohort."""
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    # The swing exemplar carries the structured first_target/invalidation
    # atoms cards need; only the cadence differs for the tactical run.
    golden = json.loads(
        (FIX.parent.parent / "exemplars" / "BTC-swing-2026-07-16-1228Z.read.json")
        .read_text(encoding="utf-8"))
    golden["meta"] = {**golden["meta"], "cadence": "intraday-pre-newyork"}
    client = _FakeClient([ReadModel(**golden), verdict])
    sends = []
    kw = _run_kwargs(tmp_path, client, sends, [])
    kw["env"] = _env(OI_PROFILE="intraday")
    rc = db.run(**kw)
    assert rc == 0

    briefs = kw["briefs_dir"]
    md_path = briefs / "2026-07-22-BTC-tactical.md"
    assert md_path.exists()
    assert (briefs / "2026-07-22-BTC-tactical.state.json").exists()
    assert not (briefs / "2026-07-22-BTC.md").exists()  # swing namespace untouched
    assert md_path.read_text(encoding="utf-8").startswith("# Day Trade Brief · BTC")
    assert len(sends) == 1  # full brief sent, no check-in short-circuit

    rows = [json.loads(ln) for ln in
            (tmp_path / "cards.jsonl").read_text(encoding="utf-8").splitlines()]
    emitted = [r for r in rows if r.get("event") == "emitted"]
    assert emitted and all(r["card"]["timeframe"] == "intraday" for r in emitted)


def test_intraday_brief_invisible_to_swing_tooling(tmp_path):
    """The '-tactical' suffix must not match the swing globs: check-ins,
    event check and the panel all look for *-{asset}.{md,read.json}."""
    from openinterests.levels_tracker import latest_prior_read
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "2026-07-21-BTC-tactical.read.json").write_text(
        json.dumps(GOLDEN), encoding="utf-8")
    assert latest_prior_read(briefs, "2026-07-22", asset="BTC") is None


def test_asset_crash_alerts_the_reader(tmp_path):
    """Project review 2026-08-02: a crash outside the gate/API paths used to
    fail silently — the reader had to wonder why nothing arrived."""
    db = _load_daily_brief()
    client = _FakeClient([])
    sends = []
    kw = _run_kwargs(tmp_path, client, sends, [])
    kw["env"] = _env(OI_STATE_PATH=str(tmp_path / "missing-state.json"))
    rc = db.run(**kw)
    assert rc == 0                       # the run itself survives
    assert any("run crashed" in text and "BTC" in text
               for _, _, text in sends)


def test_asset_crash_alert_failure_never_raises(tmp_path):
    db = _load_daily_brief()
    client = _FakeClient([])

    calls = {"n": 0}

    def broken_send(token, chat_id, text):
        calls["n"] += 1
        raise RuntimeError("telegram down")

    kw = _run_kwargs(tmp_path, client, [], [])
    kw["telegram_send"] = broken_send
    kw["env"] = _env(OI_STATE_PATH=str(tmp_path / "missing-state.json"))
    assert db.run(**kw) == 0
    assert calls["n"] >= 1               # it tried; failure stayed contained


def test_plan_chart_lands_before_the_narrative(tmp_path):
    """Reader 2026-08-06 ("en 10s j'ai compris"): the chart is the entry
    point — the image must reach Telegram BEFORE the text, not after it."""
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    order, sends = [], []
    kwargs = _run_kwargs(tmp_path, client, sends)
    inner_send = kwargs["telegram_send"]

    def telegram_send(token, chat_id, text):
        order.append("text")
        return inner_send(token, chat_id, text)

    def send_photo(token, chat_id, path, caption=None):
        order.append("chart")
        return {"ok": True}

    kwargs["telegram_send"] = telegram_send
    # Neutralise the browser dependency so the ORDER is what is under test,
    # not whether this host can screenshot.
    from openinterests.renderers import plan_chart as pc
    orig_html, orig_shot = pc.plan_chart_html, pc.screenshot_html
    pc.plan_chart_html = lambda *a, **k: "<html></html>"
    pc.screenshot_html = lambda html, png, **k: (Path(png).write_bytes(b"x"), True)[1]
    try:
        assert db.run(send_photo=send_photo, **kwargs) == 0
    finally:
        pc.plan_chart_html, pc.screenshot_html = orig_html, orig_shot
    assert order == ["chart", "text"], order


# --- Product split: brief bot vs trading-agent bot (2026-08-06) ------------
def test_cards_move_to_the_agent_bot_when_one_is_configured(tmp_path):
    """Two layers, two products (Vincent 2026-08-06). With an agent bot
    configured, the brief message carries the brief and its OWN scorecard
    only; every card artefact ships to the agent bot instead.

    And since 2026-08-07 the agent bot carries EVENTS: a card that merely
    EXISTS is not an event, so a quiet book sends nothing. What is carried
    lives in the weekly dashboard, which has no deadline either.
    """
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends)
    kwargs["env"] = dict(kwargs["env"], OI_TG_TOKEN_AGENT="agent-token")
    # seed one live card so the agent product has something to say
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    src = CardSource(brief_id="b", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="m")
    card = SetupCard(
        card_id=new_card_id(), created_at="2026-07-22T00:30:00Z", source=src,
        asset="BTC", timeframe="intraday", direction="long",
        entry_zone=EntryZone(min=64000.0, max=64000.0), invalidation=63400.0,
        targets=[65900.0], horizon_expiry="2026-07-22T12:30:00Z",
        confidence="mod")
    _j.emit_event(card, "2026-07-22T00:30Z", kwargs["cards_path"])
    # a SECOND card, emitted TODAY, that fills inside the first's
    # entry→stop span in the opposite direction: an event, not a state
    conflict = SetupCard(
        card_id=new_card_id(), created_at="2026-07-22T00:30:00Z", source=src,
        asset="BTC", timeframe="intraday", direction="short",
        entry_zone=EntryZone(min=63700.0, max=63700.0), invalidation=64100.0,
        targets=[62000.0], horizon_expiry="2026-07-22T12:30:00Z",
        confidence="mod")
    _j.emit_event(conflict, "2026-07-22T00:30Z", kwargs["cards_path"])
    _j.append_event({"event": "filled", "card_id": card.card_id,
                     "ts": "2026-07-22T01:00:00Z", "entry_ref": 64000.0},
                    kwargs["cards_path"])
    assert db.run(**kwargs) == 0

    by_token = {}
    for token, chat, text in sends:
        by_token.setdefault(token, []).append(text)
    assert "agent-token" in by_token, [t for t, _, _ in sends]
    agent_text = "\n".join(by_token["agent-token"])
    assert "Trading agent" in agent_text
    assert "⚠" in agent_text and "nothing is netted" in agent_text
    # one notification for the whole book, not one per asset
    assert len(by_token["agent-token"]) == 1
    brief_text = "\n".join(v for k, v in
                           ((k, "\n".join(v)) for k, v in by_token.items())
                           if k != "agent-token")
    # the cards live-block and scorecard left the brief entirely
    assert "Live cards" not in brief_text
    assert "Track record" not in brief_text
    # ...and the agent bot got them, on the user's own chat id
    assert any(chat == "42" for token, chat, _ in sends if token == "agent-token")


def test_the_book_and_its_chart_ride_the_weekly_dashboard(tmp_path):
    """Vincent, 2026-08-07: what is CARRIED has no deadline during
    calibration, because no capital moves — so it lives in the dashboard,
    which already existed for it. The daily agent bot keeps the events."""
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends, photos = [], []
    kwargs = _run_kwargs(tmp_path, client, sends)
    kwargs["env"] = dict(kwargs["env"], OI_TG_TOKEN_AGENT="agent-token",
                         OI_FORCE_WEEKLY="1")
    kwargs["send_photo"] = lambda t, c, p, caption=None: photos.append(
        (t, str(p), caption)) or {"ok": True}
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    card = SetupCard(
        card_id=new_card_id(), created_at="2026-07-22T00:30:00Z",
        source=CardSource(brief_id="b", brief_hash="x" * 64,
                          lexicon_version="0.6", model_id="m"),
        asset="BTC", timeframe="intraday", direction="long",
        entry_zone=EntryZone(min=64000.0, max=64000.0), invalidation=63400.0,
        targets=[65900.0], horizon_expiry="2026-07-22T12:30:00Z",
        confidence="mod")
    _j.emit_event(card, "2026-07-22T00:30Z", kwargs["cards_path"])
    _j.append_event({"event": "filled", "card_id": card.card_id,
                     "ts": "2026-07-22T01:00:00Z", "entry_ref": 64000.0},
                    kwargs["cards_path"])
    # Neutralise the browser: what is under test is the WIRING, not whether
    # this host can screenshot.
    from openinterests.renderers import plan_chart as pc
    orig_html, orig_shot = pc.plan_chart_html, pc.screenshot_html
    pc.plan_chart_html = lambda *a, **k: "<html></html>"
    pc.screenshot_html = lambda html, png, **k: (Path(png).write_bytes(b"x"), True)[1]
    try:
        assert db.run(**kwargs) == 0
    finally:
        pc.plan_chart_html, pc.screenshot_html = orig_html, orig_shot
    weekly = [t for _, _, t in sends if "System weekly" in t]
    assert len(weekly) == 1, [t[:40] for _, _, t in sends]
    # the book is IN the dashboard: exposure in R, then what is carried —
    # rendered by the ONE book renderer, not by a second implementation
    assert "1 open · risk 1R" in weekly[0], weekly[0]
    assert "▲ BTC LONG 64,000" in weekly[0], weekly[0]
    assert "IN POSITION" in weekly[0], weekly[0]
    # the 24h resolutions stay on the DAILY surface: a week-old event next
    # to a live book restates history as news
    assert "TODAY" not in weekly[0], weekly[0]
    # ...and its chart follows its TEXT, on the dashboard's own chat: two
    # halves of one artefact in two chats is a split nobody asked for
    # ONE PICTURE PER CARD (2026-08-08), each on its own path — every
    # card used to overwrite one `.agent.png`, so the panel's glob then
    # reviewed an arbitrary one.
    book_shots = [(t, p, c) for t, p, c in photos if ".agent.png" in p]
    assert len(book_shots) == 1, photos
    t, p, c = book_shots[0]
    assert t == "123:SECRET-token", photos
    assert c == "BTC · IN 64,000 · 1/1", photos
    assert p.endswith("2026-07-22-BTC.0.agent.png"), p
    # the dashboard is persisted like every other product, so the panel can
    # review it in production and not only in preview
    assert (tmp_path / "briefs" / "2026-07-22-dashboard.md").exists()


def test_a_conflict_is_announced_once_and_never_again(tmp_path):
    """The 06:30 pass, the 13:00 pass and any manual re-run share a UTC
    date, so the same conflict went out three times — and a notification
    that repeats itself is the thing a reader learns to ignore. Keyed on
    the CARD, not on the rendered text: the 13:00 run prices BTC alone, so
    the text differs while the event is the same."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    p = tmp_path / "cards.jsonl"
    src = CardSource(brief_id="b", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="m")
    held = SetupCard(
        card_id=new_card_id(), created_at="2026-07-22T00:30:00Z", source=src,
        asset="BTC", timeframe="intraday", direction="long",
        entry_zone=EntryZone(min=64000.0, max=64000.0), invalidation=63400.0,
        targets=[65900.0], horizon_expiry="2026-07-22T12:30:00Z",
        confidence="mod")
    _j.emit_event(held, "2026-07-22T00:30Z", p)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-22T01:00:00Z", "entry_ref": 64000.0}, p)
    new = SetupCard(
        card_id=new_card_id(), created_at="2026-07-22T00:30:00Z", source=src,
        asset="BTC", timeframe="intraday", direction="short",
        entry_zone=EntryZone(min=63700.0, max=63700.0), invalidation=64100.0,
        targets=[62000.0], horizon_expiry="2026-07-22T12:30:00Z",
        confidence="mod")
    _j.emit_event(new, "2026-07-22T00:30Z", p)

    text, fresh = db._agent_events(p, "2026-07-22", {"BTC": 64000.0}, set())
    assert "⚠" in text and fresh == {new.card_id}
    # the same day, the next run: the card was announced, so nothing fires
    again, more = db._agent_events(p, "2026-07-22", {"BTC": 64000.0}, fresh)
    assert again == "" and more == set()
    # ...and the ID survives a process boundary, unlike a salted hash()
    assert all(isinstance(c, str) for c in fresh)


def test_a_quiet_book_sends_no_agent_message(tmp_path):
    """Vincent, 2026-08-07: the agent bot fires when something HAPPENED.
    A card that merely exists is a state fact — it belongs to the weekly
    dashboard, which is where it now lives. A quiet day is silent."""
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    kwargs = _run_kwargs(tmp_path, client, sends)
    kwargs["env"] = dict(kwargs["env"], OI_TG_TOKEN_AGENT="agent-token")
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    _j.emit_event(SetupCard(
        card_id=new_card_id(), created_at="2026-07-16T12:28:00Z",
        source=CardSource(brief_id="b", brief_hash="x" * 64,
                          lexicon_version="0.6", model_id="m"),
        asset="BTC", timeframe="intraday", direction="long",
        entry_zone=EntryZone(min=64000.0, max=64000.0), invalidation=63400.0,
        targets=[65900.0], horizon_expiry="2026-07-17T00:28:00Z",
        confidence="mod"), "2026-07-16T12:28Z", kwargs["cards_path"])
    assert db.run(**kwargs) == 0
    assert not [t for t, _, _ in sends if t == "agent-token"], sends


def test_without_an_agent_bot_the_brief_is_unchanged(tmp_path):
    db = _load_daily_brief()
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=4, notes="ok")
    client = _FakeClient([ReadModel(**GOLDEN), verdict])
    sends = []
    assert db.run(**_run_kwargs(tmp_path, client, sends)) == 0
    assert len(sends) == 1  # one product, one message, exactly as before


def test_grade_leaves_the_decision_box_but_the_net_ratio_stays():
    from openinterests.read import load_read
    from openinterests.renderers.long_form import render_long_form
    from pathlib import Path as _P
    fix = _P(__file__).resolve().parent.parent / "fixtures"
    read = load_read(fix / "2026-07-16-1228Z-read.json")
    for lv in read.levels:
        lv.grade = "B"
    md = render_long_form(read)
    box = md.split("```")[1]
    assert "Setup" not in box
    assert "net (" in box or "plan below" in box


# --- Agent book v2: the three-vendor review of 2026-08-07 ------------------
def _seed_card(cards_path, *, asset, direction, entry, stop, target,
               expiry="2026-07-26T00:00:00Z", cid=None,
               timeframe="swing", ruleset=None):
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)
    card = SetupCard(
        card_id=cid or new_card_id(), created_at="2026-07-22T03:00:00Z",
        source=CardSource(brief_id="b", brief_hash="x" * 64,
                          lexicon_version="0.6", model_id="m"),
        asset=asset, timeframe=timeframe, direction=direction,
        entry_zone=EntryZone(min=entry, max=entry), invalidation=stop,
        targets=[target], horizon_expiry=expiry, confidence="mod",
        ruleset=ruleset)
    _j.emit_event(card, "2026-07-22T03:00Z", cards_path)
    return card


def test_agent_book_queues_by_proximity_across_assets(tmp_path):
    """The next thing to happen does not care which asset it belongs to
    (panel 2026-08-07, three voices: the nearest trigger was buried under
    its asset's section)."""
    db = _load_daily_brief()
    p = tmp_path / "cards.jsonl"
    _seed_card(p, asset="BTC", direction="long",
               entry=66000.0, stop=65000.0, target=68000.0)   # +3.1% away
    _seed_card(p, asset="ETH", direction="short",
               entry=1980.0, stop=2020.0, target=1880.0)      # -1.0% away
    book = db._agent_book(p, {"BTC": 64000.0, "ETH": 2000.0}, NOW)
    assert book.index("ETH SHORT") < book.index("BTC LONG"), book


def test_agent_book_shows_live_price_and_unrealised_r(tmp_path):
    """Unanimous critical finding: without spot and P&L the book cannot be
    acted on. The sign must follow the DIRECTION, not the price move."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    card = _seed_card(p, asset="BTC", direction="short",
                      entry=64000.0, stop=64500.0, target=63000.0)
    _j.append_event({"event": "filled", "card_id": card.card_id,
                     "ts": "2026-07-22T04:00:00Z", "entry_ref": 64000.0}, p)
    # spot 63,750 = 250 below a short entry risking 500 -> +0.5R, -0.4% price
    book = db._agent_book(p, {"BTC": 63750.0}, NOW)
    assert "IN POSITION" in book
    assert "+0.4%" in book and "+0.5R" in book, book


def test_no_legend_because_the_marker_says_what_it_means(tmp_path):
    """Vincent, 2026-08-07: *"a-t-on vraiment besoin de cette légende à
    chaque fois ?"* A legend is the symptom of a symbol that does not say
    what it means, and `⚠` carried TWO meanings — which is exactly why it
    needed explaining, and why the two legends once defined it two
    different ways in one line.

    One is actionable and now spells itself out (`⚠ opposite LONG`). The
    other — an out-of-band ratio — is not: nothing is filtered, emission
    is frozen until the round-1 verdict. The ratio stays printed on the
    row for anyone who wants it; judging EMISSION QUALITY is a weekly-
    dashboard question, not something to re-read every morning."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    held = _seed_card(p, asset="BTC", direction="long",
                      entry=64900.0, stop=64000.0, target=66924.0)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-21T12:00:00Z", "entry_ref": 64900.0}, p)
    _seed_card(p, asset="BTC", direction="short",      # ratio 15.8, opposite
               entry=64400.0, stop=64800.0, target=57759.0)
    book = db._agent_book(p, {"BTC": 64369.0}, NOW)
    # the ratio is on the row, unflagged and unexplained — it needs neither
    assert "16.6R" in book and "16.6R ⚠" not in book
    # the one marker left says what it means, so nothing defines it below
    assert "⚠ vs LONG" in book
    assert "⚠ =" not in book and "R:R outside" not in book
    # …and there is no legend line at all: with fewer than three resolved
    # cards the book has no footer, and nothing had to be added to it.
    assert not [l for l in book.splitlines() if l.startswith("<i>")]


def test_an_order_beyond_an_open_stop_says_it_comes_after(tmp_path):
    """D-08 on its fourth round. A waiting SHORT at 63,300 against an open
    LONG 64,900 stopping at 64,000 was filed as an unflagged conflict —
    three reviewers, three rounds. They are right that the book said
    nothing and wrong that it is a conflict: the stop is hit first, so the
    two are never carried together. It is a SUCCESSION, and saying so
    answers the finding instead of contradicting it.

    The conflict marker still fires where a conflict is real — anywhere
    inside the open position's stop→target span, which is where both would
    be live at once."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    held = _seed_card(p, asset="BTC", direction="long",
                      entry=64900.0, stop=64000.0, target=66924.0)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-21T12:00:00Z", "entry_ref": 64900.0}, p)
    _seed_card(p, asset="BTC", direction="short",     # beyond the stop
               entry=63300.0, stop=63900.0, target=61000.0)
    book = db._agent_book(p, {"BTC": 64369.0}, NOW)
    assert "↷ after SL" in book, book
    assert "⚠" not in book, book
    # AT the stop is the purest succession of all — the order fills
    # exactly when that stop is hit — and a strict `>` dropped it
    # silently: "succession ETH SHORT→ETH LONG (SL 1,882.5 = entrée) sans
    # marqueur relationnel", round 18, on the real book.
    at = tmp_path / "at.jsonl"
    h = _seed_card(at, asset="ETH", direction="short",
                   entry=1825.0, stop=1882.5, target=1750.0)
    _j.append_event({"event": "filled", "card_id": h.card_id,
                     "ts": "2026-07-21T12:00:00Z", "entry_ref": 1825.0}, at)
    _seed_card(at, asset="ETH", direction="long",   # entry IS that stop
               entry=1882.5, stop=1860.0, target=1930.0)
    assert "↷ after SL" in db._agent_book(at, {"ETH": 1840.0}, NOW)
    # BOTH ENDS, for the same reason: at its target the position is also
    # closed at that very price. The stop end stopped counting as a
    # conflict and the target end did not (found by `/code-review`).
    tg = tmp_path / "tg.jsonl"
    h2 = _seed_card(tg, asset="BTC", direction="long",
                    entry=64900.0, stop=64000.0, target=66924.0)
    _j.append_event({"event": "filled", "card_id": h2.card_id,
                     "ts": "2026-07-21T12:00:00Z", "entry_ref": 64900.0}, tg)
    _seed_card(tg, asset="BTC", direction="short",   # entry IS that target
               entry=66924.0, stop=67400.0, target=65000.0)
    at_target = db._agent_book(tg, {"BTC": 65200.0}, NOW)
    assert "↷ after SL" in at_target, at_target
    assert "⚠" not in at_target and "opposite an open card" not in at_target
    # …and EXPOSURE stays silent, because nothing is carried at once
    assert "opposite an open card" not in book, book

    # The real conflict: an order that fills while the position is live.
    q = tmp_path / "clash.jsonl"
    held2 = _seed_card(q, asset="BTC", direction="long",
                       entry=64900.0, stop=64000.0, target=66924.0)
    _j.append_event({"event": "filled", "card_id": held2.card_id,
                     "ts": "2026-07-21T12:00:00Z", "entry_ref": 64900.0}, q)
    _seed_card(q, asset="BTC", direction="short", entry=65800.0,
               stop=66300.0, target=64200.0)          # inside stop→target
    clash = db._agent_book(q, {"BTC": 64369.0}, NOW)
    assert "⚠ vs LONG" in clash, clash
    assert "1 waiting opposite an open card" in clash, clash


def test_exposure_says_what_the_aggregate_hides(tmp_path):
    """Two round-15 dashboard findings, one block. "Conflit BTC LONG ouvert
    vs SHORT en attente non signalé dans EXPOSURE": the marker is on the
    ROW, and the block that answers *what am I carrying* said nothing, so
    a reviewer counted independent bets that are not independent. "Total
    +20,5R agrégé masque qu'une carte pèse 15,8R": an aggregate that hides
    its own distribution reads as a diversified book when it is one bet.

    Both lines appear only when they are TRUE, and both carry the numbers
    that make them checkable without recomputing anything."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    held = _seed_card(p, asset="BTC", direction="long",
                      entry=64900.0, stop=64000.0, target=66924.0)   # 2.2R
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-21T12:00:00Z", "entry_ref": 64900.0}, p)
    _seed_card(p, asset="BTC", direction="short",                    # 16.6R
               entry=64400.0, stop=64800.0, target=57759.0)
    book = db._agent_book(p, {"BTC": 64369.0}, NOW)
    head = book.split("<b>IN POSITION")[0]
    # ON THE PRINTED NUMBERS: the rows above say +2.2R and +16.6R, so the
    # total says 18.8 — the exact sum is 18.85, right to the cent and
    # wrong on the page, which is the D-01 addition this line exists to
    # close rather than to reopen (found by `/code-review`).
    assert "1 open · risk 1R → +2.2R" in head, head
    assert "1 waiting · risk 1R if filled → +16.6R" in head, head
    # …AND WHAT THE TOTAL IS OF: it sums both groups, and a line
    # that does not say so invites a check against one of them (r20).
    assert "Top card +16.6R of +18.8R open + waiting" in head, head
    assert "1 waiting opposite an open card" in head, head
    # A book with neither concentration nor conflict says neither.
    q = tmp_path / "quiet.jsonl"
    _seed_card(q, asset="BTC", direction="long",
               entry=64000.0, stop=63500.0, target=65000.0)
    _seed_card(q, asset="ETH", direction="long",
               entry=1900.0, stop=1880.0, target=1940.0)
    quiet = db._agent_book(q, {"BTC": 64300.0, "ETH": 1912.0}, NOW)
    assert "Top card" not in quiet and "opposite an open card" not in quiet


def test_agent_book_leads_with_exposure_then_a_titled_today_block(tmp_path):
    """Two findings, one shape. Nobody diffs two Telegram messages (all
    three vendors), and two floating resolution lines above the positions
    read as noise without a title (round 4) — so the day's resolutions are
    a NAMED block, and it sits AFTER the positions: what is carried
    decides, what closed is history (round 6). Above everything, the line
    Vincent's arbitration put first: what is engaged, in the only unit
    this product has. There is no capital during calibration, so euros
    would be a fiction — but a card IS one unit of risk, defined by its
    stop."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    _seed_card(p, asset="BTC", direction="long",
               entry=66000.0, stop=65000.0, target=68000.0)
    gone = _seed_card(p, asset="ETH", direction="long", entry=1900.0,
                      stop=1850.0, target=2000.0)
    _j.append_event({"event": "resolved", "card_id": gone.card_id,
                     "ts": "2026-07-22T02:00:00Z", "status": "invalidated",
                     "r": -1.0, "exit_price": 1850.0}, p)
    book = db._agent_book(p, {"BTC": 64000.0, "ETH": 2000.0}, NOW)
    body = book.splitlines()
    assert body[0] == "<b>EXPOSURE</b>"
    # A queue of orders that may never fill is not risk already taken
    # (round 10, "« risk 7R » conflate risque potentiel et risque
    # engagé"), and the arrow says what the R is going FOR.
    assert body[1] == "1 waiting · risk 1R if filled → +2.0R"
    # Every distance in the book is measured against the live price, and
    # it was nowhere on the message (round-5 review).
    assert body[2] == "BTC 64,000 · ETH 2,000"
    assert body[4] == "<b>WAITING</b> · % from spot"
    today = body.index("<b>TODAY</b>")
    assert today > 4
    assert body[today + 1].startswith("❌") and "-1.00R" in body[today + 1]


def test_every_percentage_in_the_book_names_what_it_is_measured_from(tmp_path):
    """B-14, ON THE ARTEFACT THE PANEL ACTUALLY READS. I closed it in round
    14 on the HTML page and it came straight back in round 15, because the
    reviewed dashboard is `{date}-dashboard.md` — the weekly report with
    THIS book inside it. Two kinds of percentage travel in these rows: a
    P&L measured from the FILL on what is carried, a distance measured
    from SPOT on what is waiting.

    Named ONCE per block (Vincent, 2026-08-08), never per row: 44 columns
    cannot pay eleven characters a line, and a block holds one kind of row
    by construction."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    held = _seed_card(p, asset="BTC", direction="long",
                      entry=64000.0, stop=63400.0, target=65200.0)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-22T04:00:00Z", "entry_ref": 64000.0}, p)
    _seed_card(p, asset="ETH", direction="long",
               entry=1900.0, stop=1880.0, target=1960.0)
    book = db._agent_book(p, {"BTC": 64300.0, "ETH": 1912.0}, NOW)
    lines = book.splitlines()
    # Both blocks are present, and each says where its percentages come from
    assert "<b>IN POSITION</b> · % from fill" in lines, book
    assert "<b>WAITING</b> · % from spot" in lines, book
    # …and every percentage sits under one of those two headers, so none of
    # them is left anchorless.
    ref = None
    for line in lines:
        if line.startswith("<b>IN POSITION</b>"):
            ref = "fill"
        elif line.startswith("<b>WAITING</b>"):
            ref = "spot"
        elif line.startswith("<b>"):
            ref = None
        elif "%" in line and not line.startswith(("BTC", "ETH", "<i>")):
            assert ref is not None, line


def test_agent_book_never_shows_a_position_it_cannot_price(tmp_path):
    """The 13:00 intraday run prices BTC alone: an ETH line with neither
    live price nor R is the book the panel scored 2/5."""
    db = _load_daily_brief()
    p = tmp_path / "cards.jsonl"
    _seed_card(p, asset="BTC", direction="long",
               entry=66000.0, stop=65000.0, target=68000.0)
    _seed_card(p, asset="ETH", direction="short",
               entry=1980.0, stop=2020.0, target=1880.0)
    book = db._agent_book(p, {"BTC": 64000.0}, NOW)
    assert "BTC LONG" in book and "ETH" not in book, book


def test_agent_book_lines_fit_a_phone_column(tmp_path):
    """Guardrail 4 (2026-08-06): a render change ships with a RENDER
    assertion. The book is proportional text, not a monospace block, so the
    budget is 44 columns — past that Telegram wraps and the two-line card
    becomes four."""
    import re
    db = _load_daily_brief()
    p = tmp_path / "cards.jsonl"
    # SIX FIGURES. BTC crossed 100k while this fixture stayed at five, and
    # the price scale is exactly what the budget is spent on: the worded
    # `target … · stop …` row measured 45 columns at six figures with
    # ordinary values, on a test that was green (A-30).
    held = _seed_card(p, asset="BTC", direction="long",
                      entry=104900.0, stop=104000.0, target=106924.0)
    # A FILLED card, so `_relation` actually fires: with none, it returned
    # "" and the widest row this test exists to measure — the one carrying
    # a relation marker AND the `← next` flag — was never built (found by
    # `/code-review`).
    from openinterests.cards import journal as _j
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-22T04:00:00Z", "entry_ref": 104900.0}, p)
    _seed_card(p, asset="BTC", direction="short",      # beyond the stop
               entry=103300.0, stop=103900.0, target=101000.0)
    _seed_card(p, asset="ETH", direction="short",
               entry=1882.5, stop=1918.0, target=1825.0)
    book = db._agent_book(p, {"BTC": 104783.0, "ETH": 1912.0}, NOW)
    assert "↷ after SL" in book, book
    for line in book.splitlines():
        # The italic footer is a LEGEND, not a row: it explains what a flag
        # means, wraps naturally, and is read once. The budget exists for
        # the position rows, which are scanned.
        if line.startswith("<i>"):
            continue
        # COLUMNS, not codepoints — its twin below measures the same thing
        # and they must not disagree about what "44 wide" means.
        assert _columns(re.sub(r"<[^>]+>", "", line)) <= 44, line


def test_a_forward_experiment_card_is_marked_in_the_book(tmp_path):
    """A candidate card stamped with an intraday-2.x ruleset (e.g. the
    funding_fade forward experiment) must not read like an ordinary
    product position in EXPOSURE — CLAUDE.md: cards ride the agent bot
    with an "unmissable EXPLORATORY flag". Currently latent (no arm is
    wired to publish a candidate — 2026-08-09 pivot demoted funding_fade
    to witness-only), but the marker must exist before one publishes
    again under a promoted intraday-2.2 arm."""
    import re
    db = _load_daily_brief()
    p = tmp_path / "cards.jsonl"
    _seed_card(p, asset="BTC", direction="long", entry=65000.0,
              stop=64200.0, target=67600.0, timeframe="intraday",
              ruleset="intraday-2.1", expiry="2026-07-22T12:00:00Z")
    _seed_card(p, asset="ETH", direction="short", entry=1882.5,
              stop=1918.0, target=1737.5, timeframe="swing",
              ruleset="swing-2.2")
    book = db._agent_book(p, {"BTC": 64900.0, "ETH": 1900.0}, NOW)
    assert "🧪 ▲ BTC LONG" in book, book
    # Exactly the one forward-experiment row — the swing-2.2 ETH card
    # stays unmarked, so the flag never dilutes into a blanket symbol.
    assert book.count("🧪") == 1, book
    for line in book.splitlines():
        if line.startswith("<i>"):
            continue
        assert _columns(re.sub(r"<[^>]+>", "", line)) <= 44, line


def test_the_waiting_queue_says_what_it_left_out(tmp_path):
    """Round 11, Fable: "+28.4R agrégé WAITING incohérent avec la somme
    des →R individuels (12.5R)". EXPOSURE counts every waiting card — a
    truncated risk figure is worse than none — but the queue shows five,
    so a reader who added the visible ratios got a different total and
    called the aggregate unverifiable. It was. Either the aggregate lies
    or the list names what it dropped."""
    db = _load_daily_brief()
    p = tmp_path / "cards.jsonl"
    for i in range(7):
        _seed_card(p, asset="BTC", direction="long",
                   entry=64000.0 - i * 500, stop=63000.0 - i * 500,
                   target=66000.0 - i * 500)
    book = db._agent_book(p, {"BTC": 64100.0}, NOW)
    rows = [l for l in book.splitlines() if l.startswith(("▲", "▼"))]
    assert len(rows) == 5                       # the queue still fits a phone
    # WITH ITS NUMBERS. Naming the omission was not enough — both voices
    # filed the aggregate again, one of them citing A-38 (round 12). The
    # arithmetic must CLOSE: listed + hidden = the EXPOSURE total.
    tail = [l for l in book.splitlines() if l.startswith("+2 more")]
    assert len(tail) == 1, book
    assert "risk 2R" in tail[0] and "→ +" in tail[0]
    assert _columns(tail[0]) <= 44, tail[0]   # and it fits the phone too
    # and the aggregate still counts all seven, which is why it has to say so
    assert "7 waiting" in book
    import re as _re
    shown = sum(float(m) for m in _re.findall(r"→ \+(\d+\.\d)R",
                                              "\n".join(
        l for l in book.splitlines()
        if l.startswith(" TP ") or l.startswith("+2 more"))))
    total = float(_re.search(r"7 waiting · risk 7R if filled → \+(\d+\.\d)R",
                             book).group(1))
    # Seven `:.1f` values and two rounded aggregates: the drift is real
    # arithmetic, not slack. What is asserted is that the sum RECONCILES,
    # not that it is exact to the tenth.
    assert abs(shown - total) < 0.4, (shown, total)


def test_a_distance_that_rounds_to_zero_ships_escaped_not_raw(tmp_path):
    """A-29. `<0.01%` in hand-built HTML makes Telegram 400, `send_message`
    falls back to stripping the markup, and the whole book ships with every
    header flattened. The escaped form is what goes on the wire; `_as_read`
    turns it back for the reader and the reviewers."""
    db = _load_daily_brief()
    p = tmp_path / "cards.jsonl"
    _seed_card(p, asset="BTC", direction="long",
               entry=64000.2, stop=63000.0, target=66000.0)
    book = db._agent_book(p, {"BTC": 64000.0}, NOW)
    assert "&lt;0.01%" in book, book          # the WIRE carries the entity
    assert "<0.01%" not in book, book         # never the raw comparator
    assert "<0.01%" in db._as_read(book)      # and the reader sees it plain


def _columns(text: str) -> int:
    """Display width on a phone, not codepoint count.

    Two corrections over `len`, both of which the budget was wrong about:
    an emoji-presentation glyph (`\u23f3`, `\u26a0`) occupies two cells, and an HTML
    entity is SIX characters that render as one — `&lt;0.01%` was being
    charged eight columns for the six it shows.
    """
    import html as _h
    import unicodedata
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F")
               or ch in "\u231b\u23f3\u26a0\u274c\u2705" else 1
               for ch in _h.unescape(text))


def test_review_artefacts_are_persisted_as_the_reader_sees_them(tmp_path):
    """The check-in's first review reported `&gt;` as a mobile bug — the
    reviewers were reading the WIRE format, which Telegram renders. Persist
    what is read; never change what is sent."""
    db = _load_daily_brief()
    assert db._as_read("Daily close &gt; 64,900") == "Daily close > 64,900"
    # EMPHASIS TRANSLATED, NOT STRIPPED. Flattening it made both reviewers
    # file "aucune phrase en gras" as a C-06 REGRESSION on both assets —
    # against a message with exactly one bold sentence and a test counting
    # it. Same defect as the `&gt;` one, mirrored: a reviewer handed a
    # format the reader never sees reports the format, not the product.
    assert db._as_read("<b>Trading agent</b>\n▲ BTC") == "**Trading agent**\n▲ BTC"
    assert db._as_read("<i>Record: 3W/1L</i>") == "*Record: 3W/1L*"
    # The wire format keeps its escapes: test_checkin_day_... asserts
    # "&gt;" in the SENT text, and that is the message Telegram parses.


def test_a_waiting_order_that_conflicts_with_an_open_one_is_flagged(tmp_path):
    """Triggering it means being long and short the same move: the waiting
    SHORT fills inside the open LONG's entry→stop span (panel 2026-08-07,
    Fable and Grok independently)."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    held = _seed_card(p, asset="BTC", direction="long",
                      entry=64900.0, stop=64000.0, target=66924.0)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-22T04:00:00Z", "entry_ref": 64900.0}, p)
    _seed_card(p, asset="BTC", direction="short",      # 63,300 < stop 64,000
               entry=64300.0, stop=64700.0, target=63000.0)
    book = db._agent_book(p, {"BTC": 64500.0}, NOW)
    short_line = next(l for l in book.splitlines() if "SHORT" in l)
    assert "⚠ vs LONG" in short_line, book
    long_line = next(l for l in book.splitlines() if "LONG" in l)
    assert "conflict" not in long_line          # the flag rides the NEW order


def test_a_waiting_order_at_an_open_target_reads_as_an_add_on(tmp_path):
    """"Le WAITING ETH LONG 1,955 correspond exactement au Target du LONG
    actif" — the same trade continued, not a second one."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    held = _seed_card(p, asset="ETH", direction="long",
                      entry=1905.0, stop=1865.0, target=1955.0)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-22T04:00:00Z", "entry_ref": 1905.0}, p)
    _seed_card(p, asset="ETH", direction="long",
               entry=1955.0, stop=1882.5, target=2050.0)
    book = db._agent_book(p, {"ETH": 1912.0}, NOW)
    assert "↳ add-on" in book, book


def test_an_unrelated_order_carries_no_relation_marker(tmp_path):
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    held = _seed_card(p, asset="BTC", direction="long",
                      entry=64900.0, stop=64000.0, target=66924.0)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-22T04:00:00Z", "entry_ref": 64900.0}, p)
    _seed_card(p, asset="ETH", direction="short",      # other asset entirely
               entry=1882.5, stop=1918.0, target=1825.0)
    book = db._agent_book(p, {"BTC": 64500.0, "ETH": 1900.0}, NOW)
    assert "conflict" not in book and "add-on" not in book, book


def test_a_resend_never_overwrites_the_days_reviewed_artefact(tmp_path):
    """I fired several $0 re-runs while shipping; each restamped the
    check-in, and the panel scored it DOWN three times for "sent at 12:29
    instead of 06:30, event risk announced one minute before the print".
    The product went out at 06:30 — the reviewers were reading my test
    runs. A resend is a delivery, not a new edition."""
    db = _load_daily_brief()
    p = tmp_path / "2026-08-07-BTC-checkin.md"
    db._persist_first(p, "the 06:30 edition")
    db._persist_first(p, "a 12:29 re-run")
    assert p.read_text(encoding="utf-8") == "the 06:30 edition"
def test_the_checkin_keeps_the_assets_own_price_grid():
    """"Incohérence 1,882 vs 1,882.5", filed three rounds running: the
    check-in rounded ETH's half-point grid away, so the same level read
    differently in two messages. A reader comparing them is right to
    distrust both."""
    import json as _j
    import re as _re
    from pathlib import Path as _P
    db = _load_daily_brief()
    briefs = _P(__file__).resolve().parent.parent / "fixtures"
    state = _j.loads((briefs / "2026-07-16-1228Z-state.json").read_text(
        encoding="utf-8"))
    state["structure"]["spot_usd"] = 1903.55
    state["series"] = {"candles_4h": [
        {"t": 1784592000 + i * 14400, "o": 1903, "h": 1903, "l": 1903,
         "c": 1903, "v": 1.0} for i in range(6)]}
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        out = _P(d)
        read = _j.loads((briefs / "2026-07-16-1228Z-read.json").read_text(
            encoding="utf-8"))
        read["meta"]["cadence"] = "swing-2x-week"
        read["levels"][0]["trigger"]["value"] = 1955
        read["levels"][1]["trigger"]["value"] = 1882.5
        (out / "2026-07-20-ETH.read.json").write_text(_j.dumps(read),
                                                      encoding="utf-8")
        txt = db._swing_checkin(out, "2026-07-22", state, 1784701800,
                                asset="ETH")
    assert "1,882.5" in txt
    assert not _re.search(r"1,882(?![.\d])", txt), txt


def test_the_checkin_is_an_alert_not_a_small_brief(tmp_path):
    """Vincent's arbitration (2026-08-07) on a divergence the reviewers
    repeated four rounds running — one scored the full version 4,5/5 and
    asked for MORE, the other 2/5 and asked for a single sentence. The
    ruling: the minimal shape. Posture, distance to the NEAREST trigger,
    next brief. What each side of the range means is the brief's job."""
    db = _load_daily_brief()
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "2026-07-20-BTC.read.json").write_text(
        json.dumps(_swing_read_dict()), encoding="utf-8")
    state = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    state["series"] = {"candles_4h": _candles_4h_full_day(1784592000, 64500)}
    state["structure"]["spot_usd"] = 64500.0
    state["macro"] = {"events": "Jul 22 12:30 UTC average hourly earnings"}
    st = tmp_path / "state.json"
    st.write_text(json.dumps(state), encoding="utf-8")
    sends = []
    kwargs = _run_kwargs(tmp_path, _FakeClient([]), sends, [])
    kwargs["env"] = _env(OI_STATE_PATH=str(st))
    kwargs["outcomes_path"] = tmp_path / "o.jsonl"
    assert db.run(**kwargs) == 0
    txt = sends[0][2]
    body = [l for l in txt.split("\n") if l.strip()]
    assert body == [
        "<b>Swing Check · BTC · Jul 22 06:30 UTC</b>",
        # THE LEVEL EARNS ITS SECOND PRINT (Vincent, 2026-08-08): the
        # sentence carries what the range does not — which level is
        # nearest, how far, and what a close through it DOES. Naming it
        # again is information, not repetition.
        "<b>Flat between 63,700 and 65,450.</b> Nearest 63,700 (1.2% below "
        "spot) — tonight's 00:00 UTC close below it triggers the short.",
        # K-25 IS CLOSED IN THE BODY: the line above names the level, the
        # direction and the close. Repeating them here printed the same
        # two facts twice — "deux phrases pour une seule information"
        # (round 17), the fix overshooting into the defect next door. The
        # tail is a pointer and nothing else.
        "The plan is in the Jul 20 brief · "
        "Next full brief: Thursday Jul 23.",
    ], body
    # everything the ruling removed, named so a regression is loud
    for gone in ("Status:", "Triggers", "Daily close", "Spot ",
                 "main event risk", "Bias"):
        assert gone not in txt, gone


def test_the_event_line_returns_only_when_it_lands_before_the_close(tmp_path):
    """K-10 REVERSED (Vincent, 2026-08-08 — his 2026-08-07 subtraction had
    removed the event line entirely). ONE mention, only when the event
    lands BEFORE the close this message points at: that timing is its
    consequence. Deterministic — `macro.next_event` is the renderer's own
    pick, the machine that cannot name tomorrow's payrolls over today's
    claims."""
    db = _load_daily_brief()
    base = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    # NOW is Jul 22 06:30 UTC; tonight's close is Jul 23 00:00 UTC.
    for ts, present in ((1784723400, True),    # Jul 22 12:30 — before it
                        (1784856600, False)):  # Jul 24 01:30 — past it
        root = tmp_path / f"case{present}"
        (root / "briefs").mkdir(parents=True)
        (root / "briefs" / "2026-07-20-BTC.read.json").write_text(
            json.dumps(_swing_read_dict()), encoding="utf-8")
        state = json.loads(json.dumps(base))
        state["series"] = {"candles_4h": _candles_4h_full_day(1784592000, 64500)}
        state["structure"]["spot_usd"] = 64500.0
        state["macro"] = {"events": "x", "next_event": "Jul 22 12:30 UTC "
                          "unemployment claims", "next_event_ts": ts}
        st = root / "state.json"
        st.write_text(json.dumps(state), encoding="utf-8")
        sends = []
        kwargs = _run_kwargs(root, _FakeClient([]), sends, [])
        kwargs["env"] = _env(OI_STATE_PATH=str(st))
        assert db.run(**kwargs) == 0
        body = sends[0][2]
        if present:
            assert "Before the close: Jul 22 12:30 UTC unemployment "                    "claims." in body, body
        else:
            assert "Before the close" not in body, body


def test_every_checkin_branch_names_the_close_and_the_distance(tmp_path):
    """K-19 and K-20 came back as regressions on three voices, K-20 on
    BOTH assets — because the round-10 fix touched ONE branch and this
    function has three. A partial sweep is the defect class the register
    named the day before (A-37), recurring inside twenty-four hours.

    Every branch: the distance to the nearest level, measured from spot,
    and the close named. None of them says the day is empty — every daily
    close decides, and a level being far is a reason to stay flat, not a
    reason to claim there is nothing.
    """
    db = _load_daily_brief()
    import re as _re
    base = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    seen = []
    for i, spot in enumerate((64500.0,   # quiet: nearest trigger far
                              64150.0,   # near: inside half a daily range
                              65830.0)):  # breached: spot beyond the trigger
        # Its OWN tree per case: a run writes today's brief, and the next
        # iteration would then take a different path entirely.
        root = tmp_path / f"case{i}"
        (root / "briefs").mkdir(parents=True)
        (root / "briefs" / "2026-07-20-BTC.read.json").write_text(
            json.dumps(_swing_read_dict()), encoding="utf-8")
        state = json.loads(json.dumps(base))
        state["series"] = {"candles_4h": _candles_4h_full_day(1784592000, 64500)}
        state["structure"]["spot_usd"] = spot
        st = root / "state.json"
        st.write_text(json.dumps(state), encoding="utf-8")
        sends = []
        kwargs = _run_kwargs(root, _FakeClient([]), sends, [])
        kwargs["env"] = _env(OI_STATE_PATH=str(st))
        assert db.run(**kwargs) == 0
        body = [l for l in sends[0][2].split("\n") if l.strip()][1]
        seen.append(body)
        assert "Nothing" not in body, body
        assert "00:00 UTC close" in body, body
        # a distance, and the direction it runs in — the breach branch
        # words it the other way round ("already above X by 0.6%"), which
        # is the same two facts
        assert _re.search(r"\d+\.\d+%", body), body
        assert _re.search(r"\b(above|below)\b", body), body
        # AND WHAT THE CLOSE DOES (Vincent's arbitration, 2026-08-08):
        # naming what a close TRIGGERS is mechanical, it reads off the
        # standing plan, where C-07 forbids a market reading. Every
        # branch says it — this function has three, and a partial sweep
        # of it is the defect class that has recurred here four times.
        # a close, named, with the side it breaks on — the quiet branch
        # words it "tonight's 00:00 UTC close below it", the other two
        # "a close below/above it"
        assert _re.search(r"close (below|above) it|a close (below|above)",
                          body), body
        assert _re.search(r"triggers the (long|short)", body), body
    assert len(set(seen)) == 3, seen     # three branches, three sentences


def test_no_bold_span_carries_more_than_one_sentence(tmp_path):
    """C-06, filed as a regression the morning the quiet branch gained a
    second sentence. "Everything in one weight — nothing stands out" is
    about SENTENCES: a <b> covering two of them dilutes exactly as much as
    bolding the whole message, and the guard that counted bold SPANS could
    not see it. Every branch, because this function has three."""
    db = _load_daily_brief()
    import re as _re
    briefs = tmp_path / "briefs"
    briefs.mkdir(parents=True)
    (briefs / "2026-07-20-BTC.read.json").write_text(
        json.dumps(_swing_read_dict()), encoding="utf-8")
    base = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
    seen = []
    for spot in (64500.0,    # quiet: nearest trigger out of a day's reach
                 64150.0,    # near: inside half a daily range
                 65830.0):   # breached
        state = json.loads(json.dumps(base))
        # a day that ranges 1,000 points, so half a day's move is 500
        state["series"] = {"candles_4h": [
            {"t": 1784592000 + i * 14400, "o": 64250, "c": 64250,
             "h": 64750, "l": 63750, "v": 1.0} for i in range(6)]}
        state["structure"]["spot_usd"] = spot
        note = db._swing_checkin(briefs, "2026-07-22", state, 1784700000)
        assert note, spot
        seen.append(note)
        for b in _re.findall(r"<b>(.*?)</b>", note):
            # a sentence ends on a period followed by a space or the end;
            # "0.7%" and "00:00" carry neither
            assert len(_re.findall(r"\.(?:\s|$)", b)) <= 1, b
    assert len(set(seen)) == 3, seen


def test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named(tmp_path):
    """A-17/A-18. The countdown showed on some orders only and read as an
    inconsistency rather than as information; the queue was sorted by
    proximity since #126 but the reader still had to compare percentages
    to find the next thing to happen. And the row has to survive the worst
    case: a flagged ratio, an hours countdown and a conflict marker at
    once — the combination the previous width fixture never produced."""
    import re
    db = _load_daily_brief()
    p = tmp_path / "cards.jsonl"
    from openinterests.cards import journal as _j
    held = _seed_card(p, asset="BTC", direction="long",
                      entry=64900.0, stop=64000.0, target=66924.0)
    _j.append_event({"event": "filled", "card_id": held.card_id,
                     "ts": "2026-07-21T12:00:00Z", "entry_ref": 64900.0}, p)
    _seed_card(p, asset="BTC", direction="short",       # conflicts, nearest
               entry=64400.0, stop=64800.0, target=53000.0)   # ratio 28
    _seed_card(p, asset="ETH", direction="long", entry=1955.0,
               stop=1900.0, target=2065.0)
    book = db._agent_book(p, {"BTC": 64369.0, "ETH": 1903.0}, NOW)
    rows = [l for l in book.splitlines() if l.startswith(("▲", "▼"))]
    details = [l for l in book.splitlines() if l.startswith(" TP ")]
    assert len(rows) == 3 and len(details) == 3
    assert sum("← next" in r for r in rows) == 1
    assert "⚠ vs LONG" in [r for r in rows if "← next" in r][0]
    for d in details:                       # a countdown on every one
        # LABELLED. "21h" beside a position reads as its age as easily as
        # its expiry (round 10) — and the label has to fit the column, so
        # it is the glyph, not the word.
        assert re.search(r"⏳\d+[hd]$", d), d
        # And the ratio says what it is: the gain the card is going for,
        # not the risk it carries ("« 1.2R » ambigu", round 10).
        assert re.search(r"· → \+\d+\.\d+R ", d), d
    # A distance that rounds to `+0.0%` hides the very thing the row
    # exists for (round 10). The nearest order here is 0.05% from spot.
    nearest = [r for r in rows if "← next" in r][0]
    assert "+0.05%" in nearest, nearest
    for line in book.splitlines():
        if line.startswith("<i>"):          # the legend wraps; rows do not
            continue
        # COLUMNS, not codepoints. `⏳` is emoji-presentation and occupies
        # two cells on a phone; counting it as one gave the budget a
        # headroom it does not have.
        assert _columns(re.sub(r"<[^>]+>", "", line)) <= 44, line



def test_a_flat_position_shows_zero_without_a_sign(tmp_path):
    """`-0.0R` is a rounding artefact — and `+0.0R` on a position that is
    DOWN, which is what clamping to zero first produced, is worse than the
    artefact it replaced."""
    db = _load_daily_brief()
    from openinterests.cards import journal as _j
    p = tmp_path / "cards.jsonl"
    c = _seed_card(p, asset="BTC", direction="long",
                   entry=64000.0, stop=63000.0, target=66000.0)
    _j.append_event({"event": "filled", "card_id": c.card_id,
                     "ts": "2026-07-21T12:00:00Z", "entry_ref": 64000.0}, p)
    book = db._agent_book(p, {"BTC": 63990.0}, NOW)   # down 0.016%
    assert "(0.0% · 0.0R)" in book, book
    assert "+0.0" not in book and "-0.0" not in book


def test_shadow_mutes_the_plan_chart_at_the_real_call_site(tmp_path):
    """LE SITE D'APPEL RÉEL, pas l'enveloppe isolée.

    CONSTAT [Q1/Q6] DU GATE QA sur la première version du correctif : les
    tests n'exerçaient que `shadow.wrap_send_photo` appelé directement.
    Rien ne prouvait que la réaffectation de `send_photo` dans `run()`
    atteint vraiment `_send_plan_chart`, qui reçoit la fonction en
    ARGUMENT depuis `_run_asset`. Le gate avait raison, et sa remarque
    nomme la géométrie du bug d'origine : une preuve à un niveau
    présentée comme preuve à un autre.

    Le défaut gardé ici : `wrap_send` ne couvrait que `telegram_send`, si
    bien que chaque check-in (5 jours sur 7) envoyait encore le PNG du
    plan — légende entrée/cible/invalidation comprise — sur le bot
    LECTEUR pendant que le shadow se croyait muet. Huit jours en
    production, décision du 2026-08-15 contredite en silence.

    Ce test n'assère PAS via le vrai pipeline de chart : sans navigateur
    headless `screenshot_html` rend False et `_send_plan_chart` sort
    AVANT d'appeler `send_photo` — le test passerait par absence, la
    classe V-57. Il capture donc la fonction que `_run_asset` reçoit
    réellement et l'exerce avec les identifiants du bot lecteur.
    """
    db = _load_daily_brief()
    seen = {}

    def _capture(asset, **kw):
        seen["send_photo"] = kw.get("send_photo")
        seen["token"] = kw.get("token")

    db._run_asset = _capture
    photos = []
    kwargs = _run_kwargs(tmp_path, _FakeClient([]), [], [])
    kwargs["env"] = _env(OI_SHADOW="1")
    kwargs["send_photo"] = lambda t, c, p, **kw: photos.append((t, p))
    db.run(**kwargs)

    passed = seen.get("send_photo")
    assert passed is not None, "_run_asset n'a jamais reçu de send_photo"
    # Le jeton du bot LECTEUR, celui que `_run_asset` utilise pour le
    # chart du check-in — il doit être avalé.
    assert passed(seen["token"], "42", tmp_path / "plan.png",
                  caption="Entry 64000 · Stop 63000") is None
    assert photos == [], "le chart du plan est parti sur le bot lecteur"
