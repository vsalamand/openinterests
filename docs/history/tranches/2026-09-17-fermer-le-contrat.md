---
resultat_executable: `scripts/ci/tranche_brief.py` refuse, avant toute campagne, un brief dont une garantie centrale n'a pas de preuve exécutable dans le mode déclaré ou pas l'autorité de merge qu'exigent ses fichiers, une base non intégrée, un inventaire faux ou une soumission sans marqueur.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 230
branches_non_nominales: 7
budget_semantique: 6
base_integree: 1a4b69279e40b413070e942f0c27258d74413484
fichiers_declares: 8
---

# Tranche — Fermer le contrat avant la validation longue

*Mandat Vincent 2026-09-17, GO WITH CONDITIONS, après la clôture de
« Câbler l'ordre approuvé » (#504, merge `c207cf4`). Première des deux
corrections ; elle doit être en place avant la prochaine campagne longue du
produit. Reste dans le brief, le Skill de préflight et le contrôle de
cadrage existant : aucun registre, job CI ni checkpoint humain universel.
Fichiers exclus du merge autonome : le merge attend Vincent.*

## Incertitude décisionnelle réduite

**Une livraison peut-elle encore découvrir au gate ce qui se savait au
cadrage ?** Oui sur #504 : la preuve sur le vrai `Exchange` du SDK exigeait
`.github/workflows/tests.yml`, exclu du merge autonome ; elle a été retirée
pour garder l'autonomie, puis le gate l'a réclamée. Et une fusion en tête a
laissé le commit de soumission sans marqueur : un push perdu en secondes.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) n'est déplacée : la
livraison protège la **vitesse d'amélioration** — zéro reprise évitable —
sans affaiblir une seule preuve.

## Chemin nominal

`valider()` exige deux champs d'en-tête (`base_integree`,
`fichiers_declares`) et, après les sections existantes :

1. `garanties_et_preuves` lit « Garanties et preuves » : pour chaque
   garantie, autorité ∈ {autonome, Vincent}, fichiers présents dans le
   contenu scellé, puis la preuve selon son exécution —
   - `suite CI` : nodeids existants, hors validation historique, sans
     marque `sdk_contract`, `historical`, `skip` ni `xfail` ;
   - `étape SDK` : nodeids nommés dans `tests.yml` indexé ; s'ils ne
     l'étaient pas à la base, `tests.yml` doit figurer dans les fichiers ;
   - `validation historique` : fichier inscrit au manifeste ;
   - `machine de développement` : artefact existant ou scénario nommé,
     commande entre accents graves qui nomme un fichier du dépôt, résultat
     attendu ;

   enfin `exclusions()` de `scripts/cloture_livraison.py`, appelée avec les
   gels lus à la base : un fichier exclu impose `Vincent` ;
2. `documents_du_workflow` et `forme_du_diff`, inchangés ;
3. l'inventaire réel du diff doit égaler `fichiers_declares` ;
4. `base_et_marqueur` : `base_integree` = base de fusion ; si l'index
   diffère de la tête, `origin/main` doit être cette base et `deploy/.qa`
   être indexé ; sinon `qa_marker.sh` doit rendre `qa_requested=true`.

Le gabarit du Skill `tranche`, les étapes du Skill `preflight` (rafraîchir
et intégrer `main` avant de sceller, contrôler la tête committée avant le
push) et la règle de `docs/LIVRAISON.md` suivent.

## Chemin d'erreur

Sept branches, sept gestes :

1. **section absente, garantie incomplète, preuve en prose ou introuvable**
   → écrire la preuve ou compléter la garantie ;
2. **preuve non exécutée dans le mode déclaré** → corriger le mode, ou
   câbler la preuve (la nommer dans l'étape SDK, l'inscrire au manifeste) ;
3. **fichier exclu et autorité autonome** → faire trancher Vincent AVANT la
   campagne ; la preuve reste ;
4. **inventaire faux** → recompter, ou découper ;
5. **base déclarée ≠ base intégrée, ou `origin/main` non intégré avant le
   commit** → `git fetch origin main`, intégrer, redéclarer, resceller ;
6. **soumission sans marqueur** → poser `deploy/.qa` dans le commit de
   soumission ;
7. **décision du marqueur ou exclusions impossibles à lire** →
   `Ignorance` (`2`) : ni vert, ni refus inventé.

## Interruption

Contrôle sans état ; la branche est poussée dès qu'elle doit survivre.

## Reprise

Resceller, relancer `python3 scripts/ci/tranche_brief.py`.

## Surfaces jumelles

- `scripts/ci/tranche_brief.py` ↔ `docs/LIVRAISON.md` (« Fermer le contrat
  avant la validation longue ») — famille de la correspondance, nommée ici ;
- les champs et sections exigés ↔ le gabarit de
  `.claude/skills/tranche/SKILL.md` — égalité tenue par
  `tests/test_livraison_autorite.py` ;
- l'ordre « intégrer, déclarer, sceller, contrôler, committer, recontrôler »
  ↔ `.claude/skills/preflight/SKILL.md` ;
