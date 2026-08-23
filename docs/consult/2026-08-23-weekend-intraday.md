# Question aux sièges CPO et Risk — le garde week-end du labo intraday
# est GLOBAL alors que la raison qui le justifie est PAR FAMILLE.
# Faut-il l'ouvrir, et si oui pour quelles familles et sous quelle forme ?

**Statut : QUESTION posée avant toute proposition (clause du
2026-08-15). Marqueur de version : weekend-intraday-v1.**

Vincent, 2026-08-23 : *« Peut-on changer la règle pour inclure les
week-ends dans le produit intraday ? »* Aucune proposition n'est écrite
avant vos réponses. Vincent arbitre ensuite.

## 1. Les faits — mesurés sur le VPS le 2026-08-23, pas supposés

1. **Le tape du week-end est bien plus mince, et le facteur est
   connu.** Sur 16 418 bougies 5m BTC du cache de production :
   semaine = volume médian 39,23 et range médian 70,3 $ ;
   week-end = volume médian 17,74 et range médian 30,0 $.
   Soit **0,45× le volume et 0,43× le range**. La règle de Vincent du
   2026-08-02 (« weekend tape is thin ») est empiriquement confirmée,
   avec un facteur ~2,3×.

2. **Il n'existe AUCUNE donnée sur la performance d'un setup intraday
   émis le week-end**, parce qu'aucun n'a jamais été émis. Les cartes
   dont la RÉSOLUTION tombe un week-end existent (7 dans `cards.jsonl`,
   4 dans `filtered_cards.jsonl`, avec R) mais elles ont été ÉMISES en
   semaine : elles mesurent « une position ouverte se résout le
   week-end », pas « le labo trouve un setup le week-end ». N=7 et N=4
   sont sous le SLICE_MIN=8 du projet, et la population n'est pas
   celle de la question. Aucune conclusion n'en est tirée ici.

3. **Le garde n'est pas une préférence de lecteur dans le labo, il est
   structurel** — et c'est écrit dans le code (`session.py:203`) :
   *« a weekend 13:30-14:30 is not an NYSE first hour and would deflate
   the reference »*. `day_state` calcule Asia / London / Initial
   Balance ; la médiane d'IB sur 20 jours filtre déjà explicitement les
   jours de semaine. `context.py:22` saute les non-jours-de-semaine
   pour toute la construction du contexte.

4. **La donnée du week-end est DÉJÀ utilisée ; c'est la SESSION qui est
   exclue.** `day_state` prend les jours calendaires — le jour
   précédent d'un lundi est le dimanche, et BTC le cote (corrigé en
   code-review le 2026-08-09). L'archive smart-money HL tourne 24/7
   (capture-or-lose). Le prix du week-end n'a jamais été jeté.

5. **Les huit familles se séparent nettement en deux groupes.** Cinq
   dépendent de la structure de session : T1 sweep-reclaim, T2
   absorption (niveaux figés du jour précédent : PDH/PDL/VAH/VAL), T3
   capitulation, T4 pullback, T5 liq sweep. **Trois n'en dépendent
   pas** — ce sont des familles de flux et de positionnement pur :
   - **T6** : delta taker cumulé contre open interest qui BAISSE ;
   - **T7** : funding au percentile + OI croissant plus vite que le
     prix — **et le funding se paie toutes les 8 h, 7 jours sur 7** ;
   - **T8** : compression entre deux clusters de liquidation
     Hyperliquid OBSERVÉS — clusters qui existent le week-end,
     puisque l'archive HL tourne déjà 24/7.

6. **Et un effet de bord non voulu, mesurable dans le code.**
   `intraday_scan.in_window` applique le garde jour-de-semaine AVANT la
   fenêtre de funding :

   ```python
   def in_window(now_ts):
       if not S.is_weekday(S.day_of(now_ts)) \
               and not S.is_weekday(S.day_of(now_ts + 1200)):
           return False                    # <- le garde tombe d'abord
       t = now_ts % S.DAY_S
       return (7*3600 <= t < 21*3600) or t >= 85200 or t < 2400
   ```

   La fenêtre 23:40-00:40 existe pour l'événement de funding de 00:00
   UTC. Elle est donc **fermée le samedi et le dimanche**, pour une
   raison — l'absence d'ouverture NY — qui ne la concerne pas.
   `funding_fade` était le SEUL survivant du round 2.1
   (+0,23-0,30R OOS, n=20, fuite impossible par construction). Il perd
   deux jours sur sept de fenêtre d'observation par effet de bord.

