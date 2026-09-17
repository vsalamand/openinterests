---
name: tranche
description: Cadre une unité de code OpenInterests AVANT d'écrire la première ligne. Use when a new code unit, a new functional PR, or a new behaviour is asked for in this repo - produces the brief under docs/tranches/ that the CI requires before any submission.
---

# Cadrer la tranche

Sortie : **un fichier** `docs/tranches/<AAAA-MM-JJ>-<slug>.md`. Rien
d'autre. Ce Skill **ne modifie jamais une spécification** et **ne crée
jamais d'addendum** : si la spec manque, l'unité s'arrête.

Contrat complet : [`docs/LIVRAISON.md`](../../../docs/LIVRAISON.md).

## Le gabarit, intégralement

```markdown
---
resultat_executable: <UNE phrase, un seul résultat>
source_autoritative: <chemin d'un fichier qui existe>
lignes_production_estimees: <entier — prévision ; le contrôle borne la mesure>
branches_non_nominales: <entier — idem>
budget_semantique: <entier — les morceaux QA que la livraison paiera>
base_integree: <SHA complet de l'origin/main rafraîchi et intégré>
fichiers_declares: <entier — les fichiers du diff scellé, marqueur compris>
---

# Tranche — <titre>

## Incertitude décisionnelle réduite
## Métrique primaire
## Chemin nominal
## Chemin d'erreur
## Interruption
## Reprise
## Surfaces jumelles
## Doubles nécessaires
## Bloqueur MVP contre dette
## Tests d'effet attendus
## Règle d'arrêt
## Garanties et preuves

### <une garantie centrale>
- preuve: `tests/test_x.py::test_y`
- exécution: suite CI | étape SDK | validation historique
- fichiers: `chemin/a`, `chemin/b`
- autorité: autonome | Vincent

### <une garantie prouvée sur la machine de développement>
- artefact: `chemin/artefact` (ou « scénario: <nom> »)
- commande: `la commande qui la vérifie`
- attendu: <le résultat attendu>
- exécution: machine de développement
- fichiers: `chemin/a`
- autorité: autonome | Vincent
```

Chaque section porte du contenu réel : un titre vide est refusé.

## Ce que chaque section doit dire

- **Incertitude décisionnelle** — quelle question ouverte cette unité
  ferme. Une unité qui n'en ferme aucune ne se fait pas.
- **Métrique primaire** — laquelle des métriques de la spec elle améliore
  ou protège (`ROADMAP-V5.2` §1.0bis).
- **Chemins** — nominal, erreur, interruption, reprise. Les quatre
  s'écrivent AVANT le code : ceux qu'on découvre après le push sont ceux
  qui coûtent un round.

  **Une branche non nominale = une action corrective distincte pour celui
  qui la reçoit.** Dix gardes qui mènent tous au même « écris un brief »
  sont UNE branche ; « écris un brief » et « découpe la tranche » en font
  deux. Le plafond borne ce que l'opérateur doit savoir faire, pas le
  nombre de `if` — compter les `if` ferait découper un validateur, dont
  les branches SONT l'objet, en morceaux qui échoueraient ouverts.
- **Surfaces jumelles** — où le même fait est tenu deux fois. C'est la
  classe de défaut que ce dépôt paie en boucle.
- **Doubles nécessaires** — **stricts par défaut** : une interaction non
  déclarée ou une identité non déclarée fait ÉCHOUER le double, elle ne
  rend pas une valeur plausible.
- **Bloqueur MVP contre dette** — ce qui doit être fait maintenant, et ce
  qui est nommé comme dette avec son checkpoint de fermeture.
- **Tests d'effet attendus** — pour chaque chemin de production, le test
  qui tomberait si le comportement disparaissait. Pas « le test existe » :
  « le test tombe si on retire le correctif ».
- **Règle d'arrêt** — ce qui fait abandonner l'unité plutôt que la sauver.
- **Garanties et preuves** — pour chaque garantie centrale, AVANT toute
  campagne : sa preuve, où elle s'exécute, les fichiers qu'elle exige, et
  l'autorité de merge qui en découle. Une preuve qui exige un fichier exclu
  du merge autonome ne se retire pas : elle nomme Vincent. Règles :
  `docs/LIVRAISON.md`, « Fermer le contrat avant la validation longue ».

## Découper, obligatoirement

Dès qu'un plafond de `docs/LIVRAISON.md` est franchi, ou dès qu'il y a
**plus d'un résultat exécutable**, la tranche se **découpe avant d'être
écrite** — jamais après. Les valeurs sont dans le contrat et dans
`scripts/ci/tranche_brief.py`, qui refuse le brief : les redire ici en
ferait une troisième copie à maintenir.

## Estimer, et publier la marge

Quand la tranche appartient à un chantier de plusieurs livraisons, estimer
le **paquet complet** avant d'écrire la première : découvrir un plafond au
milieu de la deuxième coûte un round, pas une minute.

Écrire dans le brief, en toutes lettres : l'estimation, ses incertitudes,
et **ce qui reste sous chaque plafond**. Une marge faible se justifie ;
elle ne s'interdit pas. Aucun seuil de marge n'existe — c'est la
publication qui est obligatoire.

Si la mesure réelle dépasse l'estimation, **garder les DEUX chiffres et la
raison de l'écart** dans le brief. **Ne jamais remonter l'estimation pour
la faire coïncider avec la mesure** : ce qui est borné est ce qui est
livré, l'estimation n'a plus rien à défendre, et un chiffre réécrit ne dit
plus rien de la qualité du cadrage. Ne jamais retirer un test, une mutation
ou une explication pour faire baisser le compteur : c'est précisément ce
que les deux chiffres rendent visible. Ce que le contrôle borne, ce qu'il
publie, et ce qui reste une décision de Vincent :
`docs/LIVRAISON.md`, « Ce qui est borné est ce qui est livré ».

## Vérifier

Après avoir indexé le brief — le contrôle juge l'index, et refuse de
conclure tant qu'un fichier reste non indexé :

    git add docs/tranches/<AAAA-MM-JJ>-<slug>.md
    python3 scripts/ci/tranche_brief.py

`0` = cadré (le chemin du brief sur stdout) · `1` = refus, la borne ou la
section nommée · `2` = ignorance. Ce contrôle tourne aussi dans la CI,
avant toute installation : **l'oubli de ce Skill y est rattrapé**, pas
excusé.
