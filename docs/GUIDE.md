# Guide de lecture de la spécification

`ROADMAP-V5.2.md` fait 68 ko. **Cette page existe pour que vous n'ayez jamais
à la lire en entier.** Elle donne le vocabulaire, la forme du protocole, et
une table qui envoie directement à la bonne partie.

> ⚠️ Ce guide est une **aide à la lecture**, pas une source. En cas de
> désaccord entre cette page et `ROADMAP-V5.2.md`, **la spec gelée fait foi** —
> et ce guide a un bug à corriger.

---

## 1. Le vocabulaire, une fois pour toutes

Six mots suffisent à lire n'importe quel verdict du projet.

| Mot | Ce que c'est | Pourquoi ça existe |
|---|---|---|
| **R** | L'unité de risque. Un trade qui gagne « 1 R » gagne exactement ce qu'il risquait | Rend comparables des positions de tailles différentes, sans parler d'euros |
| **`R_an`** | Le R annualisé du portefeuille, sur la série des R **journaliers** | L'agrégation quotidienne **est** la correction du clustering : dix perps qui cassent le même jour font **une** observation, pas dix |
| **SR** | Le Sharpe. Rendement par unité de volatilité | La statistique d'**existence** : y a-t-il un signal au-dessus du bruit ? |
| **Calmar** (`R_an / maxDD_robuste`) | Rendement par unité de douleur | La statistique de **viabilité** : c'est la seule forme sous laquelle « je tolère 20 % de drawdown » se traduit en rendement |
| **Un regard** | Une exécution de l'évaluation d'issue — le moment où l'on calcule un `R` | Le vrai risque n'est pas l'ajustement de paramètres (il n'y en a pas), c'est le **nombre de fois où l'on regarde le résultat** |
| **Le témoin** (C0, T-BH) | Une stratégie bête de référence, tournée en parallèle | Sans témoin, on peut « réussir » en achetant simplement du bêta et appeler ça un edge. C'est exactement ce qui a tué Experiment #1 — et ce que le témoin a révélé |

**Quelques autres, croisés partout :**

- **`maxDD_robuste`** — le drawdown maximal pris comme **quantile bootstrap**, pas comme observation unique. Sur un an, un maxDD observé a 30 à 50 % d'écart type relatif : il mesure la fenêtre, pas le système.
- **`C_min` / `C_max`** — le capital minimal viable (sortie **mécanique** du protocole, jamais choisi) et l'échelle cible (100 000 $, arbitré par Vincent).
- **`J × V`** — 15 jours-opérateur par an × 400 $/jour. Le coût de faire tourner la machine. Un système qui ne le couvre pas est tué (K5).
- **Fenêtre `research` / `validation` / `holdout` / `forward`** — de la plus regardée à la jamais-lue. Une fenêtre regardée est **contaminée** : elle a produit l'idée, elle ne peut plus la juger.

---

## 2. La forme du protocole, et pourquoi elle est comme ça

### Le fait dur qui détermine tout

L'erreur type du Sharpe vaut environ `1/√T`. Avec 1,28 an de fenêtre research,
`SE(SR) ≈ 0,88`. Concrètement :

> **Un `SR = 1,0` mesuré a un intervalle de confiance à 90 % de [−0,45 ; +2,45].**

Pour être *convaincu* d'un `SR` vrai de 1,0, il faudrait **4 ans** de données
gelées. On en a 2,28, dont une partie déjà regardée.

**Conséquence, énoncée plutôt que contournée :** sur cette fenêtre on ne peut
éliminer qu'une hypothèse dont l'estimation ponctuelle est *négative*. Tout le
protocole découle de là.

### Les trois niveaux — chaque étage a sa métrique, verrouillée

