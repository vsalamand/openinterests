"""LE BLOC DE CLÔTURE ET LE DROIT AU MERGE AUTONOME, sur un GitHub simulé
par une doublure STRICTE : un appel inconnu, ou une écriture, échoue."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
D = "repos/vsalamand/openinterests"
TETE = "a" * 40
AUTRE = "b" * 40
MERGE = "c" * 40
PR = 7


def _module():
    chemin = REPO / "scripts" / "cloture_livraison.py"
    spec = importlib.util.spec_from_file_location("cloture_livraison", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cl = _module()


def _lignes(objets) -> bytes:
    return "".join(json.dumps(o) + "\n" for o in objets).encode()


def _c(nom, debut, fin) -> dict:
    return {"name": nom, "head_sha": TETE, "status": "completed",
            "conclusion": "success", "started_at": f"2026-09-16T{debut}Z",
            "completed_at": f"2026-09-16T{fin}Z"}


#: Le gate qui a jugé un job, lu au SHA de ce job : l'ancien n'écrit pas
#: `QA-APPELS`, le nouveau l'écrit.
ANCIEN_GATE = b"print('QA: PASS')\n"
NOUVEAU_GATE = b"out(f'QA-APPELS: {appels}')\n"


def monde(**modifs) -> dict:
    """Une PR ouverte, propre, verte : le cas où le merge est permis."""
    m = {
        "vue": {"state": "OPEN", "isDraft": False, "headRefOid": TETE,
                "baseRefName": "main", "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN", "reviewDecision": "",
                "labels": [], "mergedAt": None, "mergeCommit": None,
                "commits": [{"oid": TETE}]},
        "regles": [{"type": "deletion"},
                   {"type": "required_status_checks", "parameters": {
                       "required_status_checks": [{"context": "tests"},
                                                  {"context": "qa / qa"}]}}],
        "fichiers": [{"filename": "src/x.py", "previous_filename": None},
                     {"filename": "deploy/.qa", "previous_filename": None},
                     {"filename": "docs/tranches/2026-09-16-x.md",
                      "previous_filename": None}],
        "gel": {"sha256": {"docs/ROADMAP-V5.2.md": "0"},
                "machine_v2": {"sha256": {"docs/MACHINE-V2.md": "0"}}},
        "checks": [_c("tests", "10:01:00", "10:07:00"),
                   _c("qa / qa", "10:07:10", "10:09:00")],
        "scelle": "2026-09-16T10:00:00Z",
        "runs": [{"id": 11, "name": "tests"}],
        "jobs": [
            {**_c("tests", "10:01:00", "10:07:00"), "id": 21,
             "run_attempt": 1, "labels": ["ubuntu-24.04"]},
            {**_c("qa / qa", "10:07:10", "10:09:00"), "id": 22,
             "run_attempt": 1, "labels": ["self-hosted", "vps"]}],
        "journal": b"2026-09-16T10:08:59Z \n---\n"
                   b"2026-09-16T10:08:59Z QA: PASS  (3/3 morceaux PASS)\n",
        "issues": [],
        "contenus": {"docs/machine/MUTATION-EXECUTION.json": b"artefact",
                     "tests/HISTORICAL-MANIFEST.json": b"manifeste",
                     "docs/tranches/2026-09-16-x.md": b"brief",
                     "analysis/qa.py": ANCIEN_GATE},
    }
    m.update(modifs)
    return m


class GitHub:
    """La doublure stricte : chaque appel doit être déclaré, à l'identique."""

    def __init__(self, m: dict, pannes=()):
        self.m, self.pannes, self.appels = m, set(pannes), []

    def __call__(self, *argv):
        self.appels.append(argv)
        #: LECTURE SEULE, PAR EFFET, dans chaque scène.
        for drapeau in ("-X", "--method", "-f", "-F", "--field",
                        "--raw-field", "--input"):
            assert drapeau not in argv, f"écriture tentée : {argv}"
        assert argv[0] == "api" or argv[:2] == ("pr", "view"), argv
        m = self.m
        if argv[:3] == ("pr", "view", str(PR)):
            assert argv[3:5] == ("-R", "vsalamand/openinterests"), argv
            return self._rendre("vue", json.dumps(m["vue"]).encode())
        assert argv[0] == "api", f"appel non déclaré : {argv}"
        chemin = argv[1]
        #: Le contenu d'un fichier se lit à chaque SHA de la PR ; un SHA
        #: peut servir le sien (`contenus_par_sha`).
        contenus = {f"{D}/contents/{c}?ref={sha['oid']}": v
                    for sha in m["vue"]["commits"]
                    for c, v in {**m["contenus"], **m.get(
                        "contenus_par_sha", {}).get(sha["oid"], {})}.items()}
        contenus.update({f"{D}/contents/{c}?ref={m['vue']['headRefOid']}": v
                         for c, v in m["contenus"].items()})
        table = {
            f"{D}/rules/branches/main": json.dumps(m["regles"]).encode(),
            f"{D}/pulls/{PR}/files": _lignes(m["fichiers"]),
            f"{D}/contents/docs/v5/FREEZE.json?ref=main":
                json.dumps(m["gel"]).encode(),
            # Tout commit existant se lit : c'est au programme de refuser.
            **{f"{D}/commits/{sha}": json.dumps(
                {"commit": {"committer": {"date": m["scelle"]}}}).encode()
               for sha in (TETE, AUTRE)},
            **{f"{D}/commits/{sha}/check-runs": _lignes(m["checks"])
               for sha in (TETE, AUTRE)},
            f"{D}/issues?labels=demande-checkpoint&state=all":
                _lignes(m["issues"]),
            **{f"{D}/actions/jobs/{i}/logs": v for i, v in
               m.get("journaux", {22: m["journal"]}).items()},
            **{f"{D}/actions/runs/{r}/jobs?filter=all": _lignes(v) for r, v
               in m.get("jobs_par_run", {11: m["jobs"]}).items()},
            **contenus,
        }
        par_sha = m.get("runs_par_sha", {m["vue"]["headRefOid"]: m["runs"]})
        for c in m["vue"]["commits"]:
            table[f"{D}/actions/runs?head_sha={c['oid']}"] = _lignes(
                par_sha.get(c["oid"], []))
        if chemin.startswith(f"{D}/contents/") and chemin not in table:
            raise cl.Ignorance(f"gh api {chemin} : HTTP 404 Not Found")
        assert chemin in table, f"appel non déclaré : {argv}"
        return self._rendre(chemin, table[chemin])

    def _rendre(self, cle, valeur):
        if cle in self.pannes:
            raise cl.Ignorance(f"gh {cle} : HTTP 502")
        return valeur


