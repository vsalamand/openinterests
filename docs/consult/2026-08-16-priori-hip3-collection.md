# Question aux sièges — collecte horaire OI/funding, extension HIP-3,
# pour un consommateur externe (projet Priori)

**Statut : QUESTION posée AVANT toute proposition (clause du 2026-08-15,
Vincent). Aucun plan n'est joint. Aucun code n'est écrit.
MARQUEUR: priori-hip3-collection-v1**

Un projet distinct de Vincent, Priori, a envoyé une demande de feature à
OpenInterests : une collecte horaire d'open interest et de funding sur
Hyperliquid, élargie aux marchés HIP-3 (equities/commodities/forex
tokenisés par des builders tiers), pour construire un signal qui a
besoin d'un historique permanent. Avant de concevoir quoi que ce soit,
la question du périmètre et de l'architecture va aux sièges — pas à moi.

---

## 1. La demande, telle que reçue

Priori a besoin d'un signal `s_flow` (z-score de %ΔOI(24h) croisé au
signe de Δprix). L'API Hyperliquid ne sert que l'OI instantané ; la
variation ne s'observe qu'en accumulant des relevés. Chaque jour sans
collecte est un jour d'historique perdu — le signal a besoin de 30 à 60
jours de fenêtre pour exister.

Concrètement, la demande est : un job horaire qui (1) appelle
`perpDexs` pour obtenir dynamiquement la liste courante des dex (10
entrées au 16 août, dont le natif `null` — cette liste change, HIP-3
est permissionless), (2) pour chaque dex, appelle `metaAndAssetCtxs`
avec le paramètre `dex`, (3) écrit une ligne append-only par marché,
sans filtrage, avec openInterest (brut ET converti en notionnel via
markPx), markPx/midPx/oraclePx/prevDayPx, funding (taux horaire),
dayNtlVlm/dayBaseVlm, impactPxs, maxLeverage, szDecimals. Volume estimé
: ~350 marchés × 24/jour ≈ 8400 lignes/jour, quelques centaines de Mo
par an. Explicitement exclu de la demande : tout calcul de signal,
tout filtrage de marché à la collecte.

## 2. Ce qui existe déjà dans OpenInterests — les faits, mesurés

**Un job très proche existe : `deploy/hlpos_cron.py` +
`src/openinterests/intraday/hlpos.py`.** Toutes les 5 minutes, il
boucle sur des dex et appelle `metaAndAssetCtxs` par dex (natif
inclus), apparie par nom (jamais par index — un incident vécu), et
journalise en JSONL, un fichier par marché (`data/hlpos_{book}.jsonl`).
Trois écarts précis avec la demande :

- **Rétention bornée à 14 jours, par construction**
  (`hlpos.py:TTL_S = 14 * 86400`, avec `prune()` appelé à chaque
  écriture). Ce choix est déclaré explicite dans le fichier : le job
  sert des détecteurs qui ne relisent jamais plus d'un jour ou deux en
  arrière. Priori a besoin de l'inverse : rétention permanente,
  jamais purgée.
- **Périmètre : une liste de 6 books déclarée à la main**
  (`instruments.py: VENUE_OF`, dérivée de `ASSET_CLASS`), pas une
  découverte dynamique via `perpDexs` (aucun appel à `perpDexs`
  n'existe nulle part dans le code aujourd'hui). Un book non déclaré
  est silencieusement ignoré — c'est voulu.
- **Champs limités à OI + funding** (`hlpos.pair_by_name`), rien sur
  le prix, le volume, le levier.

**Le principe qui gouverne `instruments.py` va dans le sens opposé de
la demande.** Ce fichier porte une décision du 13 août 2026 : chaque
instrument est classé À LA MAIN, jamais deviné par le nom — parce
qu'une classification automatique avait mal trié plusieurs marchés
(FARTCOIN classé RWA par une regex sur "COIN", etc.). « Déclaré, jamais
deviné » est le principe. « Aucune liste figée, tout collecter » est
la demande de Priori. Les deux ne se contredisent pas forcément — une
collecte brute n'a pas besoin de classifier — mais rien dans le code
actuel ne sépare proprement ces deux responsabilités.

