# Premier canary mainnet — rapport, 2026-09-22

**Verdict : PASS** (`data/canary/mainnet/2026-09-22/mn2/CANARY-REPORT.json`,
sha256 `d0c6e54e…`) — les quatorze critères C1–C14 établis, aucun inconnu
résiduel. Premier aller-retour réel sur Hyperliquid mainnet, approuvé par
Vincent dans Telegram, protégé par un stop, clôturé et réconcilié. Variation
du compte : **−0,012721 USDC** (35,4 → 35,387279).

## Avant le run : un premier essai NON OUVERT, puis deux corrections du compte

À 06:59Z, le compte portait 5,6 USDC pour un `B_canary` de 21 $ : le plan
`mn1` (`CANARY-PLAN-mn1.json`, lectures `LECTURE-MAINNET-0659Z.json` et
`-0701Z.json`) ne pouvait pas s'ouvrir — refus du code de production
(`canary_plan.lire_go`), aucun ordre. Vincent a ensuite approvisionné le
compte ; à 07:39Z les fonds étaient au spot et le compte en mode unifié
(`unifiedAccount`), que le code refuse : Vincent l'a repassé en mode
standard (`disabled`), 35,4 USDC au compte perpétuel. Au checkpoint, BTC
était réglé en cross 20x alors que le plan déclare le levier 1 : sur
autorisation explicite de Vincent, une seule action signée `updateLeverage`
(BTC, cross, 1) par la clé d'agent, réponse `ok`, relue cross 1x à
08:11:34Z, compte inchangé. **Le code du canary ne règle pas le levier** :
c'est un réglage du compte, à relire avant chaque run.

## Ce qui a tourné