def lancer(monkeypatch, capsys, m, *args, pannes=()):
    double = GitHub(m, pannes)
    monkeypatch.setattr(cl, "gh", double)
    code = cl.main([str(PR), *args])
    sortie = capsys.readouterr()
    bloc = None
    if "```json" in sortie.out:
        bloc = json.loads(sortie.out.split("```json", 1)[1].split("```")[0])
    return code, bloc, sortie.err



def test_une_pr_propre_verte_et_jugee_a_sa_tete_est_mergeable(
        monkeypatch, capsys):
    code, bloc, err = lancer(monkeypatch, capsys, monde(), "--sha", TETE)
    assert code == 0, err
    assert bloc["merge_autonome"] == {"permis": True, "motifs": [],
                                      "rejoue_apres_merge": False}
    assert bloc["sha_juge"] == TETE
    assert bloc["controles_requis"]["qa / qa"]["conclusion"] == "success"


def _refus(monkeypatch, capsys, m, *args):
    code, bloc, err = lancer(monkeypatch, capsys, m, *args)
    assert code == 1
    assert bloc["merge_autonome"]["permis"] is False
    assert "MERGE AUTONOME REFUSÉ" in err
    return " | ".join(bloc["merge_autonome"]["motifs"])


def test_sans_tete_jugee_le_merge_est_refuse(monkeypatch, capsys):
    assert "tête jugée non fournie" in _refus(monkeypatch, capsys, monde())


def test_une_tete_qui_a_bouge_depuis_le_jugement_refuse(monkeypatch, capsys):
    motifs = _refus(monkeypatch, capsys, monde(), "--sha", AUTRE)
    assert "la tête a changé" in motifs and AUTRE in motifs


@pytest.mark.parametrize("abimer", [
    *[lambda c, v=v: c[1].update(conclusion=v)
      for v in ("failure", "cancelled", None)],
    lambda c: c[1].update(head_sha=AUTRE),     # lu sur un autre SHA
    lambda c: c.pop(1),                        # absent
])
def test_un_controle_requis_non_vert_refuse(monkeypatch, capsys, abimer):
    m = monde()
    abimer(m["checks"])
    motifs = _refus(monkeypatch, capsys, m, "--sha", TETE)
    assert "contrôle requis non vert : qa / qa" in motifs


