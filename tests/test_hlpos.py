"""L'archive de positioning Hyperliquid — et ses cinq façons de mentir.

La venue sert `openInterest` et `funding` en INSTANTANÉ seulement.
`t6/t7/t8` lisent une VARIATION, donc sans archive ces trois familles
restent éteintes pour toujours sur six books — 18 couples sur 104.

Les tests portent tous sur les modes de défaillance SILENCIEUX soumis
au siège CTO, parce qu'une archive qui se trompe ne lève rien : elle
sert un chiffre, et les détecteurs tournent dessus.
"""
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.intraday import hlpos          # noqa: E402

spec = importlib.util.spec_from_file_location(
    "hlflow_ws", REPO / "deploy" / "hlflow_ws.py")
ws = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ws)

T = 1_786_650_000
KNOWN = {"xyz:GOLD", "xyz:SILVER", "HYPE"}


def _payload(names, ois, fundings=None):
    fundings = fundings or [0.0001] * len(names)
    return [{"universe": [{"name": n} for n in names]},
            [{"openInterest": str(o), "funding": str(f)}
             for o, f in zip(ois, fundings)]]


def test_universe_drift_cannot_write_gold_under_oil():
    """LE MODE LE PLUS VICIEUX. L'API apparie par INDEX : `ctxs[i]` va
    avec `universe[i]`. Un book INSÉRÉ par le dex décale tout ce qui
    suit, et on écrirait l'open interest de l'or sous le nom de
    l'argent — sans erreur, sans bruit, avec les détecteurs qui
    tournent dessus."""
    before = hlpos.pair_by_name(
        _payload(["GOLD", "SILVER"], [100.0, 200.0]), KNOWN, "xyz")
    assert before == [{"book": "xyz:GOLD", "oi": 100.0, "funding": 0.0001},
                      {"book": "xyz:SILVER", "oi": 200.0, "funding": 0.0001}]
    # Le dex insère un book INCONNU en tête. Un appariement par index
    # aurait donné GOLD=999 et SILVER=100.
    after = hlpos.pair_by_name(
        _payload(["PLATINUM", "GOLD", "SILVER"], [999.0, 100.0, 200.0]),
        KNOWN, "xyz")
    assert after == before


def test_an_unknown_book_is_ignored_not_guessed():
    assert hlpos.pair_by_name(
        _payload(["DOESNOTEXIST"], [1.0]), KNOWN, "xyz") == []


def test_desynchronised_arrays_stop_rather_than_pair_at_random():
    payload = [{"universe": [{"name": "GOLD"}, {"name": "SILVER"}]},
               [{"openInterest": "100"}]]          # un seul ctx pour deux
    got = hlpos.pair_by_name(payload, KNOWN, "xyz")
    assert got == [{"book": "xyz:GOLD", "oi": 100.0, "funding": None}]


def test_a_row_without_open_interest_is_dropped():
    payload = [{"universe": [{"name": "GOLD"}]}, [{"funding": "0.001"}]]
    assert hlpos.pair_by_name(payload, KNOWN, "xyz") == []


def test_a_gap_is_refused_rather_than_interpolated():
    """`_flow_fn` lit `past_oi[-1]` contre `past_oi[-13]`. Si ce 13e
    point est en réalité à une heure et non à une heure moins cinq, la
    variation calculée est FABRIQUÉE et rien dans la donnée ne le dit."""
    rows = [{"t": T - 3600, "oi_btc": 10.0},        # avant le trou
            {"t": T - 3000, "oi_btc": 11.0},
            # trou de 40 minutes
            {"t": T - 600, "oi_btc": 12.0},
            {"t": T - 300, "oi_btc": 13.0},
            {"t": T, "oi_btc": 14.0}]
    got = hlpos.usable_window(rows, T, 7 * 86400)
    assert [r["t"] for r in got] == [T - 600, T - 300, T]


def test_a_continuous_series_is_kept_whole():
    rows = [{"t": T - 900, "oi_btc": 1.0}, {"t": T - 600, "oi_btc": 2.0},
            {"t": T - 300, "oi_btc": 3.0}, {"t": T, "oi_btc": 4.0}]
    assert hlpos.usable_window(rows, T, 7 * 86400) == rows