```mermaid
flowchart TD
    N1["<b>N1 · ÉCRAN</b><br/>fenêtre : research<br/>métrique : <b>SR</b><br/>—<br/>continuer si R_an > 0 et SR > 0,3<br/>réfuter si borne haute 90 % du SR < 0,3"]
    N2["<b>N2 · COHÉRENCE</b><br/>fenêtre : validation + holdout<br/>métrique : <b>Calmar</b><br/>—<br/>signe conservé · magnitude ≥ 50 %<br/>positif sur ≥ 2 des 3 sous-périodes<br/>Calmar ≥ 0,4 · bat le témoin"]
    N3["<b>N3 · CONVICTION</b><br/>fenêtre : holdout + forward SEULEMENT<br/>métrique : <b>R_an</b><br/>—<br/>borne basse 95 % de R_an > 0<br/>Bonferroni sur le registre"]

    N1 -->|"élimine.<br/><b>ne démontre rien</b>"| N2
    N2 -->|"non-dégradation + viabilité.<br/><b>pas une preuve d'edge</b>"| N3
    N3 --> P["<b>Preuve.</b><br/>Après le live."]

    style N1 fill:#78350f,stroke:#b45309,color:#fef3c7
    style N2 fill:#1e3a5f,stroke:#3b82f6,color:#dbeafe
    style N3 fill:#064e3b,stroke:#059669,color:#d1fae5
    style P fill:#064e3b,stroke:#059669,color:#d1fae5
```

**Lire un gate dans la métrique d'un autre étage est une violation du
protocole, pas une variante.** Existence → SR. Viabilité → Calmar. Preuve → `R_an`.

### Ce que C2 fait vraiment — les caractéristiques opératoires, pré-enregistrées

| SR vrai | P(passe C2) | P(réfutée) |
|---|---|---|
| 0,0 — pure nullité | **37 %** | 17 % |
| 0,5 | 59 % | 7 % |
| 0,8 — bon système | 71 % | 3 % |
| 1,5 | 91 % | 0 % |

Deux lectures, à tenir ensemble :

- **C2 tue un bon système ~25-30 % du temps.** C'est le prix irréductible de 1,28 an de données. Donc **un KILL K1 ne prouve jamais l'absence d'edge** — il se lit « pile ou face défavorable n'est pas exclu ».
- **C2 laisse passer une nullité 37 % du temps.** Donc passer C2 ne prouve rien non plus. Le vrai filtre est la chaîne N2.

Ce seuil **n'est pas à optimiser**. Le modifier pour « améliorer la puissance »
transformerait un écran en objectif.

### Le budget de regards, et ce qui est gratuit

> **Un calcul qui ne touche pas `R` ne consomme pas de regard.**

