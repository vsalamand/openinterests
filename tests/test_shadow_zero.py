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


def test_a_swing_day_under_zero_pays_nothing_and_writes_no_brief(tmp_path):
    """LE COMPORTEMENT, pas le source (constat [Q5] du gate sur la
    première version de ce fichier) : `_run_asset` est exécuté pour de
    vrai, un lundi (jour de brief complet), sous le cran zéro. `client`
    vaut None — toute tentative de génération planterait — et le poster
    lève : le test prouve qu'aucun LLM n'est appelé, qu'aucun brief
    n'est écrit, que rien ne part sur Telegram, et que la ligne de
    métriques porte la décision avec un coût nul. `OI_STATE_PATH` est le
    seam qui rend le run pilotable sans réseau."""
    import importlib.util as ilu
    s = ilu.spec_from_file_location("daily_brief",
                                    REPO / "scripts" / "daily_brief.py")
    db = ilu.module_from_spec(s)
    s.loader.exec_module(db)

    state = {"structure": {"spot_usd": 100.0}, "spot": {"px": 100.0},
             "perps": {"funding": 0.0}}
    state_path = tmp_path / "state.json"
    state_path.write_text(json.dumps(state), encoding="utf-8")
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    sends = []

    def _raise(*a, **kw):
        raise AssertionError("network reached under shadow zero")

    from datetime import datetime, timezone
    monday = int(datetime(2026, 8, 17, 6, 30,
                          tzinfo=timezone.utc).timestamp())
    db._run_asset(
        "BTC", getter=_raise, poster=_raise, client=None,
        telegram_send=lambda *a, **kw: sends.append(a), now_ts=monday,
        env={"OI_SHADOW": "1", "OI_SHADOW_ZERO": "1",
             "OI_STATE_PATH": str(state_path),
             "TELEGRAM_BOT_TOKEN": "tok", "TELEGRAM_CHAT_ID": "c"},
        sleeper=lambda s: None, metrics_path=tmp_path / "metrics.jsonl",
        briefs_dir=briefs, outcomes_path=tmp_path / "outcomes.jsonl",
        cards_path=tmp_path / "cards.jsonl",
        history_path=tmp_path / "history.jsonl",
        token="tok", chat_id="c", date="2026-08-17",
        ts="2026-08-17T06:30Z")
    assert sends == [], "quelque chose est parti sur Telegram"
    assert not list(briefs.glob("*.md")), "un brief a été écrit"
    rows = [json.loads(ln) for ln in
            (tmp_path / "metrics.jsonl").read_text(
                encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["shadow_zero"] is True
    assert rows[0]["cost_usd"] == 0.0
    # et l'archive quotidienne, elle, a bien été écrite AVANT le garde
    assert (tmp_path / "history.jsonl").read_text(encoding="utf-8").strip()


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
