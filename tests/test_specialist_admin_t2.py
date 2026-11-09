"""The admin journey of mandate MVP 2 T2, Results 1 and 2 (before the replay).

Two Range Reclaim agents are created without code; `min_ratio` 1.5 → 2 is
previewed on the SAME example before saving — the 20 Apr 2026 04:00 UTC
card (target/risk 1.52) at v1, the silence and its reason at the trial
values — then saved as version 2.
"""
from __future__ import annotations

from openinterests.specialists import range_reclaim as RR
from openinterests.specialists import store
from openinterests.specialists.admin import Admin

EX = RR.EXAMPLES["card"]
DEFAUTS = {p.name: p.default for p in RR.PARAMS}


class Lecteur:
    """The market reader, answering with the recorded example's candles."""

    def candles(self, now, lookback):
        return {"closed": EX["candles"], "current_open": None, "t_read": now,
                "source": "fixture"}


def _admin(tmp_path):
    return Admin(agents_dir=tmp_path / "agents", paper_dir=tmp_path / "paper",
                 market=Lecteur(), clock=lambda: EX["decision_ts"] + 1800)


def _form(admin, **champs):
    form = {"t": [admin.token]}
    for k, v in champs.items():
        form[k] = v if isinstance(v, list) else [v]
    return form


def _p(**autres):
    return {f"p_{k}": v for k, v in {**DEFAUTS, **autres}.items()}


def test_two_range_reclaim_agents_are_created_without_code(tmp_path):
    admin = _admin(tmp_path)
    formulaire = admin.get("/new", {"family": ["range-reclaim"]})[1]
    for p in RR.PARAMS:
        assert f'name="p_{p.name}"' in formulaire and p.help[:30].replace("'", "&#x27;") in formulaire
    assert 'name="p_accept_bars"' not in formulaire
    assert admin.post("/new", {}, _form(admin, family="range-reclaim", agent_id="range-btc",
                                        name="Range Reclaim · BTC", u="BTC", **_p()))[0] == 303
    assert admin.post("/new", {}, _form(admin, family="range-reclaim", agent_id="range-btc-wide",
                                        name="Range Reclaim · BTC wide stop", u="BTC",
                                        **_p(stop_buffer_atr="0.3")))[0] == 303
    agents = {a["agent_id"]: a for a in store.agents(tmp_path / "agents")}
    assert set(agents) == {"range-btc", "range-btc-wide"}
    assert all(a["family"] == "range-reclaim" for a in agents.values())
    un, deux = (store.load(tmp_path / "agents", k, 1) for k in ("range-btc", "range-btc-wide"))
    assert un["params"]["stop_buffer_atr"] == "0.1" and deux["params"]["stop_buffer_atr"] == "0.3"
    for k in agents:
        page = admin.get(f"/agent/{k}", {})[1]
        assert "The rule of v1" in page and "The same example" in page


def test_a_change_is_seen_on_the_same_example_before_it_is_saved(tmp_path):
    admin = _admin(tmp_path)
    admin.post("/new", {}, _form(admin, family="range-reclaim", agent_id="range-btc",
                                 name="Range Reclaim · BTC", u="BTC", **_p()))
    essai = admin.post("/agent/range-btc/preview", {}, _form(admin, u="BTC",
                                                             **_p(min_ratio="2")))[1]
    assert "The rule with these settings" in essai
    assert "less than 2 × the risk" in essai
    v1, reste = essai.split("<h3>v1 as saved</h3>")[1].split("<h3>These settings</h3>")
    assert "TO APPROVE" in v1 and "Ratio     1.52" in v1
    essais = reste.split("</div></div>")[0]
    assert "<b>Silent</b>" in essais and "minimum target/risk (target/risk 1.52)" in essais
    assert "20 Apr 2026, the 4h candle closing 04:00 UTC" in essai
    #: nothing is saved by a preview
    assert [v["version"] for v in store.versions(tmp_path / "agents", "range-btc")] == [1]
    cible = admin.post("/agent/range-btc/save", {}, _form(admin, u="BTC", **_p(min_ratio="2")))[1]
    assert cible == "/agent/range-btc?v=2"
    v2 = store.load(tmp_path / "agents", "range-btc", 2)
    assert v2["params"]["min_ratio"] == "2"
    page = admin.get("/agent/range-btc", {"v": ["2"]})[1]
    assert "The rule of v2" in page and "<b>Silent</b>" in page
