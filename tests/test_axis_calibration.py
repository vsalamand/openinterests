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


def _noisy_journal(tmp_path):
    """Des R variés des deux côtés — un IC dégénéré serait un bootstrap
    cassé, pas une donnée plate."""
    lines = []
    for i, r in enumerate((0.4, 1.2, -0.3, 0.9, 2.1, 0.1, 1.6, -0.5, 0.8)):
        lines.append(_card(f"t{i}", r, {"structure": True}))
    for i, r in enumerate((-1.0, -0.2, 0.3, -1.4, -0.6, 0.1, -0.9, -1.1,
                           -0.4)):
        lines.append(_card(f"f{i}", r, {"structure": False}))
    p = tmp_path / "cards.jsonl"
    p.write_text("".join(lines), encoding="utf-8")
    return p


def test_the_bootstrap_is_deterministic_and_not_degenerate(tmp_path):
    """Deux exigences, parce que l'une sans l'autre ne prouve rien
    (finding [Q5] du gate) : même IC à chaque exécution, ET un IC qui
    encadre l'uplift avec une largeur non nulle — un bootstrap cassé qui
    rendrait (uplift, uplift) passerait le seul test de déterminisme."""
    rows = cal.rows_for_calibration(_noisy_journal(tmp_path))
    a = cal.calibrate(rows)["structure"]
    b = cal.calibrate(rows)["structure"]
    assert (a["ci_lo"], a["ci_hi"]) == (b["ci_lo"], b["ci_hi"])
    assert a["ci_lo"] < a["uplift"] < a["ci_hi"]
    assert a["ci_hi"] - a["ci_lo"] > 0.05


def test_the_population_is_the_raw_arm_with_axes_only(tmp_path):
    lines = [_card("r1", 1.0, {"structure": True}),
             _card("n1", 1.0, {"structure": True}, arm="null"),
             _card("s1", 1.0, {"structure": True}, arm="selected"),
             _card("x1", 1.0, None)]
    p = tmp_path / "cards.jsonl"
    p.write_text("".join(lines), encoding="utf-8")
    rows = cal.rows_for_calibration(p)
    assert len(rows) == 1               # raw + axes présents, rien d'autre


def test_no_code_path_produces_a_weight(tmp_path):
    """La condition du comex sous N < 40 par axe : des contrôles de
    signe, jamais un ajustement. L'assertion COMPORTEMENTALE (finding
    [Q5] du gate : un grep sur le source se contourne en renommant) :
    le schéma de sortie est FERMÉ — pour chaque axe, exactement les
    champs du contrôle de signe, rien qui puisse porter un coefficient,
    un rang ou une pondération, quel que soit son nom."""
    rows = cal.rows_for_calibration(_noisy_journal(tmp_path))
    result = cal.calibrate(rows)
    schema = {"n_true", "n_false", "mean_true_net", "mean_false_net",
              "uplift", "ci_lo", "ci_hi", "readable"}
    for axis, entry in result.items():
        assert set(entry.keys()) == schema, axis
    # Et la double sécurité sur le module lui-même.
    public = {k for k in vars(cal) if not k.startswith("_")}
    banned = {"fit", "weights", "optimize", "minimize", "regress"}
    assert not (public & banned)
    src = (REPO / "analysis" / "axis_calibration.py").read_text(
        encoding="utf-8")
    assert "numpy" not in src and "scipy" not in src


def test_the_ledger_axes_match_the_axes_confluence_actually_emits():
    """Finding [Q6] du gate : le dénominateur facture six regards NOMMÉS
    en dur, la calibration découvre les axes depuis les données. Si
    `confluence` gagne, perd ou renomme un axe, un seul des deux bouge.
    Ce test tient les deux ensembles l'un à l'autre — la source de
    vérité est ce que `confluence` émet réellement."""
    import re as _re

    from openinterests.intraday.detect22 import confluence

    _, detail = confluence({"direction": "long", "entry": 100.0}, {}, {}, [])
    spec = __import__("importlib.util", fromlist=["util"])
    s = spec.spec_from_file_location(
        "denominator", REPO / "analysis" / "denominator.py")
    den = spec.module_from_spec(s)
    s.loader.exec_module(den)
    ledger_axes = {
        m.group(1)
        for _, domain, hyp, _ in den.LEDGER if domain == "selection"
        for m in [_re.match(r"axe (\w+) \(calibration", hyp)] if m}
    assert ledger_axes == set(detail.keys()), (
        f"ledger {sorted(ledger_axes)} vs confluence "
        f"{sorted(detail.keys())}")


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
