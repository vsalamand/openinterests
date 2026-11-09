---
resultat_executable: Les documents et le Skill actifs du workflow disent ce que le dépôt fait aujourd'hui, et `tests/test_livraison_autorite.py` fait échouer chacune des divergences mécaniques relevées le 2026-09-17.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 0
branches_non_nominales: 1
budget_semantique: 5
---

# Tranche — Rendre vrais les documents du workflow

*Mandat Vincent 2026-09-17, « Documents et Skills actifs cohérents sans
rappel », livraison 1 sur 2 ; plan revu par Fable avant ce mandat. Base
réelle : `eead600`. Aucun code de production, aucune stratégie, aucune
donnée de recherche, aucune action externe. Les fichiers touchés (`CLAUDE.md`,
`.claude/`) excluent le merge autonome : le merge attend Vincent.*

**Décision d'autorité portée par ce mandat** : `docs/PILOTAGE.md` est
l'unique document de l'état courant ; `docs/ETAT.md` devient explicitement
la photographie historique du 31 août 2026, contenu conservé.

## Incertitude décisionnelle réduite

**Un lecteur qui ouvre les documents actifs peut-il agir sur ce qu'ils
disent ?** Non, le 2026-09-17 : `CLAUDE.md` annonce un quota GitHub
« attendu le 2026-09-01 » et « 95 échecs legacy » ; il ne renvoie pas à la
machine de développement éphémère ; le Skill `preflight` prescrit
`-m "not historical"` et un Playwright non épinglé, alors que la CI joue
`not historical and not sdk_contract` avec `playwright==1.62.0` — sur le
Mac, sans le SDK, sa commande ferait échouer les deux tests du contrat du
SDK ; `docs/DEVBOX.md` ne dit ni ce qui fait l'identité d'une reprise, ni
qu'aucune reprise ne survit à la suppression de la machine ; `PILOTAGE.md`
ignore le merge autonome, la clôture mécanique, la machine et la reprise
exacte ; cinq renvois présentent encore `ETAT.md` comme l'état courant ; la
carte `docs/README.md` omet `MACHINE-V2.md`, `EXPERIMENT-3-CANDIDATE.md`,
`VPS-INVENTAIRE.md`, `machine/` et `tranches/`, et annonce six chemins gelés
quand `FREEZE.json` en épingle sept.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) n'est déplacée : la
livraison protège la **vitesse d'amélioration** en retirant les rounds
perdus à suivre une procédure fausse.

## Chemin nominal

1. **Tests d'abord**, dans `tests/test_livraison_autorite.py`, rouges sur
   `eead600` :
   - la commande de suite que citent le Skill `preflight` et
     `docs/DEVBOX.md` porte la sélection et la version de Playwright de
     l'étape « Run the suite » de `.github/workflows/tests.yml`, **seul
     endroit exécutable** où elle est définie, et chacun nomme ce fichier ;
   - les familles de la clé de reprise publiées dans `DEVBOX.md` sont les
     clés du dictionnaire `familles` de `identite()` dans
     `scripts/mutate_execution.py`, lues par analyse syntaxique ;
   - `CLAUDE.md` renvoie à `docs/DEVBOX.md` et ne porte ni compteur
     d'échecs ni date d'attente ;
   - chaque renvoi à `ETAT.md` dans les documents actifs le qualifie
     d'historique, et `ETAT.md` se déclare historique et renvoie à
     `PILOTAGE.md` ;
   - `PILOTAGE.md` pointe vers chaque capacité du workflow : merge autonome
     et clôture (`scripts/cloture_livraison.py`), machine (`docs/DEVBOX.md`),
     reprise exacte (`scripts/mutate_execution.py`) ;
   - `docs/README.md` nomme chaque fichier et sous-répertoire de `docs/`, et
     le nombre de chemins gelés qu'il annonce est celui de `FREEZE.json`.
2. **Puis les documents**, jusqu'au vert : `CLAUDE.md` (§4 sans état
   volatil, renvoi machine, `ETAT.md` historique), Skill `preflight`
   (commande alignée, source citée), `DEVBOX.md` (source citée, six
   familles, limite de la reprise), `PILOTAGE.md` (bloc « Workflow de
   livraison » inséré après la ligne « Livraisons », hors des lignes que la
   session produit « Câbler l'ordre approuvé » modifie ; date d'en-tête et
   pied de sources), `ETAT.md` (bandeau historique), `docs/README.md` et
   `README.md` (renvois), `docs/CHATGPT-HANDOFF.md` (renvoi « ETAT frais »).

