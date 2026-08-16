"""LE CRAN ZÉRO DU SHADOW (Vincent, 2026-08-16 : « je veux qu'on passe
à zéro à moins que ça empêche de faire tourner l'agent de trading »).

Ce qui est asséré est ce qui rend la décision sûre : la coupe vise la
GÉNÉRATION seule (l'agent de trading ne consomme aucun LLM), le garde
vit au seuil de la génération donc couvre tous les appelants, la
vitalité du pipeline reste mesurée quand les briefs se taisent, et la
décision est épinglée dans les runners comme celle du shadow.
"""
from __future__ import annotations

import importlib.util as ilu
import json
from pathlib import Path

from openinterests import shadow

REPO = Path(__file__).resolve().parent.parent


def _hc():
    s = ilu.spec_from_file_location("health_check",
                                    REPO / "deploy" / "health_check.py")
    m = ilu.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_zero_cost_is_off_by_default_and_subordinate_to_shadow():
    """Un cran zéro qui s'activerait seul couperait la génération d'un
    produit qui PUBLIE — un état qui n'existe pas. Orphelin, il est
    inerte."""
    assert shadow.zero_cost({}) is False
    assert shadow.zero_cost({"OI_SHADOW_ZERO": "1"}) is False
    assert shadow.zero_cost({"OI_SHADOW": "1"}) is False
    assert shadow.zero_cost({"OI_SHADOW": "1", "OI_SHADOW_ZERO": "1"}) is True
    assert shadow.zero_cost({"OI_SHADOW": "1", "OI_SHADOW_ZERO": "0"}) is False


def test_the_guard_sits_at_the_generation_threshold():
    """L'ORDRE est le contrat (même style que les tests du plafond
    budget) : le garde doit venir APRÈS l'archive market_history — la
    série quotidienne est irrécupérable — et AVANT la construction des
    prompts, sinon il resterait un chemin qui paie. Un seul site : c'est
    ce qui couvre le 06:30, le 13:00 et la régénération d'event_check à
    la fois."""
    src = (REPO / "scripts" / "daily_brief.py").read_text(encoding="utf-8")
    assert src.count("shadow.zero_cost(env)") == 1
    guard = src.index("shadow.zero_cost(env)")
    assert src.index("_append_market_history(state") < guard
    assert guard < src.index("build_prompts_for(\n        state")
    # Et le book du dashboard garde son entrée : le garde collecte via le
    # plan de référence, comme un jour de check-in.
    block = src[guard:guard + 1600]
    assert "_send_agent_note(standing_read)" in block
    assert '"shadow_zero": True' in block
    assert '"cost_usd": 0.0' in block


def test_the_runners_pin_the_2026_08_16_zero_decision():
    """Comme le pin du shadow : la sortie retirera ces lignes dans la
    même PR ; une disparition accidentelle échoue ici. `OI_SHADOW_ZERO=1`
    littéral et inconditionnel — le contrat que health_check greppe."""
    for sh in ("run-daily.sh", "run-intraday.sh", "run-eventcheck.sh"):
        text = (REPO / "deploy" / sh).read_text(encoding="utf-8")
        assert "export OI_SHADOW_ZERO=1" in text, sh


def _repo_with(tmp_path, *, zero: bool, hist_dates=()):
    (tmp_path / "deploy").mkdir(parents=True)
    line = "export OI_SHADOW=1\nexport OI_SHADOW_ZERO=1\n" if zero \
        else "export OI_SHADOW=1\n"
    for sh in ("run-daily.sh", "run-intraday.sh", "run-eventcheck.sh"):
        (tmp_path / "deploy" / sh).write_text(line, encoding="utf-8")
    (tmp_path / "briefs").mkdir()
    (tmp_path / "data").mkdir()
    rows = "".join(json.dumps({"date": d, "asset": "BTC"}) + "\n"
                   for d in hist_dates)
    (tmp_path / "data" / "market_history.jsonl").write_text(
        rows, encoding="utf-8")
    return tmp_path


def test_liveness_changes_instrument_under_zero_not_meaning(tmp_path):
    """Sous le cran zéro, « pas de brief frais » est la décision — mais
    la vitalité ne disparaît pas : market_history est écrite par CHAQUE
    run avant le garde, donc une archive fraîche prouve que le pipeline
    tourne et une archive vieille reste un rouge franc."""
    hc = _hc()
    from datetime import datetime, timezone
    now = int(datetime(2026, 8, 16, 12, 0,
                       tzinfo=timezone.utc).timestamp())
    fresh = _repo_with(tmp_path / "a", zero=True,
                       hist_dates=("2026-08-15", "2026-08-16"))
    ok, why = hc.product_is_alive(now, repo=fresh)
    assert ok is True and "shadow zéro" in why

    stale = _repo_with(tmp_path / "b", zero=True,
                       hist_dates=("2026-08-12",))
    ok, why = hc.product_is_alive(now, repo=stale)
    assert ok is False and "cessé" in why

    empty = _repo_with(tmp_path / "c", zero=True)
    ok, why = hc.product_is_alive(now, repo=empty)
    assert ok is False


def test_without_the_zero_notch_the_brief_tiers_still_rule(tmp_path):
    """Le cran désarmé, product_is_alive garde son exigence d'origine :
    un dépôt sans aucun brief reste rouge — le zéro ne desserre rien
    d'autre que ce qu'il coupe."""
    hc = _hc()
    from datetime import datetime, timezone
    now = int(datetime(2026, 8, 16, 12, 0,
                       tzinfo=timezone.utc).timestamp())
    plain = _repo_with(tmp_path, zero=False,
                       hist_dates=("2026-08-16",))
    ok, why = hc.product_is_alive(now, repo=plain)
    assert ok is False and "shadow zéro" not in why
