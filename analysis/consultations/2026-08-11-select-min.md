# Le seuil de sélection `SELECT_MIN` n'a jamais été mesuré — proposition

**Ta tâche : valider, amender ou réfuter UNE proposition technique.**
Elle vient d'être formulée en fin de boucle de notation d'un plan
d'intégrité de la recherche (2/5 → ~3,9/5 en trois rounds). Le lecteur
a demandé qu'elle passe par le panel avant d'être ajoutée au plan.
Réponds en FRANÇAIS. Position tranchée d'abord.

---

## 1. Le contexte minimal

Système de détection de setups de trading intraday BTC/ETH. Détection
par CODE (jamais LLM), cartes de prédiction hashées à l'émission,
résolution automatique sur bougies, résultat en **R** (multiple du
risque). **Zéro capital** : tous les bras sont TÉMOINS, rien n'est
publié, rien n'atteint le lecteur. Doctrine en vigueur : *le backtest
est un VETO, jamais une preuve* (±0,4R d'IC à n=20) ; la validation est
**forward**.

Chaque setup détecté est journalisé en **paire** : un bras `raw` (tout
ce que le détecteur voit) et un bras `selected` (ce qui passe la couche
de sélection). Plus un bras nul. L'objet de la mesure est justement de
savoir si la couche de sélection ajoute quelque chose.

## 2. Le fait

La couche de sélection note chaque setup sur **six axes de confluence**
gelés 90 jours (régime, structure, funding, OI, CVD perp, divergence
spot/perp). Un setup est SÉLECTIONNÉ à partir d'un score de **4 sur 6** :

```python
SELECT_MIN = 4
```

**Ce 4 n'a jamais été mesuré contre quoi que ce soit.** Il a été
choisi. Il n'existe aucune trace d'une dérivation, d'un balayage, ni
d'une comparaison 3 vs 4 vs 5.

Et il ne PEUT pas l'être par replay. Le constat R-03 du projet, déjà
écrit et imprimé à chaque verdict : la reconstruction d'états
historiques ne porte **aucun flux** (funding, OI, CVD perp, CVD spot
sont `None`). Le code compte « axe non jugeable = défavorable » (biais
volontaire vers le bras brut). Conséquence arithmétique : en replay,
quatre des six axes sont structurellement `None`, tout setup rejoué
plafonne à **2/6**, et **aucun setup ne peut jamais être SÉLECTIONNÉ
dans un backtest.** La couche de sélection est forward-only par
contrainte de données.

## 3. Pourquoi ça remonte maintenant

Le même projet vient de découvrir qu'une famille classique
(sweep-reclaim) avait été déclarée morte par une **ligne de veto
choisie et non dérivée** (−0,15R). Recalculée à partir des constantes
déclarées, la vraie borne d'impossibilité est **−0,875R** — presque 6×
plus permissive. Deux verdicts de mort sont tombés avec ce seul
changement, sans toucher un détecteur.

`SELECT_MIN = 4` est **le même défaut de classe** : un nombre choisi
qui décide de la vie ou de la mort de setups, sans dérivation. Et
c'est de loin le filtre le plus restrictif du système, celui qui est
resté intact pendant que tout le reste s'assouplissait.

Le lecteur (un seul humain, son temps est l'actif le plus rare) a posé
exactement la bonne question : *« est-ce que ce plan sera aussi
restrictif qu'avant sur la sélection de setups valides ? »*

## 4. La proposition à valider

Ne pas choisir un nouveau seuil. **Faire trancher le forward.**

- À chaque détection, journaliser **plusieurs bras `selected`
  parallèles** — score ≥ 3, ≥ 4, ≥ 5 — en plus du bras `raw` et du
  bras nul déjà présents. Chaque bras porte son seuil dans son
  identité de cohorte.
- **Coût réel : nul.** Les bras témoins ne publient rien, ne prennent
  aucun capital, ne consomment pas d'appel LLM. Le même setup détecté
  alimente les trois bras ; il n'y a pas de détection supplémentaire,
  seulement une étiquette supplémentaire par carte.
- **Lecture pré-enregistrée** : à N poolé ≥ 40 par bras, on lit quel
  seuil ordonne les résultats. Si aucun n'ordonne, la couche de
  sélection elle-même est le suspect, pas son seuil.
- `SELECT_MIN = 4` **reste le seuil de production inchangé** pendant
  toute la mesure. Aucun changement adaptatif en cours de route.

## 5. L'objection que je vois moi-même

Trois bras au lieu d'un, est-ce que ça consomme le **budget de
comparaisons multiples** que ce même plan vient d'installer ? Ce
budget est un dénominateur unique partagé, imprimé à chaque verdict,
avec un plafond dérivé de `n ≤ log(0,80)/log(0,95)` ≈ **4 hypothèses**
par fenêtre pour tenir un risque familial ≤ 20 %.

Mon argument — à valider ou à casser : les trois bras sont des
**sous-ensembles emboîtés de la même détection**, pas trois hypothèses
indépendantes. Le bras ≥5 est inclus dans le ≥4, lui-même inclus dans
le ≥3. Ce n'est pas « je teste trois idées », c'est « je mesure une
courbe de réponse à un paramètre ». Mais je peux me tromper, et si
c'est trois jetons sur un budget de quatre, la proposition est
beaucoup moins gratuite qu'elle n'en a l'air.

## 6. Ce qu'on te demande

1. **La proposition est-elle valide ?** OUI / NON / OUI AVEC AMENDEMENT
   — et si amendement, lequel, précisément.
2. **L'objection §5 tient-elle ?** Trois bras emboîtés coûtent-ils 1 ou
   3 sur le budget de comparaisons multiples ? Donne le raisonnement,
   pas seulement le verdict.
3. **Quels seuils exactement ?** 3/4/5 est mon choix. Faut-il 2 et 6
   aux extrêmes (la courbe complète), ou est-ce du gaspillage de N ?
4. **Quand ?** Le plan a un chantier A en semaine 1 (invariant de
   stratification qui fait échouer le build si un champ de
   sous-population disparaît de l'agrégat) et un chantier B en
   semaines 2-3 (vraie primitive de profil de volume). Cette
   proposition passe-t-elle AVANT, PENDANT, ou APRÈS — et pourquoi ?
5. **Qu'est-ce que ça rate ?** Le vrai risque n'est peut-être pas le
   seuil mais les six axes eux-mêmes, ou la règle « non jugeable =
   défavorable ». Dis-le si c'est ton avis.

Termine par une **NOTE: x/5** de la proposition telle qu'écrite, et la
faille qu'un comex adverse attaquerait en premier.
