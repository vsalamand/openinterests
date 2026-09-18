---
resultat_executable: le point de pilotage redevient lisible d'un trait et porte les deux autorisations du 2026-09-18, la date cible du premier aller-retour réel et la métrique des délais entre décision et fait réel
source_autoritative: CLAUDE.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 5
base_integree: 8f5a17ba60d06c7877cc53742070d43b1fffa81a
fichiers_declares: 3
---

# Tranche — Remettre le pilotage à une page

*Mandat Vincent du 2026-09-18, après l'analyse de l'efficacité du projet.
Première des deux livraisons du paquet ; la seconde écrira dans
`docs/LIVRAISON.md` la règle de proportion et le moratoire sur la machine
de livraison. **Aucune ligne de production dans aucune des deux** : ce sont
des documents. Marges : 0 ligne sur une cible de 300 · 3 fichiers sur un
plafond de 12 · morceaux de revue **estimés à 4, mesurés à 5** par le
découpeur du gate sur ce diff exact, pour un plafond de 6 — l'écart vient
de `docs/PILOTAGE.md`, dont près de 500 lignes partent et dont le diff pèse
à lui seul quatre morceaux. Les deux chiffres restent ici.*

## Incertitude décisionnelle réduite

Deux questions ouvertes se ferment ici.

La première : **les autorisations que Vincent devait donner sont-elles
données ?** Les trois le sont depuis le 2026-09-18 — plan d'exécution
externe (testnet, clé dédiée, aucun capital réel), premier contact Telegram
réel, et financement du canary (`≤ 50 $`). Tant qu'elles ne sont écrites
nulle part, chaque session les redemande. Le document distingue désormais
une autorisation **acquise** d'une autorisation **exerçable** : le GO de
financement est le premier cas, et les quatre conditions de §2quater.5 qui
le retiennent sont nommées avec leur état.

La seconde, et c'est la vraie : **qu'est-ce qui bloque encore le premier
aller-retour réel ?** La réponse n'était lisible dans aucun document. Elle
l'est maintenant, et elle n'est pas celle qu'on croyait : l'autorisation
n'était pas le seul verrou. Le plan externe s'interdit lui-même de publier
une mesure de classe C tant que le code de sonde porte les étiquettes
retirées par la révision R7 — elles y sont encore, dans six fichiers — et
une revue adverse pré-testnet de l'unité C est exigée sans avoir été faite.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis n'est touchée : cette unité ne
modifie ni le produit, ni la recherche, ni une preuve de trading. Elle
protège la **vitesse d'amélioration** en rendant à nouveau lisible le
document qui porte l'état, et elle introduit une mesure de pilotage — jours
écoulés entre une décision et le fait réel qui la teste — qui n'existait
pas et dont l'absence a laissé passer quinze jours et cent livraisons sans
signal.

## Chemin nominal

`docs/PILOTAGE.md` est réécrit, pas édité : 579 lignes deviennent 191. Les
cinq sections de la règle d'origine sont conservées dans le même ordre —
cap, position, pourquoi, prochaine décision, qui agit. Y entrent les deux
autorisations, la date cible du 2026-09-25, les verrous restants, ce
que Vincent seul peut fournir, et la table de la nouvelle métrique. En
sortent le récit chronologique des mandats L1 à L4a, les tableaux de mesure
de la CI et l'historique de l'incident de facturation — intégralement
lisibles par `git log -p docs/PILOTAGE.md`, ce que le fichier dit lui-même
en tête.

## Chemin d'erreur

Une seule erreur possible et elle est mécanique : supprimer un pointeur que
le dépôt exige. `tests/test_livraison_autorite.py` en tient deux familles —
`docs/PILOTAGE.md` doit nommer chaque capacité du workflow
(`docs/LIVRAISON.md`, `scripts/cloture_livraison.py`, `docs/DEVBOX.md`,
`scripts/mutate_execution.py`), et toute mention de `ETAT.md` doit rester
voisine du mot « historique ». La première réécriture a perdu deux des
quatre pointeurs ; le test les a rendus, et ils sont revenus dans un
paragraphe qui dit à quoi ils servent plutôt que dans une liste.

## Interruption

Une réécriture interrompue laisse `docs/PILOTAGE.md` dans un état
intermédiaire, sans perte : le fichier est suivi, `git checkout --
docs/PILOTAGE.md` rend la version de la base, et aucune information
n'existe uniquement dans le nouveau texte — les deux autorisations sont
dans cette conversation et dans ce brief, le reste vient du fichier
précédent, que git conserve.

## Reprise

Relire `git show 6345999:docs/PILOTAGE.md` pour la version précédente, puis
reprendre la réécriture. Aucun état hors du dépôt, aucun verrou, aucun
artefact généré : cette unité n'a pas de reprise particulière à documenter,
et c'est une propriété de sa nature documentaire, pas un oubli.

## Surfaces jumelles

**Documents actifs modifiés, nommés comme la règle l'exige** :
`docs/PILOTAGE.md`.

