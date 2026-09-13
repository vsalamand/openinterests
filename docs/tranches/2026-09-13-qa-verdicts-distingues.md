---
resultat_executable: le gate QA ne soumet plus le marqueur de soumission au modèle et sort 0 seulement quand chaque morceau a rendu un PASS valide, 1 sur un BLOCK valide, 2 sur un jugement incomplet
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 230
branches_non_nominales: 6
budget_semantique: 5
---

*Recalibrage avant le premier push, périmètre et résultat inchangés, cinq
fichiers. Lignes de production : estimées **140**, mesurées **228**
(`analysis/qa.py` +205 −91, `deploy/run-qa.sh` +23 −9). L'écart vient
surtout du récapitulatif existant, déplacé dans `_conclure` et compté comme
ajouté, et de la lecture `verdict_of` réécrite en `classer` ; aucun
comportement hors mandat. Morceaux QA : estimés **4**, mesurés **5** par
`split_diff` sur le diff soumis, marqueur retiré. Aucun test retiré.*

# Tranche — le gate QA distingue ce qu'il a jugé de ce qu'il n'a pas jugé

Mandat Vincent du 2026-09-13, après revue Fable : correction QA réduite,
en parallèle de la publication produit. Propriété : `analysis/qa.py`,
`tests/test_qa_gate.py`, `deploy/run-qa.sh`.

## Incertitude décisionnelle réduite

*Un BLOCK du gate est-il un défaut du code ?* Deux fois (#460, #461), le
relecteur a lu le morceau `deploy/.qa`, écrit qu'il attendait les autres
morceaux, et n'a rendu **aucune ligne `VERDICT:`** — journaux des runs
`34707578480` et `34743412195`, tentative 1. Le gate a compté ce silence
comme un BLOCK sur le code, et sorti `1`. Un opérateur ne peut pas savoir,
depuis le code de sortie, s'il doit corriger du code ou rejouer un gate qui
n'a pas jugé.

## Métrique primaire

Métrique 2, *time-to-first-real-risk* : un faux BLOCK coûte un cycle de
livraison. Ce qui est protégé et **ne bouge pas** : aucun PASS sans verdict
valide pour chaque morceau ; plafond de 12 fichiers et de 18 000 caractères ;
modèle unique ; prompts ; parallélisme ; non-vert de toute sortie autre que 0.

## Chemin nominal

- La section dont l'en-tête nomme exactement `deploy/.qa` des deux côtés est
  retirée du corps, par le mécanisme d'en-tête exact de l'artefact généré.
  Son chemin reste dans le `--stat`, le retrait est dit au relecteur, et elle
  compte dans le plafond. Aucun autre chemin n'est exempté.
- Chaque morceau est classé, et le journal le dit sur une ligne
  `→ morceau i/n : <classe>` : **PASS valide**, **BLOCK valide**,
  **abstention** (réponse sans ligne `VERDICT`), **verdict mal formé** (ligne
  `VERDICT` qui n'est ni exactement PASS ni exactement BLOCK), **panne API**
  (exception, réponse vide).
- Récapitulatif final : `QA: PASS`, `QA: BLOCK`, `QA: INCOMPLET` ou
  `QA: BLOCK + INCOMPLET`, avec le compte de chaque classe. Sortie 0, 1, 1, 2.

## Chemin d'erreur

Six branches, chacune avec son action :

1. **BLOCK valide** → sortie 1, « pourquoi ça bloque » : corriger le code ;
2. **abstention ou verdict mal formé** → sortie 2, la réponse citée : rejouer
   le même SHA une fois (règle en vigueur), jamais corriger du code ;
3. **panne API** → sortie 2, la cause nommée : relève de l'appel, pas du code ;
4. **BLOCK et incomplet ensemble** → sortie 1, les deux récapitulatifs ;
5. **rien de jugé avant tout appel** — git en panne, diff réduit à des
   contenus retirés, défaut du découpeur, plantage du gate, ABORT de
   `run-qa.sh` avant le gate → sortie 2 ;
6. **refus de forme du gate** — plafond de fichiers, ligne irrecoupable →
   sortie 1, inchangé : c'est un jugement de la livraison.

`run-qa.sh` propage le code tel quel et nomme son sens ; un code inconnu est
dit « sortie inattendue » et reste non vert.

## Interruption

Le gate n'écrit rien : un passage interrompu n'a pas de récapitulatif, et le
job n'a pas de sortie 0. Un plantage Python est intercepté par `main` et rend
2 au lieu du 1 d'une trace, qui se lirait comme un BLOCK.

## Reprise

Rejouer le même SHA refait les appels et la classification ; rien n'est
mémorisé. **Aucune redemande automatique** : elle ne sera envisagée qu'après
une abstention effectivement observée sur un morceau de code.

## Surfaces jumelles

- **le verdict lu et la classe** : `verdict_of` ne rend PASS que si `classer`
  rend PASS valide — une seule lecture ;
- **les deux contenus retirés** : un seul tuple, un seul mécanisme d'en-tête ;
- **le code de sortie de `qa.py` et le sens affiché par `run-qa.sh`** : une
  scène exécute le script avec chaque code.

## Doubles nécessaires

Le modèle est la doublure stricte existante `_Modele`. `run-qa.sh` s'exécute
sur un dépôt git réel en `tmp_path`, un interpréteur de doublure qui sort avec
le code choisi, et une doublure de `flock` — absente de ce Mac — pour que la
scène tourne ici comme en CI. Aucun appel au vrai modèle, aucun run provoqué.

## Bloqueur MVP contre dette

**Livré ici** : le retrait du marqueur, les cinq classes, les trois codes,
la propagation. **Hors périmètre, porté par la session propriétaire du
harnais** : son délai (groupe de processus, borne dérivée, timeout = non
mesuré, préservation de l'artefact, durée murale). **Dette nommée** : la
redemande automatique, à reconsidérer sur une abstention observée sur un
morceau de code.

## Tests d'effet attendus

- retrait : témoin du marqueur absent de chaque brief, chemin dans la forme,
  retrait dit ; corps soumis = diff moins exactement le marqueur (et
  l'artefact) ; 12 fichiers + marqueur refusés, 11 + marqueur relus ; cinq
  voisins (`deploy/.qa.bak`, `x/deploy/.qa`, `deploy/.qa2`, `deploy/.probe`,
  `deploy/qa`) soumis en entier ; marqueur seul → 2 sans appel ;
- classes : les deux abstentions réelles, recopiées des journaux ;
  décorations valides ; conditionnels et doubles verdicts mal formés ;
  exception, vide, réponse vide des modèles → panne API ;
- sorties : les 125 combinaisons de cinq issues sur trois morceaux — 0 si et
  seulement si les trois sont PASS valides, 1 dès un BLOCK valide, sinon 2 —
  avec la classe de chaque morceau au journal ;
- `run-qa.sh` : codes 0, 1, 2, 3 propagés et nommés ; un ABORT avant le gate
  rend 2 ;
- successeurs : les tests qui attendaient 1 sur une panne ou une réponse vide
  attendent 2, et nomment toujours la cause.

## Règle d'arrêt

Si distinguer les classes exigeait de modifier le prompt, le modèle, les
plafonds ou de rendre vert un cas non jugé, la tranche s'arrête. Deux rounds
au plus ; un second blocage de la même famille est un arrêt franc.
