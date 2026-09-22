# Premier canary mainnet — rapport, 2026-09-22

**Verdict : NON OUVERT — le solde du compte ne couvre aucune intention
conforme.** Le compte de capital porte 5,6 USDC ; le plus petit aller-retour
que le plan gelé admet exige `B_canary` = 21 $. Aucun ordre, aucune
signature, aucun dépôt, aucune clé chargée, aucun message Telegram, aucun
appel au VPS : la machine s'arrête avant le GO, comme le GO capital de
Vincent du 2026-09-22 le prévoit (« si le solde ne permet pas une intention
conforme, le résultat attendu est NON OUVERT »).

## Ce qui a été lu, et d'où

Lecture publique de l'API `info` de Hyperliquid mainnet, sans clé ni
signature, à **2026-09-22T06:59:14Z**
(`data/canary/mainnet/2026-09-22/LECTURE-MAINNET-0659Z.json`, produite par
`lire_mainnet.py` à côté) :

| objet | lu |
|---|---|
| compte maître | `0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7`, rôle `user`, `userAbstraction` `default` |
| agent | `0x7f1384103fef7e7717046b66ea899efa437ed941`, rôle `agent` du compte maître |
| valeur du compte / retirable | 5,6 / 5,6 USDC ; solde spot USDC 0 |
| positions, ordres ouverts, fills | 0, 0, 0 |
| frais du compte | taker 0,045 %, maker 0,015 % (`userFees`) |
| BTC | prix de marque 85 427, `szDecimals` 5, levier maximal 40 |
| plus petit ordre de 10 $ sur tout perp coté | 10,00004 $ (HMSTR) |

## Le plan, et pourquoi il ne s'ouvre pas

Plan `mn1` construit par le verbe `plan` de `scripts/machine/canary.py`
(code gelé, lectures datées) :
`data/canary/mainnet/2026-09-22/CANARY-PLAN-mn1.json`, empreinte canonique
**`f20a5a670a5c039be568a90d8c01f404f2a222fb16d3b9f64c3a46030355fe0b`**.

BTC perpétuel, LONG, quantité 0,00012 (notionnel 10,25124 $), levier 1,
marge cross, stop à −2 % du prix exécuté sur la position relue, trois
fiches et deux ouvertures au plus, fenêtre de fiche 10 min, approbateur
`telegram:d17d298a66d93c8b` (identité admise par le récepteur, la même
qu'au canary testnet), réseau `mainnet`.

`B_canary` = notionnel × (1 + 2 × taker + 10 bp) + notionnel, arrondi au
dollar supérieur (`MACHINE-V2.md` §2quater.2.5, `l4/canary_plan.py`) :
10,25124 × 1,0019 + 10,25124 = 20,52 → **21 $**.

**Aucun instrument ne fait mieux.** Le notionnel minimal de Hyperliquid est
10 $ sur tout perpétuel, et le levier du canary est gelé à 1 (paramètres
ratifiés le 2026-09-10) : `B_canary` ne descend jamais sous 21 $ (20,02
arrondi, au plus petit ordre possible, HMSTR). À levier 1, l'exchange
exigerait d'ailleurs 10 $ de marge initiale pour 5,6 $ de collatéral.
**Augmenter le levier pour passer est exclu** par le GO (« aucune
augmentation de taille par levier pour forcer le passage ») et par le plan
gelé.

**Le refus est celui du code de production, pas un calcul d'opérateur.**
La vérification du GO (`canary_plan.lire_go`), évaluée hors ligne sur ce
plan avec le solde lu et un dépôt nul, rend : « solde 5.6 $ sous B_canary
21 $ — le run ne couvre pas son propre aller-retour ». Cette évaluation n'est
pas un GO et n'a été écrite nulle part ; aucun GO n'existe pour `mn1`.

## Le code, rattaché au release candidate

Release candidate qualifié par le gate de capital :
`04a68959971801c4f988599fa1615a285c7c69f9`
(`docs/machine/GATE-CAPITAL-2026-09-22.md`). Entre lui et `main`
(`c1aa4f1`), aucun fichier de `src/` ni de `scripts/machine/` ne change —
seuls `scripts/mutate_execution.py`, `tests/test_l4_canary_telegram.py` et
des documents. L'empreinte des 33 modules qui décident d'un run
(`canary_plan.modules_digest()`, celle que le GO nomme) est identique aux
deux commits : sha256 de sa forme canonique
`fcde5ddf836aa5711e6dcf2d38868576ab29228e0dd9c0ac0df7b8ac68ee848c`.

## État final

Aucune action n'ayant été émise, l'état final est l'état lu : aucune
position, aucun ordre ouvert, 5,6 USDC. Seconde lecture à la clôture,
**2026-09-22T07:01:10Z** (`LECTURE-MAINNET-0701Z.json`) : valeur 5,6,
retirable 5,6, 0 position, 0 ordre ouvert, 0 fill, agent toujours
rattaché. Le coupe-circuit n'a jamais été désarmé : aucun run n'a été
préparé, aucun journal d'exécution n'a été ouvert. Variation du solde :
**0**.

## Limites

1. **Rien de mainnet n'est établi par ce run** : ni la réponse de
   l'exchange à un ordre, ni le stop, ni la sortie. Le seul fait mainnet
   établi au 2026-09-22 reste le refus du retrait par l'agent (#560).
2. Le prix de marque ne joue que par l'arrondi de la quantité :
   `B_canary` vaut 21 $ tant que le notionnel arrondi reste sous 10,49 $,
   22 $ au-delà — pour BTC, un pas de 0,00001 vaut environ 0,85 $, donc
   selon le prix du jour. Le verdict NON OUVERT ne dépend pas de ce
   dollar : 5,6 USDC est sous les deux.
3. L'approbateur est repris du canary testnet sans relecture de
   l'environnement du récepteur ; il n'avait aucune conséquence ici, il en
   aurait une à un run réel.

## Décision suivante — Vincent

Un canary mainnet conforme exige un solde d'au moins **21 USDC** sur le
compte (22 selon le prix du jour, limite 2), donc un dépôt d'au moins
15,4 USDC sous le plafond `B_acc ≤ 50 $`
(le financement est la seule voie ; le plan gelé ne se réduit pas). Sans
dépôt, le canary mainnet reste NON OUVERT par construction. Avec dépôt :
nouveau GO, nouveau plan lié (le prix de marque se relit), même chaîne.
