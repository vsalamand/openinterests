"""The chain decomposition (docs/INTRADAY-CYCLE.md §2).

The tests that matter are the ones asserting the chain cannot LIE: that
the links telescope to the terminal arm, that an empty arm breaks the
chain instead of being silently redefined as a level, and that the
throughput gate does not quietly become a per-trade term. A
decomposition that always adds up because it was written to add up is
worth nothing; one whose arithmetic is checked against a population it
did not choose is worth something.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

import r_attribution as ra  # noqa: E402


def _rows(spec, day="2026-08-12"):
    """spec: {arm: [r, ...]} -> the row shape `load_rows` produces."""
    return [{"arm": arm, "family": "t3", "asset": "BTC",
             "ruleset": "intraday-2.4", "day": day, "r": r}
            for arm, rs in spec.items() for r in rs]


def test_the_links_telescope_to_the_terminal_arm():
    rows = _rows({"null": [-1.0, 0.0], "raw": [0.0, 1.0],
                  "selected": [1.0, 2.0]})
    result = ra.chain(rows)
    assert result["total"] is not None
    # -0.5 + 1.0 + 1.0 = 1.5 = mean of the selected arm.
    assert abs(result["total"] - 1.5) < ra.EPS
    assert abs(result["terminal"] - 1.5) < ra.EPS
    assert result["terminal_arm"] == "selected"


def test_each_link_is_the_difference_between_consecutive_arms():
    rows = _rows({"null": [-1.0], "raw": [0.5], "selected": [2.0]})
    links = ra.chain(rows)["links"]
    assert abs(links["plancher (bras null)"] - (-1.0)) < ra.EPS
    assert abs(links["détection"] - 1.5) < ra.EPS
    assert abs(links["sélection"] - 1.5) < ra.EPS


def test_a_missing_middle_arm_breaks_the_chain_rather_than_faking_it():
    """The failure mode this guards: with no raw arm, `selection` would
    become `mean(selected)` — a LEVEL wearing the name of a difference,
    and the reader cannot see the substitution."""
    rows = _rows({"null": [-1.0], "selected": [2.0]})
    result = ra.chain(rows)
    assert result["links"]["détection"] is None
    assert result["links"]["sélection"] is None
    assert abs(result["total"] - (-1.0)) < ra.EPS


def test_only_the_unbroken_prefix_telescopes():
    """A cohort holding raw and selected but NO null arm used to crash:
    the identity assert fired because the sum of whatever links happened
    to be computable is not the terminal level. The selection link is
    still reported — it is real information — it is simply not part of a
    chain that sums to anything."""
    rows = _rows({"raw": [0.5] * 3, "selected": [-0.5] * 3})
    result = ra.chain(rows)
    assert abs(result["links"]["sélection"] - (-1.0)) < ra.EPS
    assert result["total"] is None
    assert result["terminal_arm"] is None
    ra.analyse(rows)  # must not raise


def test_an_empty_arm_is_none_and_not_zero():
    """Zero expectancy and no data are different findings."""
    assert ra.mean_r(_rows({"raw": [1.0]}), "selected") is None
    assert ra.mean_r(_rows({"selected": [0.0]}), "selected") == 0.0


def test_read_asserts_the_identity_end_to_end(tmp_path):
    """LE BRAS EST DÉRIVÉ DU SCORE, DE BOUT EN BOUT (phase 1.3).

    La production n'émet qu'un bras `raw` portant son `sel_score` ; le
    bras `selected` du journal est un jumeau d'archive. Ce test écrit
    donc ce que la production écrit, et vérifie que la chaîne retrouve
    bien une population sélectionnée sans jamais lire le jumeau.
    """
    journal = tmp_path / "filtered_cards.jsonl"
    lines = []
    rows = [("null", None, -0.5),      # contrôle, pas de score
            ("raw", 3, 0.5),           # sous le seuil -> reste `raw`
            ("raw", 5, 1.5)]           # au-dessus -> devient `selected`
    for i, (arm, score, r) in enumerate(rows):
        cid = f"c{i}"
        ctx = {"arm": arm, "family": "t3"}
        if score is not None:
            ctx["sel_score"] = score
            ctx["sel_axes"] = _axes_for(score)
        lines.append(json.dumps({
            "event": "emitted",
            "card": {"card_id": cid, "asset": "BTC",
                     "ruleset": "intraday-2.4", "context": ctx}}))
        lines.append(json.dumps({"event": "resolved", "card_id": cid,
                                 "ts": "2026-08-12T13:00:00Z", "r": r}))
    journal.write_text("\n".join(lines), encoding="utf-8")
    cohort = ra.read(journal)["cohorts"]["intraday-2.4"]
    assert abs(cohort["total"] - 1.5) < ra.EPS
    assert cohort["funnel"]["selected"]["n"] == 1


def test_the_twin_arm_is_archived_and_never_read(tmp_path):
    """Le siège CTO, 2026-08-15 : « selected devient mort pour
    l'attribution mais garde une valeur d'archive d'émission — cessez de
    le lire, ne le supprimez pas encore. » Un jumeau présent dans le
    journal ne doit donc ni disparaître du décompte, ni entrer dans un
    maillon : il aurait sinon compté DEUX FOIS le même setup.
    """
    journal = tmp_path / "filtered_cards.jsonl"
    lines = []
    for i, (arm, score, r) in enumerate([("raw", 5, 1.5),
                                         ("selected", None, 1.5)]):
        ctx = {"arm": arm, "family": "t3"}
        if score is not None:
            ctx["sel_score"] = score
            ctx["sel_axes"] = _axes_for(score)
        lines.append(json.dumps({
            "event": "emitted",
            "card": {"card_id": f"c{i}", "asset": "BTC",
                     "ruleset": "intraday-2.4", "context": ctx}}))
        lines.append(json.dumps({"event": "resolved", "card_id": f"c{i}",
                                 "ts": "2026-08-12T13:00:00Z", "r": r}))
    journal.write_text("\n".join(lines), encoding="utf-8")
    result = ra.read(journal)
    arms = {r["arm"] for r in result["rows"]}
    assert ra.TWIN_ARM in arms, "le jumeau a disparu du décompte"
    # une seule carte dans le bras sélectionné, alors que le journal en
    # porte deux qui décrivent le MÊME setup
    cohort = result["cohorts"]["intraday-2.4"]
    assert cohort["funnel"]["selected"]["n"] == 1
    # et l'étiquette d'origine reste lisible, sinon la dérivation serait
    # invérifiable après coup
    assert {r.get("emitted_arm") for r in result["rows"]} == {"raw", "selected"}


def test_a_raw_card_with_no_score_is_not_guessed(tmp_path):
    """Un score ABSENT et un score FAIBLE sont deux faits différents :
    les confondre est l'inversion faux-négatif R-05 que le veto a
    fermée. La carte reste comptée, dans son propre seau, et n'entre
    dans aucun maillon."""
    journal = tmp_path / "filtered_cards.jsonl"
    lines = [json.dumps({
        "event": "emitted",
        "card": {"card_id": "x", "asset": "BTC", "ruleset": "intraday-2.4",
                 "context": {"arm": "raw", "family": "t3"}}}),
        json.dumps({"event": "resolved", "card_id": "x",
                    "ts": "2026-08-12T13:00:00Z", "r": -1.0})]
    journal.write_text("\n".join(lines), encoding="utf-8")
    result = ra.read(journal)
    assert [r["arm"] for r in result["rows"]] == [ra.UNSCORED_ARM]
    assert ra.mean_r(result["rows"], "raw") is None


def test_two_rulesets_are_never_pooled_into_one_chain():
    """Found by RUNNING the instrument: the first real pass averaged
    intraday-2.2, intraday-2.4 and swing-2.1 — two products, three grid
    versions — into single link means. `strata.assert_stratified` did not
    catch it, because it checks that an aggregate REPORTS its axes, not
    that the arithmetic RESPECTED them."""
    rows = (_rows({"null": [-1.0], "raw": [0.0], "selected": [1.0]})
            + [{"arm": "selected", "family": "t1", "asset": "BTC",
                "ruleset": "swing-2.1", "day": "2026-08-12", "r": -3.0}])
    keys = ra.cohorts(rows)
    assert set(keys) == {"intraday-2.4", "swing-2.1"}
    # The intraday chain must be untouched by the swing row.
    assert abs(ra.analyse(keys["intraday-2.4"])["total"] - 1.0) < ra.EPS


def test_the_gate_refuses_to_rule_on_an_unstamped_population():
    """The defect the production journal exposed: 29 resolutions carrying
    no arm stamp counted as zero selected setups per day, and the gate
    printed a build-order verdict from that. Zero-because-unstamped and
    zero-because-nothing-selected are different facts, and a verdict from
    the first is indistinguishable from a verdict from the second."""
    rows = [{"arm": None, "family": None, "asset": "BTC",
             "ruleset": "intraday-1.0", "day": "2026-08-12", "r": -1.0}]
    assert ra.funnel(rows)["stamped"] is False
    text = ra.render({"rows": rows,
                      "cohorts": {k: ra.analyse(v)
                                  for k, v in ra.cohorts(rows).items()}})
    assert "La porte ne tranche pas" in text
    assert "AVANT" not in text


def test_a_link_on_a_thin_arm_is_not_called_a_reading():
    """The first real pass produced a selection link of -0.604R on n=1.
    The number is fine; calling it a measurement is not."""
    rows = _rows({"null": [-1.0], "raw": [0.0], "selected": [1.0]})
    text = ra.render({"rows": rows,
                      "cohorts": {k: ra.analyse(v)
                                  for k, v in ra.cohorts(rows).items()}})
    assert "pas une lecture" in text


def test_the_levels_are_published_so_any_order_is_recomputable():
    """The chain buys its exact sum with order-dependence. Publishing the
    levels makes every alternative ordering the reader's to compute,
    which answers the worry continuously instead of once a quarter."""
    rows = _rows({"null": [-1.0], "raw": [0.5], "selected": [2.0]})
    lv = ra.chain(rows)["levels"]
    assert lv["raw"]["mean"] == 0.5 and lv["raw"]["n"] == 1
    text = ra.render({"rows": rows,
                      "cohorts": {k: ra.analyse(v)
                                  for k, v in ra.cohorts(rows).items()}})
    assert "Niveaux par bras" in text


def test_the_throughput_is_reported_without_a_verdict():
    """The 2-setups/day floor is gone: it had done its one job, and kept
    longer it would manufacture a verdict every day from a number nobody
    chose on evidence. The measurement stays — it is the constraint that
    dominates everything — it simply no longer pronounces."""
    assert not hasattr(ra, "FUNNEL_GATE_PER_DAY")
    rows = _rows({"raw": [0.0] * 20, "selected": [0.0]})
    assert ra.funnel(rows)["selected"]["per_day"] == 1.0
    text = ra.render({"rows": rows,
                      "cohorts": {k: ra.analyse(v)
                                  for k, v in ra.cohorts(rows).items()}})
    assert "setup/jour" in text
    assert "AVANT" not in text


def test_throughput_counts_journal_days_not_calendar_days():
    """The scan is weekday-only; counting calendar days would understate
    a rate that is fine and flip the gate for a reason that is an
    artefact of the week."""
    rows = (_rows({"selected": [0.0, 0.0]}, day="2026-08-10")
            + _rows({"selected": [0.0, 0.0]}, day="2026-08-12"))
    f = ra.funnel(rows)
    assert f["days"] == 2
    assert f["selected"]["per_day"] == 2.0


def test_cumulative_is_not_the_chain():
    """Scale and per-trade edge are different levers: an arm with twice
    the trades at the same expectancy must move the cumulative and NOT
    the chain."""
    one = _rows({"null": [0.0], "raw": [0.0], "selected": [1.0]})
    two = _rows({"null": [0.0], "raw": [0.0], "selected": [1.0, 1.0]})
    assert ra.chain(one)["total"] == ra.chain(two)["total"]
    assert ra.cumulative(two, "selected") == 2 * ra.cumulative(one, "selected")


def test_render_refuses_an_aggregate_that_narrows_its_population():
    """The R-01 defect class, one level up: a decomposition is exactly
    the shape of aggregate that can silently drop an axis."""
    rows = (_rows({"null": [-1.0], "raw": [0.0], "selected": [1.0]})
            + [{"arm": "selected", "family": "t5", "asset": "ETH",
                "ruleset": "intraday-2.3", "day": "2026-08-12", "r": 0.5}])
    text = ra.render({"rows": rows,
                      "cohorts": {k: ra.analyse(v)
                                  for k, v in ra.cohorts(rows).items()}})
    # Both rulesets and both families have to appear: the invariant is
    # what refuses a table that pools two grid versions into one number.
    assert "intraday-2.3" in text and "intraday-2.4" in text
    assert "t5" in text


def test_the_unrealised_links_are_printed_as_absences():
    """A decomposition that stops at the third link without saying so
    reads as complete. Geometry in particular MUST be visible as
    unmeasurable: both arms share the detector's levels."""
    rows = _rows({"null": [-1.0], "raw": [0.0], "selected": [1.0]})
    text = ra.render({"rows": rows,
                      "cohorts": {k: ra.analyse(v)
                                  for k, v in ra.cohorts(rows).items()}})
    for name, _ in ra.NOT_REALISED:
        assert name in text
    assert "partagent les niveaux du détecteur" in text


