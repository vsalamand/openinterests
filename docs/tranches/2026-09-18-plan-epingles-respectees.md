---
resultat_executable: le chemin nominal du plan d'exécution externe respecte les épingles qu'il pose, au lieu de les défaire à l'appel suivant
source_autoritative: docs/machine/PLAN-EXECUTION-EXTERNE.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 2
base_integree: 129f1b5dd8d359ec5af5b93fa4e4938f829b6045
fichiers_declares: 3
---

# Tranche — Le plan respecte les épingles qu'il pose

*Correction autorisée par Vincent le 2026-09-18 : « la correction minimale
ajoutant `--no-sync` à la commande concernée … une correction certaine du
chemin d'exécution du plan, sans changement de protocole ». **Aucune ligne
de production** : un document. Marges : 0 ligne sur une cible de 300 ·
3 fichiers sur un plafond de 12 · 2 morceaux de revue sur un budget de 6.*

**Exposition de cette unité : aucune.** Elle ne s'exécute pas, ne touche
aucune clé, aucun réseau, aucun capital. Elle corrige le texte de commandes
que l'opérateur lance lui-même.

## Incertitude décisionnelle réduite

**Le chemin nominal du plan pouvait-il rendre `LOCAL_IDENTITY_PASS` ?**
Non, et personne ne le savait parce que personne ne l'avait lancé. La
séquence pose des épingles par `uv pip install --no-deps`, puis appelle
`uv run`, qui **resynchronise** l'environnement depuis les métadonnées du
projet et défait ce qu'on vient d'installer. Le contrôle d'identité, qui
compare le verrou à l'installé, refusait alors de conclure — quelles que
soient les variables fournies.

La question est fermée par la mesure, pas par le raisonnement : les deux
exécutions sont faites, sur le même clone et le même commit.

## Métrique primaire

La **vitesse d'amélioration de R** (`ROADMAP-V5.2` §1.0bis), par le seul
chemin qui produise aujourd'hui de la preuve neuve : le premier contact
réel avec l'exchange. Un plan dont la première commande ne peut pas passer
retarde ce contact sans rien protéger.

## Chemin nominal

Deux corrections dans `docs/machine/PLAN-EXECUTION-EXTERNE.md` §4.1, qui
sont les deux moitiés du même défaut.

`--no-sync` est ajouté aux **quatre** invocations `uv run` — identité,
répétition sans ordre, campagne, reprise d'incident — parce que les quatre
héritaient du même défaut.

L'installation du projet est ajoutée à l'étape 2, toujours `--no-deps` : la
fermeture transitive épinglée couvre les dépendances et **jamais le
projet**, que `uv run` installait silencieusement au passage. Retirer la
resynchronisation sans ajouter cette ligne rendrait un `ModuleNotFoundError`
à la place d'un verdict — une correction qui casse ce qu'elle répare.

Une note datée explique le défaut, la mesure et la portée, à l'endroit où
un opérateur lit les commandes.

## Chemin d'erreur

L'erreur à éviter est de **changer le protocole en croyant corriger la
commande**. Elle est fermée par construction : aucun scénario, aucune
condition de PASS, aucun verdict, aucune borne et aucune identité n'est
touché ; le diff ne contient que la ligne d'installation, le drapeau
répété quatre fois et la note. Le plan n'est pas gelé — vérifié dans
`docs/v5/FREEZE.json`, qui n'épingle aucun chemin `docs/machine/` — donc
cette correction n'est pas une révision et n'invalide aucun résultat.
Aucun résultat n'existe d'ailleurs : la campagne n'a jamais tourné.

## Interruption

Le fichier est suivi ; une écriture interrompue se défait par
`git checkout -- docs/machine/PLAN-EXECUTION-EXTERNE.md`. Aucun état hors
du dépôt, aucun artefact, aucun verrou.

## Reprise

Relire `git show 129f1b5:docs/machine/PLAN-EXECUTION-EXTERNE.md` et ce
brief : les deux corrections y sont nommées avec leurs lignes. Rien d'autre
à reconstituer.

## Surfaces jumelles

**Documents actifs modifiés** : aucun. `docs/machine/PLAN-EXECUTION-EXTERNE.md`
n'appartient pas à la liste des documents actifs de la table du contrat, et
aucune famille de fichiers de cette table n'est touchée.