| | |
|---|---|
| plan | `mn2`, `data/canary/mainnet/2026-09-22/CANARY-PLAN-mn2.json`, empreinte `7598d881c467d37eaafc14dfb20ebb2380bb9e2c19e4a5f2573c4daaad7c7024` — BTC LONG 0,00012, levier 1, cross, stop −2 %, `B_canary` 21, approbateur `telegram:d17d298a66d93c8b` résolu sur le récepteur ; construit sur le VPS depuis les lectures mainnet de 07:45:20Z |
| pré-enregistrement | `canary-mainnet-2026-09-22` (#566), `fixed_by` `d4f1514` |
| code | `main` `0075b3a` sur le VPS d'exécution, clone jetable vérifié contre l'API GitHub ; `src/` et `scripts/machine/` identiques au release candidate `04a6895` ; empreinte des 33 modules `fcde5ddf…` |
| checkpoint | `/checkpoint` de Vincent, sept entrées ; GO `GO-mn2.json` : fenêtre 08:18Z → 10:18Z, capital présent 35,4 USDC comme dépôt (aucun complément) |
| compte / agent | `0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7`, mode standard / `0x7f1384103fef7e7717046b66ea899efa437ed941`, `LOCAL_IDENTITY_PASS`, distinct du maître |

## Le parcours de `mn2`, relié par ses identités durables

| étape | observé |
|---|---|
| porte de retrait (C1) | tentative signée de 2 USDC par l'agent : `refused_permission` — « Must deposit before performing actions. User: 0x7f13…d941 » |
| solde (C3) | 35,4 lu = 35,4 attendu |
| intention | `canary-mn2-1`, BTC LONG 0,00012, limite 85 972, fiche `c5d5a9fb…`, message Telegram 78, fenêtre 08:19Z → 08:29Z |
| décision | Approve puis Confirm de Vincent → `approuvée` `ab839aea…`, `publiée` `c9f0db78…` ; accord consommable à 08:20:06Z |
| ouverture | cloid `0x91491096…`, oid `552731444686`, IOC exécuté à l'envoi : 0,00012 à **85 587** (08:20:07.502Z) |
| protection (C6) | premier essai : fill pas encore lisible (`prix_execute_illisible`) ; second essai : stop reduce-only Stop Market cloid `0x6b1176ba…`, oid `552731859994`, déclenchement **83 876** = 85 587 × 0,98, accepté |
| sortie (C7) | reduce-only cloid `0xf7c37ed7…`, oid `552731885287`, 0,00012 à **85 558** (08:20:41.466Z) ; le stop est annulé par l'exchange à la même milliseconde (`reduceOnlyCanceled`) |
| mise à plat (C8) | `flat`, aucun ordre en vol, `stops_annules` vide |
| lectures finales (C9) | deux lectures à 5 s : position 0, ordres ouverts 0, fills inconnus 0 |
| comptes (C10) | P&L net −0,012721 USDC : frais taker 0,004621 + 0,00462, clôture −0,00348 ; écart de rapprochement 9·10⁻¹⁶ |
| coupe-circuit (C11) | armé en tête du segment, un désarmement d'opérateur au nom de `mn2`, réarmé en fin |
| hors plan (C12) | deux ordres d'exécution et un stop, instrument et taille du plan ; une fiche proposée, une consommée |

Exposition 34 s. État relu publiquement à 08:21:11Z et 08:21:17Z : aucune
position, aucun ordre ouvert, 35,387279 USDC, BTC cross 1x.

## VPS et Telegram

Service `openinterests-approval` repointé pour ce seul run sur
`/var/lib/openinterests/canary-mn2` (autorisation explicite de Vincent),
puis rendu : `/etc/openinterests/approval.env` identique octet pour octet
(`f812701b…`), service actif sur `/var/lib/openinterests/approval`.
Crontab, `cron.d`, timers et unité identiques avant et après ; clé d'agent
(tmpfs), répertoire du run et fichiers temporaires supprimés ; aucun secret
(clé d'agent, jeton du bot) dans les sept fichiers publiés.

## Limites observées

1. **Un seul aller-retour, BTC LONG, notionnel minimal** : ni un stop
   déclenché, ni un kill, ni un retournement ne sont exercés sur mainnet.
2. **Le fill n'est pas lisible à l'instant de l'accusé** : le premier essai
   de lecture du prix exécuté a échoué, le second a réussi ; la protection
   a été posée quelques secondes après l'entrée. À surveiller sur la
   latence C6.
3. **Le levier est un réglage du compte que le code ne pose pas** : le plan
   déclare 1, l'exchange appliquait 20x avant l'action manuelle.
4. **Le chemin d'exploitation récurrente n'existe pas encore** (ci-dessous).

## Intentions successives sans PR individuelle — défaut bloquant avant l'exploitation récurrente

La cible de Vincent (une livraison versionne la stratégie et son enveloppe ;
les intentions conformes naissent au runtime ; Vincent les approuve dans
Telegram ; exécution et preuves enregistrées durablement ; Git seulement si
code, stratégie, limites, réseau ou protections changent) est **déjà celle
de la spécification** : `MACHINE-V2.md` définit le pilote `driver-ema-v1`,
hashé et pré-enregistré **une fois** par `DRIVER.json`, dont chaque
intention qui augmente le risque est une fiche Telegram — sans ligne de
registre ni PR par trade.

**Le code ne l'implémente pas encore.** Le seul chemin vers l'exchange est
le canary, qui est une **acceptation à un run** : un plan hashé par run, un
GO qui ne nomme que ce run (« le GO nomme un autre run — il ne se recycle
pas »), un journal par run, et une ligne de pré-enregistrement par plan.
Réutilisé pour des trades successifs, il imposerait un plan, un GO et une
PR de registre par trade. **Aucun pilote de stratégie au runtime n'existe**
(ni `DRIVER.json`, ni producteur d'intentions). C'est un **défaut bloquant
avant l'exploitation récurrente**, pas pour ce canary : les briques qu'il
réutiliserait (registre d'intentions, fiche, émetteur et récepteur
Telegram, consommation, noyau d'exécution, mise à plat) sont livrées.

## Décision suivante — Vincent

Le premier aller-retour réel est fait. La suite est le chantier du pilote
de stratégie au runtime — enveloppe versionnée une fois, intentions
approuvées dans Telegram — sous une stratégie à choisir (le seul candidat
sorti de l'exploration est clos ; throttle de gel de candidat jusqu'à
≈ 2026-09-30).
