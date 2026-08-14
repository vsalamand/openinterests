"""LE PLAFOND DE GÉNÉRATIONS — deux par actif, par produit, par jour.

Vincent, 2026-08-14 : « Ce qui n'est pas ok pour moi c'est de payer 1 $
par brief et de régénérer encore. Il faut au max capper à 2. »

Le cap PAR RUN existait déjà. Celui qui manquait vaut par JOUR : le 14
août, un actif a payé quatre générations en six heures pour zéro brief,
parce que chaque nouveau run repartait d'un compteur neuf.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests import gen_budget as gb  # noqa: E402


def test_two_generations_then_the_door_closes(tmp_path):
    p = tmp_path / "gen_budget.json"
    assert gb.allowed("2026-08-14", "BTC", "swing", p)[0] is True
    gb.charge("2026-08-14", "BTC", "swing", path=p)
    assert gb.allowed("2026-08-14", "BTC", "swing", p)[0] is True
    gb.charge("2026-08-14", "BTC", "swing", path=p)
    ok, why = gb.allowed("2026-08-14", "BTC", "swing", p)
    assert ok is False
    assert "2 générations" in why and "BTC/swing" in why


def test_the_counter_survives_the_process_that_wrote_it(tmp_path):
    """UN COMPTEUR EN MÉMOIRE SERAIT REMIS À ZÉRO PAR LE RUN SUIVANT —
    c'est-à-dire par exactement le cas qu'il doit borner."""
    p = tmp_path / "gen_budget.json"
    gb.charge("2026-08-14", "BTC", "swing", n=2, path=p)
    assert p.exists()
    assert gb.spent("2026-08-14", "BTC", "swing", p) == 2      # relu du disque


def test_each_asset_product_and_day_has_its_own_purse(tmp_path):
    p = tmp_path / "gen_budget.json"
    gb.charge("2026-08-14", "BTC", "swing", n=2, path=p)
    assert gb.allowed("2026-08-14", "BTC", "swing", p)[0] is False
    assert gb.allowed("2026-08-14", "ETH", "swing", p)[0] is True
    assert gb.allowed("2026-08-14", "BTC", "intraday", p)[0] is True
    assert gb.allowed("2026-08-15", "BTC", "swing", p)[0] is True


def test_an_unreadable_counter_does_not_kill_the_product(tmp_path):
    """Un fichier corrompu qui se lirait « budget épuisé » tuerait le
    brief sans raison. On repart de zéro : deux générations de trop au
    pire, contre un produit mort."""
    p = tmp_path / "gen_budget.json"
    p.write_text("{ pas du json", encoding="utf-8")
    assert gb.allowed("2026-08-14", "BTC", "swing", p)[0] is True
    gb.charge("2026-08-14", "BTC", "swing", path=p)
    assert gb.spent("2026-08-14", "BTC", "swing", p) == 1      # réparé en écrivant


def test_the_runner_charges_AFTER_the_call_not_before():
    """Débiter avant ferait perdre le budget sur une panne réseau qui n'a
    rien coûté. Le sens de l'erreur est choisi : un plafond qui bloque à
    tort tue le produit, un plafond qui laisse passer une fois de trop
    coûte 0,44 $."""
    src = (REPO / "scripts" / "daily_brief.py").read_text(encoding="utf-8")
    body = src.split("result, gen_cost = _generate()", 1)[1][:400]
    assert body.lstrip().startswith("gen_budget.charge")


def test_the_cap_never_silences_the_deterministic_layer():
    """Un plafond qui éteindrait check-ins, résolution et dashboard
    transformerait une dépense en panne. Il ne borne que l'appel payant,
    et il le DIT au lecteur — un plafond silencieux serait la panne du
    12 août avec une meilleure excuse."""
    src = (REPO / "scripts" / "daily_brief.py").read_text(encoding="utf-8")
    block = src.split("if not ok_budget:", 1)[1].split("return", 1)[0]
    assert "telegram_send" in block, "le lecteur doit l'apprendre"
    assert "append_metrics" in block, "et le KPI doit pouvoir le compter"
    assert "gen-budget-exhausted" in block


def test_the_counter_lands_beside_the_metrics_it_is_given(tmp_path):
    """LE DÉFAUT QUE LA SUITE A ATTRAPÉ, dans ce fichier même. Le chemin
    par défaut était RELATIF : tous les tests écrivaient dans le même
    compteur, quinze d'entre eux ont rougi parce que le budget était
    épuisé avant leur tour — et en production le compteur aurait suivi le
    répertoire courant du processus. Il vit maintenant à côté du journal
    de métriques, dont l'appelant contrôle déjà le chemin."""
    assert gb.path_beside(tmp_path / "metrics.jsonl") == tmp_path / "gen_budget.json"
    assert gb.DEFAULT_PATH.is_absolute()
    src = (REPO / "scripts" / "daily_brief.py").read_text(encoding="utf-8")
    assert "gen_budget.path_beside(metrics_path)" in src
    # et AUCUN appel ne se passe du chemin explicite
    for call in ("gen_budget.allowed(", "gen_budget.charge("):
        for frag in src.split(call)[1:]:
            head = frag[:160]
            assert "budget_path" in head, f"{call} sans chemin explicite: {head[:80]}"