def test_la_derniere_relance_d_un_controle_fait_foi(monkeypatch, capsys):
    """`--failed` : l'échec d'abord, le vert ensuite — la date décide."""
    m = monde()
    echec = dict(m["checks"][1], conclusion="failure",
                 started_at="2026-09-16T10:07:09Z")
    m["checks"].insert(1, echec)
    code, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert code == 0
    m["checks"].reverse()
    code, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert code == 0


def test_aucun_controle_requis_lu_refuse(monkeypatch, capsys):
    m = monde(regles=[{"type": "deletion"}])
    assert "aucun contrôle requis" in _refus(monkeypatch, capsys, m,
                                             "--sha", TETE)


@pytest.mark.parametrize("champ,valeur,attendu", [
    ("mergeStateStatus", "BEHIND", "non proprement intégrable"),
    ("mergeStateStatus", "BLOCKED", "non proprement intégrable"),
    ("mergeable", "CONFLICTING", "non proprement intégrable"),
    ("mergeable", "UNKNOWN", "non proprement intégrable"),
    ("isDraft", True, "brouillon"),
    ("reviewDecision", "CHANGES_REQUESTED", "demande des changements"),
    ("labels", [{"name": "STOP"}], "étiquette ouverte : STOP"),
    ("labels", [{"name": "checkpoint"}], "étiquette ouverte : checkpoint"),
])
def test_un_etat_de_pr_non_propre_refuse(monkeypatch, capsys, champ, valeur,
                                         attendu):
    m = monde()
    m["vue"][champ] = valeur
    assert attendu in _refus(monkeypatch, capsys, m, "--sha", TETE)


@pytest.mark.parametrize("chemin", (
    ".github/workflows/tests.yml deploy/run-qa.sh deploy/.trigger "
    "scripts/ci/tranche_brief.py analysis/qa.py "
    ".claude/skills/checkpoint/SKILL.md .claude/skills/tranche/SKILL.md "
    ".claude/settings.json CLAUDE.md tests/test_livraison_autorite.py "
    "docs/PREREGISTRATIONS.jsonl docs/v5/FREEZE.json docs/LIVRAISON.md "
    "scripts/cloture_livraison.py tests/test_cloture_livraison.py "
    "docs/ROADMAP-V5.2.md docs/MACHINE-V2.md .env deploy/.env.example "
    "config/api_secret.txt keys/exec.pem").split())
def test_chaque_exclusion_touchee_refuse(monkeypatch, capsys, chemin):
    m = monde()
    m["fichiers"].append({"filename": chemin, "previous_filename": None})
    motifs = _refus(monkeypatch, capsys, m, "--sha", TETE)
    assert f"exclusion touchée : {chemin}" in motifs


def test_sortir_un_fichier_de_deploy_touche_deploy(monkeypatch, capsys):
    m = monde()
    m["fichiers"].append({"filename": "src/run.sh",
                          "previous_filename": "deploy/run.sh"})
    assert "deploy/run.sh" in _refus(monkeypatch, capsys, m, "--sha", TETE)


def test_le_marqueur_seul_de_deploy_ne_refuse_pas(monkeypatch, capsys):
    code, bloc, _ = lancer(monkeypatch, capsys, monde(), "--sha", TETE)
    assert code == 0 and bloc["exclusions_touchees"] == []


def test_les_motifs_s_additionnent_au_lieu_de_s_arreter_au_premier(
        monkeypatch, capsys):
    m = monde()
    m["vue"]["isDraft"] = True
    m["fichiers"].append({"filename": "analysis/qa.py",
                          "previous_filename": None})
    motifs = _refus(monkeypatch, capsys, m, "--sha", AUTRE)
    assert "brouillon" in motifs and "analysis/qa.py" in motifs
    assert "la tête a changé" in motifs



@pytest.mark.parametrize("panne", [
    "vue", f"{D}/rules/branches/main", f"{D}/pulls/{PR}/files",
    f"{D}/commits/{TETE}/check-runs", f"{D}/actions/jobs/22/logs",
    f"{D}/contents/docs/v5/FREEZE.json?ref=main"])
def test_github_illisible_ne_rend_aucun_bloc(monkeypatch, capsys, panne):
    code, bloc, err = lancer(monkeypatch, capsys, monde(), "--sha", TETE,
                             pannes=[panne])
    assert code == 2 and bloc is None
    assert "IGNORANCE" in err


def test_une_reponse_non_json_est_une_ignorance(monkeypatch, capsys):
    m = monde()
    m["journal"] = b""
    double = GitHub(m)
    monkeypatch.setattr(cl, "gh", lambda *a: (
        b"<html>" if a[1:2] == (f"{D}/rules/branches/main",) else double(*a)))
    assert cl.main([str(PR), "--sha", TETE]) == 2
    assert "illisible" in capsys.readouterr().err



