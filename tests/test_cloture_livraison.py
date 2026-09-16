"""LE BLOC DE CLÔTURE ET LE DROIT AU MERGE AUTONOME — sur un GitHub simulé.

La doublure est STRICTE : un appel qu'elle ne connaît pas fait échouer le
test au lieu de rendre une valeur plausible. Le programme ne lit rien
d'autre que ce que cette doublure sert : si une valeur du bloc changeait
sans que la doublure change, c'est qu'elle viendrait d'ailleurs.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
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
        "checks": [
            {"name": "tests", "head_sha": TETE, "status": "completed",
             "conclusion": "success", "started_at": "2026-09-16T10:01:00Z",
             "completed_at": "2026-09-16T10:07:00Z"},
            {"name": "qa / qa", "head_sha": TETE, "status": "completed",
             "conclusion": "success", "started_at": "2026-09-16T10:07:10Z",
             "completed_at": "2026-09-16T10:09:00Z"}],
        "scelle": "2026-09-16T10:00:00Z",
        "runs": [{"id": 11, "name": "tests"}],
        "jobs": [
            {"id": 21, "name": "tests", "run_attempt": 1,
             "conclusion": "success", "labels": ["ubuntu-24.04"],
             "started_at": "2026-09-16T10:01:00Z",
             "completed_at": "2026-09-16T10:07:00Z"},
            {"id": 22, "name": "qa / qa", "run_attempt": 1,
             "conclusion": "success", "labels": ["self-hosted", "vps"],
             "started_at": "2026-09-16T10:07:10Z",
             "completed_at": "2026-09-16T10:09:00Z"}],
        "journal": b"2026-09-16T10:08:59Z \n---\n"
                   b"2026-09-16T10:08:59Z QA: PASS  (3/3 morceaux PASS)\n",
        "issues": [],
        "contenus": {"docs/machine/MUTATION-EXECUTION.json": b"artefact",
                     "tests/HISTORICAL-MANIFEST.json": b"manifeste",
                     "docs/tranches/2026-09-16-x.md": b"brief"},
    }
    m.update(modifs)
    return m


class GitHub:
    """La doublure stricte : chaque appel doit être déclaré, à l'identique."""

    def __init__(self, m: dict, pannes=()):
        self.m, self.pannes, self.appels = m, set(pannes), []

    def __call__(self, *argv):
        self.appels.append(argv)
        m = self.m
        if argv[:3] == ("pr", "view", str(PR)):
            assert argv[3:5] == ("-R", "vsalamand/openinterests"), argv
            return self._rendre("vue", json.dumps(m["vue"]).encode())
        assert argv[0] == "api", f"appel non déclaré : {argv}"
        chemin = argv[1]
        contenus = {f"{D}/contents/{c}?ref={m['vue']['headRefOid']}": v
                    for c, v in m["contenus"].items()}
        table = {
            f"{D}/rules/branches/main": json.dumps(m["regles"]).encode(),
            f"{D}/pulls/{PR}/files": _lignes(m["fichiers"]),
            f"{D}/contents/docs/v5/FREEZE.json?ref=main":
                json.dumps(m["gel"]).encode(),
            # GitHub sert TOUT commit existant, pas seulement la tête : une
            # tête jugée périmée se lit, et c'est au programme de refuser.
            **{f"{D}/commits/{sha}": json.dumps(
                {"commit": {"committer": {"date": m["scelle"]}}}).encode()
               for sha in (TETE, AUTRE)},
            **{f"{D}/commits/{sha}/check-runs": _lignes(m["checks"])
               for sha in (TETE, AUTRE)},
            f"{D}/issues?labels=demande-checkpoint&state=all":
                _lignes(m["issues"]),
            f"{D}/actions/jobs/22/logs": m["journal"],
            f"{D}/actions/runs/11/jobs?filter=all": _lignes(m["jobs"]),
            **contenus,
        }
        for c in m["vue"]["commits"]:
            table[f"{D}/actions/runs?head_sha={c['oid']}"] = (
                _lignes(m["runs"]) if c["oid"] == m["vue"]["headRefOid"]
                else b"")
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


# ============================================================================
# LE MERGE AUTONOME : PERMIS SEULEMENT QUAND TOUT TIENT
# ============================================================================

