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
