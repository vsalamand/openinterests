---
resultat_executable: Aucune validation coûteuse ne commence tant que le contrôle de cadrage partagé n'a pas rendu vert sur le contenu scellé exact de la livraison.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 140
branches_non_nominales: 4
budget_semantique: 4
---

# Tranche — Bloquer les validations coûteuses tant que le cadrage final n'est pas conforme

*Correction projet ordonnée par Vincent le 2026-09-15, avant toute nouvelle
tranche produit. Elle s'applique à TOUTES les livraisons du dépôt.*

## Incertitude décisionnelle réduite

**Une livraison hors bornes peut-elle encore payer une validation coûteuse
avant d'être refusée ?** Oui, aujourd'hui, et deux fois le même jour sur
« Consommer un accord une seule fois » (#478) :

1. le contrôle du brief a tourné en local **avant l'indexation** — il lit
   l'index — et a rendu vert ; la CI a refusé 233 lignes pour 232 ;
2. la livraison portait **13 fichiers pour un plafond de 12**, connu dès le
   cadrage : aucun contrôle ne compte les fichiers avant le gate QA, qui
   tourne sur le VPS APRÈS une suite complète de 18 minutes.

Carte en lecture seule (main `c204dbf`) : le plafond de fichiers n'a qu'une
implémentation (`analysis/qa.py`, `MAX_FILES`), exécutée en dernier ; le
diff a quatre définitions selon l'endroit ; `budget_semantique` est déclaré
mais jamais comparé aux morceaux réellement produits ; le Skill `preflight`
prescrit l'ordre exact du faux vert. Cette unité ferme la question : **un
seul contrôle, sur le contenu scellé exact, avant tout ce qui coûte**.

## Métrique primaire

Métrique 2 de `ROADMAP-V5.2` §1.0bis, *time-to-first-real-risk* : délai entre
une soumission et un verdict, et temps d'opérateur. Protégés et inchangés :
les plafonds (300 lignes, 8 branches, 6 morceaux, 12 fichiers), le verdict du
gate, la population de tests.

## Chemin nominal

`scripts/ci/tranche_brief.py` devient le **contrôle de cadrage partagé**,
toujours sans paramètre, toujours en bibliothèque standard :

1. **scellé** — rien de non indexé, rien de non suivi : ce qui est jugé est
   exactement ce que le commit emportera ;
2. **le diff de la livraison, défini une fois** : l'index contre la base de
   fusion avec `origin/main` — après scellement, identique à `base...tête`
   que reçoit le gate QA ;
3. **fichiers** : comptés par la fonction du gate lui-même, extraite de
   `run_qa` dans `analysis/qa.py` sans changer son comportement, contre
   `MAX_FILES` lu au même endroit ;
4. **morceaux QA** : `sans_contenus_retires` puis `split_diff` du gate sur ce
   même diff, contre `budget_semantique` déclaré ;
5. **brief** : un seul, en-tête, sections, plafonds, lignes mesurées —
   inchangé.

Il tourne à trois endroits, le même code :

- **en local**, Skill `preflight` : sceller, PUIS ce contrôle, PUIS suite,
  campagne et push ;
- **job `tests`** (GitHub) : l'étape existante « Refuse a delivery that was
  never framed », déjà avant toute installation — un diff hors limites
  arrête le job en secondes ;
- **job `qa`** (VPS) : `deploy/run-qa.sh` le lance dans le worktree détaché
  de la tête jugée, AVANT de charger `.env` et d'appeler le modèle.

## Chemin d'erreur

Quatre branches, quatre actions distinctes :

1. **Livraison non scellée** — fichier modifié non indexé, ou non suivi →
   sortie `2`, « je n'ai pas pu regarder » : indexer ou retirer, puis
   relancer. Jamais un vert.
2. **Plus de fichiers que le plafond** → sortie `1`, nomme les deux
   nombres : découper la livraison.
3. **Plus de morceaux QA que déclarés** → sortie `1`, nomme les deux
   nombres : refaire le cadrage (recalibrer ≤ 6 ou découper).
4. **Gate illisible** — `analysis/qa.py` absent ou non importable → sortie
   `2` : l'arbre est incomplet, rien ne conclut.

Sur le VPS, une sortie non nulle du contrôle est propagée telle quelle et
**aucun modèle n'est appelé**.

## Interruption

Le contrôle n'écrit rien : interrompu, il ne laisse aucun état. Un job
interrompu avant lui n'a rien payé ; interrompu après, il a déjà un verdict
de cadrage dans son journal.

## Reprise

Relancer le contrôle sur le même contenu rend le même verdict : il est
déterministe, sans horloge ni réseau. Un contenu modifié se rescelle et se
recontrôle ; aucun contrôle antérieur à l'indexation finale ne vaut preuve.

## Surfaces jumelles

**Fermées par cette unité :**
- le **compte de fichiers** : une fonction dans `analysis/qa.py`, appelée par
  le gate et par le contrôle — plus aucune seconde règle possible ;
- le **plafond de fichiers** : `MAX_FILES`, lu par le contrôle, jamais
  recopié ; `docs/LIVRAISON.md` le cite en prose, sans ligne de tableau que
  `test_livraison_autorite.py` confondrait avec un plafond de brief ;
- le **diff** jugé en local et en CI : une définition, l'index contre la
  base de fusion, qui vaut la tête après scellement.

**Nommée, non fermée** : le gate QA sur le VPS construit encore son propre
`base...tête` avec un `origin/main` fraîchement fetché, qui peut différer du
`origin/main` de la CI si `main` a bougé entre les deux. Le contrôle lancé
sur le VPS juge ce même état : un écart se voit, il ne passe pas.

## Doubles nécessaires

Aucun double : les scènes construisent de vrais dépôts git temporaires et
lancent le vrai script, comme les scènes existantes ; le gate est appelé avec
son paramètre `call` déjà strict (un appel non attendu fait échouer la
scène).

## Bloqueur MVP contre dette

**Bloqueur** : le scellement, le compte de fichiers et de morceaux dans le
contrôle partagé, son appel sur le VPS avant le modèle, la doctrine.

**Dette nommée** :
- `branches_non_nominales` reste déclaré, jamais mesuré — aucune mesure
  mécanique honnête d'une « action corrective distincte » ;
- les ancres de campagne et la composition du manifeste restent jugées par
  leurs tests et par `test_scope.sh`, qui force `full` au lieu de refuser ;
- les jobs d'exploitation déclenchés par marqueur (`panel`, `run-now`…) ne
  sont pas des validations de livraison et ne sont pas touchés.
Checkpoint de fermeture : le relevé des cinq livraisons naturelles du
chantier « Réduction globale du temps et du coût des validations ».

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| **le défaut observé** : 12 fichiers indexés et 1 laissé non indexé | nouvelle scène : le contrôle rend `2`, jamais `0` — sans le scellement il rendait vert |
| 13 fichiers scellés | nouvelle scène : sortie `1` nommant 13 et 12 |
| un fichier non suivi | nouvelle scène : sortie `2` |
| plus de morceaux que déclarés | nouvelle scène : sortie `1` nommant les deux nombres |
| une livraison conforme passe | les scènes existantes de validité restent vertes |
| même compte que le gate | nouvelle scène dans `test_qa_gate.py` : la fonction extraite rend le compte que `run_qa` refuse, marqueur et artefact compris |
| le VPS contrôle avant le modèle | nouvelle scène dans `test_qa_gate.py` : dans `deploy/run-qa.sh`, l'appel du contrôle précède `.env` et `analysis/qa.py`, et son échec sort sans appeler le gate |
| aucun paramètre | `test_the_script_refuses_to_be_pointed_at_another_folder`, inchangé |

`test_work_left_unstaged_is_not_judged_as_submitted` **change de sens** : un
travail non indexé ne rend plus « valide », il empêche de conclure. C'est
l'objet même de la correction.

## Règle d'arrêt

L'unité s'abandonne si elle exige : de modifier un plafond, de retirer une
preuve ou un test, de toucher `tests.yml` ou `test_ci_topology.py` (qui
feraient payer la suite complète à chaque livraison de cette correction), de
donner un paramètre au script, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | mesuré (contenu scellé) | marge |
|---|---|---|---|
| `lignes_production_estimees` | 140 | **118** — `tranche_brief.py`, `run-qa.sh`, extraction du compte dans `qa.py` | 182 sur 300 |
| `branches_non_nominales` | 4 | 4 | 4 sur 8 |
| `budget_semantique` | 4 | **3** — découpeur du gate sur ce diff exact | 3 sur 6 |
| fichiers | 11 | **11** — par la fonction du gate | **1 sur 12** |

Mesuré par le contrôle que cette livraison introduit, lancé sur son propre
contenu scellé — et recoupé par un contrôle de session indépendant qui rend
les mêmes nombres. La marge de fichiers est faible et publiée : brief,
marqueur, contrôle et ses scènes, gate et ses scènes, `run-qa.sh`,
`LIVRAISON.md`, `CLAUDE.md`, Skills `preflight` et `tranche`.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
