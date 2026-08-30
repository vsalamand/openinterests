# OpenInterests · Document produit et plan d'exécution

Version 4, 29 août 2026. Intègre deux revues externes. Remplace les versions précédentes.

Deux lecteurs : Vincent, pour suivre où en est le produit, et l'instance Claude Code qui exécute.

---

# Partie 1 · Le cadre

## L'objectif final

**Construire un bot de trading autonome sur Hyperliquid qui, en continu, détecte les opportunités, prend les positions, les gère, et maximise le R net réalisé sous contraintes de risque.**

Le mot important est **en continu**. Le produit final n'est pas un moteur de recherche qui produit périodiquement des cartes. C'est un moteur de trading continu.

Les cartes, le hash, le replay, le veto et le pré-enregistrement ne sont pas le produit. Ce sont le **dispositif de contrôle et de mesure** autour du produit.

La boucle cible :

```
DONNÉES LIVE → DÉTECTION → SÉLECTION → POSITION CIBLE
     ↑                                        ↓
  JOURNAL ← RÉALISATION DU R ← GESTION ← EXÉCUTION HL
```

**« Optimiser le R » ne veut pas dire maximiser le R de chaque trade.** Cela veut dire maximiser l'espérance de R net sous contraintes de drawdown, exposition, corrélation, liquidité, friction, fréquence, risque de ruine et capacité d'exécution.

## Les trois étapes

| Étape | Phases | Question |
|---|---|---|
| **1 · Prouver l'edge** | 0 à 4 | Ce signal mérite-t-il d'être tradé ? |
| **2 · Construire le moteur** | 5 à 9 | Cet edge se transforme-t-il en R réel sur Hyperliquid ? |
| **3 · Faire tourner la boucle** | 10+ | Comment améliorer le R réel en continu sans surapprendre ni casser le système ? |

## La posture aujourd'hui

À l'étape 1, le projet ne cherche pas à faire passer une espérance négative en espérance positive.

**Il cherche à réfuter le plus vite possible l'hypothèse que le système a un edge.**

Six questions, dans l'ordre. À chaque étape, « non » tue ou simplifie.

1. Le système exécute-t-il ce qu'il prétend exécuter ?
2. Le détecteur apporte-t-il quelque chose au témoin mécanique ?
3. Le résultat survit-il aux coûts d'exécution réels ?
4. Le résultat survit-il hors échantillon ?
5. Le résultat survit-il sur Hyperliquid plutôt que sur Binance ?
6. Le résultat survit-il en réel ?

**Les phases 0 à 2 vérifient que l'expérience est valide. La phase 3 vérifie que l'hypothèse mérite de continuer. C'est le premier test économique du projet.**

## Type de trading · décision

**Intraday. Il le reste.** Bougies 5m, profil de volume, TPO, CVD, mécanique de liquidation. Les familles sweep-reclaim, cascade et capitulation fade sont des setups de liquidation.

La cadence de 4 à 5 cartes par semaine est un défaut, pas une caractéristique. Elle vient d'un seul instrument, BTC.

## Invariants

1. Zéro LLM dans le chemin de décision ou d'exécution.
2. Une seule fonction de résolution, importée par le gate et par le live. Aucune branche conditionnelle sur le mode.
3. Une carte publiée est immuable et hachée.
4. **Une carte refusée est résolue avec exactement le même snapshot d'information que si elle avait été gardée.** Sinon la comparaison gardées contre refusées est invalide.
5. Toute décision qui change un comportement produit une assertion vérifiée sur le VPS, pas en CI.
6. Aucune dépendance unique à GitHub Actions pour un mécanisme de surveillance.
7. Tout bug corrigé devient un test avant d'être corrigé.
8. La clé d'exécution ne dispose que des permissions de trading et n'est jamais la clé maître.
9. `UNKNOWN` n'est jamais traité comme `FLAT`.
10. **Le protocole expérimental n'est jamais modifié pour faire passer un critère d'acceptation.** Toute modification du protocole crée une nouvelle version, avec nouveau hash et nouveau pré-enregistrement, et invalide les résultats obtenus sous l'ancienne.

L'invariant 10 est le plus important du document. Le plus grand risque de ce projet n'est pas le code. C'est un système qui se modifie subtilement pour rendre son résultat acceptable.

## Le principe de preuve

**Affirmation → observable → preuve → horodatage.**

Exemple. « PolicyV2 est active » → observable : le champ de politique dans l'état de production → preuve : ligne de journal hachée → horodatage.

Beaucoup plus fort que « les tests sont verts ». La question de fin de phase n'est jamais « est-ce que ça compile ». C'est **« prouve que ça s'est exécuté »**.

---

# Partie 2 · Protocole statistique

Cette partie est contraignante. Claude Code ne choisit pas les estimateurs.

## Ce qui était faux dans les versions précédentes

Il était écrit qu'un écart de 0,05 R était détectable sur les données existantes. **Affirmation non calculée.** Retirée.

Il était écrit que 84 à 334 trades sont nécessaires. Chiffre dérivé d'un écart-type supposé, pas mesuré. À recalculer, pas à supprimer.

