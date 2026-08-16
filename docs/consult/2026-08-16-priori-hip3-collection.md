# Question aux sièges — deux demandes du projet Priori : collecte
# horaire OI/funding (HIP-3) et six signaux normalisés dérivés

**Statut : QUESTION posée AVANT toute proposition (clause du 2026-08-15,
Vincent). Aucun plan n'est joint. Aucun code n'est écrit.
MARQUEUR: priori-features-1-2-v1**

Un projet distinct de Vincent, Priori, a envoyé DEUX demandes de feature
à OpenInterests, la seconde dépendant de la première. Elles partagent
une question d'architecture commune (comment un consommateur externe
lit les données d'OpenInterests) — traitées dans un seul round plutôt
que deux, sur validation de Vincent.

**Feature 1** : une collecte horaire d'open interest et de funding sur
Hyperliquid, élargie aux marchés HIP-3 (equities/commodities/forex
tokenisés par des builders tiers), pour construire un signal qui a
besoin d'un historique permanent.

**Feature 2** : à partir de cette collecte (et d'autres données déjà
détenues par OpenInterests), calculer et exposer six signaux normalisés
en z-score par actif et par jour, qui nourrissent une décision
d'allocation de capital dans le vault on-chain de Priori.

Avant de concevoir quoi que ce soit, la question du périmètre et de
l'architecture va aux sièges — pas à moi.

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

---

## 5. Feature 2 — six signaux normalisés (dépend de la feature 1)

Priori veut qu'OpenInterests calcule, pour chaque actif et chaque jour,
six signaux z-score bornés (momentum, flux d'OI, funding/premium,
Coinbase premium, skew d'options, un signal discret alimenté par un
LLM côté Priori), agrégés en un rendement attendu `E[r]` en points de
base sur 20 jours, qui pilote directement une décision d'allocation de
capital dans le vault on-chain de Priori. Chaque ligne doit porter un
hash des entrées et une version de ruleset, pour qu'un tiers puisse
recalculer `E[r]` et vérifier le chiffre.

Le document demandait explicitement un inventaire avant toute
proposition — fait, sans coder de solution. Les faits, mesurés :

**Existe déjà, archivé en continu dans `data/market_history.jsonl`** :
prix quotidien par actif (`spot`, reconstructible ligne à ligne) ; IV et
skew 25-delta (front/30j) depuis Deribit (`data/compute/options.py`) ;
Coinbase premium (`coinbase_premium_pct`, `data/compute/flow.py:71`) ;
OI horaire via `hlpos_cron.py` (14 jours, périmètre couvert par la
feature 1) et OI quotidien permanent via `market_history.jsonl`.
Autrement dit : les deux inconnues que le document de Priori identifiait
comme décisives pour le périmètre (options, Coinbase premium) existent
déjà, ce qui change la lecture du scénario dégradé à 4 slots de leur
§10 — sous réserve de `s_flow`, bloqué sur les 90 jours d'historique OI
de la feature 1.

**N'existe pas** : volatilité réalisée de prix (aucun calcul nulle
part) ; momentum/rendement glissant générique (rien au-delà d'une
distance au plus haut/bas 7j/20j) ; fonction de z-score générique et
partagée (chaque métrique existante — percentile funding, percentile
OI, z stablecoins — a sa propre implémentation, non réutilisée) ;
historique du champ `premium` Hyperliquid (seul `funding` brut est
capté aujourd'hui — `premium` n'existe nulle part, alors que la demande
l'exige explicitement pour être comparable entre dex).

**N'existe pas non plus, et c'est commun aux deux features** : aucun
mode d'exposition en lecture pour un tiers. Aucune API, aucune base de
données interrogeable. Tout est en fichiers JSONL locaux au VPS, lus
uniquement par le pipeline lui-même ; le dashboard sert du HTML déjà
rendu, jamais de données brutes. Répondre à la demande de Priori — quel
que soit le format retenu — crée une surface qui n'existe pas
aujourd'hui : quelqu'un d'extérieur au VPS doit pouvoir lire un flux
qu'OpenInterests produit.

## 6. Les questions pour la feature 2, par siège

**CTO — modes de défaillance silencieux, dette opérationnelle.**

10. Comment un consommateur externe (Priori) doit-il lire ce que produit
    OpenInterests — fichier exposé, endpoint, base de données ? Quelles
    sont les implications de sécurité (le journal actuel est privé,
    protégé par l'authentification basique du dashboard ; CLAUDE.md
    pose « journal privé pendant la calibration ») d'ouvrir un accès en
    lecture à un tiers ?
11. Priori cite la règle du projet « une mesure dérivée réimporte
    toujours la fonction de production, elle ne la réimplémente
    jamais » pour justifier que ce calcul vive côté OpenInterests. La
    règle existe pour les cartes/le resolver, en interne. S'applique-t-
    elle à l'identique quand le consommateur est un système EXTERNE, ou
    est-ce une catégorie différente (contrat d'interface versionné,
    plutôt qu'un import direct de fonction) ?
12. Aucune fonction de z-score générique n'existe (A4). En construire
    une pour ce besoin — qui pourrait aussi remplacer les trois
    implémentations bespoke actuelles (percentile funding, percentile
    OI, z stablecoins) — est-ce souhaitable maintenant, ou un risque de
    élargir le chantier au-delà de ce qui est demandé ?

**CPO — coût du temps, ce qu'un arbitrage coûte au produit.**

13. La feature 1 collecte des données brutes ; la feature 2 calcule un
    rendement attendu qui pilote directement une allocation de capital
    chez un tiers. C'est un engagement plus lourd que « fournir un
    journal » — une erreur de calcul ou une divergence de version a un
    impact direct sur l'argent alloué par Priori. Est-ce toujours dans
    le périmètre produit d'OpenInterests, aux mêmes conditions que la
    feature 1, ou cela change-t-il la nature de l'arbitrage ?
14. `s_evt` (le signal discret) est câblé côté Priori, pas
    OpenInterests — donc aucun appel LLM n'est demandé ici. Le reste de
    la feature 2 est déterministe. Confirmer qu'il n'y a pas de coût
    modèle caché dans cette demande, seulement du calcul et du stockage.

**Risk — intégrité de la mesure, dérive adaptative, versioning.**

15. `inputs_hash` et `ruleset_version` sont la garantie de
    reproductibilité que Priori demande. Le projet a déjà une doctrine
    de versioning (ruleset des cartes, cohortes par
    `lexicon_version`/`model_id`). Le même mécanisme suffit-il pour
    versionner des paramètres figés (β, fenêtres, bornes) qui ne
    doivent JAMAIS être retouchés après observation des résultats, ou
    faut-il un registre séparé, plus strict ?
16. Le document assume `β négatif = résultat à enregistrer, pas un bug`
    pour `s_flow`. Est-ce cohérent avec la doctrine du projet sur la
    différence entre reparamétrage interdit et re-mesure autorisée sur
    défaut démontré (docs/RESEARCH-INTEGRITY.md), ou une zone grise à
    clarifier avant d'écrire le premier chiffre ?

**À tous les sièges.**

17. Qu'est-ce que je n'ai pas vu, spécifiquement sur la feature 2 ?
18. Ce que je ne demande PAS : le schéma des six formules, leur code —
    la spec de Priori est déjà pré-enregistrée et figée de leur côté ;
    je demande le go/no-go sur le PRINCIPE (calculer et exposer ceci
    pour un tiers) et le mode d'exposition, pas la formule.
