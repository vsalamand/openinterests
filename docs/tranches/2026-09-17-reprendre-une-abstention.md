---
resultat_executable: Le gate QA redemande une seule fois, avec les mêmes octets et le même prompt, un morceau qui n'a rendu aucune ligne de verdict, sans jamais redemander un verdict écrit ni une panne.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 30
branches_non_nominales: 2
budget_semantique: 3
base_integree: c207cf456a41de2ced1663e92cc67c1fb477a07b
fichiers_declares: 5
---

# Tranche — Reprendre une abstention QA sans rejouer le gate entier

*Mandat Vincent 2026-09-17, GO WITH CONDITIONS, seconde correction après
« Câbler l'ordre approuvé » (#504, merge `c207cf4`). Elle avance
séparément de « Fermer le contrat avant la validation longue » (#506) et
vise le prochain passage QA. Le modèle QA, les preuves produit et les
populations de tests ne changent pas. `analysis/qa.py` et
`docs/LIVRAISON.md` sont exclus du merge autonome : le merge attend
Vincent.*

## Incertitude décisionnelle réduite

**Une abstention du relecteur doit-elle coûter un gate entier ?** Sur #504,
un morceau sans ligne de verdict rendait le jugement INCOMPLET ; la seule
parade était de rejouer tous les morceaux. Après cette livraison, seul le
morceau muet est redemandé, une fois.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) : la livraison
protège la **vitesse d'amélioration** (une reprise évitable de moins) sans
qu'un chemin sans verdict écrit puisse mener à PASS.

## Chemin nominal

Dans `run_qa`, après `appels_paralleles`, chaque réponse classée
`abstention` est redemandée une fois par `call(QA_PROMPT, briefs[i])` — le
brief déjà composé, donc les mêmes octets —, et le journal nomme la
relance. La réponse de la relance remplace la première, puis la lecture et
la conclusion existantes s'appliquent sans changement.

## Chemin d'erreur

Deux branches :

1. **la relance s'abstient encore, ou n'a rien rendu** → le morceau reste
   INCOMPLET : rejouer le gate une fois sur le même SHA, puis rapporter ;
2. **la relance lève** → panne API, INCOMPLET, même geste ; l'exception
   est rendue comme au premier appel, jamais propagée.

Un BLOCK, un verdict mal formé ou une panne au premier appel ne sont
jamais redemandés : ce n'est pas une branche, c'est l'absence de relance.

## Interruption

Le gate est sans état : une interruption pendant la relance laisse le job
échoué, comme pendant le premier appel.

## Reprise

Le rejeu existant du même SHA (`gh run rerun --failed`).

## Surfaces jumelles

- la règle « un INCOMPLET se rejoue une fois » ↔ la nouvelle règle de
  relance dans `docs/LIVRAISON.md` (« Le gate échoue FERMÉ ») — le gate
  QA est une famille de la correspondance, `docs/LIVRAISON.md` est nommé
  ici ;
- le décompte `appels_modele` de `scripts/cloture_livraison.py` compte les
  morceaux, pas les relances — dette ci-dessous.

## Doubles nécessaires

`_Suite`, une doublure STRICTE du modèle : pour chaque morceau, la suite
exacte des réponses attendues ; un appel de plus fait échouer le test.

## Bloqueur MVP contre dette

**Bloqueur** : le prochain passage QA d'une livraison produit.

**Dette nommée** : `appels_modele` du bloc de clôture sous-compte d'une
unité chaque relance (il lit le nombre de morceaux de la ligne `QA:`) ; le
journal porte la relance. Checkpoint : la première clôture où une relance
a eu lieu.

## Tests d'effet attendus

| comportement | test |
|---|---|
| abstention puis PASS : deux appels | `test_une_abstention_puis_un_pass_fait_exactement_deux_appels` |
| deux abstentions : deux appels, INCOMPLET | `test_deux_abstentions_font_deux_appels_et_restent_incompletes` |
| BLOCK, mal formé, panne : un appel | `test_un_verdict_ecrit_ou_une_panne_ne_se_redemandent_jamais` |
| plusieurs morceaux : seul l'abstentionniste | `test_seul_le_morceau_qui_s_abstient_est_redemande` |
| BLOCK et INCOMPLET rapportés | `test_un_block_et_une_seconde_abstention_se_rapportent_tous_les_deux` |
| mêmes octets, même prompt | `test_la_redemande_porte_les_memes_octets_et_le_meme_prompt` |

Les 125 combinaisons existantes restent vertes sans retouche : leur
doublure rend la même réponse à chaque appel.

## Estimation et marge

30 lignes de production déclarées (hors tests), 14 mesurées ; 5 fichiers ;
3 morceaux QA déclarés. Passe de mutations manuelles (le gate n'est pas au
catalogue) : tout redemander, redemander les pannes, deux relances, octets
différents, réponse ignorée, aucune relance — **6 tuées sur 6**. Deux
échecs préexistants de `tests/test_qa_gate.py` sur ce Mac (`flock` absent :
`test_run_qa_really_leaves_the_production_tree_untouched`,
`test_the_gate_judges_the_commit_that_fired_it`) ne dépendent pas de ce
diff ; la CI les exécute.

## Règle d'arrêt

Arrêt et rapport si la relance exige de changer le modèle, le prompt, le
format de la ligne `QA:` ou le programme de clôture ; ou au second blocage
de la même famille.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`).

## Garanties et preuves

### Une abstention est redemandée une fois, à l'identique, et seule
- preuve: `tests/test_qa_gate.py::test_une_abstention_puis_un_pass_fait_exactement_deux_appels`, `tests/test_qa_gate.py::test_seul_le_morceau_qui_s_abstient_est_redemande`, `tests/test_qa_gate.py::test_la_redemande_porte_les_memes_octets_et_le_meme_prompt`
- exécution: suite CI
- fichiers: `analysis/qa.py`, `tests/test_qa_gate.py`
- autorité: Vincent

### Aucun chemin sans verdict écrit ne mène à PASS
- preuve: `tests/test_qa_gate.py::test_deux_abstentions_font_deux_appels_et_restent_incompletes`, `tests/test_qa_gate.py::test_un_verdict_ecrit_ou_une_panne_ne_se_redemandent_jamais`, `tests/test_qa_gate.py::test_un_block_et_une_seconde_abstention_se_rapportent_tous_les_deux`, `tests/test_qa_gate.py::test_no_pass_without_a_valid_verdict_for_every_chunk`
- exécution: suite CI
- fichiers: `analysis/qa.py`, `tests/test_qa_gate.py`
- autorité: Vincent