## Unité statistique · la correction la plus importante

**Unité descriptive : le trade. Unité d'inférence : la session.**

Procédure obligatoire pour toute comparaison :
1. Calculer le ΔR de chaque trade.
2. Agréger les trades au niveau session.
3. Tester la distribution des ΔR par session.
4. Bootstrapper les sessions.

Sans cela, trois cartes dans la même journée donnent trois fois plus de poids à cette journée.

**Conséquence à accepter avant de lancer quoi que ce soit :** le n d'inférence est le nombre de sessions, pas le nombre de cartes. Avec 131 sessions archivées, le n réel est de l'ordre de 131, pas de plusieurs centaines. C'est petit. Le verdict B de la phase 3 est un résultat probable par construction, et ce n'est pas un échec.

## Bootstrap · spécification

Pour les comparaisons appariées, l'unité de bootstrap est la **session**. À chaque réplication, les sessions sont tirées avec remise et **toutes les cartes d'une session sont conservées ensemble**. L'estimateur principal est la moyenne des différences de R par session.

Ne jamais bootstrapper au niveau trade. Cela recrée exactement le problème de clustering que la procédure corrige.

## Puissance

Le replay apparié réduit fortement la variance liée au marché. **Il ne crée pas de puissance statistique à lui seul.**

La taille d'échantillon nécessaire, exprimée **en sessions**, se calcule à partir de : la variance observée des différences de R par session, l'effet minimal recherché fixé à l'avance, une puissance cible et un niveau de confiance fixés à l'avance, et le nombre de comparaisons effectuées.

Aucun chiffre de puissance ne repose sur une valeur supposée.

## Découpe des données · locked holdout, verrouillé techniquement

| Ensemble | Part | Usage |
|---|---|---|
| Research | 60% | Exploration libre, réglage, itération |
| Validation | 20% | Confirmation d'une hypothèse pré-enregistrée |
| **Locked holdout** | 20% | **Ouvert une seule fois, pour la décision finale GO / NO-GO live** |

**Le verrouillage est technique, pas moral.** « Personne ne le regarde » n'est pas un mécanisme. Tôt ou tard un `load_dataset()` charge tout.

À construire en phase 1 :
- Trois répertoires séparés : `research/`, `validation/`, `holdout/`.
- Le chargeur de données du pipeline de recherche **ne peut pas lire `holdout/`**. Chemin absent de sa configuration, et test qui vérifie qu'une tentative de lecture échoue.
- Checksum du répertoire holdout calculé et journalisé au moment du gel.
- Ce checksum est revérifié au pre-live gate. S'il a changé, le holdout est brûlé et la décision live est bloquée.

**Toutes les décisions des phases 4 à 7 sont prises exclusivement sur research plus validation.** Le holdout est inaccessible au code de recherche, aux métriques, et à Claude Code.

## Trois types de tests, à ne jamais mélanger

**A · Validité.** Le code fait-il ce qu'on croit ? Parité replay/live, hash, résolution, réconciliation, reprise après crash, absence de leakage.

**B · Edge.** La stratégie crée-t-elle de la valeur ? Système contre témoin, gardées contre refusées, famille contre famille.

**C · Exécution.** L'edge survit-il au marché réel ? Fill, spread, slippage, frais, funding, latence, sélection adverse.

Un résultat de type B sans test de type C n'est pas un résultat économique.

## Définitions canoniques · 1R et R réalisé

Une seule définition dans tout le projet. À écrire en phase 1 et à ne plus changer sans nouvelle version du protocole.

**1R** = la perte maximale théorique d'une position individuelle au stop, dans la politique de gestion, avant corrélation et avant exécution.

**R du portefeuille** = somme des R des positions ouvertes, ajustée par la matrice de corrélation.

**R réalisé** = PnL net effectivement réalisé, divisé par le risque R initial. Le PnL net inclut : frais maker ou taker, **funding**, fills partiels, écart entre mark price et prix d'exécution, fermeture forcée éventuelle, et coûts de transfert ou conversion s'il y en a.

**Note funding, vérifiée dans la documentation Hyperliquid.** Le funding y est payé **toutes les heures**, à un huitième du taux 8h calculé, avec une composante d'intérêt fixée à 0,01% par 8h soit 0,00125% par heure. Le paiement se calcule sur le prix oracle spot, pas sur le mark price. Le cap est de 4% par heure.

Conséquence pour un système intraday : une position qui ne franchit aucune frontière horaire ne paie pas de funding, et une position tenue une à deux heures en franchit une ou deux. En régime normal le montant est négligeable devant 1R. En régime de funding extrême il ne l'est plus, et ces régimes sont précisément ceux de positionnement encombré que les setups de liquidation ciblent. Le funding entre donc dans le calcul du R réalisé, sans exception.

## Métriques obligatoires

Le R moyen ne suffit pas. `+0,12 R` avec un sigma de 0,4 et `+0,12 R` avec un sigma de 2,5 sont deux systèmes radicalement différents.

