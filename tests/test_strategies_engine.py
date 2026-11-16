"""LOT 2 OF THE ACTIVATION MANDATE (§2.2–§2.3, proofs 1, 4, 5, 7): the document engine on the
recorded close of 7 Oct 12:00 UTC — the identity and fingerprint of the rules on every
recommendation; one per signal; a passed close skipped, a missed one recorded, never caught
up; an unreadable capital base gives none; the reference amount is a dated estimate;
Momentum's v6 keeps its own engine; unknown is never a pass; expiry; and no order path."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import engine, momentum, store
from tests.momentum_register import in_service
from tests.test_strategies_preview import NOW, contexts, oi_at, read
from tests.profile_scene import allocated_at as _allocated_at
from tests.account_scene import mine

H4 = engine.H4
T = "2026-10-09T15:00:00.000Z"


@pytest.fixture
def root(tmp_path):
    store.seed(tmp_path)
    _allocated_at(tmp_path, "500", "2026-10-02T10:00:00.000Z")
    #: MOMENTUM IS JUDGED HERE TOO since lot 1 of the execution mandate: inactive in these scenes (an empty
    #: register, timeframe mandate §5, lot 6), so each judges the strategy it names alone
    return tmp_path


def copy_of_momentum(root, ident="copy", mutate=None):
    """A strategy of its own with Momentum v6's rules: run by the document engine."""
    ed.Editor(root).create(ident, ident.capitalize())
    rules = doc.rules(momentum.version(6))
    if mutate:
        mutate(rules)
    store.edit(root, ident, rules=rules, now=T)
    v = store.save(root, ident, now=T)
    store.activate(root, ident, now=T)
    return v


def run(root, at=NOW):
    return engine.pass_close(root, now_ms=at, read=read, contexts=contexts, oi_at=oi_at)


def test_avax_recommended_with_the_rules_identity_and_a_dated_estimate(root):
    v = copy_of_momentum(root)
    out = run(root)
    assert (out["status"], out["issued"]) == ("done", 1)
    r = engine.recommendations(root)[0]
    assert r["strategy"] == {"id": "copy", "name": "Copy", "version": 1, "sha256": doc.fingerprint(v)}
    assert (r["instrument"], r["direction"], r["network"], r["status"]) == ("AVAX", "long", "mainnet", "open")
    #: the preview's own plan on the same reads (test_strategies_preview): buy limit 11.295, size 13.81
    assert (r["entry"]["worst_entry"], r["risk"]["size"]) == ("11.295", "13.81")
    assert r["risk"]["estimate"] is True and (r["risk"]["base_amount"], r["risk"]["base_set_at"]) == ("500", "2026-10-02T10:00:00.000Z")
    assert out["strategies"] == [{"id": "copy", "version": 1, "sha256": doc.fingerprint(v)}]


def test_one_recommendation_per_signal_a_passed_close_skipped_a_missed_one_recorded(root):
    copy_of_momentum(root)
    run(root)
    assert run(root)["status"] == "skipped"                          # the same close, again
    assert run(root, NOW + 3 * H4)["issued"] == 0                     # the same structure: no second one
    assert [c["status"] for c in engine.closes(root)] == ["done", "missed", "missed", "done"]
    assert len(engine.recommendations(root)) == 1


def test_an_unreadable_capital_base_gives_no_recommendation(root):
    copy_of_momentum(root)
    (mine(root) / "profile.json").write_text("{not json")                 # the Profile's allocated capital unreadable
    out = run(root)
    assert out["issued"] == 0 and out["not_issued"]["copy"]["AVAX"] == "Allocated capital not set"
    _allocated_at(root, "500", "2026-10-02T10:00:00.000Z")
    copy_of_momentum(root, "acct", lambda r: r["risk"].update(capital_base="hyperliquid_account_value"))
    out = run(root, NOW + H4)
    assert out["not_issued"]["acct"]["AVAX"] == "the account value is not read for Mainnet recommendations yet"
    assert not any(r["strategy"]["id"] == "acct" for r in engine.recommendations(root))


