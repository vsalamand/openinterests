# L'architecture du collecteur de flux — trouver la meilleure, pas défendre la mienne

## Le besoin

Six des treize instruments du labo vivent sur **Hyperliquid**, dont les
bougies ne portent **aucun split acheteur/vendeur**. Sans ce split, cinq
des huit familles de détection ne tournent pas sur eux — c'est-à-dire
l'essentiel de ce que l'ajout d'instruments nous a acheté.

Le flux doit être reconstruit trade par trade et agrégé en buckets de
5 minutes, en continu, sur une VPS de 961 Mo, en Python, sans capital
engagé.

## Ce que la doc du vendeur dit (lue, pas devinée)

- **WebSocket** : `wss://api.hyperliquid.xyz/ws`, souscription
  `{"method":"subscribe","subscription":{"type":"trades","coin":"..."}}`.
  C'est le **chemin documenté** pour le flux de trades.
- **REST** : `recentTrades` est un instantané **plafonné en dur à 10
  trades** — `n=500`, `limit=500`, `startTime` renvoient tous les mêmes
  10, couvrant ~1 seconde de tape. Il n'existe **aucun endpoint REST
  historique** pour les trades.
- Cadences mesurées (médiane, trades par bougie 5m) : BTC 1444 ·
  HYPE 970 · SILVER 340 · XYZ100 297 · BRENTOIL 286 · SP500 225 ·
  GOLD 137.

## Ce que j'ai construit, et ses quatre faiblesses

Un **sondage REST** dans une boucle bornée à 280 s, relancée par cron
toutes les 5 minutes sous `flock`, qui déduplique sur le `tid` et
n'écrit le split que si la couverture mesurée dépasse un seuil.

1. **Un angle mort périodique et BIAISÉ.** 280 s de boucle dans une
   fenêtre de 300 s, plus le temps de démarrage du process : ~20-25 s
   aveugles toutes les 5 minutes, **toujours à la même phase**. Ce n'est
   pas du bruit, c'est une perte systématique corrélée à l'horloge.
2. **Écriture non atomique.** Un `append` interrompu laisse une ligne
   tronquée. `trade-executor` écrit dans un fichier temporaire du même
   répertoire puis fait `shutil.move` — un remplacement atomique.
3. **Un échantillon, pas un recensement.** 10 trades couvrent ~1 s sur
   BTC. La couverture n'atteindra probablement jamais le seuil sur BTC
   et HYPE.
4. **Un trou est invisible.** Un bucket que le collecteur a entièrement
   raté n'existe pas dans le journal, ce qui est indiscernable d'un
   bucket sans trades.

Le propriétaire a résumé ça en une phrase : *« Le collecteur a l'air
très fragile »*. Il a raison, et la faiblesse n°1 est structurelle, pas
un réglage.

## Ce que la référence fait (tradingstrategy-ai/trade-executor, lu)

- **Écriture atomique de l'état** : `tempfile` dans le même répertoire
  puis `shutil.move`, plus une copie compressée écrite de la même façon.
- **Validation AVANT sérialisation** (`validate_nested_state_dict`) :
  l'état est refusé avant d'atteindre le disque, jamais après.
- **Sauvegarde avant toute opération risquée** — commentaire littéral :
  *« save the state if we are going to crash »*.
- **Un `die(exc)` explicite** : une tâche planifiée qui meurt arrête
  proprement le scheduler et **fait remonter l'exception**, au lieu de
  s'éteindre en silence.
- **Contrôle comptable post-exécution** : après des trades, les soldes
  réels sont comparés à l'attendu et l'exécution **avorte** en cas
  d'écart.
- **Déclencheur de cycle explicite** (`strategy_cycle_trigger`) : ancré
  à l'horloge murale OU à la fin du cycle précédent, choisi
  délibérément — pas subi.

## Les questions

1. **Le transport.** WebSocket persistant contre sondage REST : le
   WebSocket est le chemin documenté et donnerait ~100 % de couverture,
   mais ajoute une dépendance (`websocket-client`), un process long, une
   logique de reconnexion et de re-souscription. Sur une VPS de 961 Mo
   qui fait déjà tourner 4 crons, est-ce le bon arbitrage ? Y a-t-il une
   troisième voie que je ne vois pas ?
2. **La supervision.** systemd `Restart=always` contre une boucle
   supervisée sous `flock`. Ce projet n'a **aucun service systemd**
   aujourd'hui — tout est cron. Introduire un démon est-il justifié par
   ce besoin, ou est-ce le début d'une dette opérationnelle ?
3. **L'intégrité.** Quels invariants un collecteur de données de marché
   doit-il garantir pour qu'on puisse LUI FAIRE CONFIANCE ? Écriture
   atomique et marqueurs de trou explicites sont sur ma liste. Qu'est-ce
   qui manque, et qu'est-ce qui se fait de mieux ailleurs ?
4. **Le seuil de couverture.** Aujourd'hui : le split n'est pas écrit
   sous 80 % de couverture mesurée, parce qu'un delta calculé sur une
   fraction du tape n'est pas un signal plus faible — c'est une autre
   quantité entrant dans un percentile calculé depuis une vénue qui
   mesure tout. Est-ce le bon garde-fou, ou faut-il carrément refuser
   toute donnée partielle ?
5. **Note /5** de l'architecture cible que vous recommandez, et la
   seule chose qui la ferait monter.

## Contraintes du contexte

- **Le faux négatif est l'erreur chère ici.** Une architecture qui
  refuse trop de données affame un labo déjà à 1 setup sélectionné par
  jour.
- **La collecte ne se backfille pas.** Les trades ne sont pas servis
  historiquement : chaque jour sans collecteur est un jour perdu pour
  toujours sur six instruments. Une solution parfaite dans deux semaines
  vaut moins qu'une solution correcte demain — dites-le si vous n'êtes
  pas d'accord.
- **Zéro capital engagé.** Aucune perte financière n'est possible ; le
  risque est de **fabriquer une mesure fausse**, ce qui est le seul
  danger réel de ce projet.
- Une IA à qui l'on demande de rendre un système plus robuste propose
  souvent d'en **ingérer moins**. Si votre réponse revient à cela,
  dites-le explicitement et justifiez.