def test_les_empreintes_sont_celles_du_contenu_servi(monkeypatch, capsys):
    m = monde()
    del m["contenus"]["tests/HISTORICAL-MANIFEST.json"]
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert bloc["empreintes"] == {
        "docs/machine/MUTATION-EXECUTION.json":
            hashlib.sha256(b"artefact").hexdigest(),
        "docs/tranches/2026-09-16-x.md": hashlib.sha256(b"brief").hexdigest(),
        "tests/HISTORICAL-MANIFEST.json": None,
    }


def test_le_cout_somme_les_seuls_jobs_heberges_et_lit_les_appels(
        monkeypatch, capsys):
    _, bloc, _ = lancer(monkeypatch, capsys, monde(), "--sha", TETE)
    assert bloc["cout"]["minutes_hebergees"] == 6.0
    assert bloc["cout"]["appels_modele"] == 3
    qa = [j for j in bloc["cout"]["jobs"] if j["nom"] == "qa / qa"][0]
    assert qa["heberge"] is False and qa["duree_s"] == 110


@pytest.mark.parametrize("journal,appels", [
    (b"x QA: BLOCK  (3/4 morceaux PASS \xc2\xb7 1 BLOCK)\n", 4),
    (b"x QA: 13 fichiers modifi\xc3\xa9s \xe2\x80\x94 au-del\xc3\xa0\n", 0),
    (b"x QA: INCOMPLET  (0/5 morceaux PASS \xc2\xb7 d\xc3\xa9faut du "
     b"d\xc3\xa9coupeur)\n", 0),
    (b"x tranche_brief: refus\n", None),
])
def test_le_journal_du_gate_donne_les_appels_ou_rien(monkeypatch, capsys,
                                                     journal, appels):
    _, bloc, _ = lancer(monkeypatch, capsys, monde(journal=journal),
                        "--sha", TETE)
    assert bloc["cout"]["appels_modele"] == appels


def test_une_duree_inconnue_rend_le_total_inconnu(monkeypatch, capsys):
    m = monde()
    m["jobs"][0]["completed_at"] = None
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert bloc["cout"]["minutes_hebergees"] is None


def test_le_cout_couvre_tous_les_sha_de_la_pr(monkeypatch, capsys):
    m = monde()
    m["vue"]["commits"] = [{"oid": AUTRE}, {"oid": TETE}]
    double = GitHub(m)
    monkeypatch.setattr(cl, "gh", double)
    cl.main([str(PR), "--sha", TETE])
    lus = [a[1] for a in double.appels if "head_sha=" in a[1]]
    assert lus == [f"{D}/actions/runs?head_sha={AUTRE}",
                   f"{D}/actions/runs?head_sha={TETE}"]


def _merge(m):
    m = copy.deepcopy(m)
    m["vue"].update(state="MERGED", mergedAt="2026-09-16T10:10:00Z",
                    mergeCommit={"oid": MERGE}, mergeable="UNKNOWN",
                    mergeStateStatus="UNKNOWN")
    return m


def test_apres_merge_le_bloc_porte_le_delai_depuis_le_scellement(
        monkeypatch, capsys):
    code, bloc, _ = lancer(monkeypatch, capsys, _merge(monde()))
    assert code == 0
    #: Rejoué après coup ; l'intégrabilité n'y est plus un motif.
    assert bloc["merge_autonome"] == {"permis": True, "motifs": [],
                                      "rejoue_apres_merge": True}
    assert bloc["merge"]["commit"] == MERGE
    assert bloc["delais_s"] == {"scellement_vers_merge": 600,
                                "merge_vers_demande_checkpoint": None}


def test_la_demande_de_checkpoint_qui_cite_le_merge_est_mesuree(
        monkeypatch, capsys):
    m = _merge(monde(issues=[
        {"number": n, "created_at": f"2026-09-16T{h}:00Z", "body": b}
        for n, h, b in [(3, "09:00", AUTRE), (5, "12:10", f"x {MERGE}"),
                        (4, "11:10", f"par {MERGE}"), (6, "10:30", None)]]))
    _, bloc, _ = lancer(monkeypatch, capsys, m)
    assert bloc["demande_checkpoint"] == {
        "issue": 4, "soumise_a": "2026-09-16T11:10:00Z"}
    assert bloc["delais_s"]["merge_vers_demande_checkpoint"] == 3600


