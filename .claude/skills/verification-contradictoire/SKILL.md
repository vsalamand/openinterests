---
name: verification-contradictoire
description: Avant de présenter une livraison qui touche des ordres, des positions, de l'argent, un état enregistré ou toute garantie annoncée (« jamais », « toujours », « fermé »), et pour traiter une objection reçue — remettre en question chaque garantie, chercher les situations réalistes qui l'invalident (échecs, opérations partielles, changements d'état pendant l'action, replis), vérifier que les preuves établissent le comportement annoncé et que les conclusions ne disent pas plus qu'elles.
---

# Vérification contradictoire — avant de présenter

Une fonctionnalité qui marche dans l'exemple testé n'est pas une garantie démontrée. Cette vérification est celle du
constructeur, faite avant la revue indépendante et avant Vincent (décision Vincent 2026-11-08). Elle complète
`docs/LIVRAISON.md`, « Ce que vaut une preuve », qui fait foi. Elle n'autorise aucun merge ; l'intégration reste celle
de `docs/LIVRAISON.md`, « Merger » : l'agent merge lui-même, sans jamais le proposer à Vincent.

Pour les ordres, le capital, les autorisations et l'isolation, la revue indépendante qui suit est de préférence la revue
**adverse de Codex**, ciblée sur les garanties listées ici : `python3 scripts/codex_review.py adversarial --cwd <worktree>
--base origin/main --focus "<garanties>"` (`docs/LIVRAISON.md`, « La chaîne de qualité »).

**Proportion.** La profondeur suit le risque (`docs/LIVRAISON.md`, les trois niveaux) : un affichage sans état, une
passe sur les affirmations du bilan ; ce qui envoie, modifie ou annule des ordres, ou touche le capital, les cinq
étapes complètes.

## 1. Écrire les garanties telles qu'elles seront annoncées

Lister chaque phrase que la PR ou le bilan affirmera (« jamais une entrée sans son stop », « la taille suit »,
« objection fermée »). Chacune s'écrit comme un état observable — le carnet de l'exchange, la position, le journal,
l'écran. Une garantie qui ne s'écrit pas ainsi n'en est pas encore une.

## 2. Chercher ce qui casse chaque garantie

Suivre l'action pas à pas, chaque pas qui touche l'extérieur (exchange, fichier, autre service) étant un point de
rupture, et pour chacun :

- **Échec** : refusé ; sans réponse ; réponse perdue mais appliquée ; exception avant ou après l'appel.
- **Absence** : un journal, un fichier ou une ligne qui manque — absent n'est pas vide. Une garde qui conclut « rien
  ne l'interdit » depuis une lecture vide ou absente se renverse : elle exige la preuve positive (le registre présent
  et intact, la ligne attendue lue), sinon l'état est gardé.
- **Partiel** : une seule de plusieurs jambes acceptée (un ordre et son stop attaché) ; une part remplie ; une écriture
  faite et pas l'autre ; un arrêt entre les deux.
- **Changement d'état pendant l'action** : un remplissage, une annulation, une autre demande, un redémarrage, le prix
  qui bouge entre la lecture et l'action.
- **Répétition** : reprise après arrêt, double clic, réponse rejouée — jamais doubler une opération incertaine.
- **Le repli lui-même** : annuler, revenir en arrière, refuser sont des actions qui échouent à leur tour. Suivre
  jusqu'à un état sûr qui ne dépend plus d'une réponse incertaine.

Chercher dans le code le chemin qui produit chaque issue, pas seulement le test qui existe déjà.

## 3. Juger chaque repli : change-t-il le risque ou le contrat ?

Pour chaque repli, écrire l'état où il laisse l'utilisateur : exposition, protection, ordres au carnet, message reçu.
S'il laisse moins de protection qu'annoncé, une autre taille, ou une action que l'utilisateur n'a pas demandée, ce
n'est pas une finition : le ramener à un état sûr conforme au mandat ; si le mandat ne tranche pas, c'est un
changement matériel, présenté à Vincent. Un résultat partiel ne s'annonce jamais comme un succès. Tout le reste se
tranche sans lui (`docs/LIVRAISON.md`, « Décider et avancer »).

## 4. Vérifier que la preuve établit la garantie

- Un test par contre-cas de l'étape 2, qui échoue sans la correction.
- L'assertion porte sur l'état relu, pas sur l'appel.
- La doublure se comporte comme l'exchange mesuré (essai Testnet, SDK réel) ; sinon le dire, avec ce qui n'est pas
  observé.
- La garde a sa mutation ciblée, tuée — rejouée comme la campagne la joue (`scripts/mutate_execution.py`, ses
  exclusions) : le jeu passe sur le code intact, et la mutation fait échouer le test de la garde, pas un test voisin.
  Une preuve qui ne peut pas échouer ne prouve rien. Un survivant est soit un test manquant, soit une mutation
  équivalente dite avec sa raison — jamais un « tué » compté.

## 5. Des conclusions fidèles aux preuves

« Jamais » et « toujours » seulement si chaque chemin de l'étape 2 est couvert ; sinon « sur ces cas : … », et le
reste en « non vérifié ». **Une correction est un nouveau changement** : repasser l'étape 2 sur le correctif lui-même
avant de le dire fermé.

## Exemples vécus (2026-11-08, modifier un ordre au carnet)

- « L'ordre et son stop toujours alignés » : le repli annulait le stop refusé et laissait l'entrée active sans stop,
  annoncée « Order updated ». Repli qui réduit la protection (étape 3).
- « Jamais une position plus grande » : annuler le reste ne retire pas ce qui est déjà rempli. Garantie plus forte que
  sa preuve (étape 5).
- Sur le correctif lui-même (étape 5) : un remplissage sur le nouvel ordre avant le retour en arrière ; l'annulation
  du dernier repli répondue sans effet — l'ordre annoncé annulé restait au carnet ; l'annulation immédiate d'un parent
  en partie rempli emportait son stop attaché — ce qui était rempli restait un cycle sans stop.
- « Une préparation vit le temps de sa visite » (2026-11-09, #1243) : la garde qui protégeait un trade confirmé lisait
  « aucune décision » dans un journal abîmé, puis dans un journal absent — un ordre au carnet annulé par une simple
  visite. Absent ou illisible n'est jamais une preuve (étape 2, absence).
- Sur la preuve (étape 4) : des relectures de mutations incluaient le test de cohérence des ancres, qui échoue dès
  qu'un fichier est muté — chaque mutation « tuée » sans rien mesurer ; rejouées honnêtement, deux survivaient.

## Avec la revue indépendante

La revue indépendante (`revue-produit-ux` §8, `references/revue-independante.md`) reçoit la liste des garanties de
l'étape 1, refait les étapes 2 à 5 sans lire d'abord les conclusions du constructeur, et rend ce qui change la
décision.
