# Round 2 — écris le plan qui vaudrait 5/5

**Ta tâche n'est pas de noter, c'est d'ÉCRIRE.** Le round 1 a fait
noter un plan d'architecture de recherche par quatre comex
indépendants. Verdict : **2/5, 3/5, 2/5, 2/5** — unanimité pour ne pas
lancer en l'état. On te donne le plan, les critiques verbatim, et on te
demande **le plan révisé qui obtiendrait 5/5** à un second passage.

Ignore toute limite de longueur mentionnée ailleurs : on veut le plan
COMPLET, ~1000 mots, structuré, exécutable. Un plan que trois autres
voix vont noter — écris-le en sachant qu'elles chercheront la faille.

---

## 1. Le contexte minimal

Système de recherche de setups de trading BTC/ETH. Détection par CODE
(jamais LLM), cartes de prédiction hashées à l'émission, résolution
automatique sur bougies, résultat en **R** (multiple du risque). **Zéro
capital** pendant la calibration. Doctrine : *le backtest est un VETO,
jamais une preuve* (±0,4R d'IC à n=20) ; la validation est **forward**,
via des bras témoins qui journalisent sans rien publier.

**Le déclencheur du plan** : une famille classique (sweep-reclaim) a
été déclarée morte à −0,166R… parce que l'instrument de mesure poolait
deux populations que le détecteur séparait pourtant lui-même (23 setups
confirmés par le flux à +0,38R, 62 non confirmés à −0,36R). Une famille
réelle tuée par une régression d'instrument, invisible pendant deux
passes, avec une suite de tests entièrement verte.

**Diagnostic structurel retenu** : le projet protège lourdement contre
les FAUX POSITIFS (pré-enregistrement, lignes de veto, planchers de N,
forward-only) et **pas du tout contre les FAUX NÉGATIFS**. Or son
problème réel est « on ne trouve aucun setup » — dans cet état, le faux
négatif est l'erreur chère.

## 2. Le plan noté 2/5 (résumé)

- **P1 Calibration** : un instrument reconstruit doit reproduire un
  résultat connu avant usage. *Livré.*
- **P2 Constats exécutables** : tout fait empirique devient une ligne
  de registre nommant le test qui le maintient. *Livré.*
- **P3 Re-mesure ≠ reparamétrage** : reparamétrer jusqu'au vert reste
  interdit ; refaire une mesure produite par un instrument défectueux
  devient obligatoire. Parade : « défaut DÉMONTRÉ, ligne de code citée
  ou dérivation écrite, jamais un doute invoqué ».
- **P4** : revue adversariale des verdicts de mort.
- **Chantier 2** : carte de couverture des écoles de trading + une
  famille TPO spécifiée (le cadre Market Profile est absent du code).
- **Chantier 3** : **un agent par APPROCHE** (auction, orderflow,
  positionnement, temporel, cross-asset), mandat en trois parts —
  couvrir sa carte, auditer les morts de son domaine, proposer des
  candidats avec un budget déclaré. Aucun agent n'a le droit de
  déclarer un edge.

## 3. Les critiques du round 1, verbatim

**Sur le chantier 3 — les quatre voix, unanimes :**
- *« cinq agents-domaines sur un VPS de 961 Mo avec un canal séquentiel
  à 40 s, c'est de l'organigramme, pas de l'infrastructure »* (CEO)
- *« "N agents en parallèle" est un mensonge affiché ; un seul
  agent-approche à la fois, en rotation, est la vérité budgétaire, et
  le plan ne la dit pas »* (CFO)
- *« multiplier les agents en parallèle sans budget p-hacking global
  garantit du data mining distribué »* (Risk)
- Contre-proposition convergente : **rotation séquentielle**, un seul
  mandat actif, 2 semaines par domaine, livrable = carte + 1 candidat
  pré-enregistré ou verdict « domaine épuisé ».
- Variante plus radicale (Gemini) : *« abandonner l'architecture
  multi-agents LLM pour la recherche — des pipelines Python
  déterministes, 0 $ d'API, 0 Mo de RAM gaspillés »*.

**Sur P3 — trois voix sur quatre :**
- *« un chercheur motivé trouve toujours une ligne de code
  critiquable ; il manque un quota de réouvertures »*
- *« P3 est dangereux si "défaut démontré" devient facile à plaider »*
- *« toute réouverture exige une ligne de code fautive citée +
  signature du Risk ; tout doute subjectif est non recevable »*

**Sur la valeur produit :**
- *« zéro brief amélioré, zéro carte supplémentaire ; tout le budget
  part en méta-recherche pendant que le produit dit encore "on ne
  trouve aucun setup" »* (CPO)
- *« aucun impact lecture prévu : verdicts, carte de couverture,
  audits de morts n'ont pas de surface de restitution — un registre
  qu'on ne lit pas régresse en silence, exactement la classe de bug
  qu'on vient de payer »* (CDO)

**Sur la mesure :**
- *« il manque des tests d'invariants end-to-end + stratification
  obligatoire : si un champ existait (ex. `grade`) et disparaît de
  l'agrégat, build fail »* (Risk) — aujourd'hui ce n'est qu'un
  avertissement, pas un échec.
- *« remplacer l'approximation (H+L+C)/3 du profil de volume par une
  vraie distribution par bins de prix ; sans cette primitive, le
  chantier TPO n'est qu'une illusion conceptuelle »*

## 4. Ce qui est DÉJÀ corrigé — ne le re-propose pas

- **Sweep-reclaim confirmé par le flux est CÂBLÉ** en bras témoin
  depuis (recommandation n°1 du round 1, faite avant le vote).
- La ligne de veto est désormais **dérivée** et non choisie, les
  cellules illisibles ne comptent plus comme des échecs, et un
  dénominateur de comparaisons multiples s'imprime à chaque verdict.

**Points où le round 1 s'est trompé** (ne perds pas de mots dessus) :
le revenu est à zéro PAR DÉCISION pendant la calibration (le siège CRO
suit la *readiness*, pas le chiffre d'affaires) ; et rien ne publie —
tous les bras sont témoins, aucune carte d'agent n'atteint le lecteur.

## 5. Les contraintes dures qu'un plan 5/5 doit respecter

- **~50 $/mois**, tout compris.
- **Un VPS de 961 Mo**, seul endroit où le pipeline tourne (le reste
  est géo-bloqué par les API de marché).
- **Canal d'exécution séquentiel, ~40 s l'aller-retour, une commande
  à la fois.**
- La couche de sélection est **forward-only par contrainte de
  données** : le replay ne porte aucun flux (funding/OI/CVD), donc
  aucun setup ne peut jamais être « sélectionné » dans un backtest.
- Le lecteur est UNE personne, dont le temps est l'actif le plus rare.

## 6. Ce qu'on attend de toi

Écris **le plan révisé**, dans cette forme :

1. **Le principe directeur** en une phrase — ce qui change par rapport
   au plan 2/5, et pourquoi ça répond au diagnostic (faux négatifs).
2. **Les règles permanentes** : garde, amende ou supprime P1-P4. Pour
   P3 en particulier, donne la **formulation exacte** que tu juges
   inattaquable, quota compris s'il en faut un.
3. **Les chantiers**, ordonnés, avec pour chacun : le livrable, le
   critère de fin, le coût réel (temps humain, $ d'API, Mo de VPS), et
   **ce qui se passe s'il échoue**.
4. **La surface de lecture** : où et comment Vincent voit l'état de la
   recherche sans le demander.
5. **Ce que le plan NE FAIT PAS**, explicitement — un plan qui prétend
   tout couvrir sur cette infra est le défaut qu'on vient de payer.
6. **Le premier livrable exécutable de la semaine 1**, précis au point
   qu'on puisse le commencer demain matin.

Termine par la **note que tu donnerais toi-même** à ton propre plan, et
la faille qu'un comex adverse attaquerait en premier.
