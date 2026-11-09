---
resultat_executable: Le système de livraison a une seule autorité écrite, docs/LIVRAISON.md, et un test de cohérence tombe si un fait repart vivre à deux endroits.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 0
branches_non_nominales: 1
budget_semantique: 2
---

# Tranche — Cadrage des livraisons avant codage : une seule autorité

*Mandat Vincent 2026-09-12, confirmé le 2026-09-13. Livraison
documentaire du chantier « Livraison OpenInterests — validations locales
et CI ». Elle ne touche aucun code de production et ne modifie aucun
plafond.*

## Incertitude décisionnelle réduite

**Où va une règle de livraison, quand elle existe à trois endroits ?**
Le Skill `ship` (281 lignes, marqué « ne pas utiliser » depuis le
2026-09-08), `docs/LIVRAISON.md` et les trois Skills répondaient chacun à
la même question. Trois réponses à une question de livraison, c'est zéro
autorité : c'est ainsi que `--with playwright` a manqué à l'une des deux
commandes documentées, et que dix-neuf tests de rendu ont sauté en
silence dans la boucle de livraison.

Cette unité ferme la question par une répartition écrite et vérifiée :

| fichier | ce qu'il porte |
|---|---|
| `docs/LIVRAISON.md` | les RÈGLES |
| `CLAUDE.md` | le renvoi, et quand déclencher les Skills |
| `tranche` · `preflight` · `checkpoint` | les ÉTAPES, sans recopier une règle |
| `scripts/ci/tranche_brief.py` | les plafonds que la CI applique vraiment |

**Précisions Vincent du 2026-09-13, intégrées.** L'absorption n'ajoute
**aucune revue systématique** : `/code-review` reste un outil qu'on
invoque au cas par cas, et le seul passage obligatoire avant merge est le
gate. « Corriger dans la même boucle » reste **soumis aux STOP et budgets
déjà posés** — deux rounds, les plafonds, l'arrêt franc — et un constat
qui n'y tient pas devient une dette nommée ou rouvre le cadrage. La mise à
jour de `CLAUDE.md` **suit un changement réel** : une livraison qui ne
change ni décision, ni convention, ni état vivant n'y touche pas.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis n'est visée : la tranche ne
touche pas le moteur. Elle **protège** le coût de livraison — le nombre de
rounds payés parce qu'une règle était vraie à un endroit et périmée à son
jumeau.

## Chemin nominal

1. Lire `ship` en entier et trier : ce qui est encore applicable, ce qui
   appartient à l'époque révolue.
2. Absorber l'applicable dans `docs/LIVRAISON.md`.
3. Écrire dans `CLAUDE.md` le renvoi au contrat et le tableau de
   déclenchement des trois Skills — il n'en nommait aucun.
4. Retirer des Skills ce qu'ils recopiaient du contrat.
5. Supprimer `.claude/skills/ship/`.
6. `tests/test_livraison_autorite.py` tient la répartition.

## Chemin d'erreur

`tests/test_livraison_autorite.py` tombe. **Une seule action corrective,
quel que soit le test qui tombe** : le fait est revenu vivre à deux
endroits — le remettre à son unique endroit et faire pointer l'autre.
C'est la seule branche non nominale de cette tranche.

## Interruption

Sans effet. Aucun processus, aucun état persistant, aucune écriture hors
du dépôt. Une interruption laisse un arbre de travail partiel que
`git status` montre entièrement.

## Reprise

Relancer le test : il nomme la surface restée en double. Aucun état à
reconstruire.

## Surfaces jumelles

C'est le sujet même de la tranche. Trois jumelages étaient ouverts, et
sont fermés :

- **les plafonds chiffrés** — `tranche_brief.py` les applique,
  `LIVRAISON.md` les publie, le Skill `tranche` en portait une TROISIÈME
  copie dans son gabarit et dans sa section « Découper ». Le Skill ne les
  redit plus ; un test compare les deux copies restantes.
