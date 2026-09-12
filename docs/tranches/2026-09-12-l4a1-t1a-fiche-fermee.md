---
resultat_executable: Une fiche d'intention à champs fermés, dont le prix est rendu représentable une seule fois et dont le hash canonique ignore le champ `hash`.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 282
branches_non_nominales: 4
budget_semantique: 3
---

# Tranche — L4a-1 T1a · La fiche fermée

> **Premier morceau du lot L4a-1** (§2quater.6). Le lot entier a été
> estimé à ≈ 547 lignes de production ; il se découpe **avant** d'être
> écrit. T1a pose la fiche et rien d'autre — **aucune E/S**. Les registres,
> le verrou et la publication sont T1b, non autorisée en l'état et à
> recouper. La machine d'état, l'ancrage L1 et l'unicité restent T2.

## Incertitude décisionnelle réduite

**Une intention peut-elle avoir une forme close et une identité stable ?**
Aujourd'hui il n'existe aucune fiche : §2quinquies.2 la décrit, rien ne
l'implémente. Deux questions se ferment ici, et seulement elles.

**La forme.** Liste blanche exacte — *« tout champ hors liste est un
refus »*. Une fiche qui tolérerait un champ de plus laisserait entrer une
autorité que personne n'a relue, et le schéma cesserait d'être un contrat.
Le champ « perte maximale » **n'existe pas** dans la liste, et son absence
se tient par un test : c'est une décision de §2quinquies.2, pas un oubli.

**L'identité.** Le hash est canonique et calculé **hors du champ `hash`**.
Sans cela, une fiche ne peut pas porter son propre hash, et l'approbation
ne peut se lier à rien.

## Estimation, mesure, et l'écart entre les deux

**Estimé 250. Mesuré 253.** Les deux chiffres restent écrits. L'écart de
trois lignes vient d'une réparation du harnais acceptée dans cette tranche
par Vincent : `tests/test_wiring_sdk_contract.py` entre dans les fichiers
portés par la campagne de mutations.

**Pourquoi elle était nécessaire** : deux gardes de
`tests/test_wiring_frontier.py` LISENT ce fichier — ils exigent que ses
imports du SDK restent dans les tests et qu'aucun `importorskip` n'y
apparaisse. Sans lui dans l'arbre isolé, ces deux gardes tombent et **la
campagne refuse de mesurer sur un rouge** : aucune campagne ne pouvait
démarrer depuis `0d0c5ee`. Le fichier est porté pour être **lu**, pas
exécuté : ses propres tests restent désélectionnés par le
`-m "not sdk_contract"` déjà en place, l'arbre n'ayant pas le SDK.

**Puis mesuré 282.** Second écart, +29 lignes, et une seule cause : le
**contrat d'identification des fichiers mutés**, corrigé sur autorisation
de Vincent.

L'artefact nommait les fichiers mutés par leur `basename`. `l4/intention.py`
s'y résolvait en `machine/intention.py`, qui n'existe pas : les deux
contrôles de fraîcheur tombaient, et le format ne supportait aucun
sous-paquet. Le nom est désormais le chemin **relatif à `machine/`** —
`execution.py` inchangé, `l4/intention.py` entier — appliqué à
`measured_on`, à `results[*].file` et aux deux lecteurs. Trois contrôles
ciblés le tiennent, dont l'absence de collision entre basenames
identiques : sous l'ancien nommage, `l4/intention.py` et
`l5/intention.py` auraient partagé une clé, donc une empreinte, et l'un
des deux aurait été muet dans un « 0 survivante ».

Résultat exécutable identique, aucun comportement ajouté à la fiche,
fichiers dans la liste autorisée (8 sur 12), plafond de 300 tenu.

## Métrique primaire

