# Bêta Mainnet — « J'ouvre une URL, j'accède à mon compte Hyperliquid, je prépare et confirme un trade, je suis mon activité » — mandat exécutable du builder (Opus) — révision 2 du 2026-11-15

*Projet du 2026-11-12, **révision 2 du 2026-11-15, À RATIFIER par Vincent**. Rédigé par Fable à partir du cadrage clos le même jour
(`openinterests-reviews/57-beta-mainnet-cadrage/`, `index.html` révision 5, page
https://claude.ai/artifact/6NtzutpVLA3VCRenFLwt8T), de ses revues et du checkpoint de faisabilité (`checkpoint/` :
script, quinze rapports d'essais signés sur Testnet, vérification locale à deux utilisateurs). Là où ce mandat et le
cadrage diffèrent, le mandat prime. Base : `main` `95098837`. Autorité de livraison : `docs/LIVRAISON.md`. Code, commits
et textes d'interface en anglais.*

*Note du 2026-11-16 — CE MANDAT SERA REMPLACÉ PAR UNE RÉVISION 3. Vincent retient une autre direction que celle des §4,
§5.2, §5.6, §7, §8 et §9 ci-dessous : application partagée, signature côté utilisateur, ordres et protections tenus
par Hyperliquid, gestion manuelle conservée, deux chantiers (étude
`openinterests-reviews/57-beta-mainnet-cadrage/v8/ETUDE-PARCOURS-STANDARD.md`). Il ne ratifie encore ni les risques ni
le budget (8 000 à 13 650 lignes, à refixer après une phase bornée de levée des incertitudes). Rien de ce mandat ne se
construit d'ici la révision 3. Inscrit dès maintenant, à sa demande : la progression des wallets (§2).*

*Raccord du 2026-11-16, demandé par Vincent : au §5.4, l'avancement d'une fermeture et l'état de protection relu sont
séparés — une fermeture demandée n'impose plus « Not protected ».*

*Complément du 2026-11-16, demandé par Vincent avant ratification : l'adresse publique (§8.1 — le domaine ouvre
Strategies › Ideas, ce qui se lit sans connexion, ce qui reste à choisir pour le nom et quand) et l'exploitation continue
(§8.2 — ce qui tourne sur le serveur sans son ordinateur ni une session Claude, les interruptions, leur détection, la
reprise), avec leurs preuves au §10.5 et leurs portes au §11. Aucun site vitrine, aucun lot ajouté.*

*Raccords du 2026-11-15, demandés par Vincent avant ratification : la modification d'un ordre pendant son envoi
(§5.2), les quatre faits d'une position et la persistance de l'arrêt des entrées (§5.4, §7), les conditions exactes de
la bascule (§5.6), avec leurs preuves aux §10.4, §10.5 et à l'annexe B.*

*Révision 2 (2026-11-15), ciblée, demandée par Vincent avant la reprise : le mandat est relu contre `main` `95098837`,
45 PR après sa base (Strategies › Ideas #1329 et l'essai idée → trade #1334, les règles du plan et les protections du
ticket #1311 – #1315, la rapidité #1339 – #1350, la liste avant de présenter #1341). Changent : le parcours d'arrivée
(§0, §3), le périmètre des stratégies (§2, §4.3), l'isolation (§4.1, §4.2), ce qui est livré et ce qui reste des ordres
(§5.5, §5.6), la capacité (§8), le budget (§9), la chaîne de qualité et les preuves Mainnet (§10.6, §10.7). Ne changent
pas : Mainnet dans la première bêta, Testnet pour les vérifications internes, l'analytics reportée, les portes du §11.
Relevés et mesures : `openinterests-reviews/57-beta-mainnet-cadrage/v6/`.*

**Tant qu'il n'est pas ratifié, ce mandat n'autorise rien. Ratifié, il autorise la construction des lots du §9 dans
leurs niveaux. Il n'autorise jamais à lui seul : un ordre Mainnet, un essai signé, un achat, un déploiement d'unités
Mainnet, une révision du contrat de capital, l'ouverture de l'URL au public. Chacun garde sa porte (§11).**

Cinq mots, dits une fois. **Instance** : la copie des services d'un seul utilisateur — son dossier de données, son
dossier d'approbation, son service de décisions, son négociant, sa clé —, sous son propre utilisateur du système.
**Données communes** : ce qui décrit le marché et vaut pour tous (faits de Markets, bougies, idées, stratégies), produit
une fois et lu par les instances. **Autorisation de trading** : la clé d'agent qu'un utilisateur approuve chez
Hyperliquid pour que son instance place et gère ses ordres ; elle ne peut ni retirer ni transférer. **Protections
attachées** : le stop et la prise de profit envoyés dans la même requête que l'entrée. **Compte dédié** : un compte
d'essai Testnet que le négociant de Vincent ne suit pas.

## 0 · Le résultat visé

Une personne ouvre l'adresse publique et arrive directement sur Strategies › Ideas, sans connexion ni page
d'accueil intermédiaire (§8.1) ; elle voit sans compte les idées de trade et Markets ; elle ouvre une
idée sur la page de l'actif, connecte le wallet qu'elle possède déjà, autorise le trading, **retrouve la même idée**,
copie son plan ou prépare le sien, confirme un trade sur Hyperliquid Mainnet, puis suit son activité dans Portfolio. La
bêta sert à **valider la demande et recueillir des retours avant de décider de poursuivre le projet** (Vincent,
2026-11-12). Les rôles des pages sont ceux du mandat Strategies (`STRATEGIES-IDEAS-MANDATE.md`, ratifié le 2026-11-14) :
Markets pour explorer ; Strategies pour découvrir les idées et choisir ses stratégies ; la page de l'actif pour
comprendre, préparer et confirmer ; Portfolio pour suivre. Après une connexion, une autorisation ou un réglage du
risque, l'utilisateur retrouve l'actif **et l'idée** qu'il consultait (§3.1). Le trade manuel reste possible.

## 1 · Les décisions de Vincent (2026-11-12), et où elles sont tenues

| Décision | Où |
|---|---|
| Bêta Mainnet pour valider la demande ; Testnet pour les vérifications internes, sans phase d'invités | §0, §11 |
| Pas de serveur supplémentaire imposé ; pas d'audit externe payant à ce stade ; pas de plafond d'invités ni de procédure d'accès par défaut ; toute restriction justifiée par une contrainte concrète | §8, §10.2, §10.6 |
| Aucune économie par mélange des données ou des autorisations ; aucune recommandation transformée en obligation sans besoin démontré | §4, §10.1 |
| Une instance par utilisateur pour la bêta, sans architecture de grande plateforme | §4 |
| Entrée immédiate sans reliquat ; ordre limite tenu par le serveur ; conséquences explicites dans le parcours | §5 |
| Protections préalables abandonnées ; aucune protection sans serveur revendiquée | §5.3, §5.4 |
| Mode unifié inclus ; l'utilisateur ne change pas le mode de son compte | §6 |
| VPS-PRO-2-S comme option proposée ; capacité à mesurer ; achat non autorisé | §8, §11 |
| Rétablissement d'ETH et SUI sur Testnet reporté ; essais signés sur un compte dédié | §12, annexe A |
| L'acceptation du risque Mainnet est une décision explicite avant l'ouverture, sur les résultats obtenus | §11 |
| Analytics reportée | §2 |
| *(2026-11-13)* « Une stratégie doit obligatoirement appartenir à un user, donc moi par défaut » | §4.3 |
| *(2026-11-14 et 15)* Strategies pour découvrir les idées, Asset pour examiner et confirmer ; Ideas montre les stratégies suivies ; « Copy trade » | §0, §3 |
| *(2026-11-15)* Le champ propriétaire actuel n'est pas une identité multi-utilisateur | §4.3 |
| *(2026-11-16, direction soumise avec ce mandat)* Le domaine principal ouvre Strategies › Ideas, sans connexion obligatoire ni page vitrine ; Markets et les actifs restent consultables ; Portfolio et les actions personnelles demandent la connexion | §3, §8.1 |
| *(2026-11-16)* L'application et la gestion des positions tournent en continu sur le serveur, sans son ordinateur ni une session Claude ; aucune disponibilité absolue promise | §8.2, §10.5 |
| *(2026-11-16)* « Nous choisissons le nom avant la configuration finale ; aucun achat ni ouverture publique sans mon accord » | §8.1, §11 |

## 2 · Ce qui n'est pas dans la bêta

**La progression des wallets (Vincent, 2026-11-16).** Le wallet que la personne possède déjà est le choix de
démarrage, pour simplifier la première bêta ; **l'inscription et la création d'un wallet avec Privy viennent ensuite**,
pour qu'une personne sans wallet rejoigne simplement le produit. Cela ne lance pas l'intégration de Privy et ne
complique pas la première version. Ce que la première version garde pour ne pas refaire le parcours de trading :
- le compte reste identifié par son adresse, d'où qu'elle vienne ;
- le « wallet principal » n'est appelé qu'à deux endroits — prouver l'adresse à la connexion, approuver l'agent à
  « Enable trading » — derrière une seule interface, que le wallet du navigateur remplit aujourd'hui et qu'un wallet
  créé par Privy remplira demain ;
- tout le trading passe par la clé d'agent, la même dans les deux cas : préparation, signature, relais, gestion et
  protections ne changent pas.
Non vérifié à ce stade : que le wallet créé par Privy expose bien ces deux signatures à nos pages sans son interface
React ; le parcours de dépôt d'une personne sans fonds, hors de cette progression.

Reporté jusqu'à une demande démontrée : la séparation des utilisateurs dans le code (4 350 – 9 700 lignes, relevé du
cadrage) ; un wallet créé dans l'app (avec Privy, ci-dessus), le dépôt par carte, le dépôt et le retrait dans l'app (liens vers Hyperliquid) ;
WalletConnect ; relier un téléphone depuis l'ordinateur ; Telegram par utilisateur (les idées se lisent dans
Strategies ; aucune notification d'idée aux utilisateurs de la bêta) ; **la création de stratégies par chaque
utilisateur** (recommandation du §4.3 : catalogue commun et suivi personnel ; son coût y est chiffré) ; portfolio margin
et sous-comptes (refusés avec leur raison) ; clés chiffrées au repos ; audit externe ; analytics ; frais de l'app ;
**un site vitrine, une page d'accueil de présentation et le référencement** (§8.1) ; un engagement de disponibilité,
une astreinte, une seconde machine de secours et une page d'état publique (§8.2).