def test_empty_journal_says_absence_not_zero():
    text = ra.render({"rows": [], "cohorts": {}})
    assert "absence de données" in text


def _axes_for(score):
    """Six axes dont `score` sont favorables, structure incluse — la
    forme que la production journalise."""
    axes = {"structure": True}
    for i in range(5):
        axes[f"axe{i}"] = i < score - 1
    return axes


def _emit_arm(c) -> str:
    """LE BRAS ÉMIS, pas le bras lu (phase 1.3).

    La production n'émet plus qu'un bras `raw` portant son score ; le
    bras `selected` du journal est un JUMEAU d'archive. Une fixture qui
    pose `arm: selected` à la main décrirait donc le duplicata, pas la
    population sélectionnée — exactement le défaut que le comex a fait
    corriger, réintroduit dans le test censé le garder.
    """
    arm = c.get("arm", "selected")
    # Seul `selected` se traduit : tout autre bras — `null`, ou un bras
    # hors vocabulaire que le test veut voir refusé — passe verbatim.
    return "raw" if arm == "selected" else arm


def _emit_axes(c):
    """Les six axes de confluence, cohérents avec l'intention.

    La règle de production a TROIS conditions — veto de structure,
    minimum d'axes évaluables, part de 4 sur 6 — et une fixture qui ne
    poserait qu'un score ferait dériver la carte sur une règle que la
    production ne fait pas tourner. C'était le défaut du 2026-08-15.
    """
    arm = c.get("arm", "selected")
    if arm not in ("raw", "selected"):
        return None                      # un contrôle n'est pas noté
    if "sel_axes" in c:
        return c["sel_axes"]
    favourable = 4 if arm == "selected" else 3
    axes = {"structure": True}
    for i in range(5):
        axes[f"axe{i}"] = i < favourable - 1
    return axes


