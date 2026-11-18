"""LA REPRISE EXACTE D'UNE CAMPAGNE INTERROMPUE — brief
`docs/history/tranches/2026-09-16-reprendre-une-campagne.md`.

Le double de la suite est STRICT et DÉTERMINISTE : il ignore le catalogue,
trouve dans l'arbre le fichier qui diffère du dépôt et décide sur
l'empreinte de ce contenu — un résultat réutilisé à tort se verrait. Il
expire à l'appel DÉCLARÉ.
"""
from __future__ import annotations

import pytest

#: HEAVY (Vincent, 2026-11-18): nightly, and in a PR touching its perimeter — tests.yml, browser-nightly.yml
pytestmark = pytest.mark.heavy

import hashlib
import json
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import mutate_execution as M                                  # noqa: E402

#: L'ÉCHANTILLON DES SCÈNES : assez pour interrompre « après plusieurs
#: mutants », assez court pour rester rapide.
N = 12
FICHIERS = sorted({m["file"] for m in M.MUTATIONS[:N]})


class Suite:
    """Le double de `_suite` — un appel par arbre pour le socle, puis un
    par mutant ; `expire_a` lève à cet appel-là."""

    def __init__(self, expire_a: "int | None" = None):
        self.expire_a, self.appels = expire_a, 0
        self.verrou = threading.Lock()

    def __call__(self, root, timeout=None, scope="machine"):
        #: THE ORDER PATH'S CLEAN RUN (one per tree, before the machine's) is green and is not counted: these scenes
        #: count the machine's calls, as before the scopes
        if scope == "order_path" and all((root / f).read_bytes() == (M.REPO / f).read_bytes() for f in FICHIERS):
            return {"fallen": [], "summary": "10 passed", "secondes": 0.1}
        with self.verrou:
            self.appels += 1
            if self.appels == self.expire_a:
                raise M.CampagneIndeterminee("délai dépassé (double)")
        mutes = [f for f in FICHIERS
                 if (root / f).read_bytes() != (M.REPO / f).read_bytes()]
        if not mutes:
            return {"fallen": [], "summary": "10 passed", "secondes": 0.1}
        assert len(mutes) == 1, f"deux fichiers mutés à la fois : {mutes}"
        e = hashlib.sha256((root / mutes[0]).read_bytes()).hexdigest()
        if int(e[-1], 16) % 3 == 0:
            return {"fallen": [], "summary": "10 passed", "secondes": 0.1}
        return {"fallen": [f"tests/test_x.py::t_{e[:8]}"],
                "summary": "1 failed, 9 passed", "secondes": 0.1}


#: ISOLÉE ICI ; la VRAIE valeur — hors du dépôt et hors de `TMPDIR` — est
#: vérifiée par `test_mutation_frontier.py::
#: test_the_real_journal_lives_outside_the_repo_and_the_temp_dir`.
@pytest.fixture(autouse=True)
def reprise_isolee(monkeypatch, tmp_path):
    monkeypatch.setattr(M, "REPRISE", tmp_path / "reprise")


@pytest.fixture
def mesures(monkeypatch):
    """Les mutants RÉELLEMENT appliqués, dans l'ordre où ils l'ont été."""
    vus, vrai = [], M._mesurer

    def espion(mutation, root, timeout, attendu=None):
        vus.append(mutation["what"])
        return vrai(mutation, root, timeout, attendu)

    monkeypatch.setattr(M, "_mesurer", espion)
    return vus


def _lancer(monkeypatch, journal, expire_a=None, **kw):
    monkeypatch.setattr(M, "_suite", Suite(expire_a))
    return M.run(echantillon=N, journal=journal, **kw)


def _interrompre(monkeypatch, journal, apres: int, travailleurs: int = 1):
    """Interrompt au mutant `apres + 1` : `apres` mutants sont terminés."""
    with pytest.raises(M.CampagneIndeterminee):
        _lancer(monkeypatch, journal, expire_a=travailleurs + apres + 1,
                travailleurs=travailleurs)


def _lignes(journal: Path) -> list:
    return [json.loads(l) for l in journal.read_text().splitlines()]


# ============================================================================
# L'INTERRUPTION NE RANGE AUCUN MUTANT
# ============================================================================

def test_an_interruption_keeps_only_the_finished_mutants(tmp_path,
                                                         monkeypatch):
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=5)
    tete, *faits = _lignes(journal)
    assert set(tete) == {"cle", "familles"}
    assert [e["rang"] for e in faits] == [0, 1, 2, 3, 4]
    #: LE SIXIÈME N'EST NI TUÉ NI SURVIVANT : il n'est nulle part.
    assert M.MUTATIONS[5]["what"] not in journal.read_text()
    assert all(e["resultat"]["mutation"] == M.MUTATIONS[e["rang"]]["what"]
               for e in faits)