Toute sortie de test rapporte : espérance, médiane, variance, hit rate, payoff ratio, profit factor, max drawdown, pire journée, pire semaine, plus longue série perdante, perte de queue, et la **distribution complète des R**. Ventilé par régime, instrument et famille.

Et systématiquement, trois compteurs côte à côte : **N brut · N sessions · N effectif** après correction de corrélation. Exemple : trades 842, sessions 173, N effectif estimé 96. Rend la qualité de l'échantillon immédiatement visible.

## Edge minimal viable · critère économique

Un edge peut être statistiquement réel et économiquement sans intérêt.

Seuil à écrire avant la phase 3, combinant : espérance, largeur de l'intervalle, drawdown maximum toléré, turnover, friction, capacité, stabilité entre régimes.

Configuration à rejeter même si statistiquement positive : +0,08 R par trade, 100 trades par an, drawdown de 15 R, edge instable, intervention manuelle fréquente.

---

# Partie 3 · Où on en est

## Construit et fonctionnel

Pipeline complet en production sur VPS, sept étapes tracées. 1602 tests. Schéma de carte Pydantic avec hash SHA-256 canonique. `replay.walk()` importée par le gate et par le résolveur live. Registre de pré-enregistrement. Veto de backtest fonctionnel, a tué t1 sweep-reclaim à −0,166 R sur n=85. Exécution simulée avec modèle de fill et 4 politiques d'entrée. Bras témoins : contrôle mécanique 2R, bras nul, cartes refusées. `health_check` avec 25 contrôles dont 10 de vérification d'effet, smoke à 05:30 sur données réelles. `docs/CI-LIMITS.md`.

## Cassé ou non branché

- Le panel tourne contre une décision de coupure du 16/08. Trois chemins d'appel sans garde, dont un `if true`, plus `run-intraday.sh:138`.
- t5 à t8 n'ont jamais passé le veto. Quatre familles sur huit tournent sans avoir été jugées.
- `include_weekends` construit le 23/08, jamais lancé.
- La revue hebdomadaire ne se livre plus. Dépendance unique à GitHub Actions.
- Aucun ordre n'a jamais été envoyé. Le R papier est un estimateur non calibré.

## Le défaut central, mesuré

Cinq décisions testées au hasard, cinq trous entre la décision et le code qui s'exécute. La production exécute un état antérieur aux décisions, avec 8 à 13 jours de retard.

## L'observation la plus importante du projet

**Le R papier est un estimateur non calibré.**

Aujourd'hui : signal → backtest → R. Pas : signal → ordre → fill → R réel.

Le passage en réel ne sert donc pas d'abord à gagner de l'argent. Il sert à estimer le R réel comme fonction du signal, de l'exécution, des frais, du funding, de la latence, du fill et de la sortie.

---

# Partie 4 · Roadmap

| Phase | Contenu | Volume | Type |
|---|---|---|---|
| 0 | Intégrité : liaison décision vers code, panel, monitoring VPS | 3 jours | A |
| 1 | Moteur de recherche : politique, holdout verrouillé, métriques, permutation test, interfaces | 4 jours | A |
| 2 | Économie d'exécution : sonde de friction | 3 jours | C |
| 3 | **GO / NO-GO : système contre témoin mécanique** | 2 jours | B |
| 4 | Sélection : refusées, t5-t8, sizing et corrélation | 4 jours | B |
| 5 | Hyperliquid natif | 1 à 2 sem | B |
| 6 | Multi-instrument | 3 jours | B |
| 7 | Signaux conditionnels : spot/perp, puis options | 1 sem | B |
| 8 | Reconciliateur, kill switch, testnet | 2 sem | A |
| 8.5 | **Pre-live gate** | 1 jour | A |
| 9 | Micro-live et caractérisation complète de la friction | 30 jours | C |
| 10 | Boucle d'optimisation continue | après | — |

Volumes en jours pleins. À un ou deux jours par semaine, multiplier par trois ou quatre.

**Rien au-delà de la phase 4 ne se construit si la phase 3 échoue.**

---

# Partie 5 · Les phases

## Phase 0 · Intégrité

**0a. Couper le panel.** Le garde va dans `panel.py`, par destination, jamais par site d'appel. Vérifier aussi `run-intraday.sh:138`.

**0b. Liaison décision vers code.** Chaque décision consignée produit une assertion qui échoue tant qu'un effet observable n'est pas présent dans les journaux ou l'état. Pas « le code existe », pas « les tests passent ».

**0c. Balayage du journal des décisions** depuis le round 1. Pour chacune : quelle ligne qui s'exécute l'applique, et qu'est-ce qui le prouve à l'exécution. Taux de trouvaille observé : cinq sur cinq.

**0d. Monitoring d'exécution sur le VPS.** Pour chaque mécanisme vivant, la date de son dernier effet observable. Rouge au-delà de 48 heures.

*Critère : `health_check` ne peut plus passer au vert si un mécanisme livré n'a produit aucun effet depuis 48 heures. Vérifié sur le VPS.*

## Phase 1 · Moteur de recherche

**1a. Politique de gestion paramétrable.** Extraire la gestion en objet politique passé en argument à `replay.walk()`. L'invariant 2 ne bouge pas.

