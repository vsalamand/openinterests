---
resultat_executable: la révision R6 de Machine V2, approbation humaine des intentions augmentant le risque, est gelée par hash, pré-enregistrée et ancrée dans le manifeste, sans une ligne de code
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 0
---

# Tranche — gel documentaire de Machine V2 R6, approbation humaine des intentions

*Livraison documentaire, onze fichiers, zéro ligne de production. Le
mandat de Vincent du 2026-09-10 autorise uniquement la préparation de la
PR de gel : aucun code L4, aucune transmission à Opus, aucun testnet,
aucun VPS, aucune clé, aucun dépôt, aucun ordre.*

## Incertitude décisionnelle réduite

*La doctrine « aucune augmentation du risque sans approbation humaine
binaire, consommable une fois, liée à une fiche hashée » peut-elle être
écrite dans la spec gelée sans toucher §2ter, L1, L2 ni L3, et sans
énoncer une garantie que le code et la documentation officielle ne
tiennent pas ?* Sept passes de revue indépendante ont chacune trouvé une
garantie sur-affirmée — réconciliation par L2 d'un `target` orphelin,
atomicité marqueur plus ligne, « rien n'a eu lieu » après dépôt, prix
envoyé formé hors du journal, publication visible avant durabilité,
notionnel d'une vente partiellement remplie — et chacune a été fermée sur
le mécanisme, pas sur la formulation. Le verdict final indépendant est GO
pour ratification ; Vincent a tranché A1 à A6 et ratifié N1 à N9.

## Métrique primaire

Métrique 7, coût réel d'acceptation et bilan réel de la machine : elle
reçoit les coûts de transfert et le capital conservé compté une fois.
Métrique 6, time-to-first-real-fill, est surveillée : le gel ajoute un lot
L4a avant le runner canary, déclaré comme délai. Protégés et immobiles :
§2 à §6, §2bis, §2ter.1–2ter.6, §5bis, V5.2, G.2, la Stratégie
Positionnement, L1, L2, L3, le plafond `B_acc ≤ 50 $` avec sa sémantique
R5 de capital financé.

## Chemin nominal

Deux commits, un push, une PR, aucun merge sans le verdict de Vincent :

1. le texte R6 dans `docs/MACHINE-V2.md`, construit depuis le R5 de
   `origin/main` par dix-huit remplacements à occurrence unique puis
   finalisé par les décisions de Vincent ; ce brief ; `PILOTAGE.md`
   rafraîchi ; le dossier de revue `DOSSIER-004`, quatre fichiers ;
2. `docs/v5/FREEZE.json` (entrée `machine_v2` R6, R5 basculée en
   `superseded`), la ligne `machine-v2-r6-freeze` écrite par
   `prereg.register` avec `fixed_by` = le premier commit, les ancres de
   `tests/HISTORICAL-MANIFEST.json` régénérées par
   `scripts/ci/historical_manifest.py --write`, et le marqueur
   `deploy/.qa`.

Le hash publié dans `FREEZE.json` est celui du fichier commité, relu
après écriture, jamais recopié d'un brouillon.

## Chemin d'erreur

Aucune branche non nominale de code : il n'y en a pas. Les refus
possibles sont ceux des contrôles existants, et chacun bloque la
livraison au lieu de la laisser passer : `tranche_brief.py` sur ce brief ;
`test_prereg` sur une ligne de registre altérée ou écrite à la main ;
`test_historical_manifest` sur une ancre qui ne correspond pas à l'octet ;
le contrôle qualité sur la tête de la PR. Un hash de `FREEZE.json` qui ne
correspondrait pas au fichier serait une contradiction à corriger par un
commit porteur, jamais par un `--amend`.

## Interruption

Une livraison interrompue entre les deux commits laisse un texte R6
présent sans gel : R5 reste en vigueur, parce que `FREEZE.json` et le
registre le disent encore. Aucun état intermédiaire ne fait foi : seul
`FREEZE.json` sur `main` désigne la révision active.

## Reprise

Reprendre, c'est recommencer le second commit depuis le premier : la
ligne de registre est append-only et refuse un nom déjà inscrit, donc une
reprise après une ligne écrite passe par un nom nouveau, jamais par une
réécriture. Le manifeste se régénère intégralement.

## Surfaces jumelles

- le hash de `docs/MACHINE-V2.md` vit dans `FREEZE.json`, dans la ligne de
  registre et dans les ancres du manifeste : les trois sont lus du fichier
  commité par les mêmes octets, et `test_historical_manifest` tient la
  troisième ;
- le sens du plafond `B_acc ≤ 50 $` est dit dans l'en-tête R6, dans
  §2quinquies.8 et dans la ligne de registre : partout « capital financé,
  jamais garantie de perte totale, aucune augmentation future » ;
- les décisions A1 à A6 et N1 à N9 figurent dans l'en-tête R6, dans les
  sections qui les instancient, dans `PILOTAGE.md` et dans
  `INSTRUCTION.md` du dossier : même sens, mêmes dates.

## Doubles nécessaires

Aucune doublure : livraison documentaire. Le seul programme exécuté est
la régénération du manifeste, qui rejoue la validation historique sur
l'archive committée, sans réseau.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : le gel R6, sans lequel aucun mandat L4a ne peut
être ouvert sous une spec en vigueur.

**Dette nommée, pas résolue** : les preuves de code de L4a-1 à L4b,
dues après le gel sous un mandat distinct ; les deux mesures de classe C
ajoutées à la répétition générale L4 ; l'alignement du libellé de
l'invariant I3 du contrat du pilote de sonde, qui parle encore de
« `target` orphelin réconcilié par L2 » alors que L2 le laisse INDÉTERMINÉ.

**Hors périmètre** : tout ce que le mandat interdit — code, Opus, testnet,
VPS, clés, dépôt, ordres.

## Tests d'effet attendus

Aucun test nouveau. Les tests existants qui jugent cette livraison, tous
verts avant le push : `tests/test_prereg.py` sur le registre réel ;
`tests/test_historical_manifest.py` sur les ancres ;
`scripts/ci/historical_manifest.py --check` ; `scripts/ci/tranche_brief.py`
sur ce brief ; puis la suite complète et le contrôle qualité en CI sur la
tête de la PR, dont les verdicts sont rapportés à Vincent avant merge.

## Règle d'arrêt

Si un contrôle refuse, la livraison s'arrête et le refus est rapporté
tel quel. Si le hash relu du fichier commité diffère du hash annoncé, le
gel n'est pas déclaré. Aucun merge sans le rapport à Vincent de la tête
exacte, du hash, des artefacts de gel et des verdicts CI et QA sur cette
même tête.

## Clôture

*Six lignes, remplies au merge. Les deux dernières demandent un jugement
humain : Vincent les renseigne.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)
