"""UNE SESSION SCALEWAY, PLUSIEURS CAMPAGNES — et une seule unité horaire.

Scaleway facture chaque ressource à l'heure entamée. Une instance par
campagne a coûté quatre unités pour deux heures de calcul réel le
2026-09-17. La session devient l'unité économique : plusieurs campagnes
séquentielles et isolées sur la même machine, une expiration qui ne se
prolonge jamais en silence, et un rapport qui compte la session une fois.

Horloge simulée, API Scaleway STRICTE : un appel non déclaré fait échouer
le test au lieu de rendre une valeur plausible.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DEVBOX = REPO / "scripts" / "devbox"


def _module(nom):
    spec = importlib.util.spec_from_file_location(nom, DEVBOX / f"{nom}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


session = _module("session")

T0 = 1_789_000_000          # le début de facturation de toutes les scènes
MIN = 60


def _ouverte(bail_min=55, maintenant=T0):
    return session.ouvrir(serveur="srv-1", ip="ip-1", volume="vol-1",
                          bail_s=bail_min * MIN, maintenant=maintenant)


def _campagne(s, nom, debut, duree_min=18):
    session.demarrer(s, nom, duree_min * MIN, debut)
    session.battre(s, debut + 60)
    session.terminer(s, "succes", debut + duree_min * MIN)
    return s


# ============================================================================
# LE REGISTRE : ADMISSION, VERROU, COMPTABILITÉ
# ============================================================================

def test_trois_campagnes_ne_creent_qu_une_instance_et_une_suppression():
    """PREUVE 1. Trois campagnes dans une fenêtre de moins de 60 minutes :
    une seule instance, supprimée une seule fois, une seule unité."""
    s = _ouverte()
    for n, debut in enumerate((T0 + 60, T0 + 17 * MIN, T0 + 33 * MIN), 1):
        _campagne(s, f"c{n}", debut, duree_min=15)
    session.fermer(s, T0 + 50 * MIN)
    assert s["compteur"] == 3 and len(s["campagnes"]) == 3
    assert s["ressources"] == {"serveur": "srv-1", "ip": "ip-1",
                               "volume": "vol-1"}
    assert s["etat"] == "inactive"
    assert [c["issue"] for c in s["campagnes"]] == ["succes"] * 3


def test_une_seconde_campagne_est_refusee_tant_que_le_verrou_tient():
    """PREUVE 2. Une seule campagne à la fois : le verrou est le registre,
    pas une intention."""
    s = _ouverte()
    session.demarrer(s, "c1", 18 * MIN, T0 + 60)
    with pytest.raises(session.Refus) as refus:
        session.demarrer(s, "c2", 18 * MIN, T0 + 120)
    assert "c1" in str(refus.value)
    session.terminer(s, "succes", T0 + 10 * MIN)
    session.demarrer(s, "c2", 18 * MIN, T0 + 11 * MIN)
    assert s["verrou"]["campagne"] == "c2"


@pytest.mark.parametrize("depart,admise", [
    (T0 + 30 * MIN, True),          # 18 min + 5 de nettoyage tiennent
    (T0 + 33 * MIN, False),         # il ne reste que 22 min
    (T0 + 54 * MIN, False),
])
def test_une_campagne_qui_ne_tient_pas_avant_l_expiration_est_refusee(
        depart, admise):
    """PREUVE 4. La fenêtre restante doit couvrir la durée bornée ET la
    marge de nettoyage. On ne tue pas une campagne pour tenir l'heure : on
    refuse de la démarrer trop tard."""
    s = _ouverte()
    ok, motif = session.admet(s, 18 * MIN, depart)
    assert ok is admise, motif
    if not admise:
        assert "expiration" in motif
        with pytest.raises(session.Refus):
            session.demarrer(s, "c1", 18 * MIN, depart)


def test_une_expiration_ne_se_prolonge_pas_en_silence():
    """L'expiration absolue est le garde-fou : toute extension porte son
    motif, et l'expiration d'origine reste lisible."""
    s = _ouverte()
    origine = s["expire_a"]
    session.prolonger(s, 20, "seconde campagne", T0 + 30 * MIN)
    assert s["expire_a"] == origine + 20 * MIN
    assert s["prolongations"] == [{"minutes": 20, "motif": "seconde campagne",
                                   "a": T0 + 30 * MIN}]


def test_une_creation_partielle_est_nettoyee():
    """PREUVE 6. Un serveur créé sans son IP, ou une panne pendant la
    suppression : ce qui existe est nommé pour être supprimé, et la session
    n'est jamais déclarée active."""
    s = session.ouvrir(serveur="srv-1", ip=None, volume=None,
                       bail_s=55 * MIN, maintenant=T0)
    assert s["etat"] == "nettoyage"
    assert session.a_nettoyer(s) == [("serveur", "srv-1")]
    with pytest.raises(session.Refus):
        session.demarrer(s, "c1", 18 * MIN, T0 + 60)


