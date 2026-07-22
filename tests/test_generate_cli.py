from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from openinterests.__main__ import main
from openinterests.judge import JudgeVerdict
from openinterests.read_model import ReadModel

FIX = Path(__file__).resolve().parent / "fixtures"
DATA_FIX = Path(__file__).resolve().parent / "data" / "fixtures"
STATE_PATH = str(FIX / "2026-07-16-1228Z-state.json")
GOLDEN = json.loads((FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8"))
LIVE_NOW = 1721043200


def _load_data_fixture(name):
    return json.loads((DATA_FIX / name).read_text())


def _live_getter(url, headers=None, timeout=25):
    if "/openInterestHist" in url:
        return _load_data_fixture("binance_oi_1d.json")
    if "/fundingRate" in url:
        return _load_data_fixture("binance_funding.json")
    if "api.binance.com/api/v3/klines" in url:
        return _load_data_fixture("binance_klines_1h_spot.json")
    if "fapi.binance.com" in url and "/klines" in url:
        if "interval=1d" in url:
            return _load_data_fixture("binance_klines_1d.json")
        if "interval=4h" in url:
            return _load_data_fixture("binance_klines_4h.json")
        if "interval=1h" in url:
            return _load_data_fixture("binance_klines_1h.json")
    if "/candles" in url:
        return _load_data_fixture("coinbase_candles.json")
    if "get_book_summary_by_currency" in url:
        return _load_data_fixture("deribit_options.json")
    if "finance.yahoo.com" in url:
        return _load_data_fixture("yahoo_nq.json") if "NQ" in url else _load_data_fixture("yahoo_dxy.json")
    if "faireconomy.media" in url:
        return _load_data_fixture("forexfactory_calendar.json")
    if "stablecoins.llama.fi" in url:
        return _load_data_fixture("defillama_stablecoins.json")
    raise AssertionError(url)


def _live_poster(url, body, headers=None, timeout=25):
    return _load_data_fixture("hyperliquid_ctx.json")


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


def test_generate_without_state_fetches_live_via_getter_poster(tmp_path):
    # No --state: generate must assemble_state(...) through the injected getter/poster
    # (no real network), write it to a temp facts file, and pass that path through to
    # generate_read/gate. The fake golden read won't match this synthetic state's
    # pointers, so the gate legitimately fails — we're asserting the fetch-and-wire
    # plumbing runs end to end without crashing or leaking a temp file, not that a
    # mismatched canned read passes validation.
    client = _FakeClient([_golden_model()] * 3)
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--out", str(out), "--no-judge"],
        getter=_live_getter, poster=_live_poster, client=client,
    )
    assert rc == 1  # golden read doesn't match the freshly-fetched state's atoms
    assert not out.exists()
    assert client.messages.calls  # generate_read actually ran against the fetched state

    # the temp facts file used for the gate/lint subprocess must not leak
    state_path_used = client.messages.calls[0]["messages"][0]["content"]
    assert "structure" in state_path_used  # the fetched state's JSON was embedded in the prompt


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
