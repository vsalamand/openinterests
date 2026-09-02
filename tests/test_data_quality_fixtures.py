"""FIXTURES INDÉPENDANTES — la qualité de donnée, prouvée sans archive.

Mandat Vincent, 2026-09-02 : « la validation du driver ne peut pas reposer
uniquement sur le fait que deux chemins appellent le même code ».

C'est exact, et une deuxième raison vient de tomber : les tests de parité
lisent `data/binance/` (140 Mo, hors dépôt), donc ils **ne tournent que sur
la machine du chercheur**. En intégration continue ils échouaient en
silence de sens — l'archive absente rendait zéro trade, et la parité
comparait du vide à des nombres publiés. Un contrôle qui ne peut pas
s'exécuter là où il compte n'est pas un contrôle.

Ces fixtures-ci sont **synthétiques et exhaustives** : construites à la
main, sans réseau, sans archive, et elles couvrent exactement les cas où
le défaut du funding a vécu. Elles tournent partout, tout le temps.

Chaque cas correspond à une manière dont un zéro fabriqué a déclenché — ou
aurait pu déclencher — la branche A des règles gelées, qui teste
`funding <= 0`.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import shadow as SH   # noqa: E402

H = 3600
BAR = 1788321600          # une frontière 4 h quelconque, alignée


def _hours(bucket, values):
    """{ts horaire: taux} pour une barre 4 h. `None` = heure absente."""
    return {bucket + i * H: v for i, v in enumerate(values) if v is not None}


# ------------------------------------- funding absent / positif / négatif / nul

def test_funding_ABSENT_gives_no_value_at_all():
    """LE DÉFAUT, dans sa forme la plus pure. Une heure manquante rendait
    zéro ; la branche A teste `funding <= 0` ; zéro satisfait. Le bug ne
    dégradait pas le signal, il en fabriquait."""
    total, n = SH.bar_funding(BAR, _hours(BAR, [None, None, None, None]))
    assert total is None and n == 0


def test_funding_POSITIF_is_summed_exactly():
    total, n = SH.bar_funding(BAR, _hours(BAR, [1e-5, 2e-5, 3e-5, 4e-5]))
    assert n == 4 and total == pytest.approx(1e-4)


def test_funding_NEGATIF_is_summed_exactly_and_stays_negative():
    """Un funding réellement négatif DOIT déclencher la branche A : c'est
    le mécanisme. Ce qui est interdit, c'est de l'imiter avec une absence."""
    total, n = SH.bar_funding(BAR, _hours(BAR, [-1e-5, -2e-5, -1e-5, -1e-5]))
    assert n == 4 and total < 0


def test_funding_EXACTEMENT_NUL_is_a_real_measurement_and_is_kept():
    """LE CAS QUI SÉPARE LES DEUX ZÉROS. Un funding réellement nul est une
    mesure, et il satisfait légitimement `funding <= 0`. Le confondre avec
    une absence dans un sens ou dans l'autre serait le même défaut : ici on
    le GARDE, parce qu'il a été observé."""
    total, n = SH.bar_funding(BAR, _hours(BAR, [0.0, 0.0, 0.0, 0.0]))
    assert n == 4 and total == 0.0
    assert total is not None, "un zéro OBSERVÉ n'est pas une absence"


def test_a_PARTIAL_bar_is_never_summed():
    """Trois heures sur quatre ne font pas une somme approximative : elles
    font un autre nombre, et il penche vers le déclenchement."""
    for missing in range(4):
        vals = [1e-5] * 4
        vals[missing] = None
        total, n = SH.bar_funding(BAR, _hours(BAR, vals))
        assert total is None and n == 3


# ------------------------------- période antérieure au listing Hyperliquid

def test_a_bar_before_the_listing_date_has_NO_funding():
    """L'ORIGINE RÉELLE DE LA CONTAMINATION. L'exploration lit les bougies
    Binance et le funding Hyperliquid : toute barre où l'instrument
    existait sur Binance mais pas encore sur Hyperliquid n'a pas de
    funding. Ce n'est pas un trou d'archive — l'archive n'a aucune
    discontinuité —, c'est une date de cotation."""
    listing = BAR + 10 * 4 * H
    hourly = {t: 1e-5 for t in range(listing, listing + 100 * H, H)}
    before, n_before = SH.bar_funding(BAR, hourly)
    after, n_after = SH.bar_funding(listing, hourly)
    assert before is None and n_before == 0     # avant cotation : rien
    assert after is not None and n_after == 4   # après : mesuré


def test_the_first_evaluable_bar_is_the_first_FULLY_covered_one():
    """La frontière de cotation n'est pas la première heure reçue : c'est
    la première BARRE dont les quatre heures existent. Une barre à cheval
    sur le listing est partielle, donc non évaluable."""
    listing = BAR + 2 * H                       # au milieu d'une barre
    hourly = {t: 1e-5 for t in range(listing, listing + 100 * H, H)}
    straddling, n = SH.bar_funding(BAR, hourly)
    assert straddling is None and n == 2
    assert SH.bar_funding(BAR + 4 * H, hourly)[0] is not None