**Un pattern de journal permanent existe ailleurs, mais à une autre
cadence et un autre périmètre.** `data/market_history.jsonl`
(`scripts/daily_brief.py:_append_market_history`) archive un
fingerprint par jour, jamais purgé — le bon modèle de rétention, mais
quotidien (pas horaire) et scopé à l'état des marchés déjà suivis par
le brief (BTC/ETH), pas une découverte de tout l'univers Hyperliquid.

**Aucun mécanisme de collecte plus fréquent que le quotidien n'existe
en dehors de `hlpos_cron.py`** (cadence 5 min) et `run-scan.sh`
(cadence 5 min également). Rien à l'heure pile aujourd'hui.

## 3. Ce que je ne tranche pas moi-même

Priori dépend d'OpenInterests pour cette collecte — c'est un nouveau
consommateur externe de l'infrastructure de ce projet, pas un lecteur
ni le trading agent. Et le principe « ce que le système regarde est la
décision de Vincent » (clause du 2026-08-13) s'applique directement au
périmètre demandé (tous les marchés HIP-3, sans filtrage).

## 4. Les questions, par siège

**CTO — modes de défaillance silencieux, dette opérationnelle.**

1. Faut-il un job entièrement séparé (nouveau script, nouveau cron,
   nouveau journal), ou une extension de `hlpos_cron.py` à condition de
   découpler la rétention (permanente vs 14 jours) et le périmètre
   (dynamique via `perpDexs` vs déclaré) ? Quel est le risque de
   coupler dans un seul mécanisme un besoin temps réel à courte fenêtre
   (les détecteurs actuels) et une archive permanente ?
2. Passer de 6 books déclarés à ~350 marchés dynamiques change l'ordre
   de grandeur des appels API (10 appels/cycle au lieu de ~6, mais
   chaque appel `xyz` sert déjà 114 marchés d'un coup) et du volume
   disque. Le garde-fou explicite de `hlpos_cron.py` — timeout 8s
   explicite, séparé du WAL parce qu'un appel LENT (pas seulement en
   échec) bloquerait le repli critique — s'applique-t-il tel quel à un
   job élargi, ou faut-il autre chose ?
3. Le principe « déclaré, jamais deviné » (2026-08-13) protège contre
   une erreur de classification. Une collecte brute, sans classification,
   ne recrée pas ce risque en soi — mais peut-elle vivre dans le même
   fichier/module que la table déclarée sans un jour s'y mélanger, ou
   faut-il une séparation stricte (fichier séparé qui ne touche jamais
   `instruments.py`) ?
4. Où ce nouveau journal doit-il vivre pour respecter les conventions du
   projet (DATA_KEEP, `health_check.py` JOURNALS, gitignore) et quel est
   le coût opérationnel réel — disque, CPU cron, appels API — sur un VPS
   de 961 Mo qui tourne déjà plusieurs jobs ?

**CPO — coût du temps, ce qu'un arbitrage coûte au produit.**

5. Priori n'est pas un lecteur d'OpenInterests, c'est un projet
   distinct qui demande à consommer l'infrastructure de collecte de
   celui-ci. Est-ce dans le périmètre produit d'OpenInterests de
   construire et faire tourner cette collecte pour un tiers, ou est-ce
   un service d'infrastructure séparé (même s'il réutilise le code et
   les patterns d'ici) ?
6. L'urgence de Priori est réelle et non fabriquée (donnée non
   rattrapable, un mois de retard = un mois d'historique perdu). Quel
   est le bon arbitrage entre trancher proprement (retarder de
   quelques jours pour bien concevoir rétention/périmètre) et démarrer
   vite avec un scope minimal quitte à l'élargir ensuite ?

**Risk — intégrité de la mesure, dérive adaptative.**

7. Ce nouveau journal ne nourrit aucune carte, aucun détecteur, aucune
   mesure du système actuel — c'est une collecte brute pour un
   consommateur externe. Faut-il l'écrire explicitement : cette donnée
   ne doit jamais devenir l'entrée d'un détecteur OpenInterests sans
   repasser par les garde-fous existants (protocole figé avant test,
   pré-enregistrement) ? Ou est-ce hors sujet pour ce ticket ?

**À tous les sièges.**

8. Qu'est-ce que je n'ai pas vu ?
9. Ce que je ne demande PAS : le schéma exact, les noms de fichiers, la
   conception technique — ça viendra après, une fois la question de
   principe tranchée. Je demande le go/no-go, et les garde-fous non
   négociables si c'est un go.