**Pourquoi la CI reste la définition unique, sans script neuf** : faire
appeler un script par `tests.yml` modifierait l'étape que
`tests/test_ci_topology.py` extrait et rejoue — un chantier CI que le
mandat exclut, et des lignes de production que le budget ne prévoit pas.
Le Skill et `DEVBOX.md` citent la CI et en reproduisent la sélection ;
l'égalité est tenue par un test.

## Chemin d'erreur

Une branche : **un test de cohérence tombe** → le document qui diverge se
réaligne sur sa source (CI, harnais, `FREEZE.json`, arborescence) ; la
source n'est jamais modifiée pour suivre le document.

## Interruption

Sans état : un arrêt laisse un worktree et une branche, poussée dès qu'elle
doit survivre à la session.

## Reprise

Repartir de la branche poussée ; aucun artefact ni campagne en jeu.

## Surfaces jumelles

- la commande de suite : `tests.yml` (définition) ↔ Skill `preflight` ↔
  `docs/DEVBOX.md` — égalité testée ;
- les familles de la reprise : `identite()` ↔ `docs/DEVBOX.md` — égalité
  testée ;
- les chemins gelés : `docs/v5/FREEZE.json` ↔ le compte de `docs/README.md`
  — égalité testée ;
- l'état courant : `docs/PILOTAGE.md` seul ; `ETAT.md` et ses renvois
  (`CLAUDE.md`, `README.md`, `docs/README.md`, `docs/CHATGPT-HANDOFF.md`,
  `PILOTAGE.md`) le disent historique — testé ;
- `docs/MACHINE-V2.md` et `docs/VPS-INVENTAIRE.md` citent aussi `ETAT.md` :
  le premier est gelé (non modifiable), le second raconte un constat daté ;
  ni l'un ni l'autre ne le présente comme l'état courant — hors périmètre,
  exclus du test nommément.

## Doubles nécessaires

Aucun : les tests lisent des fichiers du dépôt, sans réseau, sans GitHub et
sans date courante.

## Bloqueur MVP contre dette

**Bloqueur** : une procédure de préflight qui fait échouer deux tests sur le
Mac et un état courant introuvable.

**Dette nommée** :

- la liste des livraisons récentes de `PILOTAGE.md` reste écrite à la main ;
  checkpoint : la livraison optionnelle « Générer l'état mécanique récent »,
  admissible seulement après une dérive observée ;
- aucune reprise de campagne entre deux sessions de machine (journal lié à la
  destination, disque supprimé) ; checkpoint : aucun, documenté comme limite.

## Tests d'effet attendus

| divergence | test qui tombe si elle revient |
|---|---|
| sélection ou Playwright du Skill/DEVBOX ≠ CI | `test_la_commande_de_suite_citee_est_celle_de_la_ci` |
| familles publiées ≠ harnais | `test_les_familles_de_reprise_publiees_sont_celles_du_harnais` |
| état volatil ou renvoi machine absent dans `CLAUDE.md` | `test_la_memoire_projet_ne_porte_aucun_etat_volatil` |
| `ETAT.md` présenté comme courant | `test_etat_n_est_cite_que_comme_photographie_historique` |
| capacité du workflow absente du pilotage | `test_le_pilotage_pointe_vers_chaque_capacite_du_workflow` |
| fichier de `docs/` absent de la carte, compte gelé faux | `test_la_carte_des_docs_est_complete` |

## Estimation du paquet complet

- **Livraison 1 (celle-ci)** : 0 ligne de production (marge 300 sous la
  cible) ; tests estimés à 70 lignes, contre 40 au mandat — l'écart vient de
  six tests au lieu de trois, un par divergence relevée ; 11 fichiers
  (brief et marqueur compris), marge d'un fichier sous les 12 ;
  `tests/HISTORICAL-MANIFEST.json` n'ancre aucun des fichiers touchés
  (vérifié), et aucun fichier n'est ajouté sous `tests/`. Morceaux QA : 5
  déclarés, marge d'un. Incertitude : la taille du diff de `PILOTAGE.md`.
- **Livraison 2, « Empêcher mécaniquement les prochains oublis »** : 80 à
  120 lignes de production dans `scripts/ci/tranche_brief.py`, plus les
  tests ; environ 6 fichiers ; marge d'au moins 180 lignes sous la cible.

## Règle d'arrêt

Arrêt et rapport consolidé si : un alignement exige de modifier la CI, le
harnais ou un document gelé ; le paquet dépasse 12 fichiers ou 5 morceaux ;
un second blocage de la même famille au gate.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`).