**Métrique 7** (§1.0bis — coût réel d'acceptation). Elle la **protège** :
un prix recalculé après approbation, ou un champ accepté hors schéma,
enverrait un ordre réel sur une intention que Vincent n'a pas approuvée.
Aucune métrique économique n'est améliorée ici.

## Chemin nominal

**Une liste blanche, écrite une fois.** Les champs de §2quinquies.2 pour
le canary, nommés un à un. `validate` rend les refus ; une liste vide vaut
conforme. Un champ manquant et un champ de trop sont **deux refus
distincts** : l'opérateur ne corrige pas la même chose.

**Le prix, rendu représentable une seule fois, à la proposition.** Le prix
de marque lu et daté × `(1 + 0,5 %)` à l'achat, × `(1 − 0,5 %)` à la
vente, puis rendu représentable par la règle officielle de précision : au
plus **cinq chiffres significatifs**, au plus **`6 − szDecimals`
décimales**, un **entier toujours admis**.

**L'arrondi a un sens, et ce sens est la sûreté** : vers le **bas** à
l'achat, vers le **haut** à la vente — de sorte que le prix envoyé reste
**dans** la borne que l'écart de 0,5 % a posée. Arrondir dans l'autre sens
la franchirait d'un pas de cotation, au moment précis où la fiche promet
une borne.

Ce prix représentable est celui de la fiche, du hash et de l'ordre. Il ne
se recalcule **jamais** après — ni à la relecture, ni à l'approbation, ni
à l'envoi.

**Le hash** est un sha256 sur la fiche **privée de son champ `hash`**,
sérialisée canoniquement (clés triées, séparateurs fixes, sans échappement
ASCII) — la convention déjà employée par `plan_sha256`. `sealed` rend la
fiche scellée ; deux fiches identiques hors `hash` rendent le même hash.

## Chemin d'erreur

1. **Champ hors liste blanche** — refus nommant le champ. Aucune fiche
   n'est produite, aucune n'est « corrigée ».
2. **Champ de la liste absent** — refus distinct du précédent.
3. **Prix de marque inexploitable** — non numérique, nul, négatif, `NaN` :
   `representable_price` rend `None`, et `sealed` refuse. Rien ne part sur
   une valeur qu'on ne sait pas lire.
4. **`szDecimals` inexploitable** — même refus, branche distincte : la
   précision admise en dépend, et la deviner produirait un prix que
   l'exchange refuserait.

## Interruption

**Aucune.** T1a n'écrit rien, ne lit aucun fichier, n'ouvre aucun socket.
Une interruption perd un objet en mémoire et rien d'autre. C'est la raison
pour laquelle ce morceau est séparable : il n'a pas de durabilité à
garantir.

## Reprise

Aucune. `recovery.py` et `replay.py` ne sont pas touchés, ni lus.

## Surfaces jumelles

- **Le prix représentable n'est calculé qu'à un seul endroit**, et une
  seule fois dans la vie d'une fiche. Un second calcul — à l'approbation
  ou à l'envoi — ferait deux prix pour une décision.
- **La liste des champs n'existe qu'à un seul endroit**, et la validation
  la lit ; elle ne la recopie pas.
- **Le hash n'est calculé qu'à un seul endroit**, et il exclut `hash` là
  et nulle part ailleurs.

## Doubles nécessaires

**Aucun.** T1a est une fonction de valeurs vers des valeurs : il n'a ni
frontière réseau, ni frontière disque, ni horloge. Un double y serait une
surface de plus sans fait de plus.

C'est aussi ce qui rend ses mutations discriminantes sans harnais : chaque
propriété se tue par un cas de valeur.

## Bloqueur MVP contre dette

**Bloqueur, maintenant** : la liste blanche fermée et ses deux refus ; le
prix représentable, son sens d'arrondi et son unicité ; le hash canonique
hors `hash`.

**Ce qui ne bouge pas, et doit être vérifié à la revue** : **L1, L2 et L3
inchangés OCTET POUR OCTET**. T1a n'importe aucun d'eux ; il vit dans un
sous-paquet `l4/` qui n'existait pas.

**Dette nommée, checkpoint de fermeture :**
- *T1a ne prouve ni décision publiée, ni consommation sûre.* Une fiche
  valide et scellée ne dit **rien** de sa durabilité ni de son
  approbation. Fermeture : T1b pour la publication, T2 pour la
  consommation. D'ici là, rien ne consomme une fiche parce que rien ne
  sait la consommer.

## Tests d'effet attendus

1. **Un champ hors liste est refusé, en le nommant** — et « perte
   maximale » nommément, parce que §2quinquies.2 l'exclut expressément.
   Tombe si la liste devient permissive.
2. **Un champ manquant est un refus DISTINCT** — les deux refus ne se
   confondent pas dans un message unique.
3. **Le hash ignore `hash`** — deux fiches identiques hors `hash`, l'une
   scellée l'autre non, rendent le même hash ; un champ modifié en rend un
   autre.
4. **L'arrondi va vers le bas à l'achat** — sur une valeur qui distingue
   les deux sens. Tombe si l'on arrondit au plus proche : le prix
   franchirait la borne de 0,5 %.
5. **L'arrondi va vers le haut à la vente** — branche distincte du 4.
6. **Cinq chiffres significatifs et `6 − szDecimals` décimales** — les
   deux contraintes, sur des cas où elles ne mordent pas ensemble ; un
   entier passe toujours.
7. **Un prix de marque inexploitable rend `None`** — `NaN`, zéro, négatif,
   chaîne : aucune fiche n'en sort.
8. **Le prix ne se recalcule pas** — sceller deux fois la même fiche rend
   le même prix et le même hash.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- elle exige de modifier un octet de L1, L2 ou L3 ;
- elle exige une lecture de fichier, un appel réseau ou une horloge —
  T1a est sans E/S, ou il n'est pas ;
- elle exige d'anticiper la machine d'état, l'ancrage L1 ou la
  consommation : ce sont T2, et les mélanger ferait une unité qu'on ne
  sait pas juger ;
- les bornes de l'en-tête ou les douze fichiers sont franchis ;
- **toute mutation survivante** : arrêt, et pas de cadrage de T1b.
