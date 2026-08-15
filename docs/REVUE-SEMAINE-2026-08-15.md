# Revue de la semaine — dossier de travail

**Pour qui** : une session Fable, le soir du 2026-08-15.
**Pourquoi ce document** : pour que la session démarre sur des faits au
lieu de reconstruire le contexte à partir de l'historique git.

**Ce qu'il ne faut PAS refaire** : une revue de code. La revue QA a lu
chaque diff de la semaine, bloqué une dizaine de fois, et tous ses
findings sont fermés. C'est la vérification la moins chère et elle a
déjà été achetée.

---

## 1. Les chiffres publiés cette semaine

Ils doivent se réconcilier entre eux. Le défaut le plus cher de la
semaine a été trouvé parce que deux comptes voisins ne collaient pas —
et il avait survécu à 1 390 tests verts.

| grandeur | valeur | source |
|---|---|---|
| R cumulé, produit lecteur | **−14,18R** sur 30 résolutions | `cards.jsonl` |
| R par trade, produit | −0,473R | idem |
| R par trade, contrôle mécanique 2R | −0,166R | `shadow_cards.jsonl`, n=16 |
| idem, sur BTC seul | produit −0,516 · contrôle −0,123 | idem |
| groupe test (raw), labo | +8,30R sur 17 | `filtered_cards.jsonl` |
| groupe contrôle (null), labo | −9,26R sur 27 | idem |
| setup cards notées | 14 | idem |
| taux de passage du score | **79 %** (11 sur 14) | idem |
| débit | 4,67 résolutions/jour sur 3 jours | idem |
| doublons `selected` émis | **2** | idem |

**L'anomalie déjà trouvée, et sa cause** : 11 setups passent le score,
2 doublons seulement existent. Cause : la règle de production a trois
conditions (veto de structure, minimum d'axes évaluables, part de 4 sur
6) et le calcul n'en appliquait qu'une. Corrigé.

**Une erreur déjà reconnue** : un taux de passage de 4 % a été annoncé
à Vincent et aux quatre sièges du comex, qui ont raisonné dessus. Le
vrai chiffre est 79 %. Le 4 % divisait les doublons émis par TOUTES les
résolutions, en mélangeant le groupe contrôle et les cartes non notées
dans le dénominateur.

**La question à poser** : parmi les chiffres du tableau, y en a-t-il
deux autres qui ne se réconcilient pas ?

## 2. Les décisions produit prises cette semaine

Chacune a été prise séparément. Personne n'a vérifié qu'elles sont
compatibles entre elles.

1. **Produit lecteur en shadow** (2026-08-15). Il tourne, il ne publie
   plus. Motif : −0,473R par trade, battu par un contrôle mécanique.
   Coupure par destination sur les trois runners qui publient.
2. **Plafond de portefeuille `cap5`** : au plus cinq positions
   simultanées. Une position fermée rend sa place.
3. **Capital fictif à 1 % du courant** : 10 000 $ fictifs, 1R = 1 % du
   capital courant, affiché à côté du R.
4. **Protocole figé avant test** : la date d'inscription d'une
   hypothèse est la coupure train/test, appliquée dans la fonction qui
   évalue.
5. **Le siège comex est consulté AVANT toute proposition**, pas après.
6. **Vocabulaire standard** dans tous les échanges.
7. **La revue QA ne bascule plus de modèle** : Sonnet seul, un échec
   bloque.

**Les questions à poser** : une paire se contredit-elle ? Laquelle n'a
pas de test qui la garde ? Laquelle a été décidée mais jamais
implémentée ?

## 3. Ce qui a été construit, et par qui c'est lu

La lentille « qui lit la sortie » appliquée à la semaine, pas à un
diff. Cette semaine, deux instruments ont été construits et branchés à
rien le jour même.

| construit | lu par |
|---|---|
| R cumulé poolé | dashboard + rapport hebdo |
| courbe de capital fictif | dashboard |
| journal des setups rejetés faute de donnée | `health_check` |
| registre des hypothèses | `run-daily`, tous les jours |
| verdicts des sièges comex | fichier à côté de la question |
| KPI qualité de la revue | rapport hebdo |
| décomposition du R par étape | `cron.log` — **et rien ne la consomme** |

**La question à poser** : que reste-t-il dans cette liste dont la
sortie ne déclenche aucune action ?

## 4. Les erreurs de la journée, classées

Fournies telles quelles : le diagnostic vaut plus que la liste.

**Inattention** (une relecture les attrapait) : `[fresh]` dans un
message de commit déclenchant une génération payante ; un chemin
relatif cassant 15 tests ; un test dépendant du jour de la semaine ;
des guillemets imbriqués ; un script d'édition en échec poussé quand
même ; une page affichant « creux maximal » contre la règle de
vocabulaire du même commit.

**Affirmation avant vérification** : trois faits annoncés à Vincent et
faux, vérifiables en une commande. Plus le taux de passage à 4 %.

**Défauts de conception trouvés par la revue, pas par moi** : deux
implémentations du même calcul dans un diff dont les commentaires
dénoncent ce défaut ; un test tautologique ; un test utilisant des
doublures en prétendant l'inverse ; un `return 2` arrêtant tout le
pipeline en contredisant son propre message de commit ; **deux fois**
une assertion sur du texte source au lieu d'un effet.

**Les questions à poser** : ces classes ont-elles une cause commune
plus profonde que « lots trop gros » et « affirmer avant vérifier » ?
Et quel garde-fou, qui tourne SANS l'agent, les attraperait ?

## 5. Ce qui reste ouvert

- L'étape 7 du cycle — l'optimisation — ne reboucle pas. La
  décomposition se calcule et rien ne la consomme.
- Le lot en cours n'est pas mergé. La revue QA l'a bloqué à plusieurs
  reprises ; les findings sont fermés à chaque fois.
- Le premier verdict sur la sélection est à ~5 jours au débit mesuré,
  quand le côté « rejeté » du seuil atteindra 8 résolutions.

## 6. Ce que ce document ne contient pas

Le code. Les diffs. Les logs de la revue. Ils sont dans le dépôt et
dans les journaux GitHub, et les redonner ici ferait relire à Fable ce
que la revue QA a déjà lu.