def test_one_step_missing_is_tolerated_two_are_not():
    """Un instantané manqué est du bruit ; trois de suite est une panne.
    La limite est déclarée, pas devinée."""
    one = [{"t": T - 600, "oi_btc": 1.0}, {"t": T, "oi_btc": 2.0}]
    assert len(hlpos.usable_window(one, T, 86400)) == 2
    three = [{"t": T - 1200, "oi_btc": 1.0}, {"t": T, "oi_btc": 2.0}]
    assert len(hlpos.usable_window(three, T, 86400)) == 1


def test_the_same_five_minute_step_is_never_written_twice(tmp_path):
    """Un `--once` rejoué — un cron qui double-tire, une reprise — ne
    doit pas inventer un second point sur le même instant."""
    row = {"oi": 42.0, "funding": 0.0002}
    assert hlpos.append("xyz:GOLD", row, T, tmp_path) is True
    assert hlpos.append("xyz:GOLD", row, T + 10, tmp_path) is False
    assert len(hlpos.load("xyz:GOLD", tmp_path)) == 1
    assert ":" not in hlpos.path_for("xyz:GOLD", tmp_path).name


def test_prune_rewrites_atomically(tmp_path):
    for i in range(5):
        hlpos.append("HYPE", {"oi": float(i), "funding": None},
                     T + i * hlpos.SPAN, tmp_path)
    assert hlpos.prune("HYPE", T + 3 * hlpos.SPAN, tmp_path) == 2
    assert [r["oi_btc"] for r in hlpos.load("HYPE", tmp_path)] == [3.0, 4.0]


def test_the_aggregator_kept_its_single_job():
    """LE POINT DU SIÈGE CTO, en une assertion. Ma première version
    faisait l'appel réseau DANS l'agrégateur du WAL. Les deux voix ont
    convergé contre : le danger n'est pas que l'appel ÉCHOUE, c'est
    qu'il soit LENT — un dex qui répond en 90 secondes ne lève rien, il
    RETARDE le repli du WAL, seule donnée qu'on ne peut pas reprendre."""
    assert not hasattr(ws, "archive_positioning")
    src = (REPO / "deploy" / "hlflow_ws.py").read_text(encoding="utf-8")
    assert "hlpos" not in src
    # et le cron lance bien DEUX scripts, sous DEUX verrous distincts.
    inst = (REPO / "deploy" / "hlflow-install.sh").read_text(encoding="utf-8")
    assert "hlpos_cron.py" in inst
    assert "oi-hlpos.lock" in inst and "oi-hlagg.lock" in inst


def test_a_dead_dex_is_announced_never_silent(tmp_path, capsys):
    """Une série vide se lirait comme « pas de crowding », donc comme
    une preuve CONTRE le setup : l'inversion faux-négatif R-05."""
    import importlib.util as ilu
    s = ilu.spec_from_file_location(
        "hlpos_cron", REPO / "deploy" / "hlpos_cron.py")
    cron = ilu.module_from_spec(s)
    s.loader.exec_module(cron)

    def boom(_url, _body):
        raise RuntimeError("dex down")

    rep = cron.snapshot(T, poster=boom, data_dir=tmp_path)
    assert rep["written"] == 0 and rep["dex_failed"]
    assert "unavailable" in capsys.readouterr().out


