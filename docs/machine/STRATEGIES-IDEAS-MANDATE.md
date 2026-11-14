# Strategies : découvrir des trades et choisir ses méthodes — mandat exécutable du builder (Opus) — révision 1 du 2026-11-14

*Rédigé par Fable. **Ratifié par Vincent le 2026-11-14** sur la tête `30695e4` (#1321 : « Je ratifie le mandat de la
PR #1321 sur la tête 30695e4 »), le texte inchangé depuis ; direction du cadrage validée le même jour, avec quatre
décisions et deux raccords (§0). Cadrage, maquettes légères, relevé du code, recherche comparée et revue indépendante :
`openinterests-reviews/62-strategies-ideas-cadrage/` (`index.html`, `RELEVE-CODE.md`, `RECHERCHE.md`,
`CODEX-FRAMING.md`, `REVIEW.md`, `HANDOFF-OPUS.md` ; page https://claude.ai/artifact/7DM2mWhCM4gHyoDVMcbZtU). Là où ce
mandat et les maquettes diffèrent, le mandat prime. Base : `main` `05b234b1`. Autorité de livraison
`docs/LIVRAISON.md` ; niveau de risque : **sans capital** ; pilotage `docs/PILOTAGE.md`. Code, commits et textes
d'interface en anglais.*

## 0 · Les décisions de Vincent (2026-11-14)

Ses mots : « Je valide la direction du cadrage : Strategies pour découvrir les idées et gérer ses stratégies, Asset
pour examiner et confirmer, Portfolio pour suivre. » Il retient :

1. « le retrait de Trade Ideas de Markets » ;
2. « les idées terminées pendant 24 h, dans une section repliée, sans les présenter comme des résultats de trades » ;
3. « le remplacement de Playbook par Library filtrée sur Followed » ;
4. « deux colonnes Long / Short dès cette livraison sur ordinateur, avec les onglets correspondants au téléphone ».

Deux raccords : « chaque ligne de la liste d'idées sur Asset permet d'identifier sa stratégie ; un lien vers une idée
introuvable l'indique explicitement et n'ouvre jamais une autre idée. »

Cadre : « Le Builder reste inchangé. La partie Asset attend la stabilisation du chantier en cours ; les vrais écrans
intégrés feront l'objet du checkpoint prévu avant merge. » Le défaut existant des liens d'idée part en correction
séparée (§9).

## 1 · Le résultat, et ce que ce chantier ne touche pas

**Résultat.** Un nouvel utilisateur ouvre Strategies, comprend une opportunité et rejoint Asset pour examiner puis
confirmer son trade, sans créer de stratégie ni en suivre une auparavant. Vincent y retrouve chaque jour ce que ses
stratégies ont produit, et gère ses stratégies au même endroit.

**Rôles.** Markets : explorer et analyser les marchés. Strategies : découvrir les idées et les stratégies qui les
produisent. Portfolio : suivre son compte et ses positions. Asset : comprendre, préparer et confirmer un trade, manuel
ou issu d'une idée.

**Interdit dans ce chantier.** Toute modification des signaux, des stratégies, du juge des idées
(`research/ideas.py` : `judge`, `update`, `plan_of`, `live`, `taken`, `notify`), du plan, de la taille, du risque, de
la garde à l'envoi et du chemin d'ordre ; du Builder et de la page d'une stratégie au-delà des liens nommés au §4 ; du
texte du message Telegram ; de l'adresse `/strategies/` et de la barre du haut (35 pages épinglées la contiennent).
`ideas.py` se lit, il ne s'écrit pas — sauf une fonction de lecture ajoutée pour les idées terminées (§3.5).

## 2 · Strategies : deux vues

- `/strategies/` affiche **Ideas** ; `/strategies/library/` affiche **Library**. Un sélecteur « Ideas · Library » à
  côté du titre « Strategies ». `library` devient une adresse réservée : aucune stratégie ne porte cet identifiant
  (aucune ne le porte aujourd'hui ; la création le refuse).
- La nouvelle page vit sous `research/strategies/` (la garde `tests/test_strategies_guard.py` interdit à
  `momentum_breakout/` d'importer un module « strategies ») et lit les idées par `momentum_breakout.pages.trade_ideas`,
  la lecture que Markets et Asset utilisent déjà.

## 3 · Ideas

### 3.1 Ce qui est listé
Les idées en cours des stratégies en service, telles que `pages.trade_ideas` les rend : une idée prise par un trade en
cours n'y est pas et y revient si son ordre finit sans remplissage (règle existante). Un marché que le réseau de
l'ordre ne traite pas reste hors liste et compté au pied (« 4 not traded on Testnet »), règle existante. Plusieurs
idées sur un marché, sens opposés compris : une ligne par idée, aucun message de conflit.

### 3.2 Ordinateur : deux colonnes, Long et Short
Maquette « 1 bis ». Deux colonnes côte à côte, chacune son en-tête « Long · n », « Short · n ». Une ligne : le marché
et son prix (vivant, comme Markets), l'étiquette d'état existante du marché (position, ordre), la stratégie, sous elle
la raison telle que la carte d'idée la dit (« 4H close below $0.14189 »), l'âge du signal (« 9h ago ») et la fin de
validité. Pas de RR dans la ligne. La ligne entière ouvre l'actif sur cette idée ; aucun bouton dans la ligne. Une
colonne sans idée dit « No ideas » ; elle ne disparaît pas.

### 3.3 Téléphone : deux onglets
« Long · n » et « Short · n », sur le modèle du sélecteur de colonnes de Markets au téléphone. À l'ouverture : le
dernier onglet choisi sur l'appareil, sinon le premier qui a des idées. La ligne : marché et prix, stratégie, âge.

### 3.4 Ordre et filtres
- **Ordre** dans chaque colonne : la clôture du signal la plus récente d'abord ; à clôture égale, le volume 24h le plus
  élevé d'abord, puis l'ordre alphabétique. Le départage par volume est une proposition du cadrage, que Vincent n'a
  pas contestée ; il se confirme sur les vrais écrans. Jamais un départage qui bouge avec le prix.
- **Filtres** : « Followed » (bascule) et un menu des stratégies (une ou plusieurs, avec pour chacune le nombre d'idées
  que les filtres laissent ; « Followed » allumé, il ne liste que les suivies). Les bascules Long et Short des
  premières maquettes n'existent pas : les colonnes les remplacent.
- **Priorité** : les filtres de l'adresse l'emportent ; une adresse sans filtre reprend le dernier choix fait sur
  l'appareil ; à la première visite, tout est affiché. Un filtre actif est toujours visible comme tel.
- **Mise à jour** : sur place chaque minute, comme Markets, sans perdre ni les filtres ni la hauteur de défilement.

### 3.5 Les idées terminées, 24 heures
Une section repliée sous les deux colonnes, « Ended · 24h », avec son nombre. Dépliée : une ligne par idée terminée
depuis moins de 24 heures, son sens, sa stratégie, la raison de la fin et son heure. Raisons, dans ces mots : « Stop
touched », « Target touched », « Expired », « Strategy off ». Une idée jugée trop tard (`late`) n'y figure jamais :
elle n'a jamais été montrée.

**Jamais un résultat de trade** (décision 2) : aucun P&L, aucun R, aucun mot de gain ou de perte, aucune couleur de
résultat. C'est la fin d'un signal. L'heure est celle de la bougie d'une heure qui a montré la fin ; elle s'affiche à
l'heure, sans minute inventée. Une ligne terminée ouvre l'actif sur cette idée (§5.2).

### 3.6 États
- Aucune idée en cours : « No ideas » dans chaque colonne et « Next close HH:MM », comme aujourd'hui ; la section
  « Ended · 24h » en dessous si elle a des lignes ; sinon un lien « Browse Library ».
- « Followed » allumé sans aucune stratégie suivie : « You follow no strategy » et un geste, « Browse Library ». Un
  profil neuf suit par défaut les stratégies en service (`store.following`, inchangé) : cet état n'arrive qu'après
  avoir tout retiré.
- Les filtres ne laissent rien : « No ideas match » et « Clear filters ».

## 4 · Library, et la fin du Playbook

- Library est la bibliothèque servie aujourd'hui à `/strategies/`. Ajouts : des bascules « Followed n », « Mine »,
  « Archived » (à la place du sélecteur Library · Archived) ; une colonne « Live ideas », qui compte les mêmes idées
  que la liste d'Ideas pour cette stratégie et y mène, filtrée ; la règle du Stop sous le plan de chaque ligne.
- **L'onglet Playbook de Portfolio disparaît** (décision 3). Portfolio garde Portfolio, Risk, Trade journal, Settings.
  `/portfolio/playbook/` redirige vers Library filtrée sur Followed. Le mot « Playbook » quitte l'interface ;
  « Followed » le remplace. Tous les liens et retours qui visaient le Playbook visent Library (relevé :
  `RELEVE-CODE.md`, « Pages et adresses » ; l'état vide « Choose strategies » de Markets disparaît avec sa colonne).
- Follow garde son sens : la stratégie entre dans « Followed » et ses idées peuvent être notifiées selon les réglages
  de notifications. Aucune action de Library ne lit ni ne touche un ordre ou une position.
- **Le Builder et la page d'une stratégie restent inchangés**, hors leurs liens de retour.

## 5 · Asset

*Cette partie attend que le chantier en cours ait stabilisé `asset_page.py`, `idea_card.py` et `web_decide.py` sur
`main` (§7).*

### 5.1 La liste d'idées à gauche
Ouvert depuis Ideas, l'actif montre à gauche, à partir de 1 180 px, la liste d'idées sous les filtres de
l'utilisateur, à la place d'une colonne de Markets : une seule liste, dans l'ordre du §3.4, l'idée ouverte marquée.
**Chaque ligne permet d'identifier sa stratégie** (raccord 1) : le marché et son prix, Long ou Short, le nom de la
stratégie, l'âge. Un clic change d'actif sans quitter la page. Ouvert depuis Markets, l'actif garde sa colonne de
Markets et la même carte d'idée. L'onglet Strategies reste allumé (mécanisme existant, `ui.py`).

Sous 1 180 px et au téléphone, il n'y a pas de colonne de gauche : l'onglet Strategies, ou le retour du navigateur,
rend la liste avec ses filtres, son onglet et sa hauteur de défilement. La page d'actif ne reçoit pas de bouton
retour. Retenir la hauteur est à construire : le produit ne le fait nulle part.

### 5.2 Une idée demandée reste cette idée
**Un lien vers une idée n'ouvre jamais une autre idée** (raccord 2).

| L'idée demandée est… | Ce que montre l'actif |
|---|---|
| en cours | Sa carte ouverte, « Use this plan » : aujourd'hui |
| prise par un trade, ici ou ailleurs | Le trade : le bloc de trade dans son état, avec son origine. Aucune carte à reprendre |
| terminée (stop, Target, validité, stratégie arrêtée) | Sa carte dite « Ended » avec sa raison et son heure (§3.5), sans bouton, sans mot de résultat |
| introuvable (jamais montrée, oubliée après 30 jours, adresse fausse) | **« Idea not found », dit explicitement** à la place de la carte. Les autres idées en cours de l'actif restent repliées ; aucune ne s'ouvre d'elle-même ; aucune ligne d'idée sur le graphique |

Une page restée ouverte suit la même règle à son rafraîchissement de la minute : la carte passe à « Ended » ou cède la
place au trade, sans toucher à une préparation manuelle en cours. La vue rafraîchie de l'actif relit donc ses idées
(aujourd'hui elle ne le fait pas). Confirm et l'envoi gardent leur refus existant d'une idée morte (`idea_dead`),
inchangé.

Le reste de la carte, « Use this plan », l'origine portée jusqu'à la position et le bloc de trade manuel ne changent
pas.

## 6 · Markets

La colonne « Trade Ideas » quitte Markets (décision 1) : Explore propose ses trois colonnes de lectures ; le type de
colonne « ideas » n'est plus proposé ni rendu ; une colonne d'idées enregistrée dans un profil est retirée à la
lecture, sans décaler ce que désignent les autres colonnes enregistrées (un lien `?from=<n>` gardé ouvre toujours une
colonne valide). L'atterrissage au téléphone retombe sur sa règle générale (la première colonne qui a des lignes).
Pertes acceptées par la décision : les filtres de la barre de Markets appliqués aux idées, l'ouverture d'Explore sur
les idées au téléphone. Un actif ouvert depuis Markets affiche toujours la carte de son idée.

## 7 · Lots, budget, séquence

| Lot | Contenu | Lignes, tests compris |
|---|---|---|
| A · Ideas | La page, ses deux colonnes et ses onglets, ses filtres, sa mise à jour sur place, ses états ; les deux adresses | 650 – 950 |
| B · Library et Playbook | Bascules, Live ideas, Stop sous le plan ; retrait de l'onglet, redirection, liens | 300 – 500 |
| C · Asset | La liste à gauche avec la stratégie sur chaque ligne ; le retour à la hauteur ; §5.2 ; la carte relue chaque minute | 350 – 550 |
| D · Markets | Le retrait de la colonne, les profils enregistrés | 150 – 250 |
| E · Ended | La section « Ended · 24h » et la carte « Ended » | 200 – 300 |
| **Total** | 5 à 7 PR | **1 650 – 2 550** |

**Budget : 1 650 à 2 550 lignes, 6 à 9 jours de construction, arrêt au 13ᵉ jour** compté du premier commit. Les deux
colonnes remplacent la liste unique à budget égal (± 50 lignes). Recalibrage : la règle commune (cohésion d'une PR,
deux chiffres au brief) ; un dépassement du total se dit à Vincent avant d'être engagé.

**Séquence.** A, B et D ne touchent ni `asset_page.py`, ni `idea_card.py`, ni `web_decide.py` : ils avancent dès
maintenant, sans gêner le chantier en cours. C et la carte « Ended » de E attendent que ce chantier (règles du plan,
déplacement des lignes sur le graphique) soit mergé et ces trois fichiers stables. **Rien n'est mergé avant le
checkpoint du §8** : les PR restent en brouillon, car leurs écrans changent des références validées.

## 8 · Preuves d'acceptation, et le checkpoint

| Ce qui doit être vrai | Comment on l'observe |
|---|---|
| Un profil qui n'a rien créé ni choisi voit les idées en cours et en ouvre une | Parcours en navigateur (voie `journeys`) : Strategies → ligne → Asset, la carte de cette idée ouverte |
| Trois situations réelles donnent quelque chose | Scènes : une seule stratégie productive et un seul sens (les données du 2026-11-14) ; toutes les idées sur des marchés non traités par Testnet ; aucune idée ni fin récente |
| La liste et l'actif disent la même idée | Scène à plusieurs idées, dont deux sur un actif en sens opposés : même sens, même stratégie, même raison |
| Chaque ligne de la liste d'Asset nomme sa stratégie | Test de rendu de la colonne de gauche |
| L'idée demandée n'est jamais remplacée | Parcours à deux onglets : un Short pris dans l'un, sa ligne restée dans l'autre, un Long en cours sur le même actif ; l'actif montre le trade, pas le Long. Lien vers une idée inconnue : « Idea not found », aucune carte ouverte |
| Une idée terminée ne propose plus son plan, page restée ouverte comprise | Lien vers une idée finie par son stop, puis par sa validité ; une idée qui expire page ouverte, la préparation manuelle en cours conservée |
| Une idée terminée n'est jamais dite comme un résultat | Test : aucune des lignes « Ended » ne porte P&L, R ni classe de couleur de résultat ; chaque raison de fin couverte, `late` absente |
| Une idée dont l'ordre finit sans remplissage revient | Scène existante, registre des ordres illisible compris (jamais « terminé » par défaut) |
| Les filtres sont prévisibles | Adresse filtrée contre choix retenu différent ; adresse nue ; première visite ; sous 1 180 px |
| Le retour rend la liste comme on l'a laissée | Parcours en navigateur, ordinateur et téléphone : filtres, onglet, défilement |
| Gérer ses stratégies : un seul endroit, aucun effet sur un ordre ou une position | Les tests existants de la bibliothèque ; l'ancienne adresse du Playbook redirige |
| Markets sans la colonne : rien d'autre ne bouge | Un profil qui gardait une colonne d'idées se relit, ses autres colonnes à leur place |
| Le juge, le plan, le risque, le chemin d'ordre et le Builder se comportent comme avant | La liste des fichiers de chaque PR ; les suites existantes du chemin d'ordre, de « Use this plan » et du Builder vertes sans modification |

**Checkpoint UX-S2, avant tout merge** (Vincent : « les vrais écrans intégrés feront l'objet du checkpoint prévu avant
merge ») : les vrais écrans des parcours, à 400 et 1 280 px, sur les idées réelles de Testnet et sur les scènes
ci-dessus, dans `openinterests-reviews` ; contrôles de `docs/LIVRAISON.md` (parcours, cohérence, rendu, revue
esthétique écrite), revue de designer et revue indépendante ; un seul push pour la validation. Après la validation de
Vincent : références réépinglées et nommées avec ses mots en un seul commit (six pages d'actif, deux pages Markets, la
page des recommandations, les pages de Portfolio, la liste du Playbook ; surfaces neuves : Ideas, Library, la carte
« Ended », « Idea not found »), merge par l'agent, déploiement Testnet, `docs/PILOTAGE.md`.

## 9 · Le défaut existant des liens d'idée, correction séparée

Issue #1320 : un lien vers une idée qui n'est plus en cours ouvre aujourd'hui, en silence, une autre idée du même
actif (`idea_card.block`, `asset_page.py`). Il part seul, test d'abord, sans attendre ce chantier (`docs/LIVRAISON.md`,
« un défaut du produit en service trouvé en chemin part seul et tout de suite ») : une idée demandée et absente n'en
ouvre aucune autre. Les états visibles du §5.2 (« Ended », « Idea not found ») restent dans le lot C et son
checkpoint.

## 10 · Après la livraison

Ce chantier rend les idées plus faciles à trouver ; il n'en crée pas. À relever sur Testnet, sans rien construire de
plus : idées affichées, idées ouvertes, idées prises par « Use this plan ». Des idées ouvertes et non prises
désignent l'offre ou le plan, pas la découverte.
