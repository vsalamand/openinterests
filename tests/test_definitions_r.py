"""PHASE 1g — les définitions canoniques de 1R et du R réalisé, hachées.

Le hash épinglé ici est la forme exécutable de « écrites et hachées » :
modifier le document sans passer par une nouvelle version du protocole
(invariant 10) casse ce test. La sortie légitime : bump de version DANS
le document, nouveau hash ICI, dans la même livraison, avec la mention
de ce que l'ancienne version invalidait.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DOC = REPO / "docs" / "DEFINITIONS-R.md"

#: sha256 de la version 1.0 (2026-08-30).
PINNED_SHA256 = "909b2579f5fcde0f90455cfcd0832fc70abcec6b3d101ebcb2e67eab82e5361a"


def test_the_definitions_are_hashed_and_unchanged():
    assert DOC.exists(), "docs/DEFINITIONS-R.md manquant"
    got = hashlib.sha256(DOC.read_bytes()).hexdigest()
    assert got == PINNED_SHA256, (
        "DEFINITIONS-R.md a changé sans nouvelle version du protocole — "
        f"sha256 {got}. Invariant 10 : bump de version dans le doc, "
        "nouveau hash ici, même livraison.")


def test_the_definitions_carry_the_three_terms_and_the_funding_clause():
    """Le contenu minimal que la roadmap exige : les trois définitions,
    et le funding inclus dans le R réalisé « sans exception »."""
    text = DOC.read_text(encoding="utf-8")
    assert "## 1R" in text
    assert "## R du portefeuille" in text
    assert "## R réalisé" in text
    assert "sans exception" in text
    # et l'écart assumé : le R d'aujourd'hui est un R papier modélisé
    assert "estimateur non calibré" in text