*Critère : la politique actuelle devient `PolicyV1` et reproduit les résultats existants à l'octet près sur les 131 sessions. Test de non-régression écrit avant le refactor.*

**1b. Découpe research / validation / holdout, avec verrouillage technique** tel que spécifié en partie 2. Checksum calculé et journalisé.

**1c. Module de métriques** produisant la batterie complète, avec bootstrap par blocs au niveau session et les trois compteurs N brut / N sessions / N effectif.

**1d. Mesure de la variance réelle**, au niveau session. Tous les calculs de puissance ultérieurs en dérivent.

**1e. Permutation test · détection de fuite.**

Détruire le lien entre le signal et le futur : conserver la distribution des setups, mélanger les horodatages ou les labels, rejouer, vérifier que l'edge disparaît.

**Si le système continue d'afficher un edge après permutation, quelque chose fuit.** Biais de sélection, erreur de résolution, ou corrélation accidentelle du protocole avec le futur. C'est un test de type A, et il passe **avant** la phase 3. Un GO/NO-GO sur un protocole qui fuit ne vaut rien.

**Le permutation test est nécessaire mais pas suffisant. Limite à comprendre.**

Si une feature est calculée avec de l'information future, l'information fuitée porte sur le **vrai** futur. Une fois les labels mélangés, elle ne prédit plus la cible mélangée, l'edge disparaît, et le test passe au vert alors que la fuite est toujours là. Elle ressortira en live.

Le permutation test attrape les fuites de protocole. Il n'attrape pas de façon fiable les fuites de feature.

**1e-bis. Audit point-in-time, test structurel et non statistique.**

Pour chaque feature qui entre dans une décision, prouver qu'au bar `t`, seules des données d'horodatage inférieur ou égal à `t` sont entrées dans son calcul. Test automatisé, pas une relecture.

Vecteurs à vérifier nommément dans ce dépôt :

- **Profil de volume et TPO.** POC, VAH et VAL calculés sur la session complète puis utilisés pour décider **pendant** cette session sont du lookahead. Il faut une value area en développement, recalculée à chaque bar.
- **Normalisation du CVD.** Tout z-score ou toute normalisation dont les statistiques sont calculées sur la session entière.
- **ATR et normalisation de volatilité.** Fenêtre qui inclut des bars postérieurs à `t`. Point critique, la phase 6 normalise les seuils en ATR.
- **Statistiques de scaling ajustées sur l'ensemble du dataset.** Le classique. Toute normalisation ajustée sur research plus validation contamine les deux.
- **Niveaux de swing et confirmation de reclaim.** Le sweep d'un plus haut antérieur est légitime. La confirmation du reclaim doit être datée du bar où elle est observable, pas du bar où elle devient évidente.
- **Labels de régime, s'il en existe.** Probabilité filtrée, jamais lissée. Une probabilité d'état conditionnée à l'ensemble des données, futur compris, est la forme la plus courante et la plus invisible du lookahead : le backtest est parfait, le live ne l'est pas.

*Critère : un test qui échoue si une feature de décision lit une donnée postérieure à son horodatage de décision. Vert obligatoire avant la phase 3.*

**1f. Interfaces d'exécution, définies mais non connectées.** `Target`, `Order`, `Fill`, `Position`, `ExchangeState`. Sans Hyperliquid derrière. L'implémentation arrive en phase 8, mais définir les contrats maintenant évite un gros chantier d'exécution découvert à la fin.

**1g. Définitions canoniques de 1R et du R réalisé**, écrites et hachées.

## Phase 2 · Économie d'exécution · sonde de friction

**Pourquoi avant le balayage de politiques.** Le classement des politiques dépend de la friction. Une politique à prise partielle et trailing génère plus d'allers-retours qu'une cible fixe. Si `FRICTION_R = 0.20` est faux d'un facteur deux, le balayage classe dans le mauvais ordre.

**Ce que « friction » ne doit pas vouloir dire.** L'écart entre le mid au moment de la décision et le prix de fill mélange sept choses. Ce n'est pas une mesure.

**Décomposition obligatoire.** Implementation shortfall global, puis séparément : spread capturé, frais et rebate, funding applicable, slippage, market impact, latence, sélection adverse à +1s / +5s / +30s, probabilité de fill, temps jusqu'au fill.

**Le piège du maker.** Un ordre passif qui ne se remplit que lorsque le marché revient contre toi produit un échantillon de fills sélectionné. On conclut « maker moins cher » alors que le coût réel inclut les trades non obtenus.

**Formulation obligatoire du modèle économique maker :**

```
E[R] = P(fill) × E[R | fill] + P(no fill) × R_opportunité
```

Le second terme est difficile à estimer, mais il doit exister dans le modèle. Sans lui, le système peut « améliorer » son R par trade en sélectionnant simplement les situations où ses ordres ont bien voulu se remplir.

**Règle opérationnelle : la comparaison maker contre taker se fait au niveau de la décision, pas au niveau des fills. Une opportunité non remplie reste une observation du bras maker.**

