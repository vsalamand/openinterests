---
resultat_executable: une livraison ne peut plus être soumise sans un brief de tranche valide
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 300
branches_non_nominales: 8
budget_semantique: 6
---

# Tranche — le cadrage devient une condition de soumission

## Incertitude décisionnelle réduite

*Une livraison non cadrée peut-elle encore atteindre la CI coûteuse ?*
Aujourd'hui oui : le cadrage vit dans la conversation, donc il n'existe
pas. L'unité B2 (PR #438) l'a payé — 4 396 lignes sur 12 fichiers, 25
morceaux de revue, 21 minutes de suite puis 16 de contrôle qualité,
plusieurs rounds correctifs, des chemins nominal/erreur/repli découverts
APRÈS le push. Aucune règle n'avait été enfreinte : il n'y en avait pas.

## Métrique primaire

Métrique 2, *time-to-first-real-risk* : le délai entre une décision et une
information externe utile. Un round correctif coûte une suite complète, un
contrôle qualité complet et un aller-retour d'arbitrage. Ce qui est
protégé, et qui ne bouge pas d'un octet : capital, secrets, ordres
indéterminés, mise à plat, récupération.

## Chemin nominal

`python3 scripts/ci/tranche_brief.py` trouve **un** brief ajouté ou
modifié sous `docs/tranches/`, valide son en-tête, ses trois plafonds, ses
onze sections, et confronte `lignes_production_estimees` aux lignes de
production réellement ajoutées. Sortie `0`, chemin du brief sur stdout.
Le job CI enchaîne sur les installations.

## Chemin d'erreur

Sortie `1`, stdout **vide**, raison nommée sur stderr. Les gardes sont
nombreux ; les actions correctives distinctes sont **huit** : écrire un
brief · n'en garder qu'un · corriger l'en-tête · remplir un champ ·
corriger un plafond déclaré · **découper la tranche** (mesure >
déclaration) · remplir une section · réparer l'environnement d'exécution.
Aucun refus ne sort sur stdout : le job lit stdout, et un refus bavard y
ressemblerait à une décision.

L'ignorance — dépôt illisible, base de comparaison absente, brief annoncé
par git mais illisible sur le disque — sort en `2`, jamais en `0`. Les deux
bloquent ; `1` dit « pas cadrée », `2` dit « je n'ai pas pu regarder ».

## Interruption

Le script n'écrit rien, ne verrouille rien, n'appelle aucun réseau et
n'ouvre aucune ressource durable. Interrompu, il ne laisse aucun état
partiel : l'arbre git et le disque sont ceux d'avant. Il n'y a donc rien à
nettoyer, et c'est une propriété de conception, pas un heureux hasard.

## Reprise

Relancer est la reprise : le contrôle est une fonction pure de l'arbre git
et du disque, sans mémoire entre deux exécutions. Deux exécutions
consécutives sur le même arbre rendent le même code et le même message.

## Surfaces jumelles

Trois faits sont tenus à deux endroits, et chacun est gardé :

- le dossier `docs/tranches` — script et tests en portent chacun une copie,
  et le test compare le **comportement**, pas la constante ;
- les trois plafonds — script et tests, idem ;
- **l'autorité de livraison**, la plus dangereuse. `docs/LIVRAISON.md`
  reprend ce que le Skill `ship` portait encore ; `ship` perd son
  invocation automatique et porte un bandeau qui dit où la règle vit. Il
  reste **une livraison de plus** sur le disque, et c'est délibéré : le
  supprimer ici enverrait 272 lignes de pur retrait au modèle du gate
  (15 456 caractères, 22 % du diff) sans rien lui apprendre, et ferait
  passer cette tranche de six morceaux à huit. La tranche 2 le supprime,
  avec les deux lecteurs mécaniques qui le nomment encore
  (`deploy/health_check.py`, la liste blanche du manifeste).

## Doubles nécessaires

Aucune doublure. Les tests montent de **vrais dépôts git** en `tmp_path` et
lancent le **vrai script** en sous-processus : ni `monkeypatch` sur git, ni
faux `subprocess`. Ce qui est vérifié est le comportement observable —
code de sortie, stdout, stderr — jamais une valeur de retour interne.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : le contrôle déterministe qui refuse une
soumission non cadrée, et l'absorption de `ship` — son autorité passe dans
`docs/LIVRAISON.md` et dans les trois Skills, son invocation automatique
est coupée.

**Dette déclarée, fermée par la tranche 2** — (1) la **suppression du
fichier** `ship` et de ses deux lecteurs mécaniques ; (2) le préflight
complet (chemin → test d'effet, doubles stricts, tests non vacuaires, scan
de secrets, artefacts générés vérifiés mécaniquement, morceaux QA réels ≤
`budget_semantique`) ; (3) la réduction de `PILOTAGE.md` à son rôle d'état
courant ; (4) la réforme du gate. Aucune n'est un prérequis de celle-ci ;
(2) est nommée dans `.claude/skills/preflight/SKILL.md`, (1) dans le
bandeau de `ship` lui-même.

## Tests d'effet attendus

`tests/test_tranche_brief.py`, 35 scènes. Ce qu'elles feraient tomber :

- retirer le contrôle → toutes les scènes de refus tombent ;
- rendre `0` sur une ignorance → deux scènes tombent, et elles exigent un
  mot du domaine sur stderr, parce que `python3 script_absent.py` sort
  déjà en `2` ;
- chercher le brief dans l'arbre au lieu du diff → la scène du brief déjà
  mergé tombe ;
- compter toutes les lignes au lieu des lignes de production → deux scènes
  tombent (vérifié en cassant la propriété, pas supposé) ;
- ajouter un paramètre au script → la scène qui relit le fichier tombe ;
- juger le dernier commit au lieu de l'index → la scène de la livraison
  préparée mais pas encore committée tombe, et le préflight local
  refuserait toute tranche avant son commit ;
- supprimer le brief de cette livraison → la scène d'auto-application
  tombe.

## Règle d'arrêt

Trois échecs locaux du contrôle sur cette tranche = retour au cadrage,
jamais une quatrième correction. Et si l'absorption de `ship` devait
supprimer une autorité encore indispensable sans équivalent, la tranche
s'arrête et la question remonte à Vincent — elle ne se contourne pas.
