# Unité de temps d'une stratégie — Configuration → Entrée — mandat exécutable du builder (Opus)

*Rédigé par Fable, cadrage du 2026‑10‑16 au 2026‑10‑17 (brief révisions 1 → 3.2 dans le dépôt
privé `openinterests-reviews/24-timeframe-configuration-entree/`, commit `0d57be1` ; canevas des
dix planches claude.ai/artifact/XbvyQ92xWE9aWkPQWWNKUT, version 16). Revue indépendante (ChatGPT,
lecture seule) **clôturée favorablement** sur la révision 3.2 et les planches à `0d57be1` : les
objections sur le RR, l'ordre IOC, la compatibilité des versions existantes et la suppression de
Momentum sont fermées au niveau du cadrage ; aucun nouveau cycle de conception. **Validé par
Vincent le 2026‑10‑17** (« Ok je valide ») : conception, budget, permissions et démarrage. Ce
fichier est la **copie unique faisant autorité** : le §0bis fixe les conditions de construction et
prime sur toute ligne contraire du brief, reproduit ensuite tel que ratifié. Autorité de livraison
`docs/LIVRAISON.md` ; capital `docs/CONTRAT-CAPITAL.md` ; pilotage `docs/PILOTAGE.md`. Code,
commits et textes d'interface en anglais. Les planches ne sont pas des écrans réels : leurs valeurs
sont illustratives, la validation se fait sur les vrais écrans.*