**« Passer en passif est le plus gros gain de R disponible » est une hypothèse, pas une conclusion.** Plausible parce que Hyperliquid ne facture aucun gas sur les placements, annulations et modifications, et que l'écart maker/taker y est réel. Reste à démontrer.

**Ampleur de la sonde, en deux temps.**

- *Maintenant, avant la phase 3 :* smoke test de 30 à 50 ordres. Objectif : **détecter une incompatibilité grossière avec l'hypothèse de 0,20 R et identifier les principaux postes de friction.** Pas produire une distribution. Ne pas transformer le smoke test en mini-étude statistique.
- *Phase 9, après le GO :* 100 à 300 fills minimum, ventilés par instrument, heure, régime de volatilité, taille relative au carnet, maker contre taker.

Justification de la scission : dépenser du capital réel à caractériser finement la friction d'un système qu'on peut tuer en phase 3 est du gâchis.

## Phase 3 · GO / NO-GO · le système bat-il son témoin ?

**Le premier test économique du projet.**

Le bras témoin mécanique 2R existe et tourne. Un constat rapporté indique qu'il battait la sélection discrétionnaire. Jamais instruit.

Rejouer avec le témoin mécanique et avec le système complet, même politique de sortie, même friction mesurée, comparaison appariée au niveau session, sur research puis validation. Le holdout reste fermé.

**Trois verdicts, pas deux.**

| Verdict | Condition | Suite |
|---|---|---|
| **A · Edge démontré** | ΔR au-dessus du seuil minimal viable, validation positive, intervalle compatible avec un edge positif | Continue |
| **B · Edge non démontré** | Résultat positif mais intervalle trop large | Voir ci-dessous |
| **C · Edge réfuté** | Résultat suffisamment négatif pour rendre l'hypothèse économiquement peu crédible | Mort de la couche détection/sélection. Le bon système est le témoin, et les phases suivantes se font avec lui |

« Le système ne fonctionne pas » et « nous n'avons pas la puissance pour le démontrer » sont deux résultats différents.

**Ce que fait exactement le verdict B.** Pas « retour à la collecte », qui n'est pas opérationnel et s'interprète trop facilement comme « ajoutons des features ».

Le verdict B signifie précisément : **continuer le flux live papier jusqu'à atteindre le nombre de sessions pré-défini par le calcul de puissance, sans aucune modification du signal, de la sélection ou de la gestion pendant cette période.** Le système est gelé. Seul l'échantillon grandit. Aucune nouvelle couche de signal n'est autorisée.

## Phase 4 · Sélection et risque

**4a. Analyse des cartes refusées.** Rejouer les refusées avec la même politique que les gardées, et sous l'invariant 4 : même snapshot d'information. Vérifier explicitement que les refusées n'ont pas été générées avec de l'information postérieure à la décision. Sinon le comparatif est invalide.

Trois issues : le filtre crée de la valeur et on le durcit, il en détruit et on le supprime, il ne marche que sur certaines familles et on le rend conditionnel.

**4b. Veto sur t5 à t8.** Étendre `veto22.DETECTORS` de {t1..t4} à t5-t8, avec `build_states21(include_weekends=True)`. Environ 52 jours de week-end. Utiliser la politique retenue. Ne pas retoucher t1-t4.

**4c. Sizing et corrélation.**

`LIVE_POLICY = "cap5"` est une métrique de **capacité**, pas de **risque**. Cinq cartes dans le même sens ne sont pas cinq positions à 1 R, c'est une position à 5 R.

Le portefeuille est plafonné en risque, pas en nombre de trades. Budget de R brut, réparti entre instruments avec pénalité de corrélation, selon les définitions canoniques de la partie 2. Mesure de la corrélation réalisée par régime. Rejeu apparié ancien contre nouveau sizing, avec drawdown maximum recalculé.

BTC, ETH et SOL sont extrêmement corrélés précisément dans les régimes où les setups de liquidation apparaissent.

## Phase 5 · Hyperliquid natif

**Avant le multi-instrument, délibérément.** Le signal doit être construit sur le marché où l'événement économique s'exécute.

Le CVD Binance décrit les takers de Binance, pas ceux du carnet contre lequel on trade.

**À construire :** bougies et carnet HL natifs, trades natifs, CVD natif, profondeur de carnet à la taille tradée.

**Comment comparer Binance et HL sans casser l'appariement.** Changer la source du signal change les événements détectés. On ne peut pas apparier le trade Binance numéro 37 avec le trade HL numéro 42 : ce ne sont pas le même événement.

Protocole correct : à chaque horodatage, calculer le signal Binance et le signal HL, la décision Binance et la décision HL, puis comparer les résultats **conditionnellement aux mêmes fenêtres d'opportunité**. L'unité de comparaison est la fenêtre, pas le trade.

**La carte de liquidation est une hypothèse de donnée, pas un acquis.**

Le niveau de liquidation dépend du mode de marge, du collatéral, des autres positions du compte et du cadre de marge de la venue. Les positions ouvertes sont observables ; les niveaux de liquidation fiables ne le sont pas mécaniquement.

Mini-phase préalable, verdict binaire : **peut-on reconstruire une pression de liquidation en point-in-time depuis l'état Hyperliquid ?** Si non, la carte de liquidation sort du plan.

