# Le débit est la contrainte — validation de la suite

## Le produit

Agent de trading intraday, **cycle journalier en 7 étapes** (definition
du propriétaire, adoptée telle quelle) : discovery d'idées →
catégorisation → définition de plans → **sélection** → **exécution
simulée** → analyse et apprentissage → optimisation. **North star :
maximiser le R cumulé.** Capital zéro : une card est 1R de risque défini
par son stop, chaque résolution est journalisée en R, donc le R est
mesurable dès aujourd'hui sans qu'un euro bouge.

## Ce qui vient d'être mesuré (2026-08-13, journaux réels)

12 résolutions sur 3 jours, 5 cohortes, jamais poolées.

| cohorte | débit sélectionné | maillons lisibles |
|---|---|---|
| `intraday-2.2` | **0,50 setup/jour** | aucun (n=1 à 4, plancher de lecture n≥8) |
| `intraday-2.4` | 0,00 | aucun |
| `intraday-2.5` | 0,00 | aucun |
| `swing-2.1/2.2` | — | la chaîne ne s'applique pas (pas de jumeau RAW) |

- La lecture pré-enregistrée de l'étape 4 sort à **N=1** contre un
  plancher de 40 ; sa frontière à N=1 contre 25. Aucun test de tendance
  possible : il n'existe pas deux niveaux de score.
- La moisson d'anomalies du journal ne remonte **rien**, non parce que le
  journal est sain mais parce qu'il est trop petit (5 observations
  minimum par anomalie).
- L'étape 5 (le livre) rejoue 5 politiques de portefeuille en parallèle.
  **Aucune ne refuse quoi que ce soit** : à ce débit le livre n'est
  jamais plein.
- 11 familles de setups sont mortes, 5 tournent en témoin, 0 en candidat.
  Toutes les familles mécaniques testées jusqu'ici sont négatives nettes
  de coûts.

Autrement dit : **toutes les étapes aval sont affamées par le même
nombre**, et ce nombre est le débit de l'étape 1.

## Ce qui vient d'être mis en production

- Étape 5 câblée : le livre chiffre le coût de chaque règle de
  portefeuille, bras `unlimited` obligatoire en référence. Aucun seuil
  n'est choisi par l'agent — les 5 politiques tournent en parallèle et le
  niveau se tranche par le propriétaire.
- Étape 1 câblée pour la première fois : `harvest.py` (anomalies de notre
  propre journal, 0 $, quotidien) et `harvest_x.py` (source X via Grok,
  ~0,23 $/appel, jours ouvrés seulement, ~5 $/mois).
- La chaîne du R s'imprime chaque matin.

## Contraintes du contexte, à respecter dans vos réponses

1. **Le faux négatif est l'erreur chère ici, pas le faux positif.** Le
   système a été durci pendant des mois contre le faux positif
   (pré-enregistrement, vetos, planchers de N, forward-only) et pas du
   tout contre le faux négatif — alors que son problème réel est de ne
   RIEN trouver. Une famille réelle (sweep-reclaim) est restée morte deux
   passes à cause d'un instrument défectueux.
2. **Une régularité observée sur vos propres réponses passées** : une IA
   à qui l'on demande de rendre un système plus rigoureux ou moins cher
   propose de **voir moins**. Si votre réponse revient à réduire le
   nombre d'idées examinées, dites-le explicitement et justifiez pourquoi
   ce n'est pas un aggravement de la contrainte mesurée ci-dessus.
3. Les backtests sont un **veto, jamais une preuve** : ±0,4R d'IC à n=20
   OOS. Aucun lancement n'est justifié par une grille qui passe.
4. Pas de règle restrictive inventée sans preuve. Toute règle qui REFUSE
   quelque chose est une décision du propriétaire, pas de l'agent.

## Questions

1. **Le diagnostic est-il juste ?** « La contrainte qui domine tout est
   le débit de l'étape 1, pas la qualité de la sélection. » Si vous êtes
   en désaccord, quel autre chiffre du tableau ci-dessus soutient votre
   lecture ?
2. **Quel est le chemin le plus court vers du R ?** Classez par
   R attendu par semaine d'effort, et dites pour chacun ce qui le
   falsifierait :
   (a) augmenter le débit de détection (plus de familles, plus
   d'instruments, seuils de détection plus larges) ;
   (b) augmenter le débit de la source externe (X/Grok, plus d'appels,
   plus de comptes) ;
   (c) construire le maillon « exécution » qui manque (écart fill réel /
   théorique) ;
   (d) autre chose que nous ne voyons pas.
3. **Le livre de l'étape 5 est-il utile aujourd'hui, ou prématuré ?**
   Il ne peut rien mesurer tant qu'aucune politique ne mord. Argument
   pour le garder : les règles de portefeuille sont un levier sur le R
   **indépendant de l'edge**, donc le seul disponible sur un labo dont
   toutes les familles sont négatives. Argument contre : c'est de
   l'outillage sur un entonnoir vide, exactement le reproche déjà fait
   deux fois à ce projet. Tranchez.
4. **Note /5** du plan tel qu'il est aujourd'hui, avec la seule
   modification qui ferait le plus monter cette note.
