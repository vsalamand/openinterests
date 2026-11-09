---
resultat_executable: La règle « aucun code sans son nom » couvre tout le projet et les sessions de travail, portée par docs/LIVRAISON.md et rappelée par CLAUDE.md.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 1
---

# Tranche — Aucun code sans son nom, dans tout le projet

## Incertitude décisionnelle réduite
Le principe 5 de `docs/LIVRAISON.md` ne visait que les textes de livraison.
Le 2026-09-15, une session entière a parlé de « A », « B » et « C2 » sans
jamais dire ce qu'ils désignaient (Vincent : « A veut dire quoi ? B signifie
quoi ? C2 pareil ? »). Cette livraison ferme la question de la portée : la
règle vaut partout où un humain lit, sessions de travail comprises.

## Métrique primaire
Temps d'opérateur (`ROADMAP-V5.2` §1.0bis, métrique 2) : un nom qu'il faut
décoder retarde la décision qu'il devait servir.

## Chemin nominal
Le principe 5 de `docs/LIVRAISON.md` porte la règle et sa portée ; `CLAUDE.md`
§5, lu à chaque session, y renvoie en une puce. Aucun Skill ne la recopie.

## Chemin d'erreur
Aucune branche mécanique : la règle est une règle de présentation, que le
gate QA et Vincent relisent. Un texte fautif se corrige dans la même boucle.

## Interruption
Sans objet : deux fichiers de doctrine, aucun état.

## Reprise
Sans objet.

## Surfaces jumelles
La règle vit à UN endroit (`docs/LIVRAISON.md`, principe 5) ; `CLAUDE.md`
renvoie sans la reformuler. La mémoire de session n'est pas la règle.

## Doubles nécessaires
Aucun.

## Bloqueur MVP contre dette
Bloqueur : la portée écrite dans le contrat. Dette nommée : aucun contrôle
automatique ne détecte un code seul — non proposé sans problème répété et
mesuré ; les textes déjà écrits ne sont pas réécrits rétroactivement.

## Tests d'effet attendus
`tests/test_livraison_autorite.py` reste vert : l'autorité reste unique,
`CLAUDE.md` renvoie au contrat, aucun Skill ne recopie de plafond. Aucun test
de contenu n'est ajouté (« le fichier contient la phrase X » est proscrit par
ce même fichier de tests).

## Règle d'arrêt
L'unité s'abandonne si elle exige de renommer un code dans le code, un
registre gelé, un pré-enregistrement ou un test.

## Clôture
Les coûts réels se déposent dans le commentaire de clôture de la PR.