> **Note du 2026-10-19 (révision 3 du plan Mainnet, M3 — l'entrée préparée, à ratifier).** La règle « l'ordre d'entrée
> reste une limite IOC exécutée dans l'instant, reliquat annulé, aucun ordre d'entrée ne reste au carnet » reste vraie
> pour l'entrée **à la confirmation**. Pour les entrées « Limit » et « Trigger » autorisées par Vincent, elle devient
> celle de `docs/machine/MAINNET-READINESS-PLAN.md` §3 M3 : une limite GTC au prix scellé, ou un envoi au déclencheur
> dans les plafonds scellés. Ce chantier n'est pas rouvert ; rien d'autre n'y change.

## 0bis · Conditions de construction (priment sur le brief)

1. **Décisions D1 – D5 : validées.** D1 les dix planches sur l'UX actuelle, en une validation
   groupée, à confirmer sur les vrais écrans ; D2 l'invalidation d'une configuration par sa
   définition (clôture au‑delà de C ; l'extrême opposé de la bougie signal), toute autre
   invalidation écrite dans la stratégie, la clôture au‑dessus de B n'invalidant pas par
   elle‑même ; D3 le devenir d'une recommandation ouverte (§3.5 du brief), contrôle avant l'envoi
   dans le parcours Approve → Confirm existant ; D4 Momentum archivable sans v7 (activation de v6
   écrite au registre au déploiement du lot 6, constante retirée), v7 générique optionnelle, unités
   retirées par PR `deploy/` ; D5 le budget en trois familles, 8 – 12 jours, marge 1,5× (12 – 18),
   **ligne d'arrêt au jour 18** : un arrêt et un rapport, jamais une licence. Les jours se comptent
   à partir du premier commit du lot 1.
2. **Trois règles de l'avis de revue, déjà dans le brief, rappelées parce qu'elles bornent le
   code.** (a) Trois instants distincts : la recommandation vit par sa validité (six heures dans
   l'exemple) ; le devis d'Approve / Confirm garde ses contrôles de fraîcheur et de recalcul ;
   l'ordre d'entrée reste une **limite IOC** au prix exact du devis, exécutée dans l'instant,
   reliquat annulé — aucun ordre d'entrée ne reste au carnet. (b) Le RR affiché reste le **RR
   courant** des écrans actuels (`ui.rr_now` : page au prix courant, liste au prix lu à l'envoi,
   carte à la limite) et le contrôle du minimum reste à la limite exacte de cotation
   (`entry_rr.rr_refusal`) ; aucune nouvelle règle de RR. (c) Les versions enregistrées avant le
   déploiement gardent leur comportement, Approve et Confirm compris, jusqu'à un Apply explicite :
   ni invalidation, ni contrôle « setup invalidated », ni règle de la dernière bougie close ne
   leur sont appliqués (§6 du brief). Règles de risque du Profil, panneau Positioning et CVD
   conservés ; aucune référence fixe de 500 $.
3. **Construction et déploiement sont distincts.** La campagne Testnet
   `strategies-testnet-2026-10-11` court jusqu'à son bilan (2026‑10‑18) ; rien qui change
   l'empreinte du GO n'est déployé avant ce bilan ou un checkpoint décidé par Vincent. Les lots se
   construisent et se prouvent pendant la campagne, sur ce Mac et en CI ; le produit se lance
   localement pour les écrans réels. Un déploiement sur le VPS, pendant ou après la campagne,
   est une décision de Vincent par checkpoint ; une fois décidée, elle s'exécute sous la règle
   ordinaire du déploiement de code mergé (`deploy/update.sh`, redémarrage des services qui
   chargent la version, contrôles, rapport).
4. **Ordre de construction** (lots du §7 du brief ; phasage A → B → C). **Lot 0**, sans ligne :
   relevé en lecture seule du VPS — lectures Hyperliquid sur 7 jours, nombre réel de marchés par
   passe ; une lecture refusée se remplace par les bougies publiques et se note, elle ne bloque
   pas. **Phase A** = L1 dernière bougie close par unité → L2 A‑B‑C paramétré (égalité prouvée
   avec le 4h actuel sur les détections enregistrées et la fixture des 27 plans) → L3 document v2
   (configuration et son invalidation, entrée, attente, rôle *Entry*, références temporelles) et
   lecteur de compatibilité des versions existantes → L4 Builder (ligne Configuration avec
   invalidation, feuille Entry, rôles *Setup* / *Entry*, aperçu *Waiting*) ; **checkpoint A** :
   vrais écrans du Builder et de l'aperçu, 400 et 1 280 px, validation groupée par Vincent.
   **Phase B** = L5 moteur horaire (armement et son cycle, disponibilité, contrôle avant envoi,
   scan manuel, sorties) → L7 page Trade (graphique sur l'unité d'entrée, niveaux de la
   configuration nommés dans le graphique, « Not takeable · setup invalidated »), carte Telegram,
   Next scan, fixtures ; **checkpoint B** : GO Testnet de Vincent. **Phase C** = L6 registre
   (activation de v6), constante retirée, détection, timers, notificateur, scans d'ouverture,
   attente et comparateurs retirés, export v7 optionnel, PR `deploy/` ratifiée par Vincent ;
   **checkpoint C** : critère de fin du §5 du brief prouvé. La phase C fait partie du livrable :
   la fonctionnalité n'est pas terminée tant qu'une stratégie, Momentum comprise, dépend de la
   détection, de son timer, du notificateur Momentum ou des scans d'ouverture.
5. **Preuves dues** : les huit preuves d'acceptation du §7 du brief, chacune un test qui tombe
   sans le changement, livrée avec le lot qu'elle prouve ; tout défaut corrigé devient un test
   avant d'être corrigé ; la règle est commune à toutes les stratégies, Momentum comprise, sans
   exception historique ni exception ajoutée pour faire passer un test (si un test échoue, on
   répare la scène, pas la règle).
6. **Permissions — Opus peut, sans revenir** : choisir l'implémentation ; créer des branches,
   pousser, ouvrir et merger des PR sous `docs/LIVRAISON.md` (résultat · risque · preuve ; CI
   verte ; aucune exclusion touchée ; un refus de merge par le classifieur se respecte mot pour
   mot : la PR reste ouverte, nommée dans le rapport, jamais contournée) ; lire le VPS en lecture
   seule par copie ; lancer le produit sur ce Mac ; déposer les captures d'écrans réels dans
   `openinterests-reviews` (poussées sur `main`) ; corriger les défauts ordinaires sans nouvelle
   revue Fable ; faire les choix ordinaires de forme dans la grammaire validée des pages et des
   cartes ; tenir `docs/PILOTAGE.md` à jour à chaque lot.
7. **Permissions — Opus ne peut pas** : déployer sur le VPS ou redémarrer un service hors d'un
   checkpoint décidé par Vincent ; activer, désactiver ou archiver une stratégie sur le VPS
   (après le lot 6 déployé, le sort de Momentum — archiver, garder v6, appliquer une v7 — est un
   geste de Vincent dans le Builder) ; modifier le type de l'ordre d'entrée, les limites du
   trader, le dimensionnement, les portes Testnet ou la règle du RR ; toute opération Testnet ou
   Mainnet, clé, secret ou capital ; envoyer un message Telegram réel ; ajouter une source
   externe ; figer une référence visible (`VALIDATED.json`, `tests/fixtures/strategies/`,
   `tests/fixtures/ux/`) avant la validation visuelle de Vincent ; changer le périmètre, le
   budget, le risque ou l'autorité de ce mandat ; une PR `deploy/` se merge après ratification
   de Vincent seulement.
8. **Escalade anticipée, seuls motifs** : un désaccord d'équivalence ou d'empreinte sur les
   versions existantes qui n'est pas un défaut du nouveau code ; une lecture du VPS refusée sans
   substitut public ; un fait du code qui contredit le brief (on cite le fichier et la ligne, on
   propose, on attend) ; un changement de périmètre, de budget, de risque ou d'autorité ; la
   ligne d'arrêt du jour 18 atteinte.
9. **Les seuls checkpoints de Vincent** : A, B, C ci‑dessus, la PR `deploy/`, le sort de
   Momentum. Aucun arbitrage économique ne lui est demandé dans ce chantier : limites
   d'exécution, activation, alertes, sources restent hors périmètre. Non traité volontairement
   (brief §8) : tentatives multiples par configuration ; risque cumulé par thèse ; renommage du
   paquet `momentum_breakout` ; unités 15m ; plusieurs configurations armées par marché ;
   abonnements WebSocket.

---

## Brief révision 3.2 — « Choisir l'unité de temps d'une stratégie — cadrage Configuration → Entrée » (texte ratifié, copie)

*Copie du brief `openinterests-reviews/24-timeframe-configuration-entree/README.md` au commit `0d57be1`. Les liens relatifs `boards/` et `index.html` désignent les planches de ce dossier du dépôt de revue.*

**Date** : 2026-10-17, **révision 3.2** — finalisation ordinaire de la révision 3 du
2026-10-16 (commit cc76b44 de ce dépôt, après les corrections ciblées de Vincent sur la
révision 2, a34534f), après l'avis de revue favorable du 2026-10-17 (révision 3.1,
c27ff12) et sa correction sur le RR affiché et l'ordre d'entrée.
**Auteur** : Fable, en lecture seule sur `main` 2ca69557 → d7885a2a. Aucun code, aucune
modification du dépôt opérationnel, aucun déploiement.
**Statut** : proposition consolidée, avis de revue favorable reçu le 2026-10-17 (aucune
nouvelle révision générale demandée), avec la maquette des deux parcours (dix planches,
dossier `boards/`, galerie `index.html`). L'avis de revue ne vaut pas ratification : le
budget, les permissions de construction et le démarrage restent à confirmer par Vincent.
Rien n'est construit tant que le checkpoint n'est pas passé.
**Valeurs illustratives** : tous les prix, dates, tailles et pourcentages des planches
(AVAX, SUI, SOL, BTC) sont des exemples plausibles choisis pour la maquette, pas des
lectures de Hyperliquid. Les mesures de capacité citées viennent du dépôt (PR #979,
commentaires datés du code) ; le VPS n'a pas été lu depuis cette session.

**Validé par Vincent (révisions 1 et 2)** : configuration / entrée / plan ; parcours simple
par défaut ; A-B-C et A′-B′-C′ paramétrables ; une entrée exécutée par configuration ; une
recommandation ouverte à la fois ; attentes réglables, 10 / 3 bougies comme propositions
modifiables ; compatibilité générique des versions existantes ; disparition des
dépendances Momentum dans le livrable final ; phasage A → B → C. Budget et marge restent
soumis à sa décision.

**Ce que la révision 3 corrige** (cinq points) : (1) la clôture au-dessus de B n'est plus
une annulation universelle d'un A-B-C Long — l'invalidation découle de la définition de la
configuration (C) et toute autre invalidation est écrite dans la stratégie ; (2) chaque
unité lit sa **dernière bougie effectivement close** à l'instant jugé ; (3) devenir d'une
recommandation ouverte quand sa configuration s'invalide, expire ou est remplacée, contrôlé
avant l'envoi dans le parcours existant ; (4) planches refaites sur l'UX actuelle ;
(5) suppression de Momentum par le parcours commun sans imposer d'appliquer ni d'activer
une v7.

**Ce que les révisions 3.1 et 3.2 précisent** (avis de revue, finalisation sans nouveau
cycle de maquettes) : (1) trois instants distincts — la validité de la recommandation (six
heures dans l'exemple), le devis d'Approve / Confirm avec ses contrôles de fraîcheur et de
recalcul inchangés, et l'ordre d'entrée, limite IOC exécutée dans l'instant, reliquat
annulé : aucun ordre d'entrée ne reste au carnet (§2 « Trois instants », §3.5) ; (2) les
versions existantes gardent leur comportement jusqu'à un Apply explicite, la nouvelle
invalidation ne leur est jamais imposée, Approve et Confirm compris (§6) ; (3) exemples
alignés sur le **RR courant affiché** (`ui.rr_now` au prix courant sur la page, au prix lu à
l'envoi sur la liste, à la limite sur la carte) et sur le contrôle du minimum à la limite
exacte de cotation : AVAX 2,5 au prix courant 11,34, 2,2 à la limite 11,41 (§2, §3.3) ;
(4) règles de risque du Profil et panneau Positioning avec son CVD conservés, aucune
référence fixe de 500 $ (§2, planche Builder bureau). La révision 3.1 avait écrit à tort
que le RR affiché venait du prix de référence fixé à l'émission (`targets.plan_rr`, règle
de l'ancienne page de plan Momentum) ; les écrans actuels lisent le prix courant.

---

### 0. En un coup d'œil

| | |
|---|---|
| Modèle | **Configuration** (structure A-B-C / A′-B′-C′ ou signal, sur son unité, avec son invalidation) → **Entrée** (à la confirmation par défaut, ou un critère d'entrée sur une unité plus courte, avec une attente explicite) → **Plan** (stop, Target, validité de la cotation, règle après exécution, chacun avec son unité écrite) |
| Lecture | « A-B-C · Daily → 1H · close above 6-candle high » sur une ligne de la carte Trade ; une stratégie simple ne choisit qu'une unité |
| Clôtures | à chaque instant jugé, chaque unité lit sa dernière bougie close : à 11:00, l'entrée 1H lit la clôture de 11:00, le contexte Daily la clôture de 00:00 UTC |
| Moteur | un seul timer horaire ; chaque passe juge ce que les clôtures venant d'avoir lieu rendent dû ; une donnée manquante est jugée `UNDECIDABLE` et nommée, jamais attendue au niveau de l'univers |
| Momentum | archivable par Deactivate → Archive dès que son activation est dans le registre, sans v7 ; v7 générique optionnelle si Vincent veut la garder ; détection, timer de détection, notificateur et scans d'ouverture retirés dans tous les cas |
| Budget | 3 100 – 4 350 lignes tests compris : générique 1 650 – 2 300 · compatibilité et retrait 450 – 650 · surfaces 1 000 – 1 400 ; 8 – 12 jours de builder proposés, marge 1,5×, ligne d'arrêt au jour 18 — **à valider** |
| Décisions demandées | D1 planches sur l'UX actuelle · D2 invalidation par définition, le reste écrit · D3 devenir d'une recommandation ouverte · D4 Momentum : archivage sans v7 · D5 budget et ligne d'arrêt |

---

### 1. Le modèle, en trois blocs du Builder

**Configuration.** Deux formes, rien d'autre : une **structure** (A-B-C ou A′-B′-C′) sur son
unité, ou un **signal** : les critères de rôle *Setup* qui passent à une clôture de son
unité. Chaque configuration porte son **invalidation**, dérivée de sa définition et écrite
dans la version : pour une structure, la clôture de son unité au-delà de C (long : sous C ;
short : au-dessus de C′) — C est le point dont la rupture nie la thèse, la même référence
que le stop « Under C » ; pour un signal, la clôture au-delà de l'extrême opposé de la
bougie de configuration. Une stratégie peut **ajouter** une invalidation explicite (par
exemple « Daily close above B » pour une entrée réservée à la zone de repli), choisie dans
le catalogue et affichée sur la ligne Configuration ; rien n'est implicite.

**Entrée.** Par défaut **à la confirmation** : la recommandation est émise à la clôture qui
confirme la configuration, et rien d'autre n'est demandé. Si on le veut, un **critère
d'entrée** du catalogue existant (cassure de N bougies, balayage, divergence, clôture
au-dessus d'un niveau ou d'une EMA), évalué sur une unité **égale ou plus courte** que
celle de la configuration, avec une **attente explicite** en bougies de la configuration.
Le déclencheur n'est pas un objet nouveau : c'est un critère de rôle *Entry*. Les rôles
*Context*, *Trigger* et *Abstains when* existent depuis le lot 6a ; *Trigger* devient
*Setup*, *Entry* s'ajoute.

**Plan.** Entrée (prix de référence et écart maximal), stop, Target, validité de la
cotation, règle après exécution. Chaque durée porte son unité : l'attente d'une entrée en
bougies de la configuration ; la validité de la cotation en heures ou en bougies de
l'entrée ; la règle de sortie sur l'unité qu'elle nomme. Le Builder affiche l'équivalent
en durée à côté de chaque nombre de bougies (« 10 Daily candles · 10 days », « 6 candles
· 1H · 6 h ») ; aucune conversion silencieuse. Choisir une entrée 1H ne déplace ni le stop
Daily, ni l'invalidation, ni les durées du plan.

**Trois instants.** La **recommandation** vit par la validité écrite dans le plan (« 6
candles · 1H · 6 h » dans l'exemple : jusqu'à 17:00) ; passé ce délai sans Approve, elle
expire. Le **devis** d'Approve / Confirm est autre chose : comme aujourd'hui, il est lu et
recalculé à chaque appui sur les prix de l'instant (prix limite, quantité, levier), et
Confirm nomme les chiffres que la page a montrés — si d'autres ont été affichés depuis, ils
sont montrés d'abord. Ces contrôles de fraîcheur et de recalcul ne changent pas ; le contrôle
de validité de la configuration (§3.5) s'ajoute dans le même appui, il ne remplace rien et
n'ajoute aucune étape. L'**ordre d'entrée**, enfin, reste ce qu'il est : une limite IOC au
prix exact du devis, exécutée dans l'instant, le reliquat annulé. Aucun ordre d'entrée ne
reste six heures au carnet dans ce chantier : la durée de six heures est celle de la
recommandation, jamais celle d'un ordre.

**Ce qui ne change pas.** Les règles de risque (risque par plan, base de capital — montant
de référence ou valeur du compte —, stop maximal, RR minimum, levier) restent dans le Profil
et l'onglet Risk tels qu'ils sont ; aucune référence fixe de 500 $ n'existe dans le modèle,
le montant de référence est celui que le Profil porte. Le RR affiché reste **le RR courant**
tel que les écrans actuels le calculent (`ui.rr_now`, Target et stop du plan) : sur la page
de trade au prix courant, en direct ; sur la liste Telegram au prix lu à l'envoi ; sur la
carte à la limite de la cotation (« RR · from the buy limit »). Le contrôle du RR minimum
(`entry_rr.rr_refusal`, quand la version fixe un minimum à l'entrée) reste fait, avant tout
arrondi, au prix que la surface lit et à la **limite exacte de cotation**, le prix auquel
l'ordre part. Dans l'exemple AVAX : RR 2,5 au prix courant 11,34 sur la page, 2,2 à la
limite 11,41 sur la carte et pour le contrôle du minimum. Le panneau Positioning
(CVD, profondeur du carnet, OI, funding) reste tel qu'il est. L'unité d'entrée ne touche
rien de tout cela.

---

### 2. Les deux parcours

Les planches reprennent la mise en page actuelle : titres hors des blocs (Why, Trade,
Positioning, Conditions), barre d'unités au-dessus du graphique, colonne des prix avec ses
seules étiquettes actuelles (Target, prix courant, Entry, Stop), Positioning à sa place,
onglets du Builder Universe · Criteria · Key levels · Risk · Plan, carte Trade à chevrons,
barre Preview en bas.

#### Parcours A — « Breakout after consolidation · Long » · Daily seul (SUI, exemple)

Planches : `BuilderDaily` (Builder, onglet Plan, 390 px), `TradeDaily` (page Trade,
390 px), `TimelineA` (chronologie).

- **Builder.** Configuration « Breakout · Daily · invalidation : Daily close under the
  signal candle ». Entry « At confirmation · +1 % max ». Stop « Low of last 5 · Daily ».
  Target « 2 R ». Exit rule « Daily close < broken high ». Validity « 2 candles · Daily ·
  2 days ». Aucun second choix d'unité n'est proposé.
- **Chronologie.** Mercredi 15 octobre 02:00 Paris (00:00 UTC), clôture Daily. La passe
  horaire de 02:02 juge l'univers une fois sur cette clôture ; un marché dont la bougie
  Daily n'est pas servie est `UNDECIDABLE`, les autres sont jugés. SUI passe :
  recommandation à 02:03, liste Telegram, carte à la demande. Référence 3,42, achat maximal
  3,454, stop 3,08, Target 4,20, validité jusqu'au vendredi 17 octobre 02:00.
- **Attente, déclenchement.** Aucune attente : la clôture Daily elle-même déclenche.
- **Expiration.** Vendredi 02:00 sans approbation : cotation expirée. Une nouvelle clôture
  de cassure est une nouvelle configuration, une nouvelle identité.
- **Les clôtures 1H et 4H** ne jugent pas cette stratégie. Un scan manuel à 14:30 juge la
  dernière clôture Daily, même identité que la passe, aucun doublon.
- **Page Trade.** Why « Breakout » puis « Entry · at confirmation » ; graphique ouvert en
  1D, bougie signal marquée, plus haut des 20 bougies tracé avec son nom dans le graphique ;
  bloc Trade aux chiffres exacts de la cotation ; Approve → Confirm existants ; Positioning ;
  Conditions par rôle.

#### Parcours B — « Pullback in a trend · Long » · A-B-C Daily → entrée 1H (AVAX, exemple)

Planches : `Main` (Builder, onglet Plan, 390 px), `EntrySheet` (feuille Entry),
`TradeDailyOneH` (page Trade, 390 px), `TelegramB` (liste et carte), `TimelineB`
(chronologie), `BuilderDesktop` (onglet Criteria et aperçu, 1 280 px), `TradeDesktop`
(page Trade, 1 280 px).

- **Builder.** Configuration « A-B-C · Daily · invalidation : Daily close under C ». Entry
  « 1H · close above 6-candle high · wait up to 10 Daily candles · 10 days · +0,5 % max ».
  Stop « Under C · Daily ». Target « Monthly Previous High ». Exit rule « Daily close < C ».
  Validity « 6 candles · 1H · 6 h ». Dans l'onglet Criteria, la structure porte le rôle
  *Setup* et la cassure le rôle *Entry*, avec leurs unités sur la ligne de description.
- **Feuille Entry.** Segment [At confirmation | Trigger] ; unité [1H | 4H | Daily] ; le
  critère d'entrée ; « Wait up to 10 · Daily candles · 10 days », prérempli, modifiable ;
  « Max above the close % ».
- **Chronologie.** Mardi 14 octobre 02:00 : l'A-B-C Daily se confirme (A 9,80 · B 12,02 ·
  C 10,43) → la configuration est **armée** ; rien n'est envoyé. À chaque clôture 1H à
  partir de 03:00, l'entrée est jugée sur ce seul marché, avec la dernière clôture Daily
  (00:00 UTC) pour le contexte Daily ; tant qu'elle ne passe pas, rien n'est écrit ni envoyé.
  Jeudi 16 octobre 11:00 : clôture 1H 11,36 au-dessus du plus haut des six bougies (11,30)
  → recommandation ; liste à 11:02, carte à la demande. Achat maximal 11,41, stop 10,42,
  Target 13,60, RR courant 2,5 au prix 11,34 sur la page (2,2 à la limite 11,41 sur la
  carte, où le minimum est contrôlé), taille 5,05 AVAX ($58, risque $5).
- **Attente.** Jusqu'à 10 bougies Daily après la confirmation, tant qu'aucune clôture Daily
  ne passe sous C. L'aperçu du Builder montre « SOL · Waiting · A-B-C · Daily · confirmed
  13 Oct · 7 Daily candles left ».
- **Déclenchement.** La première clôture 1H strictement postérieure à la confirmation dont
  le critère d'entrée passe, avec Context, Abstains et univers qui passent à leur dernière
  clôture.
- **Expiration et annulation.** Cotation valable six bougies 1H (jusqu'à 17:00). Refus ou
  cotation expirée : la configuration reste armée, le déclencheur 1H suivant émet une
  nouvelle recommandation sous une nouvelle identité. Clôture Daily sous C : l'attente est
  annulée ; une recommandation encore à décider est refusée à l'Approve (« setup
  invalidated ») ; une position ouverte garde ses règles gelées. Clôture Daily au-dessus de
  B : pas une invalidation par elle-même (c'est la cassure que la structure annonce) ;
  l'attente continue, sauf si la stratégie a écrit « close above B » comme invalidation.
  Dixième clôture Daily sans entrée exécutée : attente expirée.
- **Exécution.** Approve → Confirm : la validité de la configuration est contrôlée avant
  l'envoi, dans le parcours existant → fill 11:24 : la configuration est **consommée**.
  Sortie au stop, à la Target, ou sur une clôture Daily sous C.
- **Page Trade.** Why « A-B-C confirmed · A · B · C · Daily · 14 Oct 02:00 » puis « Entry ·
  close above the 6-candle high · 1H · 16 Oct 11:00 » ; graphique ouvert en 1h ; niveaux B
  et C tracés en pointillé avec leur nom « B · Daily », « C · Daily » **dans le graphique**,
  sans étiquette nouvelle dans la colonne des prix ; les lettres A, B, C restent sur l'unité
  Daily, à un appui de la barre d'unités ; bloc Trade, Approve, Positioning, Conditions.
  Aucune page, onglet ou double graphique nouveau.

---

### 3. Les règles complètes

#### 3.1 Dernière bougie close de chaque unité, et disponibilité des données

À chaque instant jugé, chaque unité lue par la version fournit **sa dernière bougie
effectivement close** à cet instant : à 11:00 UTC, l'entrée 1H lit la bougie close à
11:00, le contexte Daily lit la bougie close à 00:00 UTC, un critère 4H la bougie close à
08:00. À 00:00 UTC, les trois unités lisent la bougie qui vient de clôturer. C'est la règle
unique qui remplace le J−2 de minuit vérifié dans `evaluate._Facts.daily`.

Chaque jugement (version, marché, instant) déclare donc les données qu'il lui faut : pour
chaque unité, la dernière bougie close ; la capture de contexte (OI, funding) dans sa borne
de fraîcheur ; les décimales de taille pour un plan.

- **Servie** = présente dans la lecture. Non servie → ce jugement est `UNDECIDABLE` avec sa
  raison nommée (« 1H candle closed 11:00 not served », « Daily candle closed 00:00 not
  served », « captures missing in the last 24 h »), enregistré contre l'instant jugé,
  visible dans l'aperçu, sur la page de la stratégie et dans l'enregistrement de la passe.
  Une donnée manquante n'émet rien, n'annule aucune attente, ne ferme aucune position.
- **Dans la passe**, une relecture bornée des seuls marchés dont une bougie requise manque
  (deux relectures à 30 s, 90 s au plus), les autres marchés étant jugés sans attendre.
- **À la passe suivante**, tout (version, marché, clôture) encore indécidable est rejugé
  tant que cette clôture est la dernière de son unité, sous la même identité : pas de
  doublon. Quand une clôture plus récente de la même unité existe, l'ancienne est
  enregistrée « superseded », jamais jugée en retard.
- **Aucune attente d'univers** : la passe démarre à :02 quel que soit l'état ; rien n'attend
  BTC ni un marché particulier. Les comparateurs BTC et ETH ne sont lus que si un critère
  les nomme ; absents, ce critère est `UNDECIDABLE` pour les marchés qui en dépendent.
- L'attente de l'enregistrement de détection de Momentum (`OI_WAIT_DETECTION_S`) disparaît
  avec la détection (§5).

#### 3.2 Armement d'une configuration

Une configuration est **disponible** à la clôture de son unité qui la confirme, instant
`confirmed_at`. Elle cherche une entrée à partir de la première clôture d'entrée
**strictement postérieure** : à 00:00, la bougie 1H qui clôture au même instant que la
Daily n'est pas éligible, la première est celle de 01:00. Aucun déclencheur daté avant la
confirmation ne compte, même visible dans l'historique 1h. **Une configuration armée par
(stratégie, marché)** : une nouvelle configuration confirmée sur le même marché remplace
l'attente précédente (enregistrée « replaced »), par cohérence avec « un trade par marché ».

#### 3.3 Attente — proposition de réglage, jamais une règle globale

L'attente est **un paramètre de la version**, en bougies de la configuration, obligatoire
dès qu'un critère d'entrée est choisi, affiché avec sa durée dans la feuille Entry, sur la
carte Trade et dans le Why. Les valeurs **proposées** par la feuille, modifiables : 10
bougies pour une structure, 3 pour un signal. Elles ne sont pas des constantes du moteur ;
une version sans attente écrite n'est pas valide. L'effet sur le R net reste à observer.

#### 3.4 Invalidation, expiration, nouvelle tentative, consommation

| Événement | Règle |
|---|---|
| Invalidation d'une structure | Par définition : une clôture de son unité au-delà de C (long : sous C ; short : au-dessus de C′). La clôture au-delà de B n'invalide pas par elle-même : c'est la cassure annoncée ; pour Momentum (entrée à la confirmation, ordre posé à B) c'est le fill |
| Invalidation explicite | Toute autre condition d'arrêt (« Daily close above B », une EMA, un niveau) est écrite dans la stratégie, affichée sur la ligne Configuration, jamais implicite |
| Invalidation d'un signal | Par définition : une clôture de son unité au-delà de l'extrême opposé de la bougie de configuration |
| Expiration de l'attente | À la N-ième clôture de la configuration après `confirmed_at` sans entrée exécutée : « expired », enregistré, aucun message |
| Remplacement | Une nouvelle configuration confirmée sur le même marché remplace l'attente (« replaced ») |
| Version | Deactivate, ou Apply d'une nouvelle version : les attentes de la version retirée tombent (« version retired ») ; la nouvelle version arme à partir de ses propres clôtures, rien n'est hérité |
| Expiration d'une cotation | Validité écoulée (heures ou bougies d'entrée) sans Approve : « expired », la configuration reste armée si elle est encore valide |
| Refus | Idem : la configuration reste armée |
| Nouvelle tentative | Le prochain déclencheur strictement postérieur qui passe émet une nouvelle recommandation, nouvelle identité (la clôture d'entrée diffère). Pas de plafond propre : l'attente borne tout |
| Une recommandation ouverte à la fois | Par configuration, à décider ou en vol : aucune seconde émission tant qu'elle n'est pas refusée, expirée ou remplie |
| Consommation | Au **fill** d'une entrée : la configuration est consommée ; après la fermeture de la position, aucune réentrée sur la même configuration |
| Position déjà ouverte sur le marché | « Un trade par marché » retient l'entrée ; l'attente continue, le déclencheur suivant est rejugé |
| Univers, Context, Abstains | Rejugés à l'entrée, à leur dernière clôture ; s'ils ne passent plus, l'entrée n'est pas émise, l'attente continue |

#### 3.5 Devenir d'une recommandation ouverte

Une recommandation émise vit par sa propre validité (heures ou bougies d'entrée). Ce qui
arrive à sa configuration ensuite :

| Configuration | Recommandation à décider | Ordre d'entrée envoyé (limite IOC) | Position remplie |
|---|---|---|---|
| **Invalidée** (clôture au-delà de C, ou invalidation explicite) | Refusée au prochain Approve ou Confirm, dans le contrôle existant (« Not takeable · setup invalidated · Daily close 10.31 under C 10.43 ») ; aucun ordre n'est envoyé | Exécuté ou annulé dans l'instant, comme aujourd'hui ; rien ne reste au carnet ; aucun nouvel ordre | Règles gelées sur la recommandation : stop, Target, règle de sortie |
| **Attente expirée** (N bougies atteintes) | Inchangée : elle a été émise par un déclencheur valide ; sa validité de cotation gouverne | Idem | Idem |
| **Remplacée** (nouvelle configuration sur le marché) | Inchangée jusqu'à sa validité ; aucune nouvelle émission tant qu'elle est ouverte (« une recommandation ouverte à la fois » et « un trade par marché ») | Idem | Idem |
| **Version retirée** (Deactivate, Apply) | Refusée au prochain Approve ou Confirm par la règle existante « aucun ordre pour une version hors service » | Idem (règle existante) | Idem |

Le contrôle se fait **avant l'envoi**, dans le parcours existant Approve → Confirm, qui
affiche déjà « Not takeable » avec sa raison ; il n'ajoute aucune étape. Le devis de cet
appui est lu et recalculé comme aujourd'hui (§2 « Trois instants ») : la validité de la
recommandation et celle du devis restent deux choses distinctes. Après l'envoi, rien de
nouveau : l'ordre limite IOC s'exécute ou s'annule dans l'instant, rien ne repose au
carnet, et la position vit par ses règles gelées. Ce contrôle ne
s'applique qu'aux versions créées ou appliquées après le déploiement : une version en
service avant lui se décide exactement comme aujourd'hui (§6).

#### 3.6 Entrer et fermer : deux jeux de règles distincts

Une **nouvelle entrée** exige : configuration armée et non invalidée ; critères *Entry* qui
passent à la clôture d'entrée ; *Context*, *Abstains when* et univers qui passent à leur
dernière clôture ; aucune recommandation ouverte sur cette configuration ; aucune position
sur le marché. Une **fermeture** ne vient que du stop, de la Target ou de la règle après
exécution, qui nomme son unité (« Daily close < C », « 12 × 1H ») et reste gelée sur la
recommandation après un Apply.

#### 3.7 Identité et scan manuel

Identité d'une recommandation : (stratégie, marché, identité de la configuration, clôture
d'entrée) ; structure : (B, C) ; signal : sa clôture. Manuel et automatique partagent
l'identité, premier enregistrement gardé. Le scan manuel juge les dernières clôtures de
chaque unité sous les mêmes règles : il peut armer une configuration (dernière clôture
Daily) et émettre une entrée (dernière clôture 1H) dans la même demande, si la seconde est
strictement postérieure à la première.

---

### 4. Scans, Telegram, capacité

**Un seul timer horaire.** À chaque passe, les clôtures qui viennent d'avoir lieu
décident ce qui est jugé : les configurations des versions dont l'unité a clôturé, sur
leur univers ; les entrées des configurations armées dont l'unité d'entrée a clôturé, sur
ces seuls marchés ; les invalidations et expirations ; les règles de sortie sur leur
unité. Une capture par passe, l'union des intervalles par marché, le cache Daily sans
relecture, les bougies 1h lues pour les marchés armés seulement.

**Coût.** Une configuration Daily avec entrée 1H coûte quelques dizaines de poids par
heure. Une configuration **1H sur tout l'univers** reste le cas cher : environ 2 250 à
2 800 de poids par heure pour 107 marchés, 2,5 à 3,2 minutes de budget sous le pacer
partagé (900/min ; mesures de la PR #979 : passe ordinaire 2 968 – 3 252 de poids,
3,4 – 3,7 min ; 00:00 6 635, 7,5 min). Un test borne le coût de lecture par heure ; le
relevé réel du registre `reads-*.jsonl` est le lot 0.

**Telegram.** Une liste par passe pour toutes les stratégies dues, moment « Close · 11:00
Paris » ; une configuration armée n'envoie rien ; une recommandation est proposée une fois,
par son identité. La carte gagne les lignes « Setup » et « Entry » à la place de
« Trigger » ; textes validés à refaire après la séance.

**Next scan.** La prochaine passe qui juge une stratégie active ; chaque page de stratégie
dit ses propres clôtures.

---

### 5. Momentum : ce qui part, ce qui reste, suppression par le parcours commun

Inventaire vérifié le 2026-10-16 sur `main`.

| Dépendance spécifique à Momentum | Où | Sort |
|---|---|---|
| Détection après chaque clôture 4h | `scripts/machine/momentum_detect.py`, `openinterests-momentum-detect.timer` (`:00:05`), `.service` (enchaîne charts et notify) | **Retirée** |
| Attente de l'enregistrement de détection | `scripts/machine/strategies_engine.py` (`detection_done`, `OI_WAIT_DETECTION_S`) | **Retirée** (§3.1) |
| Attente de la bougie BTC, comparateurs BTC/ETH toujours lus | `momentum_breakout/detect.py`, `strategies/preview.py` | **Retirées** ; comparateurs lus à la demande d'un critère |
| Momentum « en service avant le registre » | `activations.IN_SERVICE_BEFORE_THE_REGISTER = {"momentum-breakout-swing": 6}` et ses lecteurs (`store.running/states`, `pages.py`, `trader.undeclared`) | **Remplacé** par une entrée du registre (§ ci-dessous), puis supprimé |
| Repli sur Momentum quand la liste est vide ; semence du store | `strategies/pages.py:56`, `store.seed` | Repli retiré ; la semence ne crée plus rien (v1–v6 déjà présentes, lecture seule) |
| Notificateur Momentum (plans de la détection, chaque minute à :40) | `momentum_notify.py`, `openinterests-momentum-notify.timer` | **Retiré** ; toute recommandation passe par `recommendations_notify` |
| Images des cartes de la détection | `momentum_charts.py`, `openinterests-momentum-charts.service` | **Retiré** |
| Scans d'ouverture Asia/London/US | `momentum_scan.py`, trois timers | **Retirés** ; à confirmer au lot 6 qu'aucune surface servie ne lit encore leurs pages |
| Exports de code v1–v6 | `strategies/momentum.py` | Conservés en lecture seule : versions immuables, jugées par la règle de leur époque |

**Ce qui reste, et pourquoi.** Le paquet `momentum_breakout/` porte aussi le **runtime
commun** de toutes les stratégies : capture (timer `*:02/5`), bougies et pacer, graphiques,
enregistrements, marché, interface, trader (`openinterests-momentum-trader.service`), suivi
des fiches (`momentum-follow.service`), veille du trader (`momentum-watch.timer`), site.
Ces briques gardent leur nom : les renommer n'apporte rien au trader et coûte un grand
diff ; le nom du paquet n'est pas une dépendance.

**Suppression par le parcours commun, sans v7.** Le parcours commun est celui du mandat
Builder v3 §8.1 : *Deactivate* (registre `activations.jsonl`), puis *Archive*
(`store.archive`) : hors de la liste, **jamais effacée** — versions, aperçu, pages et
origine des plans restent (règle de conservation, `docs/BRIQUES.md`). Aujourd'hui c'est
impossible : la constante « en service avant le registre » fait toujours apparaître
Momentum v6 active, et `archive` refuse une stratégie active. La correction ne demande ni
Apply ni activation d'une v7 : au déploiement du lot 6, **l'activation de v6 est écrite
une fois dans le registre**, à sa date de mise en service, et la constante disparaît. Le
registre dit alors ce qu'il dit pour toute stratégie, et Vincent peut, dans le Builder :
soit *Deactivate* → *Archive* (Momentum sort de la liste, ses six versions restent
lisibles) ; soit laisser v6 en service ; soit appliquer une v7 générique exportée du code
(structure 4H, entrée à la confirmation, stop sous C, Target niveau clé, validité 48 h),
s'il veut garder la stratégie sous le modèle commun. Dans les trois cas, les unités de
détection, de notification et de scans d'ouverture sont retirées : v6 est jugée par
l'engine générique comme toute version existante (lecteur de compatibilité, §6).

**Conservation.** Les trades historiques portent (stratégie, version, empreinte) dans
leurs enregistrements et dans le journal du trader, lisibles après l'archivage ; une
position ouverte est suivie par sa fiche, sa règle de sortie gelée sur la recommandation,
jusqu'à sa fermeture (preuve 5) ; aucun nouvel ordre n'est fait pour une version hors
service (règle existante `not_in_service`).

**Critère de fin.** La fonctionnalité n'est pas terminée tant qu'une stratégie, Momentum
comprise, dépend de la détection, de son timer, du notificateur Momentum ou des scans
d'ouverture. Preuve : le test de déploiement affirme que les unités retirées ne sont plus
installées ; la constante n'existe plus ; `strategies/` et le script moteur n'importent
plus `detect`. Le découpage reste libre (A → B → C), la phase C fait partie du livrable.

---

### 6. Compatibilité des versions existantes

Une composition enregistrée avant ce chantier se lit, sans réécriture : configuration =
son entrée actuelle (structure 4H, ou signal sur l'unité de sa bougie signal), **sans
invalidation** (elle n'en a pas aujourd'hui) ; entrée = à la confirmation ; règle de sortie
sur l'unité d'entrée comme aujourd'hui. L'empreinte sha256 ne change pas. Un test rejoue les onze
configurations initiales et Momentum v1–v6 sous l'ancien et le nouveau lecteur et exige
des verdicts, des plans et des empreintes identiques. La règle de la dernière bougie close
(§3.1) ne s'applique qu'aux versions nouvelles ou appliquées après le déploiement : une
version en service ne change jamais de comportement sans un Apply. Cela vaut aussi pour
l'invalidation par définition et pour le contrôle « setup invalidated » d'Approve et de
Confirm : une version enregistrée avant le déploiement n'y est jamais soumise, silencieusement
ou non ; ses recommandations se décident exactement comme aujourd'hui, et Momentum v6 sous
le lecteur de compatibilité garde son comportement entier, cassure de B comprise. Seule une
version créée ou appliquée après le déploiement, par un Apply explicite, porte la nouvelle
invalidation et la règle de la dernière bougie close.

A-B-C et A′-B′-C′ sur toutes les unités : la règle de `pivot4h.structure` (pivot strict
sur deux bougies de chaque côté, B non cassé en clôture, C plus haut que A et non cassé,
dernière clôture entre C et B **à la confirmation**) ne dépend du 4h que par la durée
d'une bougie (`confirmed_at`) et l'horodatage de l'identité ; le pas de temps devient un
paramètre, l'égalité avec le 4h actuel est prouvée sur les détections enregistrées, les
cas Daily et 1H sont dérivés à la main avant le code. « Confirmé deux bougies après » vaut
deux jours en Daily et deux heures en 1H : c'est écrit sur la ligne du critère.

---

### 7. Périmètre, budget consolidé, phasage, preuves, décisions

#### Budget par famille (lignes, tests compris)

| Famille | Lots | Lignes | Jours proposés |
|---|---|---|---|
| **Fonctionnalité générique** | L1 dernière bougie close par unité (150–250) · L2 A-B-C paramétré (250–350) · L3 document v2 : configuration et son invalidation, entrée, attente, rôle Entry, références temporelles, sans le lecteur de compatibilité (350–500) · L5 moteur horaire, armement et son cycle, disponibilité, contrôle avant envoi, scan manuel, sorties (900–1 200) | **1 650 – 2 300** | 4 – 6 |
| **Compatibilité et retrait des dépendances** | lecteur générique des versions existantes (150–200) · L6 : activation de v6 écrite au registre, constante retirée, détection, timers, notificateur, scans d'ouverture, attente et comparateurs retirés, export v7 optionnel, PR `deploy/` (300–450) | **450 – 650** | 1 – 2 |
| **Surfaces** | L4 Builder : ligne Configuration avec invalidation, feuille Entry, rôles Setup/Entry, aperçu Waiting (600–800) · L7 page Trade (graphique sur l'unité d'entrée, niveaux de la configuration nommés dans le graphique), Not takeable « setup invalidated », carte Telegram, Next scan, fixtures (400–600) | **1 000 – 1 400** | 3 – 4 |
| **Total** | 11 – 15 PR sous la cible de 300 lignes | **3 100 – 4 350** | **8 – 12** |

Lot 0, sans ligne : relevé par Opus, en lecture seule, des lectures du VPS sur 7 jours et
du nombre réel de marchés par passe.

**À valider par Vincent** : les 8 – 12 jours au rythme observé, la marge 1,5× (12 – 18
jours) et la **ligne d'arrêt au jour 18** : un arrêt et un rapport, pas une licence. C'est
au-dessus de l'estimation initiale (1 600 – 2 400 lignes, 4 – 7 jours) pour quatre raisons
nommées : le modèle à deux niveaux et son état d'attente, l'A-B-C générique, le retrait des
dépendances Momentum, l'horloge horaire. Exploitation : aucun achat, aucun second VPS.

#### Phasage

- **A** = lots 0 à 4 (document, Builder, aperçu sur bougies enregistrées) ; checkpoint sur
  vrais écrans, 400 et 1 280 px, validation groupée.
- **B** = lots 5 et 7 (moteur et surfaces) ; checkpoint Testnet.
- **C** = lot 6 (registre, unités retirées, PR `deploy/`) ; checkpoint de fin : critère de
  fin du §5 prouvé. La phase C fait partie du livrable.

Les lots 5 à 7 touchent l'empreinte du GO Testnet : construits pendant la campagne,
déployés au bilan ou à un checkpoint.

#### Preuves d'acceptation

1. **Justesse des clôtures** : trente passes horaires simulées avec trois versions (Daily
   seul ; Daily → 1H ; 4H → 1H) sur un exchange simulé : chaque unité lit sa dernière bougie
   close (à 11:00 : 1H de 11:00, Daily de 00:00 UTC) ; configuration armée à ses seules
   clôtures ; entrée jugée aux seules clôtures d'entrée strictement postérieures à la
   confirmation ; un déclencheur visible pendant la formation n'émet rien ; expiration à N
   bougies ; invalidation sur clôture sous C, **aucune** sur clôture au-dessus de B sans
   invalidation écrite ; une seule recommandation ouverte par configuration ; refus puis
   nouvelle émission ; exécution puis consommation ; scan manuel sous les mêmes règles.
2. **Disponibilité** : une bougie non servie sur un marché → `UNDECIDABLE` nommé sur ce
   marché, les autres jugés dans la même passe, rejugé à la passe suivante sous la même
   identité, « superseded » à la clôture suivante ; aucune attente d'univers ; aucune
   lecture de BTC sans critère qui le nomme.
3. **Recommandation ouverte** : configuration invalidée → « Not takeable · setup
   invalidated » à l'Approve et au Confirm, aucun ordre ; attente expirée ou remplacée →
   la cotation vit par sa validité ; position remplie → règles gelées inchangées ; devis
   d'Approve / Confirm lu et recalculé comme aujourd'hui ; une version antérieure au
   déploiement n'est jamais refusée pour « setup invalidated ».
4. **Absence de doublons** : identités uniques entre passes et scans ; liste Telegram : rien
   à l'armement, une proposition par recommandation.
5. **Compatibilité et suppression** : onze configurations et Momentum v1–v6 identiques
   sous les deux lecteurs, décisions Approve / Confirm comprises ; A-B-C paramétré égal au 4h actuel sur les détections
   enregistrées et la fixture des 27 plans ; après l'entrée de registre, Deactivate puis
   Archive de Momentum passent sans v7, ses trades et sa position ouverte restent lisibles
   et suivis.
6. **Cohérence règles, graphique, ordre** : la charge utile du déclencheur (unité d'entrée,
   configuration, niveaux) égale ce que la page dessine ; les chiffres de la cotation
   égalent la recommandation ; RR courant affiché et contrôle du minimum à la limite
   exacte de cotation inchangés ; ordre d'entrée limite IOC inchangé ;
   fixtures des pages et des cartes validées à 400 et 1 280 px.
7. **Dépendances retirées** : test de déploiement sur les unités installées, constante
   absente, aucun import de `detect` hors du paquet Momentum.
8. **Capacité** : test de coût bornant les lectures par heure ; relevé du lot 0.

#### Décisions demandées

- **D1** Les dix planches refaites sur l'UX actuelle, en une validation groupée ; en
  particulier la configuration Daily nommée dans le graphique 1h, sans étiquette nouvelle
  dans la colonne des prix, les lettres sur l'unité Daily.
- **D2** L'invalidation d'une configuration par sa définition (C ; l'extrême opposé de la
  bougie signal), toute autre invalidation écrite dans la stratégie, la clôture au-dessus
  de B n'invalidant pas par elle-même.
- **D3** Le devenir d'une recommandation ouverte (§3.5) : refus avant envoi sur
  invalidation, dans le contrôle existant ; inchangée sur expiration ou remplacement de
  l'attente ; règles gelées pour une position.
- **D4** Momentum : activation de v6 écrite au registre au déploiement du lot 6, constante
  retirée, archivage possible sans v7 ; v7 optionnelle ; retrait des unités par PR `deploy/`.
- **D5** Le budget en trois familles, les jours, la marge et la ligne d'arrêt au jour 18.

---

### 8. Avis critique, simplifications, limites

- **Le modèle est le bon** : il décrit ce que fait un trader discrétionnaire multi-unités,
  tient pour les six familles swing et supprime le flou de « timeframe principal ».
- **L'invalidation par définition est plus juste que ma règle précédente** : « entre C et
  B » est la condition de confirmation d'une structure, pas sa condition de survie ; la
  faire survivre à une cassure de B laisse aux entrées de continuation leur chance, et
  Momentum y trouve son fill. Le prix : une stratégie qui veut une entrée seulement dans la
  zone de repli doit l'écrire, ce que le Builder rend visible.
- **L'état « armé » reste le vrai coût** : un état persistant nouveau, son cycle (armé →
  entré / expiré / invalidé / remplacé / version retirée), sa visibilité dans l'aperçu, et
  le contrôle avant envoi. C'est lui qui explique l'essentiel de l'écart avec l'estimation
  initiale.
- **Stops larges** : une entrée 1H sur un stop Daily donne des stops de plusieurs pour cent
  (8,7 % dans l'exemple). C'est une propriété du modèle ; le contrôle existant du RR
  minimum au prix limite la filtre.
- **Lisibilité du 1H** : la configuration Daily se lit par deux lignes nommées dans le
  graphique, les lettres restent à un appui. C'est le point que la validation sur vrais
  écrans doit trancher.
- **Cas cher** : une configuration 1H sur tout l'univers consomme 2,5 à 3,2 minutes de
  budget par heure à 107 marchés ; à 330 marchés, 7 à 9 minutes. Les abonnements WebSocket
  sont l'alternative, hors périmètre.
- **Non traité volontairement** : tentatives multiples par configuration ; risque cumulé par
  thèse ; renommage du paquet `momentum_breakout` ; unités 15m ; plusieurs configurations
  armées par marché.

---

### Annexe — les dix planches (`boards/`, galerie `index.html`)

| Fichier | Planche | Largeur |
|---|---|---|
| `Main` | B · Builder, onglet Plan | 390 |
| `BuilderDaily` | A · Builder, onglet Plan | 390 |
| `EntrySheet` | B · feuille Entry | 390 |
| `TradeDailyOneH` | B · page Trade | 390 |
| `TradeDaily` | A · page Trade | 390 |
| `TelegramB` | B · liste et carte Telegram | 390 |
| `TimelineB` | B · chronologie | 1 240 |
| `TimelineA` | A · chronologie | 1 240 |
| `BuilderDesktop` | B · Builder, onglet Criteria et aperçu | 1 280 |
| `TradeDesktop` | B · page Trade | 1 280 |

Chaque planche existe en `.html` (source, feuille `app.css`) et en `.jpg` (capture par
Chromium sans tête à sa largeur). Les captures reprennent la mise en page actuelle des
pages réelles (références validées des livraisons 22 et 23) ; ce ne sont pas des écrans
réels, et leurs valeurs sont des exemples.