- **le déclenchement des Skills** — tableau identique dans
  `LIVRAISON.md` et attendu dans `CLAUDE.md`. Il ne vit plus que dans
  `CLAUDE.md` ; le contrat y renvoie.
- **la procédure d'attente** — `await_run.sh` était prescrit par
  `LIVRAISON.md` ET par `preflight`, après avoir rendu un échec sur un run
  encore actif. Les deux disent maintenant `gh run watch`. Le script reste
  dans l'arbre avec ses tests : il n'est plus la procédure, il n'est pas
  supprimé.

Jumelage volontairement conservé : les plafonds vivent dans le script
**et** dans le contrat. Un contrat qui n'énonce pas ses bornes est
illisible ; le test les compare, donc la divergence est impossible.

## Doubles nécessaires

Aucun. Les tests lisent les fichiers réels du dépôt et importent
`tranche_brief.py` par son chemin. Rien n'est simulé — un double du
contrat aurait exactement le défaut que la tranche corrige.

## Bloqueur MVP contre dette

**Bloqueur** : la répartition et la suppression de `ship`. Vincent ne
transporte plus le contexte ; une règle contredite par une copie périmée
lui coûte un arbitrage à chaque fois.

**Dette nommée** : les règles de `ship` appartenant à l'époque révolue ne
sont PAS absorbées et disparaissent avec lui — siège CTO
(`analysis/consult.py --lens comex`), constats de panel
(`docs/PANEL-FINDINGS.md`, `analysis/findings.py`, `deploy/.preview`),
validation VPS par `deploy/.trigger` et `deploy/.report`, auto-merge, et
le force-push de routine qui contredisait « toute réécriture d'histoire
coûte un gate ». Leur principe survivant — une décision d'architecture
passe par une relecture indépendante avant le merge — est tenu par la
boucle de revue de `docs/PILOTAGE.md`. **Checkpoint de fermeture** : si le
sort de la quarantaine rend `analysis/consult.py` à nouveau exécutable,
rouvrir la question du siège ; sinon elle reste close.

## Tests d'effet attendus

`tests/test_livraison_autorite.py`, quinze scènes. **Deux tombaient avant
la suppression de `ship` et passent après** —
`test_le_skill_ship_n_existe_plus` et
`test_aucun_document_ne_prescrit_plus_await_run[ship]` : l'effet est
observé, pas supposé.

- `test_le_skill_ship_n_existe_plus` — et les Skills sont exactement les
  trois nommés.
- `test_chaque_skill_renvoie_au_contrat` — une étape sans son autorité se
  relit comme une règle.
- `test_la_memoire_projet_renvoie_au_contrat_et_nomme_les_trois_skills` —
  `CLAUDE.md` n'en nommait aucun ; un Skill que rien ne nomme ne se
  déclenche pas.
- `test_les_plafonds_publies_sont_ceux_que_la_ci_applique` — tomberait si
  le contrat annonçait un plafond que le script n'applique pas.
- `test_aucun_skill_ne_recopie_un_plafond_chiffre` — tomberait au premier
  retour d'un chiffre dans un Skill.
- `test_le_declenchement_des_skills_n_est_ecrit_qu_une_fois` — tomberait
  si le tableau revenait dans le contrat.
- `test_aucun_document_ne_prescrit_plus_await_run` — tomberait si un
  document réordonnait la procédure retirée.

Ce sont des tests de **cohérence** : ils comparent deux surfaces qui
doivent dire la même chose, ou vérifient qu'un fait n'est dit qu'une fois.
Un test de contenu — « le fichier contient la phrase X » — casserait à la
première reformulation légitime sans rien attester.

## Un défaut que le changement de procédure a rendu permanent

