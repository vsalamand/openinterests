"""La calibration par axe — exploratoire, contrôles de signe, set scellé.

Ce qui est asséré est ce que le comex a conditionné (2026-08-16, 4/4) :
pas de poids, un plancher qui est celui de la chaîne, un set scellé, et
un rapport qui dit lui-même qu'il ne décide rien.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

_s = importlib.util.spec_from_file_location(
    "axis_calibration", REPO / "analysis" / "axis_calibration.py")
cal = importlib.util.module_from_spec(_s)
_s.loader.exec_module(cal)


def _card(card_id, r, axes, arm="raw"):
    emitted = {"event": "emitted",
               "card": {"card_id": card_id, "asset": "BTC",
                        "created_at": "2026-08-10T00:00:00Z",
                        "direction": "long", "ruleset": "intraday-2.8",
                        "context": {"arm": arm, "family": "t3",
                                    "sel_score": 4, "sel_axes": axes}}}
    resolved = {"event": "resolved", "card_id": card_id, "r": r,
                "ts": "2026-08-11T00:00:00Z"}
    return json.dumps(emitted) + "\n" + json.dumps(resolved) + "\n"


def _journal(tmp_path, n_true=9, n_false=9, r_true=1.0, r_false=-1.0):
    lines = []
    for i in range(n_true):
        lines.append(_card(f"t{i}", r_true, {"structure": True}))
    for i in range(n_false):
        lines.append(_card(f"f{i}", r_false, {"structure": False}))
    p = tmp_path / "cards.jsonl"
    p.write_text("".join(lines), encoding="utf-8")
    return p


def test_the_sign_check_measures_the_uplift_between_sides(tmp_path):
    rows = cal.rows_for_calibration(_journal(tmp_path))
    result = cal.calibrate(rows)
    e = result["structure"]
    assert e["n_true"] == 9 and e["n_false"] == 9
    assert abs(e["uplift"] - 2.0) < 1e-9
    assert e["readable"] is True
    # Les moyennes affichées sont NETTES ; l'uplift, lui, est invariant.
    assert abs(e["mean_true_net"] - (1.0 - cal.FRICTION_R)) < 1e-9


def test_below_the_chain_floor_it_is_a_number_not_a_reading(tmp_path):
    rows = cal.rows_for_calibration(_journal(tmp_path, n_false=3))
    e = cal.calibrate(rows)["structure"]
    assert e["readable"] is False
    assert e["uplift"] is not None      # rendu, mais jamais « lecture »


def test_the_bootstrap_is_deterministic(tmp_path):
    rows = cal.rows_for_calibration(_journal(tmp_path))
    a = cal.calibrate(rows)["structure"]
    b = cal.calibrate(rows)["structure"]
    assert (a["ci_lo"], a["ci_hi"]) == (b["ci_lo"], b["ci_hi"])


def test_the_population_is_the_raw_arm_with_axes_only(tmp_path):
    lines = [_card("r1", 1.0, {"structure": True}),
             _card("n1", 1.0, {"structure": True}, arm="null"),
             _card("s1", 1.0, {"structure": True}, arm="selected"),
             _card("x1", 1.0, None)]
    p = tmp_path / "cards.jsonl"
    p.write_text("".join(lines), encoding="utf-8")
    rows = cal.rows_for_calibration(p)
    assert len(rows) == 1               # raw + axes présents, rien d'autre


def test_no_code_path_produces_a_weight():
    """La condition du comex sous N < 40 par axe : des contrôles de
    signe, jamais un ajustement. Le module ne contient ni régression ni
    optimisation — l'assertion la moins contournable est sur l'API."""
    public = {k for k in vars(cal) if not k.startswith("_")}
    banned = {"fit", "weights", "optimize", "minimize", "regress"}
    assert not (public & banned)
    src = (REPO / "analysis" / "axis_calibration.py").read_text(
        encoding="utf-8")
    assert "numpy" not in src and "scipy" not in src


def test_the_report_seals_the_set_and_disclaims_action(tmp_path):
    journal = _journal(tmp_path)
    briefs = tmp_path / "briefs"
    rc = cal.main(["--journal", str(journal), "--briefs", str(briefs),
                   "--today", "2026-08-16"])
    assert rc == 0
    text = (briefs / "2026-08-16-calibration.md").read_text(
        encoding="utf-8")
    assert "EXPLORATOIRE" in text
    assert "ne décide rien" in text
    assert "sha256" in text and "coupure" in text
    assert "un seul candidat actif" in text.lower()


def test_an_empty_journal_still_writes_a_dated_report(tmp_path):
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    briefs = tmp_path / "briefs"
    rc = cal.main(["--journal", str(journal), "--briefs", str(briefs),
                   "--today", "2026-08-16"])
    assert rc == 0
    assert (briefs / "2026-08-16-calibration.md").exists()
