---
resultat_executable: Le gate QA redemande une seule fois, avec les mêmes octets et le même prompt, un morceau qui n'a rendu aucune ligne de verdict, sans jamais redemander un verdict écrit ni une panne.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 74
branches_non_nominales: 2
budget_semantique: 3
base_integree: 036a5d7ef593e9d21e3da52b59af73c6a53368de
fichiers_declares: 7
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
- le nombre d'appels réels : écrit par `analysis/qa.py` (`QA-APPELS: n`),
  lu par `scripts/cloture_livraison.py`, décrit dans `docs/LIVRAISON.md`
  (« Le bloc de clôture » et la mécanique CI) — égalité tenue par les tests
  des deux côtés.

## Doubles nécessaires

`_Suite`, une doublure STRICTE du modèle : pour chaque morceau, la suite
exacte des réponses attendues ; un appel de plus fait échouer le test.

## Bloqueur MVP contre dette

**Bloqueur** : le prochain passage QA d'une livraison produit.

**Dette fermée au round correctif** (décision Vincent 2026-09-17) : le
bloc de clôture comptait les morceaux, pas les appels réels. Le gate écrit
désormais `QA-APPELS: n` avant sa ligne `QA:` ; la clôture le lit quand le
gate du SHA du job l'écrit (source lue à ce SHA), garde le décompte par
morceaux pour les anciens journaux, et rend une ignorance — jamais zéro —
sur une valeur nouvelle absente, multiple, invalide, hors de
[morceaux, 2 × morceaux], ou écrite par un ancien gate.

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

**Round correctif (mandat Vincent 2026-09-17)** : après le merge de
« Fermer le contrat avant la validation longue » (#506, `036a5d7`), `main`
intégré avant scellement, puis le compteur d'appels réels et ses tests,
écrits d'abord (gate : aucune, une, plusieurs redemandes, redemande en
panne ; clôture : aucun rejeu, une redemande, plusieurs abstentions, cinq
valeurs douteuses, ancien gate contradictoire, refus avant le modèle, job
QA réutilisé après relance ciblée, clôture de #507 mêlant l'ancien et le
nouveau gate). Passe de mutations manuelles : **10 tuées sur 10**. Lignes
de production **recalibrées par Vincent : 30 déclarées → 44**, pour 44
mesurées (19 gate, 25 clôture) — l'écart vient entièrement du compteur et
des règles d'ignorance demandés après le premier push. Fichiers : 5 → 7.

**Troisième et dernière soumission (GO exceptionnel de Vincent,
2026-09-17)**, après un BLOCK fondé sur `623cd4f` (run `35231915606`) : un
journal du nouveau gate sans morceaux ni compteur rendait encore `0`. Toutes
les émissions terminales passent désormais par une frontière unique,
`_terminer`, qui écrit `QA-APPELS: n` puis `QA: …`, sans autre ligne entre
les deux ; chaque refus avant appel écrit `QA-APPELS: 0` ; le premier
message du défaut du découpeur n'est plus une ligne `QA:` ; les appels réels
sont comptés par une enveloppe de l'appel au modèle (redemandes et appels
qui lèvent compris), que `main` tient pour une exception survenue après des
appels. La clôture exige, pour un gate qui écrit le compteur, un seul
compteur et une seule ligne `QA:`, le compteur avant, dans
[morceaux, 2 × morceaux] ou, sans morceau, un entier ; le journal réel de
`623cd4f` (compteur, `---`, `QA:`) reste lisible. Scènes rouges d'abord.
Passe de mutations manuelles : 9 mutants, 8 tués ; le survivant retire le
séparateur `---` du journal — présentation, sans effet sur le contrat.

**Lignes de production, les quatre valeurs** : estimation initiale **30** ;
première mesure **44** (compteur et règles d'ignorance, recalibrage
Vincent) ; plafond autorisé sans arbitrage **60** ; mesure finale **74**
(gate 47, clôture 27), **recalibrée par Vincent**. L'écart vient de la
frontière unique, de l'enveloppe de comptage et de la clôture stricte ; les
lignes de continuation des messages existants ont été conservées pour ne
pas gonfler le compte, et aucune explication n'a été retirée.

## Règle d'arrêt

Arrêt et rapport si la relance exige de changer le modèle, le prompt ou le
format de la ligne `QA:` ; ou au second blocage de la même famille. Le
programme de clôture n'est modifié que pour le compteur d'appels réels,
sur mandat explicite de Vincent (2026-09-17).

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`).

## Garanties et preuves

### Une abstention est redemandée une fois, à l'identique, et seule
- preuve: `tests/test_qa_gate.py::test_une_abstention_puis_un_pass_fait_exactement_deux_appels`, `tests/test_qa_gate.py::test_seul_le_morceau_qui_s_abstient_est_redemande`, `tests/test_qa_gate.py::test_la_redemande_porte_les_memes_octets_et_le_meme_prompt`
- exécution: suite CI
- fichiers: `analysis/qa.py`, `tests/test_qa_gate.py`
- autorité: Vincent

### La clôture compte les appels réels, jamais un doute comme zéro
- preuve: `tests/test_cloture_livraison.py::test_le_compteur_ecrit_par_le_gate_fait_foi`, `tests/test_cloture_livraison.py::test_un_compteur_nouveau_douteux_est_une_ignorance`, `tests/test_cloture_livraison.py::test_un_ancien_gate_qui_ecrit_un_compteur_est_une_ignorance`, `tests/test_cloture_livraison.py::test_un_job_qa_reutilise_apres_relance_ciblee_n_est_pas_recompte`, `tests/test_cloture_livraison.py::test_la_cloture_de_507_additionne_l_ancien_et_le_nouveau_gate`, `tests/test_qa_gate.py::test_le_gate_ecrit_le_nombre_d_appels_reels`
- exécution: suite CI
- fichiers: `analysis/qa.py`, `scripts/cloture_livraison.py`, `tests/test_cloture_livraison.py`
- autorité: Vincent

### Chaque verdict suit son compteur, et un refus avant appel écrit zéro
- preuve: `tests/test_qa_gate.py::test_un_refus_avant_tout_appel_ecrit_zero_appel`, `tests/test_qa_gate.py::test_chaque_verdict_suit_son_compteur_sans_ligne_entre_les_deux`, `tests/test_qa_gate.py::test_une_exception_apres_des_appels_les_compte_quand_meme`, `tests/test_qa_gate.py::test_la_ligne_qa_n_est_ecrite_qu_a_la_frontiere`, `tests/test_cloture_livraison.py::test_un_nouveau_gate_refuse_avant_le_modele_compte_zero`, `tests/test_cloture_livraison.py::test_un_nouveau_gate_qui_leve_apres_des_appels_les_compte`
- exécution: suite CI
- fichiers: `analysis/qa.py`, `scripts/cloture_livraison.py`
- autorité: Vincent

### Aucun chemin sans verdict écrit ne mène à PASS
- preuve: `tests/test_qa_gate.py::test_deux_abstentions_font_deux_appels_et_restent_incompletes`, `tests/test_qa_gate.py::test_un_verdict_ecrit_ou_une_panne_ne_se_redemandent_jamais`, `tests/test_qa_gate.py::test_un_block_et_une_seconde_abstention_se_rapportent_tous_les_deux`, `tests/test_qa_gate.py::test_no_pass_without_a_valid_verdict_for_every_chunk`
- exécution: suite CI
- fichiers: `analysis/qa.py`, `tests/test_qa_gate.py`
- autorité: Vincent