Le contrat prescrit désormais `gh run watch`. Or
`tests/test_await_run.py` comptait ses guetteurs restants avec
`pgrep -f "gh run watch"` — **sans identifiant de run**, donc sur toute la
machine. Un `gh run watch` légitime lancé à côté, exactement ce que le
contrat demande de faire pour attendre une livraison, faisait tomber
**cinq scènes d'un coup**, sur un tout autre sujet que ce qu'elles
mesurent.

Ce n'est pas une coïncidence : sans cette correction, le défaut se
déclencherait à chaque préflight local mené pendant une attente de CI.

**Correction** : le motif porte l'identifiant du run de la scène. Ce que
le test doit prouver est qu'aucun guetteur **qu'il a lui-même fait
naître** ne survit ; un guetteur d'un autre run n'est pas son sujet.

**Preuve directe, pas par raisonnement** : les six scènes passent
**pendant qu'un `gh run watch` réel tourne** — la condition précise qui en
cassait cinq. Coût : zéro ligne de production, `tests/` n'entrant pas dans
le compte.

**Dette nommée, non corrigée ici.** `scripts/ci/await_run.sh:120` porte la
même ligne et rend le même compte global dans son rapport final. Elle
n'est pas touchée : le script **n'est plus la procédure**, cette ligne est
un rapport et non un verdict, et la corriger ferait passer au-dessus de
zéro une livraison déclarée à zéro ligne de production. **Checkpoint de
fermeture** : le retrait du script, quand plus rien ne l'invoque.

## Le manifeste historique

`tests/HISTORICAL-MANIFEST.json` porte l'empreinte de la composition de
`tests/`. Ajouter `tests/test_livraison_autorite.py` la change ;
`test_scope.sh` bascule alors en `full` en disant « manifeste périmé » —
il échoue fermé, c'est correct — et **vingt-six scènes qui vérifient la
RAISON de la décision tombent**. Une seule cause, vingt-sept chutes.

Seule l'empreinte concernée est patchée ; le manifeste n'est jamais
régénéré ici, ce qui perdrait des ancrages. À l'intégration de `main`, la
ligne était en conflit et **aucun des deux côtés n'était juste** : l'arbre
fusionné porte les deux fichiers de test neufs. Elle a été recalculée sur
l'arbre réel, pas choisie.

## Règle d'arrêt

Si l'absorption exigeait de modifier un plafond, de créer une règle
concurrente à `LIVRAISON.md`, ou de toucher au correctif produit en cours,
la tranche s'arrête et repart en cadrage. Aucune des trois n'a été
nécessaire.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge sous le plafond |
|---|---|---|---|
| `lignes_production_estimees` | 0 | **0**, confirmé sur le diff final | 300 sur 300 |
| `branches_non_nominales` | 1 | **1** | 7 sur 8 |
| `budget_semantique` | 2 | à relever à la clôture | 4 sur 6 |

**Pourquoi zéro ligne de production.** Le gate compte les fichiers `.py`
et `.sh` sous `src/`, `scripts/`, `analysis/`, `deploy/`. Cette tranche
touche `docs/`, `.claude/`, `CLAUDE.md` et `tests/` : aucun n'entre dans
ce compte. Le diff réel est de **+312 / −319 lignes**, dont 281 de pur
retrait. Le chiffre du gate n'est donc pas une mesure de l'effort : c'est
une mesure du coût de revue du code exécutable, et il est nul ici.

**La marge est totale, et ce n'est pas un argument pour élargir.** Le
périmètre est arrêté par le mandat — absorber, répartir, supprimer — pas
par le plafond restant.

**Incertitude déclarée** : le nombre de morceaux QA. Le diff est
documentaire mais long ; `budget_semantique` est estimé à 2 sans mesure
antérieure comparable. Le chiffre réel s'inscrit à la clôture, lu dans le
journal du gate.

## Clôture

- SHA livré : à remplir au merge.
- `minutes_hebergees` : à remplir au merge.
- `appels_modele` : à remplir au merge.