**Inconnue bloquante à lever en premier :** profondeur de l'historique Hyperliquid. Si l'historique est court, les 131 sessions Binance ne transfèrent pas et le gate doit être reconstruit.

## Phase 6 · Multi-instrument

Étendre à ETH, SOL et deux ou trois perps majeurs liquides sur Hyperliquid.

**Formulation correcte de l'apport.** Le multi-instrument augmente le nombre d'observations potentielles et permet de tester la **transférabilité** de l'edge. C'est une extension de population, pas quatre fois plus d'observations indépendantes.

Les instruments sont corrélés, donc les observations ne sont pas indépendantes. Et un même détecteur sur un autre marché n'est pas la même distribution : microstructures, liquidités, réactions aux liquidations, distributions de funding et comportements de session diffèrent.

Contraintes : seuils normalisés en ATR ou en pourcentage, jamais en absolu. Journalisation par instrument. Veto rejoué par instrument.

*Critère : transférabilité mesurée par instrument, et cadence rapportée en N brut / N sessions / N effectif.*

## Phase 7 · Signaux conditionnels

Deux niveaux, chacun conditionné à la contribution marginale du précédent.

**7a · Positionnement spot contre perp.** Basis perp contre spot comme indicateur de longs encombrés. Divergence CVD spot contre CVD perp : si les perps achètent pendant que le spot vend, c'est de la mousse à effet de levier qui va se faire liquider. Ratio de volume spot contre perp.

**7b · Conditionnement de régime par les options.** Conditionneur, jamais détecteur.

**Formulation prudente, obligatoire.** Ne pas écrire « GEX positif implique retour à la moyenne » comme une mécanique établie. La formulation correcte est : dans certaines configurations d'open interest, de spot, de maturité et de positionnement dealer, les flux de couverture peuvent modifier le profil de convexité du marché. La relation entre GEX et comportement du BTC est une **hypothèse empirique à tester**, pas un mécanisme acquis.

Trois réserves à documenter dans tout résultat : le GEX crypto est structurellement plus faible que le GEX actions, le flux de couverture des dealers y représentant une fraction bien plus petite du volume. Le GEX n'est pas observable, il s'estime depuis l'open interest en supposant qui est long et qui est court. Les effets se concentrent autour des expirations Deribit du vendredi 08:00 UTC.

**Inconnue bloquante :** sans historique de chaîne d'options Deribit exploitable en point-in-time, le GEX n'est pas rejouable et l'hypothèse n'est pas testable.

**Discipline anti-surapprentissage.**

Risque nommé : le système n'a pas d'edge, on ajoute des features, on trouve un sous-ensemble qui marche, on raconte une histoire.

1. Trois hypothèses maximum pour toute la phase, chacune pré-enregistrée avec sa direction et son mécanisme avant le premier run. Pas de balayage de combinaisons.
2. Une hypothèse qui ne survit pas à la validation est abandonnée, pas reformulée.
3. Aucune option tant que 7a n'a pas démontré une contribution marginale mesurable.

## Tableau de contribution marginale

À tenir à jour et publier à chaque phase.

| Couche | ΔR validation | IC | Verdict |
|---|---|---|---|
| Témoin mécanique | référence 0 | | |
| + détecteur | | | |
| + filtre de sélection | | | |
| + sizing corrigé | | | |
| + données HL natives | | | |
| + multi-instrument | | | |
| + spot/perp | | | |
| + options | | | |

**Trois verdicts, comme en phase 3. Absence de preuve n'est pas preuve d'absence.**

- **Acceptée** : contribution au-dessus du seuil économique minimal, validation compatible.
- **Rejetée** : contribution négative au-delà d'un seuil pré-déterminé. Retrait définitif.
- **Indéterminée** : intervalle trop large. Pas de décision favorable, la couche n'entre pas en production, mais pas de suppression définitive non plus.

## Phase 8 · Reconciliateur, kill switch, testnet

**Le reconciliateur est un composant de sécurité, pas de la plomberie.**

Le détecteur cesse d'émettre un ordre. Il émet une **position cible**. Une boucle continue lit l'état réel, le compare à la cible, émet les deltas. Idempotente. Elle implémente les interfaces définies en 1f.

**Machine à états :** `TARGET → SUBMITTED → PARTIAL → FILLED → RECONCILED`, avec `CANCELLED` et `UNKNOWN`.

**`UNKNOWN` n'est jamais `FLAT`.** Si le bot perd le WebSocket après avoir envoyé un ordre, il ne suppose jamais que l'ordre n'est probablement pas passé. Il reconstruit l'état réel depuis l'exchange avant toute nouvelle action. C'est le bug qui coûte le plus cher en trading automatisé.

**Kill switch, avant le premier ordre testnet :** position maximum, exposition brute maximum, perte quotidienne maximum, drawdown maximum, ordres par minute maximum, arrêt sur données périmées, arrêt sur déconnexion WebSocket, timeout de réconciliation, contrôle de cohérence de prix, divergence oracle/index, annulation d'urgence de tous les ordres.

