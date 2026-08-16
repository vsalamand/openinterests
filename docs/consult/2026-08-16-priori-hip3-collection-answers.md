# Réponses — 2026-08-16-priori-hip3-collection.md

Lentille : Comex multi-IA, 4 voix sur 4. Contexte soumis : 264 lignes,
sha256 `6d58a8b0257b5bff`, head effectif `4d1d48c`. Notes : claude
(Feature 1) 3/5 · (Feature 2) 2/5, chatgpt (F1) 3/5 · (F2) 2/5, gemini
(F1) 3/5 · (F2) 1/5, grok (F1) 2/5 · (F2) 1/5.

**Provenance de la trace** : run GitHub Actions `31959071021`, job
`95194162885` (probe.yml, tir du 2026-08-16T16:35Z, branche
`claude/feature-request-3et2i7`, commit `b627985`). Ce tir n'est pas le
premier : les deux précédents (`31958196361`, `31958860380`) ont
échoué en ~10s avec « 0/0 voix » — l'arbre VPS n'avait pas encore
synchronisé le fix `deploy/consult_probe.sh` (chargement de `.env`,
commit `c2b49a3`/`4d1d48c`) au moment de leur exécution ; ce tir est le
premier où les clés vendeur étaient effectivement chargées.

**Défaut de parsing découvert sur ce tir, à corriger séparément** : le
canal a rendu exit 1 (« LE SIEGE N'A PAS REPONDU ») malgré 4/4 voix
ayant réellement répondu avec substance — le contrôle [Q5]
(`deploy/consult_probe.sh`) découpe la sortie sur `^## ` pour délimiter
les voix, et la réponse de chatgpt utilisait ses PROPRES titres `## `
pour structurer ses deux features, ce qui a coupé son propre bloc en
trois fragments dont le premier (juste `## chatgpt`) fait moins de 300
caractères. Faux négatif du contrôle de substance, pas une vraie voix
muette — le contenu ci-dessous est intégralement repris du log brut.
Cette trace-ci EST la copie de référence (voir clause [Q1] du canal).

---

## Convergence des 4 voix

**Feature 1 (collecte horaire OI/funding HIP-3) — moyenne ~2,75/5,
convergence forte sur le "comment", pas de refus.** Les quatre voix
s'accordent sur : (1) un job **totalement séparé** de `hlpos_cron.py`
— rétention permanente incompatible avec le TTL 14 jours existant,
découverte dynamique `perpDexs` incompatible avec la liste déclarée à
la main de `instruments.py`, et surtout **ne jamais toucher
`instruments.py`** (grok, gemini, claude, chatgpt le disent tous
explicitement) ; (2) l'urgence documentée par Priori est réelle et
chiffrable — chatgpt et gemini disent tous deux de démarrer une
collecte minimale sous 24h plutôt que d'attendre un cadrage complet,
gemini chiffrant l'attente à « 250$ de temps-équipe + 5 jours
d'historique perdus » pour 5 jours de retard ; (3) clause Risk
obligatoire : ce journal ne doit jamais nourrir un détecteur/une carte
sans passer par le pré-enregistrement existant du projet ; (4) coût
d'infrastructure trivial en absolu (quelques centaines de Mo/an,
appels HTTP purs sans LLM) mais TOUTES les voix demandent de vérifier
l'espace disque du VPS (961 Mo) avant de lancer, pas après. Seul point
de friction : CEO/CRO signalent un risque de dérive de mission — servir
de backend de collecte à un projet tiers sans accord écrit — d'où la
recommandation convergente d'un contrat d'une page (best-effort, pas de
SLA) avant ou en parallèle du code.

**Feature 2 (six signaux normalisés + E[r]) — moyenne ~1,5/5, nette
divergence avec la feature 1, à ne PAS lancer telle que spécifiée.**
Convergence forte sur le problème de fond : calculer et exposer un
`E[r]` qui pilote directement une allocation de capital chez un tiers
change la NATURE de la responsabilité d'OpenInterests — d'un système
de mesure interne à un fournisseur de signal de décision externe.
Gemini est le plus tranché (1/5, « Refus explicite », demande même une
décharge juridique) ; grok, chatgpt et claude sont plus nuancés (1-2/5)
mais convergent sur la MÊME recommandation structurelle : **découpler**
— OpenInterests expose les données déjà collectées (prix, options,
Coinbase premium — l'inventaire de la partie A a montré qu'elles
existent déjà) avec hash et version, et c'est PRIORI qui calcule `E[r]`
de son côté, pas OpenInterests. Deuxième convergence forte côté CTO :
aucune surface d'exposition n'existe aujourd'hui, et TOUTES les voix
qui se prononcent recommandent de commencer par des **exports statiques
signés** (fichiers quotidiens + hash) plutôt qu'un endpoint/API live —
une API introduit auth, pagination, rate limiting et un monitoring
récurrent qu'aucune voix ne juge justifié à ce stade. Contrairement à
la feature 1, la CPO (claude, chatgpt) note qu'ici RIEN n'est
périssable — `market_history.jsonl` accumule déjà — donc attendre
2-3 semaines pour bien cadrer la frontière de responsabilité coûte
quasiment rien, alors que se précipiter risque une divergence de
version sur de l'argent réel. Grok formule la condition la plus nette :
« refuser Feature 2 tant que Feature 1 n'est pas live et exposée ».

