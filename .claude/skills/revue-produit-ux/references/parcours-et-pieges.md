# Parcours et pièges déjà rencontrés

Lire les sections utiles au cas revu. Ce sont des erreurs réelles, relevées par les revues de Vincent ou par l'auto-revue.
Elles servent à les reconnaître. Elles ne créent aucune exigence universelle et n'autorisent aucune exécution.

## Configuration, puis décision, puis suivi

La chaîne complète :

**créer ou modifier → comprendre le résumé → aperçu → enregistrer, appliquer → détecter → liste ou notification →
décider → confirmer → suivre → terminer.**

- Toutes ces étapes ne sont pas obligatoires à chaque usage. Par exemple, Watching est une vue facultative d'un Setup
  qui attend sa Confirmation, sans autorisation anticipée ; le parcours principal commence à l'opportunité confirmée.
- Séparer la règle de détection et le type d'ordre. Une limite exécutée au toucher ne prouve ni une clôture au-delà d'un
  niveau, ni un retest tenu.
- Cas représentatifs à couvrir :
  - entrée immédiate ;
  - limite au carnet ;
  - remplissage partiel, puis sortie avec un reliquat ;
  - choix indisponible, avec sa raison ;
  - une autre position déjà ouverte (le book après ce trade) ;
  - même marché déjà occupé.

## Informations de décision perdues

Une passe de simplification a fait disparaître deux informations validées : les faits datés du Setup et de la
Confirmation dans le Why, et la ligne « At the stops after ». Avant de présenter, comparer chaque écran à sa référence
validée, ligne par ligne. Ne retirer une information que par une décision explicite.

Un niveau automatique et un niveau choisi doivent rester distincts à l'écran, nommés par leur référence.

## Scènes qui se contredisent

Ces contradictions sont toutes des BLOCKER. Elles passent inaperçues quand on ne relit que les chiffres.

- **Une stratégie d'exemple redondante.** Un Setup « croise au-dessus du niveau » et une Confirmation « clôture au-dessus
  du même niveau » ne font qu'une règle. Et une attente affichée prix sous le niveau voulait dire que le Setup avait déjà
  échoué.
- **Un graphique synthétique qui ne raconte pas l'histoire annoncée** : pas de balayage visible, une ancre Fib qui n'est
  pas un pivot. Tailler les bougies de la scène pour qu'elles portent l'histoire.
- **Une annulation impossible.** Une limite d'achat ne peut pas être annulée par l'échec d'un niveau situé sous elle sans
  avoir été remplie d'abord.
- **Une option proposée dont la Target est déjà dépassée par le prix.** Ses propres fins l'annuleraient dès sa pose.
- **Une définition appliquée sur la mauvaise unité.** Exemple : la règle Fib dit « dernier pivot 1H », la scène prend le
  creux Daily. Un calcul juste devient alors un plan faux.
- **Une même grandeur lue sur deux sources** (CVD spot dans le critère, « no spot venue » dans Positioning).

Remède : calculer chaque chiffre de scène depuis les bougies de la scène, avec les fonctions du produit ou un script de
référence. Vérifier l'admissibilité et les fins à l'instant montré.

## Illustration fidèle

- Une condition doit se comprendre sans aller chercher le sens d'un sigle, par exemple une ligne « B ».
- Une Target à 2 R exige une entrée et un stop pour être dessinée à distance exacte. Sans entrée choisie, le schéma
  montre le Setup et sa Confirmation, pas une géométrie calculée.
- Un marqueur de remplissage posé sur la dernière bougie disponible peut antidater l'exécution.
- Vérifier le téléphone et l'ordinateur à taille de lecture : annotations présentes, graphique non aplati.

## Preuves raccordées

- Un moteur calcule une Target et une scène en écrit une autre à la main. Les captures et les tests peuvent tous sembler
  cohérents sans prouver le parcours réel. Suivre l'objet produit à travers chaque frontière revendiquée.
- Une page servie localement peut écrire dans les données de production. « Local » ou « test » ne prouve pas
  l'isolation.

## États et confirmations asynchrones

- Ouvrir puis annuler un réglage n'enregistre rien.
- « Saved » acquitte la version réellement envoyée, pas celle éditée pendant la réponse.
- Une autorisation, un ordre au carnet et une position ne partagent pas un état qui masque leurs différences. Le reliquat
  reste un ordre distinct.
- Une annulation demandée n'est pas une annulation établie.

## Notifications

- Mêmes identifiants, chiffres et droits, de la liste jusqu'à la confirmation.
- Cas à couvrir : créneau vide, attente seule, stratégie exclue, urgence hors créneau.
- Distinguer l'heure de l'événement, la production, l'envoi et la réception.

## Simplification et changement économique

- Retirer une durée et ajouter une fin par événement change quels ordres s'exécutent. C'est une règle produit à
  ratifier.
- Deux pivots consécutifs peuvent être très éloignés. Retirer une distance maximale change la détection : ce n'est pas
  redondant.
- Une EMA calculée sur plus d'historique peut changer les signaux d'une version inchangée. Le poids de l'amorce n'est pas
  l'erreur sur le prix. Documenter l'exception à la compatibilité et mesurer les écarts.
- Le défaut d'une plateforme, la définition d'un auteur et une preuve de rentabilité sont trois affirmations distinctes.

## Interfaces mises à jour sur place

Principes tirés des défauts de la page de l'asset (novembre 2026). Ils valent pour toute page qui se met à jour sans
rechargement :

- **Un refus ne laisse rien d'enregistré à moitié.** Une action refusée rend l'état d'avant, intact, avec sa raison.
- **Les écritures sont sérialisées et font foi.** Une seule en vol ; les gestes faits pendant ce temps sont fusionnés,
  le dernier gagnant, et envoyés ensuite. La réponse de l'écriture est l'état enregistré.
- **Une lecture ne démarre pas pendant une écriture** ; elle est reportée après. Chaque lecture est numérotée et seule la
  plus récente demandée s'affiche.
- **Les actions dépendantes attendent** : un bouton de décision reste indisponible tant qu'un changement est en cours.
- **Un élément persistant suit l'état courant** : un bouton fixe reflète l'action actuelle du panneau, ou disparaît ;
  il revient avec l'action suivante.
- **Le contexte de lecture survit au redessin** : l'unité de temps consultée, un menu ouvert, une saisie en cours.
- **Seul un geste réel de l'utilisateur ferme ou annule** ; un événement produit par le code (un clic simulé par un
  redessin) ne compte pas comme tel.
- **Le retour est immédiat, la vérité vient du serveur** : le choix s'affiche au toucher, puis l'état enregistré le
  confirme ou le corrige ; un échec réseau relit l'état réel.

