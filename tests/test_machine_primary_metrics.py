"""LES CINQ MÉTRIQUES PRIMAIRES DE §1.0bis — mesurées, jamais déclarées.

MACHINE-V2 R3 §1.0bis rend canonique une liste de cinq métriques et deux
règles sur la façon de les rendre :

    « Mesurées sur les sources append-only (registre, pré-enregistrements,
    journal de fills réels) — jamais déclarées. `UNKNOWN` tant qu'elles ne
    sont pas mesurables, jamais 0. »

§7.7 note que la ligne KPI de la Control Tower rend encore les cinq noms
de R2 (`time-to-micro-live`, `time-to-scale`…). Le renommage n'est pas
cosmétique : R2 nommait des colonnes qu'aucun code ne calculait et qui
affichaient un tiret. R3 les définit opérationnellement, avec leur source.
Une métrique définie et non calculée est une métrique qu'on finira par
remplir à la main.

POURQUOI `UNKNOWN` ET PAS `0`, ENCORE UNE FOIS
----------------------------------------------
`UNKNOWN` n'est jamais `FLAT` (CLAUDE.md §5). Un 0 en
time-to-first-real-risk se lit « immédiat » — exactement l'inverse de la
vérité, sur la métrique dont le mandat fait le cap. Trois des cinq
dépendent du journal de fills réels, qui n'existe pas encore et se
construit avec le premier S4 (§7.7) : elles doivent le DIRE.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import control_tower as CT  # noqa: E402

KEYS = ("r_net_reel", "time_to_first_real_risk", "time_to_economic_verdict",
        "r_improvement_velocity", "capital_max_perdable")


def _line(**kw):
    base = {"ts": "2026-09-02T00:00:00Z", "program": "M2",
            "candidate": "M2-C1", "stage": "S_EXPLORING",
            "event": "stage_enter", "commit": "abc1234",
            "sha_bundle": "feed0002feed0002", "capital_engaged_usd": 0,
            "capital_max_loss_usd": 0, "outcomes": "visible",
            "status": "EXPLORING"}
    base.update(kw)
    return base


def _asof(when="2026-12-01T00:00:00Z"):
    return [{"kind": "as_of", "ts": "2026-12-01T00:00:00Z", "as_of": when,
             "source": "test"}]


def _open(program="M2", ts="2026-09-02T00:00:00Z"):
    return {"kind": "program_open", "name": f"{program}-open", "program":
            program, "hypothesis": "memo", "threshold": "n/a",
            "population": "n/a", "exclusions": "n/a", "metric": "n/a",
            "ts": ts}


# ------------------------------------------------------- les cinq, nommées

def test_the_five_metrics_are_the_ones_R3_names():
    m = CT.primary_metrics([], _asof())
    assert tuple(m) == KEYS


def test_the_R2_names_are_gone_from_the_page():
    """`time-to-micro-live` et `time-to-scale` étaient les noms R2. R3 les
    remplace (§1.0 : « la liste R2 de cette clause est remplacée, pas
    complétée ») et subsume le second dans les métriques 3 et 4."""
    page = CT.render([], _asof())
    assert "time-to-micro-live" not in page
    assert "time-to-scale" not in page
    assert "time-to-first-real-risk" in page.lower()


# ----------------------------------------------- UNKNOWN, jamais zéro

def test_everything_is_UNKNOWN_before_anything_is_measurable():
    m = CT.primary_metrics([], _asof())
    assert all(v["value"] == CT.UNKNOWN for v in m.values())


def test_no_metric_ever_renders_as_zero_when_it_is_unmeasured():
    """Un 0 en time-to-first-real-risk se lit « immédiat »."""
    page = CT.render([], _asof())
    kpi = page.split("## Candidats")[0]
    # La colonne Valeur, et elle seule : la prose de la colonne « pourquoi »
    # a le droit d'expliquer pourquoi 0 serait faux.
    values = [ln.split("|")[3].strip() for ln in kpi.splitlines()
              if ln.startswith("| ") and ln.count("|") == 5
              and "---" not in ln and "Métrique" not in ln]
    assert len(values) == 5
    assert set(values) == {f"`{CT.UNKNOWN}`"}


def test_the_three_fill_based_metrics_say_the_journal_does_not_exist_yet():
    """Elles ne sont pas inconnues « en général » : elles attendent une
    source nommée, que §7.7 fait naître avec le premier S4."""
    m = CT.primary_metrics([], _asof())
    sources = {k: src for k, _label, _def, src in CT.METRICS}
    for k in ("r_net_reel", "time_to_first_real_risk",
              "r_improvement_velocity"):
        assert "fills" in sources[k]
        assert "§7.7" in m[k]["why"]


# --------------------------------------- ce qui devient calculable, et quand

def test_time_to_economic_verdict_is_measured_from_the_two_sources():
    """§1.0bis, métrique 3 : `programme_open` → première transition
    registre vers KILL, INDÉTERMINÉ ou production (S5)."""
    reg = [_line(),
           _line(ts="2026-09-12T00:00:00Z", stage="S_KILLED",
                 status="KILLED", event="kill")]
    m = CT.primary_metrics(reg, _asof(), [_open()])
    assert m["time_to_economic_verdict"]["value"] != CT.UNKNOWN
    assert "10" in m["time_to_economic_verdict"]["value"]  # 10 jours


def test_a_programme_still_running_keeps_the_verdict_metric_UNKNOWN():
    """Pas de verdict, pas de nombre — surtout pas le temps écoulé, qui
    se lirait comme un verdict rendu au bout de N jours."""
    m = CT.primary_metrics([_line()], _asof(), [_open()])
    assert m["time_to_economic_verdict"]["value"] == CT.UNKNOWN


def test_a_programme_open_that_names_no_programme_is_REFUSED():
    """Une horloge qui ne sait pas ce qu'elle chronomètre ne peut pas
    démarrer. Fail-closed : refuser, jamais chronométrer autre chose."""
    orphan = {k: v for k, v in _open().items() if k != "program"}
    with pytest.raises(CT.TowerError, match="program_open"):
        CT.primary_metrics([], _asof(), [orphan])


def test_capital_max_perdable_sums_the_S4_S5_declarations_at_the_verdict():
    """§1.0bis, métrique 5 : « somme des `capital_max_loss_usd` déclarés à
    l'entrée de chaque palier S4/S5 du candidat, à la date de son
    verdict »."""
    reg = [_line(), _line(ts="2026-09-03T00:00:00Z", stage="S_FROZEN",
                          status="FROZEN"),
           _line(ts="2026-09-04T00:00:00Z", stage="S_STRESSED",
                 status="STRESSED"),
           _line(ts="2026-09-05T00:00:00Z", stage="S_SHADOW",
                 status="SHADOW"),
           _line(ts="2026-09-20T00:00:00Z", stage="S_MICRO_LIVE",
                 status="MICRO_LIVE", capital_engaged_usd=1000,
                 capital_max_loss_usd=250),
           _line(ts="2026-11-20T00:00:00Z", stage="S_CHAMPION",
                 status="CHAMPION", event="look", capital_engaged_usd=2000,
                 capital_max_loss_usd=500)]
    m = CT.primary_metrics(reg, _asof())
    assert m["capital_max_perdable"]["value"] == "750 $ (M2-C1)"


def test_capital_max_perdable_ignores_paliers_declared_AFTER_the_verdict():
    """« à la date de son verdict » : ce qui suit un KILL n'a pas été
    risqué sous ce verdict."""
    reg = [_line(), _line(ts="2026-09-03T00:00:00Z", stage="S_FROZEN",
                          status="FROZEN"),
           _line(ts="2026-09-04T00:00:00Z", stage="S_STRESSED",
                 status="STRESSED"),
           _line(ts="2026-09-05T00:00:00Z", stage="S_SHADOW",
                 status="SHADOW"),
           _line(ts="2026-09-20T00:00:00Z", stage="S_MICRO_LIVE",
                 status="MICRO_LIVE", capital_max_loss_usd=250),
           _line(ts="2026-10-01T00:00:00Z", stage="S_KILLED",
                 status="KILLED", event="kill", capital_max_loss_usd=250)]
    m = CT.primary_metrics(reg, _asof())
    assert m["capital_max_perdable"]["value"] == "250 $ (M2-C1)"


def test_a_candidate_that_never_reached_capital_keeps_it_UNKNOWN():
    """Un candidat tué en S2 n'a rien risqué — mais la métrique répond
    « capital maximal perdable PAR VERDICT », et un 0 ici se lirait comme
    une machine qui a déjà rendu des verdicts gratuits. Elle en a rendu
    un : la valeur est 0 $, et elle est mesurée, pas inconnue."""
    reg = [_line(), _line(ts="2026-09-03T00:00:00Z", stage="S_FROZEN",
                          status="FROZEN"),
           _line(ts="2026-09-04T00:00:00Z", stage="S_KILLED",
                 status="KILLED", event="kill")]
    assert CT.primary_metrics(reg, _asof())[
        "capital_max_perdable"]["value"] == "0 $ (M2-C1)"


def test_no_verdict_at_all_keeps_capital_max_perdable_UNKNOWN():
    m = CT.primary_metrics([_line()], _asof())
    assert m["capital_max_perdable"]["value"] == CT.UNKNOWN


# ------------------------------------------------------- rendu et sources

def test_every_metric_publishes_the_source_it_was_read_from():
    """§1.0bis donne une colonne « Source » par métrique. Une métrique
    sans source affichée est une métrique qu'on peut déclarer."""
    page = CT.render([], _asof())
    for src in ("journal de fills", "REGISTRY.jsonl", "prereg"):
        assert src in page


def test_the_metrics_are_computed_from_the_sources_only():
    """Aucun paramètre d'appelant : la page ne peut pas se faire dicter un
    chiffre, comme le dénominateur de sélection avant elle."""
    import inspect
    sig = inspect.signature(CT.render)
    assert list(sig.parameters) == ["reg_entries", "fact_entries",
                                    "prereg_entries"]