def test_une_pr_ouverte_n_a_ni_delai_ni_demande(monkeypatch, capsys):
    double = GitHub(monde())
    monkeypatch.setattr(cl, "gh", double)
    cl.main([str(PR), "--sha", TETE])
    capsys.readouterr()
    assert not [a for a in double.appels if "issues" in a[1]]



def test_un_merge_qui_n_etait_pas_permis_se_voit_apres_coup(monkeypatch,
                                                            capsys):
    m = _merge(monde())
    m["fichiers"].append({"filename": "scripts/ci/test_scope.sh",
                          "previous_filename": None})
    m["checks"][1]["conclusion"] = "failure"
    code, bloc, err = lancer(monkeypatch, capsys, m)
    assert code == 1
    motifs = " | ".join(bloc["merge_autonome"]["motifs"])
    assert "scripts/ci/test_scope.sh" in motifs and "qa / qa" in motifs
    assert "non proprement intégrable" not in motifs
    assert bloc["merge_autonome"]["rejoue_apres_merge"] is True


@pytest.mark.parametrize("etat", ["CLOSED", "INCONNU"])
def test_une_pr_fermee_sans_merge_n_est_jamais_un_succes(monkeypatch, capsys,
                                                         etat):
    m = monde()
    m["vue"]["state"] = etat
    for args in ((), ("--sha", TETE)):
        code, bloc, err = lancer(monkeypatch, capsys, m, *args)
        assert code == 1 and bloc["merge_autonome"]["permis"] is False
        assert bloc["merge_autonome"]["rejoue_apres_merge"] is False
        assert f"PR non mergée et non ouverte : {etat}" in err


def test_aucun_job_n_est_pas_zero_minute_ni_zero_appel(monkeypatch, capsys):
    _, bloc, _ = lancer(monkeypatch, capsys, monde(runs=[]), "--sha", TETE)
    assert bloc["cout"]["jobs"] == []
    assert bloc["cout"]["minutes_hebergees"] is None
    assert bloc["cout"]["appels_modele"] is None


def test_sans_job_du_gate_les_appels_sont_inconnus(monkeypatch, capsys):
    m = monde()
    m["jobs"] = m["jobs"][:1]
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert bloc["cout"]["minutes_hebergees"] == 6.0
    assert bloc["cout"]["appels_modele"] is None


@pytest.mark.parametrize("champ,valeur,erreur", [
    ("commits", [{}], "KeyError"), ("labels", None, "TypeError")])
def test_une_forme_inattendue_est_une_erreur_nommee(monkeypatch, capsys,
                                                    champ, valeur, erreur):
    m = monde()
    m["vue"][champ] = valeur
    code, bloc, err = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert code == 3 and bloc is None
    assert "ERREUR DU PROGRAMME" in err and erreur in err


def _job(i, nom, tentative, debut, fin, hote=True, runner=7):
    return {"id": i, "name": nom, "run_attempt": tentative,
            "conclusion": "success", "runner_id": runner,
            "labels": ["ubuntu-24.04"] if hote else ["self-hosted", "vps"],
            "started_at": f"2026-09-16T{debut}Z",
            "completed_at": f"2026-09-16T{fin}Z"}


def _qa(n):
    return f"x QA: PASS  ({n}/{n} morceaux PASS)\n".encode()


def test_sans_relance_chaque_job_compte_et_aucun_n_est_reutilise(
        monkeypatch, capsys):
    _, bloc, _ = lancer(monkeypatch, capsys, monde(), "--sha", TETE)
    assert [j["reutilise"] for j in bloc["cout"]["jobs"]] == [False, False]
    assert bloc["cout"]["minutes_hebergees"] == 6.0


def test_un_job_reussi_reliste_apres_relance_ciblee_ne_compte_qu_une_fois(
        monkeypatch, capsys):
    """La forme servie par GitHub pour #497 : `tests` réussi, gate relancé
    seul ; la tentative 2 relisté `tests` sous un autre identifiant, même
    exécution. Son journal n'est pas relu : la doublure stricte n'en sert
    aucun."""
    m = monde(jobs_par_run={11: [
        _job(21, "tests", 1, "21:47:38", "21:53:41"),
        _job(22, "qa / qa", 1, "21:53:44", "21:58:14", hote=False),
        _job(23, "qa / qa", 2, "21:58:35", "22:02:36", hote=False),
        _job(24, "tests", 2, "21:47:38", "21:53:41")]},
        journaux={22: _qa(5), 23: _qa(5)})
    m["runs"] = [{"id": 11, "name": "tests"}]
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert [j["reutilise"] for j in bloc["cout"]["jobs"]] == \
        [False, False, False, True]
    assert bloc["cout"]["minutes_hebergees"] == round(363 / 60, 2)
    assert bloc["cout"]["appels_modele"] == 10