def _emit_score(c):
    """Le score, TOUJOURS cohérent avec les axes — c'est ce que la
    production journalise, et les désaccorder testerait un cas qui
    n'existe pas."""
    axes = _emit_axes(c)
    if axes is None:
        return None
    return c.get("sel_score", sum(1 for v in axes.values() if v is True))


def _journal(tmp_path, cards):
    """A witness journal on disk: emitted/resolved pairs."""
    lines = []
    for c in cards:
        lines.append(json.dumps({
            "event": "emitted",
            "card": {"card_id": c["id"], "asset": c.get("asset", "BTC"),
                     "direction": c.get("direction", "long"),
                     "created_at": c["created_at"],
                     "entry_zone": {"min": 100.0, "max": 100.0},
                     "invalidation": 98.0,
                     "ruleset": "intraday-2.4",
                     "context": {"arm": _emit_arm(c),
                                 "sel_score": _emit_score(c),
                                 "sel_axes": _emit_axes(c),
                                 "family": "t3"}}}))
        lines.append(json.dumps({"event": "resolved", "card_id": c["id"],
                                 "ts": c["res_ts"], "r": c["r"]}))
    path = tmp_path / "filtered_cards.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_load_rows_carries_the_identity_and_both_instants(tmp_path):
    """Stage 5 is an OVERLAP measurement: a book cannot be replayed from
    rows that only carry the day. One parser feeds both — a second walk
    grafting timestamps by index is the twin-drift defect."""
    path = _journal(tmp_path, [{"id": "a", "created_at": "2026-08-12T10:00:00Z",
                                "res_ts": "2026-08-12T14:00:00Z", "r": 1.0}])
    row = ra.load_rows(path)[0]
    assert row["card_id"] == "a"
    assert row["created_at"] == "2026-08-12T10:00:00Z"
    assert row["res_ts"] == "2026-08-12T14:00:00Z"
    assert row["direction"] == "long"


