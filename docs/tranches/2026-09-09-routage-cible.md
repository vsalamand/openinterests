---
resultat_executable: le chemin court s'applique dès que le diff ne touche rien de ce que la validation historique observe
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 60
branches_non_nominales: 5
budget_semantique: 3
---

# Tranche — le périmètre se décide sur ce qui est observé, pas sur une liste

## Incertitude décisionnelle réduite

*Combien de livraisons paient la validation historique sans la concerner ?*
Aujourd'hui le chemin court exige que **tous** les chemins du diff figurent
dans une liste blanche de **quatre entrées** écrite à la main. Tout le
reste — une doc, un script, un test sans rapport, un fichier de CI — paie
les onze minutes de validation historique. Les cinq dernières livraisons
de ce chantier ont toutes payé le chemin complet ; **aucune** ne touchait
la validation historique.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Ce qui est protégé, et qui ne bouge
pas : **toute ambiguïté paie la suite complète**. Aucune preuve n'est
retirée, sautée ni rendue conditionnelle — les tests de lecture de marché
V1 restent dans la suite normale.

## Chemin nominal

Le mode `normal` s'applique **si et seulement si** aucun chemin du diff ne
touche ce que la validation historique observe, aucun statut n'est autre
que modification ou ajout, le manifeste lui-même n'est pas touché, et le
manifeste est présent, lisible et conforme.

**L'INVERSION TIENT EN UN RETRAIT, ET C'EST LA MESURE QUI L'A IMPOSÉ.**
J'avais d'abord écrit deux gardes de plus : un refus des chemins observés,
un refus des ajouts en répertoire énuméré. Mesurés par mutation, **les
retirer ne faisait tomber aucune scène** — la vérification d'empreintes du
manifeste, qui existait déjà, les couvrait toutes les deux : modifier un
fichier de la clôture fait diverger son empreinte, ajouter un fichier dans
un répertoire énuméré fait diverger sa composition, et dans les deux cas la
carte ne décrit plus l'arbre.

Ils sont donc partis. Garder du code qui **ressemble** à un garde sans en
être un est la classe de défaut que ce dépôt paie en boucle. Ce qui reste
décide vraiment, et chaque ligne fait tomber un test quand on la retire :
le refus des statuts non économisables, et le refus de toute livraison qui
touche la carte elle-même.

`pyproject.toml` devient une **ancre** : pytest le lit avant que le hook
d'observation démarre, il ne peut donc jamais entrer dans la carte par
observation, et sans épinglage un changement de la configuration même de la
suite rendrait `normal`.

## Chemin d'erreur

Cinq actions correctives distinctes, toutes vers `scope=full` :

1. **régénérer le manifeste** — empreinte divergente, carte périmée ou
   incomplète ;
2. **rien à faire** — un fichier observé a bougé : la validation
   historique est due, et c'est le cas nominal du chemin complet ;
3. **rien à faire** — le manifeste est touché : régénéré dans la même
   livraison, il redeviendrait cohérent avec un arbre qui a changé, et les
   empreintes ne verraient rien ;
4. **rien à faire** — une suppression, un renommage, un changement de
   type : aucun statut de ce genre n'est décidable sans supposer ;
5. **réparer l'environnement** — dépôt illisible, base de comparaison
   absente, manifeste absent.

Aucun de ces cas ne rend `normal`. **Toute ambiguïté paie.**

## Interruption

Le décideur ne fait que lire : git, le manifeste, le disque. Il n'écrit
rien, ne verrouille rien, n'ouvre aucune ressource durable. Interrompu, il
ne laisse aucun état partiel, et le job échoue faute de décision publiée —
l'absence de périmètre n'est jamais un périmètre court.

## Reprise

Relancer rend la même décision sur le même arbre : le décideur est une
fonction pure de l'arbre git et du manifeste, sans mémoire entre deux
exécutions.

## Surfaces jumelles

- **la liste blanche et l'ensemble observé** — la première cesse d'être
  l'autorité de la décision. Elle reste dans le manifeste, et le test qui
  prouve sa disjonction avec l'ensemble observé la garde ; c'est désormais
  un cas particulier de la règle générale, plus la règle elle-même ;
- **les ancres déclarées dans `tests/conftest.py` et la section `anchors`
  du manifeste** — le générateur fait autorité, un test exige l'accord ;
- **le périmètre décidé et les suites lancées** — un seul endroit décide.

## Doubles nécessaires

Aucune doublure : les tests montent de **vrais dépôts git** en `tmp_path`,
avec un vrai manifeste, et lancent le **vrai script**. Ce qui est vérifié
est la sortie observable — `scope=normal` ou `scope=full` — jamais une
valeur interne.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : l'inversion, `pyproject.toml` en ancre, et la
réécriture des scènes de `test_scope` sur la nouvelle règle.

**Dette déclarée** : la `whitelist` du manifeste n'est plus l'autorité de
la décision. La retirer demanderait de retirer les scènes qui la gardent ;
elle reste, disjointe et vérifiée, jusqu'à ce que le routage ait fait ses
preuves. À rouvrir après trois livraisons routées.

## Ce que ce routage accélère, honnêtement

Les PR **documentaires**, les PR **de CI**, et les modifications qui
n'ajoutent aucun fichier sous un répertoire énuméré. **Il n'accélère pas
l'unité C** : `src/openinterests/research/machine/` est un répertoire
énuméré, donc tout ajout y tombe sur le chemin complet, et ses fichiers
sont dans la clôture observée.

## Tests d'effet attendus

**Le gain, qui n'était mesuré nulle part** — cinq scènes neuves :
un document hors de tout ensemble observé · un script de CI que la
validation historique ne lit jamais · un test qu'elle ne charge jamais ·
un ajout hors répertoire énuméré · un chemin absent de la liste blanche
qui rend pourtant `normal`, parce que la liste ne décide plus.

**Le refus, conservé** — les dix-sept visages d'« toute ambiguïté paie »
restent, trois d'entre eux repointés : ils désignaient des fichiers qui
existent depuis et que la validation historique ne touche jamais ; ils
mesurent désormais l'**ajout** dans un répertoire énuméré, qui est la
grandeur juste. Une scène qui mesurait une liste ne mesure pas moins
qu'avant — elle mesure la bonne chose.

**Le cas que les empreintes ne peuvent pas attraper** — deux scènes
neuves. Le manifeste **régénéré** dans la même livraison qu'un fichier
observé : les empreintes passent, et sans le garde de la carte ce cas
rendrait `normal` précisément quand la validation est due. Et un diff qui
ne porte **que la carte**, qui isole ce garde et rien d'autre.

**La façon silencieuse de casser ce garde, nommée et mesurée** (constat du
gate, premier passage) : `MANIFEST` est une constante **relative**, comme
les chemins que `git diff --name-status` produit. Une constante absolue ne
matcherait jamais et le garde ne se déclencherait plus, sans bruit. La
définition porte désormais cette raison dans le diff — elle était une ligne
inchangée, donc invisible au relecteur — et la mutation « chemin absolu »
fait tomber **sept scènes**.

Chaque garde survivant a été vérifié **en le cassant** : permettre une
suppression fait tomber une scène, permettre une livraison qui touche la
carte en fait tomber une autre.

## Règle d'arrêt

Si la clôture historique ne peut pas être calculée de façon fail-closed —
c'est-à-dire si un cas ne peut pas être tranché sans supposer —, la tranche
s'arrête et la question remonte. Aucun cas douteux ne rend `normal`.

## Clôture

*Six lignes, remplies au merge. Les deux dernières demandent un jugement
humain : Vincent les renseigne.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)
