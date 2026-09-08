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
lignes_production_estimees: <entier ≤ 300>
branches_non_nominales: <entier ≤ 8>
budget_semantique: <entier ≤ 6, les morceaux QA que la livraison paiera>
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

## Clôture

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent:
blocages_injustifies:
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

## Découper, obligatoirement

Dès qu'une de ces quatre bornes est franchie, la tranche se **découpe
avant d'être écrite** — jamais après :

- plus de 300 lignes de production estimées ;
- plus de huit branches non nominales ;
- plus d'un résultat exécutable ;
- plus de six morceaux QA estimés.

## La clôture, remplie AU MERGE

Six lignes, pas une de plus, et **aucun journal ailleurs** : la mesure vit
dans le brief qu'elle mesure.

| ligne | ce qu'elle compte | qui la remplit |
|---|---|---|
| `cycles_ci` | SHA soumis aux contrôles entre le premier push et le merge | Claude |
| `delai_push_merge` | durée entre le premier push et le merge | Claude |
| `constats_tardifs` | constats QA portant sur un chemin **absent** de l'énumération initiale du brief | Claude |
| `cout_anthropic` | appels et jetons entrée/sortie/cache **tels que l'API les rend** ; `indisponible` sinon | Claude |
| `interventions_vincent` | messages de Vincent portant une instruction technique entre le premier push et le merge | **Vincent** |
| `blocages_injustifies` | refus du préflight ou du gate levés **sans modification du code jugé** | **Vincent** |

Les deux dernières demandent un jugement humain : Claude ne les invente
pas. Ne construire aucune télémétrie pour obtenir `cout_anthropic` — si
l'API ne le rend pas, écrire `indisponible`.

Après trois livraisons, ces blocs disent si le framework réduit vraiment
les cycles, s'il doit être conservé, corrigé, ou retiré.

**Dette ouverte, à fermer avec le préflight complet.** Une clôture se
remplit APRÈS le merge, donc dans une livraison ultérieure — or
`tranche_brief.py` compte aujourd'hui les briefs ajoutés **et** modifiés :
remplir la clôture d'un brief déjà mergé ferait refuser cette livraison
pour « deux résultats exécutables ». Le correctif est d'un mot — ne
compter que les briefs `A` — et il attend la tranche qui ferme la dette de
préflight, faute d'un douzième fichier disponible ici. D'ici là, Vincent
remplit la clôture directement, ou elle ride avec ce correctif.

## Vérifier

    python3 scripts/ci/tranche_brief.py

`0` = cadré (le chemin du brief sur stdout) · `1` = refus, la borne ou la
section nommée · `2` = ignorance. Ce contrôle tourne aussi dans la CI,
avant toute installation : **l'oubli de ce Skill y est rattrapé**, pas
excusé.