# ------------------------------------------ la frontière des 180 barres

def _win(n, holed=()):
    return [{"t": BAR + i * 4 * H,
             "fund_hours": 2 if i in holed else 4} for i in range(n)]


def test_exactly_180_fully_covered_bars_is_enough():
    """La borne, du bon côté."""
    assert SH.funding_coverage(_win(180), 180)["complete"] is True


def test_179_bars_is_NOT_enough():
    """Et du mauvais. La branche B regarde 180 barres : en rejouer 179
    mesure la règle sur une fenêtre tronquée, c'est-à-dire une autre
    règle."""
    assert SH.funding_coverage(_win(179), 180)["complete"] is False


def test_a_single_hole_ANYWHERE_in_the_window_is_enough_to_fail():
    """Y compris à la barre la plus lointaine : la branche B compare le
    funding courant à un PERCENTILE sur la fenêtre, donc un trou n'importe
    où déplace le seuil."""
    for k in (0, 90, 179):
        cov = SH.funding_coverage(_win(180, holed=(k,)), 180)
        assert cov["complete"] is False
        assert cov["holes"] == [BAR + k * 4 * H]


def test_the_minimum_is_the_frozen_lookback_not_a_chosen_number():
    from openinterests.research.exp1 import m1candidate as M1C
    assert SH.MIN_HISTORY_BARS == M1C.B_OI_WIN == 180


# --------------------------------------------- alignement des timestamps

def test_funding_hours_must_align_with_the_bar_boundary():
    """Des taux décalés d'une demi-heure ne sont pas « presque » les bons :
    ils appartiennent à une autre barre. Les accepter ferait sommer le
    funding du voisin."""
    misaligned = {BAR + i * H + 1800: 1e-5 for i in range(4)}
    total, n = SH.bar_funding(BAR, misaligned)
    assert total is None and n == 0


def test_hours_of_the_NEXT_bar_never_leak_into_this_one():
    """La barre suivante est du futur pour celle-ci."""
    hourly = {BAR + i * H: 1e-5 for i in range(4, 8)}
    assert SH.bar_funding(BAR, hourly)[0] is None
    assert SH.bar_funding(BAR + 4 * H, hourly)[0] is not None


def test_a_bar_takes_exactly_its_four_hours_and_no_more():
    hourly = {BAR + i * H: float(i) for i in range(8)}
    total, n = SH.bar_funding(BAR, hourly)
    assert n == 4 and total == 0.0 + 1.0 + 2.0 + 3.0


# ------------------------------------------- réponse API tronquée

def test_a_truncated_response_is_DETECTED_by_counting_what_was_asked():
    """L'API plafonne sa réponse et rend une série coupée SANS erreur :
    demander plus que le plafond ne lève pas, ça ment. C'est exactement ce
    qui s'est produit — 40 jours demandés, 500 lignes rendues, 19 jours
    silencieusement absents. Compter le reçu contre le demandé est la
    seule façon de le voir."""
    asked_start, asked_end = BAR, BAR + 960 * H          # 40 jours
    truncated = {t: 1e-5 for t in range(asked_start,
                                        asked_start + 500 * H, H)}
    gaps = SH.funding_gaps(truncated, asked_start, asked_end)
    assert len(gaps) == 460
    assert gaps[0] == asked_start + 500 * H


def test_a_complete_response_reports_no_gap():
    start, end = BAR, BAR + 480 * H
    full = {t: 1e-5 for t in range(start, end, H)}
    assert SH.funding_gaps(full, start, end) == []


def test_a_gap_in_the_MIDDLE_is_reported_too():
    """Une troncature se voit au bout ; une coupure de collecte se voit au
    milieu. Les deux laissent des barres non évaluables."""
    start, end = BAR, BAR + 100 * H
    hourly = {t: 1e-5 for t in range(start, end, H)}
    for t in (start + 50 * H, start + 51 * H):
        del hourly[t]
    assert SH.funding_gaps(hourly, start, end) == [start + 50 * H,
                                                   start + 51 * H]


# ------------------------- la mutation : réintroduire une valeur par défaut

def test_reintroducing_a_DEFAULT_would_turn_these_fixtures_red():
    """LE TEST DE MUTATION, exigé par Vincent.

    On réimplémente ici, à l'identique, la version FAUTIVE — celle qui
    complétait un taux manquant par 0,0 — et on vérifie qu'elle produirait
    précisément le mensonge qui a fabriqué le signal PUMP : un funding
    « nul » là où il n'y a aucune donnée, satisfaisant `funding <= 0`.

    Si un jour la vraie implémentation reprenait ce comportement, la
    première assertion de ce fichier tomberait. Celle-ci prouve que les
    fixtures SAVENT distinguer les deux, ce qui est la condition pour
    qu'elles puissent l'attraper."""
    hourly = {}                                  # aucune donnée

    def faulty(bucket, h):                       # l'ancienne version
        return sum(h.get(bucket + i * H, 0.0) for i in range(4))

    fabricated = faulty(BAR, hourly)
    correct, n = SH.bar_funding(BAR, hourly)

    assert fabricated == 0.0        # ce que le bug rendait
    assert correct is None          # ce que la règle exige
    assert n == 0
    # ET LA CONSÉQUENCE, énoncée : la branche A teste `funding <= 0`.
    assert fabricated <= 0.0, "le zéro fabriqué satisfait la condition"
    # Le correct ne peut même pas être comparé — c'est le point.
    with pytest.raises(TypeError):
        _ = correct <= 0.0


