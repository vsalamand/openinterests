from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from openinterests.__main__ import main
from openinterests.judge import JudgeVerdict
from openinterests.read_model import ReadModel

FIX = Path(__file__).resolve().parent / "fixtures"
STATE_PATH = str(FIX / "2026-07-16-1228Z-state.json")
GOLDEN = json.loads((FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8"))


def _usage(**over):
    base = dict(input_tokens=100, output_tokens=50,
                cache_creation_input_tokens=0, cache_read_input_tokens=0)
    base.update(over)
    return SimpleNamespace(**base)


class _SeqMessages:
    """Fake `client.messages` — returns each item of `seq` in order, one per call."""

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


def _golden_model() -> ReadModel:
    return ReadModel(**GOLDEN)


def test_generate_writes_brief_with_fake_client_no_judge(tmp_path):
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge"],
        client=client,
    )
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert text.strip()
    assert text.startswith("# Edge Brief ·")
    assert client.messages.calls[0]["model"] == "claude-opus-4-8"  # default


def test_generate_model_sonnet_maps_to_model_id(tmp_path):
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge", "--model", "sonnet"],
        client=client,
    )
    assert rc == 0
    assert client.messages.calls[0]["model"] == "claude-sonnet-5"


def test_generate_effort_threaded_into_output_config(tmp_path):
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge", "--effort", "low"],
        client=client,
    )
    assert rc == 0
    assert client.messages.calls[0]["output_config"] == {"effort": "low"}


def test_generate_no_effort_flag_omits_output_config(tmp_path):
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge"],
        client=client,
    )
    assert rc == 0
    assert "output_config" not in client.messages.calls[0]


def test_generate_judge_stays_on_opus_even_with_sonnet_model(tmp_path, capsys):
    verdict = JudgeVerdict(accuracy=5, recipe=5, voice=5, notes="solid")
    client = _FakeClient([_golden_model(), verdict])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--model", "sonnet"],
        client=client,
    )
    assert rc == 0
    assert client.messages.calls[0]["model"] == "claude-sonnet-5"   # generation call
    assert client.messages.calls[1]["model"] == "claude-opus-4-8"   # judge call, unaffected by --model
    out_text = capsys.readouterr().out
    assert "accuracy=5" in out_text
    assert "recipe=5" in out_text
    assert "voice=5" in out_text
    assert "PASS" in out_text
    assert f"WROTE {out}" in out_text


def test_generate_failure_prints_violations_and_exits_1(tmp_path, capsys):
    bad = json.loads(json.dumps(GOLDEN))
    bad["verdict"]["atoms"][0]["display"] = "63,000"  # real value, wrong pointer -> gate rejects
    client = _FakeClient([ReadModel(**bad)] * 3)  # exhausts all repair attempts
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge"],
        client=client,
    )
    assert rc == 1
    assert not out.exists()
    assert capsys.readouterr().out.strip()


def test_generate_missing_api_key_exits_nonzero(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge"],
    )
    assert rc != 0
    assert not out.exists()
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().out
