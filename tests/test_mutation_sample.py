"""THE CAMPAIGN'S TOOL, CHECKED BEFORE IT IS PAID FOR (Vincent, 2026-11-22: « valide rapidement l'outil sur une
sélection représentative et mesure sa durée avant de proposer la dépense complète. Distingue bien mutation tuée,
survivante et erreur d'exécution. […] détecte les pannes d'outillage sans attendre la fin »).

On the dev box that morning the tool failed twice before any mutation — a file limit, then files its tree did not
carry —, and in the first case its suite fell on errors alone, which a campaign would have counted as mutants
detected. Here, with a double of the suite: three outcomes, a run of errors across files stopping the campaign, a
sample spread over the files of both scopes, the full campaign's duration projected from the sample, and the
baselines of the six trees run side by side."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import mutate_execution as M                                  # noqa: E402


def _out(failed=(), errors=()):
    return {"fallen": sorted({*failed, *errors}), "failed": sorted(failed), "errors": sorted(errors),
            "summary": "", "secondes": 1.0}


def test_three_outcomes_a_failing_test_kills_errors_alone_are_an_error_nothing_survives():
    assert M.issue_of(_out(failed=["tests/a.py::t"])) == "tuée"
    assert M.issue_of(_out(failed=["tests/a.py::t"], errors=["tests/b.py::u"])) == "tuée"
    assert M.issue_of(_out(errors=["tests/b.py::u"])) == "erreur"
    assert M.issue_of(_out()) == "survivante"


def test_the_suite_names_its_failures_apart_from_its_errors(tmp_path, monkeypatch):
    sortie = ("FAILED tests/a.py::t - assert 1\nERROR tests/b.py::u - OSError: [Errno 24] Too many open files\n"
              "==== 1 failed, 3 passed, 1 error in 2.0s ====\n")
    monkeypatch.setattr(M, "_borne", lambda *a, **k: (sortie, 2.0))
    out = M._suite(tmp_path)
    assert out["failed"] == ["tests/a.py::t"] and out["errors"] == ["tests/b.py::u"]
    assert out["fallen"] == ["tests/a.py::t", "tests/b.py::u"]


def _catalogue():
    out = []
    for scope, files in (("machine", "abcdefgh"), ("order_path", "pqrstuvwxyz")):
        for f in files:
            for k in range(3):
                out.append({"property": "P", "what": f"{scope}-{f}-{k}", "file": f"src/{f}.py", "scope": scope,
                            "old": "x", "new": "y"})
    return out


def test_the_sample_is_spread_over_the_files_of_both_scopes_and_always_the_same():
    cat = _catalogue()
    chosen = M.representatif(cat, 4)
    assert chosen == M.representatif(cat, 4)
    by_scope = {s: [m for m in chosen if m["scope"] == s] for s in M.SCOPES}
    assert {s: len(v) for s, v in by_scope.items()} == {"machine": 4, "order_path": 4}
    for scope, picked in by_scope.items():
        assert len({m["file"] for m in picked}) == 4, picked
    #: spread, not the first files: the last file of each scope's span is reached
    assert {m["file"] for m in by_scope["order_path"]} != {f"src/{f}.py" for f in "pqrs"}
    assert [cat.index(m) for m in chosen] == sorted(cat.index(m) for m in chosen)


def test_the_full_campaign_s_duration_is_projected_from_the_sample_by_scope():
    cat = _catalogue()                                         # 24 machine, 33 order path
    results = [{"scope": "machine", "secondes": 60.0}, {"scope": "machine", "secondes": 70.0},
               {"scope": "order_path", "secondes": 500.0}, {"scope": "order_path", "secondes": 540.0}]
    p = M.projection(results, cat, travailleurs=6, socle_secondes=570.0)
    assert p["par_portee"]["machine"] == {"mutations": 24, "secondes_moyennes": 65.0}
    assert p["par_portee"]["order_path"] == {"mutations": 33, "secondes_moyennes": 520.0}
    assert p["secondes"] == pytest.approx(570.0 + (24 * 65.0 + 33 * 520.0) / 6)


def test_a_run_of_errors_across_files_stops_the_campaign_as_a_tool_failure(monkeypatch):
    cat = [{"property": "P", "what": f"m{i}", "file": f"src/f{i % 3}.py", "old": "x", "new": "y"}
           for i in range(12)]
    seen = []

    def mesurer(mutation, root, timeout, attendu=None):
        seen.append(mutation["what"])
        return {"property": "P", "mutation": mutation["what"], "file": mutation["file"], "detected": True,
                "issue": "erreur", "tests_that_fell": ["tests/x.py::t"], "result": "1 error", "secondes": 0.1}
    monkeypatch.setattr(M, "_mesurer", mesurer)
    with pytest.raises(M.CampagneIndeterminee, match="panne d'outillage"):
        M._repartir(cat, [Path("t0")], 60, time.monotonic())
    assert len(seen) == M.PANNE_ERREURS


def test_errors_in_one_file_only_are_reported_not_taken_for_a_tool_failure(monkeypatch):
    """A mutation that breaks its own module's import errors every test that imports it: one file, not the tool."""
    cat = [{"property": "P", "what": f"m{i}", "file": "src/f.py", "old": "x", "new": "y"} for i in range(8)]

    def mesurer(mutation, root, timeout, attendu=None):
        return {"property": "P", "mutation": mutation["what"], "file": mutation["file"], "detected": True,
                "issue": "erreur", "tests_that_fell": ["tests/x.py::t"], "result": "1 error", "secondes": 0.1}
    monkeypatch.setattr(M, "_mesurer", mesurer)
    assert len(M._repartir(cat, [Path("t0")], 60, time.monotonic())) == 8