def test_the_archive_reaches_the_scan_with_the_keys_it_expects(tmp_path,
                                                               monkeypatch):
    """Le défaut de jumeau : l'adaptateur Binance nomme le funding `fr`
    et `_flow_fn` lit `settled[-1]["fr"]`. Un second producteur qui
    écrirait `rate` lèverait un KeyError en production, sur les seuls
    instruments concernés.

    CONSTAT DU GATE : la version précédente lisait le TEXTE SOURCE de
    `intraday_scan.py`. Elle serait restée verte sur du code mort,
    dupliqué ailleurs avec la mauvaise clé, ou jamais atteint. On
    APPELLE, et on regarde ce qui sort.
    """
    import importlib.util as ilu
    s = ilu.spec_from_file_location(
        "intraday_scan", REPO / "scripts" / "intraday_scan.py")
    scan = ilu.module_from_spec(s)
    s.loader.exec_module(scan)
    monkeypatch.setattr(scan, "CACHE_DIR", tmp_path)
    for i in range(3):
        hlpos.append("xyz:GOLD", {"oi": 10.0 + i, "funding": 0.0003},
                     T + i * hlpos.SPAN, tmp_path)
    now = T + 3 * hlpos.SPAN
    oi = scan.refresh_oi("xyz:GOLD", now)
    fund = scan.refresh_funding("xyz:GOLD", now)
    assert oi and set(oi[0]) == {"t", "oi_btc"}, oi
    assert fund and set(fund[0]) == {"t", "fr"}, fund
    # et la clé est bien celle que le consommateur lit
    assert fund[-1]["fr"] == 0.0003


def test_a_truncated_window_is_a_flag_not_a_silence():
    """LA SIXIÈME DÉFAILLANCE, nommée par le siège CTO et que je n'avais
    pas vue : `usable_window` coupe proprement sur un trou, mais une
    série ramenée à trois points laisse `_flow_fn` ne RIEN calculer — et
    un axe non calculé se lit exactement comme un axe calculé à zéro."""
    full = [{"t": T - i * hlpos.SPAN, "oi_btc": 1.0}
            for i in range(hlpos.NEED_STEPS)][::-1]
    assert hlpos.is_usable(full, T) is True
    # Le même historique, coupé par un trou juste avant le 13e point.
    holed = full[-3:]
    holed.insert(0, {"t": T - 4000, "oi_btc": 1.0})
    assert hlpos.is_usable(holed, T) is False


def test_the_scan_gate_refuses_a_holed_series(tmp_path):
    import importlib.util as ilu
    spec2 = ilu.spec_from_file_location(
        "intraday_scan", REPO / "scripts" / "intraday_scan.py")
    scan = ilu.module_from_spec(spec2)
    spec2.loader.exec_module(scan)
    # Série présente mais trouée : la famille est sautée ET comptée.
    st = {"oi_series": [{"t": T, "oi_btc": 1.0}],
          "funding_series": [{"t": T, "fr": 0.0}], "oi_holed": True}
    assert scan.axis_gate("t7_crowded", "xyz:GOLD", [], st) == "no_positioning"
    st["oi_holed"] = False
    assert scan.axis_gate("t7_crowded", "xyz:GOLD", [], st) is None


def test_two_consecutive_dex_failures_raise_an_alert(tmp_path, capsys):
    """« Modes silencieux non couverts » (siège CTO, 3/5). Un échec est
    un réseau, deux est une panne — et le compteur vit sur le disque,
    sinon chaque tir de cron repart à zéro et l'alerte n'arrive jamais."""
    import importlib.util as ilu
    spec3 = ilu.spec_from_file_location(
        "hlpos_cron", REPO / "deploy" / "hlpos_cron.py")
    cron = ilu.module_from_spec(spec3)
    spec3.loader.exec_module(cron)

    def dead(_url, _body):
        raise RuntimeError("dex down")

    first = cron.snapshot(T, poster=dead, data_dir=tmp_path, out=lambda _s: None)
    assert first["alerts"] == []
    second = cron.snapshot(T, poster=dead, data_dir=tmp_path,
                           out=lambda _s: None)
    assert second["alerts"], "two consecutive failures must alert"
    # CONSTAT DU GATE : la ligne précédente était
    # `assert cron.main.__doc__ is None or True` — trivialement vraie,
    # le motif « vert par absence » réécrit dans le fichier voisin de
    # celui dont le docstring le dénonce. Le compteur PERSISTÉ est ce
    # qui compte : en mémoire il repartirait à zéro à chaque tir de
    # cron et l'alerte n'arriverait jamais.
    state = json.loads((tmp_path / "hlpos_state.json").read_text())
    assert state["fail_xyz"] == 2, state


