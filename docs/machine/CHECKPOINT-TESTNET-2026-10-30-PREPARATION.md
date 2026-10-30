# Checkpoint Testnet sur `4fb1dfd6` — préparation (2026-10-30, révision 2)

*Préparation seulement. Ce document propose les sept entrées du Skill `checkpoint` et l'état des preuves ; il ne
vaut ni GO de déploiement, ni GO de campagne, ni chargement de clé, ni GO de capital. Autorité : le plan
`docs/machine/MAINNET-READINESS-PLAN.md` (révision 4), §4 (provenance et report), §5 (scénarios V1 – V13), §7
(dossier), §8 (ordre et autorisations). Il remplace, pour la tête candidate, la préparation sur `F`
(`CHECKPOINT-TESTNET-F-PREPARATION.md`, campagne `validation-testnet-2026-10-21` annulée le 2026-10-27 sans
scénario exercé).*

*Révision 2 (2026-10-30, même jour) : la tête candidate passe de `87668a37` (révision 1, #1110) à `4fb1dfd6`, qui
ajoute deux décisions de Vincent du 2026-10-30 — « Watching seul » à chaque clôture (#1112) et la Target d'une
entrée limite mesurée en R depuis son prix limite (#1113, « 2 R bruts au prix limite ») ; scénarios V17 – V19
ajoutés, V8 – V9 précisés (version « N % from the close »), §2, §5, §6 et §7 mis à jour.*

## 1 · Les sept entrées proposées

| # | Entrée | Proposition |
|---|---|---|
| 1 | Plan externe autorisé | `docs/machine/MAINNET-READINESS-PLAN.md` §5 (V1 – V13) et ce document (§3 : V14 – V16 ajoutés, nommés) |
| 2 | Commit épinglé | `4fb1dfd6e62623514c9d943de4cf8d6182c85d7a` (`main` après #1113). **Le VPS sert encore `87668a37`** : le GO comprend d'abord le déploiement de `4fb1dfd6` par la procédure existante (bundle du commit exact, avance rapide, services de pages et d'approbation redémarrés), puis les étapes du §5. Un commit postérieur qui ne touche que `docs/` ne change pas la tête candidate ; tout changement de code se re-propose |
| 3 | Réseau | Testnet (`OI_NETWORK=testnet`) |
| 4 | Compte public | `0x2e50…6ba7` (celui de la préparation sur `F` et du GO archivé) — relu le 2026-10-30 09:33 UTC sur l'API publique : 51,880723 USDC, aucune position, aucun ordre |
| 5 | Clé qualifiée | la clé d'agent Testnet déjà utilisée par les campagnes, jamais la clé maître ; déposée en mémoire (`/run/openinterests-momentum/testnet.env`) par `scripts/machine/momentum_testnet_key.sh`, aucune valeur affichée ; rôle `agent` du compte relu (`userRole` public) et porte de retrait `refused_permission` relue à l'ouverture |
| 6 | Scénarios déclarés | V1 – V19 (§3), chacun nommé ; aucun trade forcé ; un événement absent est rapporté non exercé |
| 7 | Bornes et arrêts | §4 |

## 2 · Ce qui a changé depuis `F` (règle de report, §4 du plan)

**Empreinte du chemin d'ordre** (`campaign.modules_digest()`) : 187 entrées sur `F` (`35641282`), **188 sur
`4fb1dfd6`**, dont **26 diffèrent** ; sha256 de l'empreinte triée sur `4fb1dfd6` : `82280681…612f0a` (celle de
`87668a37`, servi, est `c106cfb5…5ae1`, recalculée en lecture seule sur le VPS : identique au dépôt).
`momentum_breakout/trader.py` **n'a pas changé**. De `87668a37` à `4fb1dfd6`, quatre fichiers de l'empreinte
changent : `strategies/engine.py`, `composer.py`, `preview.py`, `recommendations_telegram.py`. Ont changé, par
livraison :

| Livraison | Fichiers du chemin d'ordre |
|---|---|
| Key level automatique (#1093, #1094, #1096) | `strategies/levels.py`, `arming.py`, `armed.py`, `engine.py`, `configuration.py`, `document.py`, `editor.py`, `evaluate.py`, `store.py`, `sweep.py`, `words.py` |
| Chronométrage de l'ouverture d'une carte (#1100) | `machine/l4/reponse.py` |
| Playbook v15 (#1101) | `strategies/editor.py`, `configuration.py` (simulation d'une modification) |
| Aperçu au prix de l'ordre (#1102) | `strategies/engine.py` (`entry_order`, extraction sans changement de comportement), `composer.py`, `preview.py`, `plan_chart.py`, `trade_top.py` |
| Quatre parcours d'entrée (#1103 – #1105) | `momentum_breakout/testnet.py` (messages « Order resting », lien « View order › »), `web_decide.py`, `trade_view.py`, `chart.py`, `ui.py`, `telegram.py`, `campaign.py` |
| Notifications (#1108, #1109) | `recaps.py` (nouveau), `recommendations_telegram.py`, `strategies/trade_top.py`, `campaign.py` (déclaration d'un rendu) |
| « Watching seul » à chaque clôture (#1112) | `recommendations_telegram.py` |
| Target d'une limite depuis son prix limite (#1113) | `strategies/engine.py`, `composer.py`, `preview.py` |

**Conséquence** : aucune preuve ne se reporte de `F` (rien n'y a été exercé) ; chaque scénario se joue, ou se
rapporte non exercé, avec ce SHA.

## 3 · Les scénarios

Vincent fait chaque Approve, chaque Confirm et chaque geste ; Claude relit chaque état sur Testnet
(`clearinghouseState`, `frontendOpenOrders`, fills, statut d'ordre) — jamais la valeur de retour d'un appel. Chaque
preuve nomme le SHA `4fb1dfd6` et l'heure.

**Les quatre parcours d'entrée, rattachés aux scénarios du plan :**

| Parcours | Scénarios |
|---|---|
| Entrée immédiate | V1 – V4 (positions ouvertes par une entrée immédiate), V6 (entrée 1H, marché) |
| Limite posée à Confirm | V8, V9, V11, V12 ; V17 pour la Target |
| Autorisation puis entrée immédiate | V10 ; V19 pour le signal de l'attente |
| Autorisation puis limite (dont Key level automatique, limite sur le niveau) | V13 ; V14 pour l'option B ; V17 et V18 pour la Target ; V19 |

**La version « At Confirm · Limit » jouée en V8 – V9, V11 – V12 et V17 est « N % from the close », jamais « at B »** :
la fiche refuse une limite à B dès que B est au-delà du prix d'achat maximum (clôture + 1 %), ce qui est le cas de
chaque scène d'un repli A-B-C Long, B étant le haut au-dessus de la clôture ; une version « at B » n'enverrait donc
rien, et son aperçu dit « Not executable » pour une autre raison. La Target d'une limite « at B » n'est prouvée que
partiellement (#1113) ; elle n'est pas un scénario de ce checkpoint.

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
| **V17** | **Target d'une limite : 2 R bruts au prix limite**, A (limite à Confirm, Long et Short) et C (limite au déclencheur, niveau fixe et Key level) | aucun geste de plus que V8 / V13 / V14 | la Target posée = prix limite ± 2 × (prix limite − stop), au prix arrondi de l'ordre ; RR affiché 2,0 au prix limite ; l'entrée immédiate garde sa Target depuis le prix maximum, B depuis le remplissage | Target lue dans `frontendOpenOrders` à la pose (quantité tenue) + page et carte | une Target à un autre prix |
| **V18** | **C Short, explicitement** *(marché)* : autorisation puis limite, côté vente | Approve, Confirm pendant l'attente d'une version Short « After a trigger · Limit » | rien avant la clôture ; limite de vente posée après, au prix confirmé ; Target 2 R bruts sous la limite ; stop au-dessus | `frontendOpenOrders` + fills | toute inversion de côté (Target ou stop du mauvais côté) ; seul cas prouvé par tests de règle et mutants seulement (#1113) |
| **V19** | **Le signal « Watching seul »** pour les scénarios « After a trigger » (V10, V13, V14, V18) | aucun geste | à la clôture qui arme une attente sans rien d'autre à décider, un message « Watching » seul, sans bouton (« At each close »), ou dans le récapitulatif du créneau (« At chosen times ») ; jamais de message vide | message Telegram horodaté + journal du notifieur | une attente armée jamais signalée |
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

**Avant le GO (lecture seule, refaits le 2026-10-30 09:33 UTC)** : VPS sur `87668a37` (pas encore `4fb1dfd6`), arbre
propre ; négociant `inactive/disabled`, `testnet.env` absent, aucun GO en vigueur ; compte public à plat (51,880723
USDC).

**Au GO, dans l'ordre, chaque étape relue** (Claude, après le GO seulement) :
0. déployer `4fb1dfd6` par la procédure existante (bundle du commit exact, vérification, avance rapide ; services de
   pages, suivi et approbation redémarrés, aucune carte en cours) ; relire la tête servie et l'empreinte
   `82280681…612f0a` sur le VPS ;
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

- **Mutations ciblées** : `scripts/mutate_execution.py --check` sur `4fb1dfd6` — les ancres s'appliquent, 0 écart,
  catalogue de 1 134 mutations. Les six mutations ciblées du changement de règle, `M3-target-limite` (`engine.py` :
  A et C mesurés depuis le prix maximum ; `composer.py` : limite non re-mesurée, Short mesuré comme un Long, Target
  du côté du stop, limite au-delà de son stop), sont toutes tuées (#1113). Le niveau Testnet n'exige pas de mesurer
  le reste ; la **campagne complète** reste la pièce 2 du dossier, sur la machine éphémère, sous GO (jamais sur le
  Mac).
- **Tests nommés** des changements du chemin d'ordre, relancés sur `4fb1dfd6` le 2026-10-30 : 497 réussis — ceux de
  la révision 1 plus `test_engine_record_end_to_end` (le record du moteur jusqu'aux ordres de la doublure : A Long,
  A Short, C niveau fixe, C Key level), `test_limit_target_from_limit`, `test_watching_alone_at_close`.
- **Preuve partielle, dite** : A « at B » (refusé par la fiche dans toutes les scènes) et C Short (règle et mutants
  seulement) — d'où V18 et la version « N % from the close ».
- **SHA exact poussé** : `4fb1dfd6` est la tête de `main` sur GitHub.

## 7 · Ce que Vincent décide

1. **GO Testnet** sur `4fb1dfd6`, déploiement compris, oui ou non.
2. **La fenêtre** (début, fin ≤ 2026-11-10) et la disponibilité pour les gestes (V1 – V4, V8, V10 – V18).
3. **Les versions actives pendant la fenêtre** : au moins une « At Confirm · Limit » **« N % from the close »** (V8 –
   V9, V11 – V12, V17), une « After a trigger » à envoi immédiat (V10), une « After a trigger » à limite, Long (V13)
   et Short (V18), une « Key level · automatic » (V14).