def test_the_book_replays_the_deepest_arm_the_chain_reaches(tmp_path):
    """`selected` is the flow a portfolio would face. When it is empty the
    book must fall back rather than print nothing — a stage that renders
    nothing looks exactly like a stage nobody built."""
    path = _journal(tmp_path, [
        {"id": "a", "arm": "raw", "created_at": "2026-08-12T10:00:00Z",
         "res_ts": "2026-08-12T14:00:00Z", "r": 1.0},
        {"id": "b", "arm": "null", "created_at": "2026-08-12T11:00:00Z",
         "res_ts": "2026-08-12T15:00:00Z", "r": -1.0}])
    result = ra.read(path)
    cohort = result["cohorts"]["intraday-2.4"]
    assert cohort["book_arm"] == "raw"
    assert cohort["book"]["unlimited"]["taken"] == 1
    text = ra.render(result)
    assert "Étape 5 — le livre" in text
    # And the portfolio link no longer claims the stage does not exist.
    assert "étape 5 non construite" not in text


def test_a_cap_that_never_bites_says_so_rather_than_reading_as_free(tmp_path):
    """At 0.5 setups a day no cap can bite, and a zero in the refused
    column would read as "the cap is free". It is not measured."""
    path = _journal(tmp_path, [{"id": "a", "created_at": "2026-08-12T10:00:00Z",
                                "res_ts": "2026-08-12T14:00:00Z", "r": 1.0}])
    text = ra.render(ra.read(path))
    assert "la contrainte est en amont, à l'étape 1" in text


