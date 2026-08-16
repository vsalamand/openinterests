# Question aux sièges — le programme « mesurer d'abord » est terminé.
# Quel est le bon chantier suivant, et dans quel ordre ?

**Statut : QUESTION posée AVANT toute proposition (clause du 2026-08-15,
Vincent). Aucun plan n'est joint. Aucun code n'est écrit.**

Le round du 2026-08-15 (« throughput-question », 4 voix) a corrigé mon
cadrage : le problème n'était pas le débit mais la lecture — attribution
lue sur le mauvais bras, perte `axis_gate` non journalisée. Ses trois
améliorations prioritaires sont toutes construites et en production.
Ce document demande ce qui vient APRÈS, maintenant que la mesure est
réparée et que l'horloge tourne.

---

## 1. Les faits — l'état au soir du 2026-08-16

**Le programme du round précédent est livré.** L'attribution dérive le
maillon sélection en important `select_verdict` (jamais réimplémenté) ;
les morts `axis_gate` sont journalisées en lignes de comptage avec
raison (`dropped_axis_gate`) ; le registre de protocole figé avant test
est en production (tout seuil candidat jugé sur cartes futures
uniquement, un seul candidat actif) ; le produit lecteur est en shadow
(4/4, Vincent « Ok avec A ») et depuis aujourd'hui en shadow à COÛT
ZÉRO (Vincent : la génération, le judge et les panels quotidiens
s'arrêtent aussi ; l'agent de trading tourne à 0 $ par construction).

**L'horloge hebdomadaire tourne** (comex 4/4 du 2026-08-16, verrous
adoptés, barre B arbitrée par Vincent). Première lecture dominicale
journalisée aujourd'hui dans `data/stage7_reads.jsonl` : lisible
(13 résolutions par côté), terme dominant « référence du bras null » à
−0,56R, scellée au hash du journal. Persistance : 1 lecture sur les
3 consécutives requises (ou N ≥ 16 par côté).

**La première lecture d'étape 7 nomme son propre résultat principal** :
3 étapes sur 7 n'ont AUCUNE mesure.

| étape | mesure du 2026-08-16 |
|---|---|
| 1. Découverte | 20 idées au pool ; aucun lien mesuré idée→carte |
| 2. Catégorisation | **non mesurée** — couverture comparée à rien |
| 3. Plans de trades | **non mesurée** — recalculable sur MFE/MAE, pas construit |
| 4. Sélection | sous le plancher (0 carte sélectionnée contre 8 requis par côté) |
| 5. Exécution simulée | 6 prises, 0 refusée, +0,00R refusé |
| 6. Analyse | 2 termes calculés sur 3 |
| 7. Optimisation | 14 bumps dans la fenêtre → aucune proposition (cas normal) |

**La première calibration par axe a tourné** (exploratoire, 14 cartes
du groupe test scellées) : aucun axe lisible (n < 8 par côté partout).
Chiffres à ne PAS lire comme des lectures, mais qui disent où regarder :
`oi` +1,16R d'uplift IC [0,00, +2,21] ; `perp_cvd` −1,26R IC [−2,04,
−0,49] — signe INVERSE de l'attendu ; `volume` +2,68R sur n=4.

**Les avertissements du round précédent qui bornent la suite** (je les
rappelle pour ne pas les redécouvrir) : à 10× de cartes, cassent en
silence le résolveur (chevauchement de fills corrélés), les quotas API,
et `LINK_MIN_N` trivialement satisfait par des cartes NON indépendantes
(Risk) ; tout seuil candidat issu d'une lecture doit être pré-enregistré
et jugé sur cartes futures (Risk, câblé depuis).

**Conséquence du shadow zéro, à connaître** : la cohorte lecteur swing
et son contrôle 2R n'accumulent plus pendant le shadow. La lecture
« produit vs flux nu » (N poolé ≥ 40) est donc gelée à son N actuel
tant que le shadow dure ; le labo intraday, lui, accumule normalement.

## 2. Les trois directions possibles (aucune n'est un plan)

**(a) Instrumenter les trois étapes muettes.** Donner une mesure à la
catégorisation (couverture des familles contre quoi ?), aux plans
(recalcul MFE/MAE des géométries alternatives sur les fills existants —
une LECTURE, pas une règle), et au lien idée→carte de l'étape 1.

**(b) Augmenter le N.** Plus de familles, plus d'instruments, plus
d'heures de scan — le plancher de 8 par côté n'est atteint aujourd'hui
que par le couple null/raw, pas par la sélection (0 sélectionnée).

**(c) Ne rien construire et laisser courir.** Au débit actuel le
premier terme lisible est attendu sous 1 à 2 semaines ; la barre de
persistance impose de toute façon 3 dimanches OU n ≥ 16 par côté.

## 3. Les questions, par siège

**CPO — le temps est l'asset le plus précieux (brief permanent).**
1. Quel ordre entre (a), (b), (c) raccourcit le plus le
   temps-jusqu'au-verdict par unité d'effort de construction ? Toute
   recommandation d'attendre doit chiffrer ce que l'attente coûte, pas
   seulement ce qu'elle protège.
2. La sortie du shadow est l'arbitrage de Vincent quand « le maillon
   sélection est mesuré proprement ». Qu'est-ce qui manque encore,
   concrètement, pour que cette condition soit remplie ?

**CTO — modes de défaillance silencieux.**
3. (b) augmente les cartes : lesquelles des casses annoncées au round
   précédent (résolveur, quotas, indépendance) doivent être
   instrumentées AVANT d'ajouter le premier instrument, et lesquelles
   peuvent attendre le premier symptôme ?
4. (a) est-il constructible sans nouvelle forme longue (pas de nouveau
   démon, pas de nouvelle persistance) — c'est-à-dire comme des
   lectures pures sur les journaux existants ?

**Risk — intégrité de la mesure et dérive adaptative.**
5. Ajouter familles/instruments en cours de route change la population
   des lectures dominicales. Le tampon de ruleset (bump versionné,
   journal jamais redémarré) suffit-il, ou faut-il stratifier les
   lectures par version pour que la barre de persistance ne compare pas
   deux populations ?
6. Le recalcul MFE/MAE de géométries alternatives (direction a, étape 3)
   est-il une lecture descriptive légitime, ou du reparamétrage déguisé ?
   Où passe la ligne ?
7. `perp_cvd` sort avec le signe inverse de l'attendu (IC excluant 0,
   sous le plancher). Que faut-il faire d'un tel signal AVANT qu'il soit
   lisible — rien, le noter au registre, ou autre chose ?

**À tous les sièges.**
8. **Qu'est-ce que je n'ai pas vu ?** Le cadrage « instrumenter vs
   grossir vs attendre » est-il le bon, ou est-il à côté comme
   « débit » l'était au round précédent ?
9. Ce que je ne demande PAS : un niveau de seuil, une liste
   d'instruments — les deux appartiennent à Vincent. Je demande l'ordre
   et le raisonnement.