def test_a_declared_book_the_dex_stops_serving_is_an_alert(tmp_path):
    import importlib.util as ilu
    spec4 = ilu.spec_from_file_location(
        "hlpos_cron", REPO / "deploy" / "hlpos_cron.py")
    cron = ilu.module_from_spec(spec4)
    spec4.loader.exec_module(cron)

    def partial(_url, body):
        if body.get("dex") == "xyz":
            return _payload(["GOLD"], [1.0])      # SILVER et les autres absents
        return _payload(["HYPE"], [1.0])

    rep = cron.snapshot(T, poster=partial, data_dir=tmp_path,
                        out=lambda _s: None)
    assert any("ne sert pas" in a for a in rep["alerts"]), rep


def _hc():
    import importlib.util as ilu
    s = ilu.spec_from_file_location(
        "health_check", REPO / "deploy" / "health_check.py")
    m = ilu.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_a_positioning_alert_has_a_READER(tmp_path):
    """CONSTAT [Q3] DU GATE : les alertes n'étaient qu'un `print` dans
    cron.log — « exactement la classe de défaut muet du 13 août : une
    erreur écrite dans un log que personne ne relit n'est pas une
    alerte ». Voici le lecteur, et il échoue quand une alerte traîne."""
    hc = _hc()
    (tmp_path / "hlpos_state.json").write_text(json.dumps(
        {"alerts": ["ALERTE hlpos: dex xyz ne sert pas xyz:GOLD"],
         "alerts_at": T, "last_run": T}), encoding="utf-8")
    ok, why = hc.hlpos_alerts(T + 60, data_dir=tmp_path)
    assert ok is False and "ne sert pas" in why


def test_an_old_alert_stops_shouting(tmp_path):
    """Une alerte qui ne s'éteint jamais devient un mur de bruit qu'on
    apprend à ignorer — ce qui la ramène au point de départ."""
    hc = _hc()
    (tmp_path / "hlpos_state.json").write_text(json.dumps(
        {"alerts": ["vieille"], "alerts_at": T,
         "last_run": T + 7 * 3600}), encoding="utf-8")
    ok, why = hc.hlpos_alerts(T + 7 * 3600, data_dir=tmp_path)
    assert ok is True and "stale" in why


def test_a_clean_run_clears_the_alert(tmp_path):
    hc = _hc()
    (tmp_path / "hlpos_state.json").write_text(
        json.dumps({"alerts": [], "last_run": T}), encoding="utf-8")
    assert hc.hlpos_alerts(T, data_dir=tmp_path)[0] is True
    # cold start
    assert hc.hlpos_alerts(T, data_dir=tmp_path / "nope")[0] is True


def test_the_snapshot_persists_its_alerts_for_that_reader(tmp_path):
    """Le lecteur ne vaut que si l'écrivain écrit. Bout en bout."""
    import importlib.util as ilu
    s = ilu.spec_from_file_location(
        "hlpos_cron", REPO / "deploy" / "hlpos_cron.py")
    cron = ilu.module_from_spec(s)
    s.loader.exec_module(cron)

    def partial(_url, body):
        if body.get("dex") == "xyz":
            return _payload(["GOLD"], [1.0])
        return _payload(["HYPE"], [1.0])

    cron.snapshot(T, poster=partial, data_dir=tmp_path, out=lambda _s: None)
    hc = _hc()
    ok, why = hc.hlpos_alerts(T + 60, data_dir=tmp_path)
    assert ok is False and "ne sert pas" in why


def test_a_degraded_run_is_neither_ok_nor_dead():
    """CONSTAT [Q1/Q3] : `0 if dex_ok else 1` restait VERT dès qu'un dex
    répondait, même avec un book disparu. Un statut qui ne peut jamais
    dire « dégradé » ne dira jamais rien."""
    import importlib.util as ilu
    s = ilu.spec_from_file_location(
        "hlpos_cron", REPO / "deploy" / "hlpos_cron.py")
    cron = ilu.module_from_spec(s)
    s.loader.exec_module(cron)
    assert (cron.EXIT_OK, cron.EXIT_DEAD, cron.EXIT_DEGRADED) == (0, 1, 2)