## 3 · Les parcours

Maquettes du cadrage, ordinateur d'abord (Vincent : « ce sera le device de préférence »), puis téléphone :

1. **J'arrive par Strategies, sans compte** — l'adresse publique nue ouvre Strategies › Ideas (§8.1). Markets,
   Strategies › Ideas (deux colonnes Long et Short à l'ordinateur,
   deux onglets au téléphone), Library et la page de l'actif se lisent sans connexion. Portfolio, Settings et le
   réglage du risque montrent, sans session, la seule étape de connexion — jamais un portefeuille vide. Sans compte, Ideas montre les
   idées de tout le catalogue. Une ligne d'idée ouvre la page de l'actif sur cette idée (`?idea=<id>&from=ideas`). La
   puce du compte dit « Connect » ; « Copy trade » et le bouton du bloc portent la seule étape qui manque : « Connect to
   trade », « Enable trading », « Deposit on Hyperliquid ↗ », puis l'envoi.
2. **Je règle mon risque et je prends le plan** — Set my risk et le bloc existants ; retour sur l'actif et sur l'idée
   (§3.1).
3. **Je n'ai pas de fonds, ou pas de wallet** — liens vers Hyperliquid ; cette bêta ne sert pas vraiment la personne
   sans wallet.
4. **Je coupe l'accès, je retire** — dans Settings : l'autorisation et sa fin, « Disable trading », « Revoke on
   Hyperliquid ↗ », les sessions, « Withdraw on Hyperliquid ↗ ».
5. **Mon ordre limite** — « Pending » chez nous ; au contact du prix il part avec ses protections ; rempli en partie,
   le reste est abandonné ; non rempli, il reste « Pending ». Un ordre né d'une idée finit avec elle (§5.6).
6. **Je choisis mes stratégies** — Library liste le catalogue commun ; « Follow » et « Unfollow » sont personnels et
   demandent la connexion ; Ideas montre alors les idées des stratégies suivies. Ni « Mine », ni « New », ni l'éditeur
   pour un utilisateur de la bêta (§4.3).
7. **Je change de wallet dans le même navigateur** — la page revient à l'état sans compte, puis demande la signature
   du nouveau compte ; rien de l'ancien compte ne reste à l'écran ni dans le navigateur (§4.2).

### 3.1 Le retour sur la même idée

L'adresse de la page de l'actif porte l'idée et l'origine (`?idea=<id>&from=ideas` et les filtres d'Ideas). **Chaque
détour la rapporte intacte** : la connexion, « Enable trading », « Set my risk » et Settings reviennent à cette adresse
entière, jamais à l'actif seul. Aujourd'hui « Set my risk » revient à `/asset/<actif>/` sans l'idée
(`asset_page.py:554`), et la page ouvre alors la première idée de l'actif : c'est à corriger dans ce chantier, test
d'abord. Si l'idée s'est terminée pendant le détour, la page le dit par les états déjà livrés — la carte « Ended », ou
« Idea not found » — et n'ouvre jamais une autre idée (#1323). Le plan copié avant la connexion n'est pas gardé : une
préparation n'existe que dans l'instance d'un compte ; au retour, « Copy trade » est à un appui.

Règles d'interface tenues : aucun texte explicatif posé dans l'écran, l'information secondaire derrière un ⓘ ; le mot
« Mainnet » n'apparaît dans aucun parcours, seul « Testnet » se nomme ; une chose à un seul endroit.

**Deux checkpoints d'écrans** (règle « l'UX est validée avant la construction ») :
- **UX-B1, avant tout écran construit** : les maquettes complètes à 1 280 et 400 px, avec les états que le cadrage n'a
  pas dessinés — signature refusée, mauvais réseau du wallet, compte en mode non pris en charge, capacité atteinte,
  autorisation expirée, ordre limite non envoyé parce que nous étions hors ligne, position « Not protected » (§5.4) ;
  et ceux de cette révision : Ideas et Library sans compte, « Follow » sans compte, le retour sur l'idée après chaque
  détour, l'idée terminée pendant le détour, le changement de wallet (autre onglet et retour arrière compris),
  « Disable trading » avec une position ouverte. Les écrans de l'ordre au carnet et de sa
  modification (validés le 2026-11-08 et le 2026-11-14) y sont repris pour l'ordre tenu par le serveur (§5.6).
  Revue de product designer et revue indépendante jointes ; la page porte l'encadré « Ce que j'ai vérifié »
  (`docs/LIVRAISON.md`).
- **UX-B2** : les vrais écrans sur Testnet, avec les preuves du §10.

## 4 · Une instance par utilisateur

**Principe.** L'app reste celle d'un seul utilisateur ; chaque compte reçoit sa propre instance. Rien n'est séparé par
des contrôles dans le code : la séparation tient par les processus, les dossiers et les droits du système.

**Constaté au cadrage** (deux utilisateurs fictifs, chacun dans son processus et ses dossiers, vrai rendu et dix-neuf
appels au vrai service de décisions, sans réseau ni clé) : aucune écriture hors de ses dossiers, aucune lecture des
données de l'autre, aucune valeur de l'un chez l'autre, y compris en simultané.

**À construire :**
- **Routage.** Une session ne peut atteindre que l'instance de son adresse. Un visiteur sans session lit les pages
  communes d'une instance en lecture seule, qui n'a ni compte ni clé.
- **Sessions.** Connexion par signature du wallet (message daté, à usage unique, lié au domaine) ; session de 7 jours
  liée à l'adresse ; « Sign out everywhere » ; aucune liaison d'appareil. Le mécanisme de couplage Telegram (`/web`) et
  ses sessions inutilisées (`web_decide.Sessions`) ne servent pas d'identité.
- **Instance.** Créée pour une adresse, sous un utilisateur du système qui lui est propre ; ses services ont un nom et
  un port par instance (aujourd'hui quatre ports fixes et des noms inscrits dans le code : `campaign.py`,
  `momentum_unit_alert.py`, `momentum_trader_watch.py`) ; cinq chemins sans réglage reçoivent le leur. Le choix du
  moment de création (à la connexion ou à « Enable trading ») revient au builder, sous la contrainte de capacité (§8).
- **Données communes.** Un seul producteur (passe des faits, bougies, idées, stratégies) ; les instances lisent. Trois
  fichiers communs sont aujourd'hui écrits par les processus d'un utilisateur et doivent cesser de l'être ou devenir
  personnels : `positioning.json` (`spot/live.py`), `web-funding-rates.json` (`order_funding.py`), et le compteur de
  lectures `reads/` (`candles.py`), qui doit devenir **un seul budget pour toute la machine** : Hyperliquid plafonne par
  adresse IP et chaque instance croit aujourd'hui disposer de 900 lectures par minute pour elle seule.
- **Éditeur de stratégies et ancien admin.** Jamais derrière la porte publique ; ils restent sur 127.0.0.1.

### 4.1 Ce que `main` a ajouté depuis la base, et qui doit être isolé

Relevé du 2026-11-15 (`v6/RELEVE-CODE.md`). Rien de ce qui suit n'était dans la révision 1.

