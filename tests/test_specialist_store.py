"""The agent store: versions never rewritten, a dossier bound to its version,
activation refused without one, one followed specialist."""
from __future__ import annotations

import json

import pytest

from openinterests.specialists import families, store as S
from openinterests.specialists import value_pullback as VP
from openinterests.specialists.family import RECOMPUTED

T = 1_790_000_000
DEFAUTS = {p.name: p.default for p in VP.PARAMS}
DOSSIER = {"symbol": "HYPERLIQUID:BTCUSDC.P", "period": "2026-07-02 → 2026-09-20",
           "commission": "0.045 % per side", "slippage": "0",
           "fill_setting": "next tick after close", "trades": "41",
           "hit_rate_pct": "39.0", "avg_r": "0.12", "worst_streak": "6",
           "script_fingerprint": "sha256:ab12"}


def _creer(root, **autres):
    reglages = {"agent_id": "value-btc", "name": "Value pullback · BTC",
                "family": "value-pullback", "universe": ["BTC"],
                "params": DEFAUTS, "now": T, **autres}
    return S.create(root, **reglages)


def test_create_writes_the_identity_and_version_one(tmp_path):
    v = _creer(tmp_path)
    assert v["version"] == 1 and v["family_version"] == VP.VERSION
    assert v["sha"] == S.version_sha(v)
    assert S.agent(tmp_path, "value-btc")["name"] == "Value pullback · BTC"
    assert [x["version"] for x in S.versions(tmp_path, "value-btc")] == [1]


@pytest.mark.parametrize("autres, motif", [
    ({"agent_id": "Value"}, "lowercase"),
    ({"agent_id": "ema"}, "reserved"),
    ({"family": "nothing"}, "no family"),
    ({"universe": ["ETH"]}, "not supported yet"),
    ({"params": {**DEFAUTS, "target_r": "9"}}, "outside"),
    ({"name": " "}, "needs a name"),
])
def test_create_refuses_before_writing_anything(tmp_path, autres, motif):
    with pytest.raises(S.StoreRefusal, match=motif):
        _creer(tmp_path, **autres)
    assert not list(tmp_path.rglob("*.json"))


def test_a_change_writes_the_next_version_and_identical_settings_do_not(tmp_path):
    _creer(tmp_path)
    assert S.save(tmp_path, "value-btc", universe=["BTC"], params=DEFAUTS,
                  now=T + 1)["version"] == 1
    v2 = S.save(tmp_path, "value-btc", universe=["BTC"],
                params={**DEFAUTS, "accept_bars": "4"}, now=T + 2)
    assert v2["version"] == 2 and v2["params"]["accept_bars"] == "4"
    assert S.load(tmp_path, "value-btc", 1)["params"]["accept_bars"] == "3"
    with pytest.raises(S.StoreRefusal, match="never rewritten"):
        S._write(tmp_path / "value-btc" / "v1.json", {}, new=True)


def test_activation_needs_a_dossier_bound_to_that_very_version(tmp_path):
    _creer(tmp_path)
    assert "no backtest summary" in S.activation_refusal(tmp_path, "value-btc", 1)
    with pytest.raises(S.StoreRefusal, match="fill_setting: one of"):
        S.set_dossier(tmp_path, "value-btc", 1, {**DOSSIER, "fill_setting": "magic"}, now=T)
    S.set_dossier(tmp_path, "value-btc", 1, DOSSIER, now=T)
    assert S.activation_refusal(tmp_path, "value-btc", 1) is None
    #: version 2 inherits nothing: its dossier is empty until typed
    S.save(tmp_path, "value-btc", universe=["BTC"],
           params={**DEFAUTS, "target_r": "2.5"}, now=T + 5)
    assert "no backtest summary" in S.activation_refusal(tmp_path, "value-btc", 2)
    #: a version file edited by hand no longer matches its sha
    chemin = tmp_path / "value-btc" / "v1.json"
    v1 = json.loads(chemin.read_text())
    v1["params"]["target_r"] = "3"
    chemin.write_text(json.dumps(v1))
    assert S.dossier(tmp_path, "value-btc", 1) is None
    assert "does not match its own sha" in S.activation_refusal(tmp_path, "value-btc", 1)


def test_a_family_with_a_recomputed_exit_cannot_be_activated(tmp_path, monkeypatch):
    _creer(tmp_path)
    S.set_dossier(tmp_path, "value-btc", 1, DOSSIER, now=T)
    monkeypatch.setattr(VP, "EXITS", {**VP.EXITS, "stop": RECOMPUTED})
    assert "recomputed" in S.activation_refusal(tmp_path, "value-btc", 1)
    assert families.activation_refusal(VP) is not None


def test_activate_then_suspend_is_what_the_pilot_follows(tmp_path):
    assert S.followed(tmp_path) is None
    _creer(tmp_path)
    S.set_dossier(tmp_path, "value-btc", 1, DOSSIER, now=T)
    S.activate(tmp_path, "value-btc", 1, now=T + 10)
    suivi = S.followed(tmp_path)
    assert (suivi["kind"], suivi["strategy"], suivi["version"], suivi["status"]) == (
        "agent", "value-btc", 1, "active")
    assert suivi["params"] == DEFAUTS and suivi["version_sha"] == S.load(
        tmp_path, "value-btc", 1)["sha"]
    S.suspend(tmp_path, now=T + 20)
    assert S.followed(tmp_path)["status"] == "suspended"
    with pytest.raises(S.StoreRefusal, match="no backtest summary"):
        S.save(tmp_path, "value-btc", universe=["BTC"],
               params={**DEFAUTS, "max_bars": "12"}, now=T + 30)
        S.activate(tmp_path, "value-btc", 2, now=T + 31)