def test_un_gate_reussi_reutilise_n_est_ni_relu_ni_recompte(monkeypatch,
                                                           capsys):
    m = monde(jobs_par_run={11: [
        _job(21, "tests", 1, "10:00:00", "10:05:00"),
        _job(22, "qa / qa", 1, "10:05:10", "10:07:00", hote=False),
        _job(23, "tests", 2, "10:10:00", "10:16:00"),
        _job(24, "qa / qa", 2, "10:05:10", "10:07:00", hote=False)]},
        journaux={22: _qa(4)})
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert bloc["cout"]["minutes_hebergees"] == 11.0
    assert bloc["cout"]["appels_modele"] == 4


@pytest.mark.parametrize("modifier", [
    lambda j: j.update(started_at="2026-09-16T10:10:00Z",
                       completed_at="2026-09-16T10:16:00Z"),
    lambda j: j.update(runner_id=8),
    lambda j: j.update(name="autre"),
], ids=["autres-heures", "autre-runner", "autre-job"])
def test_une_execution_reelle_de_plus_compte_chaque_fois(monkeypatch, capsys,
                                                         modifier):
    """Relance complète, ou un autre job : autre exécution, donc comptée."""
    second = _job(23, "tests", 2, "10:00:00", "10:05:00")
    modifier(second)
    m = monde(jobs_par_run={11: [_job(21, "tests", 1, "10:00:00",
                                      "10:05:00"), second]}, journaux={})
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert not any(j["reutilise"] for j in bloc["cout"]["jobs"])
    assert bloc["cout"]["minutes_hebergees"] == round(
        (300 + bloc["cout"]["jobs"][1]["duree_s"]) / 60, 2)
    assert bloc["cout"]["appels_modele"] is None


def test_une_meme_heure_dans_deux_runs_differents_compte_deux_fois(
        monkeypatch, capsys):
    m = monde(runs=[{"id": 11, "name": "tests"}, {"id": 12, "name": "tests"}],
              jobs_par_run={11: [_job(21, "tests", 1, "10:00:00", "10:05:00")],
                            12: [_job(31, "tests", 1, "10:00:00",
                                      "10:05:00")]}, journaux={})
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert bloc["cout"]["minutes_hebergees"] == 10.0


def test_des_jobs_sans_heure_ne_sont_jamais_fusionnes(monkeypatch, capsys):
    """Sans début ni fin, rien n'établit une même exécution : aucun n'est
    écarté, et le total reste inconnu."""
    a = _job(21, "tests", 1, "10:00:00", "10:05:00")
    b = dict(a, id=23, run_attempt=2)
    a["started_at"] = b["started_at"] = None
    m = monde(jobs_par_run={11: [a, b]}, journaux={})
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert not any(j["reutilise"] for j in bloc["cout"]["jobs"])
    assert bloc["cout"]["minutes_hebergees"] is None


def test_la_forme_de_497_sur_deux_sha_rend_11_47(monkeypatch, capsys):
    """Les durées servies par GitHub pour #497 : 363 s au premier SHA —
    relisté une fois après la relance du gate —, 325 s au second."""
    m = monde(runs_par_sha={AUTRE: [{"id": 11, "name": "tests"}],
                            TETE: [{"id": 12, "name": "tests"}]},
              jobs_par_run={
                  11: [_job(21, "tests", 1, "21:47:38", "21:53:41"),
                       _job(22, "qa / qa", 1, "21:53:44", "21:58:14", False),
                       _job(23, "qa / qa", 2, "21:58:35", "22:02:36", False),
                       _job(24, "tests", 2, "21:47:38", "21:53:41")],
                  12: [_job(31, "tests", 1, "22:10:38", "22:16:03"),
                       _job(32, "qa / qa", 1, "22:16:06", "22:20:07",
                            False)]},
              journaux={22: _qa(5), 23: _qa(5), 32: _qa(5)})
    m["vue"]["commits"] = [{"oid": AUTRE}, {"oid": TETE}]
    _, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert bloc["cout"]["minutes_hebergees"] == 11.47
    assert bloc["cout"]["appels_modele"] == 15


