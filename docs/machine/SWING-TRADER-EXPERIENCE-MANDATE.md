# Compléter l'expérience du swing trader — mandat exécutable du builder (Opus)

*Rédigé par Fable le 2026‑10‑17 à partir du cadrage « compléter l'expérience du swing trader »
(dépôt privé `openinterests-reviews/25-swing-trader-experience/`, README révision 2.1 au commit
`44e2270`, douze planches `boards/`, galerie claude.ai/artifact/AjrZmnUqqXNTDDy2cPQciy version 3).
Deux avis de revue indépendants (lecture seule) : favorable sur le cœur produit avec sept
corrections, consolidées en révision 2 ; favorable sur le périmètre avec trois corrections
ciblées, intégrées en révision 2.1 et reprises ici (élargissement d'un stop borné par la perte
éventuelle depuis l'entrée, un propriétaire effectif par fichier, exemples d'exécution recalculés
et « écart depuis le signal »). **Préparé à la demande de Vincent (2026‑10‑17) ; revue ChatGPT favorable sur la tête c6df67b4 (démarrage indépendant confirmé dans le code, corrections intégrées) ; ratifié par Vincent le 2026‑10‑17 (« OK pour la ratification »), décisions D1 – D5 portées.** Ce fichier est la copie unique faisant autorité pour la construction ;
le dossier de revue garde le diagnostic, la journée du trader et les planches. Autorité de
livraison `docs/LIVRAISON.md` ; capital `docs/CONTRAT-CAPITAL.md` ; pilotage `docs/PILOTAGE.md` ;
chantier voisin `docs/machine/TIMEFRAME-CONFIGURATION-ENTRY-MANDATE.md`, conservé tel quel. Code,
commits et textes d'interface en anglais. Les planches ne sont pas des écrans réels : valeurs
illustratives, validation sur les vrais écrans. Faits du code relevés sur `main` aa4215b3 et
recontrôlés sur d69705c9 (annexe).*

## 0 · Le résultat attendu

Dans les mots du brief : *« Je sais ce que je surveille, ce que je peux prendre, ce que je risque
au total, ce qui demande mon attention et ce qui a réellement rapporté. »* Le livrable complet
couvre quatre besoins, sur les pages et les parcours existants, sans page nouvelle ni redesign :

- **ce que je risque** — Positions dit « At the stops », « Usable » par DEX, « to the stop » par
  ligne ; le Confirm dit « At the stops after » ;
- **ce qui demande mon attention** — la carte de position dit « To the stop », « Thesis » lue sur
  un fait écrit, l'état de la marge ; trois gestes : Move stop, Reduce, Close ;
- **ce qui a rapporté** — Journal avec motif, version, durée ; Performance par version avec R
  moyen, pire série, motifs, deux mesures d'exécution ; trade clos avec Signal, Limit, Fill ;