- les exclusions et la décision du marqueur ne sont pas recopiées : elles
  sont appelées dans `scripts/cloture_livraison.py` et
  `scripts/ci/qa_marker.sh`.

## Doubles nécessaires

Aucun : de vrais dépôts git temporaires, sans réseau, sans GitHub, sans
date courante. Le montage de test `_sceller` pose le marqueur et écrit la
base et l'inventaire réels, comme le chemin de soumission.

## Bloqueur MVP contre dette

**Bloqueur** : la prochaine campagne longue du produit ne doit pas partir
sur un contrat ouvert.

**Dette nommée** :

- la fraîcheur de `origin/main` suppose le `git fetch` explicite du Skill :
  le contrôle ne contacte pas le réseau ; checkpoint : aucun ;
- une preuve de machine est vérifiée dans sa forme, pas exécutée ;
  checkpoint : le relevé des cinq livraisons naturelles ;
- les briefs en vol devront porter la nouvelle section s'ils sont rejugés
  après ce merge.

## Tests d'effet attendus

| comportement | test qui tombe |
|---|---|
| section absente | `test_un_brief_sans_garanties_est_refuse` |
| prose seule | `test_une_preuve_en_prose_est_refusee` |
| preuve retirée | `test_une_preuve_absente_ou_retiree_est_refusee` |
| suite qui ne l'exécuterait pas | `test_une_preuve_sdk_declaree_en_suite_n_y_est_pas_executee` |
| SDK non nommée | `test_une_preuve_sdk_absente_de_la_ci_est_refusee` |
| le cas #504 | `test_une_preuve_sdk_qui_exige_le_workflow_exige_vincent` |
| workflow tu | `test_une_preuve_sdk_nommee_par_la_livraison_declare_le_workflow` |
| historique | `test_une_preuve_historique_hors_du_manifeste_est_refusee` |
| machine | `test_une_preuve_de_machine_incomplete_est_refusee`, `test_une_commande_de_machine_qui_ne_nomme_rien_est_refusee` |
| autorité | `test_une_autorite_absente_ou_inconnue_est_refusee`, `test_un_fichier_exclu_exige_l_autorite_de_vincent` |
| inventaire | `test_un_inventaire_faux_est_refuse` |
| marqueur | `test_un_commit_de_soumission_sans_marqueur_est_refuse`, `test_une_soumission_preparee_sans_marqueur_est_refusee` |
| base | `test_une_base_declaree_qui_n_est_pas_la_base_integree_est_refusee`, `test_avant_le_commit_un_main_rafraichi_non_integre_est_refuse`, `test_apres_le_commit_une_avancee_de_main_ne_rougit_rien` |
| gabarit | `test_le_gabarit_du_brief_porte_ce_que_le_controle_exige` |
| saut conditionnel | `test_une_preuve_sautee_sous_condition_n_est_pas_une_preuve_de_suite` |
| gel illisible | `test_un_manifeste_de_gel_illisible_est_une_ignorance` |
| gel lu | `test_une_specification_gelee_exige_vincent` |
| sauts, tous niveaux | `test_une_preuve_qui_peut_etre_sautee_n_est_pas_une_preuve_de_suite` |
| preuve de classe exécutée | `test_une_preuve_de_classe_executee_est_cadree` |
| manifeste historique illisible | `test_un_manifeste_historique_illisible_est_une_ignorance` |

## Estimation et marge

Annoncé ~200 lignes au cadrage devant Vincent ; 220 déclarées, 199
mesurées avant le brief ; marge d'environ 80 sous la cible de 300. Huit
fichiers, marge de quatre. Morceaux QA : 6 déclarés, le plafond — le diff
des tests est long ; mesuré au scellement. Sept branches sur huit.