def test_une_pr_propre_verte_et_jugee_a_sa_tete_est_mergeable(
        monkeypatch, capsys):
    code, bloc, err = lancer(monkeypatch, capsys, monde(), "--sha", TETE)
    assert code == 0, err
    assert bloc["merge_autonome"] == {"permis": True, "motifs": []}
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


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", None])
def test_un_controle_requis_non_vert_refuse(monkeypatch, capsys, conclusion):
    m = monde()
    m["checks"][1]["conclusion"] = conclusion
    assert "qa / qa" in _refus(monkeypatch, capsys, m, "--sha", TETE)


def test_un_controle_requis_absent_refuse(monkeypatch, capsys):
    m = monde()
    m["checks"] = m["checks"][:1]
    motifs = _refus(monkeypatch, capsys, m, "--sha", TETE)
    assert "contrôle requis non vert : qa / qa (None)" in motifs


def test_un_controle_lu_sur_un_autre_sha_ne_compte_pas(monkeypatch, capsys):
    m = monde()
    m["checks"][1]["head_sha"] = AUTRE
    assert "qa / qa" in _refus(monkeypatch, capsys, m, "--sha", TETE)


def test_la_derniere_relance_d_un_controle_fait_foi(monkeypatch, capsys):
    """Un gate relancé par `--failed` : l'échec d'abord, le vert ensuite."""
    m = monde()
    echec = dict(m["checks"][1], conclusion="failure",
                 started_at="2026-09-16T10:07:09Z")
    m["checks"].insert(1, echec)
    code, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert code == 0
    m["checks"].reverse()
    code, bloc, _ = lancer(monkeypatch, capsys, m, "--sha", TETE)
    assert code == 0, "l'ordre de réponse ne décide pas : la date décide"


def test_aucun_controle_requis_lu_refuse(monkeypatch, capsys):
    """Une base sans contrôle requis ne rend pas tout mergeable."""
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


@pytest.mark.parametrize("chemin", [
    ".github/workflows/tests.yml",
    "deploy/run-qa.sh",
    "deploy/.trigger",
    "scripts/ci/tranche_brief.py",
    "analysis/qa.py",
    ".claude/skills/checkpoint/SKILL.md",
    "docs/PREREGISTRATIONS.jsonl",
    "docs/v5/FREEZE.json",
    "docs/LIVRAISON.md",
    "scripts/cloture_livraison.py",
    "tests/test_cloture_livraison.py",
    "docs/ROADMAP-V5.2.md",
    "docs/MACHINE-V2.md",
    ".env",
    "deploy/.env.example",
    "config/api_secret.txt",
    "keys/exec.pem",
])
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
    """Le cas nominal le porte déjà ; on le vérifie nommément."""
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


# ============================================================================
# L'IGNORANCE N'EST NI UN REFUS NI UN FEU VERT
# ============================================================================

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


# ============================================================================
# LE BLOC : CHAQUE VALEUR VIENT DE GITHUB OU D'UNE EMPREINTE
# ============================================================================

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
    assert bloc["merge_autonome"] is None
    assert bloc["merge"]["commit"] == MERGE
    assert bloc["delais_s"] == {"scellement_vers_merge": 600,
                                "merge_vers_demande_checkpoint": None}


def test_la_demande_de_checkpoint_qui_cite_le_merge_est_mesuree(
        monkeypatch, capsys):
    m = _merge(monde(issues=[
        {"number": 3, "created_at": "2026-09-16T09:00:00Z",
         "body": "autre merge " + AUTRE},
        {"number": 5, "created_at": "2026-09-16T12:10:00Z",
         "body": f"merge {MERGE}, relance"},
        {"number": 4, "created_at": "2026-09-16T11:10:00Z",
         "body": f"rendu possible par {MERGE}"},
        {"number": 6, "created_at": "2026-09-16T10:30:00Z", "body": None},
    ]))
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


def test_le_programme_n_ecrit_jamais_sur_github():
    """Lecture seule : aucun verbe d'écriture, aucune commande `gh` autre
    que `api` en GET et `pr view`."""
    source = (REPO / "scripts" / "cloture_livraison.py").read_text()
    for interdit in ("--method", "-X", "POST", "PATCH", "PUT", "DELETE",
                     "\"merge\",", "\"comment\"", "\"edit\""):
        assert interdit not in source, interdit