def test_an_exact_resume_does_not_replay_finished_mutants(tmp_path,
                                                          monkeypatch,
                                                          mesures, capsys):
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=5)
    del mesures[:]
    rapport = _lancer(monkeypatch, journal)
    assert mesures == [m["what"] for m in M.MUTATIONS[5:N]]
    assert rapport["reprise"] == {"mutants_repris": 5}
    assert [r["mutation"] for r in rapport["results"]] == \
        [m["what"] for m in M.MUTATIONS[:N]]
    assert "REPRISE : 5 mutant(s)" in capsys.readouterr().out


def test_a_resumed_campaign_equals_a_complete_one(tmp_path, monkeypatch):
    """Aux durées et à la note de reprise près : la normalisation de la
    comparaison des campagnes."""
    complete = _lancer(monkeypatch, None)
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=4)
    _interrompre(monkeypatch, journal, apres=3)
    reprise = _lancer(monkeypatch, journal)
    assert reprise["reprise"] == {"mutants_repris": 7}
    assert M.normaliser(reprise) == M.normaliser(complete)
    assert reprise["survivors"] == complete["survivors"] > 0


def test_a_resume_with_several_workers_keeps_the_catalogue_order(
        tmp_path, monkeypatch, mesures):
    complete = _lancer(monkeypatch, None, travailleurs=2)
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=4, travailleurs=2)
    faits = {e["rang"] for e in _lignes(journal)[1:]}
    assert len(faits) >= 3, "un travailleur au plus était en vol"
    del mesures[:]
    reprise = _lancer(monkeypatch, journal, travailleurs=2)
    assert not faits & {i for i, m in enumerate(M.MUTATIONS[:N])
                        if m["what"] in mesures}
    assert M.normaliser(reprise) == M.normaliser(complete)


def test_a_finished_journal_resumes_nothing_and_measures_nothing(
        tmp_path, monkeypatch, mesures):
    journal = tmp_path / "j.jsonl"
    premier = _lancer(monkeypatch, journal)
    del mesures[:]
    second = _lancer(monkeypatch, journal)
    assert mesures == []
    assert M.normaliser(second) == M.normaliser(premier)


# ============================================================================
# UNE ENTRÉE DIFFÉRENTE : REPRISE REFUSÉE, CAMPAGNE COMPLÈTE
# ============================================================================

def _modifier_dans_l_arbre(relatif):
    def changer(monkeypatch, tmp_path):
        vrai = M._tree

        def arbre_modifie(work):
            root = vrai(work)
            with open(root / relatif, "a") as f:
                f.write("\n# une ligne de plus\n")
            return root
        monkeypatch.setattr(M, "_tree", arbre_modifie)
    changer.__name__ = f"_arbre_{Path(relatif).stem}"
    return changer


#: UN TEST ET UN FICHIER DE PRODUCTION NON MUTÉ : l'arbre entier compte,
#: pas seulement la suite.
_arbre_test = _modifier_dans_l_arbre("tests/test_l4_intention.py")
_arbre_code = _modifier_dans_l_arbre("src/openinterests/__init__.py")


def _catalogue(monkeypatch, tmp_path):
    autre = [dict(m) for m in M.MUTATIONS]
    autre[N - 1]["what"] += " (reformulée)"
    monkeypatch.setattr(M, "MUTATIONS", autre)


def _commande(monkeypatch, tmp_path):
    monkeypatch.setattr(M, "_NOT_IN_CAMPAIGN",
                        M._NOT_IN_CAMPAIGN + ("tests/test_x.py::t",))


def _harnais(monkeypatch, tmp_path):
    copie = tmp_path / "harnais.py"
    copie.write_bytes(M.HARNAIS.read_bytes() + b"\n")
    monkeypatch.setattr(M, "HARNAIS", copie)


def _environnement(monkeypatch, tmp_path):
    monkeypatch.setenv("FORCE_COLOR", "3")


def _executable(monkeypatch, tmp_path):
    monkeypatch.setattr(M.sys, "executable", "/autre/python3")


@pytest.mark.parametrize("changer,famille", [
    (_arbre_test, "arbre"), (_arbre_code, "arbre"),
    (_catalogue, "catalogue"), (_commande, "commande"),
    (_harnais, "harnais"), (_environnement, "environnement"),
], ids=lambda v: v if isinstance(v, str) else v.__name__)
def test_any_changed_input_refuses_the_resume(tmp_path, monkeypatch, mesures,
                                              capsys, changer, famille):
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=5)
    changer(monkeypatch, tmp_path)
    del mesures[:]
    rapport = _lancer(monkeypatch, journal)
    err = capsys.readouterr().err
    assert f"REPRISE REFUSÉE — entrées différentes : {famille} :" in err
    assert len(mesures) == N, "une reprise refusée rejoue TOUT"
    assert "reprise" not in rapport