def test_a_default_on_a_PARTIAL_bar_is_the_same_lie_smaller():
    """La variante discrète : trois heures sur quatre, complétées par un
    zéro. La somme est plus petite que la vraie, donc plus proche de zéro,
    donc plus susceptible de déclencher. Moins visible, même sens."""
    hourly = _hours(BAR, [2e-5, 2e-5, 2e-5, None])

    def faulty(bucket, h):
        return sum(h.get(bucket + i * H, 0.0) for i in range(4))

    assert faulty(BAR, hourly) == pytest.approx(6e-5)   # sous-estimé
    assert SH.bar_funding(BAR, hourly)[0] is None       # refusé


# ------------------ l'archive est identifiable par CONTENU, pas par machine

def test_the_exploration_archive_manifest_is_committed_and_coherent():
    """L'archive de 140 Mo reste hors dépôt, mais la PREUVE ne doit pas
    dépendre d'une seule machine (Vincent, 2026-09-02).

    Le manifeste est COMPRESSÉ : en clair il pesait 2 Mo, et le gate QA a
    répondu « prompt is too long: 1 287 016 tokens » — il n'a PAS pu juger
    ce morceau. Une preuve qui empêche la revue de tourner se retourne
    contre elle-même. Le résumé lisible reste à côté, à 890 octets."""
    import gzip
    import hashlib
    import json
    d = Path(__file__).resolve().parents[1] / "docs" / "machine"
    summary = json.loads((d / "EXPLORATION-ARCHIVE.json")
                         .read_text(encoding="utf-8"))
    with gzip.open(d / "EXPLORATION-ARCHIVE-MANIFEST.json.gz", "rt",
                   encoding="utf-8") as fh:
        m = json.load(fh)
    assert m["files"] == len(m["entries"]) == summary["files"] == 11271
    assert m["bytes"] == sum(e["bytes"] for e in m["entries"])
    assert summary["archive_sha256"] == m["archive_sha256"]
    # L'empreinte se RECALCULE depuis le manifeste : un manifeste dont le
    # hash ne se retrouve pas n'identifie rien.
    blob = json.dumps({"root": m["root"], "files": m["files"],
                       "bytes": m["bytes"], "entries": m["entries"]},
                      sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(blob).hexdigest() == m["archive_sha256"]


def test_every_manifest_entry_carries_its_own_digest():
    """Un manifeste qui ne donnerait qu'un total permettrait de retrouver
    « une » archive de la bonne taille, pas LA bonne."""
    import gzip
    import json
    d = Path(__file__).resolve().parents[1] / "docs" / "machine"
    with gzip.open(d / "EXPLORATION-ARCHIVE-MANIFEST.json.gz", "rt",
                   encoding="utf-8") as fh:
        m = json.load(fh)
    for e in m["entries"][:50] + m["entries"][-50:]:
        assert len(e["sha256"]) == 64 and e["bytes"] > 0 and e["path"]


# ===== constat du gate QA : un contrôle vide n'est pas un contrôle vert ====

def test_data_parity_with_NOTHING_to_compare_is_not_ok():
    """LE MÊME DÉFAUT QUE CELUI CORRIGÉ AILLEURS, laissé ouvert ici.

    Sans barre commune — archive vide, redémarrage — `diffs` reste vide et
    le contrôle se déclarait « conforme » sans avoir comparé une seule
    barre. C'est exactement « `signals_checked` valait zéro, et rien ne le
    disait », le défaut que ce module corrige deux fonctions plus loin.

    La conséquence nommée par le gate est la bonne : un candidat pourrait
    accumuler des jours de parité propre et avancer vers le micro-live
    pendant des cycles qui n'ont rien vérifié."""
    r = SH.data_parity({}, {"BTC": [{"t": 100, "c": 1.0}]})
    assert r["bars_checked"] == 0
    assert r["ok"] is False
    assert r["why"]


def test_signal_parity_with_an_EMPTY_index_is_not_ok():
    """Même porte, autre entrée : aucun coin à tester du tout."""
    r = SH.signal_parity(_sig_true, {"BTC": _bars300()}, {"BTC": _bars300()},
                         {})
    assert r["signals_checked"] == 0
    assert r["ok"] is False
    assert r["why"]


def test_a_real_comparison_still_passes():
    """La contrepartie : dès qu'une comparaison a lieu, le contrôle vaut."""
    live = stored = {"BTC": _bars300()}
    assert SH.signal_parity(_sig_true, live, stored, {"BTC": 200})["ok"]
    assert SH.data_parity(stored, live)["ok"]


def _bars300():
    return [{"t": i, "c": 1.0} for i in range(300)]


def _sig_true(cs, i):
    return 1 if cs[i]["c"] > 500 else 0
