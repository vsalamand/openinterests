"""THE ADMIN JOURNEY OF CONTRACT MVP 2 §1 — and the catalogue the user reads.

Create in the form, tune one parameter and see the preview change, save the
next version, be refused activation without a backtest summary, fill it,
activate, ask for a demonstration, suspend. Every POST needs the process
token; a request whose Host is not the loopback is refused.
"""
from __future__ import annotations

from openinterests.research.paper import dashboard
from openinterests.research.paper.market import Market
from openinterests.specialists import store
from openinterests.specialists.admin import Admin, handler_for
from tests.test_specialist_demo import MAINTENANT
from tests.test_specialist_pilot import DECISION, DEFAUTS, Marche, Scene
from tests.test_specialist_store import DOSSIER


def _admin(tmp_path):
    marche = Marche(lambda: MAINTENANT)
    return Admin(agents_dir=tmp_path / "agents", paper_dir=tmp_path / "paper",
                 market=Market(post=marche.post, clock=lambda: MAINTENANT),
                 clock=lambda: MAINTENANT)


def _form(admin, **champs):
    form = {"t": [admin.token]}
    for k, v in champs.items():
        form[k] = v if isinstance(v, list) else [v]
    return form


def _params(**autres):
    return {f"p_{k}": v for k, v in {**DEFAUTS, **autres}.items()}


def test_the_admin_creates_tunes_previews_activates_demonstrates_and_suspends(tmp_path):
    admin = _admin(tmp_path)
    assert "No specialist yet." in admin.get("/", {})[1]
    #: a form without the process token changes nothing
    assert admin.post("/new", {}, {"agent_id": ["value-btc"]})[0] == 403
    statut, cible = admin.post("/new", {}, _form(
        admin, agent_id="value-btc", name="Value pullback · BTC",
        family="value-pullback", u="BTC", **_params()))
    assert (statut, cible) == (303, "/agent/value-btc")

    page = admin.get("/agent/value-btc", {})[1]
    assert "Latest setup it would have sent" in page and "PREVIEW · setup at" in page
    assert "Yesterday's value: 99 000 – 101 000" in page
    assert "no backtest summary" in page

    #: one parameter changed: the preview changes before anything is saved
    essai = admin.post("/agent/value-btc/preview", {}, _form(
        admin, u="BTC", **_params(accept_bars="7")))[1]
    assert "No setup in the candles served." in essai
    assert "Save as a new version" in essai
    assert store.versions(tmp_path / "agents", "value-btc")[-1]["version"] == 1
    assert admin.post("/agent/value-btc/save", {}, _form(
        admin, u="BTC", **_params(accept_bars="7")))[1] == "/agent/value-btc?v=2"

    refus = admin.post("/agent/value-btc/activate", {"v": ["1"]}, _form(admin))
    assert refus[0] == 400 and "no backtest summary" in refus[1]
    assert admin.post("/agent/value-btc/dossier", {"v": ["1"]},
                      _form(admin, **DOSSIER))[0] == 303
    assert admin.post("/agent/value-btc/activate", {"v": ["1"]}, _form(admin))[0] == 303
    suivi = store.followed(tmp_path / "agents")
    assert (suivi["version"], suivi["status"]) == (1, "active")

    rendu = admin.post("/agent/value-btc/demo", {"v": ["1"]}, _form(admin))
    assert rendu[0] == 200 and "Demonstration requested" in rendu[1]
    assert (tmp_path / "paper" / "demo" / "request.json").exists()

    assert admin.post("/suspend", {}, _form(admin))[0] == 303
    assert store.followed(tmp_path / "agents")["status"] == "suspended"


def test_a_refused_creation_keeps_the_form_and_names_why(tmp_path):
    admin = _admin(tmp_path)
    statut, page = admin.post("/new", {}, _form(
        admin, agent_id="value-btc", name="Value", family="value-pullback",
        u="BTC", **_params(target_r="9")))
    assert statut == 400 and "outside" in page and 'value="value-btc"' in page
    assert store.agents(tmp_path / "agents") == []


def test_a_request_that_is_not_for_the_loopback_is_refused(tmp_path):
    """The Host check, on the handler itself: the suite's network stays sealed."""
    Handler = handler_for(_admin(tmp_path))
    for hote, local in (("127.0.0.1:8788", True), ("localhost:8788", True),
                        ("evil.example", False), ("", False),
                        ("localhost.evil.example:8788", False)):
        requete = Handler.__new__(Handler)
        requete.headers = {"Host": hote}
        assert requete._local() is local, hote


def test_the_catalogue_names_the_specialist_and_its_two_counters(tmp_path):
    scene = Scene(tmp_path)
    scene.at(DECISION + 70)
    scene.t = DECISION + 240
    scene.approve()
    snap = scene.at(DECISION + 300)
    ctx = dashboard.context(rendered=DECISION + 300, driver_sha="x")
    page = dashboard.render(snap, ctx)["catalogue.html"]
    assert "Value pullback · BTC" in page and "Waits until the market accepts" in page
    lignes = page.split("Recommendations issued")[1]
    assert ">1<" in lignes.split("Trades executed after a decision")[0]
    assert ">1<" in lignes.split("Trades executed after a decision")[1][:200]
    assert "paper" not in page.lower()
    #: reachable from Positions even while a trade is followed
    assert snap["positions"] and 'href="catalogue.html"' in dashboard.render(
        snap, ctx)["index.html"]
    scene.close()
