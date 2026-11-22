"""LE PLATEAU DES SCÈNES DEVBOX — un faux Scaleway, un faux ssh, un faux
registre, tous STRICTS.

Un appel non déclaré fait ÉCHOUER le test au lieu de rendre une valeur
plausible : une doublure permissive prouverait que la commande s'exécute,
jamais qu'elle fait ce qu'on croit. Les doublures portent la forme RÉELLE
de la CLI, relevée sur la machine du 2026-09-18 — `public_ips` et
`Volumes`, le volume qui n'apparaît qu'après la création et disparaît avec
le `terminate` qui l'emporte.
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


#: LE FAUX SCALEWAY RETIENT SON ÉTAT. Sans mémoire, « projet vide » était
#: vrai avant même la suppression, et les étiquettes posées n'étaient
#: jamais relues : les scènes prouvaient une ÉMISSION, jamais un EFFET.
#: `$OI_ETAT/` porte les objets ; `FAKE_SCW_PANNE` fait échouer les
#: lectures comme une clé refusée le ferait — un code 1 « introuvable » et
#: une panne d'appel ne se confondent pas.
FAUX_SCW = r"""#!/bin/sh
echo "$*" >> "$OI_FAKE_LOG"
E="$OI_ETAT"
mkdir -p "$E"
liste() {     # $1 = fichier d'objets, un par ligne
  [ -s "$E/$1" ] || { echo '[]'; return 0; }
  printf '['; sed 's/.*/{"id":"&","name":"&","address":"&"}/' "$E/$1" \
    | paste -sd, -; printf ']\n'
}
case "$*" in
  *" list "*|*" get "*)
    [ -z "$FAKE_SCW_PANNE" ] || { echo "HTTP 401 unauthorized" >&2; exit 1; } ;;
esac
case "$*" in
  *"instance server create"*)
    echo srv-1 > "$E/serveurs"; echo 1.2.3.4 > "$E/ips"
    [ -z "$FAKE_SANS_IP" ] || : > "$E/ips"
    [ -n "$FAKE_SANS_VOLUME" ] || echo vol-1 > "$E/volumes"
    echo '{"id":"srv-1","creation_date":"2026-09-17T20:00:00.00000Z"}' ;;
  *"instance server wait"*) exit 0 ;;
  *"instance server get srv-1 zone=fr-par-1 -o json"*)
    # LA FORME RÉELLE DE LA CLI, relevée le 2026-09-18 : `public_ips` et
    # `Volumes`, jamais `public_ip` ni `volumes`.
    if [ -n "$FAKE_SANS_IP" ]; then echo '{"public_ips":[],"Volumes":{}}'
    else echo '{"public_ips":[{"address":"1.2.3.4"}],"Volumes":{"0":{"id":"vol-1"}}}'; fi ;;
  *"instance server get srv-1 zone=fr-par-1")
    [ -n "$FAKE_STUCK" ] || { [ -s "$E/serveurs" ] || exit 1; } ;;
  *"instance server update srv-1"*)
    [ -z "$FAKE_UPDATE_FAILS" ] || exit 1
    if [ -n "$FAKE_UPDATE_AFTER" ] && [ -f "$E/pose" ]; then exit 1; fi
    : > "$E/pose"
    printf '%s\n' "$*" > "$E/etiquettes"   # la DERNIÈRE pose, relisible
    echo '{}' ;;
  *"instance server terminate srv-1"*|*"instance server delete srv-1"*)
    # LA VRAIE CLI REFUSE une ressource absente, code non nul :
    # « Cannot find resource 'instance_server' with ID … » (usage réel).
    if [ -n "$FAKE_TERMINATE_ABSENT" ] || [ ! -s "$E/serveurs" ]; then
      echo "Cannot find resource 'instance_server' with ID 'srv-1'" >&2; exit 1
    fi
    : > "$E/serveurs"; : > "$E/ips"; : > "$E/volumes"; echo '{}' ;;
  *"instance server list zone=fr-par-1 -o json") liste serveurs ;;
  *"instance ip list zone=fr-par-1 -o json") liste ips ;;
  *"block volume list zone=fr-par-1 -o json")
    if [ -s "$E/volumes" ]; then
      printf '[{"id":"vol-1","status":"in_use","references":[{"product_resource_type":"instance_server","product_resource_id":"srv-1"}]}]\n'
    else echo '[]'; fi ;;
  *"instance image list zone=fr-par-1 -o json") liste images ;;
  *" list zone=fr-par-1 -o json") echo '[]' ;;
  *"server-type list"*) echo '[{"name":"PRO2-S","hourly_price":{"units":0,"nanos":223380000}}]' ;;
  *"jobs definition list -o json") echo '[{"name":"oi-dev-sweeper","id":"job-1"}]' ;;
  *"jobs run list"*)
    printf '[{"state":"%s","id":"%s"}]\n' "${FAKE_RUN_ETAT:-succeeded}" "${FAKE_RUN_ID:-run-1}" ;;
  *) echo "APPEL scw NON DÉCLARÉ: $*" >&2; exit 99 ;;