def test_the_deploy_channel_carries_the_positioning_files():
    """CONSTAT [Q4] : la liste de checkout omettait `hlpos_cron.py` et
    `hlpos.py`, donc ce canal ne pouvait livrer AUCUN correctif à
    l'instantané — alors que cette donnée est justement celle qu'on ne
    peut pas reprendre."""
    sh = (REPO / "deploy" / "restart-hlflow.sh").read_text(encoding="utf-8")
    checked = sh.split("git checkout --quiet FETCH_HEAD --", 1)[1] \
                .split("||", 1)[0]
    for path in ("deploy/hlpos_cron.py",
                 "src/openinterests/intraday/hlpos.py"):
        assert path in checked, path


def test_a_stopped_cron_is_caught_even_with_no_alert(tmp_path):
    """CONSTAT [Q1] DU GATE : lire `alerts` sans lire `last_run` ne voit
    pas un script MORT — il n'écrit simplement plus d'alertes. Un
    `hlpos_cron.py` qui ne tire jamais (ImportError, venv cassé, flock
    coincé) était vert partout, sur une archive qui ne peut pas être
    reprise. « Exactement la classe de l'agrégateur du 13 août. »"""
    hc = _hc()
    (tmp_path / "hlpos_state.json").write_text(
        json.dumps({"alerts": [], "last_run": T}), encoding="utf-8")
    ok, why = hc.hlpos_alerts(T + 25 * 60, data_dir=tmp_path)
    assert ok is False and "has not run" in why
    # et un tir récent reste vert
    assert hc.hlpos_alerts(T + 5 * 60, data_dir=tmp_path)[0] is True


def test_main_returns_DEGRADED_when_alerts_exist(monkeypatch):
    """CONSTAT [Q5] : `check("EXIT_DEGRADED" in cron_src)` prouvait que
    la constante EXISTE, pas qu'elle soit atteignable — un `main()`
    réécrit en 0/1 l'aurait laissée verte. On appelle."""
    import importlib.util as ilu
    s = ilu.spec_from_file_location(
        "hlpos_cron", REPO / "deploy" / "hlpos_cron.py")
    cron = ilu.module_from_spec(s)
    s.loader.exec_module(cron)
    monkeypatch.setattr(cron, "snapshot",
                        lambda *_a, **_k: {"dex_ok": ["xyz"],
                                           "alerts": ["un book a disparu"]})
    assert cron.main() == cron.EXIT_DEGRADED
    monkeypatch.setattr(cron, "snapshot",
                        lambda *_a, **_k: {"dex_ok": ["xyz"], "alerts": []})
    assert cron.main() == cron.EXIT_OK
    monkeypatch.setattr(cron, "snapshot",
                        lambda *_a, **_k: {"dex_ok": [], "alerts": []})
    assert cron.main() == cron.EXIT_DEAD


def test_the_deploy_carries_what_hlpos_cron_imports():
    """CONSTAT [Q4] : `hlpos_cron.py` importe `instruments` (VENUE_OF
    définit les books déclarés). Sans lui dans le checkout, un hlpos.py
    neuf dépendant d'un instruments.py neuf planterait toutes les 5
    minutes — et, combiné au constat [Q1], en silence."""
    sh = (REPO / "deploy" / "restart-hlflow.sh").read_text(encoding="utf-8")
    checked = sh.split("git checkout --quiet FETCH_HEAD --", 1)[1] \
                .split("||", 1)[0]
    src = (REPO / "deploy" / "hlpos_cron.py").read_text(encoding="utf-8")
    for mod in ("hlpos", "instruments"):
        assert f"import {mod}" in src
        assert f"src/openinterests/intraday/{mod}.py" in checked, mod


