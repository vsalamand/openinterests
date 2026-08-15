# Question aux sièges — l'étape 4 est-elle affamée, et par quoi ?

**Statut : QUESTION posée AVANT toute proposition (clause du 2026-08-15,
Vincent). Aucun plan n'est joint. Aucun code n'est écrit.**

Le format précédent envoyait un plan fini à noter. Un siège à qui on
demande une note note le plan qu'on lui montre ; il ne peut pas dire
« vous avez mal posé la question » — ce qui est exactement ce qui s'est
produit le 14 août, où un siège a dû glisser *« le problème racine est
la gouvernance d'évolution »* sous un titre « ce que vous n'avez pas
vu », parce que rien dans le format ne l'invitait à le dire.

Ici il n'y a que des faits mesurés et des questions.

---

## 1. Les faits, tous vérifiables dans les journaux

**Le R cumulé du projet** (calculé pour la première fois le 2026-08-15) :

| journal | n | R cumulé | R/trade |
|---|---|---|---|
| `cards.jsonl` — le produit lecteur | 30 | **−14,18R** | −0,473 |
| `filtered_cards.jsonl` — bras `raw` | 17 | +8,30R | +0,488 |
| `filtered_cards.jsonl` — bras `null` (contrôle) | 27 | −9,26R | −0,343 |
| `filtered_cards.jsonl` — bras `selected` | **2** | +0,66R | +0,329 |
| `shadow_cards.jsonl` — contrôle 2R mécanique | 16 | −2,66R | −0,166 |

**Le débit.** Le bras `selected` porte **2 résolutions sur 46**. Le
plancher de lecture d'un maillon est `LINK_MIN_N = 8` résolutions PAR
BRAS. Le journal `filtered_cards` couvre 5 jours de résolutions.

**Le rythme de règles.** Le ruleset a changé cinq fois en cinq jours
(2.2 → 2.4 → 2.5 → 2.6 → 2.8). `cohorts()` refuse de pooler les
moyennes à travers les versions — refus que je ne conteste pas et qui
n'est pas la question ici.

**Le contrôle bat le produit.** −0,166R/trade pour le contrôle mécanique
2R contre −0,473R/trade pour le produit. Sur BTC : −0,123 contre −0,516.
C'est l'hypothèse H-C pré-enregistrée, et le signe est contre le
produit. Lecture partiellement en cours de round : déviation enregistrée,
chiffre strictement descriptif.

## 2. L'arithmétique que je n'arrive pas à faire tenir

Le comex du 2026-08-14 converge, 4 voix sur 4, sur une **fenêtre de
mesure gelée** (7 jours selon l'un, 14 selon un autre) : figer le
ruleset le temps qu'une version accumule assez de cartes pour être
jugée.

Je ne parviens pas à faire tenir le calcul. Au débit observé — environ
0,4 résolution `selected` par jour — une fenêtre de 14 jours produit de
l'ordre de **5 à 6 résolutions**, sous le plancher de 8. **Une fenêtre
gelée seule ne rend donc rien lisible**, elle immobilise le produit
pendant deux semaines pour un maillon qui reste muet.

Si ce calcul est faux, je veux le savoir : c'est le pivot de tout.

## 3. Les questions, par siège

**CTO — modes de défaillance silencieux.**
1. Le calcul du §2 tient-il ? Si oui, la fenêtre gelée recommandée le
   14 août est-elle sans objet tant que le débit n'a pas bougé, ou est-
   ce que je rate un chemin par lequel elle produit quand même une
   lecture ?
2. Y a-t-il une façon d'obtenir une lecture du maillon SÉLECTION sans
   toucher ni au seuil ni à la fenêtre — par exemple en la recalculant
   hors ligne sur un sur-ensemble déjà journalisé ?
3. Qu'est-ce qui casse en silence si le débit augmente d'un ordre de
   grandeur (capacité, coût, résolveur, chevauchement des fills) ?

**CPO — valeur lecteur et périmètre.**
4. Le produit lecteur est à −14,18R sur 30 résolutions. Est-ce que la
   question du débit du LABORATOIRE est seulement la bonne question
   aujourd'hui, ou est-ce que le produit a un problème antérieur qui la
   rend secondaire ?
5. Un siège a chiffré le 14 août un corridor de passage cible de 20-40 %
   contre les 4 % actuels. D'où vient cet ordre de grandeur, et qu'est-
   ce qui le rendrait faux ici ?

**Risk — intégrité de la mesure.**
6. Élargir un filtre pour rendre une mesure possible : à quelle
   condition est-ce de la mesure, et à quelle condition est-ce du
   reparamétrage jusqu'au vert (interdit, clause du 2026-08-11) ?
7. Existe-t-il une asymétrie de capture ici — un sur-ensemble journalisé
   permet-il de reconstruire a posteriori n'importe quel filtre plus
   strict, alors que l'inverse est impossible ? Si oui, est-ce que ça
   change la nature du risque, ou est-ce un raisonnement qui se retourne
   contre lui-même ?

**À tous les sièges.**
8. **Qu'est-ce que je n'ai pas vu ?** Les faits du §1 sont posés comme
   un problème de DÉBIT. Est-ce le bon cadrage ?
9. Ce que je ne demande PAS : un niveau de seuil. Tout seuil qui REFUSE
   quelque chose appartient à Vincent (clause du 2026-08-12). Je demande
   le raisonnement, pas le chiffre.
