import json
from pathlib import Path

from openinterests.read import load_read
from openinterests.judge import JudgeVerdict, verdict_passed, judge_read, _JUDGE_SYSTEM

FIX = Path(__file__).resolve().parent / "fixtures"
GOLDEN = load_read(FIX / "2026-07-16-1228Z-read.json")
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))


class _Resp:
    def __init__(self, v): self.parsed_output = v


class _Messages:
    def __init__(self, v): self.v = v
    def parse(self, **kw): return _Resp(self.v)


class _Client:
    def __init__(self, v): self.messages = _Messages(v)


def test_verdict_passed_threshold():
    assert verdict_passed(JudgeVerdict(accuracy=4, recipe=5, voice=4, notes="ok")) is True
    assert verdict_passed(JudgeVerdict(accuracy=4, recipe=3, voice=5, notes="thin")) is False


def test_voice_rubric_carries_simple_sentence_criteria():
    low = _JUDGE_SYSTEM.lower()
    assert "one idea per sentence" in low
    assert "scannable" in low
    assert "run-on" in low
    assert "number-stuffing" in low


def test_judge_read_returns_parsed_verdict():
    v = JudgeVerdict(accuracy=5, recipe=4, voice=4, notes="clean")
    client = _Client(v)
    out = judge_read(GOLDEN, STATE, GOLDEN, client=client)
    assert isinstance(out, JudgeVerdict)
    assert out.accuracy == 5 and out.recipe == 4 and out.voice == 4


def test_the_prose_rules_the_panel_keeps_raising_are_in_the_instructions():
    """B-04, B-06, B-10, B-11 have no mechanical test — a lint that judges
    prose fired on correct briefs. They live where they CAN be enforced:
    the generation rules and the judge's own bar. This test pins them so a
    prompt rewrite cannot quietly drop them (they were raised 1–4 times
    each before anyone wrote them down)."""
    from openinterests import judge as j
    from openinterests import prompt as pr
    system = j.SYSTEM if hasattr(j, "SYSTEM") else j.__dict__.get("JUDGE_SYSTEM")
    blob = "\n".join(v for v in vars(j).values() if isinstance(v, str))
    assert "ONE-READING TEST" in blob                      # B-06
    prompts = "\n".join(v for v in vars(pr).values() if isinstance(v, str))
    assert "must NAME the metric and the window" in prompts   # B-11
    assert "LOSSES ARE EVIDENCE" in prompts                   # B-04
    assert "READING A LEVEL YOU NAME AS BROKEN" in prompts    # B-10
    assert system is None or isinstance(system, str)