def test_the_baselines_of_the_trees_run_side_by_side(monkeypatch):
    running, peak, lock = [0], [0], threading.Lock()

    def suite(root, timeout=None, scope="machine"):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.2)
        with lock:
            running[0] -= 1
        return _out()
    monkeypatch.setattr(M, "_suite", suite)
    start = time.monotonic()
    M._socles([Path(f"t{n}") for n in range(4)], 60)
    assert peak[0] == 4 and time.monotonic() - start < 0.2 * 2 * 4 / 2


def test_a_red_baseline_on_any_tree_stops_everything(monkeypatch):
    def suite(root, timeout=None, scope="machine"):
        return _out(failed=["tests/a.py::t"]) if root.name == "t2" and scope == "order_path" else _out()
    monkeypatch.setattr(M, "_suite", suite)
    with pytest.raises(SystemExit, match="l'arbre 2 n'est pas vert"):
        M._socles([Path(f"t{n}") for n in range(4)], 60)


def test_an_interrupt_during_the_baselines_stops_every_suite_they_started(monkeypatch):
    """Codex review of 11dcf29c, P1: the baselines run in threads; a Ctrl-C or a SIGTERM reaches the main thread only —
    the suites started in the others, each in its own session, must not outlive the campaign."""
    import os
    import signal
    started = []

    def suite(root, timeout=None, scope="machine"):
        M._borne(["sleep", "30"], cwd=".", env=dict(os.environ), timeout=60)
        return _out()
    monkeypatch.setattr(M, "_suite", suite)

    def interrupt(*_):
        started.extend(list(M._VIVANTS))
        raise KeyboardInterrupt("test")
    former = signal.signal(signal.SIGALRM, interrupt)
    signal.setitimer(signal.ITIMER_REAL, 0.5)
    try:
        with pytest.raises(KeyboardInterrupt):
            M._socles([Path(f"t{n}") for n in range(3)], 60)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, former)
    assert len(started) == 3
    assert all(p.poll() is not None for p in started), "a baseline's suite outlived the interrupt"
    assert not M._VIVANTS


def test_a_campaign_with_errors_does_not_end_as_a_success():
    """Codex review of 11dcf29c, P2: errors counted apart, never a success — published as measured, like survivors,
    and named for adjudication."""
    base = {"survivors": 0, "issues": {"tuée": 10, "erreur": 0, "survivante": 0}}
    assert M.code_de_sortie(base) == 0
    assert M.code_de_sortie({**base, "issues": {"tuée": 9, "erreur": 1, "survivante": 0}}) == 1
    assert M.code_de_sortie({**base, "survivors": 1, "issues": {"tuée": 9, "erreur": 0, "survivante": 1}}) == 1


# --- the 24-worker trial on the dev box (ad5f2dfc, 2026-11-24) -----------------------------------------------------

def test_the_campaign_runs_on_twenty_four_workers_and_refuses_more(monkeypatch):
    """Vincent, 2026-11-24: « Vérifie le fonctionnement de l'outil à 24 processus » — the cap was six, `--workers 24`
    was refused before any tree was built. Twenty-four start the campaign; twenty-five are refused before any work."""
    assert M.TRAVAILLEURS_MAX == 24

    class Started(Exception):
        pass

    def tree(work):
        raise Started(work)
    monkeypatch.setattr(M, "stale_anchors", lambda *a, **k: [])
    monkeypatch.setattr(M, "_tree", tree)
    with pytest.raises(Started):
        M.run(travailleurs=24)
    with pytest.raises(SystemExit, match="plafond est 24"):
        M.run(travailleurs=25)


#: THE TESTS THAT KILL A MUTATION RUN IN ITS SCOPE. In the 24-worker sample two mutations survived though a test of
#: the repository kills each: one because its killer was outside its scope's suites, the other because its killer is a
#: render test and the campaign's interpreter had no browser (that half: `tests/test_devbox_campagne.py`).
KILLERS = {
    "A6-8: undeclared lets another account's strategy in service through to the trader":
        "tests/test_strategies_observations.py",
    "A6-8: undeclared lets a simple strategy in service through to the trader":
        "tests/test_strategies_observations.py",
    "a level on B is named twice in the chart": "tests/test_prepared_entry_level_words.py",
    # the campaign on 3034d953 (2026-11-24): its survivors, each now judged by the test that kills it
    "a display's copy of a registry ignores a line appended": "tests/test_registry_shared_reads.py",
    "les zéros de tête redeviennent des chiffres significatifs": "tests/test_execution_partial_fills.py",
    "a read-back in cross at the chosen leverage is accepted": "tests/test_momentum_isolated_margin.py",
    "un entier cesse d'être admis": "tests/test_l4_intention.py",
    "une proposition sans message enregistré s'approuve": "tests/test_l4_approval_click.py",
    "a short without a reported liquidation is taken as safe": "tests/test_momentum_margin.py",
    "L3: a desk in single mode vouches for a session-mode dashboard's account pages": "tests/test_account_routes.py",
    "L3: a request naming no account is taken for the trader's (fails open)": "tests/test_account_routes.py",
    "L3: a page of Strategies is asked of the editor without the request's session": "tests/test_account_routes.py",
    "L3: a misspelled account mode serves the dashboard as single, every page to anyone": "tests/test_account_routes.py",
}


@pytest.mark.parametrize("what", sorted(KILLERS))
def test_the_test_that_kills_a_mutation_runs_in_its_scope(what):
    mutation = next(m for m in M.MUTATIONS if m["what"] == what)
    suites = M.ORDER_PATH_TESTS if mutation.get("scope", "machine") == "order_path" else M.MACHINE_TESTS
    assert KILLERS[what] in suites
    assert KILLERS[what] in M.CARRIED
