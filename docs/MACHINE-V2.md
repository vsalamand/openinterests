# OpenInterests Machine V2 — architecture opérationnelle · GELÉE (R3)

2026-09-01. Mandat Vincent 2026-09-01. Chaîne de revue ChatGPT, entièrement
pré-outcome : **R0 → GO WITH CONDITIONS** (3 conditions : correction
séquentielle fondée sur le plan ; philosophie de sélection machine-wide
explicite ; terminal S4 désambiguïsé) — intégrées en R1 ; **R1 → GO FREEZE
WITH ONE AMENDMENT** (champion = comparateur obligatoire, jamais hard gate
d'accès au pari borné) — intégré ici, avec les contrôles diagnostiques S2 et
la clause de finalité (§1.0). **Gelé** : sha256 dans `docs/v5/FREEZE.json`,
ligne `machine-v2-freeze` dans `PREREGISTRATIONS.jsonl`. Invariant 10/19 :
toute modification est une nouvelle version hashée qui invalide l'antérieur.
**L'exécution (harnais, tests, pipelines) est un mandat séparé, confié à
partir de cette spec — rien de tel n'est construit ici.**

**Hors scope, réaffirmé :** M1-C1 continue sous son protocole gelé
(`EXPERIMENT-3-M1-PROTOCOL.md`, amendé A1) — aucun code, gate, protocole
modifié, aucun outcome lu hors regards prévus. Exp1/Exp2 restent clos.
Holdout-2 reste scellé. Ce document ne propose aucun signal, ne lance aucun
backtest, ne construit aucun code.

**R3 (2026-09-01, mandat Vincent « dernière modification avant freeze »).**
Deux ajouts normatifs. **§1.0bis North Star & Operating Metrics** :
cap économique, cinq métriques primaires définies sur les sources
append-only, règle de gouvernance des tâches, M1-C1 hors chemin critique.
§1.0 et §4.2 renvoient désormais à §1.0bis. **§5bis Migration legacy** :
règle générale (décision Vincent après revue ChatGPT, même jour) corrigeant
une erreur de classification du throttle §5 — la ré-instanciation V2, une
seule fois, à règle strictement identique, d'un candidat gelé avant V2 et
encore vivant ne consomme pas le quota mensuel de nouveaux gels, qui
continue de s'appliquer intégralement aux nouvelles hypothèses ; ensemble
éligible fermé au gel : {M1-C1}. **Rien d'autre ne change** :
stages, gates, kills, seuils, budgets (§2–§6) et l'amendement champion R1
(déjà intégré en R2 — §1.1, §S5) sont repris à l'identique. R3 remplace R2
(sha256 `49e884e2…`, commit `1fe00b3`) ; **aucun résultat n'est invalidé** —
aucun candidat n'a traversé le pipeline V2. Le harnais E1/E2 a été construit
contre R2 : ses tests n'épinglent pas le hash de la spec et R3 ne change
aucun comportement qu'ils prouvent ; sa docstring et la ligne KPI de la
Control Tower citent encore R2 (§7.7, différé).

---

## 1 · Architecture cible

### 1.0 Finalité — le KPI de la machine (revue R1, clause de garde)

**Le KPI économique de la machine n'est PAS son taux de kill.** S0-S3 sont
des filtres dont l'unique raison d'être est de minimiser le temps et le
capital gaspillés **avant le vrai trading**. Le centre de la machine est
S4/S5, et ses indicateurs — publiés dans la Control Tower, revus à chaque
readout machine — sont **les cinq métriques primaires du §1.0bis** (R3 ;
la liste R2 de cette clause est remplacée, pas complétée).

Une machine excellente pour tuer des candidats mais lente à engager du
capital réel est un **échec** au regard du cap OpenInterests. Quand un
arbitrage de conception oppose une protection marginale à du
time-to-micro-live, la charge de la preuve est sur la protection (les
protections non négociables restent §1.2 et les invariants — tout le reste
se justifie contre cette clause).

### 1.0bis North Star & Operating Metrics (R3 — normatif)

*Objet : que le cap économique ne dépende ni de la mémoire d'une
conversation ni du modèle actif. Cette section est canonique — §1.0 et
§4.2 y renvoient. Elle ne modifie aucun stage, gate, kill, seuil ni budget
des §2–§6.*

**North Star.** Maximiser le R net réel et durable du portefeuille et la
vitesse d'amélioration de ce R, sous contraintes de drawdown, capital,
capacité, temps et complexité opérationnelle. Le research, les stress
tests, le shadow et les kills sont des **moyens de réduire le coût de
l'information**. Ils ne sont jamais des objectifs de la machine.

**Métriques primaires.** Mesurées sur les sources append-only (registre,
pré-enregistrements, journal de fills réels) — jamais déclarées.
`UNKNOWN` tant qu'elles ne sont pas mesurables, jamais 0.
`programme_open` = `ts` de la ligne `program_open` du programme dans
`PREREGISTRATIONS.jsonl`.

| # | Métrique | Définition opérationnelle | Source |
|---|---|---|---|
| 1 | **R net réel du portefeuille** | `R_an` sur fills réels, net des frais, du funding et du slippage réalisés | journal de fills réels S4/S5 |
| 2 | **Time-to-first-real-risk** | `programme_open` → premier fill réel en S4. L'entrée en S4 au registre n'arrête pas l'horloge : c'est le fill | prereg → journal de fills |
| 3 | **Time-to-economic-verdict** | `programme_open` → première transition registre d'un candidat du programme vers KILL, INDÉTERMINÉ ou production (S5). Un programme dont S1 ne produit aucun candidat est clos par KILL | prereg → `REGISTRY.jsonl` |
| 4 | **R improvement velocity** | variation de (1) entre deux readouts machine consécutifs, rapportée au temps écoulé ; `UNKNOWN` avant deux readouts | readouts machine |
| 5 | **Capital maximal perdable par verdict** | somme des `capital_max_loss_usd` déclarés à l'entrée de chaque palier S4/S5 du candidat, à la date de son verdict | `REGISTRY.jsonl` |

**Diagnostiques uniquement** : taux de kill, nombres de backtests, de
candidats, d'essais et de signaux. Ils se publient (§4.2, santé machine),
ils ne se pilotent pas. Le *time-to-scale* de R2 devient secondaire,
subsumé par 3 et 4.

**Règle de gouvernance.** Toute nouvelle tâche (mandat, PR, ligne de
pré-enregistrement) identifie explicitement :

- l'**incertitude décisionnelle** qu'elle réduit ;
- la **métrique primaire** qu'elle améliore ou protège.

Une tâche qui améliore uniquement la sophistication du research et retarde
le capital réel sans réduction matérielle du risque : **défaut = ne pas
faire**. Cette règle arbitre entre tâches ; elle ne lève jamais §1.2, les
invariants, le registre de pré-enregistrement, ni un kill déclenché.

**M1-C1** reste grandfathered (protocole propre, `EXPERIMENT-3-M1-PROTOCOL`
A1) et **ne constitue pas le chemin critique de Machine V2** : le chemin
critique est le premier candidat V2 — ré-instanciation legacy (§5bis) ou
programme ouvert en S0 sous cette spec — jusqu'à son premier fill réel
(métrique 2).

### 1.1 Les objets

| Objet | Définition | Identité |
|---|---|---|
| **Programme** | Une famille de mécanisme (ex. M1 = pression de positionnement, M2 = options, M3 = carnet) | nom + memo de mécanisme hashé |
| **Candidat** | Une règle exécutable issue d'un programme | sha256 du bundle (règles + paramètres + témoins + signe attendu). **Toute modification = nouveau candidat, nouveau T0, preuve antérieure annulée** |
| **Champion** | Candidat ayant atteint S5-SCALE ; production protégée | même identité, immuable. Se fait concurrencer, jamais retoucher : comparateur publié pour tout challenger, décisionnel à l'allocation marginale seulement (S5.5) |
| **Harnais** | Plomberie partagée, construite une fois : moteur exp1 (univers PIT, 3 fills, bootstrap, résolution unique), témoins standard, batterie de stress, shadow runner, registres | versionné, golden-pinné — jamais spécifique à une expérience |

### 1.2 Le principe de non-contamination, généralisé

1. **L'historique ne confirme jamais.** Toute donnée antérieure au T0 d'un
   candidat sert à deux choses seulement : explorer (S1) et casser (S2).
   La confirmation vit strictement post-T0 (forward), comme M1.
2. **Une fenêtre regardée avec outcomes par quiconque est brûlée pour tout le
   monde** (le chercheur est unique : Claude — la contamination passe par sa
   mémoire, pas seulement par le code). Tenue dans `DATA-EPOCHS.md`.
3. **Holdout-2 reste scellé** : réserve machine unique, ouvrable une seule
   fois, sur décision Vincent, pour un usage qui sera pré-enregistré avant
   ouverture. Aucun stage du pipeline n'y a droit par défaut.
4. **La recherche ne touche jamais un gelé** : candidats gelés, champions et
   leurs journaux vivent sous des chemins que S1 n'importe jamais ; toute
   correction d'infra sur un gelé qui change la sémantique du signal = nouveau
   candidat (retour S2).

### 1.3 Ce qui change par rapport à M1 (doctrine, pas rétroactif)

| M1-C1 (conservé tel quel) | Machine V2 (challengers futurs) |
|---|---|
| Shadow = 8 semaines minimum, porteur de la preuve paper | Shadow = validation **technique** (parité data/code), durée minimale ; la preuve paper longue est remplacée par le **stress historique S2** |
| Regards calendaire + N | Regards du micro-live pilotés par **N d'abord** (time-to-information) |
| Protocole écrit par expérience | Stages, gates et artefacts **standardisés** ; un protocole par candidat = une instanciation de paramètres, pas une réécriture |
| Micro-live après confirmation paper | Micro-live dès que les incertitudes restantes sont **live-only** et la perte max bornée — c'est une expérience d'information, pas une récompense |

---

## 2 · State machine des stages

```mermaid
flowchart LR
    S0["S0<br/>MÉCANISME"] -->|PASS| S1["S1<br/>EXPLORATION<br/>RAPIDE"]
    S1 -->|"candidat gelé (T0)"| S2["S2<br/>STRESS<br/>HISTORIQUE"]
    S2 -->|PASS| S3["S3<br/>SHADOW<br/>TECHNIQUE"]
    S3 -->|"PASS + GO Vincent"| S4["S4<br/>MICRO-LIVE<br/>BORNÉ"]
    S4 -->|"preuve réelle"| S5["S5<br/>SCALE<br/>(champion)"]
    S0 & S1 & S2 & S3 & S4 & S5 -.->|KILL| K["☠ KILLED<br/>(verdict publié)"]
    S2 -.->|"KILL, budget S1 restant"| S1
    S4 -.->|indéterminé terminal| I["INDÉTERMINÉ<br/>DÉFINITIF"]
```

Statuts d'un candidat dans le registre : `EXPLORING → FROZEN → STRESSED →
SHADOW → MICRO_LIVE → CHAMPION | KILLED | INDETERMINATE`. Aucune autre
transition. Un retour en arrière n'existe pas : un candidat modifié est un
candidat neuf.

### S0 · MÉCANISME

1. **Objectif** : établir qu'un edge *devrait* exister — qui perd de l'argent
   en face, pourquoi ça persiste, sur quel horizon, avec quelle capacité — et
   que le substrat de données est acquis ou acquérable dans le plafond.
2. **Inputs autorisés** : structure de marché, littérature, registre
   `BRIQUES.md`, inventaire de données (existence/couverture, **jamais les
   outcomes**). Zéro backtest.
3. **Outcomes** : aucun ne peut être produit — rien à sceller.
4. **Modifiable** : tout (c'est un memo).
5. **Gelé en sortie** : le memo de mécanisme (question décisionnelle,
   falsifieurs, substrat déclaré + exclusions, budget S1 : essais + jours).
6. **Gate** : PASS = mécanisme falsifiable + adversaire identifié + données à
   coût ≤ plafond + capacité plausible. KILL = pattern sans mécanisme, coût
   hors plafond, ou redite d'une hypothèse tuée sans information nouvelle.
7. **Budget temps** : ≤ 0,5 j.
8. **Budget capital** : 0 $ (achat data = escalade Vincent, comme aujourd'hui).
9. **Artefacts obligatoires** : `docs/programs/<P>/MECHANISM.md` hashé ; ligne
   prereg `kind=program_open` ; ligne registre.
10. **Passage** : prereg committée. Ouvre un slot S1 si le budget de
    parallélisme (§5) le permet.

### S1 · EXPLORATION RAPIDE

1. **Objectif** : produire UN candidat justifié par son mécanisme, ou tuer le
   programme vite (l'équivalent généralisé de l'étage E de M1).
2. **Inputs autorisés** : fenêtres brûlées uniquement (bornes déclarées au
   S0 ; jamais Holdout-2, jamais de forward). Harnais standard. Témoins
   présents dès le premier essai : T-BH + jumeau prix-seul (ou jumeau «
   feature retirée » adapté au mécanisme, déclaré au S0).
3. **Outcomes** : **visibles** — itération autorisée, mais chaque regard =
   une ligne AVANT dans `docs/programs/<P>/TRIALS.jsonl` (hypothèse de
   l'essai, features, fenêtre, ce qui l'invaliderait). Aucun essai hors
   registre ; les morts restent visibles.
4. **Modifiable** : tout ce qui concerne le candidat en construction.
5. **Gelé en sortie** : le bundle candidat (règles, features, paramètres,
   signe attendu, témoins, sizing) hashé — c'est **T0**. Plus l'instanciation
   des gates S2/S3/S4 (seuils numériques remplis dans les gabarits §3).
6. **Gate** : sortie ssi le candidat bat SES DEUX témoins en
   `Calmar_robuste` avec marge > 0,05 sur la fenêtre d'exploration complète,
   pessimiste (définition M1 §4.3, reprise telle quelle). Sinon, à
   épuisement du budget : **KILL programme** (équivalent E3-K1).
7. **Budget temps** : défaut ≤ 2 j / ≤ 20 essais (fixé au S0 ; jamais étendu
   en cours de route).
8. **Budget capital** : 0 $.
9. **Artefacts** : TRIALS.jsonl complet ; candidat hashé ; ligne prereg
   `kind=candidate_rule` (nombre d'essais consommés PUBLIÉ à côté — la
   pénalité de sélection est déclarée) ; ligne registre.
10. **Passage** : commit de gel horodaté (T0) + prereg → S2 immédiatement.

### S2 · STRESS HISTORIQUE STANDARDISÉ *(le stage nouveau)*

1. **Objectif** : essayer de **casser** le candidat gelé avec les données déjà
   en main, avant de dépenser du calendrier ou du capital. Asymétrie
   assumée : sur fenêtres brûlées, un stress **peut tuer, ne peut jamais
   confirmer** (le candidat a été ajusté dessus — survivre n'est pas une
   preuve, mourir est une information).
2. **Inputs autorisés** : fenêtres brûlées + le bundle gelé. Jamais Holdout-2,
   jamais de donnée post-T0.
3. **Outcomes** : visibles (tout est côté exploratoire).
4. **Modifiable** : RIEN du candidat. La batterie elle-même est du harnais,
   versionnée — son évolution ne s'applique qu'aux candidats futurs.
5. **Gelé en sortie** : le rapport de stress (hashé) rejoint le dossier du
   candidat — il fait partie de ce que le micro-live devra ne pas contredire.
6. **Gate — batterie standard, seuils instanciés et hashés à T0, AVANT
   exécution** :
   - **K-S2a friction** : coûts pessimistes ×2 → `R_an ≤ 0` sur la fenêtre
     d'exploration = KILL.
   - **K-S2b exécution** : entrée retardée d'une bougie, pire fill → la marge
     de 0,05 sur les deux témoins disparaît = KILL.
   - **K-S2c placebo** : features du mécanisme permutées/décalées (placebo
     défini au gel) à moins de 0,05 Calmar_robuste du candidat = KILL (le
     mécanisme n'apporte rien au-delà de la forme du déclencheur).
   - **K-S2d concentration** : retirer le meilleur coin (jackknife) change le
     signe de `R_an` = KILL.
   - **K-S2e fragilité** : > 50 % du voisinage ±20 % de chaque seuil gelé
     donne `R_an ≤ 0` = KILL (le candidat est un pic, pas un plateau).
   - Le reste de la batterie (sous-périodes/régimes — faible puissance
     déclarée —, sensibilité top-N, transfert inter-venue quand applicable,
     choc de funding) **rapporte sans tuer** : fragilités publiées.
   - PASS = aucun K-S2 déclenché.
7. **Budget temps** : ≤ 1 j (la batterie est automatisée dans le harnais).
8. **Budget capital** : 0 $.
9. **Artefacts** : `STRESS-REPORT.json` hashé ; ligne prereg
   `kind=stress_readout` ; ligne registre.
10. **Passage** : PASS → S3. KILL → le candidat est mort ; le programme
    retourne en S1 **ssi** son budget d'essais/jours n'est pas épuisé (le
    stress raté compte comme un essai consommé), sinon KILL programme.
    **Au plus 2 gels par budget S1** : un deuxième KILL en S2 tue le
    programme — pas de boucle gel-stress industrielle.

### S3 · SHADOW TECHNIQUE MINIMAL

1. **Objectif** : valider la **plomberie**, pas la performance : parité
   data (source live ≡ source recherche), parité signal (le runner VPS émet
   ce que le backtest reconstruit), `UNKNOWN` reconstruit, redémarrage avec
   position, latence, complétude d'archive.
2. **Inputs autorisés** : télémétrie de validité uniquement.
3. **Outcomes** : **la performance paper est SCELLÉE** — écrite chiffrée/
   inaccessible, jamais lue, jamais rapportée. C'est ce qui rend la durée
   courte légitime : un shadow dont on ne lit pas la performance ne consomme
   aucun regard et n'invite aucune décision.
4. **Modifiable** : le code d'infra seulement, chaque fix journalisé. Un fix
   qui change la sémantique du signal = nouveau candidat → retour S2.
5. **Gelé en sortie** : rien de nouveau (le candidat l'est déjà) ; le rapport
   de parité rejoint le dossier.
6. **Gate** : PASS = **14 jours consécutifs** de parité sans écart
   inexpliqué **ET ≥ 5 signaux émis bout-en-bout** (si le candidat est trop
   rare pour 5 signaux en 14 j, extension par tranches de 7 j jusqu'aux 5
   signaux — plafond 6 semaines, sinon BLOCK et revue) **ET ≥ 7 jours
   propres consécutifs APRÈS le dernier fix d'infra** **ET** préconditions
   V5.2 §12.1 : 7 j testnet sans intervention (concurrent), pre-live gate
   haché (retrait refusé par l'agent wallet, `UNKNOWN` reconstruit,
   redémarrage VPS avec position ouverte). KILL/BLOCK = écart de parité
   inexpliqué persistant, trou de données irrécupérable.
   *Pourquoi 14 j et pas moins (challenge de revue, tranché R1)* : la
   fenêtre couvre les événements qui cassent réellement la parité — **2
   rotations hebdomadaires d'univers** (lundis), 2 weekends de liquidité
   mince, ≥ 1 cycle complet de funding backfill — et coïncide avec V5.2
   §12.1 (pas de divergence silencieuse d'une spec gelée). La contrainte
   liante sera le plus souvent les 5 signaux, pas le calendrier. Métrique de
   santé à collecter dès le premier challenger V2 : incidents de parité
   apparus aux jours 8-14 — si elle reste à zéro sur plusieurs candidats,
   raccourcir sera un amendement de harnais versionné, pour les candidats
   futurs seulement.
7. **Budget temps** : 14 j calendaire visés (travail ~0,5 j) ; plafond 6 sem.
8. **Budget capital** : 0 $.
9. **Artefacts** : `PARITY-REPORT.json` ; journal shadow (scellé) ; ligne
   registre.
10. **Passage** : PASS technique + **GO Vincent** (c'est l'entrée du capital
    réel — l'unique sollicitation du pipeline). Le dossier de GO tient en une
    page : mécanisme, essais consommés, stress, parité, perte max.

### S4 · MICRO-LIVE BORNÉ

1. **Objectif** : expérience d'information sur les incertitudes **live-only**
   (fills réels, funding réalisé, slippage, opérationnel) sous perte maximale
   bornée. Ce n'est ni une récompense ni une confirmation — c'est l'achat du
   seul dataset qui reste.
2. **Inputs autorisés** : données live du candidat, strictement post-T0.
3. **Outcomes** : télémétrie opérationnelle (positions, santé, tracking
   d'exécution) **visible** en continu — le P&L réel n'est pas dissimulable
   et ne doit pas l'être. Mais **aucune décision hors regards et kills
   pré-enregistrés** : la visibilité n'ouvre aucun droit d'agir.
4. **Modifiable** : rien du candidat, rien du sizing. Infra sur incident,
   journalisée (même règle qu'en S3).
5. **Gelé en sortie** : le journal live complet (la preuve réelle).
6. **Gate** — asymétrie stricte : les regards intermédiaires peuvent tuer,
   **un seul point peut promouvoir** (R1, condition 1 de la revue) :
   - **Kills agressifs, à tout moment** : DD > 25 % de `C_micro` (perte max
     atteinte, hard stop) ; tracking `|R_modélisé − R_réalisé| > 0,10R`
     médian sur ≥ 30 fills sans cause d'infra corrigée ; incident
     opérationnel non résolu en 72 h → flat + BLOCK.
   - **Regards intermédiaires OBLIGATOIRES, pilotés par N** : regard k
     (k = 1, 2) à `N ≥ 20×k trades ET T ≥ 3×k semaines`. Issues possibles :
     KILL (réfutation `hi90(SR) < 0`) ou CONTINUE — **jamais promouvoir**.
     Témoins re-calculés en paper sur la même fenêtre (SR, marge > 0,10 —
     règle A1 de M1 reprise) : témoins non battus au regard 2 = signal
     publié, pas un kill.
   - **Regard de sortie, unique** : à `N ≥ 60 ET T ≥ 9 semaines`. Tranche
     S5 / KILL.
   - **Terminal, calendaire pur** : si le regard de sortie n'est pas atteint
     à `T = 26 semaines`, un unique regard terminal tranche S5 / KILL /
     **INDÉTERMINÉ DÉFINITIF** (pas de prolongation). **N seul ne déclenche
     jamais le terminal** : toute revendication de scale porte sur
     `T ≥ 9 semaines` observées au minimum (plancher multi-régimes) — la
     vitesse s'achète côté kill (regards 1-2), jamais en raccourcissant la
     fenêtre de preuve.
   - Regard de sortie et terminal sont **mutuellement exclusifs** : un
     candidat a exactement UNE occasion de promotion, fixée par le plan.
7. **Budget temps** : ≤ 26 semaines ; les kills tombent souvent bien plus
   tôt (N-driven).
8. **Budget capital** : `C_micro` re-dérivé au GO (~1 000 $ indicatif),
   **perte max = 25 % ≈ 250 $**, comptée dans l'enveloppe machine (§5).
9. **Artefacts** : journal live append-only ; LOOKS journalisés (M à la date
   du regard + plan des regards publiés) ; readouts hashés ; ligne registre
   à chaque regard.
10. **Passage** : vers S5 ssi, au regard de sortie (ou au terminal) :
    `LB_{1−α/M}(R_an) > 0` avec **α = 0,05 unilatéral et M = nombre de
    candidats entrés en S4 depuis l'origine de la machine, compté à la date
    du regard, journalisé dans LOOKS et la Control Tower** — ET les deux
    témoins battus (SR, marge > 0,10, même fenêtre), ET tracking vert,
    données strictement post-T0 live.
    **Pourquoi cette correction est valide (R1)** : la correction se fonde
    sur le **plan**, jamais sur les regards effectivement pris — chaque
    candidat n'a par construction qu'UN point de promotion (regard de sortie
    XOR terminal), donc pas d'optional stopping côté acceptation : les
    regards intermédiaires ne peuvent biaiser que vers le KILL, direction
    conservatrice, non corrigée à dessein. La division par M paie la
    sélection ENTRE candidats (héritage direct de la règle `α/(k×m)` d'E1).
    La borne est calculable sans ambiguïté avant le premier regard :
    quantile `1 − 0,05/M` du bootstrap stationnaire de `R_an`, M connu à la
    date du regard. L'alpha-spending séquentiel a été considéré et écarté :
    puissance marginale à N ≈ 60 contre une exigence de calculabilité sans
    ambiguïté.

### S5 · SCALE / KILL (champion)

**Philosophie, choisie explicitement (R1, condition 2 de la revue) : pari
borné renforcé, PAS preuve classique.** Le passage S4→S5 n'est **jamais
présenté comme une confirmation statistique indépendante de la sélection
machine-wide** : la borne `LB_{1−α/M}` est une barre de qualité qui paie la
sélection entre candidats entrés en S4, pas une garantie family-wise sur
toutes les recherches de la machine (les essais S1 et les gels S2 pré-filtrés
mentalement ne sont pas dans M). La protection du capital repose sur quatre
mécanismes économiques, pas sur cette borne : **échelle progressive
obligatoire** (aucun readout, si fort soit-il, ne saute un palier), **kills
continus** hérités, **preuve live cumulative** (chaque palier se rachète en
trades réels — la seule monnaie qu'aucune sélection historique ne peut
contrefaire), **champion-comparateur** pour tout challenger ultérieur (rôle
exact au point 5). Le compteur global de candidats gelés est cité dans
chaque dossier de palier.

1. **Objectif** : engager du capital proportionné à la preuve réelle
   accumulée, et le protéger de la recherche.
2. **Inputs autorisés** : journal live du candidat, économie (opex, frais,
   capacité). Jamais un re-backtest rétroactif.
3. **Outcomes** : visibles à cadence fixe (revue mensuelle, kills continus).
4. **Modifiable** : le capital, par échelle pré-enregistrée — **≤ 4 paliers,
   chaque palier ×2 max**, premier palier = `C_min` quelle que soit la force
   du readout d'entrée ; palier p+1 ssi `N ≥ 60` trades supplémentaires
   réalisés AU palier p **ET** `LB_{1−α/4}(R_an) > 0` recalculée sur le live
   cumulé depuis T0 (famille de 4 regards de palier, Bonferroni α/4, fixée
   ici — même principe : correction par le plan). Jamais les règles.
5. **Gelé** : tout le reste, pour toujours. Le champion ne se réoptimise
   pas : il se fait concurrencer par des challengers qui traversent S0→S4.
   **Rôle du champion vis-à-vis des challengers (amendement R2, figé)** —
   trois niveaux, jamais confondus :
   - **accès S4 / premier `C_min`** : gates propres du challenger + témoins
     standards (T-BH, jumeau). Le champion n'est **PAS un hard gate** ici —
     exiger de battre un champion sur N ≈ 60 serait une loterie qui
     bloquerait tout challenger honnête, contre la clause §1.0 ;
   - **comparateur obligatoire dès qu'un champion existe** : à chaque regard
     de promotion d'un challenger, la métrique comparative
     (SR même fenêtre, même agrégation) champion vs challenger est calculée
     et **publiée** au dossier — information, pas gate ;
   - **allocation marginale au-delà du pari borné initial** : là le champion
     devient **décisionnel**, selon une règle d'allocation pré-enregistrée
     **AVANT que la situation se présente** — au plus tard au premier
     moment où deux stratégies (champion + challenger promu) prétendent au
     même capital. Cette règle n'est PAS conçue ici : aucune optimisation
     portefeuille détaillée avant que le premier challenger V2 la rende
     nécessaire (elle sera une ligne prereg, comme tout gate).
6. **Gate** : montée de palier = la règle du point 4 (N supplémentaire +
   `LB_{1−α/4}` sur le live cumulé). Kills hérités V5.2 : K4 (DD > 25 %), K5
   (économie à 12 mois : profit < opex OU ratio live < 0,3 OU rendement
   extrapolé `C_max` < `J×V+opex`), K3 (tracking).
7. **Budget temps** : permanent, revue mensuelle.
8. **Budget capital** : décision Vincent à chaque palier (seul arbitrage
   récurrent du pipeline).
9. **Artefacts** : journal live ; readouts mensuels ; registre.
10. **Passage** : il n'y a pas de stage suivant — seulement des paliers, ou
    un kill.

---

## 3 · Gates génériques

Tout gate de la machine a la même forme, sans exception :

1. **Pré-enregistré** : condition numérique + données admissibles + action
   PASS + action KILL, hashés AVANT que la donnée qui le tranche existe ou
   soit lue.
2. **Binaire ou terminal** : PASS, KILL, ou (uniquement aux regards
   terminaux) INDÉTERMINÉ DÉFINITIF. Jamais de « on prolonge pour voir ».
3. **Obligatoire dès sa condition atteinte** — jamais optionnel (leçon
   E1 : les regards « autorisés » deviennent des regards pris).
4. **Asymétrie des données** : l'historique brûlé peut tuer (S2), seul le
   post-T0 peut promouvoir (S4/S5). Aucun gate ne viole cette flèche.
5. **Témoins partout** : aucun gate de promotion sans témoins calculés sur la
   même fenêtre, même univers, mêmes coûts, marge explicite, égalité = non
   battu.
6. **Correction séquentielle fondée sur le plan (R1)** : toute revendication
   confirmatoire est testée à un **unique point de promotion pré-enregistré
   par candidat**, au niveau `α/M` (M = candidats entrés dans le stage à
   capital depuis l'origine, compté à la date du regard, journalisé). Les
   regards intermédiaires ne peuvent que tuer ou continuer. La correction ne
   dépend JAMAIS du nombre de regards effectivement pris — un candidat sorti
   tôt paie la même borne que le plan complet l'exigeait.
7. **Invariant 10/19** : un gate ne se modifie jamais pour être franchi ;
   toute révision = nouvelle version hashée qui invalide l'antérieur.

Les seuils par défaut (marges 0,05/0,10, ×2 coûts, 25 % DD, N=20k, etc.)
sont des **gabarits** : chaque candidat les instancie à T0 — il peut les
durcir librement, tout assouplissement exige une justification écrite dans la
prereg (visible en revue), jamais un ajustement silencieux.

---

## 4 · Registry / Control Tower

**Deux fichiers, un principe : le JSONL est la vérité, le MD est une vue.**

### 4.1 `docs/machine/REGISTRY.jsonl` — append-only, une ligne par transition

```json
{
  "ts": "2026-09-01T07:00:00Z",
  "program": "M1",
  "candidate": "M1-C1",
  "stage": "S_SHADOW",             // état ATTEINT par cette transition
  "event": "stage_enter",           // stage_enter | look | kill | block | note
  "commit": "719407c",
  "sha_bundle": "3d029f3e7bdb1fcc",
  "capital_engaged_usd": 0,
  "capital_max_loss_usd": 0,
  "outcomes": "sealed",             // sealed | visible
  "next_gate": "regard 1: N>=40 & T>=8 sem — hi90(SR)<0 tue, GO si SR>=0.5 & lb90>-0.5 & temoins & validite",
  "next_gate_earliest": "2026-10-27",
  "status": "SHADOW",
  "owner_action": null              // null | "vincent: GO micro-live" | "chatgpt: revue X"
}
```

Protégé comme les autres registres : append-only, testé
(`tests/test_machine_registry.py`, à créer), et le prereg-reader étendu aux
kinds `program_open`, `stress_readout`, `machine_v2_freeze`.

### 4.2 `docs/machine/CONTROL-TOWER.md` — la vue, régénérée depuis le JSONL

Une table, une ligne par candidat vivant + les morts de l'année :

| Programme | Candidat | Stage | Hash | Capital (max loss) | Outcomes | Prochain gate (au plus tôt) | Statut | Action owner |
|---|---|---|---|---|---|---|---|---|
| M1 | M1-C1 | S-SHADOW *(protocole propre, grandfathered)* | `3d029f3e` | 0 $ (0 $) | scellés | regard 1 : N≥40 & T≥8 sem (~2026-10-27) | SHADOW | — |

Plus trois compteurs machine, toujours affichés (l'anti-multiple-testing
rendu **visible**) :

- **candidats gelés depuis l'origine** (dénominateur de sélection, cité
  obligatoirement dans tout dossier de scale) **et M = candidats entrés en
  S4** — M n'est plus documentaire : c'est un **input de gate** (S4.10) ;
- **capital total engagé / perte max agrégée** vs enveloppe (§5), et le
  **taux de kill par stage** (santé machine : un S2 qui tue tout est aussi
  malade qu'un S2 qui ne tue rien) ;
- **fenêtres brûlées** → pointeur `docs/machine/DATA-EPOCHS.md` (la carte
  brûlé / scellé / forward, mise à jour à chaque T0 et chaque regard) ;
- **les cinq métriques primaires (§1.0bis)** — R net réel,
  time-to-first-real-risk, time-to-economic-verdict, R improvement velocity,
  capital maximal perdable par verdict — la première ligne qu'on lit, parce
  que c'est la machine qu'on pilote, pas ses filtres.

`PILOTAGE.md` pointe vers la Control Tower ; il reste le « où/pourquoi/
ensuite/qui » narratif, la tour est l'état exhaustif.

---

## 5 · Budget de parallélisme proposé

| Ressource | Plafond | Justification |
|---|---|---|
| Programmes ouverts (S0 passé, non clos) | **3** (M1 en occupe un) | assez pour pipeline plein, pas assez pour mitrailler |
| Explorations S1 simultanées | **2**, mécanismes disjoints | l'effort et la contamination-chercheur se concentrent ici |
| **Gels de candidats** (throttle machine) | **≤ 2 / mois glissant** — nouvelles hypothèses et nouveaux candidats de recherche ; **une ré-instanciation legacy conforme à §5bis n'y compte pas** (elle compte partout ailleurs) | le frein anti-multiple-testing principal : on ne peut pas industrialiser ce qu'on ne peut pas geler |
| Shadows S3 concurrents | 3 | coût VPS marginal, surface d'incident bornée |
| Micro-lives S4 concurrents | **2**, jamais 2 du même programme | indépendance des paris ; 2 candidats du même mécanisme = preuve corrélée déguisée en réplication |
| **Perte max agrégée S4+** | **500 $** (2 × 250 $) tant que la machine n'a pas de champion ; revu par Vincent au premier passage S5 | la seule enveloppe que Vincent doit garder en tête |
| Ouverture Holdout-2 | 1 fois, jamais par défaut, prereg avant | réserve stratégique |

Le parallélisme est **sans partage d'état** : chaque candidat a son T0, son
dossier, ses gates instanciés ; le seul couplage autorisé est le harnais
(read-only, versionné) et les compteurs machine (append-only).

### 5bis · Migration legacy — règle générale (R3, décision Vincent après revue ChatGPT)

*Objet : corriger une erreur de classification du throttle §5, pas créer
une exception pour obtenir un résultat plus vite. Le throttle est un frein
anti-multiple-testing sur les **hypothèses** ; ré-instancier sous V2 une
règle déjà gelée, à l'identique, n'ajoute ni hypothèse ni degré de liberté
— elle est déjà comptée. Rien ici n'est nominatif.*

**Éligibilité — ensemble fermé au gel.** Est *legacy* un candidat dont le
T0 est antérieur au commit d'adoption de Machine V2 (`1fe00b3`,
2026-09-01), **vivant** sous son protocole propre (aucun verdict KILL /
INDÉTERMINÉ) **et n'ayant journalisé aucun regard forward**
(`docs/v5/LOOKS.jsonl`). Aucun candidat futur ne peut être legacy : geler
hors V2 pour migrer ensuite est impossible par construction. Au gel de R3,
l'ensemble éligible est exactement **{M1-C1}** ; H1, H2 et H-R1 sont tués
— les ré-instancier serait la redite d'une hypothèse tuée sans information
nouvelle (S0.6) et rouvrirait Exp1/Exp2, clos.

**Un candidat legacy peut être ré-instancié UNE SEULE FOIS sous V2 sans
consommer le quota mensuel de nouveaux gels si, cumulativement :**

1. règles de trading **strictement identiques** ;
2. paramètres **strictement identiques** ;
3. features et signes attendus **identiques** ; témoins identiques ; sizing
   par position identique — seuls le capital `C_micro`, l'instanciation des
   gates S2/S3/S4 et la version de protocole sont nouveaux (c'est ce qui
   rend le `sha_bundle` différent, §1.1, pour une règle au hash identique :
   les deux hashs sont journalisés) ;
4. **aucune exploration ni optimisation supplémentaire** — S1 est déclaré
   consommé par référence au registre d'essais legacy, jamais rejoué ;
5. **aucun outcome post-gel lu ou utilisé** pour décider ou modifier la
   migration — condition testable : zéro regard journalisé pour le legacy à
   la date du nouveau T0 ; son premier regard clôt l'éligibilité ;
6. **nouveau T0 obligatoire** (commit de gel du bundle V2) ;
7. **aucun forward antérieur au nouveau T0** n'est utilisable pour
   promouvoir ; la fenêtre `[T0 legacy, T0 nouveau)` est déclarée
   **interdite** au candidat migré dans `DATA-EPOCHS.md` (c'est le forward
   scellé du legacy — y lire un outcome serait un regard volé) ; le
   crash-test S2 ne lit que les fenêtres brûlées par l'exploration legacy ;
8. **filiation `derived_from` obligatoire et auditable** : ligne prereg et
   ligne registre portent le nom et le `sha_bundle` du legacy, le hash de
   règle commun, et le commit épinglé du code de règle ;
9. la migration **compte comme tentative supplémentaire du programme**
   (2ᵉ gel du budget S1 — ≤ 2, §S2.10 : un KILL au crash-test tue le
   **programme**) **et dans les compteurs globaux de sélection** (candidats
   gelés depuis l'origine, M à l'entrée en S4) — partout sauf le throttle ;
10. **aucune troisième ré-instanciation** ; tout candidat dérivé d'un
    candidat migré (correction d'infra changeant la sémantique, §1.2.4)
    est un candidat V2 **ordinaire** : throttle plein ;
11. **jamais deux expositions live simultanées du même programme** (§5) :
    tant que le candidat migré est en S4/S5, le gate GO du legacy ne peut
    ouvrir aucun capital — le legacy continue intact (regards calculés,
    publiés, journalisés), sa décision économique est absorbée ;
12. **aucune décision ne traverse les deux voies** : un KILL du migré
    n'arrête pas le legacy, une réfutation du legacy n'arrête pas le migré
    (ses propres kills voient les mêmes trades). Seule circule de
    l'**information** : le rapport de stress S2 figure dans tout dossier de
    GO du legacy — information, jamais gate (même principe que le
    champion-comparateur, §S5.5).

**Portée exacte vis-à-vis de §1.2.2 (revue ChatGPT, R3).** Un regard pris
par la voie legacy après le nouveau T0 ne retire pas au candidat migré,
**déjà gelé**, le droit d'utiliser **son propre post-T0** selon **ses gates
pré-enregistrés** — et rien de plus :

- la fenêtre lue par la voie legacy est et reste **brûlée machine-wide**
  pour toute nouvelle sélection : aucun futur candidat, aucune nouvelle
  recherche, aucun autre usage confirmatoire ne la retrouve « non brûlée » ;
- cette portée ne réinterprète pas §1.2.2 pour un autre candidat ni un
  autre cas : elle ne vaut que pour un candidat dont le T0 précède le
  regard, et seulement pour son propre forward ;
- les deux lectures (legacy et migré) sont déclarées **preuves corrélées**
  (§6.7), constat obligatoire au dossier de scale — jamais deux preuves
  indépendantes.

**Le throttle mensuel continue de s'appliquer intégralement à toute
nouvelle hypothèse et à tout nouveau candidat de recherche.**

---

## 6 · Principaux risques de contamination / overfit — et la parade

1. **Le chercheur unique.** Claude voit tous les outcomes exploratoires de
   tous les programmes ; sa « mémoire » contamine tout historique. *Parade
   structurelle : la confirmation est TOUJOURS strictement post-T0 — aucun
   candidat n'est jamais promu sur une fenêtre qu'un humain ou un modèle a
   déjà regardée.*
2. **Multiple-testing industriel par empilement de candidats.** 20 essais ×
   N programmes × gels répétés = un « survivant » garanti par hasard.
   *Parades : throttle ≤ 2 gels/mois (nouvelles hypothèses ; la migration
   legacy §5bis en est exclue mais compte dans M et le dénominateur) ; ≤ 2
   gels par budget S1 ; témoins
   battus avec marge à CHAQUE étage de promotion ; et depuis R1 le compteur
   a des dents — `α/M` au point de promotion (M = candidats entrés en S4).
   Limite déclarée : M sous-compte la sélection réelle (les essais S1 et mes
   pré-filtres mentaux n'y sont pas) — c'est exactement pourquoi S5 est
   déclaré pari borné, pas preuve classique.*
3. **Le stress qui devient une boucle d'optimisation.** Geler → stresser →
   « corriger » → regeler converge vers un candidat sur-ajusté à la batterie.
   *Parades : le stress ne peut que tuer ; un KILL S2 consomme un essai ; 2
   KILL S2 tuent le programme ; la batterie est figée par version de harnais,
   pas ajustable par candidat.*
4. **Le faux positif de survie au stress.** Survivre à S2 sur fenêtres
   brûlées sera lu comme une demi-preuve. *Parade : asymétrie écrite dans le
   gate générique 4 — S2 PASS n'apparaît jamais comme argument de promotion,
   seulement comme absence d'objection.*
5. **La fuite de performance en shadow.** Lire « juste une fois » le paper
   P&L du shadow transforme un test technique en regard non compté. *Parade :
   scellement mécanique (le collecteur n'écrit pas de métrique de
   performance en clair), et tout bris de scellé = regard journalisé dans
   LOOKS. Limite déclarée : le scellement est PROCÉDURAL, pas adversarial —
   le constructeur du collecteur est aussi le chercheur ; la garantie réelle
   est le journal append-only, le hash, et la revue externe, pas la
   cryptographie.*
6. **Le micro-live qu'on pilote à l'œil.** Le P&L réel est visible ; la
   tentation est d'agir entre les regards. *Parade : kills automatiques
   (DD/tracking) — tout le reste attend le regard ; toute action hors gate =
   incident, journalisé, et invalide la ligne de preuve du candidat.*
7. **La preuve corrélée entre challengers parallèles.** Deux candidats promus
   sur la même fenêtre live partagent le régime ; deux succès ≠ deux preuves.
   *Parades : jamais 2 micro-lives du même programme ; la revue de scale
   considère la corrélation des journaux (constat qualitatif obligatoire au
   dossier).*
8. **Le champion réoptimisé par la bande.** Un « fix d'infra », un « nouveau
   sizing », un « paramètre remis au goût du jour ». *Parades : identité par
   hash — tout changement sémantique = nouveau candidat en S2 ; le champion
   ne se défend qu'à l'allocation marginale, par la règle pré-enregistrée de
   S5.5, jamais par une retouche.*
9. **La règle 8 semaines re-généralisée en silence** (ou l'inverse : le
   shadow réduit à zéro). *Parade : les durées sont des gabarits instanciés
   et hashés à T0 — les changer après T0 est un invariant-10.*
10. **L'overkill S2** — le risque symétrique, assumé : la batterie tue sur
    fenêtres brûlées avec une puissance inconnue, et certains kills (K-S2e
    voisinage) peuvent exécuter des mécanismes légitimement régime-dépendants.
    L'erreur ne coûte que de l'opportunité, jamais du capital — mais une
    machine qui tue tout ne promeut jamais rien. *Parade : taux de kill par
    stage publié dans la Control Tower ; recalibrage de la batterie =
    amendement de harnais versionné, jamais rétroactif, jamais pour sauver
    un candidat déjà tué.*

---

## 7 · Changements au repo / process — exécutés au gel vs différés

**Exécutés au gel (ce commit et le suivant — documentaire uniquement) :**

1. **Ce document** devient `docs/MACHINE-V2.md`, hashé dans `FREEZE.json`,
   pré-enregistré (`machine-v2-freeze`, kind `protocol_freeze` existant —
   aucun changement de code requis pour le gel).
2. **`docs/machine/`** créé : `REGISTRY.jsonl` (seedé avec M1-C1,
   grandfathered sous son protocole propre), `CONTROL-TOWER.md` (vue),
   `DATA-EPOCHS.md` (carte brûlé/scellé/forward).
3. **`PILOTAGE.md`** : pointeur Control Tower.
   - **R3 (même jour)** : §1.0bis et §5bis ajoutés, nouveau sha256 dans `FREEZE.json`
     (`machine_v2` : R2 conservé comme `superseded`), ligne
     `machine-v2-r3-freeze` au registre. Documentaire uniquement — la
     numérotation §7.4–7.6 citée par le harnais est inchangée.

**Différés au mandat d'exécution (Opus, à partir de cette spec — RIEN de ceci
n'est construit ici) :**

4. **Harnais** : batterie de stress S2 en module réutilisable au-dessus du
   moteur exp1 (consulter `BRIQUES.md` avant toute reconstruction) ; shadow
   runner et témoins existent déjà (briques M1/Exp2).
   **Contrôles diagnostiques (revue R1, cadrage figé)** : H1/H2 (Exp1) et
   H-R1 (Exp2) peuvent être passés dans la batterie sur leurs données déjà
   brûlées, comme **diagnostic** du comportement de la batterie — **jamais
   comme cible de calibration, et leur kill n'est PAS une condition de
   validation** : régler les seuils pour tuer les morts connus serait
   overfitter la batterie sur trois points.
5. **Outillage registre** : kinds `program_open` / `stress_readout` dans le
   prereg-reader ; `tests/test_machine_registry.py` (append-only, schéma,
   transitions légales) ; générateur de la vue Control Tower.
6. **Rien d'autre ne bouge** : M1-C1, ses crons, Holdout-2, la quarantaine
   v4, les décisions Vincent en attente (ETAT §décisions) restent exactement
   où ils sont.
7. **Alignement R3 du harnais (différé, aucun code touché ici)** : la ligne
   KPI de la Control Tower (`control_tower.py`) rend encore les cinq noms de
   R2 — à renommer selon §1.0bis, `UNKNOWN` conservé ; la docstring du
   harnais cite R2 ; le **journal de fills réels** (source de 1 et 2)
   n'existe pas et se construit avec le premier S4. Pour §5bis : le compteur
   de throttle de la Control Tower compte aujourd'hui tout gel — il doit
   exclure les lignes portant `derived_from` ; le verrou « un seul candidat
   ouvert » de `research/prereg.py` (comex 2026-08-16, ère v4) refuse une
   deuxième `candidate_rule` tant que le legacy est ouvert — amendement de
   harnais versionné requis avant toute migration. Chacune de ces tâches
   passe par la règle de gouvernance §1.0bis.

---

*Sources : mandat Vincent 2026-09-01 · revues stratégiques ChatGPT du même
jour (R0 : GO WITH CONDITIONS, 3/3 intégrées ; R1 : GO FREEZE WITH ONE
AMENDMENT, intégré) · mandat Vincent R3 du même jour (North Star &
Operating Metrics ; règle générale de migration legacy après revue
ChatGPT — dernière modification avant freeze) · `ROADMAP-V5.2.md` + `FREEZE.json` ·
`EXPERIMENT-3-M1-PROTOCOL.md` (doctrine deux-étages, définitions Calmar
robuste / témoins / regards reprises telles quelles) · `PREREGISTRATIONS.jsonl` ·
`BRIQUES.md`.*
