---
resultat_executable: Une décision se vérifie hors ligne — ses champs obligatoires sont présents, et sa fenêtre se juge sur un temps fourni.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 128
branches_non_nominales: 3
budget_semantique: 2
---

# Tranche — Vérifier une décision hors ligne

> Premier des deux morceaux issus de la coupe de « Publication fiable ».
> Ce socle **ne publie rien, ne lit aucun journal, n'ouvre aucun socket et
> ne regarde aucune horloge**. Le publieur qui s'en servira est la
> livraison suivante, et il ne commence qu'après le merge de celle-ci.

## Incertitude décisionnelle réduite

**Qu'est-ce qu'une décision doit porter pour qu'on puisse l'utiliser ?**
Deux portées, et elles ne sont pas les mêmes.

Pour être **décidée** — écrite au registre — une décision doit porter son
identifiant d'intention, son nonce et ses deux bornes de fenêtre. Pour être
**publiée**, il lui faut en plus `sha` : l'empreinte que l'écriture de la
décision produit, donc qui n'existe pas avant.

Confondre les deux a déjà coûté un défaut : le contrôle posé sur la
première portée ne couvrait pas la seconde, et la publication mourait un
champ plus loin sur un `KeyError` nu — exactement ce que ce contrôle existe
pour éviter.

## CE QUE « OBLIGATOIRE » VEUT DIRE ICI, ET CE QU'IL NE VEUT PAS DIRE

`DECISION` et `PUBLIABLE` listent des champs **obligatoires** : leur
absence est un refus. **Ce ne sont PAS des listes blanches exclusives**, et
un champ supplémentaire n'est pas refusé.

La distinction a une source. §2quinquies.2 pose une liste blanche exacte —
« tout champ hors liste est un refus » — **pour la fiche d'intention**, et
pour elle seule. Rien dans `MACHINE-V2.md` ne l'étend à la décision. Écrire
« champs fermés » ici serait importer une contrainte normative depuis un
autre objet ; ce module s'en abstient, et le dit.

## Estimation, mesure, et l'écart entre les deux

**Estimé 85. Mesuré 128.** Les deux chiffres restent écrits, et 128 tient
largement sous 300 : ce socle n'a rien à découper.

L'écart vient de deux endroits. Le module extrait fait **67 lignes** et non
45 : les dix-neuf lignes qu'il occupait dans le publieur n'y portaient pas
leur propre en-tête, ni la raison de la distinction « obligatoire » contre
« fermé », ni celle du temps fourni — trois explications qu'un module
autonome doit porter lui-même. Et les mutations sont **neuf**, pas cinq :
en isolant le socle, chaque borne de fenêtre, chaque portée et chaque
refus est devenu exerçable séparément, ce qu'il n'était pas quand tout
vivait dans `publish`.

C'est le gain de la coupe, pas son coût : ces neuf mutations mesurent des
propriétés que l'unité précédente ne pouvait pas atteindre.

## Métrique primaire

**Métrique 7** (§1.0bis — coût réel d'acceptation). Elle la **protège** :
une décision qu'on ne sait pas situer dans le temps, ou dont un champ
requis manque, ne doit pas atteindre une procédure qui engage du capital.

## Chemin nominal

**Deux portées emboîtées.** `PUBLIABLE = DECISION + ("sha",)` — une seule
définition, pas deux listes indépendantes qui divergeraient le jour où
l'une changerait.

**Un seul contrôle**, `manquants(decision, champs)`, qui rend les champs
absents **nommés**. Un appelant qui reçoit « il manque quelque chose »
corrige au hasard ; un appelant qui reçoit le nom corrige ce qu'il faut.

**La fenêtre se juge sur un temps FOURNI.** `dans_la_fenetre(decision,
maintenant)` ne lit aucune horloge : le temps est un argument. Un module
qui lirait l'heure ne serait pas testable sans attendre, et une preuve qui
dépend de l'instant où elle tourne n'en est pas une.

## Chemin d'erreur

1. **Un champ obligatoire absent** — il est rendu, nommé. Plusieurs
   absents sont rendus tous, dans l'ordre de la liste : corriger le premier
   ne doit pas obliger à relancer pour découvrir le second.
2. **Ce qui n'est pas un objet** — tous les champs sont déclarés manquants.
   « Je ne sais pas lire ceci » n'est pas « il n'y manque rien ».
3. **Une fenêtre dont les bornes ne se comparent pas** — la comparaison
   rend `False` plutôt qu'un verdict inventé : hors fenêtre est le sens
   sûr de l'ignorance.

## Interruption

**Aucune.** Ce module n'écrit rien et ne lit rien. Une interruption perd
des valeurs en mémoire, et rien d'autre.

## Reprise

Aucune. Rien à reprendre.

## Surfaces jumelles

- **Les deux portées ne sont définies qu'une fois** : `PUBLIABLE` dérive de
  `DECISION`. Deux tuples écrits côte à côte divergeraient.
- **Le contrôle d'absence n'existe qu'à un seul endroit**, et les deux
  portées l'appellent. Deux boucles recopiées ne resteraient pas d'accord.
- **Le temps n'est lu nulle part** : il entre par un argument, une seule
  fois, et le module n'a aucune autre notion de « maintenant ».

## Doubles nécessaires

**Aucun.** Ce sont des fonctions de valeurs vers des valeurs : ni réseau,
ni disque, ni horloge. Un double y serait une surface de plus sans fait de
plus, et chaque propriété se tue par un cas de valeur.

## Bloqueur MVP contre dette

**Bloqueur, maintenant** : les deux portées et leur emboîtement ; le refus
nommé et exhaustif ; la fenêtre jugée sur un temps fourni.

**Ce qui ne bouge pas** : **L1–L3 inchangés octet pour octet**. Ce module
n'importe rien d'eux.

**Dette nommée, checkpoint de fermeture :**
- *Rien n'utilise encore ce socle.* Vérifier une décision ne l'écrit pas,
  ne la publie pas et ne la rend pas consommable. Fermeture : la livraison
  « Publier fidèlement la décision enregistrée », qui ne commence qu'après
  le merge de celle-ci.

## Tests d'effet attendus

1. **Une décision conforme n'est refusée pour rien** — le contrôle ne vaut
   que s'il laisse passer ce qui est valide.
2. **Chaque champ obligatoire absent est rendu, nommé** — quatre cas
   séparés pour `DECISION`, cinq pour `PUBLIABLE`.
3. **Plusieurs absences sont rendues toutes**, pas seulement la première.
4. **Un champ SUPPLÉMENTAIRE ne provoque aucun refus** — et le test le dit
   comme une décision, pas comme un effet de bord : la liste blanche
   exclusive de §2quinquies.2 vise la fiche, pas la décision.
5. **`PUBLIABLE` contient `DECISION`, et n'y ajoute que `sha`** — vérifié
   par inclusion stricte, pas par recopie.
6. **Ce qui n'est pas un objet rend tous les champs manquants.**
7. **La fenêtre tient aux deux bornes** — avant, après, et sur chaque
   borne exactement : une borne incluse ou exclue par accident change qui
   peut publier.
8. **Aucune horloge n'est lue** — le même appel, avec le même temps
   fourni, rend toujours le même verdict.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- elle exige de lire l'heure, un fichier, un socket, ou d'importer L1–L3 ;
- elle exige d'anticiper le publieur, le journal ou la consommation ;
- elle exige d'interdire les champs supplémentaires sans source normative
  qui le pose pour la décision ;
- les bornes de l'en-tête ou les douze fichiers sont franchis ;
- **toute mutation survivante** : arrêt et rapport.