C'est toute la raison d'être de la scission **C1 / C2** : le recensement des
signaux (combien d'entrées, quelle durée de détention, quel capital minimal)
est **gratuit** — et les pivots se décident là, **avant** d'avoir vu le moindre `R`.

- **V5.2** : trois évaluations d'issue sur research, pour tout le projet.
- **Experiment #2** : deux (E2-C2 et E2-E).
- **Aucune exemption.** Un bug reste corrigeable ; il n'est pas gratuit. Chaque exécution est journalisée dans [`v5/LOOKS.jsonl`](v5/LOOKS.jsonl) et durcit le seuil d'acceptation par `α / (k × m)`.

### La doctrine du pari borné

À `SR = 1,0`, la conviction demanderait 4 ans. On ne les a pas. Le protocole
dit donc franchement :

> **L'engagement de capital ne peut pas être une décision de preuve.
> C'est un pari sous perte bornée.**

Conditions cumulatives : **(a)** N1 et N2 franchis · **(b)** mécanisme documenté
**hors** du crypto — donc non découvert dans ces données · **(c)** économie
viable à l'estimation ponctuelle · **(d)** perte maximale plafonnée et pré-écrite.

**Le prix est chiffré et assumé** : un bruit pur a environ **10 %** de chances
de franchir toute la chaîne jusqu'au micro-live. Ce n'est pas un défaut de
rigueur, c'est la conséquence du pari borné — le scénario coûte au plus la
tolérance de drawdown, et le live gelé est précisément ce qui le démasque.

### La clause de clôture — la partie qu'on oublie toujours d'écrire

Le résultat **le plus probable** du protocole est « indéterminé ». Alors :

- **Au moins une indéterminée dont l'estimation ponctuelle franchit la barre économique** → micro-live gelé.
- **Aucune** → **arrêt**. « Il n'y a pas d'edge directionnel simple accessible à cette échelle sur HL » **est un résultat**, et l'archive reste un actif.

Sans cette clause, un projet de ce type tourne indéfiniment en « pas encore
concluant » — la façon la plus courante dont il meurt sans jamais se déclarer mort.

---

## 3. Les kills, en un coup d'œil

| Code | Se déclenche si | Quand |
|---|---|---|
| **K1** | Aucune hypothèse à `R_an > 0` et `SR > 0,3` ; ou borne haute 90 % du SR < 0,3 partout | C2 |
| **K2** | Dégradation totale à N2, ou Calmar < 0,4 | E |
| **K3** | `R_modélisé − R_réalisé` > 0,10 R sur ≥ 60 trades, sans cause identifiée | shadow / live |
| **K4** | Drawdown live > 1,25 × la tolérance déclarée | live |
| **K5** | Économie à l'échelle : ne couvre pas `J × V`, ou Calmar live < 0,3, ou rendement à `C_max` < 6,2 %/an | 12 mois de live gelé |

**Les portes de capital** ne sont pas des kills — un échec de porte est une
**retenue au palier courant**, ré-évaluée plus tard :

```
C_min ──► 10 k$ ──► 25 k$ ──► 50 k$ ──► 100 k$
          3 mois     6 mois    12 mois
          ≥60 tr.    ≥150 tr.  ≥300 tr. + N3 franchi
```

---

## 4. Table de navigation — allez directement à la bonne partie

| Votre question | Partie de `ROADMAP-V5.2.md` |
|---|---|
| Pourquoi ce projet existe, et quelle question arbitre toute décision | **Partie 0** · L'invariant directeur |
| Qu'est-ce qui est obligatoire, optionnel, purement informatif | **Partie 1** · Les trois tiers (T1/T2/T3) |
| Pourquoi ce bloc de travail et pas un autre | **Partie 2** · tableau coût / incertitude réduite / risque d'overfit |
| Comment le R se traduit en euros, quelle est la friction réelle | **Partie 3** · L'économie |
| Quelles données existent vraiment, vérifiées | **Partie 4** · Le substrat |
| **Tout le protocole statistique** | **Partie 5** ← le cœur ; §5.3 les niveaux, §5.5 la doctrine, §5.7 les regards |
| Ce que sont H1, H2, H3, H4 et les témoins | **Partie 6** · Les hypothèses |
| Comment l'univers est construit sans biais de survivance | **Partie 7** · L'univers point-in-time |
| Comment un ordre est modélisé, les trois modèles de fill | **Partie 8** · Exécution et fill |
| Comment les hypothèses deviennent un portefeuille | **Partie 9** · La découverte du portefeuille |
| Le calendrier étape par étape, avec les GO/KILL | **Partie 11** · Roadmap d'exécution |
| Tous les kills et toutes les portes de capital | **Partie 12** |
| Ce qui est gardé et ce qui est jeté du projet v4 | **Partie 13** |
| La liste des invariants opposables | **Annexe A** |
| Ce que Vincent a arbitré, et quand | **Annexes C et G** |
| Ce que les revues adversariales ont retiré ou rejeté | **Annexes E et F** |
| Les limites assumées, non résolues | **Annexe D** |

---

## 5. Pour l'expérience en cours

`EXPERIMENT-2-PROPOSAL.md` suit la même grammaire, en plus court :

| | |
|---|---|
| **La question** | Le filtre de régime C0 bat-il, **en Calmar**, le simple buy-and-hold du même panier — net de friction **et de funding complet** ? |
| **Pourquoi le Calmar et pas le rendement** | La valeur documentée d'un filtre de tendance est la **réduction du drawdown**. Un filtre qui ne bat pas le B&H n'a pas de raison d'exister |
| **Les bras** | `H-R1` (le filtre, long-only) contre `T-BH` (le panier détenu sans rien faire) |
| **Données propres** | Research-2 (2025-09 → 2026-05) et Holdout-2 (2026-06 → 2026-08). Research-1 est **contaminée** : les 4 regards d'Exp1 y ont lu le résultat de C0 |
| **Le risque n°1, déclaré** | On étudie C0 *parce qu'*il a brillé sur Research-1. Post-hoc de sélection, réel et irréductible — mitigé par : paramètres gelés avant Exp1, mécanisme documenté depuis 50 ans hors crypto, fenêtres jamais lues, et la barre « battre T-BH » |
| **Coût jusqu'au verdict** | ~2-3 jours. Chemin d'arrêt le plus court : E2-K1 au jour ~2 |
