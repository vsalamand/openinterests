"""LA SÉANCE RÉELLE AVANT LA MACHINE (Vincent, 2026-11-22): `oi-dev.sh up` ne crée rien sans la preuve datée de la séance
réelle sur la tête de main, ou un motif dit et gardé."""
import subprocess
from pathlib import Path

from tests.devbox_double import mac, oi  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]


def _head():
    return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "origin/main"], capture_output=True, text=True,
                          check=True).stdout.strip()


def test_up_refuse_sans_seance_ni_motif_et_ne_cree_rien(mac, monkeypatch, tmp_path):
    monkeypatch.delenv("OI_DEV_SANS_SEANCE")
    fait = oi("up", "55")
    assert fait.returncode != 0
    assert "aucune séance réelle" in fait.stderr
    log = tmp_path / "scw.log"
    assert not log.exists() or "server create" not in log.read_text()


def test_up_accepte_la_preuve_de_la_tete(mac, monkeypatch, tmp_path):
    monkeypatch.delenv("OI_DEV_SANS_SEANCE")
    seances = tmp_path / "state" / "seances"
    seances.mkdir()
    (seances / _head()).write_text("2026-11-22 entrée complète, page ouverte, relue chez Hyperliquid\n")
    fait = oi("up", "55")
    assert fait.returncode == 0, fait.stderr
    assert "séance réelle de" in fait.stdout


def test_un_motif_est_garde(mac, monkeypatch, tmp_path):
    monkeypatch.setenv("OI_DEV_SANS_SEANCE", "essai d'outil")
    assert oi("up", "55").returncode == 0
    assert "essai d'outil" in (tmp_path / "state" / "sans-seance.log").read_text()