**Mesuré au scellement** : 199 lignes de production pour 220 déclarées,
8 fichiers, 3 morceaux QA pour 6 déclarés. Passe de mutations manuelles
(le contrôle n'est pas au catalogue de la campagne) : 14 mutants — chaque
refus neutralisé un à un ; 13 tués au premier passage, le quatorzième
(workflow tu dans les fichiers d'une preuve SDK nouvellement nommée) tué
après l'ajout de sa scène. Population : 25 tests ajoutés, aucun retiré ;
le montage `_sceller` remplace la pose manuelle du commit dans les six
constructeurs, et la scène des douze fichiers compte désormais le marqueur
(neuf notes au lieu de dix).

**Round correctif (gate QA, run `35223356399`, tête `4af49a2`)** : deux
constats fondés, vérifiés avant correction — `skipif` échappait au motif
des preuves de suite ; un manifeste de gel absent ou sans `sha256` à la base
rendait une liste de gels vide, donc aucune exclusion, sans rien dire.
Corrigés tests d'abord (`skipif` refusé ; manifeste illisible = ignorance),
plus une scène positive sur une spécification gelée. Lignes de production :
206 mesurées pour 220 déclarées.

**Troisième soumission (GO exceptionnel de Vincent, 2026-09-17)**, après
un second BLOCK de la même famille (run `35224818615`, tête `dbc661a`) :
`pytestmark` posé dans une classe et appel `pytest.skip()` non vus ;
manifeste historique absent retombant sur `{}`. La famille est fermée en
entier, scènes rouges d'abord : `pytestmark` aux niveaux module, classe et
fonction ; décorateurs `skip`, `skipif`, `xfail` ; appels `pytest.skip`,
`pytest.xfail`, `pytest.importorskip` (importés ou non) dans la preuve ;
`FREEZE.json` ou manifeste historique absent ou illisible → ignorance.
Limite assumée et publiée : un saut indirect venu d'une fixture extérieure
n'est pas couvert, la preuve finale reste le run réel du mode déclaré.
Passe de mutations manuelles sur ce round : 7 tuées sur 7. `main` intégré
à `1a4b692` (« Geler le plan du canary », #508) avant le scellement.
**Si le gate relève encore un défaut de cette famille : arrêt définitif.**

**Recalibrage des lignes, décidé par Vincent le 2026-09-17** (après le
premier push, donc hors du recalibrage autonome) : **220 déclarées → 230**,
pour 230 mesurées. L'écart vient entièrement du correctif autorisé
(lecture des `pytestmark` à chaque niveau, appels de saut, manifeste
historique en ignorance) ; le périmètre et le résultat exécutable sont
inchangés, sous la cible de 300.

## Règle d'arrêt

Arrêt et rapport si : un contrôle exigeait le réseau ou une modification
de la CI ; le paquet dépasse 300 lignes, 12 fichiers ou 6 morceaux ; un
second blocage de la même famille au gate.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`).

## Garanties et preuves

### Une preuve nécessaire ne se retire pas, et une preuve SDK non câblée nomme Vincent
- preuve: `tests/test_tranche_brief.py::test_une_preuve_absente_ou_retiree_est_refusee`, `tests/test_tranche_brief.py::test_une_preuve_sdk_qui_exige_le_workflow_exige_vincent`, `tests/test_tranche_brief.py::test_une_preuve_sdk_absente_de_la_ci_est_refusee`
- exécution: suite CI
- fichiers: `scripts/ci/tranche_brief.py`, `tests/test_tranche_brief.py`
- autorité: Vincent

### Une preuve est exécutable dans son mode, jamais de la prose
- preuve: `tests/test_tranche_brief.py::test_une_preuve_en_prose_est_refusee`, `tests/test_tranche_brief.py::test_une_preuve_sdk_declaree_en_suite_n_y_est_pas_executee`, `tests/test_tranche_brief.py::test_une_preuve_sautee_sous_condition_n_est_pas_une_preuve_de_suite`, `tests/test_tranche_brief.py::test_une_preuve_qui_peut_etre_sautee_n_est_pas_une_preuve_de_suite`, `tests/test_tranche_brief.py::test_un_manifeste_historique_illisible_est_une_ignorance`, `tests/test_tranche_brief.py::test_une_preuve_historique_hors_du_manifeste_est_refusee`, `tests/test_tranche_brief.py::test_une_preuve_de_machine_incomplete_est_refusee`, `tests/test_tranche_brief.py::test_une_commande_de_machine_qui_ne_nomme_rien_est_refusee`
- exécution: suite CI
- fichiers: `scripts/ci/tranche_brief.py`, `tests/test_tranche_brief.py`
- autorité: Vincent

### L'autorité découle de la liste d'exclusions existante
- preuve: `tests/test_tranche_brief.py::test_un_fichier_exclu_exige_l_autorite_de_vincent`, `tests/test_tranche_brief.py::test_une_autorite_absente_ou_inconnue_est_refusee`, `tests/test_tranche_brief.py::test_une_specification_gelee_exige_vincent`, `tests/test_tranche_brief.py::test_un_manifeste_de_gel_illisible_est_une_ignorance`
- exécution: suite CI
- fichiers: `scripts/ci/tranche_brief.py`, `scripts/cloture_livraison.py`
- autorité: Vincent

### Inventaire, marqueur et base intégrée sont vérifiés, sans rouge après une avancée de main
- preuve: `tests/test_tranche_brief.py::test_un_inventaire_faux_est_refuse`, `tests/test_tranche_brief.py::test_un_commit_de_soumission_sans_marqueur_est_refuse`, `tests/test_tranche_brief.py::test_une_soumission_preparee_sans_marqueur_est_refusee`, `tests/test_tranche_brief.py::test_une_base_declaree_qui_n_est_pas_la_base_integree_est_refusee`, `tests/test_tranche_brief.py::test_avant_le_commit_un_main_rafraichi_non_integre_est_refuse`, `tests/test_tranche_brief.py::test_apres_le_commit_une_avancee_de_main_ne_rougit_rien`
- exécution: suite CI
- fichiers: `scripts/ci/tranche_brief.py`, `scripts/ci/qa_marker.sh`
- autorité: Vincent

### Le gabarit du brief porte ce que le contrôle exige
- preuve: `tests/test_livraison_autorite.py::test_le_gabarit_du_brief_porte_ce_que_le_controle_exige`
- exécution: suite CI
- fichiers: `.claude/skills/tranche/SKILL.md`, `tests/test_livraison_autorite.py`
- autorité: Vincent