def test_an_identifier_is_not_a_stratum(tmp_path):
    """card_id and the instants ride the rows for stage 5. Left in axis
    discovery they read as axes while the journal is small and silently
    stop at MAX_AXIS_CARDINALITY — the worst of both."""
    path = _journal(tmp_path, [{"id": "a", "created_at": "2026-08-12T10:00:00Z",
                                "res_ts": "2026-08-12T14:00:00Z", "r": 1.0}])
    text = ra.render(ra.read(path))
    for key in ra.NON_AXES:
        assert f"**{key}**" not in text
    assert "**asset**" in text and "**direction**" in text


def test_the_book_replays_a_resolved_arm_even_when_the_chain_breaks(tmp_path):
    """Which arm the chain can DECOMPOSE and which arm the book can
    REPLAY are two questions. Keying the book on `terminal_arm` printed
    "nothing to replay" for a cohort that was holding trades."""
    path = _journal(tmp_path, [{"id": "a", "arm": "selected",
                                "created_at": "2026-08-12T10:00:00Z",
                                "res_ts": "2026-08-12T14:00:00Z", "r": 1.0}])
    cohort = ra.read(path)["cohorts"]["intraday-2.4"]
    assert cohort["terminal_arm"] is None      # null and raw are empty
    assert cohort["book_arm"] == "selected"
    assert cohort["book"]["unlimited"]["cumulative_r"] == 1.0


