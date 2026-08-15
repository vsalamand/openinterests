# Question aux sièges — Vincent a tranché « garder toutes les cartes ».
# Qu'est-ce que ça change réellement, et qu'est-ce que ça casse ?

**Statut : QUESTION posée AVANT toute proposition (clause du 2026-08-15,
Vincent). Aucun plan n'est joint. Aucun code n'est écrit.**

Le format précédent envoyait un plan fini à noter. Un siège à qui on
demande une note note le plan qu'on lui montre ; il ne peut pas dire
« vous avez mal posé la question » — ce qui s'est produit le 14 août, où
un siège a dû glisser *« le problème racine est la gouvernance
d'évolution »* sous un titre « ce que vous n'avez pas vu ».

Ici il n'y a que des faits vérifiés et des questions.

---

## 1. L'arbitrage rendu

Vincent, 2026-08-15 : *« garder toutes les cartes émises. Revoyons les
règles de sélection ensuite. »*

C'est un seuil qui REFUSE, donc son niveau lui appartient (clause du
2026-08-12). La décision est prise. Ce document ne la rediscute pas ; il
demande ce qu'elle implique.

## 2. LE FAIT QUI CORRIGE MON PROPRE CADRAGE

J'avais présenté la situation comme « le filtre ne laisse passer que
4 % ». **En lisant le code, c'est faux au sens qui compte.** Il y a
TROIS portes, et une seule perd quelque chose :

| porte | ce qu'elle fait | journalisé ? |
|---|---|---|
| `axis_gate` | tue le setup quand la donnée pour le juger manque (flux taker absent, série OI ou funding vide) | **NON — nulle part** |
| `family_allowed` (sélecteur gamma) | bloque une famille selon le régime des dealers | oui, bras `raw` |
| `SELECT_MIN` | seuil de confluence à 4 axes | oui, bras `raw`, **avec son score exact** |

`SELECT_MIN` **ne perd rien**. Chaque setup détecté est journalisé en
carte `raw` portant `sel_score`, `sel_axes`, `sel_judged`,
`sel_frontier`. La carte `selected` n'est qu'un JUMEAU du sous-ensemble
qui passe. Le commentaire du scan l'écrit noir sur blanc :

> *« the exact score rides EVERY raw card, so the arms are DERIVED at
> read time instead of duplicated as cards »*

**Donc, pour la sélection, ce que Vincent demande est déjà vrai** — et
l'était avant sa demande.

Ce qui ne l'est pas : `axis_gate`. Un setup tué là n'existe **nulle
part** comme donnée, seulement comme un compteur dans un log. C'est la
seule vraie perte de capture, et c'est un problème de DISPONIBILITÉ DE
DONNÉE, pas de seuil de sélection.

## 3. LE FAIT SUIVANT : on lit le mauvais bras

`r_attribution` calcule le maillon sélection comme `moyenne(arm ==
"selected") − moyenne(arm == "raw")`. Il lit donc le JUMEAU (n=2) au
lieu de dériver la coupure sur la population `raw` (n=17) où le score
est présent sur chaque carte.

L'instrument a été construit pour dériver ; le lecteur lit le duplicata.

**Conséquence directe** : le « débit trop faible » que j'ai annoncé hier
comme la contrainte structurelle du projet pourrait être un artefact de
lecture. Une sonde mesure en ce moment la distribution des scores sur
les 17 cartes raw résolues et le maillon dérivé à chaque seuil (3/4/5/6),
avec le n de chaque côté contre le plancher `LINK_MIN_N = 8`.

## 4. Le reste du contexte, inchangé

R cumulé du projet, calculé pour la première fois le 2026-08-15 :

| journal | n | R cumulé | R/trade |
|---|---|---|---|
| `cards.jsonl` — le produit lecteur | 30 | **−14,18R** | −0,473 |
| `filtered_cards.jsonl` — bras `raw` | 17 | +8,30R | +0,488 |
| `filtered_cards.jsonl` — bras `null` (contrôle) | 27 | −9,26R | −0,343 |
| `filtered_cards.jsonl` — bras `selected` | 2 | +0,66R | +0,329 |
| `shadow_cards.jsonl` — contrôle 2R mécanique | 16 | −2,66R | −0,166 |

Le contrôle mécanique bat le produit (−0,166 contre −0,473 par trade ;
sur BTC −0,123 contre −0,516). C'est H-C pré-enregistrée, le signe est
contre le produit, la lecture est descriptive et la déviation de
protocole est enregistrée.

## 5. Les questions, par siège

**CTO — modes de défaillance silencieux.**
1. Le §2 tient-il ? Ai-je raison de dire que `SELECT_MIN` ne perd rien,
   ou existe-t-il un chemin par lequel une carte `raw` n'est pas émise
   alors qu'un setup a été détecté ?
2. `axis_gate` tue sans journaliser. Journaliser un setup qu'on ne peut
   PAS juger — la donnée manque par définition — a-t-il un sens, ou
   est-ce que ça crée une population fantôme qui contaminera les
   lectures futures ? Quelle est la forme correcte : carte avec axes
   `None`, ligne de comptage horodatée, ou rien ?
3. Si le maillon sélection se dérive du score plutôt que du jumeau, le
   bras `selected` devient-il un duplicata mort à supprimer, ou porte-t-
   il une information que la dérivation perdrait (dédoublonnage,
   chevauchement des fills, résolution) ?
4. Qu'est-ce qui casse en silence si les cartes émises augmentent d'un
   ordre de grandeur — capacité, coût, résolveur, chevauchement ?

**Risk — intégrité de la mesure.**
5. Dériver le seuil au moment de la lecture, sur une population qui
   porte déjà son score : est-ce une lecture légitime, ou est-ce du
   reparamétrage jusqu'au vert par une autre porte (interdit, clause du
   2026-08-11) ? Qu'est-ce qui distingue formellement les deux ?
6. Si la réponse est « il faut pré-enregistrer le seuil avant de
   regarder les scores », alors la sonde du §3 grille-t-elle déjà cette
   possibilité en les regardant ?

**CPO — valeur lecteur et périmètre.**
7. Le produit lecteur est à −14,18R sur 30 résolutions et le contrôle
   mécanique fait mieux. Est-ce que la question de la sélection du
   LABORATOIRE est seulement la bonne priorité aujourd'hui ?
8. Vincent dit « revoyons les règles de sélection ensuite ». Sur quelle
   base une règle de sélection devrait-elle être reconstruite — le score
   de confluence actuel n'a jamais été mesuré, il a été choisi.

**À tous les sièges.**
9. **Qu'est-ce que je n'ai pas vu ?** J'ai déjà mal cadré ce sujet une
   fois aujourd'hui (§2). Le cadrage « débit / sélection » est-il le
   bon, ou est-il encore à côté ?
10. Ce que je ne demande PAS : un niveau de seuil. Tout seuil qui refuse
    appartient à Vincent. Je demande le raisonnement.