Le fait tenu à deux endroits, ici, est **l'état courant du projet**.
`docs/ETAT.md` est la photographie du 2026-08-31 et ne doit jamais se lire
comme courant ; `docs/PILOTAGE.md` le porte seul depuis l'arbitrage Vincent
du 2026-09-17. La réécriture conserve cette asymétrie et la rend explicite
en §Sources. Le second jumeau est l'**inventaire des capacités du
workflow** : chaque outil que Claude emploie seul est nommé dans les deux
endroits qui décident — `docs/LIVRAISON.md` pour la règle,
`docs/PILOTAGE.md` pour le pointeur —, et
`test_le_pilotage_pointe_vers_chaque_capacite_du_workflow` tient l'égalité.

`CLAUDE.md` n'est pas touché : cette livraison ne change ni une décision
permanente, ni une convention, ni la carte des documents. La règle « aucun
testnet, aucune clé, aucun capital sans un GO explicite de Vincent » reste
vraie mot pour mot — un GO vient d'être donné, la règle qui l'exige ne
bouge pas. La seconde livraison du paquet, elle, touchera `CLAUDE.md`.

## Doubles nécessaires

Aucun. Cette unité n'exécute rien, n'appelle rien, ne construit aucun
transport et ne lit aucun secret. Il n'y a donc aucune interaction à
doubler, et la règle des doublures strictes par défaut ne trouve ici aucun
objet à régir.

## Bloqueur MVP contre dette

**Bloqueur du MVP 0** : rien dans cette unité. Elle ne débloque aucun
ordre ; elle rend visible ce qui les bloque.

**Dettes nommées, avec leur point de fermeture.** (1) Le réalignement des
étiquettes `C1a`–`C1d` et `C4a`–`C4c` retirées par la révision R7, dans six
fichiers — fermeture : mandat distinct, **avant toute publication d'une
mesure de classe C**, comme le plan externe l'exige lui-même. (2) La revue
adverse pré-testnet de l'unité C entière — fermeture : avant le premier
appel externe. (3) Les conventions de revue indépendante et de bascule de
modèle occupent encore un tiers de ce document faute d'un fichier à elles —
fermeture : si un document de conventions naît un jour, pas avant, parce
que le créer aujourd'hui ajouterait un document actif à la table des
surfaces jumelles et donc un contrôle de plus, ce que le moratoire de la
seconde livraison interdit précisément.

## Tests d'effet attendus

Aucun test neuf : cette unité n'ajoute aucun chemin de production, et un
test écrit pour honorer la règle plutôt qu'un comportement est le défaut,
pas la règle. Les tests qui tomberaient si le résultat disparaissait
existent déjà et ont été exécutés sur cette réécriture :

- `test_le_pilotage_pointe_vers_chaque_capacite_du_workflow` tombe si la
  réécriture perd un pointeur de capacité — **il est effectivement tombé**
  sur la première version, sur `scripts/cloture_livraison.py` et
  `scripts/mutate_execution.py` ;
- `test_etat_n_est_cite_que_comme_photographie_historique` tombe si
  `ETAT.md` réapparaît comme état courant.

`python3 -m pytest tests/test_livraison_autorite.py -q` : **35 passés, 1
échec**. L'unique échec est `test_la_carte_des_docs_est_complete` sur
`docs/.DS_Store`, fichier macOS ignoré par `.gitignore`, présent depuis le
2026-09-04, absent du dépôt et donc de la CI. Il est antérieur à cette
unité et n'en relève pas.

## Règle d'arrêt

Abandonner plutôt que sauver si la réécriture exige de créer un document
actif supplémentaire, de modifier la table des surfaces jumelles, ou de
toucher `scripts/ci/tranche_brief.py` : une livraison qui remet le pilotage
à plat en ajoutant un contrôle de plus s'est retournée contre son propre
objet. Abandonner aussi si le gate rend un BLOCK fondé de la même famille
deux fois — c'est un arrêt franc, pas un troisième round.

## Garanties et preuves

### Le point de pilotage nomme chaque capacité que Claude emploie seul
- preuve: `tests/test_livraison_autorite.py::test_le_pilotage_pointe_vers_chaque_capacite_du_workflow`
- exécution: suite CI
- fichiers: `docs/PILOTAGE.md`
- autorité: autonome

### La photographie historique ne se lit jamais comme l'état courant
- preuve: `tests/test_livraison_autorite.py::test_etat_n_est_cite_que_comme_photographie_historique`
- exécution: suite CI
- fichiers: `docs/PILOTAGE.md`
- autorité: autonome

### Le récit retiré reste intégralement récupérable
- scénario: le récit retiré est relu entier dans l'historique
- commande: `git show 6345999:docs/PILOTAGE.md | wc -l`
- attendu: `579` — la version précédente est entière dans l'historique, et le nouveau fichier dit en tête où la lire
- exécution: machine de développement
- fichiers: `docs/PILOTAGE.md`
- autorité: autonome