def test_an_arm_outside_the_chain_vocabulary_is_not_reported_as_unstamped(tmp_path):
    """Swing emits ONE card down ONE path: its filtered arm holds only
    refusals, so there is no RAW twin and no nested contrast. Saying "no
    stamp" would be false; calling those arms raw/selected would be worse
    — a disjoint contrast wearing a nested one's name (R-01)."""
    path = _journal(tmp_path, [
        {"id": "a", "arm": "product", "created_at": "2026-08-12T10:00:00Z",
         "res_ts": "2026-08-12T14:00:00Z", "r": 1.0},
        {"id": "b", "arm": "filtered", "created_at": "2026-08-12T11:00:00Z",
         "res_ts": "2026-08-12T15:00:00Z", "r": -1.0}])
    text = ra.render(ra.read(path))
    assert "La chaîne ne s'applique pas à cette cohorte" in text
    assert "`filtered`" in text and "`product`" in text
    assert "aucune résolution de cette cohorte ne porte" not in text


def test_the_execution_link_is_measured_from_candles(tmp_path):
    """Stage 5's second half. The chain printed `exécution : n'existe
    pas` from the day it was written; the fill census answers it — and
    declares itself VIRTUAL, because the journal's R is computed at the
    theoretical fill and no card was ever filled at the modelled price."""
    path = _journal(tmp_path, [
        {"id": "a", "arm": "selected", "created_at": "2026-08-12T10:00:00Z",
         "res_ts": "2026-08-12T14:00:00Z", "r": 1.0}])
    # The entry the journal carries is 100.0; the next candle opens at
    # 100.5, so a long paid 0.25R of the 2.0 risk.
    ts = 1786_528_800          # 2026-08-12T10:00:00Z
    candles = {"BTC": [{"t": ts + 300, "o": 100.5, "h": 101.0,
                        "l": 100.0, "c": 100.7}]}
    result = ra.read(path)
    cohort = ra.analyse(result["rows"], candles)
    assert cohort["execution"]["n"] == 1
    assert cohort["execution"]["mean_r"] == -0.25
    text = ra.render({"rows": result["rows"],
                      "cohorts": {"intraday-2.4": cohort}})
    assert "REMPLISSAGE" in text
    assert "VIRTUEL" in text
    assert "n'existe pas" not in text


def test_a_card_with_no_candle_leaves_the_fill_census_counted(tmp_path):
    """A cache gap must not read as free execution — the most flattering
    error the census could make."""
    path = _journal(tmp_path, [
        {"id": "a", "arm": "selected", "created_at": "2026-08-12T10:00:00Z",
         "res_ts": "2026-08-12T14:00:00Z", "r": 1.0}])
    cohort = ra.analyse(ra.read(path)["rows"], {"BTC": []})
    assert cohort["execution"]["n"] == 0
    assert cohort["execution"]["dropped"] == 1


def test_the_scoreboard_pools_what_the_chain_refuses_to_pool():
    """LA LIGNE DE PARTAGE, en un test.

    `cohorts()` refuse de pooler et ce refus reste entier — pour les
    MOYENNES, qui prétendent mesurer un mécanisme. Une SOMME de R
    réalisés n'a pas ce problème : 1R vaut 1R dans tout ruleset, par
    construction du stop. Le refus mal placé avait un coût mesuré — la
    north star du projet n'était calculée nulle part.
    """
    rows = (_rows({"null": [-1.0, -1.0], "raw": [2.0]})
            + [{"arm": "raw", "family": "t1", "asset": "ETH",
                "ruleset": "intraday-2.8", "day": "2026-08-13", "r": 0.5}])
    board = ra.scoreboard(rows)
    # les deux rulesets sont poolés dans la somme…
    assert board["raw"]["n"] == 2
    assert abs(board["raw"]["sum"] - 2.5) < ra.EPS
    assert abs(board["null"]["sum"] + 2.0) < ra.EPS
    # …et restent séparés dans la décomposition, qui n'a pas bougé
    assert set(ra.cohorts(rows)) == {"intraday-2.4", "intraday-2.8"}


