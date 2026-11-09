---
resultat_executable: la simultanéité des deux suites est mesurée puis abandonnée, et le séquentiel publie ses durées
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 20
branches_non_nominales: 3
budget_semantique: 3
---

# Tranche — les deux suites paient en même temps

## Incertitude décisionnelle réduite

*Les deux suites peuvent-elles tourner ensemble sans que l'une salisse
l'autre ?* Mesuré avant d'écrire une ligne : la suite normale laisse
l'ensemble observé par le manifeste **octet pour octet identique**
(empreinte `8fc1bd2b…` avant et après). La question restante est
l'interférence entre deux processus, pas l'écriture dans l'ensemble
observé.

Le chemin `full` paie aujourd'hui les deux suites l'une **après** l'autre :
sur le dernier run vert, 16 min 31 s pour la somme. La validation
historique ne gagne rien à attendre la normale.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Ce qui est protégé : **aucune preuve
n'est retirée, sautée ni affaiblie**, la population de tests ne bouge pas,
et les deux codes de sortie restent bloquants.

## Chemin nominal

**La règle d'arrêt de cette tranche s'est déclenchée, et c'est le
résultat.** La simultanéité a été implémentée, mesurée sur GitHub, et
abandonnée : la validation historique simultanée coûte **18 min 18 s**,
très au-dessus du seuil de 14 min 30 que le mandat fixait comme condition.

| | séquentiel | simultané (run `34324146595`, SHA `813d9c3`) |
|---|---|---|
| suite normale | ~4 min 38 s | **7 min 00 s** |
| validation historique | ~11 min | **18 min 18 s** |
| job `tests` | 16 min 31 s | **18 min 59 s** |

Les deux processus se disputent les deux cœurs du runner GitHub : la
simultanéité ne déplace pas le coût, elle l'**augmente**. Le chemin
séquentiel est donc restauré, sans rouvrir de conception.

Ce qui reste : les deux suites publient désormais **leurs durées
respectives** dans le journal du job. C'est ce qui a permis de mesurer, et
c'est ce qui rendra comparable toute tentative future — un chiffre qu'on
ne publie pas ne se compare jamais.

## Chemin d'erreur

Trois actions correctives distinctes, inchangées :

1. **corriger la suite normale** — code de sortie non nul ;
2. **corriger la validation historique** — code de sortie non nul ;
3. **réparer l'environnement** — manifeste illisible, cible historique
   absente, chromium manquant.

Un skip « no headless chromium » reste un échec.

## Interruption

Inchangée : une seule suite à la fois, chaque code de sortie capturé
explicitement. L'absence de verdict n'est jamais un vert.

## Reprise

Inchangée : relancer le job rejoue les deux suites du même SHA, sans
mémoire entre deux passages.

## Surfaces jumelles

- **le périmètre décidé (`scope`) et les suites réellement lancées** — un
  seul endroit décide ;
- **les deux codes de sortie et le verdict du job** — deux faits, un seul
  résultat : perdre l'un rendrait vert un job à moitié rouge. Les scènes
  qui le tiennent sont conservées telles quelles.

## Doubles nécessaires

Aucune doublure ajoutée. Les scènes de topologie déjà présentes, sur un
`uv` factice, sont conservées dans leur forme d'origine.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : les deux processus simultanés, `OI_HISTORICAL_AUDIT`
isolé, les deux codes de sortie bloquants, l'ordre déterministe des
journaux, et le contrôle d'empreinte avant/après.

**Hors périmètre** : le routage ciblé du périmètre historique, qui est sa
propre livraison, et tout cache historique, explicitement exclu.

## Tests d'effet attendus

Les scènes existantes de `tests/test_ci_topology.py` sont **conservées
inchangées** : deux codes de sortie bloquants, hook d'audit armé seulement
sur l'historique, validation historique exécutée exactement une fois, ni
`xdist` ni matrice, aucun `|| true`. Elles couvrent le chemin restauré.

Aucune scène n'est retirée, aucune n'est affaiblie : la simultanéité et son
garde d'empreinte disparaissent **avec** leurs scènes, qui n'avaient pas
d'autre objet.

## Règle d'arrêt

**Elle s'est déclenchée.** 18 min 18 s contre un seuil de 14 min 30 : la
simultanéité est abandonnée dans cette livraison, le séquentiel revient, et
aucune nouvelle phase de conception n'est ouverte. Un résultat économique
défavorable est un résultat — jamais une raison de déplacer le seuil.

## Clôture

*Six lignes, remplies au merge. Les deux dernières demandent un jugement
humain : Vincent les renseigne.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)