def test_a_changed_interpreter_is_a_changed_command(tmp_path, monkeypatch,
                                                    capsys):
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=5)
    _executable(monkeypatch, tmp_path)
    ident = M.identite([M._tree(tmp_path / "t")], M.MUTATIONS[:N], 300, N, 1)
    assert M.reprendre(journal, ident, M.MUTATIONS[:N]) == (
        {}, ["entrées différentes : commande, environnement"])


def test_a_changed_configuration_refuses_the_resume(tmp_path, monkeypatch,
                                                    mesures, capsys):
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=5)
    del mesures[:]
    _lancer(monkeypatch, journal, timeout=299)
    assert "entrées différentes : configuration :" in capsys.readouterr().err
    assert len(mesures) == N


def test_a_changed_worker_count_refuses_the_resume(tmp_path, monkeypatch,
                                                  mesures, capsys):
    """Le verdict ne dépend pas du nombre d'arbres, mais le rapport le
    porte : une reprise à un autre nombre publierait un mode faux."""
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=5)
    del mesures[:]
    _lancer(monkeypatch, journal, travailleurs=2)
    assert "entrées différentes : configuration :" in capsys.readouterr().err
    assert len(mesures) == N


def test_a_refused_resume_starts_a_new_journal(tmp_path, monkeypatch,
                                               mesures):
    """Sinon, revenu aux entrées d'origine, on reprendrait des résultats
    antérieurs à la campagne qui les a remplacés."""
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=5)
    with monkeypatch.context() as m:
        _environnement(m, tmp_path)
        _interrompre(m, journal, apres=2)
        cle = _lignes(journal)[0]["cle"]
    assert [e["rang"] for e in _lignes(journal)[1:]] == [0, 1]
    del mesures[:]
    _lancer(monkeypatch, journal)
    assert len(mesures) == N
    assert _lignes(journal)[0]["cle"] != cle


def test_each_family_is_named_alone(tmp_path):
    racine = M._tree(tmp_path / "t")
    base = M.identite([racine], M.MUTATIONS[:N], 300, N, 1)
    journal = tmp_path / "j.jsonl"
    for famille in base["familles"]:
        tete = {"cle": "x", "familles": {**base["familles"], famille: "x"}}
        journal.write_text(json.dumps(tete) + "\n")
        assert M.reprendre(journal, base, M.MUTATIONS[:N]) == (
            {}, [f"entrées différentes : {famille}"])


# ============================================================================
# UN JOURNAL ABÎMÉ NE PRÊTE RIEN
# ============================================================================

def _journal_fait(tmp_path, monkeypatch, apres=5):
    journal = tmp_path / "j.jsonl"
    _interrompre(monkeypatch, journal, apres=apres)
    return journal


def test_a_torn_last_line_replays_only_that_mutant(tmp_path, monkeypatch,
                                                   mesures):
    journal = _journal_fait(tmp_path, monkeypatch)
    texte = journal.read_text()
    journal.write_text(texte[:-20])
    del mesures[:]
    rapport = _lancer(monkeypatch, journal)
    assert mesures == [m["what"] for m in M.MUTATIONS[4:N]]
    assert rapport["reprise"] == {"mutants_repris": 4}


@pytest.mark.parametrize("abimer", [
    lambda l: l[:1] + ["{pas du json"] + l[1:],
    lambda l: l + [l[-1]],                                  # rang en double
    lambda l: l[:1] + [json.dumps({**json.loads(l[1]),
                                   "cle_mutant": "0" * 64})] + l[2:],
    lambda l: l[:1] + [json.dumps({**json.loads(l[1]), "rang": N})] + l[2:],
    lambda l: l[:1] + [json.dumps({**json.loads(l[1]), "rang": True})]
    + l[2:],
    lambda l: l[:1] + [json.dumps({**json.loads(l[1]), "resultat": {
        **json.loads(l[1])["resultat"], "mutation": "une autre"}})] + l[2:],
    lambda l: l[:1] + [json.dumps({"rang": 0})] + l[2:],
    lambda l: ["{pas du json"] + l[1:],
    lambda l: [json.dumps(["une", "liste"])] + l[1:],
], ids=["illisible", "doublon", "cle-mutant", "hors-catalogue", "booleen",
        "autre-mutation", "incomplet", "entete-illisible", "entete-liste"])
def test_a_damaged_journal_is_refused_whole(tmp_path, monkeypatch, mesures,
                                            capsys, abimer):
    journal = _journal_fait(tmp_path, monkeypatch)
    lignes = journal.read_text().splitlines()
    journal.write_text("\n".join(abimer(lignes)) + "\n")
    del mesures[:]
    rapport = _lancer(monkeypatch, journal)
    assert "REPRISE REFUSÉE" in capsys.readouterr().err
    assert len(mesures) == N and "reprise" not in rapport