def test_momentum_v6_is_judged_by_the_document_engine_like_any_strategy(tmp_path):
    """Execution mandate lot 1, proof 4: no engine of its own — Momentum's v6, active, recommends
    through `pass_close` with v6's identity and the figures its former engine planned (AVAX)."""
    store.seed(tmp_path)
    in_service(tmp_path)                                    # its v6, as production's register begins
    _allocated_at(tmp_path, "500", "2026-10-02T10:00:00.000Z")
    v6 = store.load(tmp_path, momentum.ID, 6)
    out = run(tmp_path)
    assert out["issued"] == 1 and out["strategies"] == [{"id": momentum.ID, "version": 6, "sha256": doc.fingerprint(v6)}]
    [r] = engine.recommendations(tmp_path)
    assert r["strategy"]["id"] == momentum.ID and r["strategy"]["name"] == "Momentum Breakout Swing"
    assert (r["instrument"], r["entry"]["worst_entry"], r["risk"]["size"]) == ("AVAX", "11.295", "13.81")
    assert not hasattr(engine, "OWN_ENGINE")


def test_unknown_is_never_a_pass_and_the_market_is_named(root):
    def only_oi(r):
        from openinterests.research.strategies import composition
        r["selection"]["criteria"] = [{"element": "ctx.oi_vs_72h", "params": {}, "comparison": "rising", "values": []}]
        r["result"] = {"kind": "plan:composed", "template": {}, "composition": dict(composition.DEFAULTS)}
    copy_of_momentum(root, "oionly", only_oi)
    out = run(root)
    assert "DOGE" in out["not_issued"]["oionly"] and not any(r["instrument"] == "DOGE" for r in engine.recommendations(root))


def test_a_recommendation_expires_at_its_validity(root):
    copy_of_momentum(root)
    run(root)
    r = engine.recommendations(root)[0]
    run(root, r["valid_until_ms"] + H4)
    assert engine.recommendations(root)[0]["status"] == "expired"


def test_no_order_path_a_message_is_not_an_order():
    """Proof 7: nothing in the engine imports an order transport, writes an intention or calls
    Hyperliquid's /exchange."""
    import ast
    tree = ast.parse(Path(engine.__file__).read_text())
    imported = {(n.module or "") + "." + a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    for banned in ("hl_transport", "execution", "trader", "intention", "approval", "testnet", "machine"):
        assert not [m for m in imported if banned in m], (banned, imported)
    code = ast.Module(body=tree.body[1:], type_ignores=[])                     # the docstring names what is banned
    literals = [n.value for n in ast.walk(code) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert not [x for x in literals if "/exchange" in x or "intentions.jsonl" in x or "private_key" in x]


def test_the_engine_recommends_what_momentum_s_engine_planned_on_the_recorded_detections(root):
    """Proof 2: Momentum's rules as a document, through the document engine, on the recorded
    rules-v3 detections (those under the v3 template applied from 3 Oct 13:54 UTC): every plan
    the engine issued is recommended with the same entry limit, stop, Target and size, and no
    market is recommended that the engine did not select."""
    from tests.test_strategies_equivalence import C1, EXPECTED, INPUTS, V3_TEMPLATE_FROM, _readings, ev_iso
    checked = 0
    for di, de in zip(INPUTS["detections"], EXPECTED["detections"]):
        if ev_iso(di["decision_ms"]) < V3_TEMPLATE_FROM:
            continue
        d = momentum.version(de["version"])
        sig = di["signal_candle_ms"]
        recs, _why = engine.judge(d, dict(_readings(di, de)), root=root, sizes=INPUTS["sz_decimals"],
                                  daily_full=lambda c: [k for k in C1.get(c, []) if k["t"] + engine.DAY <= sig + H4],
                                  close_ms=sig + H4, issued_at=T)
        got = {r["instrument"]: r for r in recs}
        allowed = {c["coin"] for c in de["candidates"]} | {c for c in de.get("planned_before", [])}
        assert set(got) <= allowed, (de["scan_id"], set(got) - allowed)
        for p in de["plans"]:
            want = EXPECTED["plans"][p]
            r = got[want["instrument"]]
            assert (r["entry"]["worst_entry"], r["stop"], r["target"]["price"], r["risk"]["size"]) == (
                want["buy_limit"], want["initial_stop"], want["target"]["price"], want["size_ref"]), (de["scan_id"], p)
            checked += 1
    assert checked >= 15


def test_the_engine_script_refuses_a_key_and_runs_one_pass(root):
    import importlib.util
    spec = importlib.util.spec_from_file_location("se", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "strategies_engine.py")
    se = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(se)
    assert se.main([], {"OI_MOMENTUM_DIR": str(root), "HL_PRIVATE_KEY": "x"}) == 2       # a key: refused
    copy_of_momentum(root)
    assert se.main([], {"OI_MOMENTUM_DIR": str(root)}, clock=lambda: NOW / 1000, read=read, contexts=contexts,
                   oi_at=oi_at, pacer=object()) == 0
    assert len(engine.recommendations(root)) == 1