**Dead man's switch natif.** Hyperliquid expose `scheduleCancel`, documenté comme dead man's switch, disponible dans le SDK Python officiel via `schedule_cancel()`. Il annule tous les ordres ouverts à un horodatage futur.

**Réserve vérifiée :** la fonction est soumise à un seuil de volume tradé sur le compte, avec un refus explicite tant que le volume minimum n'est pas atteint. Le seuil exact est à vérifier dans la doc courante. À petite taille elle sera probablement indisponible. **Un équivalent côté client est obligatoire ; le dead man's switch natif ne compte que comme couche supplémentaire.**

**Connexion Hyperliquid.**

Agent wallet (API wallet). La documentation indique qu'elle signe les opérations de trading et non les retraits. Un compte peut avoir une wallet approuvée non nommée et jusqu'à trois nommées. Une agent wallet par stratégie, pour isoler les nonces.

Ne pas traiter cette propriété comme acquise sur la foi d'un résumé : **vérifier le jeu exact de permissions dans le test de sécurité, avec une tentative explicite de retrait qui doit échouer.**

Trois pièges documentés :
1. Pour interroger l'état du compte, passer l'adresse du compte maître ou du sous-compte, pas celle de l'agent. Sinon les résultats reviennent vides.
2. Le chain id diffère entre testnet et mainnet. Un signeur qui marche en testnet renvoie `INVALID_SIGNATURE` en mainnet.
3. Les nonces ne sont pas séquentiels. Les 100 plus hauts sont conservés par signer, chaque nonce dans une fenêtre de T−2j à T+1j.

Outillage : `pip install hyperliquid-python-sdk`. Testnet `api.hyperliquid-testnet.xyz`, mainnet `api.hyperliquid.xyz`.

Premier test : appel info sans authentification, puis ordre limite loin du mid qui repose, vérification dans `openOrders`, puis annulation. Cet aller-retour exerce la signature, les nonces et les arrondis.

**L'adresse du compte d'exécution est configurable, jamais en dur.**

*Critère : sept jours testnet sans intervention manuelle, avec coupure volontaire du VPS pour vérifier la reprise, et un test qui vérifie que `UNKNOWN` déclenche une reconstruction d'état.*

## Phase 8.5 · Pre-live gate

Liste fermée. Tout point non coché bloque le passage en mainnet. Un jour de travail, exécutée d'un bloc, résultat haché et journalisé.

- [ ] **Checksum du holdout identique à celui du gel.** Preuve qu'il n'a été ni consulté ni modifié.
- [ ] Commit déployé identique au commit hashé de référence
- [ ] Politique hachée
- [ ] Stratégie hachée
- [ ] Kill switch déclenché volontairement et vérifié
- [ ] Position maximum testée
- [ ] Perte maximum testée
- [ ] Coupure WebSocket testée avec position ouverte
- [ ] État `UNKNOWN` provoqué et résolu par reconstruction
- [ ] Redémarrage VPS testé avec position ouverte
- [ ] Cancel-all testé
- [ ] **Tentative de retrait avec l'agent wallet, refusée**
- [ ] Compte maître correctement identifié dans les appels info
- [ ] Sept jours testnet complets
- [ ] Aucun ordre orphelin sur la période
- [ ] Aucun état impossible dans la machine à états
- [ ] Monitoring VPS fonctionnel et vérifié
- [ ] **Clé maître absente du serveur**

## Phase 9 · Micro-live

**L'objectif n'est pas de gagner. C'est de calibrer l'estimateur.**

Caractérisation complète de la friction : 100 à 300 fills, ventilés par instrument, heure, régime de volatilité, taille relative au carnet, maker contre taker. Décomposition complète de la phase 2, funding inclus. Recalcul de tout l'historique avec la distribution mesurée.

L'espérance peut changer de signe. C'est la seule chose qui le dira.

**Décision finale.** C'est ici, et seulement ici, que le locked holdout est ouvert. Une fois.

## Phase 10 · Boucle d'optimisation continue

Ne pas construire avant la phase 9. Cette section fixe la règle, pas le détail.

**Règle fondamentale : le bot ne s'auto-modifie jamais directement à partir de ses résultats live.**

La boucle autorisée :

```
DONNÉES LIVE → TRADES + FILLS + CONTEXTE → R RÉALISÉ → DIAGNOSTIC
   → HYPOTHÈSE PRÉ-ENREGISTRÉE → REPLAY → VALIDATION
   → PAPER / SHADOW → APPROBATION → PRODUCTION
```

Ce n'est pas un modèle qui optimise ses paramètres. C'est le cycle hypothèse → décision figée → exécution → R réel → apprentissage → nouvelle hypothèse, avec séparation nette entre recherche et production.

Sans cette règle, on fabrique un système qui optimise continuellement son backtest plutôt que son R réel.

Note : à ce stade le holdout initial est brûlé. La boucle continue a besoin d'une politique de renouvellement du holdout, à écrire à ce moment-là.

---

# Partie 6 · Ce qu'on supprime, gèle et arrête

## À supprimer

