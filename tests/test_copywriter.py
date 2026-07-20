import json
from pathlib import Path

from openinterests.read_model import ReadModel
from openinterests.copywriter import generate_read, CopywriterResult

FIX = Path(__file__).resolve().parent / "fixtures"
STATE_PATH = str(FIX / "2026-07-16-1228Z-state.json")
STATE = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
GOLDEN = json.loads((FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8"))


def _valid_model() -> ReadModel:
    return ReadModel(**GOLDEN)


def _invalid_model() -> ReadModel:
    bad = json.loads(json.dumps(GOLDEN))
    # real value, wrong pointer -> validate_provenance rejects
    bad["verdict"]["atoms"][0]["display"] = "63,000"  # number not in state at that pointer
    return ReadModel(**bad)


class _Resp:
    def __init__(self, model): self.parsed_output = model


class _Messages:
    def __init__(self, seq): self.seq = list(seq); self.calls = 0
    def parse(self, **kw):
        m = self.seq[self.calls]; self.calls += 1; return _Resp(m)


class _Client:
    def __init__(self, seq): self.messages = _Messages(seq)


def test_repairs_then_succeeds():
    client = _Client([_invalid_model(), _valid_model()])
    result = generate_read(STATE, STATE_PATH, client=client,
                           system_blocks=[{"type": "text", "text": "sys"}],
                           user_text="go", max_attempts=3)
    assert isinstance(result, CopywriterResult)
    assert result.ok is True
    assert result.attempts == 2
    assert result.violations == []
    assert client.messages.calls == 2


def test_exhaustion_returns_human_fallback():
    client = _Client([_invalid_model(), _invalid_model(), _invalid_model()])
    result = generate_read(STATE, STATE_PATH, client=client,
                           system_blocks=[{"type": "text", "text": "sys"}],
                           user_text="go", max_attempts=3)
    assert result.ok is False
    assert result.attempts == 3
    assert result.violations  # non-empty
    assert result.read is not None  # best attempt returned for the human