def _faux_gh(tmp_path, monkeypatch, corps):
    """Un exécutable `gh` en tête du PATH : il écrit son pid, puis `corps`."""
    binaire = tmp_path / "bin"
    binaire.mkdir()
    (binaire / "gh").write_text(
        f"#!/bin/sh\necho $$ > {tmp_path}/pid\n{corps}\n")
    (binaire / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{binaire}:{os.environ['PATH']}")


def test_un_gh_muet_est_arrete_au_delai(tmp_path, monkeypatch):
    _faux_gh(tmp_path, monkeypatch, "exec sleep 30")
    monkeypatch.setattr(cl, "DELAI_GH", 0.5)
    debut = time.monotonic()
    with pytest.raises(cl.Ignorance, match=r"aucune réponse en 0\.5 s"):
        cl.gh("api", "repos/x")
    assert time.monotonic() - debut < 10
    pid = int((tmp_path / "pid").read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_un_github_muet_rend_une_ignorance_sans_bloc(tmp_path, monkeypatch,
                                                      capsys):
    _faux_gh(tmp_path, monkeypatch, "exec sleep 30")
    monkeypatch.setattr(cl, "DELAI_GH", 0.5)
    assert cl.main([str(PR), "--sha", TETE]) == 2
    sortie = capsys.readouterr()
    assert "```json" not in sortie.out
    assert "IGNORANCE" in sortie.err and "aucune réponse" in sortie.err


def test_un_gh_qui_repond_a_temps_est_rendu_tel_quel(tmp_path, monkeypatch):
    _faux_gh(tmp_path, monkeypatch, "printf 'r\\351ponse'")
    assert cl.gh("api", "repos/x") == b"r\xe9ponse"


def test_un_gh_en_echec_reste_une_ignorance(tmp_path, monkeypatch):
    _faux_gh(tmp_path, monkeypatch, "echo 'HTTP 502' >&2; exit 1")
    with pytest.raises(cl.Ignorance, match="HTTP 502"):
        cl.gh("api", "repos/x")


def test_le_delai_est_passe_a_chaque_appel(monkeypatch):
    vus = []

    def run(argv, **kw):
        vus.append(kw.get("timeout"))
        return cl.subprocess.CompletedProcess(argv, 0, b"", b"")

    monkeypatch.setattr(cl.subprocess, "run", run)
    cl.gh("api", "repos/x")
    assert vus == [cl.DELAI_GH] and 0 < cl.DELAI_GH <= 300


# --- les appels réels au modèle : `QA-APPELS` fait foi quand le gate l'écrit --
#
# Mandat Vincent 2026-09-17 : une abstention redemandée est un appel réel de
# plus. Le décompte par morceaux ne vaut plus que pour les anciens journaux ;
# une valeur nouvelle absente, multiple, invalide ou contradictoire est une
# ignorance, jamais zéro.

def _nouveau(journal, **modifs):
    m = monde(journal=journal, **modifs)
    m["contenus"]["analysis/qa.py"] = NOUVEAU_GATE
    return m


@pytest.mark.parametrize("appels,attendu", [(3, 3), (4, 4), (5, 5)],
                         ids=["aucun-rejeu", "une-redemande",
                              "plusieurs-abstentions"])
def test_le_compteur_ecrit_par_le_gate_fait_foi(monkeypatch, capsys,
                                                appels, attendu):
    journal = (f"x QA-APPELS: {appels}\n"
               "x QA: PASS  (3/3 morceaux PASS)\n").encode()
    _, bloc, err = lancer(monkeypatch, capsys, _nouveau(journal),
                          "--sha", TETE)
    assert bloc["cout"]["appels_modele"] == attendu, err


@pytest.mark.parametrize("journal", [
    b"x QA: PASS  (3/3 morceaux PASS)\n",
    b"x QA-APPELS: 3\nx QA-APPELS: 3\nx QA: PASS  (3/3 morceaux PASS)\n",
    b"x QA-APPELS: trois\nx QA: PASS  (3/3 morceaux PASS)\n",
    b"x QA-APPELS: 2\nx QA: PASS  (3/3 morceaux PASS)\n",
    b"x QA-APPELS: 7\nx QA: PASS  (3/3 morceaux PASS)\n",
    b"x QA: 13 fichiers modifi\xc3\xa9s\n",
    b"x QA: PASS  (3/3 morceaux PASS)\nx QA-APPELS: 3\n",
    b"x QA-APPELS: 3\nx QA: PASS  (3/3 morceaux PASS)\nx QA: PASS\n",
], ids=["absente", "multiple", "invalide", "moins-que-les-morceaux",
        "plus-qu-une-redemande-par-morceau", "absente-sur-un-refus",
        "apres-la-ligne-qa", "deux-lignes-qa"])
def test_un_compteur_nouveau_douteux_est_une_ignorance(monkeypatch, capsys,
                                                        journal):
    code, bloc, err = lancer(monkeypatch, capsys, _nouveau(journal),
                             "--sha", TETE)
    assert (code, bloc) == (2, None), err
    assert "QA-APPELS" in err, err


def test_un_ancien_gate_qui_ecrit_un_compteur_est_une_ignorance(
        monkeypatch, capsys):
    journal = b"x QA-APPELS: 3\nx QA: PASS  (3/3 morceaux PASS)\n"
    code, bloc, err = lancer(monkeypatch, capsys, monde(journal=journal),
                             "--sha", TETE)
    assert (code, bloc) == (2, None), err


def test_un_nouveau_gate_refuse_avant_le_modele_compte_zero(monkeypatch,
                                                            capsys):
    journal = b"x QA-APPELS: 0\nx QA: 13 fichiers modifi\xc3\xa9s\n"
    _, bloc, _ = lancer(monkeypatch, capsys, _nouveau(journal), "--sha", TETE)
    assert bloc["cout"]["appels_modele"] == 0


def test_un_nouveau_gate_qui_leve_apres_des_appels_les_compte(monkeypatch,
                                                              capsys):
    journal = b"x QA-APPELS: 2\nx QA: INCOMPLET \xe2\x80\x94 le gate a lev\xc3\xa9\n"
    _, bloc, _ = lancer(monkeypatch, capsys, _nouveau(journal), "--sha", TETE)
    assert bloc["cout"]["appels_modele"] == 2


def test_un_job_qa_reutilise_apres_relance_ciblee_n_est_pas_recompte(
        monkeypatch, capsys):
    """`tests` relancé seul : la tentative 2 reliste le gate déjà exécuté.
    Son journal n'est pas relu — la doublure stricte n'en sert aucun."""
    m = _nouveau(b"", jobs_par_run={11: [
        _job(21, "tests", 1, "21:47:38", "21:53:41"),
        _job(22, "qa / qa", 1, "21:53:44", "21:58:14", hote=False),
        _job(23, "tests", 2, "22:00:00", "22:06:00"),
        _job(24, "qa / qa", 2, "21:53:44", "21:58:14", hote=False)]},
        journaux={22: b"x QA-APPELS: 6\nx QA: PASS  (5/5 morceaux PASS)\n"})
    _, bloc, err = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert [j["reutilise"] for j in bloc["cout"]["jobs"]] == \
        [False, False, False, True], err
    assert bloc["cout"]["appels_modele"] == 6


def test_la_cloture_de_507_additionne_l_ancien_et_le_nouveau_gate(
        monkeypatch, capsys):
    """« Reprendre une abstention QA » (#507) : première soumission jugée
    par un gate sans compteur (1 morceau, aucune abstention), la suivante
    par un gate qui l'écrit. Chaque job est lu avec le gate de SON SHA."""
    m = monde(runs_par_sha={AUTRE: [{"id": 10, "name": "tests"}],
                            MERGE: [{"id": 12, "name": "tests"}],
                            TETE: [{"id": 11, "name": "tests"}]},
              jobs_par_run={
                  10: [_job(30, "qa / qa", 1, "13:02:00", "13:03:50",
                            hote=False)],
                  12: [_job(32, "qa / qa", 1, "14:19:30", "14:23:00",
                            hote=False)],
                  11: [_job(31, "qa / qa", 1, "15:00:00", "15:02:00",
                            hote=False)]},
              journaux={30: b"x QA: PASS  (1/1 morceaux PASS)\n",
                        # `623cd4f` : le compteur, puis `---`, puis `QA:`.
                        32: b"x QA-APPELS: 2\nx \nx ---\n"
                            b"x QA: BLOCK  (1/2 morceaux PASS \xc2\xb7 1 BLOCK)\n",
                        31: b"x QA-APPELS: 4\nx QA: PASS  (4/4 morceaux PASS)\n"},
              contenus_par_sha={AUTRE: {"analysis/qa.py": ANCIEN_GATE},
                                MERGE: {"analysis/qa.py": NOUVEAU_GATE},
                                TETE: {"analysis/qa.py": NOUVEAU_GATE}})
    m["vue"]["commits"] = [{"oid": AUTRE}, {"oid": MERGE}, {"oid": TETE}]
    m["contenus"].pop("analysis/qa.py")
    _, bloc, err = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert bloc["cout"]["appels_modele"] == 7, err
