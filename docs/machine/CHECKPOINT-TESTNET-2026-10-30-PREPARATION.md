# Checkpoint Testnet sur `87668a37` — préparation (2026-10-30)

*Préparation seulement. Ce document propose les sept entrées du Skill `checkpoint` et l'état des preuves ; il ne
vaut ni GO de déploiement, ni GO de campagne, ni chargement de clé, ni GO de capital. Autorité : le plan
`docs/machine/MAINNET-READINESS-PLAN.md` (révision 4), §4 (provenance et report), §5 (scénarios V1 – V13), §7
(dossier), §8 (ordre et autorisations). Il remplace, pour la tête candidate, la préparation sur `F`
(`CHECKPOINT-TESTNET-F-PREPARATION.md`, campagne `validation-testnet-2026-10-21` annulée le 2026-10-27 sans
scénario exercé).*

## 1 · Les sept entrées proposées

| # | Entrée | Proposition |
|---|---|---|
| 1 | Plan externe autorisé | `docs/machine/MAINNET-READINESS-PLAN.md` §5 (V1 – V13) et ce document (§3 : V14 – V16 ajoutés, nommés) |
| 2 | Commit épinglé | `87668a3712f318e7aa5897e84886eeae2ba2b306` — le code servi sur le VPS depuis le 2026-10-30 07:23 UTC (Notifications, #1108 – #1109). Un commit postérieur qui ne touche que `docs/` ne change pas la tête candidate ; tout changement de code se re-propose |
| 3 | Réseau | Testnet (`OI_NETWORK=testnet`) |
| 4 | Compte public | `0x2e50…6ba7` (celui de la préparation sur `F` et du GO archivé) — relu le 2026-10-30 07:48 UTC sur l'API publique : 51,880723 USDC, aucune position, aucun ordre |
| 5 | Clé qualifiée | la clé d'agent Testnet déjà utilisée par les campagnes, jamais la clé maître ; déposée en mémoire (`/run/openinterests-momentum/testnet.env`) par `scripts/machine/momentum_testnet_key.sh`, aucune valeur affichée ; rôle `agent` du compte relu (`userRole` public) et porte de retrait `refused_permission` relue à l'ouverture |
| 6 | Scénarios déclarés | V1 – V16 (§3), chacun nommé ; aucun trade forcé ; un événement absent est rapporté non exercé |
| 7 | Bornes et arrêts | §4 |

## 2 · Ce qui a changé depuis `F` (règle de report, §4 du plan)

**Empreinte du chemin d'ordre** (`campaign.modules_digest()`) : 187 entrées sur `F` (`35641282`), **188 sur
`87668a37`**, dont **26 diffèrent** ; empreinte de la tête candidate recalculée en lecture seule sur le VPS le
2026-10-30, identique à celle du dépôt (sha256 de l'empreinte triée `c106cfb5…5ae1`). `momentum_breakout/trader.py`
**n'a pas changé**. Ont changé, par livraison :

| Livraison | Fichiers du chemin d'ordre |
|---|---|
| Key level automatique (#1093, #1094, #1096) | `strategies/levels.py`, `arming.py`, `armed.py`, `engine.py`, `configuration.py`, `document.py`, `editor.py`, `evaluate.py`, `store.py`, `sweep.py`, `words.py` |
| Chronométrage de l'ouverture d'une carte (#1100) | `machine/l4/reponse.py` |
| Playbook v15 (#1101) | `strategies/editor.py`, `configuration.py` (simulation d'une modification) |
| Aperçu au prix de l'ordre (#1102) | `strategies/engine.py` (`entry_order`, extraction sans changement de comportement), `composer.py`, `preview.py`, `plan_chart.py`, `trade_top.py` |
| Quatre parcours d'entrée (#1103 – #1105) | `momentum_breakout/testnet.py` (messages « Order resting », lien « View order › »), `web_decide.py`, `trade_view.py`, `chart.py`, `ui.py`, `telegram.py`, `campaign.py` |
| Notifications (#1108, #1109) | `recaps.py` (nouveau), `recommendations_telegram.py`, `strategies/trade_top.py`, `campaign.py` (déclaration d'un rendu) |

**Conséquence** : aucune preuve ne se reporte de `F` (rien n'y a été exercé) ; chaque scénario se joue, ou se
rapporte non exercé, avec ce SHA.

## 3 · Les scénarios

Vincent fait chaque Approve, chaque Confirm et chaque geste ; Claude relit chaque état sur Testnet
(`clearinghouseState`, `frontendOpenOrders`, fills, statut d'ordre) — jamais la valeur de retour d'un appel. Chaque
preuve nomme le SHA `87668a37` et l'heure.

**Les quatre parcours d'entrée, rattachés aux scénarios du plan :**

| Parcours | Scénarios |
|---|---|
| Entrée immédiate | V1 – V4 (positions ouvertes par une entrée immédiate), V6 (entrée 1H, marché) |
| Limite posée à Confirm | V8, V9, V11, V12 |
| Autorisation puis entrée immédiate | V10 |
| Autorisation puis limite (dont Key level automatique, limite sur le niveau) | V13 ; V14 pour l'option B |

| # | Scénario | Gestes de Vincent | Observable attendu | Preuve relue | Arrêt propre au scénario |
|---|---|---|---|---|---|
| V1 | Move stop, resserré | Move stop sur une position ouverte | un seul stop au nouveau prix, toute la quantité ; l'ancien annulé | `frontendOpenOrders` | deux stops ou aucun |
| V2 | Move Target | Move Target | une seule Target au nouveau prix, toute la quantité | `frontendOpenOrders` | deux Targets ou aucune |
| V3 | Reduce 25 % | Reduce | fill reduce-only à la limite (1 % du prix médian de référence) ou mieux ; stop et Target ramenés au reste | journal du négociant + fills + `frontendOpenOrders` | quantité restante ≠ confirmée |
| V4 | Close | Close | position à plat, plus aucun ordre | `clearinghouseState` + `frontendOpenOrders` | un ordre restant |
| V5 | Sortie par la thèse *(marché)* | — | « Thesis invalid » → à plat → « Closed · Thesis exit » | journal, fills, page du trade | — |
| V6 | Entrée 1H *(marché)* | Approve, Confirm | recommandation 1H envoyée et protégée | fills + stop au carnet | position sans stop |
| V7 | Sortie à la Target *(utile)* | — | Target remplie, à plat | fills | — |
| V8 | Limite qui repose, Long et Short | Approve, Confirm sur une stratégie « At Confirm · Limit » | l'ordre au carnet au prix et à la quantité confirmés, rien de rempli avant d'être touché ; page « Order resting · #n » ; message Telegram « Order resting » avec « View order › » | `frontendOpenOrders` + page + message | prix ou quantité ≠ confirmés |
| V9 | Fill d'un ordre au carnet, partiel ou complet *(marché)* | — | chaque quantité remplie protégée ; délai fill → stop mesuré ; enfant posé au fill complet ; Target pour la quantité tenue ; puis expiration ou Cancel du reste ; page « Partly filled » puis position ; marque « Filled » sur sa bougie | fills + `frontendOpenOrders` + journal | une quantité remplie sans stop |
| V10 | Autorisation puis entrée immédiate *(marché)* | Approve, Confirm pendant l'attente | rien sur Testnet avant la clôture ; envoi après, dans les plafonds, sans second clic ; ligne Watching « Waiting for its 1H trigger · #n » avant, page d'attente cohérente | `frontendOpenOrders` vide avant la clôture, fills après | un ordre avant la clôture |
| V11 | Close ou stop avec un reliquat vivant | Close pendant un partiel | reliquat annulé d'abord ; aucune réouverture ; à plat | `frontendOpenOrders` + `clearinghouseState` | une réouverture |
| V12 | Redémarrage du négociant avec un ordre au carnet | — (Claude redémarre le négociant pendant la fenêtre) | état exact relu, aucun doublon, stops conservés | `frontendOpenOrders` avant/après | un doublon ou un stop perdu |
| V13 | Autorisation puis limite (cassure puis retest), Long et Short *(marché)* | Approve, Confirm pendant l'attente | rien avant la clôture ; la limite posée après, au carnet au prix confirmé ; remplie au retour, protégée, ou annulée ; page « Order resting · #n » puis remplissages ; graphique : seuil franchi distinct de la limite | `frontendOpenOrders` + fills + page | un ordre avant la clôture, ou à un autre prix |
| **V14** | **Key level automatique, franchissement frais au Confirm (option B)** *(marché)* | Approve, Confirm sur une version « Close above a key level · automatic · Limit on the level » | la limite posée à Confirm sur le niveau franchi retenu, nommé (période, élément) ; jamais un niveau non couvert (« Unknown ») | `frontendOpenOrders` au prix du niveau + page (niveau nommé) | une limite à un autre prix, ou un niveau « Unknown » joué |
| **V15** | **L'aperçu du Builder égale l'ordre envoyé** | Run de l'aperçu sur la stratégie et le marché d'un V8 ou V13, avant Approve | prix (« Entry … · limit »), quantité, risque et Target de l'aperçu égaux à ceux de l'ordre confirmé et lu au carnet ; une limite incohérente avec le stop, refusée dans l'aperçu, n'est jamais envoyée | aperçu (capture) + `frontendOpenOrders` | un écart de prix ou de quantité |
| **V16** | **Ordres et remplissages immédiats sous horaires choisis** | régler Notifications « At chosen times » sur des heures hors du moment d'un V8 – V9 | « Order resting », « Filled » et protections arrivent à l'instant, hors créneau ; les récapitulatifs ne partent qu'aux créneaux, sans doublon | horodatage des messages (journal du notifieur et de l'approbation) | un message d'ordre retenu jusqu'à un créneau |

Les scénarios *(marché)* ne sont jamais forcés ; un événement qui ne survient pas dans la fenêtre est rapporté non
exercé, avec ses tests automatiques. V7 est utile, pas exigée. Les configurations représentatives sont celles que
Vincent a actives pendant la fenêtre ; une version manquante (par exemple « At Confirm · Limit » ou « Key level ·
automatic ») se règle par un Apply ordinaire, sans nouvelle campagne.

## 4 · Bornes et arrêts

- **Fenêtre** : sept jours au plus depuis le GO, et jamais au-delà de la ligne d'arrêt du plan, le 2026-11-10.
- **Réseau** : Testnet seul ; aucune clé ni consentement Mainnet chargés.
- **Tailles** : par le Profil (capital alloué, risque par plan, risque maximum), aucun montant fixe ; plafonds scellés
  dans la fiche (`quantity_cap`, valeur de position plafonnée au capital alloué) ; un trade au plus par marché ; une
  position par (marché, hypothèse). `B_acc ≤ 50 $` (`docs/CONTRAT-CAPITAL.md`) borne les expositions d'acceptation
  Mainnet ; il ne s'applique pas aux USDC Testnet et n'est pas modifié.
- **Ordres ouverts** : ceux des scénarios confirmés par Vincent, rien d'autre ; tout ordre non attribué à une
  intention arrête.
- **Arrêts communs** (§5 du plan) : tout état `UNKNOWN` ou marché indéterminé — jamais lu `FLAT` ; une position non
  protégée ; un ordre différent des chiffres confirmés ; une empreinte différente de celle du GO ; le disjoncteur ; un
  geste dont l'état relu diffère de sa confirmation ; l'échec de l'épreuve du stop attaché (V8 – V9), **sans repli
  automatique**, puis rapport et décision de Vincent.

## 5 · Avant et après

**Avant le GO (lecture seule, faits le 2026-10-30)** : VPS sur `87668a37`, arbre propre ; empreinte du chemin
d'ordre identique au dépôt ; négociant `inactive/disabled`, `testnet.env` absent, aucun GO en vigueur ; compte public
à plat (51,880723 USDC).

**Au GO, dans l'ordre, chaque étape relue** (Claude, après le GO seulement) :
1. relire tête servie, empreinte et compte à plat ;
2. `bash deploy/install-momentum-trader.sh` (idempotent : unités, venv du négociant, minuteur de surveillance ; il
   ne démarre pas le négociant) ;
3. `bash scripts/machine/momentum_testnet_key.sh` depuis le Mac (aucune valeur affichée ; le VPS répond le nombre
   de lignes et le mode du fichier) ;
4. écrire le GO (`campaign`, `network`, `account`, `modules_sha256`, `not_before`, `not_after`) et archiver
   l'ancien selon l'usage ;
5. démarrer le négociant à la main (jamais `enable`) ; relire le rôle `agent`, la porte de retrait
   `refused_permission`, `campaign open` ;
6. relire le compte et les ordres.

**Après la fenêtre** : le disjoncteur arme à la fin du GO ; positions protégées reduce-only jusqu'à leur sortie ;
bilan `campaign_review.py` (pièce 3b du dossier) ; arrêt et désactivation du négociant, retrait de `testnet.env`,
compte relu à plat ; mise à jour de `docs/PILOTAGE.md`.

**Retour arrière** : arrêter le négociant (le disjoncteur et les ordres côté exchange protègent) ; aucun changement
de code n'est lié à ce checkpoint.

## 6 · Preuves du niveau Testnet (`docs/LIVRAISON.md`)

- **Mutations ciblées** : `scripts/mutate_execution.py --check` sur `87668a37` — les ancres s'appliquent, 0 écart,
  catalogue de 1 128 mutations, dont 83 dans les 26 fichiers changés du chemin d'ordre. Le niveau Testnet n'exige
  pas de les mesurer ; la **campagne complète** reste la pièce 2 du dossier, sur la machine éphémère, sous GO
  (jamais sur le Mac).
- **Tests nommés** des changements du chemin d'ordre, relancés sur `87668a37` le 2026-10-30 : 473 réussis
  (`test_key_level`, `test_strategies_preview_order`, `test_recaps`, `test_momentum_notify`,
  `test_momentum_testnet_trader`, `test_momentum_trader_messages`, `test_recommendations_trader`,
  `test_strategies_arming`, `test_strategies_levels`, `test_prepared_entry_*`, `test_four_journeys_words`,
  `test_after_fill_trader`).
- **SHA exact poussé** : `87668a37` est la tête de `main` sur GitHub.

## 7 · Ce que Vincent décide

1. **GO Testnet** sur `87668a37`, oui ou non.
2. **La fenêtre** (début, fin ≤ 2026-11-10) et la disponibilité pour les gestes (V1 – V4, V8, V10 – V16).
3. **Les versions actives pendant la fenêtre** : au moins une « At Confirm · Limit » (V8 – V9, V11 – V12), une « After
   a trigger » à envoi immédiat (V10), une « After a trigger » à limite (V13), une « Key level · automatic » (V14).
