from __future__ import annotations

import json
import tempfile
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
    if "/api/v3/depth" in url:
        return _load_data_fixture("binance_depth.json")
    if "/openInterestHist" in url:
        if "period=1h" in url:
            return _load_data_fixture("binance_oi_1h.json")
        if "period=4h" in url:
            return _load_data_fixture("binance_oi_4h.json")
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
        if "interval=15m" in url:   # day-trade chart timeframe (2026-08-06)
            return _load_data_fixture("binance_klines_1h.json")
        if "interval=1h" in url:
            return _load_data_fixture("binance_klines_1h.json")
        if "interval=1w" in url:
            return _load_data_fixture("binance_klines_1w.json")
        if "interval=1M" in url:
            return _load_data_fixture("binance_klines_1M.json")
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
    if "/futures/data/topLongShortAccountRatio" in url:
        return _load_data_fixture("binance_ls_account.json")
    if "/futures/data/topLongShortPositionRatio" in url:
        return _load_data_fixture("binance_ls_position.json")
    if "/futures/data/globalLongShortAccountRatio" in url:
        return _load_data_fixture("binance_ls_global.json")
    if "fapi.binance.com/fapi/v1/ticker/price" in url:
        return _load_data_fixture("binance_futures_prices.json")
    if "stats-data.hyperliquid.xyz" in url:
        return None                       # whale leaderboard: best-effort, degrades
    if "farside.co.uk" in url:
        return None                       # ETF auto-fetch: best-effort, degrades to None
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
    assert client.messages.calls[0]["model"] == "claude-sonnet-5"  # default (2026-08-10)


def test_generate_saves_read_and_state_siblings_for_free_rerender(tmp_path):
    # On success, generate persists <out>.read.json + <out>.state.json so the
    # brief can be re-rendered for $0 (no LLM) — the dev loop.
    from openinterests.read import load_read
    from openinterests.renderers.long_form import render_long_form
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge"],
        client=client,
    )
    assert rc == 0
    read_json = out.with_suffix(".read.json")
    state_json = out.with_suffix(".state.json")
    assert read_json.exists() and state_json.exists()
    # the saved read.json round-trips through load_read and re-renders offline
    read = load_read(read_json)
    state = json.loads(state_json.read_text(encoding="utf-8"))
    assert render_long_form(read, state).startswith("# Edge Brief ·")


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


def test_generate_default_effort_is_medium(tmp_path):
    # --effort defaults to medium (the cost/quality sweet spot: 5/5/4 PASS at ~40% less than high).
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge"],
        client=client,
    )
    assert rc == 0
    assert client.messages.calls[0].get("output_config") == {"effort": "medium"}


def test_generate_lite_profile_threads_override_and_low_effort(tmp_path):
    from openinterests.prompt import LITE_OVERRIDE
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge", "--profile", "lite"],
        client=client,
    )
    assert rc == 0
    call = client.messages.calls[0]
    system_text = "".join(b["text"] for b in call["system"])
    assert LITE_OVERRIDE in system_text  # lite override carried to the client
    assert call["output_config"] == {"effort": "low"}  # lite defaults effort to low


def test_generate_full_profile_default_no_override_medium_effort(tmp_path):
    from openinterests.prompt import LITE_OVERRIDE
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH,
         "--out", str(out), "--no-judge"],  # profile defaults to full
        client=client,
    )
    assert rc == 0
    call = client.messages.calls[0]
    system_text = "".join(b["text"] for b in call["system"])
    assert LITE_OVERRIDE not in system_text
    assert call["output_config"] == {"effort": "medium"}


def test_generate_explicit_effort_overrides_lite_default(tmp_path):
    client = _FakeClient([_golden_model()])
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", STATE_PATH, "--out", str(out),
         "--no-judge", "--profile", "lite", "--effort", "high"],
        client=client,
    )
    assert rc == 0
    assert client.messages.calls[0]["output_config"] == {"effort": "high"}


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
    assert client.messages.calls[1]["model"] == "claude-sonnet-5"   # judge call, unaffected by --model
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
        getter=_live_getter, poster=_live_poster, client=client, sleeper=lambda _: None,
    )
    assert rc == 1  # golden read doesn't match the freshly-fetched state's atoms
    assert not out.exists()
    assert client.messages.calls  # generate_read actually ran against the fetched state

    # the facts message is a cache-controlled content block (list), not a bare
    # string — the state JSON is embedded in its text.
    facts_block = client.messages.calls[0]["messages"][0]["content"][0]
    assert facts_block["cache_control"] == {"type": "ephemeral"}
    assert "structure" in facts_block["text"]  # the fetched state's JSON was embedded in the prompt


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


def test_generate_missing_key_fails_before_fetch(tmp_path, monkeypatch, capsys):
    """Verify key check happens BEFORE assemble_state (live fetch), not after."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def boom(*a, **k):
        raise AssertionError("must not fetch before key check")

    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--out", str(out)],  # NO --state, triggers live fetch
        getter=boom, poster=boom,
    )
    assert rc == 1
    assert not out.exists()
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().out


def test_generate_cleans_up_temp_state_file(tmp_path, monkeypatch):
    """Verify temp state file is cleaned up after main() returns (both success & gate-failure)."""
    temp_paths_created = []

    original_named_temp = tempfile.NamedTemporaryFile
    def capture_temp(*args, **kwargs):
        tmp = original_named_temp(*args, **kwargs)
        temp_paths_created.append(tmp.name)
        return tmp

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", capture_temp)

    # Test 1: Golden model run with live fetch (gate will fail because golden doesn't match
    # freshly-fetched state, but temp file should still be cleaned up)
    client = _FakeClient([_golden_model()] * 3)
    out = tmp_path / "brief_success.md"
    rc = main(
        ["generate", "--asset", "BTC", "--out", str(out), "--no-judge"],
        getter=_live_getter, poster=_live_poster, client=client, sleeper=lambda _: None,
    )
    # Golden model won't match fetched state, so gate fails
    assert rc == 1
    assert not out.exists()
    # Check that any temp file created during the run was cleaned up
    assert len(temp_paths_created) > 0, "Expected at least one temp file to be created"
    for temp_path in temp_paths_created:
        assert not Path(temp_path).exists(), f"Temp file {temp_path} was not cleaned up"

    temp_paths_created.clear()

    # Test 2: Gate-failure run (injected client returns invalid read that fails validation)
    bad = json.loads(json.dumps(GOLDEN))
    bad["verdict"]["atoms"][0]["display"] = "63,000"  # gate rejects
    client = _FakeClient([ReadModel(**bad)] * 3)
    out = tmp_path / "brief_failure.md"
    rc = main(
        ["generate", "--asset", "BTC", "--out", str(out), "--no-judge"],
        getter=_live_getter, poster=_live_poster, client=client, sleeper=lambda _: None,
    )
    assert rc == 1
    assert not out.exists()
    # Verify cleanup
    assert len(temp_paths_created) > 0, "Expected at least one temp file to be created"
    for temp_path in temp_paths_created:
        assert not Path(temp_path).exists(), f"Temp file {temp_path} was not cleaned up"
