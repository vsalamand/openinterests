---
resultat_executable: la révision R7 de Machine V2, qui rend les conditions de PASS de la classe C atteignables par le seul fait de l'exécuteur, est gelée par hash, pré-enregistrée et ancrée dans le manifeste, sans une ligne de code
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 0
---

# Tranche — gel documentaire de Machine V2 R7, primitives déterministes de la classe C

*Livraison documentaire, sept fichiers, zéro ligne de production. Le mandat
étroit de Vincent du 2026-09-10 autorise la seule préparation de la PR de
gel : aucun code, aucun dossier de revue, aucun addendum, aucun testnet,
aucun VPS, aucune clé, aucun dépôt, aucun ordre, et pas de merge.*

## Incertitude décisionnelle réduite

*Une condition de PASS de la classe C peut-elle être écrite de telle sorte
que l'exécuteur la rende vraie par son seul envoi d'ordre, au lieu
d'attendre un mouvement du marché — sans toucher l'approbation humaine de
R6, et sans relâcher un seul arrêt ?* Trois conditions gelées attendaient
un fait extérieur : un ordre `Alo` posté à l'écart du carnet et laissé se
remplir entièrement, un fill partiel naturel, et les fills lus sur ces
deux-là. Un `Alo` à l'écart ne s'exécute pas à l'envoi et ne s'exécutera
ensuite que si le marché vient à lui : le prédicat n'était pas rendable
vrai dans la fenêtre d'un run, et la lecture de fills qui s'y adossait
tombait avec lui. L'impossibilité tient au texte et à la posture de prix,
et **elle a été établie avant toute campagne et avant toute donnée
externe**.

## Métrique primaire

Métrique 6, time-to-first-real-fill de la machine : une porte pré-live
dont une condition ne peut pas devenir vraie n'est jamais franchie, et
l'horloge ne s'arrête pas. R7 protège cette métrique en rendant chaque
condition déclenchable. Métrique 7, coût réel d'acceptation, est protégée
par ricochet : plus aucune campagne n'est dépensée à attendre un fill qui
ne vient pas. Protégés et immobiles : §2 à §6, §2bis, §2ter.1–2ter.4,
§2ter.6, §2ter.7, §5bis, §2quater hors trois renvois nommés, **§2quinquies
en entier**, V5.2, G.2, la Stratégie Positionnement, L1, L2, L3.

## Chemin nominal

Deux commits, un push, une PR, aucun merge sans le verdict de Vincent :

1. le texte R7 dans `docs/MACHINE-V2.md` — titre, bloc de révision, cellule
   de classe C de §2ter.5, cinq paragraphes de clôture, quatre renvois par
   étiquette et le renvoi de §2quinquies.10 —, `docs/machine/PLAN-EXECUTION-EXTERNE.md`
   aligné (§1 et §4.6), et ce brief ;
2. `docs/v5/FREEZE.json` (entrée `machine_v2` R7, R6 basculée en
   `superseded`), la ligne `machine-v2-r7-freeze` écrite par
   `prereg.register` avec `fixed_by` = le premier commit, les ancres de
   `tests/HISTORICAL-MANIFEST.json` régénérées par
   `scripts/ci/historical_manifest.py --write`, et le marqueur `deploy/.qa`.

Le hash publié dans `FREEZE.json` est celui du fichier commité, relu après
écriture, jamais recopié d'un brouillon.

## Chemin d'erreur

Aucune branche non nominale de code : il n'y en a pas. Les refus possibles
sont documentaires et bloquent la livraison entière plutôt qu'une partie :
un remplacement qui ne trouve pas exactement une occurrence arrête le
script d'édition avant écriture ; une étiquette retirée encore présente
dans le fichier gelé arrête la livraison ; un hash de `FREEZE.json` qui ne
se recalcule pas sur le fichier commité arrête la livraison. Chacun se
répare en refaisant l'édition, jamais en ajustant le texte publié.

## Interruption