def test_les_bornes_sont_ecrites_une_seule_fois():
    """La borne d'orphelin est la même des deux côtés : le registre et le
    balayeur indépendant, qui ne peut pas importer le registre."""
    balayeur = _module("sweeper")
    assert balayeur.ORPHELIN == session.ORPHELIN_S


# ============================================================================
# CE QUI SE PERD, CE QUI SE TAIT — les quatre défauts fondés de #514
# ============================================================================

def _registre(tmp_path, **champs):
    """Un registre écrit à la main, à l'état voulu."""
    chemin = tmp_path / "session.json"
    base = session.ouvrir(serveur="srv-1", ip="ip-1", volume="vol-1",
                          bail_s=55 * MIN, maintenant=T0)
    base.update(champs)
    chemin.write_text(json.dumps(base), encoding="utf-8")
    return chemin


def test_deux_ecritures_concurrentes_ne_se_perdent_pas(tmp_path):
    """DÉFAUT 1 de #514. Le battement et la terminaison faisaient chacun
    un cycle lire-muter-écrire sans verrou : la seconde écriture repartait
    d'un état déjà périmé et écrasait la première.

    SCÈNE ORDONNÉE, SANS TEMPORISATION-ORACLE : le test PREND le verrou,
    lance `battre` (qui doit donc attendre), écrit sa propre mutation,
    relâche, puis joint. Si `battre` avait lu avant d'attendre, la mutation
    du test serait perdue — c'est exactement ce qui est vérifié.
    """
    chemin = _registre(tmp_path, verrou={"campagne": "c1", "depuis": T0,
                                         "battement": T0})
    with session.exclusif(str(chemin)):
        fils = subprocess.Popen(
            ["python3", str(DEVBOX / "session.py"), "battre", str(chemin),
             f"maintenant={T0 + 300}"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        etat = json.loads(chemin.read_text())
        etat["campagnes"].append({"id": "c1", "debut": T0, "fin": T0 + 200,
                                  "issue": "succes"})
        chemin.write_text(json.dumps(etat), encoding="utf-8")
    assert fils.wait(timeout=30) == 0, fils.communicate()[1]
    final = json.loads(chemin.read_text())
    assert final["verrou"]["battement"] == T0 + 300, "battement perdu"
    assert final["campagnes"][-1]["fin"] == T0 + 200, "terminaison perdue"


def test_une_ecriture_du_registre_est_atomique(tmp_path):
    """Un arrêt brutal ne laisse jamais un registre tronqué : l'écriture
    passe par un fichier temporaire, puis un remplacement atomique."""
    chemin = _registre(tmp_path)
    vus = []
    original = session.os.replace

    def replace(source, cible, _vus=vus):
        _vus.append((Path(source).name, Path(cible).name))
        return original(source, cible)

    session.os.replace = replace
    try:
        session.enregistrer(json.loads(chemin.read_text()), str(chemin))
    finally:
        session.os.replace = original
    assert vus and vus[0][1] == "session.json" and vus[0][0] != "session.json"
    assert json.loads(chemin.read_text())["id"]


def test_ouvrir_refuse_d_ecraser_une_session_qui_n_est_pas_inactive(tmp_path):
    """Constat du gate : le refus vivait dans le shell seul. Un appel direct
    au verbe `ouvrir` sur une session active doit refuser lui-même."""
    chemin = _registre(tmp_path)
    avant = chemin.read_text()
    fait = subprocess.run(
        ["python3", str(DEVBOX / "session.py"), "ouvrir", str(chemin),
         "serveur=srv-2", "ip=ip-2", "volume=vol-2", f"maintenant={T0 + 60}"],
        capture_output=True, text=True)
    assert fait.returncode != 0 and "inactive" in fait.stderr, fait.stderr
    assert chemin.read_text() == avant, "la session vivante a été écrasée"
    session.fermer(json.loads(avant), T0 + 60)
