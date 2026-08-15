"""LE VOCABULAIRE STANDARD — un seul dictionnaire, et un test qui le fait
respecter sans moi.

POURQUOI CE MODULE EXISTE
-------------------------
Le 2026-08-15, Vincent : *"Tu utilises beaucoup de termes que je ne
connais pas. Tu peux utiliser les termes standards de la tech, product,
design, market, finance et trading ?"* — puis, le soir même, après que
j'aie réutilisé « sonde » quinze fois dans la même journée : *"Pourquoi
tu n'utilises pas les termes standards comme on a convenu ? Je veux que
cela soit inscrit en dur dans le projet."*

La règle était écrite dans CLAUDE.md et je l'ai enfreinte le jour de son
écriture. Une règle que seul l'agent applique n'est pas une règle, c'est
une intention — et ce projet a déjà payé cette leçon assez souvent pour
en tirer la conséquence : **le seul garde-fou qui tient est celui qui
tourne sans l'agent.**

CE QUE LE TEST COUVRE, ET POURQUOI PAS PLUS
--------------------------------------------
Il couvre ce qu'un humain LIT :

1. les documents qu'on lui remet (`docs/*.md`) ;
2. la SORTIE RENDUE des rapports — mesurée en appelant le renderer et en
   lisant le texte produit, jamais en relisant le code source. Assurer
   sur du texte source au lieu d'un effet est le défaut que la revue QA
   a relevé deux fois le 2026-08-15.

Il ne couvre PAS les commentaires de code ni les archives datées :

- Les **archives datées** (`docs/consult/`, les verdicts des sièges) sont
  des transcriptions de ce qui a été dit. Les réécrire falsifierait un
  compte rendu.
- Les **commentaires de code** portent l'historique du projet, et
  CLAUDE.md conserve le dictionnaire précisément pour que les vieux logs
  restent lisibles. Les réécrire coûterait des centaines de lignes de
  diff pour un lecteur qui ne les ouvre pas.

La ligne est donc : **le vocabulaire standard est obligatoire partout où
le texte est REMIS à quelqu'un.** C'est une phrase, elle se vérifie, et
elle ne se contourne pas par inattention.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

# LE DIALECTE ET SON REMPLACEMENT. Repris mot pour mot de CLAUDE.md — ce
# module ne l'invente pas, il l'exécute. Chaque entrée : le motif exact
# (avec ses frontières de mot) et le terme standard qui le remplace.
DIALECT: "tuple[tuple[str, str, str], ...]" = (
    ("sonde", r"\bsondes?\b", "script de diagnostic"),
    ("jumeau", r"\bjume(?:au|aux|lle|lles)\b", "doublon"),
    ("maillon", r"\bmaillons?\b", "étape du funnel"),
    ("plancher", r"\bplanchers?\b", "n minimum (taille d'échantillon)"),
    ("creux maximal", r"\bcreux maxima(?:l|ux)\b", "drawdown"),
    ("capital fictif", r"\bcapital fictif\b", "paper trading"),
    ("hors échantillon", r"\bhors échantillon\b", "out-of-sample"),
    ("pré-enregistrement", r"\bpré-enregistrements?\b",
     "protocole figé avant test"),
    ("constat", r"\bconstats?\b(?!\w)", "finding"),
    # « bras » seulement dans son sens A/B : « le bras null », « les deux
    # bras ». Le mot isolé n'apparaît pas autrement dans ce projet, mais
    # le motif reste explicite pour que la règle se lise.
    ("bras", r"\bbras\b", "groupe (test / contrôle)"),
)

# LES ARCHIVES NE SE RÉÉCRIVENT PAS. Un compte rendu daté de ce qu'un
# siège a répondu est une pièce, pas une surface de lecture courante.
ARCHIVE_DIRS = ("consult", "superpowers")


#: UN MOT ENTRE BACKTICKS EST NOMMÉ, PAS EMPLOYÉ.
#: C'est la distinction usage/mention, et elle n'est pas une échappatoire
#: de confort : sans elle, la section d'un document qui EXPLIQUE quel mot
#: ne plus dire devient impossible à écrire, et le glossaire du dossier
#: de revue a effectivement fait échouer son propre test.
#: Le marqueur est étroit et VISIBLE — `plancher` se voit à la relecture,
#: là où une liste d'exceptions par fichier s'oublie.
_MENTION = re.compile(r"`[^`\n]*`")


def offences(text: str) -> "list[tuple[str, str, int]]":
    """(terme, remplacement, nombre) pour chaque mot de dialecte employé.

    Insensible à la casse : « Constat » en tête de ligne est le même
    mot que « constat ». Les mots entre backticks sont retirés d'abord :
    ils sont cités, pas utilisés.
    """
    text = _MENTION.sub(" ", text)
    found = []
    for name, pattern, replacement in DIALECT:
        n = len(re.findall(pattern, text, flags=re.IGNORECASE))
        if n:
            found.append((name, replacement, n))
    return found


def reader_docs(docs_dir=None) -> "list[Path]":
    """Les documents qu'on remet à un lecteur, archives exclues."""
    d = Path(docs_dir) if docs_dir else (REPO / "docs")
    if not d.exists():
        return []
    out = []
    for p in sorted(d.rglob("*.md")):
        rel = p.relative_to(d)
        if rel.parts and rel.parts[0] in ARCHIVE_DIRS:
            continue
        out.append(p)
    return out


def report(found: "list[tuple[str, str, int]]", where: str) -> str:
    """La ligne d'erreur : le mot, son remplacement, où il est."""
    parts = [f"« {name} » → « {repl} » ({n}×)" for name, repl, n in found]
    return f"{where} : " + " ; ".join(parts)
