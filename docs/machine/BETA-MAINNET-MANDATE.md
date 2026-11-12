# Bêta Mainnet — « J'ouvre une URL, j'accède à mon compte Hyperliquid, je prépare et confirme un trade, je suis mon activité » — mandat exécutable du builder (Opus) — révision 1 du 2026-11-12

*Projet du 2026-11-12, **révision 1, À RATIFIER par Vincent**. Rédigé par Fable à partir du cadrage clos le même jour
(`openinterests-reviews/57-beta-mainnet-cadrage/`, `index.html` révision 5, page
https://claude.ai/artifact/6NtzutpVLA3VCRenFLwt8T), de ses revues et du checkpoint de faisabilité (`checkpoint/` :
script, quinze rapports d'essais signés sur Testnet, vérification locale à deux utilisateurs). Là où ce mandat et le
cadrage diffèrent, le mandat prime. Base : `main` `53664c5a`. Autorité de livraison : `docs/LIVRAISON.md`. Code, commits
et textes d'interface en anglais.*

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

Une personne ouvre une URL publique, voit Markets et une idée sans compte, connecte le wallet qu'elle possède déjà,
autorise le trading, prépare et confirme un trade sur Hyperliquid Mainnet, puis suit son activité dans Portfolio. La
bêta sert à **valider la demande et recueillir des retours avant de décider de poursuivre le projet** (Vincent,
2026-11-12). Les rôles des pages ne changent pas : Markets pour découvrir ; la page de l'actif pour comprendre,
préparer et confirmer ; Portfolio pour suivre. Après une connexion ou un réglage du risque, l'utilisateur retrouve
l'actif qu'il consultait. Le trade manuel reste possible.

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

## 2 · Ce qui n'est pas dans la bêta

Reporté jusqu'à une demande démontrée : la séparation des utilisateurs dans le code (4 350 – 9 700 lignes, relevé du
cadrage) ; un wallet créé dans l'app, le dépôt par carte, le dépôt et le retrait dans l'app (liens vers Hyperliquid) ;
WalletConnect ; relier un téléphone depuis l'ordinateur ; Telegram par utilisateur ; Builder et Playbook modifiables
par chacun (stratégies et idées communes, en lecture seule) ; portfolio margin et sous-comptes (refusés avec leur
raison) ; clés chiffrées au repos ; audit externe ; analytics ; frais de l'app.

## 3 · Les parcours

Maquettes du cadrage, ordinateur d'abord (Vincent : « ce sera le device de préférence »), puis téléphone :

1. **J'arrive par une idée, sans compte** — Markets et la page de l'actif se lisent sans connexion ; la puce du compte
   dit « Connect » ; le bouton du bloc porte la seule étape qui manque : « Connect to trade », « Enable trading »,
   « Deposit on Hyperliquid ↗ », puis « Place order ».
2. **Je règle mon risque et je prends le plan** — Set my risk et le bloc existants ; retour sur l'actif.
3. **Je n'ai pas de fonds, ou pas de wallet** — liens vers Hyperliquid ; cette bêta ne sert pas vraiment la personne
   sans wallet.
4. **Je coupe l'accès, je retire** — dans Settings : l'autorisation et sa fin, « Disable trading », « Revoke on
   Hyperliquid ↗ », les sessions, « Withdraw on Hyperliquid ↗ ».
5. **Mon ordre limite** — « Pending » chez nous ; au contact du prix il part avec ses protections ; rempli en partie,
   le reste est abandonné ; non rempli, il reste « Pending ».

Règles d'interface tenues : aucun texte explicatif posé dans l'écran, l'information secondaire derrière un ⓘ ; le mot
« Mainnet » n'apparaît dans aucun parcours, seul « Testnet » se nomme ; une chose à un seul endroit.

**Deux checkpoints d'écrans** (règle « l'UX est validée avant la construction ») :
- **UX-B1, avant tout écran construit** : les maquettes complètes à 1 280 et 400 px, avec les états que le cadrage n'a
  pas dessinés — signature refusée, mauvais réseau du wallet, compte en mode non pris en charge, capacité atteinte,
  autorisation expirée, ordre limite non envoyé parce que nous étions hors ligne, position « Not protected » (§5.4).
  Revue de product designer et revue indépendante jointes.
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

## 5 · Les ordres

### 5.1 L'entrée est immédiate, sans reliquat

Tout ordre d'entrée part en ordre immédiat (`Ioc`) : ce qui ne se remplit pas est détruit par l'exchange. Aucun ordre
d'entrée ne repose au carnet de Hyperliquid.

### 5.2 L'ordre limite est tenu par le serveur