| Objet | Aujourd'hui | Dans la bêta |
|---|---|---|
| Pages dites communes — Markets, Ideas, Library | Le rendu de la minute y écrit des valeurs du compte : positions tenues, idées déjà prises (`ideas.taken`), stratégies suivies, colonnes et listes de Markets, puce du compte | Chaque instance rend les siennes, dans son dossier ; l'instance du visiteur sans compte rend les mêmes pages sans aucune valeur de compte |
| Routes du service de décisions ajoutées ou étendues : `/api/asset/pane`, `/api/asset/view` (idée, liste), `/api/markets/facts`, `/api/warm`, `/api/page/asset?timing=1` | Sans identité ; un en-tête fixe protège les écritures | Dans la liste des routes essayées avec la session de l'autre (§10.1) ; les routes de diagnostic (`timing`, `profile`) fermées à la porte publique |
| Suivi d'une stratégie : `strategies/following.json` | Écrit par l'éditeur (`/api/strategies/<id>/follow`), un seul fichier | Personnel : écrit par l'instance du compte ; l'éditeur reste hors de la porte publique |
| Préparations et origine d'un trade : `recommendations/manual/`, `drafts/` | Sous la racine unique ; l'origine nomme l'idée et la stratégie, sans compte | Dans l'instance ; inchangé |
| Profil : `profile.json` (risque, colonnes, listes, vues, notifications) | Racine unique | Dans l'instance |
| Historique du compte : `web-portfolio.json`, `web-ledger.json`, `web-account-fills.json`, `web-spot.json`, `markets-states.json` | Racine unique | Dans l'instance |
| `trade-ideas/notified.json`, la notification Telegram des idées | Un bot, un destinataire, filtrée par le suivi du compte | Instance de Vincent seulement |
| `trade-ideas/testnet-listing.json` | Fichier commun écrit par le rendu et le notificateur d'un compte | Écrit par le seul producteur commun ; sans objet sur le réseau de la bêta |
| La passe des faits de Markets | Choisit ses sources d'après les colonnes du compte (`markets_facts.py:49`) | Un jeu de sources fixe, celui de toutes les colonnes proposées |
| Caches en mémoire du service de décisions | Par processus ; les lectures de compte sont déjà gardées sous l'adresse lue | Rien à séparer tant qu'aucun processus n'est partagé : c'est une raison de plus de ne rien partager |
| En-têtes de cache | `no-store` sur le service de décisions ; `no-cache` et réponses 304 sur les pages de la minute | La porte publique ne garde aucune réponse en cache ; `Vary` sur la session |

Restent vrais : les trois fichiers communs écrits par les processus d'un compte (`positioning.json`,
`web-funding-rates.json`, `reads/`), les quatre ports fixes, auxquels s'ajoute l'adresse de l'admin inscrite dans
`pages.py`.

### 4.2 Le navigateur, et le changement de wallet

Onze clés sont écrites dans le navigateur, aucune au nom d'un compte. Aucune ne porte de position, d'ordre, de risque
ni de préparation ; trois portent des choix d'un compte : `oi.ideas` (stratégies filtrées), `oi.ideas.at` (dernière
adresse d'Ideas, avec ses filtres), `oi.visit` (dernier actif visité, qui décide si une préparation est abandonnée).

Règles, d'après EIP-4361 (« sessions MUST be bound to the address ») et le défaut des bibliothèques de connexion
(ConnectKit : déconnexion au changement de compte) :
- Le changement de compte dans le wallet (`accountsChanged`), la déconnexion du wallet et le changement de réseau
  **ferment la session** : le serveur l'invalide, la page revient à l'état sans compte et demande une nouvelle
  signature. Une requête partie avant le changement et revenue après n'affiche rien.
- **Les pages déjà affichées comptent** : un autre onglet resté ouvert sur l'ancien compte, et une page que le
  navigateur restaure au retour arrière (`ui.py:605` les garde déjà), masquent leurs valeurs de compte et ne proposent
  aucun geste tant que la session n'a pas été revérifiée ; la fermeture d'une session vaut pour tous les onglets.
- Le serveur ne croit jamais une adresse envoyée par la page : il ne connaît que celle de la session.
- Les clés du navigateur qui portent un choix de compte sont rangées sous l'adresse, ou effacées à la fermeture de la
  session ; les autres (unité du graphique, onglet) restent à l'appareil.
- L'adresse de retour (§3.1) ne porte que l'actif, l'idée et les filtres : jamais un compte.
- Preuve (§10.1) : dans le même navigateur, compte A avec une préparation, une position et un suivi, puis compte B —
  aucune valeur de A à l'écran, dans le stockage du navigateur ni dans les réponses ; le retour arrière du navigateur
  et un onglet de A resté ouvert ne montrent rien de A et n'acceptent aucun geste ; puis retour à A, qui retrouve les
  siennes.

### 4.3 Les stratégies : catalogue commun, suivi personnel

**Constat.** Le propriétaire d'une stratégie est aujourd'hui le mot fixe `"user"` (`store.py:303`), le même pour les
stratégies de départ et pour celles que Vincent crée ; « Mine », la modification, l'archivage et la suppression s'y
comparent. Ce n'est pas une identité. L'éditeur n'a aucun contrôle d'accès. La passe horaire juge toutes les stratégies
observées du seul dossier `strategies/` et écrit un seul livre d'idées.

**Recommandation pour la bêta : catalogue commun et suivi personnel.**
- Le **catalogue** est celui de l'exploitant : ses stratégies, leurs idées, produits une fois par le producteur commun,
  lus par toutes les instances. Un utilisateur ne crée, ne modifie, n'archive rien.
- Le **suivi** est personnel : « Follow » et « Unfollow » dans Library, écrits dans l'instance du compte ; Ideas et la
  liste de gauche d'Asset montrent les stratégies suivies. Avant le premier choix, un compte suit tout le catalogue
  (défaut actuel).
- Library garde « Followed » et retire, pour un utilisateur de la bêta, « Mine », « Archived », « New » et les entrées
  de l'éditeur. L'origine d'un trade reste nommée (idée, stratégie, version).
- Le champ `owner` n'est lu par aucun contrôle d'accès de la bêta. Sa transformation en identité fait partie de la
  création personnelle, pas de ce mandat.

Pourquoi : c'est le premier jour de tous les produits relevés (TradingView, 3Commas, Cryptohopper, Coinrule, les vaults
de Hyperliquid) — consommer un catalogue, ne personnaliser que ce que l'on suit ; la création y est privée, comptée par
des quotas, et sa publication est un acte séparé. La bêta mesure si les idées mènent à des trades ; la création n'est
pas nécessaire à cette mesure.

