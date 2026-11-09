---
resultat_executable: La spécification gelée dit sans contradiction que le récepteur Telegram réutilise les seules primitives communes d'écriture durable, sans copie, et n'importe aucun module d'ordre, de transport, de runner, de SDK, de sûreté ou de câblage.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 5
---

# Tranche — Le récepteur Telegram réutilise les seules primitives d'écriture durable

*Précision normative étroite de la spécification Machine V2, révision R8 —
décision de Vincent, 2026-09-15 : la formaliser avant « Recevoir l'approbation
authentifiée de Vincent dans Telegram, sans envoyer d'ordre ». Aucun autre
point rouvert, aucune revue Fable, aucun code. Procédure : celle des deux
révisions précédentes — « l'approbation humaine des intentions augmentant le
risque » (R6) et « chaque condition de réussite de la sonde testnet atteignable
par l'exécuteur seul » (R7) : un commit de texte, puis un commit de gel.*

## Incertitude décisionnelle réduite

**Que peut importer le récepteur Telegram ?** La spécification gelée disait à
la fois « Il n'importe ni L1, ni L2, ni le runner, ni le SDK, ni `wiring` » —
L1 étant la couche d'identité d'exécution, L2 la mise à plat et le
coupe-circuit — (§2quinquies.8, frontière de confiance : le récepteur Telegram,
reprise dans la ligne du lot récepteur Telegram de §2quater.6) et « Toute
écriture passe par `write_durably` de L1 » (§2quinquies.5, registres et
durabilité). Les registres livrés importent leurs primitives de durabilité du
module d'exécution. Sans précision, le test de clôture d'import du récepteur ne
pouvait s'écrire dans aucun sens sans violer l'une des deux phrases.

## Métrique primaire

Métrique 7 de §2quinquies — un clic ne peut devenir qu'une décision durable, et
rien d'autre : la frontière d'import du récepteur en est la garantie
structurelle.

## Chemin nominal

1. **Commit de texte** : titre « GELÉE (R8) », bloc daté dans le préambule, une
   phrase de précision au point 2 de §2quinquies.8, un renvoi dans la ligne du
   lot récepteur Telegram de §2quater.6.
2. **Commit de gel** : `docs/v5/FREEZE.json` (la nouvelle révision remplace la
   précédente, qui passe en `superseded` ; la carte générale des empreintes
   pointe la nouvelle), une ligne `machine-v2-r8-freeze` écrite par
   `prereg.register` (`fixed_by` = commit de texte, `kind` =
   `protocol_freeze`), les trois empreintes de `tests/HISTORICAL-MANIFEST.json`
   qui portent ces fichiers, le marqueur.

## Chemin d'erreur

Aucune branche mécanique : une livraison documentaire. Un désaccord de lecture
se rapporte à Vincent ; il ne se corrige pas en rouvrant un autre point.

## Interruption

Un commit de texte sans commit de gel laisse la spécification non gelée : la PR
ne part qu'avec les deux.

## Reprise

Relancer la procédure sur le même texte rend la même empreinte ; une ligne de
préenregistrement ne se réécrit jamais — un nom déjà inscrit est refusé par
`prereg.register`.

## Surfaces jumelles

- **La précision vit une fois**, au point 2 de §2quinquies.8 ; la ligne du lot
  récepteur Telegram y renvoie.
- **L'empreinte** est tenue par `FREEZE.json` (section `machine_v2` et carte
  générale), la ligne de préenregistrement et le manifeste historique : les
  trois portent la même valeur.
- **Nommée, corrigée ici** : la carte générale de `FREEZE.json` pointait encore
  l'empreinte de la révision « approbation humaine des intentions » (R6) ; la
  révision suivante ne l'avait pas mise à jour. Elle pointe la nouvelle.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : la précision, gelée, avant la première ligne du récepteur.

**Dette nommée, reprise de la révision précédente** : réalignement des
documents de contrat de code de la sonde testnet et de la porte, et du code de
sonde, avant toute mesure de la sonde testnet ou campagne.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| l'empreinte gelée est celle du texte | `historical_manifest.py --check` et les tests du gel sur l'empreinte de `docs/MACHINE-V2.md` |
| la ligne de préenregistrement est bien formée | `tests/test_prereg.py` sur le registre réel |
| la frontière d'import du récepteur | le test de clôture d'import de la livraison du récepteur, écrit sur cette précision |

## Règle d'arrêt

L'unité s'abandonne si elle exige de modifier une autre règle, un seuil, un
budget, un verdict ou une machine d'état, de toucher du code, ou d'invalider un
résultat existant.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 0 | 300 sur 300 | aucun code |
| `branches_non_nominales` | 0 | 8 sur 8 | — |
| `budget_semantique` | 3 estimés, **5 mesurés et déclarés** | 1 sur 6 | recalibré dans le plafond : le découpeur du gate mesure 5 morceaux sur le contenu scellé — les lignes JSON longues du gel et du préenregistrement pèsent plus que l'estimation |
| fichiers | 6 | 6 sur 12 | spécification, brief, `FREEZE.json`, registre de préenregistrement, manifeste historique, marqueur |

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
