---
resultat_executable: Le plan du canary se dérive de lectures datées — quantité minimale, capital B_canary, règles gelées — et se scelle par son empreinte ; au-dessus de 50 $ il n'existe pas ; seul un GO qui nomme cette empreinte et celle du code, sous le plafond et dans sa fenêtre, ouvre un run.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 380
branches_non_nominales: 4
budget_semantique: 4
---

# Tranche — Geler le plan du canary et lier le feu vert à son empreinte

*Première livraison du lot « Runner canary » (L4b) de `MACHINE-V2.md`
§2quater.6, ouvert par Vincent le 2026-09-17 pour la construction et les
preuves **hors ligne seulement** : aucun Telegram réel, aucun appel
Hyperliquid, aucune clé, aucune signature, aucun ordre, aucun capital.
Base réelle : `c207cf4` (#504).*

## Le chantier entier, estimé avant la première ligne

| # | Livraison | Lignes de production estimées |
|---|---|---|
| 1 | **Geler le plan du canary et lier le feu vert à son empreinte** (celle-ci) | 380 |
| 2 | Juger un run : C1–C14 en quatre classes, verdict par priorité, constats, rapport hashé | ~380 |
| 3 | Ouvrir et protéger : armement, GO, porte rejouée, dépôt lu, proposition, décision, consommation, stop | ~450 |
| 4 | Sortir, mettre à plat, rendre compte : sortie relue, mise à plat terminale, lectures finales, comptabilité, kills, réarmement | ~450 |
| 5 | Répéter hors ligne : politique scriptée, répétition générale sur la doublure d'exchange, protocole testnet proposé | ~300 |

Environ 1 950 lignes en cinq livraisons, chacune sous 12 fichiers.
Incertitude principale : la taille du catalogue de mutations (une par
garantie), qui a fait dépasser l'estimation de la livraison précédente.
Les livraisons 3 et 4 sont à la marge du refus dur ; si l'une le franchit
au cadrage, elle se découpe avant d'être écrite.

## Incertitude décisionnelle réduite

**Le run qui s'exécutera est-il exactement celui que Vincent a autorisé,
et sous le plafond ?** Aucun plan n'existe aujourd'hui : ni sa taille, ni
son capital, ni son empreinte, ni la lecture du GO qui doit refuser tout
écart (critère C2 : « hash du GO = hash du plan », refus testé sur hash
divergent).

## Métrique primaire

Métrique 7 (coût réel d'acceptation) : `B_canary` se dérive, ne se choisit
pas, et ne dépasse jamais 50 $. Métrique 6 protégée : aucun premier fill
réel sans le plan et le GO.

## Chemin nominal

Un module neuf, `l4/canary_plan.py`, sans réseau ni horloge :

- **quantité minimale** : le plus petit multiple du pas `szDecimals` dont
  le notionnel au prix de marque lu atteint 10 $ (§2ter.5, classe A) ;
- **capital** : `B_canary = ⌈ n × (1 + 2 × taker + 10 bp) + n ⌉`
  (§2quater.2.5), chaque entrée lecture datée et sourcée ;
- **plan fermé** : réseau explicite, compte, `strategy_id = canary-<run>`,
  LONG, levier 1 cross, fenêtre de fiche 10 min, trois propositions, deux
  ouvertures consommées au plus, stop 2 % du prix exécuté sur la position
  relue, aller-retour borné à 24 h, séquence et kills nommés,
  `exploratory: true` ; empreinte sha256 canonique ;
- **approbateur** : `telegram:<id>` ou `policy:<hash>` ; une politique sur
  mainnet est un refus structurel (§2quinquies.7) ;
- **GO** : champs fermés — run, empreinte du plan, empreinte des modules
  qui décident (couche L4 entière plus ce qu'elle emprunte à L1–L3),
  montant, fenêtre UTC — ; rend le solde attendu que C3 devra retrouver.
  Un run qui suit un NON OUVERT porte `previous_run` et
  `expected_balance`, et un dépôt nul (N3).

## Chemin d'erreur

Quatre gestes distincts :

1. **Entrée illisible** (réseau non déclaré, nom vide, pas hors 0..6,
   lecture sans valeur, date ou source, approbateur inconnu) → aucun plan.
   Geste : relire la valeur et sa date.
2. **INEXÉCUTABLE sous plafond** → aucun plan, rien n'est déposé ; les
   nombres sont nommés. Geste : décision Vincent hors pipeline.
3. **Politique scriptée sur mainnet** → refus structurel. Geste : un
   approbateur humain.
4. **GO divergent** (champs, run, empreinte du plan ou du code, montant,
   solde sous le capital, run de suite incohérent, fenêtre illisible ou
   close) → aucun run. Geste : un nouveau GO, jamais une retouche du plan.

## Interruption

Rien n'est écrit : le module rend des valeurs ou refuse.

## Reprise

Sans objet : un plan et un GO se relisent tels quels ; l'empreinte les
rattache.

## Surfaces jumelles

- **`docs/PILOTAGE.md`** : son bloc « Approbation humaine » annonce
  l'ouverture du lot et cette première livraison — il doit dire la même
  chose que ce brief.
- **Fermée** : le format d'instant est `rendering.FORMAT_UTC`, importé ; la
  lecture d'une quantité est `execution.read_quantity`, importée.
- **Tenue deux fois, déclarée** : la liste des modules L1–L3 empruntés par
  la couche L4 ; la livraison 3, qui les importera, devra la tenir égale
  par un test.

## Doubles nécessaires

Aucun : des valeurs, et un GO écrit dans un vrai fichier temporaire.

## Bloqueur MVP contre dette

**Bloqueur** : aucun plan au-dessus du plafond ; aucun run sous un GO
divergent.

**Dette nommée** : la pré-inscription du plan dans
`docs/PREREGISTRATIONS.jsonl` (registre exclu d'un merge autonome) se fera
avec le GO réel, pas ici.

## Justification de cohésion

Un seul contrat : « le plan autorisé est le plan exécuté ». La dérivation
sans le GO n'autorise rien ; le GO sans la dérivation n'a pas d'empreinte
à nommer. Les couper doublerait la campagne et la CI sans réduire le
risque. Estimation : 225 lignes de module et 149 de catalogue (35
mutations), 374 mesurées avant le brief ; déclaré 380, marge 70 sous le
refus dur.

## Tests d'effet attendus

- quantité minimale sur quatre pas, seuil inclus ; capital sur des cas qui
  discriminent le coût de clôture et le double compte des frais ;
- plan conforme et ses règles gelées ; l'empreinte bouge avec un champ ;
- INEXÉCUTABLE juste au-dessus, plan juste au plafond ;
- chaque entrée illisible et le refus structurel sur mainnet ;
- GO conforme, run de suite, dépôt égal au capital ; chaque divergence et
  la fenêtre aux deux bornes ; GO absent ou illisible.

## Règle d'arrêt

Une mutation survivante, ou un plan possible au-dessus du plafond → pas de
merge.

## Clôture

Voir le commentaire de clôture de la PR.
