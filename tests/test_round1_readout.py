"""Round-1 closure readout: descriptive, honest about N, deterministic."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

from round1_readout import render_readout  # noqa: E402


def _emit(cid, *, asset="BTC", timeframe="swing", direction="long",
          ctx=None):
    return {"event": "emitted", "ts": "2026-07-30T06:30:00+00:00",
            "card_id": cid, "hash": "h" + cid,
            "card": {"card_id": cid, "created_at": "2026-07-30T06:30:00+00:00",
                     "asset": asset, "timeframe": timeframe,
                     "direction": direction, "confidence": "mod",
                     "source": {"lexicon_version": "0.6", "model_id": "m"},
                     "context": ctx}}


def _fill(cid, ts):
    return {"event": "filled", "ts": ts, "card_id": cid, "entry_ref": 100.0}


def _resolve(cid, ts, r, status="target_hit"):
    return {"event": "resolved", "ts": ts, "card_id": cid, "status": status,
            "exit_price": 100.0 + r, "r": r, "entry_ref": 100.0,
            "mfe_r": max(r, 0.2), "mae_r": min(r, -0.1)}


def _write(path, events):
    path.write_text("\n".join(json.dumps(e) for e in events) + "\n")


def _journal(tmp_path):
    ev = []
    # Two overlapping fills (same open window) + one distinct + one no_fill
    # + one still open. Contexts cover the gamma cells and H-S sides.
    ctx_bo_long_gamma = {"setup_type": "breakout", "gex_musd_1pct": 50.0,
                         "regime": "ranging", "taker_4h": 0.8,
                         "cvd_24h_btc": -100.0, "funding_pctile_90d": 95.0,
                         "declared_grade": "A", "effective_grade": "C",
                         "rr_at_emit": 2.4}
    ctx_reclaim = {"setup_type": "reclaim", "gex_musd_1pct": -20.0,
                   "regime": "trending", "taker_4h": 1.2,
                   "cvd_24h_btc": 300.0, "funding_pctile_90d": 50.0,
                   "declared_grade": "B", "effective_grade": "B",
                   "rr_at_emit": 2.1}
    ev.append(_emit("c1", ctx=ctx_bo_long_gamma))
    ev.append(_fill("c1", "2026-07-31T10:00:00+00:00"))
    ev.append(_resolve("c1", "2026-07-31T18:00:00+00:00", -1.0,
                       status="invalidated"))
    ev.append(_emit("c2", ctx=ctx_reclaim))
    ev.append(_fill("c2", "2026-07-31T12:00:00+00:00"))  # overlaps c1
    ev.append(_resolve("c2", "2026-07-31T20:00:00+00:00", 2.0))
    # A non-breakout card with POSITIVE gex — the cell the first VPS run
    # crashed on (KeyError: the "other · gex>0" key never matched).
    ctx_other_gamma = dict(ctx_reclaim, setup_type="structural",
                           gex_musd_1pct=30.0)
    ev.append(_emit("c3", ctx=ctx_other_gamma))
    ev.append(_fill("c3", "2026-08-02T09:00:00+00:00"))  # alone
    ev.append(_resolve("c3", "2026-08-02T15:00:00+00:00", 0.5,
                       status="expired"))
    ev.append(_emit("c4", ctx=None))
    ev.append({"event": "resolved", "ts": "2026-08-02T00:00:00+00:00",
               "card_id": "c4", "status": "no_fill", "exit_price": None,
               "r": None, "entry_ref": None})
    ev.append(_emit("c5", ctx=None))  # stays open
    p = tmp_path / "cards.jsonl"
    _write(p, ev)
    return p


def test_readout_claims_no_verdict_and_counts_the_funnel(tmp_path):
    out = render_readout(_journal(tmp_path))
    assert "NO H0/H1 verdict is claimed" in out
    assert "emitted 5 · open 1 · no_fill 1 · filled 3" in out
    assert "W-L 2-1" in out
    # Swing friction constant is applied, and named.
    assert "net of 0.10R friction" in out


def test_slices_say_insufficient_below_slice_min(tmp_path):
    out = render_readout(_journal(tmp_path))
    assert "carries to round 2" in out
    assert "no sign claim" in out  # H-S/H-R/H-F at n<8 never claim a sign


def test_overlap_disclosure_finds_the_shared_window(tmp_path):
    out = render_readout(_journal(tmp_path))
    # c1 and c2 overlap; c3 is alone -> 2/3 overlapping, 2 clusters.
    assert "2/3 filled cards share their open interval" in out
    assert "(2 clusters, largest 2)" in out


def test_gamma_cell_isolates_the_long_gamma_breakout(tmp_path):
    out = render_readout(_journal(tmp_path))
    assert "breakout · gex>0 (dealers long): n=1, -1.00R avg" in out
    assert "other · gex>0: n=1, +0.50R avg" in out


def test_shadow_comparison_renders_when_journal_exists(tmp_path):
    shadow = tmp_path / "shadow.jsonl"
    ev = [_emit("s1", ctx=None)]
    ev[0]["card"]["source"]["model_id"] = "control-2R"
    ev.append(_fill("s1", "2026-07-31T10:00:00+00:00"))
    ev.append(_resolve("s1", "2026-07-31T18:00:00+00:00", -1.0,
                       status="invalidated"))
    _write(shadow, ev)
    out = render_readout(_journal(tmp_path), shadow)
    assert "control control-2R" in out
    assert "shadow net" in out and "product net" in out


def test_readout_is_deterministic(tmp_path):
    j = _journal(tmp_path)
    assert render_readout(j) == render_readout(j)