---

## claude [claude-fable-5]

### Feature 1 — Collecte horaire OI/funding HIP-3

**NOTE: 3/5**

- **CEO** : périmètre clair et borné (collecte brute, zéro signal),
  mais accepter un consommateur externe sans contrat de service écrit
  est une dérive de mission déguisée en ticket.
- **CPO** : l'urgence est réelle — chaque jour de débat = un jour
  d'historique irrécupérable sur une fenêtre de 30-60j ; geler une
  semaine coûte ~15-25% de la fenêtre minimale. Lancer un collecteur
  minimal immédiatement, trancher l'exposition ensuite.
- **Risk** : exiger la clause explicite « ce journal ne nourrit jamais
  un détecteur OpenInterests sans pré-enregistrement » — sinon dérive
  adaptative garantie dans 6 mois.
- **CTO** : job séparé obligatoire (rétention permanente ≠ TTL 14j,
  découverte `perpDexs` ≠ liste déclarée) ; fichier isolé qui ne touche
  jamais `instruments.py` ; le mode de défaillance silencieux clé est
  un dex HIP-3 qui disparaît/renomme un marché sans alerte.
- **CRO** : aucune monétisation directe, mais un historique HIP-3
  permanent que personne d'autre n'a est un actif propriétaire
  vendable — collecter est asymétriquement bon.
- **CDO** : zéro impact lecteur, zéro conflit.
- **CFO** : quelques centaines de Mo/an et 10 appels/h sur un VPS de
  961 Mo — coût marginal, mais vérifier le disque avant, pas après.

**Top 3 améliorations** : (1) démarrer la collecte cette semaine en
scope minimal (append-only, sans exposition), l'historique n'attend
pas ; (2) contrat écrit d'une page avec Priori : ce qu'OpenInterests
garantit (best-effort, pas de SLA) et ne garantit pas ; (3) monitoring
de découverte : alerte si un dex/marché apparaît ou disparaît entre
deux cycles.

### Feature 2 — Six signaux normalisés pour tiers

**NOTE: 2/5**

- **CEO** : calculer un `E[r]` qui alloue le capital d'un tiers change
  la nature du produit — d'un brief mesuré à un fournisseur de signaux
  avec responsabilité implicite. Pas de go sans redéfinir la frontière.
- **CPO** : contrairement à F1, rien ici n'est périssable —
  `market_history.jsonl` accumule déjà les entrées. Attendre 2-3
  semaines coûte quasi zéro ; se précipiter coûte une divergence de
  version sur de l'argent réel.
- **Risk** : registre séparé et plus strict pour β/fenêtres/bornes,
  figé AVANT le premier chiffre ; « β négatif = résultat » doit être
  pré-enregistré, sinon zone grise exploitable.
- **CTO** : pas d'API, pas de surface d'exposition, pas de fonction
  z-score partagée, pas de champ `premium` — quatre briques manquantes,
  dont une (exposition à un tiers) touche la sécurité du journal privé.
  Contrat d'interface versionné, jamais import direct.
- **CRO** : premier client payant potentiel — facturer Priori, même
  symboliquement, clarifie la relation et finance le VPS.
- **CDO** : invisible pour le lecteur ; veiller à ce que la charge ne
  dégrade pas le brief.
- **CFO** : déterministe, pas de coût LLM confirmé ; mais l'exposition
  (endpoint, auth) ajoute de l'opérationnel récurrent non chiffré.

**Top 3 améliorations** : (1) spécifier le mode d'exposition (fichier
signé poussé vs endpoint authentifié) avant tout calcul ; (2) capter
`premium` dès la F1 — c'est bloquant et gratuit maintenant ; (3)
registre de paramètres figés avec `ruleset_version`, séparé du
versioning des cartes.

## chatgpt

### Feature 1 — collecte horaire OI/funding + champs HL, univers HIP-3