Une interruption entre les deux commits laisse un texte R7 sans gel : le
titre dit R7, `FREEZE.json` dit encore R6, et le manifeste ne concorde
plus. Cet état est **détectable mécaniquement** — `historical_manifest.py
--check` sort 1 — et il n'est jamais publiable : la PR ne s'ouvre qu'après
le second commit.

## Reprise

La reprise refait le second commit à partir de l'arbre : le hash se
recalcule sur `docs/MACHINE-V2.md` tel qu'il est commité, `prereg.register`
est append-only donc une ligne déjà écrite n'est pas réécrite, et
`--write` régénère les ancres. Aucun état hors de l'arbre n'est à
reconstruire.

## Surfaces jumelles

Trois, toutes connues et toutes traitées :

- **l'ensemble des scénarios à mesurer** est tenu dans §2ter.5 **et** dans
  `PLAN-EXECUTION-EXTERNE.md` §1. R7 aligne le second sur le premier et
  écrit dans les deux que §2ter.5 fait seul autorité ;
- **le hash du texte gelé** est tenu dans `FREEZE.json` **et** dans
  `tests/HISTORICAL-MANIFEST.json`. Les deux sont produits par calcul sur
  le fichier commité, jamais recopiés l'un de l'autre ;
- **les étiquettes de scénario** étaient tenues dans le texte gelé **et**
  dans six documents de contrat de code. R7 les **retire** au lieu de les
  redéfinir, précisément parce qu'un nom réutilisé se relit faux en
  silence dans la surface qu'on ne met pas à jour.

## Doubles nécessaires

Aucun : rien n'est exécuté, rien n'appelle un réseau. Le seul contrôle
mécanique est le recalcul de hash, qui lit le fichier réel et n'a pas de
double.

## Bloqueur MVP contre dette

**Bloqueur, fait ici** : le texte gelé, son hash, son pré-enregistrement,
ses ancres, le plan externe aligné.

**Dette nommée, avec son checkpoint** : les six documents de contrat de
code — `docs/machine/L3-PLAN.md`, `L3-PILOT-CONTRACT.md`, son addendum 1,
`EXECUTION-PROPRIETES.md`, `MUTATION-EXECUTION.json`,
`docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-*` — et le code de sonde
qu'ils contractent portent encore les étiquettes retirées et l'ancien
protocole. Checkpoint de fermeture : **aucune mesure de classe C ne se
publie sous R7 avant leur réalignement**, sous un mandat distinct. La dette
est écrite dans le texte gelé lui-même, pas seulement ici.

## Tests d'effet attendus

Aucun test de production n'est ajouté — il n'y a pas de production. Les
tests qui tomberaient si cette livraison était fausse existent déjà :

- `scripts/ci/historical_manifest.py --check` sort 1 si le hash ancré de
  `docs/MACHINE-V2.md`, de `PREREGISTRATIONS.jsonl` ou de `FREEZE.json`
  cesse de correspondre au fichier — il tombe si on retire le second
  commit ;
- `tests/test_prereg.py` tombe si la ligne `machine-v2-r7-freeze` n'a pas
  les six champs requis ou si l'append-only est rompu ;
- `tests/test_historical_manifest.py` tombe si une ancre disparaît de la
  liste blanche ;
- `scripts/ci/tranche_brief.py` tombe si ce brief manque une section.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si l'une de ces trois choses
apparaît : *(a)* une des deux primitives se révèle elle aussi dépendante
d'un fait extérieur — alors R7 ne résout rien et le problème remonte en
conception ; *(b)* conserver R6 intégralement se révèle impossible sans
toucher §2quinquies — alors le mandat est dépassé et la question revient à
Vincent ; *(c)* une mesure de classe C se révèle avoir été publiée — alors
la révision n'est plus pré-données et l'invariant 10/19 impose d'invalider
l'antérieur au lieu de le conserver. Vérifié à l'écriture : `data/probe/`
n'existe pas, aucun rapport de campagne n'existe, l'ensemble est vide.

## Clôture

La PR est ouverte et **n'est pas mergée**. Le verdict appartient à Vincent.
Aucun dossier de revue n'est versé : la revue adverse de cette révision est
rendue avec la PR, pas committée.
