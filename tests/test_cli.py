from __future__ import annotations
from pathlib import Path

from openinterests.__main__ import main

FIX = Path(__file__).resolve().parent / "fixtures"


def test_render_no_rate_writes_brief_and_passes(tmp_path):
    out = tmp_path / "brief.md"
    rc = main(
        ["render", str(FIX / "2026-07-16-1228Z-read.json"),
         "--state", str(FIX / "2026-07-16-1228Z-state.json"),
         "--out", str(out), "--no-rate"],
    )
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# Edge Brief ·")
    assert "Lexicon v0.5" in text


def test_lint_failure_deletes_out_file(tmp_path, capsys):
    # a read that passes validate_read (no bad pointers/numbers) but whose prose
    # trips the vendored lint's BAN-word check ("whales" is influencer-register BAN)
    bad = tmp_path / "lint-fails.json"
    good = (FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8")
    bad.write_text(
        good.replace("leverage pressure eased", "leverage pressure eased as whales exited"),
        encoding="utf-8",
    )
    out = tmp_path / "brief.md"
    rc = main(
        ["render", str(bad), "--state", str(FIX / "2026-07-16-1228Z-state.json"),
         "--out", str(out), "--no-rate"],
    )
    assert rc == 1
    assert not out.exists()
    assert "LINT FAILED" in capsys.readouterr().out


def test_invalid_read_returns_1(tmp_path):
    # a read whose atom points nowhere → validator blocks before render
    bad = tmp_path / "bad.json"
    good = (FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8")
    bad.write_text(good.replace("structure.vp_week.poc", "structure.NOPE"), encoding="utf-8")
    out = tmp_path / "brief.md"
    rc = main(
        ["render", str(bad), "--state", str(FIX / "2026-07-16-1228Z-state.json"),
         "--out", str(out), "--no-rate"],
    )
    assert rc == 1
    assert not out.exists()