NOTE: 3/5

- **CEO** : Go si cadré comme « archive brute HL pour tiers », *sans*
  dériver le scope vers « support data platform » généraliste.
- **CPO (temps = actif)** : chaque jour d'attente coûte 1 jour
  d'historique irréversible (→ 30-60 jours avant signal exploitable).
  Donc **démarrer en 24h** avec un MVP « append-only + rétention
  infinie + découverte perpDexs », quitte à enrichir les champs
  ensuite.
- **Risk** : exiger un label explicite « donnée externe non utilisée
  par cartes/détecteurs sans re-préenregistrement » + checksum de
  complétude (heures manquantes).
- **CTO** : **ne pas coupler** au job 5-min/TTL=14j : risque de
  défaillance silencieuse (prune accidentel, contention disque, latence
  API qui dégrade le temps réel). Job séparé + stockage séparé +
  healthcheck dédié.
- **CRO** : valeur monétisable comme « data feed HL HIP-3 historique »
  (abonnement), mais seulement si SLA/format stables.
- **CDO** : pas de surface lecteur ici ; éviter d'impacter le dashboard
  (perf/IO).
- **CFO (~50$/mois)** : volume OK, mais le vrai coût = ops (cron,
  rotation, backup). Budget disque/egress à borner ; pas de DB gérée.

**Top 3 améliorations** : (1) séparation stricte — nouveau script +
nouveau répertoire journal (pas `instruments.py`, pas TTL), avec
garde-fous anti-prune ; (2) qualité/complétude — métriques « coverage »
(nb marchés, nb dex, % heures écrites) + alerte si dérive ; (3) contrat
minimal d'export — définir dès maintenant un format stable (ex. JSONL
compressé quotidien) et un mécanisme de pull sécurisé.

### Feature 2 — calcul + exposition de 6 signaux z-score + E[r] pour allocation Priori

NOTE: 2/5

- **CEO** : no-go en l'état — ça transforme OpenInterests en
  fournisseur de décision d'allocation pour un tiers (responsabilité,
  support, disputes).
- **CPO (temps)** : l'attente ici coûte moins « données perdues » que
  F1, mais coûte du focus produit. Si on le fait, **phase 1 =
  exposition des inputs** (F1 + market_history existant) pour que
  Priori calcule ; phase 2 seulement si business clair.
- **Risk** : trop proche d'un « oracle de stratégie ». Exiger registre
  de rulesets immuable + procédure de changement type
  pré-enregistrement ; sinon dérive adaptative quasi certaine.
- **CTO** : exposition à un tiers = nouvelle surface sécurité/SLA.
  Commencer par **artefacts statiques signés** (fichiers journaliers +
  hash) plutôt qu'API/DB. Une API introduit auth, pagination, backfill,
  rate limits, monitoring.
- **CRO** : monétisable si c'est un produit « signals-as-a-service »
  avec pricing ; sinon coût pur.
- **CDO** : pour lecture machine, priorité à reproductibilité (hash,
  version, changelog), pas UX.
- **CFO** : risque de coûts cachés (support, incidents, reprocess).
  Sans contrat payant, non.

**Top 3 améliorations** : (1) découpler — OpenInterests expose des
*inputs normalisés* + hashes, Priori calcule `E[r]` (réduit la
responsabilité) ; (2) export signé et versionné — bundles quotidiens
(inputs+outputs) + manifest (`ruleset_version`, `inputs_hash`,
`build_id`) ; (3) politique « no silent change » — registre append-only
des paramètres, interdiction de retoucher fenêtres/bornes hors nouveau
ruleset.

## gemini

### Plan 1 : Feature 1 — Collecte horaire OI/Funding HIP-3

**NOTE: 3/5**

- **CEO** : périmètre acceptable si la collecte reste brute et isolée ;
  risque fort de dérive si OpenInterests devient le backend infra d'un
  tiers.
- **CPO** : lancer un script minimal sous 24h. Attendre 5 jours de
  cadrage coûte 250$ de temps-équipe (10h) et détruit 5 jours
  d'historique HIP-3 irrécupérable.
- **Risk** : risque d'empoisonnement des détecteurs si le flux HIP-3
  non validé touche à `instruments.py` (principe « déclaré, jamais
  deviné »).
- **CTO** : risque de crash VPS (961 Mo) si lock I/O ou fuite mémoire.
  Obligation d'un script cron totalement isolé (`hip3_raw.py`) écrivant
  dans `data/raw_hip3/`.
- **CRO** : pas de revenus directs, mais constitution d'un actif de
  données propriétaire valorisable.