esac
"""

FAUX_SSH = r"""#!/bin/sh
shift 2            # -F <config>
echo "$*" >> "$OI_SSH_LOG"
# Une machine qui n'a jamais répondu : la vraie panne du 2026-09-18.
[ -z "$FAKE_SSH_INJOIGNABLE" ] || { echo "ssh: connect timeout" >&2; exit 255; }
# LA CAMPAGNE SIGNALE SON DÉMARRAGE, PUIS ATTEND SON SIGNAL DE LIBÉRATION.
# C'est ce qui rend la scène du battement perdu ordonnée : la tentative de
# battement a lieu pendant que la campagne tourne, jamais après sa fin.
if [ -n "${OI_SYNC:-}" ]; then
  : > "$OI_SYNC.demarree"
  n=0
  while [ ! -f "$OI_LIBERE" ] && [ "$n" -lt 600 ]; do n=$((n + 1)); sleep 0.05; done
  # UN SIGNAL JAMAIS REÇU N'EST PAS UN SUCCÈS : le repli échoue, il ne
  # laisse pas une temporisation décider du résultat.
  [ -f "$OI_LIBERE" ] || { echo "signal de libération jamais reçu" >&2; exit 97; }
fi
exit "${FAKE_SSH_ECHEC:-0}"
"""


@pytest.fixture
def mac(tmp_path, monkeypatch):
    binaire, etat = tmp_path / "bin", tmp_path / "state"
    binaire.mkdir()
    etat.mkdir()
    for nom, corps in (("scw", FAUX_SCW), ("ssh", FAUX_SSH)):
        fichier = binaire / nom
        fichier.write_text(corps)
        fichier.chmod(0o755)
    monkeypatch.setenv("PATH", f"{binaire}:{os.environ['PATH']}")
    monkeypatch.setenv("OI_DEV_STATE", str(etat))
    monkeypatch.setenv("OI_DEV_SANS_SEANCE", "scène de test")   # la séance réelle : `test_devbox_seance.py`
    monkeypatch.setenv("OI_FAKE_LOG", str(tmp_path / "scw.log"))
    monkeypatch.setenv("OI_ETAT", str(tmp_path / "scaleway"))
    monkeypatch.setenv("OI_SSH_LOG", str(tmp_path / "ssh.log"))
    monkeypatch.delenv("OI_SYNC", raising=False)   # scène ordonnée : opt-in
    monkeypatch.setenv("OI_LIBERE", str(etat / "battement"))
    monkeypatch.setenv("OI_DEV_SETTLE", "0")
    monkeypatch.setenv("OI_DEV_POLL", "0")
    monkeypatch.setenv("OI_DEV_TRIES", "3")
    monkeypatch.setenv("OI_DEV_GUARD", "0")      # pas de garde en test

    for var in ("FAKE_STUCK", "FAKE_UPDATE_FAILS", "FAKE_UPDATE_AFTER",
                "FAKE_SSH_ECHEC", "OI_DEV_LEDGER", "FAKE_SCW_PANNE",
                "FAKE_SANS_IP", "FAKE_SANS_VOLUME", "FAKE_TERMINATE_ABSENT",
                "FAKE_RUN_ETAT", "FAKE_RUN_ID", "FAKE_SSH_INJOIGNABLE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("OI_DEV_NO_REUSE", raising=False)
    return tmp_path


def oi(*args, **kw):
    return subprocess.run(["bash", str(DEVBOX / "oi-dev.sh"), *args],
                          capture_output=True, text=True, timeout=60, **kw)


def _journal(mac, nom):
    chemin = mac / nom
    return chemin.read_text() if chemin.exists() else ""