Un ordre limite attend dans l'instance (« Pending »). Quand le prix touche sa borne, l'instance l'envoie en ordre
immédiat à cette borne : jamais au-delà. Rempli en partie, **le reste est abandonné**. Non rempli, il reste « Pending »
et repart au contact suivant, jusqu'à son remplissage, son annulation ou la fin déjà prévue de l'ordre. Entry, Stop et
Target d'un ordre en attente se modifient sur place.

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
- **Deux états, jamais confondus : « fermeture demandée » et « position effectivement fermée ».** Tant que le second
  n'est pas relu : la position est affichée « Not protected », l'utilisateur et l'exploitant sont alertés, le compte
  n'ouvre rien de nouveau, la correction est retentée. Un état illisible n'est jamais tenu pour fermé (`UNKNOWN` n'est
  jamais `FLAT`).

Règles nouvelles soumises à la ratification de ce mandat : l'entrée immédiate (§5.1) ; l'ordre limite tenu par le
serveur et son reste abandonné (§5.2) ; la correction d'une position sans protection effective — poser la protection
manquante, sinon fermer en réduction seule (§5.4).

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
- Le refus du retrait par l'agent est prouvé pour chaque compte, à l'activation et à chaque démarrage : la porte de
  retrait existante devient générique (`withdrawal_policy.py` nomme aujourd'hui deux adresses fixes).
- « Disable trading » annule les ordres en attente, détruit la clé, demande au wallet le retrait de l'autorisation.
  « Revoke on Hyperliquid ↗ » est la coupure qui ne dépend pas de nous ; le ⓘ de « Enable trading » la nomme avant la
  signature, avec la fin de l'autorisation et l'absence de retrait.
- Session volée : elle peut trader jusqu'à la marge libre du compte, jamais retirer ; le profil ne la borne pas. C'est
  dit dans le risque à accepter (§11).

## 8 · Le VPS

Le VPS actuel (Scaleway Dedibox VPS-START-2-XS, 1 vCPU, 961 Mo, 197 Mo disponibles, mesuré le 2026-11-12) ne porte pas
une instance de plus : négociant 173 – 178 Mo, service de décisions 61 – 63 Mo, rendu des pages 209 Mo chaque minute.
**Option proposée : VPS-PRO-2-S** (2 vCPU, 4 Go, 75 Go, 10,49 € HT par mois, +5,50 €), par migration selon
`docs/machine/VPS-UPGRADE-2026-11.md` sauf changement sur place dans la console de Vincent. **Aucun achat sans sa
décision**, prise avec la capacité mesurée (§10.2).

La copie du code qui sert la bêta est **figée sur le commit ouvert** et distincte de celle qui reçoit chaque commit de
`main` sous l'autorisation permanente Testnet. La porte publique (Caddy, déjà en service en TLS) ne sert qu'une liste
fermée de routes ; les processus exposés ne tournent pas en root ; la clé SSH root quitte les secrets de GitHub pour
une clé restreinte à la sauvegarde. Tout changement de `deploy/` est ratifié par Vincent.

## 9 · Lots, ordre et budget

| Lot | Contenu | Niveau (`LIVRAISON.md`) | Lignes, tests compris |
|---|---|---|---|
| A · Comptes, sessions, routage | §4 | sans capital | 400 – 600 |
| B · Données communes | Un producteur, des lecteurs ; les trois écritures ; un budget de lectures par machine | sans capital, modules de l'empreinte | 250 – 450 |
| C · Instance | Création, noms et ports par instance, utilisateur du système, arrêt et retrait | sans capital ; `deploy/` ratifié | 400 – 650 |
| D · Autorisation de trading | §7 | Testnet | 450 – 650 |
| E · Ordres protégés | §5 | Testnet, chemin d'ordre | 400 – 700 |
| F · Mode unifié | §6 | Testnet, chemin d'ordre | 400 – 1 000 |
| G · Écrans | §3 | sans capital ; UX-B1 puis UX-B2 | 350 – 500 |
| H · Ouverture du VPS | §8 | `deploy/` ratifié | 200 – 350 |
| I · Preuves et reprise | §10 ; le script d'essai entre au dépôt avec ses tests | — | 250 – 400 |

**3 100 – 5 300 lignes · 16 à 25 jours de construction · arrêt au 32e jour après le premier commit**, puis 3 à 5 jours
de porte (§11). Le nombre de PR n'est pas un objectif.

**Ordre et Trade Ideas.** A, C, D et H sont des modules neufs ou de la configuration : ils peuvent avancer pendant
Trade Ideas. B, E, F et G touchent `trader.py`, `web_decide.py`, la page de l'actif, `pages.py` et le chemin d'ordre :
**ils attendent le checkpoint UX-I2 de Trade Ideas**, puis se construisent sur sa tête. Les idées restent communes ;
seule l'origine d'un trade est personnelle. La notification Telegram de Trade Ideas garde un seul destinataire.

## 10 · Critères de construction — ce qui doit être observé

Chaque critère est une observation datée, au stade dit (scène de test, Testnet, machine réelle). Aucun n'est acquis
par le cadrage.

1. **Isolation.** Une session n'atteint que l'instance de son adresse : chaque route essayée avec la session de
   l'autre, refus partout ; une route nouvelle sans cet essai fait échouer la suite. Chaque instance tourne sous son
   utilisateur du système, qui ne lit ni n'écrit le dossier ni la clé d'une autre : constaté sur la machine. Deux
   comptes dédiés font le parcours complet sur Testnet sans rien de croisé (ordres, positions, profil, journal, pages).
   De l'extérieur, seules les routes d'utilisateur répondent.
2. **Capacité.** Mémoire et rendu de deux puis cinq instances mesurés sur la machine réelle, avec le poids des
   lectures Hyperliquid contre le plafond par adresse IP. Le nombre maximal de comptes en découle ; « Enable trading »
   le dit quand il est atteint. C'est la seule restriction d'accès.
3. **Mode unifié.** Les cinq vérifications du §6 sur un compte dédié unifié.
4. **Protection des ordres.** Sur un compte dédié : entrée immédiate partielle et complète avec protections actives ;
   stop dont la condition est déjà vraie ; les motifs de refus d'une protection que l'on sait produire ; la taille des
   protections égale à celle de l'ordre (test et mutation). La détection d'une protection non effective, puis la
   correction, avec les deux états distingués : fermeture refusée, fermeture partielle, API illisible, autorisation
   retirée — chaque cas montre l'état affiché, l'alerte, le blocage des entrées, et la relecture finale.
5. **Reprise après incident.** Redémarrage d'une instance puis de la machine : les négociants reprennent seuls,
   réconcilient, rien n'est doublé. Pause des nouvelles entrées, globale et par compte, chronométrée ; les sorties
   restent possibles. Restauration depuis la sauvegarde sur une machine vide, durée mesurée. L'expiration et le retrait
   d'une autorisation joués, avec une position ouverte.
6. **Chemin d'ordre et revues.** Mutations ciblées à chaque lot Testnet ; campagne complète de mutations sur le commit
   ouvert ; scène de bout en bout par réseau ; revue adverse par un agent à contexte neuf et revue de sécurité du
   diff. Ces vérifications sont internes : elles réduisent les erreurs que nous savons chercher et ne valent pas un
   test d'intrusion ; c'est dit dans le dossier de la porte.

## 11 · Les portes

| Porte | Ce qu'elle demande à Vincent |
|---|---|
| Ratification de ce mandat | Autorise la construction, rien d'autre |
| Essais signés sur les comptes dédiés | Les gestes de l'annexe A et son autorisation |
| UX-B1, UX-B2 | Validation des maquettes, puis des vrais écrans |
| Changements de `deploy/` | Ratification, comme toujours |
| Achat du VPS | Sa décision, avec la capacité mesurée |
| Contrat de capital, révision R7 | « L'utilisateur » remplace Vincent ; un compte et une autorisation par utilisateur ; le dépôt et le retrait sont ses gestes ; le §3.2 dit ce que l'app ne peut plus faire sans autorisation. Révision hashée, décidée par lui |
| Son propre trade Mainnet par la page publique | Après la campagne complète ; ordre, protections, clôture, Journal |
| **Acceptation du risque Mainnet** | Décision explicite avant l'ouverture, sur les résultats du §10 : un serveur tient des clés qui peuvent trader ; une session volée peut perdre la marge libre ; le §5.4 ; aucune épreuve par un tiers |
| Ouverture de l'URL | Son GO nommant le commit |

## 12 · Ce qui reste noté

- **ETH et SUI sont « indéterminés » sur le Testnet de Vincent** depuis les essais du 2026-11-12 : le négociant y
  refuse toute nouvelle entrée. Un redémarrage ne les lève pas (`execution.fill_window_start` part de la première
  ligne du journal). Rétablissement reporté par Vincent ; repris seulement si ce blocage empêche une validation
  indispensable de Trade Ideas (une ligne d'attribution au journal, 80 – 120 lignes sur le chemin d'ordre).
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
   protections deviennent, ce que l'instance affiche.
7. Compte unifié (D2) : les cinq vérifications du §6.
8. Deux instances, D1 et D2 : le parcours complet sans rien de croisé (§10.1).

Une exposition ou un état final indéterminé arrête les essais et donne lieu à un rapport.
