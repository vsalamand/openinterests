"""LE REDÉMARRAGE PROVOQUÉ SUR LE JOURNAL PROLONGÉ D'UNE CAMPAGNE ANTÉRIEURE.

Mandat Vincent du 2026-09-21 : le redémarrage avec position ouverte se
mesure le jour même, sur le même compte, et les fills des campagnes
précédentes restent attribués à LEURS identités, jamais reclassés en
silence. Le mécanisme retenu est le plus simple qui se vérifie : le journal
L1 du run de redémarrage PROLONGE celui de la campagne RUN publiée
(`data/probe/testnet/testnet-l3-r9-20260921/`), si bien que les accusés
`cloid ↔ oid` de cette campagne sont dans le préfixe que la genèse ancre.

Ces scènes rejouent les données publiées — le journal réel, les fills réels
— sur la doublure : aucun réseau.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_probe_pilot as TP                                     # noqa: E402
from crash_harness import SimulatedCrash                          # noqa: E402
from exchange_double import ExchangeDouble                        # noqa: E402
from openinterests.research.machine import flat_proven as FP      # noqa: E402
from openinterests.research.machine import probe as R             # noqa: E402
from openinterests.research.machine import probe_pilot as PL      # noqa: E402
from openinterests.research.machine import recovery as REC        # noqa: E402
from openinterests.research.machine.wiring import Wiring          # noqa: E402

RUN = (Path(__file__).resolve().parents[1]
       / "data/probe/testnet/testnet-l3-r9-20260921/tentative-1")


@pytest.fixture(autouse=True)
def _an_arbitrary_clean_tree(tmp_path_factory, monkeypatch):
    monkeypatch.setattr(R, "_TREE", TP._plant(tmp_path_factory.mktemp("arbre")))


def _published_fills() -> list:
    """Les fills bruts que l'exchange a rendus à la fin de la campagne RUN :
    ses propres exécutions, et les cinq du 2026-09-12."""
    lignes = [json.loads(l) for l in open(RUN / "transcript.jsonl",
                                          encoding="utf-8")]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    return [l["body"] for l in lignes if l.get("kind") == "answer"
            and appels.get(l.get("call_seq"), {}).get("verb")
            == "userFillsByTime"][-1]


def _restart_then_recover(tmp_path, after_the_crash=None):
    journal = tmp_path / "journal.jsonl"
    journal.write_bytes((RUN / "journal.jsonl").read_bytes())
    die, codes, fermer = TP._mort_simulee(tmp_path)
    sonde = TP._probe(candidate="sonde-L3-r9@redemarrage")
    double = ExchangeDouble(script=TP._trace(sonde), **TP.SCENE_DE_COMPTE)
    double.fills = [dict(f) for f in _published_fills()]
    piece = TP._campagne(tmp_path, probe=sonde, double=double, die=die)
    try:
        with pytest.raises(SimulatedCrash):
            piece["pilot"].run(restart=True)
    finally:
        fermer()
    assert codes == [PL.RESTART_EXIT_CODE], "le redémarrage n'a pas eu lieu"
    assert abs(double.position) > 0, "aucune position laissée ouverte"
    if after_the_crash is not None:
        after_the_crash(double)
    directory = piece["pilot"].directory
    REC.recover(directory=directory, journal_path=journal,
                transport=Wiring(network=sonde.network,
                                 account_address=sonde.account,
                                 signer=double, http=double).transport,
                plan=sonde.plan, candidate=sonde.label)
    verdict = FP.verdict(directory=directory, journal_path=journal,
                         plan=sonde.plan, probes_left=0)
    return verdict, double, journal


def test_the_published_run_journal_carries_the_identities_of_its_fills():
    """Le mécanisme se vérifie sur les données : chaque fill de la campagne
    RUN daté du 2026-09-21 a son `oid` accusé dans son journal publié."""
    acks = {l["oid"] for l in map(json.loads, open(
        RUN / "journal.jsonl", encoding="utf-8")) if l["event"] == "ack"}
    recents = {f["oid"] for f in _published_fills()
               if f["time"] > 1789900000000}
    assert recents and recents <= acks


def test_a_restart_on_the_continued_journal_proves_the_position_flat(
        tmp_path):
    """La mort provoquée laisse une position ouverte ; la reprise la solde ;
    le lecteur final prouve la position nulle en ATTRIBUANT les fills de la
    campagne RUN aux identités du préfixe ancré — et il les compte."""
    verdict, double, journal = _restart_then_recover(tmp_path)
    assert verdict["state"] == FP.FLAT_PROVEN, verdict.get("why")
    assert abs(double.position) <= 1e-12
    recents = {f["oid"] for f in _published_fills()
               if f["time"] > 1789900000000}
    assert verdict["prior_fills"] == sum(
        1 for f in _published_fills() if f["oid"] in recents)
    assert verdict["historical_fills"] == 5
    lignes = [json.loads(l) for l in journal.read_text().splitlines() if l]
    assert not [l for l in lignes if l["event"] == "undetermined"
                and "aucune intention" in (l.get("why") or "")], (
        "un fill d'une identité durable a été tenu pour inconnu")


def test_a_foreign_fill_after_the_crash_stays_an_orphan(tmp_path):
    """Le préfixe attribue ce qu'il accuse, et rien d'autre : un fill que
    personne n'a accusé, daté dans la fenêtre, reste orphelin."""
    def etranger(double):
        double.fills.append({"coin": "ETH", "px": "1.0", "sz": "0.001",
                             "oid": 424242, "tid": 9, "hash": "0x9",
                             "time": int(time.time() * 1000)})
    verdict, _double, _journal = _restart_then_recover(
        tmp_path, after_the_crash=etranger)
    assert verdict["state"] != FP.FLAT_PROVEN
    assert "orphelin" in (verdict.get("why") or "")
    assert "424242" in verdict["why"], "l'orphelin nommé n'est pas l'étranger"