- **ce que je surveille** — « Watching » sur Markets (l'état armé du chantier unité de temps) et,
  dans Telegram, ce qui a changé, un message « Thesis invalid », une alerte Target reposée.

Et, sans écran nouveau, trois défauts de fiabilité corrigés d'abord : la marge lue sur le DEX de
l'ordre, l'état « non lu » de la marge après le fill, la Target réconciliée avec l'état réel.

Exclus, ni budgétés ni décidés ici : la lecture de référence des recommandations non prises des
versions du Builder ; les excursions MFE/MAE ; le sens du prix à côté du CVD ; les z‑scores
(reportés, historique insuffisant) ; les liquidations (aucune source) ; stop suiveur, breakeven,
sorties multiples ; heures calmes, favoris, export, nouvel état de stratégie, nouvelle collection
de stratégies ; tout changement de limite, de levier, de dimensionnement, du type d'ordre.

> **Note du 2026-10-19 (révision 3 du plan Mainnet, M3 — l'entrée préparée, à ratifier).** L'exclusion « tout changement du type
> d'ordre » et la permission refusée « modifier le type de l'ordre d'entrée (limite IOC) » restent vraies
> pour ce chantier, clos. Le type de l'ordre d'entrée des entrées « Limit » et « Trigger » relève de `docs/machine/MAINNET-READINESS-PLAN.md` §3 M3 : une limite GTC au prix scellé, ou un envoi au déclencheur
> dans les plafonds scellés. Ce chantier n'est pas rouvert ; rien d'autre n'y change.

## 0bis · Conditions de construction (priment sur toute ligne contraire)

1. **Décisions portées par la ratification.** La ratification de Vincent vaut pour les cinq
   décisions ci‑dessous telles que recommandées, sauf mention contraire de sa part : **D1** une
   ligne « At the stops after » dans la carte de trade à l'Approve et au Confirm (une ligne,
   signée, jamais un bloc ni les mots « risque total » ; Vincent avait retiré le bloc « livre » et
   « All stops » le 2026‑10‑14) ; **D2** Move stop dans les deux sens, l'élargissement borné par la
   perte éventuelle depuis l'entrée (§1), Move Target dans les deux sens, Reduce par quarts ;
   **D3** « Watching » sur Markets après la phase B du chantier unité de temps, les changements dans
   Telegram pouvant précéder ; **D4** le filtre par stratégie dans le Journal, en puces ; **D5** le
   budget du §6 avec marge 1,5× et ligne d'arrêt, les trois séances UX du §5.
2. **Trois mesures, jamais mélangées** (§1) : « At the stops » (résultat signé depuis l'entrée si
   les stops qui reposent s'exécutent), « To the stop » (recul possible depuis le prix actuel),
   « initial risk » (le dénominateur du R, figé à l'entrée, `initial_stop`). Aucune nouvelle règle
   de RR, de taille ou de levier ; les règles de risque du Profil restent la référence.
3. **Rien de silencieux.** Un stop absent n'est jamais remplacé par celui du plan dans une mesure
   présentée comme protégée ; une lecture de marge impossible n'est ni une marge vérifiée ni une
   faute constatée ; une donnée illisible est un placeholder flou (règle du chargement flou), jamais
   « — not read », jamais « $0 ». Aucun texte explicatif dans l'interface.
4. **Protections préservées.** Tout remplacement d'un stop pose et fait accepter le nouveau avant
   d'annuler l'ancien, dans les deux sens (l'ordre que `_protect` applique déjà quand il remonte un
   stop) ; la Target est reposée sur l'état lu de Hyperliquid, au plus une par trade, jamais sur la
   croyance du journal ; une fermeture demandée par une règle (thèse, temps) ne dépend jamais d'un
   envoi Telegram.
5. **Deux chantiers en parallèle, un propriétaire effectif par fichier** (§3). Le chantier unité de
   temps garde ses fichiers jusqu'à la remise ; le chantier swing exécute maintenant ce qui n'en
   touche aucun (phase S1), puis reprend le reste à la remise des fichiers (phase S2), sans attendre
   la fin complète de l'autre chantier. Jamais deux branches ouvertes sur un même fichier ; si un
   lot a besoin d'une ligne dans un fichier de l'autre chantier, elle est séquencée après la remise
   ou portée par le propriétaire comme une ligne de son lot.
6. **Construction et déploiement sont distincts.** La campagne Testnet `strategies-testnet-2026-10-11`
   court jusqu'à son bilan ; rien qui change l'empreinte du GO n'est déployé avant ce bilan ou un
   checkpoint décidé par Vincent. Les lots se construisent et se prouvent sur ce Mac et en CI ; le
   produit se lance localement pour les écrans réels. Un déploiement sur le VPS est une décision
   de Vincent par checkpoint ; une fois décidée, elle s'exécute sous la règle ordinaire
   (`deploy/update.sh`, redémarrage des services qui chargent la version, contrôles, rapport).
7. **Preuves dues** : les critères du §7, chacun un test qui tombe sans le changement, livré avec le
   lot qu'il prouve ; tout défaut corrigé devient un test avant d'être corrigé ; la règle est
   commune à toutes les stratégies, Momentum comprise, sans exception ajoutée pour faire passer un
   test. Les lots qui touchent le chemin d'ordre (1a, 1b, 4) ajoutent les mutations ciblées du
   défaut tuées (`docs/LIVRAISON.md`, niveau Testnet).
8. **Permissions — Opus peut, sans revenir** : choisir l'implémentation ; créer des branches,
   pousser, ouvrir et merger des PR sous `docs/LIVRAISON.md` (résultat · risque · preuve ; CI verte ;
   aucune exclusion touchée ; un refus de merge par le classifieur se respecte mot pour mot : la PR
   reste ouverte, nommée dans le rapport, jamais contournée) ; lire le VPS en lecture seule par
   copie ; lancer le produit sur ce Mac ; déposer les captures d'écrans réels dans
   `openinterests-reviews` (poussées sur `main`) ; corriger les défauts ordinaires sans nouvelle
   revue Fable ; faire les choix ordinaires de forme dans la grammaire validée des pages et des
   cartes ; tenir `docs/PILOTAGE.md` à jour à chaque lot et à chaque remise de fichiers.
9. **Permissions — Opus ne peut pas** : pousser sur `main` sans PR ; toucher un fichier réservé au
   chantier unité de temps avant sa remise (§3) ; déployer sur le VPS ou redémarrer un service hors
   d'un checkpoint décidé par Vincent ; activer, désactiver ou archiver une stratégie sur le VPS ;
   modifier le type de l'ordre d'entrée (limite IOC), les limites du trader, le dimensionnement, les
   portes Testnet, la règle du RR ou celle du R ; toute opération Testnet ou Mainnet, clé, secret ou
   capital ; envoyer un message Telegram réel ; ajouter une source externe ; figer une référence
   visible (`VALIDATED.json`, `tests/fixtures/strategies/`, `tests/fixtures/ux/`) avant la validation
   visuelle de Vincent ; changer le périmètre, le budget, le risque ou l'autorité de ce mandat ; une
   PR `deploy/` (aucune n'est prévue ici) se merge après ratification de Vincent seulement.
10. **Escalade anticipée, seuls motifs** : un fait du code qui contredit ce mandat (fichier et ligne
    cités, proposition, attente) ; une remise de fichiers qui ne vient pas alors que la ligne
    d'arrêt du chantier unité de temps est atteinte (2026‑11‑03) ; une forme de remplacement d'un
    ordre déclencheur sur Hyperliquid qui ne permet pas « nouveau accepté avant l'ancien annulé » ;
    un changement de périmètre, de budget, de risque ou d'autorité ; la ligne d'arrêt du §6.
11. **Les seuls checkpoints de Vincent** : la ratification du démarrage ; UX 1, UX 2, UX 3 (§5),
    validations groupées sur les vrais écrans, téléphone puis 1 280 px ; les GO Testnet de
    déploiement des lots 1 et 4. Aucune validation intermédiaire systématique, aucun processus
    nouveau, aucun arbitrage économique demandé. Chaque livraison d'écrans destinés à validation (maquettes ou vrais écrans) porte sa revue de product designer — une **auto‑revue** quand Opus les a construits : les questions auxquelles l'écran répond, une note sur 5 justifiée, ce qui fonctionne et ce qui reste confus, les améliorations prioritaires et leur intérêt concret, sur le parcours entier téléphone et ordinateur — jointe au dossier de captures avant la séance UX, sans checkpoint supplémentaire (`docs/LIVRAISON.md`, « Revue de product designer », décision Vincent 2026‑10‑17).

## 1 · Les définitions qui bornent le code

| Mesure | Définition | Signe | Où |
|---|---|---|---|
| **At the stops** | Somme, sur les positions dont le stop **repose sur Hyperliquid** (lu, jamais celui du plan), de côté × quantité × (stop − entrée). Frais exclus. | Signé : un stop au‑dessus de l'entrée d'un long protège un gain ; la somme peut être positive | Positions (carte et colonne bureau « At the stop ») ; Confirm « At the stops after » = la somme plus ce trade à sa limite et son stop, avec « this trade −$x at its stop » ; feuilles Move stop et Reduce « At the stop after » |
| **To the stop** | Côté × quantité × (stop − prix actuel) : le recul possible depuis maintenant, en $ et en R du risque initial | Négatif tant que le stop est du bon côté du prix | Positions (sous‑ligne et colonne bureau) ; carte de position ; feuilles « To the stop after » |
| **Initial risk** | Quantité initiale × \|entrée − stop initial\| : le dénominateur du R, figé à l'entrée comme aujourd'hui | — | « R history · initial risk » sur la feuille Move stop ; Journal, Performance |

**Élargissement d'un stop (Move stop qui éloigne le stop).** Le contrôle borne la **perte éventuelle
depuis l'entrée au nouveau stop**, selon le sens : perte = max(0, −côté × quantité restante ×
(nouveau stop − entrée)) — zéro tant que le stop reste du bon côté de l'entrée (un long entré à
100, prix 120, stop déplacé de 115 à 110 : le stop protège toujours un gain, perte nulle, déplacement
accepté). Cette perte reste ≤ le risque maximal par trade du Profil, celui que l'ordre a utilisé
(`risk_budget.usd` du plan). Jamais la distance depuis le prix actuel, jamais \|entrée − stop\| en
valeur absolue. Le risque initial du R ne change jamais.

**Une donnée manquante est visible comme telle.** Une position sans stop qui repose n'entre pas dans
« At the stops » : « no stop resting » en ambre, comptée à part (« 1 without a stop »). Une marge par DEX **en cours de lecture** est un placeholder flou ; une **lecture échouée** est un état distinct — en ambre, avec l'heure de la dernière lecture réussie — jamais confondu avec le chargement ni avec $0 (forme exacte à juger en UX 1). La marge après le fill a trois états : vérifiée (« margin ✓ »),
non lue (`margin_checked` avec `holds: null`, relue au cycle suivant, jamais « tient », jamais une
fermeture), fautive (liquidation du mauvais côté : fermeture avec alerte, comme aujourd'hui).

**Trois prix d'un trade, deux mesures d'exécution**, un seul dénominateur (le risque initial), toutes
deux signées « positif = mieux pour le trader » : le **prix du signal** (celui de la recommandation
quand elle a été envoyée, le même que le RR de la liste Telegram), la **limite confirmée**
(`quotes.jsonl`, événement confirmé, `limit_px`), le **fill moyen** (`entry.avg`).
- **Since signal** (l'écart depuis le signal) = côté × quantité × (signal − limite) ÷ risque initial :
  comprend le mouvement du marché avant l'Approve, ne mesure pas la seule qualité d'exécution.
- **Limit → fill** = côté × quantité × (limite − fill) ÷ risque initial : l'amélioration par rapport à
  la limite ; ≥ 0 par construction pour une limite IOC, et le dit.
Exemple : 5,05 AVAX, risque initial $5,00, signal 11,34, limite 11,41, fill 11,38 → Since signal
−$0,35 = −0,07R ; Limit → fill +$0,15 = +0,03R.

**« Thesis »** n'est jamais déduite d'une absence d'événement : le moteur écrit à chaque clôture de
l'unité de la règle, pour chaque trade ouvert, un événement `thesis_checked` (tient / invalide,
clôture, niveau, `close_ms`), dans la fonction qui écrit `thesis_invalid` aujourd'hui ; la page lit le
dernier ; sans clôture depuis le fill : « no close yet » ; bougie illisible : placeholder flou.

## 2 · Les lots, leur contenu minimal, leurs exclusions

**Lot 1a · Fiabilité côté négociant** — phase S1, `momentum_breakout/trader.py`, `margin.py`
- La marge libre lue sur le DEX de l'ordre (`clearinghouseState` avec `dex`) dans `trader._free_margin` ;
  une position HIP‑3 trouvée sur son DEX ; `_margin_holds` : une lecture échouée écrit `margin_checked`
  avec `holds: null · why: not read`, relue au cycle suivant, jamais « tient », jamais une fermeture.
- La vente à la Target **réconciliée avec l'état réel** : reposée quand aucun take‑profit du trade ne
  repose sur Hyperliquid (lu dans `frontendOpenOrders`), que la quantité restante est > 0 et que la
  Target n'a pas été exécutée ; la lecture précède la pose ; au plus un take‑profit par trade ; alerte
  « Target sale not resting · placed again for <qty> at <px> » par le canal d'alertes existant.
- Exclu : tout changement de limite, de levier, de dimensionnement, du type d'ordre.

**Lot 1b · Fiabilité côté Approve/Confirm** — phase S2, `machine/l4/service.py` (`coter`),
`momentum_breakout/web_decide.py`
- La marge libre du devis lue sur le DEX de l'ordre dans `coter` (le refus « the order's figures could
  not be read » reste le comportement sur exception) ; le panneau web nomme la sortie réelle (Target,
  Thesis exit, Time exit, Stop, By you) à la place de « Closed by the stop » ; « stop kept at » dit un
  prix ; le bouton Close disparaît pendant une fermeture par règle.

**Lot 2 · Positions, Journal, Performance — lecture seule** — phase S1, **`momentum_breakout/trades.py`
seul** (les trois pages y sont entièrement construites ; `pages.py` les appelle en une ligne avec le
compte et l'adresse déjà passés ; les lectures nouvelles — stops qui reposent, marge par DEX — se font
dans `trades.py`)
- Positions : carte « At the stops » (§1), carte « Usable » (Hyperliquid, xyz : chiffre, placeholder flou pendant la lecture, état « illisible » distinct ; Long et Short), sous‑ligne « −$x to the stop » ou « no stop resting » en ambre, le PnL % reste
  à droite ; au bureau, les colonnes existantes plus Stop, At the stop, To the stop (balisage
  `<span class="col">` que la feuille attend à 900 px). Jamais « risque total » ni « perte maximale ».
- Journal : motif sur chaque ligne (Target, Stop, Thesis exit, Time exit, By you, marge), version
  (« v1 »), durée (« 3 d », « 5 h ») ; filtre par stratégie en puces, « All » par défaut (D4).
- Performance : par stratégie **et version** ; sous‑ligne « avg xR · worst run −yR · motifs comptés »
  (pire série = la somme la plus négative d'une suite de R consécutifs, en R, jamais en $) ; carte « Execution » en deux lignes, chacune avec son libellé et sa valeur (since signal, limit → fill, nombre de fills) ;
  « Reference · net » reste ce qu'elle est (Momentum ; « — » pour les autres) ; le nombre de trades
  reste à côté de chaque total, sans commentaire.
- Exclu : export, périodes, drawdown en $, lecture de référence des versions du Builder.

**Lot 3 · Carte de position et page du trade clos** — phase S2, `momentum_breakout/trade_view.py`,
`strategies/engine.py` (l'événement), `trades.py`
- « To the stop » ($ et R) ; « Thesis » depuis `thesis_checked` (§1) ; durée en jours et heures ; état
  de la marge sur la ligne Size ; quantité remplie contre planifiée quand elles diffèrent. Graphique,
  Positioning, Conditions **inchangés**.
- Trade clos : Signal, Limit, Fill et les deux mesures (§1). Si le prix du signal n'est pas enregistré
  sur la recommandation aujourd'hui (annexe B), il l'est à partir de ce lot ; les trades antérieurs
  lisent « — ».
- Exclu : excursions.

**Lot 4 · Gestes sur la position et effet au Confirm — chemin d'ordre, GO Testnet** — phase S2,
`trader.py`, `web_decide.py`, `web.py`, `trade_view.py`
- Move stop dans les deux sens (D2) : feuille comme Close (stop qui repose, nouveau stop, « At the stop
  after » signé depuis l'entrée, la perte éventuelle contre le risque maximal du Profil, « To the stop
  after », « R history · initial risk »), Confirm en 60 s ; **le nouveau stop posé et accepté d'abord,
  l'ancien annulé ensuite**, par un chemin qui autorise aussi la baisse (aujourd'hui `_protect` ne
  baisse jamais un stop de long) ; un stop dont la perte éventuelle dépasserait le risque maximal est
  refusé avec sa raison, un stop qui laisse un gain protégé est toujours accepté ; Move Target :
  annulation, lecture « plus au carnet », pose de la nouvelle, le stop protège pendant ce temps,
  jamais deux Target ; Telegram édite le message du trade.
- Reduce : 25 / 50 / 75 %, vente reduce‑only immédiate comme Close ; puis `_protect` redimensionne le
  stop (nouveau d'abord) et la Target est reposée pour la part restante une fois l'ancienne lue disparue.
- Une ligne « At the stops after » à l'Approve et au Confirm (D1).
- Exclu : stop suiveur, breakeven, sorties multiples, ajout à une position, gestes depuis Telegram.

**Lot 5 · Telegram et Markets « Watching »** — phase S2, `recommendations_telegram.py` ; Markets dans
`pages.py` / `ui.py` après la phase B du chantier unité de temps
- Telegram : message « Thesis invalid » écrit depuis l'événement du moteur par le canal d'alertes du
  négociant (`_say`), avec clôture, niveau, heure ; **la fermeture ne dépend jamais du message** (le
  chemin de fermeture lit l'événement, `exit_rules.due`) ; dans la liste d'une clôture, un groupe
  « Watching · changed » seulement quand une configuration a été armée, invalidée ou a expiré ;
  l'état complet vit sur Markets. **Rien dans `deploy/`** : le notificateur reste celui en service
  (Momentum à :40 jusqu'au lot 6 du chantier unité de temps, puis `recommendations_notify`, que ce
  mandat désigne) ; l'unité `recommendations-notify` n'est pas retirée.
- Markets : section « Watching · waiting for the entry » sous les plans négociables, une ligne par
  configuration armée (stratégie, ce qu'on attend, expiration en bougies, invalidation), par open
  interest (D3).
- Exclu : heures calmes, favoris, nouvel état de stratégie, retrait d'unité.

## 2bis · Ajustements ordinaires pour les vrais écrans (auto-revue de product designer)

*Auto-revue des douze planches par Fable, 2026‑10‑17, note 3,5 / 5
(`openinterests-reviews/25-swing-trader-experience/AUTO-REVUE.md`). Pistes retenues par Vincent le même jour,
à construire dans les lots ci‑dessus et à présenter aux séances UX déjà prévues ; aucun cycle de cadrage ni
checkpoint nouveau. Changements de forme : ni le plan, ni le budget, ni les exclusions ne bougent.*

| Piste | Lot | Séance |
|---|---|---|
| La carte de position et ses protections **avant le graphique** ; Move stop, Reduce et Close accessibles sans défiler, au téléphone comme au bureau | 3 (et 4 pour les boutons) | UX 2 |
| Les feuilles de confirmation **conservent « after »** (« At the stop after », « To the stop after ») pour distinguer l'état actuel du résultat envisagé ; les mêmes mots entre la page et les feuilles | 4 | UX 2 |
| La carte **Execution en deux lignes**, chacune avec son libellé et sa valeur | 2 | UX 1 |
| **Thesis** présente clairement la règle, son unité et la clôture vérifiée (valeur, niveau, heure), au lieu d'une ligne compacte | 3 | UX 2 |
| Une **marge illisible** se distingue d'un chargement en cours (§1) | 2, 3 | UX 1, UX 2 |

## 3 · Deux chantiers en parallèle : fichiers, propriétaires, remise

**Phase S1 — exécutable dès la ratification**, sans aucun fichier du chantier unité de temps :

| Lot | Fichiers (sous `src/openinterests/research/`) | Propriétaire |
|---|---|---|
| 1a | `momentum_breakout/trader.py`, `momentum_breakout/margin.py`, leurs tests | swing |
| 2 | `momentum_breakout/trades.py`, ses tests, fixtures de pages (`tests/fixtures/ux/` après UX 1 seulement) | swing |

Si le chantier unité de temps a besoin d'une ligne dans `trader.py` (contrôle avant envoi de son L5),
elle est séquencée après la PR du lot 1a ou portée dans cette PR ; un seul propriétaire.

**Fichiers réservés au chantier unité de temps** (un seul propriétaire ; le swing n'y ouvre aucune
branche avant la remise) :

| Fichier | Réservé par | Le swing y attend | Remise |
|---|---|---|---|
| `strategies/engine.py` | L5 moteur horaire (L1 déjà mergé) | `thesis_checked` (lot 3) | L5 mergé |
| **Parcours Approve / Confirm** : `momentum_breakout/trade_view.py`, `web_decide.py`, `web.py`, `machine/l4/service.py`, `momentum_breakout/quotes.py`, `entry_rr.py`, `activations.py`, `machine/l4/approved_order.py`, `recommendations_telegram.py` | L5 (contrôle avant envoi, « Not takeable · setup invalidated ») et L7 (page Trade, carte Telegram, Next scan, fixtures) | lots 1b, 3, 4, 5 | L7 mergé |
| **`pages.py`**, `ui.py` | L7 (Markets, Next scan) | section Watching (lot 5) ; rien pour le lot 2 | L7 mergé, et la phase B livrée pour Watching |
| `deploy/` | L6 (notificateur, timers, registre) | rien | — |

**Condition de reprise de la phase S2.** Un fichier est remis quand (a) les lots du chantier unité de
temps qui le touchent sont mergés sur `main`, (b) aucune branche de ce chantier n'y est ouverte, et
(c) `docs/PILOTAGE.md` §2 le dit (« fichiers remis le <date> : … »), ligne tenue par le constructeur du
chantier unité de temps au merge de son L5 puis de son L7. Dès la remise, la phase S2 reprend dans
l'ordre 1b → 3 → 4 → 5, **sans attendre le checkpoint B ni la phase C** ; seule la section Watching de
Markets attend la phase B. Si un seul constructeur tient les deux chantiers, la remise est sa propre
ligne de PILOTAGE au merge de L7, et il enchaîne.

## 4 · Ordre, preuves, checkpoints

| Lot | Phase | Dépend de | Preuve (tests qui tombent sans le changement) | Checkpoint |
|---|---|---|---|---|
| 1a | S1 | — | marge lue sur le DEX de l'ordre ; lecture échouée ≠ « tient », ≠ faute, aucune fermeture, `holds: null` écrit ; Target reposée seulement quand aucune ne repose, une seule, jamais après exécution ; mutations ciblées | GO Testnet de déploiement |
| 2 | S1 | — | la somme égale la somme signée des positions dont le stop repose ; une position sans stop comptée à part ; marge illisible = placeholder ; motifs, versions, pire série, deux moyennes d'exécution signées sur un long et un short de fixture | **UX 1** (vrais écrans Positions, Journal, Performance) |
| 1b | S2 | remise L7 | marge du devis sur le DEX de l'ordre ; mots du panneau exacts sur fixtures | avec le lot 4 |
| 3 | S2 | remise L5 et L7 ; 2 | `thesis_checked` écrit à chaque clôture ; « holds » impossible sans événement ; « To the stop » = quantité restante × distance ; signes des deux mesures | **UX 2** |
| 4 | S2 | 1a, 1b, 3 | nouveau stop accepté avant l'annulation envoyée, dans les deux sens ; élargissement refusé sur la perte éventuelle depuis l'entrée, accepté quand un gain reste protégé ; R inchangé ; Target jamais doublée ; mutations ciblées | **UX 2** puis GO Testnet |
| 5 | S2 | remise L7 (Telegram) ; phase B (Markets) | fermeture exécutée avec un envoi Telegram en échec ; « changed » émis une fois, rien quand rien ne change ; lignes Watching égales à l'état armé | **UX 3** |

Les trois séances UX sont des validations groupées de Vincent sur les vrais écrans, téléphone puis
1 280 px ; aucune référence visible n'est figée avant. Les GO Testnet décident le déploiement des lots
qui touchent le chemin d'ordre ; aucun déploiement sans GO explicite de Vincent.

## 5 · Checkpoints de Vincent, et rien d'autre

Ratification du démarrage (porte D1 – D5) · UX 1 (lot 2) · UX 2 (lots 3 et 4) · UX 3 (lot 5) · GO
Testnet de déploiement des lots 1 et 4. Le sort de l'unité vide `recommendations-notify` et toute PR
`deploy/` appartiennent au chantier unité de temps.

## 6 · Budget, ligne d'arrêt, coût récurrent

| Lot | Lignes (tests compris) | PR | Jours |
|---|---|---|---|
| 1a + 1b fiabilité | 300 – 400 | 2 – 3 | 1 – 2 |
| 2 Positions, Journal, Performance | 650 – 900 | 4 – 5 | 2 – 3 |
| 3 carte de position, trade clos | 400 – 550 | 3 | 2 |
| 4 gestes et Confirm | 900 – 1 200 | 5 – 6 | 3 – 4 |
| 5 Telegram, Markets Watching | 300 – 450 | 2 – 3 | 1 – 2 |
| **Total** | **2 550 – 3 500** | **16 – 20** | **9 – 13** |

Cible 300 lignes par PR, refus à 450. **Marge 1,5× : 14 – 20 jours de construction swing**, comptés à
partir du premier commit du lot 1a, hors jours passés sur le chantier unité de temps ; **ligne d'arrêt
au jour 20** : un arrêt et un rapport, jamais une licence. Si la remise de L7 n'est pas intervenue au
2026‑11‑03 (ligne d'arrêt du chantier unité de temps), rapport à Vincent avec la phase S1 livrée.
Coût récurrent : aucune source nouvelle ; une lecture `clearinghouseState` par DEX par minute pour
Positions ; une ligne d'événement par trade ouvert et par clôture de son unité. Aucun coût nouveau.

## 7 · Critères de réussite observables

1. « At the stops » égale, à la minute, la somme signée côté × quantité × (stop − entrée) des positions
   dont le stop repose sur Hyperliquid ; une position sans stop qui repose est comptée à part et nommée ;
   « Usable » égale `withdrawable` par DEX, ou un placeholder quand la lecture a échoué, jamais $0.
2. Un ordre `xyz:` est refusé pour marge insuffisante sur le DEX `xyz` ; une lecture impossible refuse le
   Confirm et, après le fill, écrit « not read » sans fermer ni dire « tient » (test sur les trois états).
3. Une vente à la Target annulée à la main sur Testnet est reposée dans la minute, une seule, avec une
   alerte ; une Target exécutée n'est jamais reposée.
4. Une thèse invalide produit la fermeture par l'événement du moteur, y compris quand l'envoi Telegram
   échoue ; la page lit « invalid » avec la clôture, le niveau et l'heure ; « holds » ne s'affiche qu'avec
   un événement `thesis_checked` daté.
5. Un Move stop dans l'un ou l'autre sens ne laisse jamais un instant sans stop qui repose ; le R de la
   position et du Journal reste sur le stop initial ; « To the stop » change.
6. Un élargissement dont la perte éventuelle depuis l'entrée dépasse le risque maximal du Profil est
   refusé avec sa raison ; un élargissement qui reste dessous, ou qui laisse un gain protégé, est accepté
   (test : long entré à 100, prix 120, stop de 115 à 110 → accepté, perte nulle).
7. Chaque ligne du Journal porte motif, version, durée ; Performance montre par version R moyen, pire
   série, motifs ; « Execution » égale les deux moyennes signées, sur un long et un short de fixture.
8. Markets liste exactement les configurations armées du moteur ; la liste Telegram d'une clôture ne porte
   « Watching » que si une configuration a changé.
9. Le test UX de Vincent, inchangé : repérer sans aide ce qu'on attend, ce qu'on risque, ce qui a changé
   et ce qui a rapporté.

## Annexe A — faits vérifiés (`main` aa4215b3, recontrôlés sur d69705c9 ; chemins sous `src/openinterests/research/`)

- Marge : `momentum_breakout/trader.py:586-588` (`_free_margin`, DEX principal) ; `machine/l4/service.py:381-388`
  (`coter` : compte principal ; toute exception → « the order's figures could not be read ») ;
  `_margin_holds` `trader.py:610-631` : exception → `return True`, rien écrit.
- Protections : `trader.py:815-850` (`_protect` : nouveau posé et accepté, puis l'ancien annulé ; un stop
  de long « convient » s'il n'est pas plus bas → jamais baissé) ; `trader.py:880-885` (`_target_sale` :
  aucune repose dès qu'un take‑profit existe au journal, clos compris) ; `trader.py:859-870` (`_cancel`) ;
  `machine/hl_transport.py:362-380` (stop = déclencheur `isMarket` reduce‑only ; Target = limite `Gtc`
  reduce‑only) ; `machine/execution.py:815-840`.
- Thèse : `strategies/engine.py:604-633` (`watch` : première clôture au‑delà du niveau → `thesis_invalid`
  avec `close_ms`, `close`, `level` ; rien d'écrit quand la thèse tient) ; `exit_rules.py:87-99` (`due`) ;
  `trader.py:1006-1035` (`_close_asked`, `_rule_due`).
- Pages : `momentum_breakout/trades.py:144` (`positions_body`), `:236` (`journal_body`), `:296-302`
  (`performance_body`, `performance_net`) ; `pages.py:940-948` n'appelle que `trades.pages(...)` avec
  compte et adresse ; au bureau la feuille masque `.row .sub`/`.row .end` à 900 px et lit les
  `<span class="col">`. Risque caché `trade_view.py:409` (`data-risk`).
- Panneau web : `web_decide.py:618-622` (« Closed by the stop » pour toute sortie non manuelle hors stop
  suiveur) ; `:635-640` (« stop kept at {left} » = quantité).
- Cotation : `momentum_breakout/quotes.py:85-96` (`limit_px`, `qty`, `risk_usd`, `risk_budget_usd`),
  `:97-129` (`sendable`), `machine/l4/approved_order.py:57` (limite `Ioc`) ; `trader.py:576-584` (`sent` :
  `ask`, `limit_px`) ; `testnet.py:519-520` (`ask`, `limit` gardés sans lecteur).
- Telegram : `scripts/machine/recommendations_notify.py` (vide) ; mandat unité de temps, ligne 453 :
  « toute recommandation passe par `recommendations_notify` » après son L6.
- R figé : `web.py:71-74`, `testnet.py:346-356`, `trader.py:939`.

## Annexe B — non vérifié

Le VPS et les données de production ; si la recommandation enregistre le prix du signal quand elle est
envoyée (la liste le lit à l'envoi, `list_rr`) ; la forme exacte du remplacement d'un ordre déclencheur
sur Hyperliquid (à prouver sur Testnet au lot 4) ; les fichiers que le L5 du chantier unité de temps
touchera réellement (le mandat n'en nomme que `pages.py` parmi les fichiers partagés) — d'où la
réservation large du parcours Approve / Confirm.