**La création personnelle, si Vincent la veut dans la bêta : 900 – 1 500 lignes et 5 à 8 jours de plus**, estimation
par postes, non relevée fichier par fichier : une identité de propriétaire (l'adresse) dans le dossier des stratégies et
ses contrôles ; des idées visibles de leur seul propriétaire ; l'éditeur derrière la session, chacune de sa
vingtaine de routes essayée avec la session de l'autre ; un quota de stratégies par compte et un budget de calcul de la passe horaire
(aucune lecture de plus par stratégie, du calcul pour chaque stratégie sur chaque marché — coût non mesuré) ; les écrans.
Elle ouvre aussi au public la surface la moins éprouvée du produit.

## 5 · Les ordres

### 5.1 L'entrée est immédiate, sans reliquat

Tout ordre d'entrée part en ordre immédiat (`Ioc`) : ce qui ne se remplit pas est détruit par l'exchange. Aucun ordre
d'entrée ne repose au carnet de Hyperliquid.

### 5.2 L'ordre limite est tenu par le serveur

Un ordre limite attend dans l'instance (« Pending »). Quand le prix touche sa borne, l'instance l'envoie en ordre
immédiat à cette borne : jamais au-delà. Rempli en partie, **le reste est abandonné**. Non rempli, il reste « Pending »
et repart au contact suivant, jusqu'à son remplissage, son annulation ou la fin déjà prévue de l'ordre. Entry, Stop et
Target d'un ordre en attente se modifient sur place.

**Modifier et envoyer ne se croisent pas.** Tenir l'ordre chez nous ne supprime pas la course entre sa modification et
son départ ; elle se règle dans l'instance, par trois états que l'écran distingue :
- **en attente** (« Pending ») : modifiable et annulable. Une modification est enregistrée en une fois, sous le même
  verrou que la décision d'envoi ; « Order updated » ne s'affiche qu'après cet enregistrement ;
- **en cours d'envoi**, de la décision d'envoyer jusqu'à la relecture de l'issue : ni modification ni nouvel envoi.
  Une modification arrivée après la décision est refusée — « Order not updated » et sa raison —, jamais mise de côté
  pour plus tard. L'écran montre les paramètres de la requête partie, pas ceux qu'on vient de saisir. Une annulation
  demandée pendant l'envoi est notée « demandée » : elle vaut si l'ordre revient non rempli, et ne défait pas un
  remplissage ;
- **issue incertaine** : l'ordre reste dans cet état, non modifiable, jamais renvoyé, jusqu'à la relecture chez
  l'exchange (§5.5) ; il redevient « Pending » avec ses anciens paramètres, ou une position.

L'état en cours d'envoi et l'issue incertaine sont dessinés à UX-B1. Preuve (§10.4) : une modification placée avant,
pendant et après la décision d'envoi, réponses retardées et inversées comprises (`tests/inplace_harness.py`) ; à aucun
moment l'écran ni le journal ne donnent pour appliqués des paramètres que l'ordre parti ne porte pas.

Les quatre conséquences sont dites à l'utilisateur derrière le ⓘ de « Limit », avant l'envoi : l'ordre attend chez
nous ; il ne part pas quand nous sommes hors ligne ; un remplissage partiel abandonne le reste ; les frais sont ceux
d'un preneur (0,045 % contre 0,015 %). Les écrans de l'ordre au carnet validés le 2026-11-08 (mandat du trade manuel,
§0decies) sont à reprendre à UX-B1 : « Open orders » montre un ordre en attente chez nous.

### 5.3 Les protections sont attachées à l'entrée

Chaque entrée part avec son stop et sa prise de profit dans la même requête (`grouping: normalTpsl`), de la taille de
l'ordre. La Target est d'abord une prise de profit au marché tenue par l'exchange ; l'instance la remplace par l'ordre
limite d'aujourd'hui quand elle est là. **Les protections posées avant l'entrée sont abandonnées** : un stop déclenché
sans position est rejeté par l'exchange et n'existe plus au remplissage.

Établi sur Testnet (`checkpoint/reports/`) : entrée immédiate et ses deux protections acceptées ensemble, partiel
compris (trois essais) ; une protection au prix invalide fait refuser toute la requête (deux essais) ; une protection
attachée dont la condition est déjà vraie agit aussitôt (un essai) ; une protection plus grande que la position ne
vend que la position ; à position zéro l'exchange annule les protections restantes. **Non établi : qu'une entrée ne
s'exécute jamais sans ses protections** — ni documentation ni réponse officielle. L'exchange accepte un stop trop
petit (0,1 pour une entrée de 14,8) : **la taille des protections est une garantie de notre code**, prouvée par test et
par mutation.

### 5.4 Le risque, tel qu'il s'écrit

Aucune protection sans serveur n'est revendiquée. **Si les protections attachées ne sont pas effectives — refusées,
absentes ou de mauvaise taille —, la sécurité de la position dépend de la détection par l'instance et de la réussite
de sa correction.**

- L'instance peut être active et en être incapable : API indisponible ou illisible, autorisation retirée ou expirée,
  fermeture refusée, fermeture partielle.
- L'exposition dure du remplissage jusqu'à la **relecture** d'une position protégée ou à zéro chez l'exchange. Le
  délai de détection en fait partie ; l'envoi d'une fermeture ne la termine pas.
- **Quatre faits, jamais confondus**, lus et affichés séparément pour chaque position : l'**autorisation
  indisponible** (expirée, retirée, clé absente) — nous ne pouvons plus agir, ce qui ne dit rien du stop ; la
  **protection confirmée** — le stop relu chez l'exchange, de la taille de la position ; la **protection absente** ou
  partielle — relue, et manquante : c'est le seul cas dit « Not protected » ; l'**état inconnu** — la lecture a échoué :
  ni protégée ni non protégée, dit comme tel. Lire les ordres d'un compte ne demande pas l'autorisation : une position
  dont l'autorisation est retirée garde son état de protection relu, et son stop chez l'exchange reste dit confirmé
  tant qu'il l'est. Protection absente, état inconnu et autorisation indisponible avec une position ouverte alertent
  l'utilisateur et l'exploitant et arrêtent les nouvelles entrées du compte ; seule la protection absente déclenche la
  correction, que l'autorisation indisponible rend impossible — c'est alors dit.
- **L'avancement d'une fermeture et l'état de la protection sont deux lectures séparées.** L'avancement a deux
  états, jamais confondus : « fermeture demandée » et « position effectivement fermée » ; l'envoi d'une fermeture ne
  vaut jamais fermeture, et un état illisible n'est jamais tenu pour fermé (`UNKNOWN` n'est jamais `FLAT`). Pendant
  qu'une fermeture est demandée, **la protection affichée reste celle qui est relue chez l'exchange, l'un des quatre
  faits ci-dessus** : confirmée si le stop y est et couvre la position restante ; « Not protected » seulement si elle
  est relue absente ou partielle ; inconnue si la lecture échoue. Une fermeture demandée ne rend donc pas, à elle
  seule, une position « Not protected », et ne la fait jamais dire protégée non plus. Tant que la position n'est pas
  relue fermée : le compte n'ouvre rien de nouveau et la fermeture est retentée ; l'alerte à l'utilisateur et à
  l'exploitant suit l'état de protection relu (absente, inconnue), ou une fermeture refusée ou restée partielle.

Règles nouvelles soumises à la ratification de ce mandat : l'entrée immédiate (§5.1) ; l'ordre limite tenu par le
serveur et son reste abandonné (§5.2) ; la correction d'une position sans protection effective — poser la protection
manquante, sinon fermer en réduction seule (§5.4) ; « Disable trading » qui garde la clé tant qu'une position est
ouverte, pour la seule gestion des positions (§7) ; le refus d'une modification arrivée après la décision d'envoi (§5.2).

### 5.5 Ce que `main` tient déjà, et ce qui reste à construire

Depuis la base, cinq livraisons ont durci le chemin d'ordre (#1311 – #1315). Elles ne sont pas à reconstruire.