def test_the_FULLY_SUCCESSFUL_snapshot_is_exercised_end_to_end(tmp_path):
    """CONSTAT [Q1] DU GATE : aucun test n'appelait `snapshot()` avec un
    poster ENTIÈREMENT réussi. Tous utilisaient un échec total ou
    partiel — donc le chemin NOMINAL, celui qui doit écrire les fichiers
    et rafraîchir `last_run` sans alerte, n'était jamais exercé. Un bug
    qui casserait l'écriture uniquement dans le cas de succès total
    n'aurait été vu par personne : la classe de défaut muet du 13 août,
    dans le module écrit pour la fermer."""
    import importlib.util as ilu
    s = ilu.spec_from_file_location(
        "hlpos_cron", REPO / "deploy" / "hlpos_cron.py")
    cron = ilu.module_from_spec(s)
    s.loader.exec_module(cron)

    from openinterests.intraday import instruments
    known = [n for n, v in instruments.VENUE_OF.items()
             if v == "hyperliquid"]

    def perfect(_url, body):
        dex = body.get("dex", "")
        books = [b for b in known
                 if (b.split(":", 1)[0] if ":" in b else "") == dex]
        names = [b.split(":", 1)[1] if ":" in b else b for b in books]
        return _payload(names, [100.0 + i for i in range(len(names))])

    rep = cron.snapshot(T, poster=perfect, data_dir=tmp_path,
                        out=lambda _s: None)
    assert rep["alerts"] == [], rep          # rien ne manque
    assert rep["dex_failed"] == [], rep
    assert rep["written"] == len(known), rep  # CHAQUE book a une ligne
    # l'archive porte vraiment la donnée
    for book in known:
        rows = hlpos.load(book, tmp_path)
        assert rows and rows[-1]["t"] == (T // hlpos.SPAN) * hlpos.SPAN, book
    # et `last_run` est rafraîchi, sinon le lecteur de fraîcheur crie
    st = json.loads((tmp_path / "hlpos_state.json").read_text())
    assert st["last_run"] == T
    assert cron.main.__module__                       # module importable
    hc = _hc()
    assert hc.hlpos_alerts(T + 60, data_dir=tmp_path)[0] is True


def test_a_cron_that_never_started_is_red_on_a_live_box(tmp_path):
    """CONSTAT [Q1] : le cas « cold start » restait vert INDÉFINIMENT.
    Un cron mort dès le premier tir n'écrit jamais son état, donc rien
    ne distinguait « pas encore déployé » de « déployé et jamais
    démarré ». Sur une machine vivante, l'absence est rouge."""
    hc = _hc()
    assert hc.hlpos_alerts(T, data_dir=tmp_path / "absent")[0] is True
    ok, why = hc.hlpos_alerts(T, data_dir=tmp_path / "absent",
                              expect_running=True)
    assert ok is False and "NEVER run" in why


def test_a_dex_that_already_prefixes_its_names_is_not_prefixed_twice():
    """MESURÉ EN PRODUCTION LE 2026-08-14, et l'alerte l'a dit la
    première fois qu'elle a tiré :

        ALERTE hlpos: dex xyz ne sert pas xyz:BRENTOIL, xyz:GOLD,
        xyz:SILVER, xyz:SP500, xyz:XYZ100 — book renommé ou retiré ?

    Le book existait pourtant : le daemon WS recevait ses trades au même
    moment. C'est l'appariement du snapshot qui échouait —
    `{"dex": "xyz"}` sert 114 books DÉJÀ nommés `xyz:GOLD`, et on les
    repréfixait en `xyz:xyz:GOLD`. Cinq instruments sur six sans
    archive, en silence, sur une collecte irrattrapable."""
    payload = [{"universe": [{"name": "xyz:GOLD"}, {"name": "xyz:SILVER"}]},
               [{"openInterest": "10", "funding": "0.00001"},
                {"openInterest": "20", "funding": "0.00002"}]]
    rows = hlpos.pair_by_name(payload, {"xyz:GOLD", "xyz:SILVER"}, "xyz")
    assert [r["book"] for r in rows] == ["xyz:GOLD", "xyz:SILVER"]
    assert rows[0]["oi"] == 10.0

    # et le dex par défaut, qui sert des noms NUS, reste inchangé
    bare = [{"universe": [{"name": "HYPE"}]}, [{"openInterest": "5"}]]
    assert [r["book"] for r in hlpos.pair_by_name(bare, {"HYPE"}, "")] == ["HYPE"]

    # un dex qui préfixe ET un book inconnu : toujours ignoré, jamais
    # rebaptisé pour entrer de force
    other = [{"universe": [{"name": "xyz:TSLA"}]}, [{"openInterest": "1"}]]
    assert hlpos.pair_by_name(other, {"xyz:GOLD"}, "xyz") == []