def test_the_scoreboard_never_adds_the_control_arm_to_the_product():
    """Le bras `null` existe pour PERDRE : sa perte est une mesure, pas un
    coût. Un tableau d'affichage qui l'additionnerait au produit ferait
    payer au projet des trades qu'il n'a jamais pris — et rendrait la
    north star strictement décorative."""
    board = ra.scoreboard(_rows({"null": [-5.0], "raw": [1.0]}))
    assert board["null"]["sum"] == -5.0 and board["raw"]["sum"] == 1.0
    assert "total" not in board and len(board) == 2


def test_the_scoreboard_is_rendered_before_the_decomposition():
    """Un chiffre calculé et non rendu n'est pas livré (lentille QA
    « qui lit la sortie »). Il est en tête, au-dessus des cohortes."""
    rows = _rows({"null": [-1.0], "raw": [1.0]})
    text = ra.render(ra.analyse(rows) | {"rows": rows, "cohorts":
                                         {k: ra.analyse(v) for k, v
                                          in ra.cohorts(rows).items()}})
    assert "Tableau d'affichage" in text
    assert text.index("Tableau d'affichage") < text.index("Populations")
    # et il ne se laisse pas lire comme une mesure de maillon
    assert "somme" in text.lower()


def test_the_selection_replays_the_production_rule_not_a_bare_threshold(tmp_path):
    """LE DÉFAUT DU 2026-08-15, transformé en test.

    La première version dérivait le groupe avec `sel_score >= 4`. La
    règle de production a trois conditions : veto de structure, minimum
    d'axes évaluables, part de 4 sur 6. Un setup peut donc atteindre le
    score ET être rejeté — c'est ce qui expliquait l'écart entre 11
    setups au-dessus du seuil et 2 doublons émis.
    """
    # Score 5, mais PAS à un niveau : la production rejette.
    hors_niveau = {"structure": False, "a": True, "b": True, "c": True,
                   "d": True, "e": True}
    row = {"arm": "raw", "sel_score": 5, "sel_axes": hors_niveau}
    assert ra.derived_arm(row) == "raw", "le veto de structure est ignoré"

    # Score 3 sur 3 axes évaluables : 100 % et pourtant trop peu jugés.
    trop_peu = {"structure": True, "a": True, "b": True,
                "c": None, "d": None, "e": None}
    assert ra.derived_arm({"arm": "raw", "sel_score": 3,
                           "sel_axes": trop_peu}) == "raw"

    # Le cas qui passe vraiment : à un niveau, six axes jugés, quatre bons.
    bon = {"structure": True, "a": True, "b": True, "c": True,
           "d": False, "e": False}
    assert ra.derived_arm({"arm": "raw", "sel_score": 4,
                           "sel_axes": bon}) == "selected"


def test_a_card_without_its_axes_is_not_guessed():
    """Le score seul ne suffit plus à décider : sans les axes, la règle
    de production n'est pas rejouable, et deviner reviendrait à mesurer
    autre chose que ce qui a tourné."""
    assert ra.derived_arm({"arm": "raw", "sel_score": 6}) == ra.UNSCORED_ARM


def test_a_scored_card_without_axes_is_counted_and_named(tmp_path):
    """Et si ça arrivait quand même, la population ne rétrécit pas en
    silence : la ligne atterrit dans son propre groupe, comptée."""
    journal = tmp_path / "filtered_cards.jsonl"
    journal.write_text("\n".join([
        _dumps({"event": "emitted",
                "card": {"card_id": "x", "asset": "BTC",
                         "ruleset": "intraday-2.4",
                         "context": {"arm": "raw", "sel_score": 5,
                                     "family": "t3"}}}),
        _dumps({"event": "resolved", "card_id": "x",
                "ts": "2026-08-12T13:00:00Z", "r": 1.0})]),
        encoding="utf-8")
    rows = ra.read(journal)["rows"]
    assert [r["arm"] for r in rows] == [ra.UNSCORED_ARM]
    assert rows[0]["emitted_arm"] == "raw"


def _dumps(obj):
    import json
    return json.dumps(obj)