def test_a_mutated_file_that_is_not_the_keyed_one_stops_the_campaign(
        tmp_path):
    racine = M._tree(tmp_path / "t")
    with pytest.raises(M.CampagneIndeterminee, match="clé de reprise"):
        M._mesurer(M.MUTATIONS[0], racine, 300, attendu="0" * 64)
    #: ET LE FICHIER EST RESTAURÉ QUAND MÊME.
    f = M.MUTATIONS[0]["file"]
    assert (racine / f).read_bytes() == (M.REPO / f).read_bytes()


def test_the_key_names_the_file_the_suite_actually_ran_on(tmp_path,
                                                         monkeypatch):
    """PAR EFFET : l'empreinte que la clé attribue à chaque mutant est celle
    du fichier que la suite a trouvé sur le disque."""
    vus, vraie = [], Suite()

    def suite(root, timeout=None, scope="machine"):
        vus.extend(hashlib.sha256((root / f).read_bytes()).hexdigest()
                   for f in FICHIERS
                   if (root / f).read_bytes() != (M.REPO / f).read_bytes())
        return vraie(root, timeout)

    monkeypatch.setattr(M, "_suite", suite)
    journal = tmp_path / "j.jsonl"
    M.run(echantillon=N, journal=journal)
    ident = M.identite([M._tree(tmp_path / "t")], M.MUTATIONS[:N], 300, N, 1)
    assert vus == ident["fichiers_mutes"]
    assert len(set(ident["mutants"])) == N


def test_two_differing_campaign_trees_are_refused(tmp_path):
    a, b = M._tree(tmp_path / "a"), M._tree(tmp_path / "b")
    (b / "tests" / "__init__.py").write_text("# autre\n")
    with pytest.raises(SystemExit, match="arbre 1 diffère"):
        M.identite([a, b], M.MUTATIONS[:N], 300, N, 2)


# ============================================================================
# L'ARTEFACT OFFICIEL : INTACT JUSQU'À UNE CAMPAGNE COMPLÈTE
# ============================================================================

def _main(monkeypatch, tmp_path, expire_a=None, argv=()):
    monkeypatch.setattr(M, "ARTEFACT", tmp_path / "officiel.json")
    monkeypatch.setattr(M, "DIAGNOSTIC", tmp_path / "diag" / "d.json")
    monkeypatch.setattr(M, "MUTATIONS", M.MUTATIONS[:N])
    monkeypatch.setattr(M, "_suite", Suite(expire_a))
    monkeypatch.setattr(sys, "argv", ["mutate_execution.py", *argv])
    return M.main()


def test_the_former_artefact_is_byte_identical_until_completion(
        tmp_path, monkeypatch, capsys):
    officiel = tmp_path / "officiel.json"
    avant = b'{"mutations": 492, "survivors": 0}\n'
    officiel.write_bytes(avant)
    assert _main(monkeypatch, tmp_path, expire_a=7) == 2
    assert officiel.read_bytes() == avant
    journal = M.journal_de(officiel)
    assert journal.parent == tmp_path / "reprise"
    assert "reprise : relancer" in capsys.readouterr().err
    #: UNE REPRISE REFUSÉE, PUIS INTERROMPUE : TOUJOURS INTACT.
    monkeypatch.setenv("FORCE_COLOR", "3")
    assert _main(monkeypatch, tmp_path, expire_a=4) == 2
    assert officiel.read_bytes() == avant
    #: LA CAMPAGNE COMPLÈTE PUBLIE, ET LE JOURNAL DISPARAÎT.
    assert _main(monkeypatch, tmp_path) == 1          # des survivants
    ecrit = json.loads(officiel.read_text())
    assert ecrit["mutations"] == N and ecrit["reprise"]["mutants_repris"] == 2
    assert not journal.exists()


def test_a_trial_never_resumes_the_official_campaign(tmp_path, monkeypatch,
                                                     capsys):
    assert _main(monkeypatch, tmp_path, expire_a=7) == 2
    essai = tmp_path / "essai.json"
    assert M.journal_de(essai) != M.journal_de(tmp_path / "officiel.json")
    _main(monkeypatch, tmp_path, argv=["--out", str(essai)])
    assert "REPRISE" not in capsys.readouterr().out
    assert "reprise" not in json.loads(essai.read_text())


def test_a_complete_uninterrupted_campaign_carries_no_resume_note(
        tmp_path, monkeypatch):
    """Le format d'une campagne sans reprise est celui d'avant."""
    _main(monkeypatch, tmp_path)
    assert "reprise" not in json.loads(
        (tmp_path / "officiel.json").read_text())