**Le fait n'a qu'une seule surface, et c'est vérifié** : les quatre
commandes `probe_run` du chemin nominal n'existent qu'ici. Aucun script,
aucun workflow, aucune cible de `deploy/` ne les reproduit — mesuré par
`grep -rn 'probe_run' --include='*.md' --include='*.sh' --include='*.yml'`
sur `docs`, `scripts`, `deploy` et `.github` : les seules autres mentions
sont le nom du module dans la liste d'empreintes de
`docs/machine/PROBE-AUTHORIZATION.md` et des citations d'historique. C'est
pourquoi aucun test de cohérence n'est écrit : il n'y a pas de second
endroit à tenir égal, et un test de contenu sur une chaîne de caractères
serait précisément le défaut que le contrat interdit.

## Doubles nécessaires

Aucun. Rien n'est exécuté par cette unité.

## Bloqueur MVP contre dette

**Bloqueur du MVP 0, et c'est le premier de la session** : sans cette
correction, le contrôle d'identité ne peut pas rendre `PASS`, donc la
répétition sans ordre ne peut pas être atteinte, donc la campagne ne peut
pas tourner, donc la politique de retrait ne peut pas être qualifiée, donc
la porte pré-live ne peut pas verdir, donc le canary ne peut pas entrer.
Toute la chaîne était derrière un drapeau manquant.

**Aucune dette ouverte par cette unité.**

## Tests d'effet attendus

Aucun test neuf, et le contrat le veut ainsi : la commande n'a qu'une
surface, donc le seul test possible serait un test de contenu. La preuve
d'effet est **mesurée**, sur le même clone au même commit, et elle est
reproductible par quiconque :

- **sans** `--no-sync`, le contrôle rend, en plus des refus de variables :
  `non fait : dépendances non résolues … idna : épinglé 3.19, installé
  3.20 — le verrou et l'installation divergent` ;
- **avec** `--no-sync` et le projet installé à part, cette ligne
  **disparaît** et seuls demeurent les deux refus portant sur les
  variables absentes.

L'effet est donc observable sans aucun secret : c'est ce qui rend ce test
proportionné à une exposition nulle.

## Règle d'arrêt

Abandonner plutôt que sauver si la correction exige de toucher un scénario,
une condition de PASS, un verdict, une borne ou une identité du plan : ce
ne serait plus une correction de commande mais une révision, donc une
décision de Vincent et un objet hashé. Abandonner aussi si le gate rend
deux fois un BLOCK fondé de la même famille.

## Garanties et preuves

### Le contrôle d'identité ne refuse plus pour une divergence d'épingles
- scénario: deux exécutions du même verbe sur le même clone, avec et sans le drapeau
- commande: `uv pip install --no-deps -r deploy/probe-requirements.txt && uv run --no-sync python -m openinterests.research.machine.probe_run identity`
- attendu: la ligne `non fait : dépendances non résolues … idna` est absente ; seuls subsistent les refus `HL_AGENT_KEY` et `HL_ACCOUNT_ADDRESS`
- exécution: machine de développement
- fichiers: `docs/machine/PLAN-EXECUTION-EXTERNE.md`
- autorité: autonome

### Le projet s'installe sans jamais résoudre une dépendance de plus
- scénario: la fermeture épinglée couvre les dépendances, jamais le projet
- commande: `test -f src/openinterests/__init__.py && uv pip install --no-deps . && uv run --no-sync python -c 'import openinterests'`
- attendu: le module `openinterests` est importable et aucune version hors du verrou n'est installée — `--no-deps` l'interdit
- exécution: machine de développement
- fichiers: `docs/machine/PLAN-EXECUTION-EXTERNE.md`
- autorité: autonome

### Aucune spécification gelée n'est touchée
- scénario: le plan externe n'est épinglé par aucun chemin du manifeste de gel
- commande: `git diff --cached --name-only 129f1b5 -- docs/MACHINE-V2.md docs/ROADMAP-V5.2.md docs/v5/FREEZE.json docs/EXPERIMENT-2-PROPOSAL.md`
- attendu: aucune ligne — la correction porte sur un document non gelé et n'invalide aucun résultat
- exécution: machine de développement
- fichiers: `docs/machine/PLAN-EXECUTION-EXTERNE.md`
- autorité: autonome