**Le panel et le comex.** Décision du 16/08 jamais appliquée, 13 jours de dérive. Boucle auto-référentielle.

**Le cycle quotidien en sept étapes comme rythme.** 06:33 est un rythme de produit éditorial. Un système d'exécution a une boucle continue. Les étapes deviennent des fonctions appelées par la boucle.

**Le harvest X comme source d'alimentation.** Bruit non reproductible, dépendance fragile, appel LLM à maintenir. Le bras témoin X du 23/08 reste, mesuré à part.

## À geler

**Le brief et son bot Telegram.** Déjà en shadow. Ne pas rallumer.

**Le sizing différencié par famille.** Demande une espérance par famille, donc de l'échantillon.

## À arrêter comme pratique

**Optimiser la cadence d'émission des cartes.** La source d'apprentissage est le replay apparié.

**Décider quoi que ce soit sur la sortie du round live.** Douze résolutions, `PERSIST_N` à 16 par côté. Tirage au sort.

**Ajouter des familles.** Huit existent, quatre jamais jugées.

**Faire dépendre un mécanisme de surveillance de GitHub Actions.**

## À garder absolument

Le journal haché append-only. Le pré-enregistrement. Le contrat de résolution. Les contrôles d'effet et le smoke à 05:30. `CI-LIMITS.md`. La règle d'une fonction unique importée par le gate et le live. La doctrine du veto. Les bras témoins.

---

# Partie 7 · Monitoring en production

| Question | Arrive en | Pourquoi pas avant |
|---|---|---|
| Est-ce que ça tourne ? | Phase 0 | C'est le défaut central, cinq trous sur cinq tests |
| Est-ce que ça fait ce que je crois ? | Phases 8 et 9 | La dérive de réconciliation n'existe pas avant le reconciliateur |
| Est-ce que je gagne ou je perds ? | Phase 9 | La courbe d'equity n'existe pas avant le premier ordre réel |

Trois écrans distincts. Un tableau qui mélange « le cron n'a pas tourné » et « je suis en drawdown » ne permet de réagir correctement à ni l'un ni l'autre.

## Question 1 · Est-ce que ça tourne ?

Pour chaque mécanisme vivant, la date et l'heure de son dernier **effet observable**. Pas de son dernier déploiement. Rouge au-delà de 48 heures.

## Question 2 · Est-ce que ça fait ce que je crois ?

Dérive de réconciliation : position voulue contre position réelle, à chaque cycle. Toute divergence non résolue est une alerte. Nombre d'états `UNKNOWN` et leur temps de résolution.

Friction réelle contre friction modélisée, par trade, décomposée, funding inclus.

Distribution des cartes non résolues. Une carte retirée du recensement plutôt que comptée à zéro est le bon réflexe, mais si ces retraits se concentrent sur les séances volatiles, l'espérance mesurée est gonflée. **Ce test n'a jamais été fait.**

## Question 3 · Est-ce que je gagne ou je perds ?

Courbe d'equity. Drawdown courant en pourcentage du seuil de kill switch. Exposition brute en R, pas en nombre de positions. Batterie complète de métriques, avec N brut / N sessions / N effectif, ventilée par famille, instrument et régime.

## Alertes, trois niveaux

**Réveille-moi la nuit :** kill switch déclenché, dérive de réconciliation non résolue, `UNKNOWN` persistant, perte de connexion avec position ouverte, drawdown au-delà du seuil.

**Message du matin :** mécanisme sans effet depuis 48 heures, carte non résolue au-delà du délai, friction réelle qui s'écarte durablement du modèle.

**Rapport hebdomadaire :** batterie complète, tableau de contribution marginale, décisions prises et leur effet vérifié.

## Contrainte d'architecture

Le monitoring tourne sur le VPS. L'instrument qui détecte les défauts de liaison ne peut pas avoir un point de défaillance unique hors de la machine qu'il surveille.

---

# Partie 8 · Ce qu'on ne fait pas

- Pas de réécriture, pas de migration vers un moteur tiers, pas de refactor esthétique.
- Pas de nouvelle famille de setup.
- Pas de plateformisation.
- Pas de vault Hyperliquid. Un compte perso produit déjà une courbe on-chain publique et vérifiable par adresse. Le vault coûte des frais de création élevés, bloque une part du capital, et attire une TVL nulle sans track record.
- Pas de rallumage du brief.
- Pas de couche de signal au-delà de la phase 4 si le verdict de phase 3 est B ou C.
- **Pas de nouvelle version de ce document avant que la phase 3 soit exécutée.**

Si un chantier hors liste semble nécessaire, le dire et argumenter. Ne pas le faire.

## Format de travail

- Une phase à la fois, dans l'ordre. Pas de travail parallèle.
- À chaque fin de phase : le critère d'acceptation, et la preuve qu'il est atteint sur le VPS, pas en CI.
- Si un choix semble discutable, poser la question plutôt que trancher seul.
- Toute affirmation suit le format : affirmation → observable → preuve → horodatage.
- **Invariant 10 : le protocole ne se modifie jamais pour faire passer un critère. Une modification du protocole crée une nouvelle version hachée et invalide les résultats antérieurs.**
