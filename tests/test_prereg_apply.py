"""L'inscription des règles candidates déclarées dans le dépôt.

Ce qui compte ici : l'idempotence (le runner rejoue ce script à chaque
passe), le fait que le verrou du comex refuse VISIBLEMENT au lieu
d'avaler, et que la candidate réellement déclarée porte bien les champs
que l'invariant P3 exige — parce qu'une inscription sans signe attendu
par axe se raconte après coup.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research import prereg  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "prereg_apply", REPO / "analysis" / "prereg_apply.py")
pa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pa)

COMMON = dict(hypothesis="h", threshold="t", population="p",
              exclusions="x", metric="m")


def test_applying_twice_registers_once(tmp_path):
    """Le runner rejoue ce script à CHAQUE passe : une deuxième
    inscription dupliquerait la coupure train/test, ce qui la détruit."""
    reg = tmp_path / "prereg.jsonl"
    decls = (dict(name="cand", kind=prereg.CANDIDATE, axes={"funding": "-"},
                  ts="2026-08-23T20:00:00Z", **COMMON),)

    first = pa.apply(reg, decls, fixed_by="deadbeef")
    assert first["registered"] == ["cand"] and first["skipped"] == []

    second = pa.apply(reg, decls, fixed_by="deadbeef")
    assert second["registered"] == []
    assert second["skipped"] == [("cand", "déjà inscrite")]

    entries = [e for e in prereg.load(reg) if e.get("name") == "cand"]
    assert len(entries) == 1
    assert entries[0]["fixed_by"] == "deadbeef"
    assert not entries[0]["tampered"]


def test_the_comex_lock_refuses_visibly_rather_than_swallowing(tmp_path):
    """Un verrou qui refuse en silence est un verrou dont personne
    n'apprend qu'il a mordu — la classe de défaut habituelle. Le refus
    est rendu dans le compte-rendu, avec sa raison."""
    reg = tmp_path / "prereg.jsonl"
    pa.apply(reg, (dict(name="a", kind=prereg.CANDIDATE, axes={"oi": "+"},
                        ts="2026-08-23T20:00:00Z", **COMMON),))
    report = pa.apply(reg, (dict(name="b", kind=prereg.CANDIDATE,
                                 axes={"funding": "-"},
                                 ts="2026-08-24T20:00:00Z", **COMMON),))
    assert report["registered"] == []
    assert len(report["skipped"]) == 1
    name, why = report["skipped"][0]
    assert name == "b" and "a" in why and "un seul candidat" in why


def test_the_declared_candidate_carries_what_P3_requires():
    """L'invariant P3 (comex 2026-08-16, 4/4) : axes, signe attendu PAR
    AXE, forme, date de coupure. Les quatre sont ici, sur la candidate
    réellement déclarée — pas sur une doublure."""
    assert len(pa.CANDIDATES) >= 1
    c = pa.CANDIDATES[0]
    assert c["kind"] == prereg.CANDIDATE
    assert c["axes"] == {"spot_premium": "-", "funding": "-"}
    assert c["ts"].endswith("Z") and c["ts"].startswith("2026-")
    # La FORME est déclarée, et elle dit explicitement qu'aucune règle
    # vive ne bouge : un pré-enregistrement n'est pas un changement.
    assert "aucune règle vive modifiée" in c["hypothesis"]
    # Et l'origine en échantillon est NOMMÉE comme telle : c'est ce qui
    # justifie de rejuger hors échantillon plutôt que de conclure.
    assert "EN ÉCHANTILLON" in c["hypothesis"]


def test_only_one_candidate_is_declared_at_a_time():
    """Le verrou vit dans `register`, mais une déclaration à deux
    candidates ouvertes serait refusée à moitié en production et
    laisserait un registre à moitié appliqué — autant l'attraper ici."""
    kinds = [c for c in pa.CANDIDATES if c.get("kind") == prereg.CANDIDATE]
    assert len(kinds) == 1, [c["name"] for c in kinds]