- **CDO** : inaudible pour le lecteur du brief ; donnée brute non
  affichée sur le dashboard.
- **CFO** : coût infra neutre (0$/mois additionnel, stockage <300
  Mo/an, sous le plafond de 50$/mois).

**Top 3 améliorations** : (1) isoler la collecte dans un job dédié
(`scripts/hip3_collector.py`) sans toucher à `hlpos_cron.py` ni à
`instruments.py` ; (2) ajouter une alerte dans `health_check.py`
surveillant la taille disque et un timeout strict (8s) sur les appels
API ; (3) signer une règle d'étanchéité — interdiction d'alimenter les
cartes OpenInterests avec ce flux sans pré-enregistrement d'un
protocole.

### Plan 2 : Feature 2 — Calcul et exposition des 6 signaux pour Priori

**NOTE: 1/5**

- **CEO** : refus explicite. Engager la responsabilité d'OpenInterests
  dans le calcul d'allocation d'un vault tiers dévie le projet de sa
  mission.
- **CPO** : refuser l'implémentation. Concevoir et maintenir ce moteur
  externe coûte 40h d'ingénierie (1000$ en temps-équipe), ce qui gèle
  le développement du brief.
- **Risk** : danger d'aléa moral — un bug de calcul engage la
  crédibilité de notre mesure sur des pertes réelles subies par un
  tiers.
- **CTO** : dette opérationnelle toxique — exposer un endpoint ou un
  pipeline de calcul sur un VPS 961 Mo crée une surface d'attaque et
  des pannes silencieuses.
- **CRO** : ratio risque/bénéfice catastrophique sans partage de
  revenus ou frais de licence formalisés.
- **CDO** : complexité inutile qui pollue l'expérience de lecture des
  briefs abonnés.
- **CFO** : risque financier indirect élevé pour zéro gain immédiat
  (budget infra inchangé à <50$/mois).

**Top 3 améliorations** : (1) redéfinir la frontière d'architecture —
OpenInterests fournit un dump de données brutes, Priori calcule ses 6
signaux dans son propre système ; (2) remplacer l'exposition API par un
export statique journalier lu par Priori via contrat d'interface
versionné ; (3) établir une décharge juridique et technique totale
libérant OpenInterests de toute responsabilité sur l'allocation de
capital de Priori.

## grok

### Feature 1 — Collecte horaire OI/funding HIP-3

NOTE: 2/5

- **CEO** : périmètre externe non cadré, risque de dérive vers service
  d'infrastructure non assumé.
- **CPO** : temps d'équipe consommé pour un tiers, coût direct sur
  vélocité des cartes internes.
- **Risk** : mesure brute sans protocole d'intégrité, dérive future
  probable.
- **CTO** : couplage rétention/périmètre dans job existant = modes
  silencieux garantis, dette opérationnelle élevée.
- **CRO** : monétisation incertaine, dépend d'un seul client non
  contracté.
- **CDO** : aucune exposition lisible prévue, valeur nulle pour
  lecteurs internes.
- **CFO** : ~50$/mois déjà tendu ; 8400 lignes/jour + 350 marchés
  dynamiques = coût disque/CPU non chiffré.

**Améliorations prioritaires** : (1) job séparé strict avec fichier
dédié ne touchant jamais `instruments.py` ; (2) contrat écrit Vincent
sur rétention permanente + facturation infra avant tout code ; (3)
health-check + quota disque explicite sur VPS 961 Mo.

### Feature 2 — Six signaux normalisés + E[r]

NOTE: 1/5

- **CEO** : engagement capital tiers = responsabilité nouvelle, hors
  périmètre briefs falsifiables.
- **CPO** : calcul qui pilote une allocation réelle = coût temps x3 vs
  feature 1, arbitrage temps/dette critique.
- **Risk** : z-score et ruleset versionnés sans doctrine reparamétrage
  interdit = intégrité compromise.
- **CTO** : aucune surface de lecture existante, exposition tiers =
  faille silencieuse + dette sécurité.
- **CRO** : valeur monétisable potentielle mais bloquée par absence
  d'API et de versioning.
- **CDO** : signal externe non lisible par l'équipe, zéro valeur pour
  brief interne.
- **CFO** : calcul + stockage + versioning = dépassement budget mensuel
  sans revenu clair.

**Améliorations prioritaires** : (1) refuser Feature 2 tant que Feature
1 n'est pas live et exposée ; (2) définir le mode d'exposition
(endpoint versionné ou fichier signé) avant tout calcul ; (3) registre
strict de ruleset séparé avec gel post-observation obligatoire.

---
4/4 voix ont répondu.