def test_load_candles_finds_a_hip3_assets_cache_under_the_scans_name(
        tmp_path):
    """Le faux « perte amont » du 2026-08-16 : le scan slugifie le `:`
    des noms HIP-3 dans ses noms de fichiers ; `load_candles` recomposait
    le chemin à la main et lisait les bougies RWA comme une liste vide —
    « missing is missing » cachait un désaccord de nom, pas une absence."""
    (tmp_path / "scan_5m_xyz-SP500.jsonl").write_text(
        json.dumps({"t": 100, "o": 1, "h": 1, "l": 1, "c": 1, "v": 1})
        + "\n", encoding="utf-8")
    out = ra.load_candles(tmp_path, ["xyz:SP500"])
    assert len(out["xyz:SP500"]) == 1


# ------------------------- indépendance des fills (Risk, comex 2026-08-16)

def _row(asset, created_at, res_ts, arm="raw", r=1.0):
    return {"arm": arm, "family": "t3", "asset": asset,
           "ruleset": "intraday-2.4", "day": created_at[:10],
           "created_at": created_at, "res_ts": res_ts, "r": r}


def test_overlapping_windows_on_the_same_asset_count_as_one_cluster():
    """Deux cartes BTC dont les fenêtres émission→résolution se
    chevauchent partagent le même mouvement de marché — une seule
    observation indépendante, jamais deux (Risk, comex 2026-08-16)."""
    rows = [_row("BTC", "2026-08-12T00:00:00Z", "2026-08-12T06:00:00Z"),
           _row("BTC", "2026-08-12T02:00:00Z", "2026-08-12T08:00:00Z")]
    out = ra.effective_n(rows)
    assert out["BTC"] == (2, 1)


def test_non_overlapping_windows_stay_independent():
    rows = [_row("BTC", "2026-08-12T00:00:00Z", "2026-08-12T02:00:00Z"),
           _row("BTC", "2026-08-12T03:00:00Z", "2026-08-12T05:00:00Z")]
    assert ra.effective_n(rows)["BTC"] == (2, 2)


def test_different_assets_never_merge_into_the_same_cluster():
    rows = [_row("BTC", "2026-08-12T00:00:00Z", "2026-08-12T06:00:00Z"),
           _row("ETH", "2026-08-12T00:00:00Z", "2026-08-12T06:00:00Z")]
    out = ra.effective_n(rows)
    assert out == {"BTC": (1, 1), "ETH": (1, 1)}


def test_a_row_missing_a_timestamp_is_excluded_not_guessed():
    """Un horodatage absent n'est pas une fenêtre nulle (R-05) : la
    ligne sort du calcul plutôt que d'être devinée indépendante ou
    chevauchante."""
    rows = [_row("BTC", "2026-08-12T00:00:00Z", "2026-08-12T06:00:00Z"),
           {**_row("BTC", "2026-08-12T00:00:00Z", "2026-08-12T06:00:00Z"),
            "res_ts": None}]
    assert ra.effective_n(rows)["BTC"] == (1, 1)


def test_levels_carries_the_effective_n_disclosure():
    rows = [_row("BTC", "2026-08-12T00:00:00Z", "2026-08-12T06:00:00Z"),
           _row("BTC", "2026-08-12T02:00:00Z", "2026-08-12T08:00:00Z")]
    lv = ra.levels(rows)
    assert lv["raw"]["n"] == 2
    assert lv["raw"]["n_effectif"] == 1
    assert lv["raw"]["n_date"] == 2


def test_the_render_discloses_effective_n_without_changing_the_gate():
    """DISCLOSURE seulement : la ligne apparaît, mais le maillon reste
    « réalisé »/« lisible » sur le N NOMINAL, jamais sur le n effectif —
    tout seuil qui refuse est l'arbitrage de Vincent (clause 2026-08-12)."""
    rows = [_row("BTC", f"2026-08-1{2 + i % 3}T00:00:00Z",
                 f"2026-08-1{2 + i % 3}T06:00:00Z", arm="raw")
           for i in range(9)]
    text = ra.render({"rows": rows,
                      "cohorts": {k: ra.analyse(v)
                                  for k, v in ra.cohorts(rows).items()}})
    assert "n indépendant (disclosure, Risk 2026-08-16)" in text
    assert "`raw` 3 contre 9 nominal" in text
