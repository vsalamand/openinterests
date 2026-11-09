---
resultat_executable: `scripts/ci/tranche_brief.py` refuse une livraison qui touche une famille de fichiers du workflow sans modifier et nommer son document, ou qui modifie un document actif sans le nommer dans les surfaces jumelles de son brief.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 120
branches_non_nominales: 3
budget_semantique: 5
---

# Tranche — Empêcher mécaniquement les prochains oublis documentaires

*Mandat Vincent 2026-09-17, « Documents et Skills actifs cohérents sans
rappel », livraison 2 sur 2. Base réelle : `97663ce` (contient « Rendre vrais
les documents du workflow », #503). Arbitrages de Vincent le même jour : le
catalogue de `scripts/mutate_execution.py` est exempté par sa seule région
structurelle ; la correspondance des scripts de CI est corrigée comme
ci-dessous. Aucun nouveau registre, document d'autorité, job CI ni mécanisme
de synchronisation. Fichiers exclus du merge autonome (`scripts/ci/`,
`docs/LIVRAISON.md`, `tests/test_livraison_autorite.py`) : le merge attend
Vincent.*

## Incertitude décisionnelle réduite

**Une livraison qui change le workflow peut-elle encore laisser son document
faux sans que rien ne le refuse ?** Oui aujourd'hui : #503 a dû corriger à la
main cinq documents qu'aucun contrôle n'avait retenus. Après cette
livraison, l'oubli est refusé avant toute dépense.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) : la livraison
protège la **vitesse d'amélioration**, en supprimant les rappels de Vincent
et les rounds perdus sur une procédure fausse.

## Chemin nominal

`valider()` appelle, après les sections, un contrôle des documents :

1. la correspondance `DOCUMENTS_DU_WORKFLOW`, lue dans l'ordre, la première
   règle qui s'applique décidant :
   - `scripts/ci/tranche_brief.py` → `docs/LIVRAISON.md` ;
   - `scripts/ci/` (le reste) et `.github/workflows/` → `docs/CI-LIMITS.md` ;
   - `analysis/qa.py` et `deploy/run-qa.sh` (gate QA) → `docs/LIVRAISON.md` ;
   - `scripts/cloture_livraison.py` (clôture mécanique) → `docs/LIVRAISON.md` ;
   - `scripts/devbox/` (machine de développement) → `docs/DEVBOX.md` ;
   - `scripts/mutate_execution.py` (campagne et reprise) → `docs/DEVBOX.md`,
     **sauf** si chaque ligne modifiée tombe dans la région structurelle du
     catalogue : de la première ligne de l'affectation `CARRIED` à la
     dernière de l'affectation `MUTATIONS`, localisées par analyse
     syntaxique du fichier indexé, jamais par des numéros figés ;
2. pour chaque famille touchée, son document doit être **dans le diff** et
   son chemin **écrit dans la section « Surfaces jumelles »** du brief ;
3. tout document de `DOCUMENTS_ACTIFS` (`CLAUDE.md`, les documents de la
   correspondance, `docs/PILOTAGE.md`, `docs/README.md`, les Skills sous
   `.claude/skills/`) présent dans le diff doit avoir son chemin écrit dans
   cette même section.

La correspondance et la liste sont publiées dans `docs/LIVRAISON.md`, « Le
même fait tenu à deux endroits », sous « Surfaces jumelles du workflow » ;
`tests/test_livraison_autorite.py` tient l'égalité.

**Ce que le contrôle ne fait pas** : il ne juge jamais si la prose est vraie.
Le gate QA garde la responsabilité du sens du brief et du diff.

## Chemin d'erreur

Trois branches, trois gestes :

1. **famille touchée, document absent du diff ou non nommé** → `Refus` qui
   nomme le fichier, la famille et le document : mettre le document à jour
   et le nommer ;
2. **document actif modifié, non nommé** → `Refus` : écrire son chemin dans
   « Surfaces jumelles » ;
3. **région du catalogue illisible** (fichier indexé non analysable, `CARRIED`
   ou `MUTATIONS` introuvable, hunk illisible) → `Ignorance` (`2`) : on ne sait
   pas si le harnais a changé, donc ni exemption ni refus inventé.

## Interruption

Contrôle sans état : un arrêt ne laisse rien. La branche est poussée dès
qu'elle doit survivre à la session.

## Reprise

Relancer `python3 scripts/ci/tranche_brief.py` sur le contenu rescellé.

## Surfaces jumelles

- `scripts/ci/tranche_brief.py` (`DOCUMENTS_DU_WORKFLOW`, `DOCUMENTS_ACTIFS`)
  ↔ `docs/LIVRAISON.md` (table publiée) — égalité tenue par
  `tests/test_livraison_autorite.py` ;
- les noms `CARRIED` et `MUTATIONS` ↔ `scripts/mutate_execution.py` — un test
  vérifie qu'ils y sont des affectations de premier niveau ;
- cette livraison touche elle-même `scripts/ci/tranche_brief.py` et donc
  `docs/LIVRAISON.md`, qu'elle modifie et nomme ici.

## Doubles nécessaires

Aucun double : les tests construisent de vrais dépôts git temporaires, comme
les tests existants de `tests/test_tranche_brief.py`, sans réseau, sans
GitHub et sans date courante.

## Bloqueur MVP contre dette

**Bloqueur** : sans ce contrôle, le mandat « aucun rappel de Vincent » repose
sur la mémoire de l'agent.

**Dette nommée** :

- un document nommé et modifié peut rester faux : le contrôle ne lit pas la
  prose (limite assumée, gate QA) ; checkpoint : aucun ;
- la correspondance ne couvre que cinq familles ; une famille nouvelle
  s'ajoute à la table et au code dans la même livraison ; checkpoint : le
  relevé des cinq livraisons naturelles qui suivent.

## Tests d'effet attendus

| comportement | test qui tombe s'il disparaît |
|---|---|
| famille touchée sans son document → refus | `test_une_famille_touchee_sans_son_document_est_refusee` (une scène par famille) |
| document présent mais non nommé → refus | `test_un_document_de_famille_non_nomme_est_refuse` |
| famille touchée, document modifié et nommé → cadré | `test_une_famille_documentee_et_nommee_est_cadree` |
| règle la plus précise d'abord (`tranche_brief.py` ≠ `CI-LIMITS.md`) | `test_le_controle_de_cadrage_releve_du_contrat_pas_des_limites` |
| catalogue seul modifié → exempté | `test_une_mutation_ajoutee_au_catalogue_n_exige_pas_devbox` |
| une ligne hors catalogue → `DEVBOX.md` exigé | `test_une_ligne_hors_du_catalogue_exige_devbox` |
| suppression juste après le catalogue → `DEVBOX.md` exigé | `test_une_ligne_supprimee_juste_apres_le_catalogue_exige_devbox` |
| région illisible → ignorance | `test_un_catalogue_introuvable_est_une_ignorance` |
| document actif non nommé → refus | `test_un_document_actif_modifie_doit_etre_nomme` |
| table publiée = constantes | `test_la_correspondance_publiee_est_celle_que_le_controle_applique` |
| les deux noms existent dans le harnais réel | `test_les_bornes_du_catalogue_existent_dans_le_harnais` |

## Estimation et marge

120 lignes de production déclarées, dont environ 25 de constantes, 45 pour
la région du catalogue et les hunks, 35 pour les deux vérifications ; marge
de 180 lignes sous la cible de 300. Tests : environ 150 lignes. Six
fichiers (brief et marqueur compris), marge de six. Morceaux QA : 5
déclarés, à mesurer. Incertitude : le découpage du gate sur le diff de
`tests/test_tranche_brief.py`.

**Mesuré au scellement** : 116 lignes de production pour 120 déclarées,
6 fichiers. Passe de mutations manuelles avant le push (le contrôle n'est
pas dans le catalogue de la campagne) : exemption retirée, région ignorée,
nommage non exigé, présence non exigée, ordre des règles inversé, documents
actifs non contrôlés, suppression pure non élargie — **7 tuées sur 7**. Les
deux premières passes ont laissé survivre le nommage (motif trop large) et
la suppression pure (aucune scène au bord) : deux tests resserrés ou
ajoutés, puis rejoués.

**Effet constaté sur la branche produit en cours** (« Câbler l'ordre
approuvé », lecture seule) : ses ajouts au catalogue sont exemptés ; son
brief devra nommer `docs/PILOTAGE.md` s'il est rejugé après ce merge.

## Règle d'arrêt

Arrêt et rapport consolidé si : l'exemption du catalogue exige de modifier
le harnais ; la livraison dépasse 450 lignes de production, 12 fichiers ou 6
morceaux ; un second blocage de la même famille au gate.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`).
