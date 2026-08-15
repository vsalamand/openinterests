"""LE VOCABULAIRE STANDARD SE VÉRIFIE, IL NE SE RAPPELLE PAS.

Vincent, 2026-08-15 au matin : *"Tu utilises beaucoup de termes que je ne
connais pas. Tu peux utiliser les termes standards de la tech, product,
design, market, finance et trading ?"* — la règle est entrée dans
CLAUDE.md le jour même.

Le soir même : *"Ça veut dire quoi la sonde ? Pourquoi tu n'utilises pas
les termes standards comme on a convenu ? Je veux que cela soit inscrit
en dur dans le projet. C'est fatiguant de lire du charabia."* J'avais
réutilisé « sonde » quinze fois dans la journée qui a vu la règle
s'écrire.

C'est le même diagnostic que le plafond de fichiers du gate QA, un cran
plus loin : **une règle que l'agent doit se rappeler n'est pas une
règle.** Celle-ci tourne dans la suite de tests, donc elle bloque avant
le merge, sans moi.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests import glossary  # noqa: E402


def test_no_reader_document_uses_the_private_dialect():
    """Aucun document remis à un lecteur ne porte de mot maison.

    Ce que « remis à un lecteur » exclut est écrit dans le module et
    tient en deux cas : les archives datées, qui sont des comptes rendus
    de ce qui a été dit et se falsifieraient en étant réécrites, et les
    commentaires de code, que CLAUDE.md garde lisibles exprès.
    """
    offending = []
    for path in glossary.reader_docs():
        found = glossary.offences(path.read_text(encoding="utf-8"))
        if found:
            offending.append(
                glossary.report(found, str(path.relative_to(glossary.REPO))))
    assert not offending, (
        "Vocabulaire maison dans des documents qu'on remet à un "
        "lecteur.\n" + "\n".join(offending))


def test_the_glossary_is_the_one_recorded_in_claude_md():
    """Le module n'invente pas la liste, il exécute celle de CLAUDE.md.

    Deux implémentations d'une même décision divergent au premier
    changement — c'est le défaut de surface en double que ce projet paie
    en boucle. Ce test l'empêche dans le seul sens qui compte : un mot
    présent dans le module et absent de CLAUDE.md signifie que j'ai
    élargi la règle sans que Vincent l'ait écrite.
    """
    memory = (glossary.REPO / "CLAUDE.md").read_text(encoding="utf-8")
    # CLAUDE.md est à la ligne à 72 colonnes, donc « pré-enregistrement »
    # y est coupé en « pré- » + « enregistrement ». Chercher le mot brut
    # ferait échouer le test sur la mise en page et pas sur la règle.
    memory = re.sub(r"(\w)-\s+", r"\1-", re.sub(r"\s+", " ", memory)).lower()
    missing = [name for name, _pat, _repl in glossary.DIALECT
               if name.lower() not in memory]
    assert not missing, (
        "Ces mots sont bannis par le code sans l'être par CLAUDE.md : "
        f"{missing}")


def test_the_glossary_finds_the_word_that_started_this():
    """Un test qui ne peut pas échouer ne prouve rien.

    « sonde » est le mot exact que Vincent a relevé. S'il cessait d'être
    détecté, le premier test ci-dessus passerait au vert sans rien
    garantir — le défaut vert-par-absence, nommé dans les six questions
    du gate QA.
    """
    found = glossary.offences(
        "La sonde a tourné, puis j'ai relu le maillon de sélection.")
    names = {name for name, _repl, _n in found}
    assert names == {"sonde", "maillon"}, found
    assert glossary.offences("Le script de diagnostic a tourné.") == []


def test_a_word_in_backticks_is_named_not_used():
    """La distinction usage/mention, et sa limite.

    Sans elle, la section d'un document qui EXPLIQUE quel mot ne plus
    dire est impossible à écrire — le glossaire du dossier de revue a
    fait échouer son propre test. Avec une échappatoire trop large, le
    dialecte se reforme derrière le marqueur.

    La ligne : le mot ENTOURÉ de backticks est cité ; le même mot dans
    la phrase autour reste une faute.
    """
    assert glossary.offences("Le mot `sonde` est banni.") == []
    assert glossary.offences("`plancher` recouvrait trois notions.") == []
    # Le marqueur ne blanchit que ce qu'il entoure.
    found = glossary.offences("On dit `sonde`, mais la sonde a tourné.")
    assert [n for n, _r, _c in found] == ["sonde"], found
    assert found[0][2] == 1, found


def test_every_banned_word_carries_its_replacement():
    """Signaler un mot sans dire par quoi le remplacer ne sert à rien.

    Un garde-fou qui dit « non » sans dire « dis plutôt » se contourne
    par le premier synonyme venu, et le dialecte se reforme sous un
    autre nom.
    """
    for name, pattern, replacement in glossary.DIALECT:
        assert replacement and replacement != name, name
        re.compile(pattern)  # un motif illisible ne garde rien