7. **Contexte de coût et de cadence.** Le labo tourne à $0 par
   construction (aucun LLM). Le brief lecteur Day Trade est en shadow
   zéro depuis le 2026-08-16 : il ne publie ni ne génère, donc la
   question du week-end ne devient concrète pour LUI qu'à la sortie du
   shadow. Le N est le goulot d'étranglement reconnu de tout le
   projet ; la barre de persistance demande 3 lectures dominicales
   consécutives OU N≥16 par bras.

## 2. Ce que je vous demande — et ce que je ne vous demande pas

Je ne vous demande PAS de noter un plan : il n'y en a pas encore. Je
vous demande de me dire si la question est bien posée, et ce que je ne
vois pas.

**Au siège CPO** (valeur, périmètre, et ce qu'un arbitrage COÛTE au
produit — rappel de votre brief permanent : le temps est l'actif le
plus précieux, et toute recommandation d'ATTENDRE doit chiffrer ce que
l'attente coûte, pas seulement ce qu'elle protège) :

- **Q1.** Ouvrir le week-end aux trois familles de flux (T6/T7/T8)
  ajoute ~28 % de fenêtre d'observation à coût monétaire nul, sur les
  familles issues du premier cycle de découverte complet. Contre :
  un tape 2,3× plus mince, donc des signaux probablement plus rares et
  plus bruités. Est-ce que ça vaut le coup, et à quoi mesure-t-on que
  non ?
- **Q2.** La correction de l'effet de bord funding (point 6) est-elle
  séparable du reste — un défaut à corriger tout de suite, ou une
  décision produit à grouper avec le reste ?

**Au siège Risk** (intégrité de la mesure, dérive adaptative) :

- **Q3.** Émettre le week-end change la POPULATION d'émission. Faut-il
  (a) un bump de version de ruleset avec changelog daté, les cartes
  week-end entrant dans le même compte ; (b) un bras témoin séparé,
  journalisé mais jamais mis en commun, jusqu'à un N lisible ; ou
  (c) autre chose ? Le projet a une doctrine de témoin gratuit
  (2026-08-11 : à capital nul, l'erreur coûteuse est le faux négatif)
  qui semble pointer vers (b) — mais je préfère vous le demander
  plutôt que de me répondre moi-même.
- **Q4.** Un tape 2,3× plus mince rend-il les R du week-end
  COMPARABLES à ceux de la semaine, ou faut-il les traiter comme un
  régime distinct (stratification obligatoire, jamais de moyenne
  commune) ? La friction est-elle la même sur un carnet plus mince ?
- **Q5.** Y a-t-il un risque que j'ouvre le week-end, que le N grossisse
  vite, et que cette croissance masque un signal faible en semaine —
  autrement dit, la question du dénominateur du 2026-08-15, une
  troisième fois ?

**À tous les deux, la même question ouverte** : qu'est-ce que je n'ai
pas vu ? Le siège ChatGPT du 2026-08-14 a dû proposer de lui-même
« le problème racine est la gouvernance d'évolution » sous un titre
« ce que vous n'avez pas vu », parce que rien dans le format ne
l'invitait. Le titre existe ici pour ça.

## 3. Ce qui n'est PAS en jeu dans ce round

- Le brief lecteur Day Trade : en shadow zéro, question repoussée à la
  sortie du shadow.
- Les cinq familles de session (T1-T5) : elles ne peuvent pas tourner
  le week-end, la structure sur laquelle elles reposent n'existe pas.
  Ce n'est pas un arbitrage, c'est une impossibilité.
- Tout seuil qui REFUSE quelque chose : c'est l'arbitrage de Vincent
  (clause du 2026-08-12), jamais le vôtre ni le mien.