| Sujet | Livré sur `main` | Reste à construire pour ce mandat |
|---|---|---|
| Entrée au marché | Ordre immédiat (`Ioc`), **sans protection attachée** ; le négociant pose le stop après le remplissage, puis la Target en ordre limite | Stop et prise de profit dans la même requête (§5.3) : la mécanique `normalTpsl` existe pour la limite et son seul stop ; il manque le second enfant et le chemin immédiat |
| Entrée limite | Ordre **au carnet** de Hyperliquid (`Gtc`) avec son stop attaché, qui ne s'éveille qu'au remplissage complet ; le négociant couvre les remplissages partiels | L'ordre tenu par le serveur (§5.2, §5.6) |
| Position non couverte | Trois états lus à chaque cycle — couverte, « partly protected », « NOT protected » —, alerte, nouvelle tentative, fermeture immédiate si le niveau du stop est franchi (#1312) | L'état nommé à l'écran (« Not protected ») ; **le blocage de toute nouvelle entrée du compte** (aujourd'hui seul le même marché est bloqué) |
| Issue incertaine | Position et stops relus, un stop en réduction seule posé une fois par épisode, alerte ; **rien de nouveau sur ce marché** (#1314) | Le blocage de toute nouvelle entrée du compte, le même que pour « Not protected » |
| Fermeture | « demandée », « envoyée », « lue fermée » sont trois événements distincts ; cinq tentatives puis alerte ; un Short se lit à plat (#1311) | L'affichage des deux états à l'utilisateur (§5.4) |
| Sortie | Reliquat annulé d'abord, stops en dernier ; une position rouverte est protégée puis sortie de nouveau (#1312) | Rien |
| Taille | La volatilité du jour est figée avec la cotation : une nouvelle bougie ne redimensionne ni n'annule (#1313) | Rien |
| Ordre né d'une idée | Refusé à Confirm et à l'envoi si l'idée est finie, ou si le prix a touché son stop ou sa Target d'origine ; l'ordre finit avec l'idée ; RR minimal ; carnet au-delà du stop refusé (#1315) | Les mêmes règles sur l'ordre tenu par le serveur (§5.6) |
| Mode de compte, marge libre | Mode standard seul ; marge libre lue dans `withdrawable` en cinq endroits | §6, inchangé |
| Porte de retrait | Deux adresses d'agent fixes | §7, inchangé |

### 5.6 De la limite au carnet à l'ordre tenu par le serveur

Le comportement livré et validé repose au carnet de l'exchange ; ce mandat le remplace. Ce qui est conservé, ce qui
change, et comment on bascule.

**Conservé, sans changement de règle.** Toutes les fins de l'ordre que tient `trader._resting_end_reason` : annulation
par l'utilisateur, fin de validité, idée terminée, Target ou stop d'origine touchés avant le remplissage, autorisation
fermée ou retirée, version du plan ou configuration sortie du service, profil qui ne donne plus la taille scellée. Une
fin décidée est définitive : l'ordre ne repart pas si sa cause disparaît. Chaque fin a son test sur l'ordre tenu par le
serveur. Une position par marché. La volatilité figée avec la
cotation. Le refus d'un carnet au-delà du stop, jugé à l'envoi. La couverture d'un remplissage partiel par le négociant,
qui devient la correction du §5.4.

**Change pour l'utilisateur.**
- L'ordre n'apparaît plus dans les ordres ouverts de Hyperliquid : il est « Pending » chez nous.
- Rempli en partie, le reste est abandonné ; aujourd'hui il reste au carnet jusqu'à sa fin (le premier trade de
  Vincent, BTC le 2026-11-03, s'est rempli en huit parts).
- Les frais sont ceux d'un preneur ; l'ordre ne part pas quand nous sommes hors ligne.
- Modifier Entry, Stop ou Target ne passe plus par l'exchange : le changement ne peut plus échouer à moitié (« une
  jambe seule acceptée » disparaît). La course avec l'envoi demeure et se règle chez nous : une modification arrivée
  après la décision d'envoi est refusée et dite (§5.2).

**Change dans le code.** Le déclenchement au contact du prix est neuf (les attentes existantes, parcours B et C,
partent à une clôture de bougie). Le suivi de l'ordre au carnet — ses fins, ses remplissages, sa modification native,
l'abandon du stop attaché — et ses tests (une quinzaine de modules, les références « resting » des quatre parcours)
sont retirés ou réécrits ; les références validées se réépinglent à UX-B2, avec les mots de Vincent.

**Bascule.** Un seul comportement pour tous les comptes, celui de Vincent sur Testnet compris : pas deux chemins de
limite à maintenir et à prouver. Le commit qui bascule se déploie **sans ordre d'entrée au carnet**, et cela seulement :
- **À terminer avant** : les ordres limites d'entrée qui reposent au carnet, avec le stop attaché qui dort sous eux, et
  le reliquat d'une entrée remplie en partie. Ils finissent par leurs propres règles, ou Vincent les annule. Le
  contrôle du déploiement refuse tant qu'il en reste un ; il n'annule rien lui-même.
- **Jamais touchés** : les stops et les Targets des positions ouvertes — des ordres en réduction seule. Aucune
  protection n'est annulée pour permettre un déploiement ; le contrôle les reconnaît à leur rôle et les laisse.
- **Les positions déjà ouvertes** continuent sous le nouveau code avec leurs protections telles qu'elles sont chez
  l'exchange : la gestion d'une position (couverture, Target, sortie, fermeture) n'est pas changée par la bascule.
  Preuve : une scène où une position ouverte par l'ancien chemin — stop et Target au carnet, entrée remplie en partie
  puis terminée — est reprise après la bascule, sans rien d'annulé, de doublé ni de laissé sans stop ; puis le même
  constat sur le compte Testnet de Vincent, relu avant et après.
- Aucune migration d'ordre d'entrée.

## 6 · Le mode unifié

Le code n'admet que le mode standard et « sans choix » (`probe_pilot.ACCOUNT_MODES`) ; le négociant et le service de
décisions ne lisent pas le mode. L'utilisateur ne change pas le mode de son compte. Lu sur quatre comptes unifiés
réels (lecture publique) : l'état « perps » ne porte que la marge engagée et un « retirable » nul ou presque ; le solde
est en USDC dans l'état « spot » (`balances`, `tokenToAvailableAfterMaintenance`) ; `activeAssetData.availableToTrade`
donne le disponible par marché ; les positions isolées existent avec leur levier, leur marge et leur prix de
liquidation.

| Sujet | À adapter | À vérifier (§10.3) |
|---|---|---|
| Solde | La valeur du compte (`market.py`, Portfolio, puce) lit le bon état selon le mode | Égale à celle de Hyperliquid, compte avec position |
| Marge libre | `trader.py` avant l'envoi, `l4/service.py` à la cotation (« Insufficient margin »), `trades.py` (« usable ») | Un ordre au plus juste passe ; un ordre trop grand est refusé avec sa raison |
| Liquidation | Rien de prévu : la règle « liquidation au-delà du stop » porte sur la marge isolée | Notre prix calculé égale celui de l'exchange sur une position isolée d'un compte unifié |
| Ordres | Marge isolée, protections attachées, modification : inchangés en principe | Le parcours complet sur un compte dédié unifié ; la limite de 50 000 actions par jour de ce mode |
| Porte de retrait | Aucune lecture de solde : inchangée | Le refus du retrait par l'agent sur un compte unifié |

Portfolio margin est refusé avec sa raison. L'échantillon du cadrage (22 comptes unifiés sur 77 vus dans des
transactions récentes) est une indication, pas une mesure des futurs utilisateurs.

## 7 · L'autorisation de trading

- « Enable trading » : le wallet de l'utilisateur signe l'approbation d'un agent nommé, valable 30 jours ; la fin est
  appliquée par Hyperliquid. La clé est créée dans l'instance, gardée sur disque, lisible par le seul utilisateur du
  système de cette instance, jamais journalisée ; le négociant reprend seul après un redémarrage.
  Chaque autorisation crée une adresse d'agent neuve, jamais réutilisée (documentation de Hyperliquid : approuver un
  agent du même nom retire l'ancien, et les signatures d'une adresse retirée peuvent être rejouées).
- Le refus du retrait par l'agent est prouvé pour chaque compte, à l'activation et à chaque démarrage : la porte de
  retrait existante devient générique (`withdrawal_policy.py` nomme aujourd'hui deux adresses fixes).
- « Disable trading » annule les ordres en attente et n'ouvre plus rien, tout de suite. **L'arrêt des nouvelles
  entrées est écrit dans l'état durable de l'instance avant la réponse à l'utilisateur, relu au démarrage avant tout
  le reste, et ne se lève que par un nouvel « Enable trading »** : un redémarrage ne le défait pas. **La clé n'est
  détruite et le retrait de l'autorisation demandé que lorsqu'aucune position n'est ouverte** : avec une position,
  l'écran le dit et propose de la fermer. **La clé conservée ne sert qu'à gérer les positions existantes** — annuler,
  poser ou déplacer une protection, réduire, fermer : le port d'ordre lui-même refuse tout ordre qui ouvre ou augmente,
  pas seulement l'écran. Règle nouvelle, soumise à ratification.
- « Revoke on Hyperliquid ↗ » est la coupure qui ne dépend pas de nous ; **elle reste à l'écran dans tous les états,
  position ouverte comprise** ; le ⓘ de « Enable trading » la nomme avant la signature, avec la fin de l'autorisation
  et l'absence de retrait. Faite avec une position ouverte, elle donne « autorisation indisponible », qui n'est pas
  « Not protected » : l'état de la protection continue d'être relu et dit pour ce qu'il est (§5.4) ; l'instance détruit
  la clé quand elle lit l'autorisation retirée.
- Session volée : elle peut trader jusqu'à la marge libre du compte, jamais retirer ; le profil ne la borne pas. C'est
  dit dans le risque à accepter (§11).

## 8 · Le VPS

Le VPS actuel (Scaleway Dedibox VPS-START-2-XS, 1 vCPU, 961 Mo) ne porte pas une instance de plus. Mesuré le
2026-11-15 à 19:22 – 19:32 UTC sur `95098837`, six minutes après une relance (lecture seule, une fenêtre de 100 s et
cinq rendus) : 305 Mo disponibles ; négociant 198 Mo et **12 % du vCPU au repos** ; service de décisions 68 Mo et 1 % ;
suivi 23 Mo ; rendu de la minute **9,1 – 9,9 s de calcul**, soit 16 % du vCPU, en priorité basse depuis #1339 ; passe
horaire des faits 32 s de calcul et 300 Mo au plus.

**Ce que cela donne par compte**, si rien n'est optimisé : environ 290 Mo résidents et **près de 30 % d'un vCPU**
(négociant, service de décisions, rendu de ses pages). Sur l'option proposée (2 vCPU, 4 Go), la mémoire porterait une
dizaine d'instances ; **le calcul en porte trois à quatre avec de la marge**, cinq à six à saturation. C'est une
estimation par addition, pas la mesure du §10.2. Deux leviers connus, non chiffrés ici et hors budget tant que la mesure
ne les réclame pas : le calcul du négociant au repos, et la part du rendu qui ne dépend pas du compte (bougies, faits,
exécution paper), aujourd'hui refaite par chaque instance.

**Une dépendance nouvelle : deux copies du code, une seule adresse IP.** La copie figée de la bêta a besoin de son
propre producteur de données communes (le format peut différer de celui de `main`) ; la passe horaire attend déjà le
plafond de lectures de Hyperliquid, compté par adresse IP. Deux producteurs sur une même machine se partagent ce
plafond. À mesurer avec la capacité ; si la mesure le confirme, garder le VPS actuel pour Testnet et donner la machine
neuve à la bêta coûte 10,49 € HT par mois au lieu de 5,50 € de plus.
**Option proposée : VPS-PRO-2-S** (2 vCPU, 4 Go, 75 Go, 10,49 € HT par mois, +5,50 €), par migration selon
`docs/machine/VPS-UPGRADE-2026-11.md` sauf changement sur place dans la console de Vincent. **Aucun achat sans sa
décision**, prise avec la capacité mesurée (§10.2).

La copie du code qui sert la bêta est **figée sur le commit ouvert** et distincte de celle qui reçoit chaque commit de
`main` sous l'autorisation permanente Testnet. La porte publique (Caddy, déjà en service en TLS) ne sert qu'une liste
fermée de routes ; les processus exposés ne tournent pas en root ; la clé SSH root quitte les secrets de GitHub pour
une clé restreinte à la sauvegarde. Tout changement de `deploy/` est ratifié par Vincent.

### 8.1 L'adresse publique

**Ce que l'adresse ouvre.** Le domaine principal, sans chemin, ouvre Strategies › Ideas : pas de page vitrine, pas de
page d'accueil, pas de connexion demandée pour lire. C'est une redirection vers `/strategies/`, la page déjà livrée ;
aucune page nouvelle.

| Sans connexion | Avec connexion |
|---|---|
| Strategies › Ideas et Library (catalogue entier), Markets, la page de chaque actif avec son graphique, ses faits et le plan d'une idée | Portfolio et son Journal, Settings, le réglage du risque, « Follow » et « Unfollow », « Copy trade », la préparation et l'envoi d'un ordre |

Sans session, une page personnelle montre l'étape de connexion et rien d'autre ; une action personnelle porte « Connect
to trade » (parcours 1). Le visiteur est servi par l'instance sans compte ni clé du §4. Les pages restent hors des
moteurs de recherche pendant la bêta (l'en-tête `noindex` de la porte actuelle est gardé) : choix du builder, réversible
en une ligne, que Vincent peut lever à l'ouverture.

**Aujourd'hui** (relevé du 2026-11-16, lecture seule) : la porte publique (Caddy, TLS) ne sert qu'un dossier statique
sous mot de passe, à un nom dérivé de l'adresse IP ; les pages de l'app ne répondent que sur 127.0.0.1 et se lisent par
tunnel SSH. Rien de l'app n'est donc public.

**Ce qui dépend du nom, et pourquoi il se fixe une fois.**
- **La connexion.** Le message que le wallet signe porte le domaine, et le wallet doit refuser un message dont le
  domaine n'est pas celui de la page (EIP-4361). La session est un cookie de ce seul hôte. Un seul hôte canonique :
  le domaine nu ; `www` y redirige et ne sert rien.
- **HTTPS.** Caddy obtient et renouvelle seul le certificat dès que l'enregistrement DNS pointe sur la machine et que
  les ports 80 et 443 répondent. **Tout certificat émis est publié dans des journaux publics** (Let's Encrypt) : le nom
  devient trouvable à la minute où il est pointé, avant toute annonce. Pointer le nom n'est donc pas ouvrir : la porte
  reste fermée (mot de passe, comme aujourd'hui) jusqu'au GO d'ouverture.
- **Les liens.** Les liens des pages sont relatifs et suivent le nom. Portent le nom en dur : ce que les utilisateurs
  enregistrent et partagent (une idée, un actif), les liens des messages Telegram de Vincent, et la permission de site
  que chaque wallet mémorise.
- **Changer de nom après l'ouverture** coûte : chaque utilisateur se reconnecte et son wallet redemande la permission,
  les liens partagés cassent sauf redirection depuis l'ancien nom, gardé un an. Les instances, les positions et les
  autorisations de trading ne dépendent pas du nom (elles sont rangées par adresse de compte ; à confirmer au lot D
  pour la signature de « Enable trading », dont le domaine de signature est celui de Hyperliquid).
- **Un nom abandonné est un risque** : qui le reprend peut demander des signatures à nos utilisateurs. Renouvellement
  automatique, sur le compte de Vincent.

**Ce qui reste à choisir, par Vincent.**

| Choix | Recommandation |
|---|---|
| Le nom et son extension | À choisir ensemble avant la configuration finale. Disponibilité non vérifiée à ce stade : une recherche envoie le nom à un service extérieur, elle se fait avec lui |
| Où vit l'app sous ce nom | Sur le domaine nu, puisqu'il n'y a pas de vitrine ; aucun sous-domaine `app.` |
| Titulaire et registrar | Son compte, à son nom, double authentification et renouvellement automatique ; comme la console du VPS, l'agent n'y a pas la main |
| L'adresse des vérifications Testnet | Aucune adresse publique : la copie Testnet reste lue par tunnel. Si un essai de wallet exige une vraie origine, un sous-domaine fermé par mot de passe, ratifié avec `deploy/` |

**Quand.** La construction des lots A à G n'a pas besoin du nom : l'hôte est **un seul réglage**, lu au démarrage par la
connexion, les cookies et les liens absolus ; un nom écrit en dur dans le code fait échouer un test. Le nom est choisi,
puis acheté par Vincent, **avant la configuration finale du lot H et avant la première signature d'un wallet de
navigateur sur la porte publique** (les preuves du §10.7). Ordre : capacité mesurée → décision sur la machine (§8) →
nom → DNS pointé sur la machine définitive, porte fermée → certificat → preuves → GO d'ouverture. Pointer le nom avant
de savoir quelle machine sert la bêta oblige à le déplacer ; c'est possible (durée de vie DNS courte), pas souhaitable.
Coût : celui d'un nom de domaine à l'année, lu chez le registrar au moment du choix ; non relevé ici.

### 8.2 L'exploitation continue

**Ce qui tourne où.** L'app, les pages, les négociants et la gestion des positions sont des services du serveur. Ni
l'ordinateur de Vincent, ni une session Claude, ni GitHub ne participent à leur fonctionnement : ils servent à changer
le code, jamais à le faire tourner. Fermer l'ordinateur ne change rien pour un utilisateur ni pour une position.

**Quatre dépendances d'aujourd'hui que la bêta retire** (relevé du 2026-11-16) :
- le négociant Testnet ne démarre pas avec la machine (unité `disabled`) et sa clé vit en mémoire (`/run`), perdue à
  un redémarrage : aujourd'hui, après un redémarrage de la machine, la gestion des positions attend un geste. Pour la
  bêta, chaque instance démarre avec la machine et retrouve sa clé (§7) ;
- la surveillance externe est écrite (`scripts/machine/heartbeat.py`, un signal toutes les cinq minutes vers un service
  extérieur) mais **désactivée sur la machine** : son adresse n'a jamais été créée. Aujourd'hui personne n'est prévenu
  si le serveur s'éteint ou perd le réseau ;
- sur Testnet, l'échec d'une unité et l'arrêt du négociant sont **écrits au registre des incidents, pas envoyés**
  (décision du 2026-11-03 ; `momentum_unit_alert.py`, `momentum_trader_watch.py`) : ils sont lus à l'ouverture d'une
  séance. Le code n'envoie un Telegram que hors Testnet, chemin jamais exercé sur la machine. Pour la bêta, l'alerte
  part vers Vincent et sa réception est prouvée pour une unité de chaque instance (§10.5) ;
- les pages ne se lisent que par un tunnel ouvert depuis un ordinateur ; la porte publique le remplace.

**Ce qui continue quand notre serveur est arrêté, et ce qui s'arrête.** Les protections **présentes chez
Hyperliquid au moment de l'arrêt** — le stop, la Target — sont des ordres de l'exchange : elles restent actives sans
nous. Rien de plus n'est promis : une protection que l'exchange n'a pas rendue effective (§5.3) ne le devient pas, et
déplacer une Target ou réduire une position annule l'ancienne Target avant de poser la nouvelle
(`trader._target_move`, `_reduce`) — un arrêt entre les deux laisse la position sous son stop, sans Target, jusqu'au
retour. L'écran dit au retour ce qui est relu, jamais ce qui était demandé. S'arrêtent avec le serveur : un ordre limite tenu chez
nous ne part pas (§5.2) ; une protection absente ou partielle n'est pas réparée ; un ordre né d'une idée terminée n'est
pas retiré ; personne ne peut préparer, modifier ni fermer par nos pages — l'utilisateur garde Hyperliquid, où son
compte, ses positions et « Revoke » restent à sa main.

| Interruption | Détection | Reprise |
|---|---|---|
| Un service s'arrête sur une erreur | systemd le relance en cinq secondes ; trois échecs en dix minutes : alerte à Vincent, avec l'unité et sa dernière erreur (mécanisme existant, à étendre aux unités par instance ; son envoi est à prouver, voir plus haut) | Seule dans le cas courant. Sinon l'instance reste arrêtée jusqu'à une intervention ; ses pages disent l'état inconnu, aucun bouton n'envoie |
| Un négociant tourne mais n'avance plus (boucle figée, erreur répétée à chaque cycle : le processus reste « actif ») | L'âge de son dernier état, par instance (le guet existant, `watch.py`) ; un état trop vieux met le signal externe en échec et prévient Vincent | Relance de l'instance par une intervention. En attendant, ses pages disent l'état inconnu et n'envoient rien ; ses ordres tenus ne partent pas |
| La machine redémarre (maintenance de l'hébergeur, noyau) | Signal externe manquant au-delà de son délai ; au retour, message de reprise | Tous les services et chaque négociant repartent seuls, relisent chez Hyperliquid, rapprochent, ne doublent rien. Aucune mise à jour du système ne redémarre la machine d'elle-même (constaté) |
| La machine est éteinte ou coupée du réseau | Le service extérieur n'a plus de signal et prévient Vincent par un canal qui ne passe pas par la machine | Aucune tant que l'hébergeur ou Vincent n'agit. Restauration sur une machine vide depuis la sauvegarde : durée mesurée (§10.5), puis le DNS est déplacé |
| La porte publique ne répond plus (certificat, Caddy) alors que les négociants tournent | La machine interroge sa propre adresse publique à chaque signal et le déclare en échec | Caddy renouvelle et réessaie seul ; sinon intervention. Les positions restent gérées pendant ce temps |
| Hyperliquid ne répond pas, ou lentement | Lectures en échec : l'état est dit inconnu, jamais à plat (§5.4) | Aucune entrée et aucun envoi tant que l'état n'est pas relu ; reprise seule au retour des lectures |
| Mémoire ou disque épuisés | Le service dépassant son plafond est arrêté et relancé ; alerte au seuil de disque | Seule pour la mémoire ; le disque demande une intervention |
| Une mise à jour du code de la bêta | Décidée, jamais automatique : la copie de la bêta est figée (§8) | Relance de quelques secondes, à un moment choisi, positions reprises telles quelles (§5.6) |

**Au retour d'un arrêt**, un ordre tenu chez nous se juge au prix du moment : un contact survenu pendant l'arrêt
n'est jamais rattrapé, et ses fins (validité, idée terminée) sont jugées avant tout envoi. C'est la conséquence déjà
dite derrière le ⓘ de « Limit ».

**Ce qui n'est pas promis.** Une seule machine, un seul exploitant prévenu, aucune astreinte : une panne qui ne se
répare pas seule dure jusqu'à ce que Vincent voie l'alerte et qu'une intervention ait lieu. Les utilisateurs de la bêta
ne reçoivent aucune notification (§2) : ils apprennent une interruption en ouvrant la page, ou parce que la page ne
s'ouvre pas. Aucun chiffre de disponibilité n'est annoncé ; les délais de détection et de reprise sont mesurés
(§10.5) et écrits dans le risque à accepter (§11).

## 9 · Lots, ordre et budget

| Lot | Contenu | Niveau (`LIVRAISON.md`) | Lignes, tests compris |
|---|---|---|---|
| A · Comptes, sessions, routage | §4, §4.2 (changement de wallet, clés du navigateur), §3.1 (retour sur l'idée) | sans capital | 500 – 750 |
| B · Données communes | Un producteur, des lecteurs ; les écritures du §4 et du §4.1 ; sources fixes de la passe ; catalogue en lecture seule et suivi personnel (§4.3) ; un budget de lectures par machine | sans capital, modules de l'empreinte | 350 – 600 |
| C · Instance | Création, noms et ports par instance, utilisateur du système, arrêt et retrait | sans capital ; `deploy/` ratifié | 450 – 700 |
| D · Autorisation de trading | §7 | Testnet | 450 – 650 |
| E · Ordres protégés | Le reste du §5.5 et la bascule du §5.6, tests de l'ordre au carnet réécrits | Testnet, chemin d'ordre | 500 – 850 |
| F · Mode unifié | §6 | Testnet, chemin d'ordre | 400 – 1 000 |
| G · Écrans | §3, états de la révision 2 compris | sans capital ; UX-B1 puis UX-B2 | 450 – 650 |
| H · Ouverture du VPS | §8, §8.1 (hôte en un réglage, redirection du domaine nu, porte fermée jusqu'au GO), §8.2 (démarrage avec la machine, signal externe, contrôle de la porte publique) | `deploy/` ratifié | 250 – 400 |
| I · Preuves et reprise | §10 ; le script d'essai entre au dépôt avec ses tests | — | 250 – 400 |

**3 600 – 6 000 lignes · 18 à 28 jours de construction · arrêt au 36e jour après le premier commit**, puis 3 à 5 jours
de porte (§11). Révision 1 : 3 100 – 5 300 lignes, 16 à 25 jours. L'écart vient de l'isolation ajoutée (§4.1, §4.2), du
retour sur l'idée et de la réécriture des tests de l'ordre au carnet ; ce que #1311 – #1315 ont livré est retranché du
lot E ; le complément du 2026-11-16 ajoute 50 lignes au lot H, sans lot ni jour de plus. Hors budget : la création personnelle de stratégies (§4.3) et les leviers de capacité (§8). Le nombre de PR n'est
pas un objectif.

**Ordre et dépendances.** Trade Ideas et Strategies › Ideas sont livrés, validés et en service : plus aucun lot
n'attend un checkpoint d'un autre chantier. A, C, D et H sont des modules neufs ou de la configuration. B, E, F et G
touchent `trader.py`, `web_decide.py`, la page de l'actif, `pages.py` et le chemin d'ordre, que la session de
construction en cours modifie encore (rapidité, essai idée → trade de Vincent) : ils partent d'une tête de `main` sans
PR ouverte sur ces fichiers. UX-B1 précède tout écran. Les idées et le catalogue restent communs ; l'origine d'un
trade et le suivi sont personnels. La notification Telegram des idées garde un seul destinataire.

## 10 · Critères de construction — ce qui doit être observé

Chaque critère est une observation datée, au stade dit (scène de test, Testnet, machine réelle). Aucun n'est acquis
par le cadrage.

1. **Isolation.** Une session n'atteint que l'instance de son adresse : chaque route essayée avec la session de
   l'autre, refus partout ; une route nouvelle sans cet essai fait échouer la suite. Chaque instance tourne sous son
   utilisateur du système, qui ne lit ni n'écrit le dossier ni la clé d'une autre : constaté sur la machine. Deux
   comptes dédiés font le parcours complet sur Testnet sans rien de croisé (ordres, positions, profil, journal, pages,
   suivi des stratégies, préparations, idées prises). Le changement de wallet dans un même navigateur (§4.2). L'instance
   du visiteur sans compte ne sert aucune valeur de compte. De l'extérieur, seules les routes d'utilisateur répondent ;
   l'éditeur, l'admin et les routes de diagnostic ne répondent pas.
2. **Capacité.** Mémoire, calcul et rendu de deux puis cinq instances mesurés sur la machine réelle, l'instance du
   visiteur et la copie Testnet comptées, avec le poids des lectures Hyperliquid contre le plafond par adresse IP. **La
   capacité se juge sur le négociant, pas sur l'affichage** : le délai entre le contact du prix et l'envoi d'un ordre
   tenu par le serveur, et entre un remplissage et la relecture d'une position protégée, mesurés quand plusieurs comptes
   agissent ensemble et quand les lectures sont lentes (une vérification d'idée peut occuper la boucle cinq secondes,
   `idea_dead.py`). Le nombre maximal de comptes en découle ; « Enable trading »
   le dit quand il est atteint. C'est la seule restriction d'accès.
3. **Mode unifié.** Les cinq vérifications du §6 sur un compte dédié unifié.
4. **Protection des ordres.** Sur un compte dédié : entrée immédiate partielle et complète avec protections actives ;
   stop dont la condition est déjà vraie ; les motifs de refus d'une protection que l'on sait produire ; la taille des
   protections égale à celle de l'ordre (test et mutation). La détection d'une protection non effective, puis la
   correction, avec les deux états distingués : fermeture refusée, fermeture partielle, API illisible, autorisation
   retirée — chaque cas montre l'état affiché, l'alerte, le blocage des entrées, et la relecture finale. Les quatre
   faits du §5.4 produits un par un et affichés distinctement : autorisation retirée avec stop confirmé, stop absent
   avec autorisation valide, lecture en échec. Une fermeture demandée sur une position dont le stop est relu
   confirmé : l'écran dit la fermeture en cours et la protection confirmée, jamais « Not protected » ; la même avec le
   stop relu absent : « Not protected ». La modification d'un ordre tenu par le serveur avant, pendant et après
   son envoi (§5.2). La reprise d'une position ouverte par l'ancien chemin (§5.6).
5. **Reprise après incident.** Redémarrage d'une instance puis de la machine : les négociants reprennent seuls,
   réconcilient, rien n'est doublé. Pause des nouvelles entrées, globale et par compte, chronométrée ; les sorties
   restent possibles. Restauration depuis la sauvegarde sur une machine vide, durée mesurée. L'expiration et le retrait
   d'une autorisation joués, avec une position ouverte. « Disable trading » avec une position, puis redémarrage de
   l'instance : aucune entrée ne repart, la position reste gérée, la clé refuse un ordre qui ouvre (test et mutation).
   **Exploitation continue (§8.2)**, sur la machine réelle, sans session ouverte ni ordinateur relié : redémarrage de
   la machine avec une position ouverte et un ordre tenu en attente — tout repart seul, la position est relue protégée,
   l'ordre ne part pas pour un contact survenu pendant l'arrêt ; signal externe coupé — délai jusqu'à l'alerte reçue
   par Vincent, mesuré ; porte publique arrêtée, négociants en marche — détectée, positions toujours gérées ; un
   service en échec répété — alerte **reçue** par Vincent pour une unité de chaque instance, pages de l'instance sans
   bouton d'envoi ; un négociant figé mais « actif » — détecté par l'âge de son état, mêmes effets ; un arrêt placé
   entre l'annulation d'une Target et sa remplaçante — au retour, la position est relue sous son stop, la Target
   reposée une seule fois. Chaque délai est un chiffre daté.
6. **Chemin d'ordre et revues — la chaîne de qualité en vigueur** (`docs/LIVRAISON.md`, « La chaîne de qualité », telle
   que sur `main` le 2026-11-15). Mutations ciblées à chaque lot Testnet ; campagne complète de mutations sur le commit
   ouvert ; scène de bout en bout par réseau. Revue du code par Codex sur la tête livrée
   (`scripts/codex_review.py code`), **adverse** et ciblée sur les garanties annoncées pour les lots A, B, C, D, E et F
   (ordres, autorisations, isolation) ; skill `verification-contradictoire` ; revue de sécurité du diff
   (`security-review`). Parcours suivis dans le navigateur, voie CI des parcours avant merge et voie de nuit. Une
   validation d'écrans = un commit et un push (réépinglage et mots de Vincent ensemble). Après chaque déploiement, le
   produit servi relu en lecture seule. Toute page soumise à Vincent porte « Ce que j'ai vérifié ». Ces vérifications
   sont internes : elles réduisent les erreurs que nous savons chercher et ne valent pas un test d'intrusion ; c'est
   dit dans le dossier de la porte.
7. **Les preuves Mainnet qui restent à acquérir.** Rien de ce mandat n'a été observé sur Mainnet. Avant l'ouverture,
   chacune à sa porte (§11) : la signature de « Enable trading » depuis un wallet de navigateur et le refus du retrait
   par l'agent, sur un compte réel ; l'entrée immédiate et ses deux protections, un ordre tenu par le serveur parti au
   contact, la fermeture et le Journal — le trade de Vincent par la page publique ; le solde, la marge libre et la
   liquidation d'un compte unifié réel, en lecture ; une idée copiée sur un marché que Testnet ne traite pas
   (les marchés `xyz:` des idées du 2026-11-14) ; le plafond de lectures par adresse IP sous la charge mesurée ; la
   scène de bout en bout sur ce réseau et la campagne complète sur le commit ouvert. Ce qui ne peut pas être prouvé
   avant l'ouverture est écrit dans le risque à accepter : le stop dans un marché qui décroche, l'absence de garantie
   officielle qu'une entrée ne s'exécute jamais sans ses protections.

## 11 · Les portes

| Porte | Ce qu'elle demande à Vincent |
|---|---|
| Ratification de ce mandat | Autorise la construction, rien d'autre |
| Essais signés sur les comptes dédiés | Les gestes de l'annexe A et son autorisation |
| UX-B1, UX-B2 | Validation des maquettes, puis des vrais écrans |
| Changements de `deploy/` | Ratification, comme toujours |
| Achat du VPS | Sa décision, avec la capacité mesurée |
| Nom de domaine | Son choix du nom, puis son achat sur son compte, avant la configuration finale du lot H (§8.1). Pointer le nom ne vaut pas ouverture |
| Surveillance externe | La création du contrôle chez le service extérieur (offre gratuite), son geste ou son accord : son adresse est un secret de la machine (§8.2) |
| Contrat de capital, révision R7 | « L'utilisateur » remplace Vincent ; un compte et une autorisation par utilisateur ; le dépôt et le retrait sont ses gestes ; le §3.2 dit ce que l'app ne peut plus faire sans autorisation. Révision hashée, décidée par lui |
| Son propre trade Mainnet par la page publique | Après la campagne complète ; ordre, protections, clôture, Journal |
| **Acceptation du risque Mainnet** | Décision explicite avant l'ouverture, sur les résultats du §10 : un serveur tient des clés qui peuvent trader ; une session volée peut perdre la marge libre ; le §5.4 ; aucune épreuve par un tiers ; une seule machine sans astreinte, une interruption signalée à lui seul, ses délais mesurés (§8.2) |
| Ouverture de l'URL | Son GO nommant le commit et le nom ; la porte reste fermée jusque-là |

## 12 · Ce qui reste noté

- **ETH et SUI sont « indéterminés » sur le Testnet de Vincent** depuis les essais du 2026-11-12 : le négociant y
  refuse toute nouvelle entrée. Un redémarrage ne les lève pas (`execution.fill_window_start` part de la première
  ligne du journal). Rétablissement reporté par Vincent ; repris seulement si ce blocage empêche une validation
  indispensable de Trade Ideas (une ligne d'attribution au journal, 80 – 120 lignes sur le chemin d'ordre).
- Relevé du 2026-11-16, hors de ce mandat : la surveillance externe n'a jamais été activée sur la machine actuelle
  (elle vaut aussi pour Testnet), et le négociant Testnet ne repart pas seul après un redémarrage de la machine (115
  jours sans redémarrage à cette date).
- Non vérifié pour l'adresse publique : la disponibilité et le prix du nom ; le domaine de signature de « Enable
  trading » ; l'accueil d'un nom neuf par les protections anti-hameçonnage des wallets, à observer à la première
  signature sur la porte publique.
- Non vérifié : le comportement sur Mainnet (tout a été joué sur Testnet, deux marchés) ; le déclenchement d'un stop
  dans un marché qui décroche (stop au marché, déclenché sur le prix de référence) ; la signature de l'autorisation
  depuis un wallet de navigateur ; le changement d'offre sur place chez Scaleway ; les droits réels sur le VPS.

## Annexe A · Les gestes du wallet de Vincent, en une séance (Testnet seulement)

Avant la séance, le builder fournit deux adresses d'agent ; leurs clés restent sur la machine des essais et ne sont
jamais affichées.

1. Créer deux adresses neuves dans le wallet : **D1** (restera en mode standard) et **D2** (passera en unifié).
2. Les alimenter en USDC de Testnet, 30 chacune, depuis le compte d'essai actuel (un envoi signé par son wallet
   maître) ou par le robinet de Testnet. *À confirmer en séance : la voie disponible.*
3. Sur `app.hyperliquid-testnet.xyz`, page API, pour D1 puis D2 : autoriser l'adresse d'agent fournie, nom
   `oi-trial`, validité 7 jours.
4. Pour D2 seulement : passer le compte en « Unified account » dans ses réglages.
5. Rester joignable une heure : au moment indiqué par le builder, **retirer l'agent de D1** pendant qu'une position
   d'essai est ouverte (c'est l'essai « autorisation retirée »).
6. À la fin : retirer l'agent de D2 ; les deux comptes sont relus à zéro et sans ordre avant de clore.

Aucun geste Mainnet. La signature de « Enable trading » depuis notre propre page se joue plus tard, sur les vrais
écrans (lot D).

## Annexe B · Les essais sur la solution retenue

Sur D1 et D2, par le script d'essai (`checkpoint/feasibility_trial.py`, à faire entrer au dépôt avec ses tests),
20 $ au plus par ordre, chaque essai relu « clean ». Aucun essai ne porte sur les protections préalables abandonnées.

1. Entrée immédiate partielle puis complète avec protections attachées : état, tailles, statuts.
2. Entrée dont le stop est déjà franchi : la protection agit-elle, en combien de temps, la position est-elle relue à
   zéro.
3. Motifs de refus d'une protection, un par un (prix hors pas, déclencheur trop loin du prix, côté inversé, nombre
   d'ordres) : la requête entière est-elle refusée, ou l'entrée s'exécute-t-elle seule.
4. Protection non effective fabriquée (protection annulée à la main après l'entrée) : détection, correction, et les
   deux états — fermeture demandée, position relue fermée.
5. Fermeture refusée et fermeture partielle : ce que l'instance affiche et retente.
6. Autorisation retirée avec une position ouverte (geste 5 de l'annexe A) : ce que l'agent peut encore, ce que les
   protections deviennent, ce que l'instance affiche — « autorisation indisponible » et l'état relu de la protection,
   séparément.
7. Compte unifié (D2) : les cinq vérifications du §6.
8. Deux instances, D1 et D2 : le parcours complet sans rien de croisé (§10.1).

Une exposition ou un état final indéterminé arrête les essais et donne lieu à un rapport.
