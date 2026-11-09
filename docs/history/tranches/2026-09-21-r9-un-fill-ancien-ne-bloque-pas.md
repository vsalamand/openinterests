---
resultat_executable: La spécification gelée dit sans contradiction qu'un fill d'`oid` inconnu du journal ne rend le coin indéterminé que s'il est daté dans la fenêtre active `[T0 − Δ, T1 + Δ]`, qu'un fill antérieur est publié historique sans bloquer, et que les ordres ouverts, les positions et la dérive restent stricts.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 6
base_integree: c4aaa9964d0be5513669d2d0f9f08608477341e2
fichiers_declares: 6
---

# Tranche — Révision R9 : un fill ancien ne bloque pas le coin

*Révision normative étroite de la spécification Machine V2, décidée par
Vincent le 2026-09-21 après la revue adverse du même jour sur `c4aaa99`.
Aucun code. Procédure : celle des révisions R6, R7 et R8 — un commit de
texte, puis un commit de gel qui le nomme. Première de trois livraisons :
les deux suivantes (« Le noyau date les fills », puis « Le lecteur final et
le canary suivent la même fenêtre ») portent le code, et ne partent
qu'après l'inscription de cette révision.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — un texte gelé qui garderait deux règles contradictoires
rendrait toute campagne sur un compte ayant un historique impossible, ou
ferait lire un fill récent comme ancien.

## Incertitude décisionnelle réduite

**Un fill d'`oid` inconnu et ancien bloque-t-il le coin ?** §2ter.3.3 disait
oui, sans condition de date ; le contrat de preuve de la sonde (§5.6) disait
non hors de la fenêtre `[T0 − Δ, T1 + Δ]`. La première campagne testnet
(`testnet-l3-20260921`) s'est arrêtée sur cette contradiction : cinq fills
ETH du 2026-09-12 ont rendu ETH indéterminé à la première réconciliation.
Après cette révision, seul un fill inconnu daté dans la fenêtre bloque ; les
ordres ouverts, les positions et la dérive restent stricts.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : la machine peut
mesurer sur un compte réel qui a un passé, sans relâcher la détection d'une
exposition présente.

## Chemin nominal

1. **Commit de texte** : titre « GELÉE (R9) », bloc R9 daté dans le
   préambule (objet, décision de Vincent en huit règles, ce qui est écrit,
   ce qui en découle pour le code, rien d'invalidé), point 3 de §2ter.3
   réécrit (la fenêtre pour les seuls fills, une seule définition), et la
   condition *(b)* de fin propre du canary en §2quater.2.7 qui y renvoie.
2. **Commit de gel** : `docs/v5/FREEZE.json` (R9 remplace R8, qui passe en
   `superseded` ; la carte générale des empreintes pointe R9), une ligne
   `machine-v2-r9-freeze` écrite par `prereg.register` (`fixed_by` = commit
   de texte, `kind` = `protocol_freeze`), les trois empreintes de
   `tests/HISTORICAL-MANIFEST.json` qui portent ces fichiers, le marqueur.

## Chemin d'erreur

Aucune branche mécanique : une livraison documentaire. Un désaccord de
lecture se rapporte à Vincent ; il ne se corrige pas en rouvrant un autre
point.

## Interruption

Un commit de texte sans commit de gel laisse la spécification non gelée : la
PR ne part qu'avec les deux.

## Reprise

Relancer la procédure sur le même texte rend la même empreinte ; une ligne de
préenregistrement ne se réécrit jamais — un nom déjà inscrit est refusé par
`prereg.register`.

## Surfaces jumelles

- **Documents actifs modifiés** : `docs/MACHINE-V2.md`, nommé ici. La règle
  vit une fois, au point 3 de §2ter.3 ; la condition *(b)* du canary y
  renvoie. Le contrat de preuve (§5.6) et le plan d'exécution externe
  (précondition « aucun fill depuis 24 h ») seront alignés par la troisième
  livraison, sous cette même inscription.
- **L'empreinte** est tenue par `FREEZE.json` (section `machine_v2` et carte
  générale), la ligne de préenregistrement et le manifeste historique : les
  trois portent la même valeur.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : la révision, gelée et inscrite, avant la première ligne de
code qui applique la fenêtre ; sans elle, les deux fichiers gelés du noyau et
du transport ne peuvent pas bouger.

**Dette nommée** : le code (transport, noyau, lecteur final, canary) et les
deux documents de contrat (addendum du contrat de preuve, plan externe),
livrés par les deux livraisons suivantes ; avant toute campagne, une
nouvelle revue indépendante du SHA et un GO explicite de Vincent.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| l'empreinte gelée est celle du texte | les tests du manifeste historique et du gel sur l'empreinte de `docs/MACHINE-V2.md` |
| la ligne de préenregistrement est bien formée | `tests/test_prereg.py` sur le registre réel |
| la fenêtre du noyau | les tests de la livraison « Le noyau date les fills », écrits rouges sur ce texte |

## Règle d'arrêt

L'unité s'abandonne si elle exige de modifier la règle des ordres ouverts,
des positions, de la dérive, de la ligne illisible ou du plafond
d'historique, un seuil, un budget, un verdict ou une machine d'état, de
toucher du code, ou d'invalider un résultat existant.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 0 | 300 sur 300 | aucun code |
| `branches_non_nominales` | 0 | 8 sur 8 | — |
| `budget_semantique` | 6 | 0 sur 6 | les lignes JSON longues du gel et du préenregistrement pèsent lourd ; R8 en mesurait 5 pour un texte plus court |
| fichiers | 6 | 6 sur 12 | spécification, brief, `FREEZE.json`, registre de préenregistrement, manifeste historique, marqueur |

## Garanties et preuves

### L'empreinte gelée est celle du texte révisé
- artefact: `docs/v5/FREEZE.json`
- commande: `shasum -a 256 docs/MACHINE-V2.md`
- attendu: l'empreinte portée par `docs/v5/FREEZE.json` (section `machine_v2` et carte générale) et par `tests/HISTORICAL-MANIFEST.json`
- exécution: machine de développement
- fichiers: `docs/MACHINE-V2.md`, `docs/v5/FREEZE.json`, `tests/HISTORICAL-MANIFEST.json`
- autorité: Vincent

### La révision est inscrite une seule fois au registre
- preuve: `tests/test_prereg.py::test_the_registry_in_the_repo_is_intact_and_declares_the_burned_probe`
- exécution: suite CI
- fichiers: `docs/PREREGISTRATIONS.jsonl`
- autorité: Vincent

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
