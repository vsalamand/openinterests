# Bêta Mainnet — « Je découvre une idée, je confirme et je signe, Hyperliquid tient mes ordres, je gère mon trade jusqu'à sa clôture » — mandat exécutable du builder (Opus) — révision 3 et complément 3.1 du 2026-11-16, ratifiés

*Révision 3 du 2026-11-16, **RATIFIÉE par Vincent le 2026-11-16** — « Je ratifie le texte du mandat révision 3 à la
tête 0c7f7ab525916bd6e077cbd4f10262f17e3c40a4 et son enveloppe de construction », avec ses réserves : « La limite au
carnet reste conditionnée aux preuves prévues. Cette ratification n'accepte pas encore ses risques pour du capital
réel » ; « Les essais signés et l'ouverture Mainnet gardent leur GO distinct ». Fusionnée sur `main` (`ead8cc7b`,
#1295) ; le texte ci-dessous est celui de cette tête, seul cet en-tête a changé.*

*Complément 3.1 du 2026-11-16, **RATIFIÉ par Vincent le 2026-11-16** — « Je ratifie le complément 3.1 de la PR #1356
sur la tête d3149c865dd4f9f6210d06e23d5cf5eec5aa5f35, avec son périmètre et son budget actualisé. Les idées publiques
restent découvrables sans suivre leur stratégie. Le type de Target reste à décider après la première porte d'essais,
sans être figé pendant la construction. […] Les essais signés et l'ouverture Mainnet gardent leurs autorisations
distinctes. » Fusionné sur `main` (#1356) ; seul cet en-tête a changé depuis. Il porte : la règle de parité fonctionnelle et ses écarts (§2) ; les stratégies
personnelles, privées par défaut et publiables, dans la bêta (§4.4) ; « Move target » rendu pendant un remplissage
partiel (§6.3) ; la Target au marché ou à cours limité, à décider après la première porte d'essais (§2, §6.3) ;
leurs renvois aux §1, §3, §10, §11, §13. Demandé par Vincent après la ratification : « Je souhaite
conserver la création de stratégies dans la première bêta. Le Builder fait partie du produit dont nous voulons valider
la demande » ; « Je souhaite conserver la parité fonctionnelle avec le produit actuel. La bêta multi-utilisateur ne
doit pas introduire de retraits de fonctionnalités sans raison valable explicitée et validée par moi. » Rien d'autre
de la révision 3 ne change. Relevé : `openinterests-reviews/57-beta-mainnet-cadrage/v10/RELEVE-STRATEGIES.md`.*

*Amendement 3.2 du 2026-11-16, **RATIFIÉ par Vincent le 2026-11-16** à la tête `ba40d2bf` (« oui je ratifie ») — les décisions de Vincent sur les maquettes UX-B1 qui changent un
passage de ce mandat, écrites avec ses mots ; le détail est au §1 bis. Rien d'autre ne change.*

*Amendement 3.3 du 2026-11-17, décisions de Vincent dans la session de construction, écrites avec ses mots ; le détail
est au §1 ter. Il remplace, pour la bêta, les stratégies privées et leur publication du complément 3.1.*

*Amendement 3.4 du 2026-11-18, **ratifié par Vincent** avec #1417 (tête `25521bc9`) : « J'accepte la reformulation
des §5 et §11.1 : cohérence entre l'action et son résumé, conformité aux paramètres enregistrés et aux contrôles du
serveur, sans prétendre vérifier l'affichage ni prouver le consentement. La possibilité d'envoyer directement une
signature encore valide reste explicitement dite, avec la portée des preuves acquises. » Seuls ces deux passages
changent ; la revue de sécurité qui l'a motivé : `openinterests-reviews/57-beta-mainnet-cadrage/trading/REVUE-SECURITE-FABLE-2026-11-18.md`
(I2).*

*Amendement 3.5 du 2026-11-19, **à ratifier par Vincent** — ses décisions du jour, écrites avec ses mots ; le détail
est au §1 quater. **Les deux modes de compte, standard et unifié, restent servis, comme le §8 le dit** : l'exclusion
des comptes standard à l'ouverture, acceptée le 2026-11-18 dans un lot de propositions, est retirée ; l'application ne
change aucun mode de compte. Renew toujours visible ; tous les ordres ouverts du compte affichés, ceux passés sur
Hyperliquid compris ; la ligne « Orders, fills, protections, alerts · Immediate » retirée ; les protections acceptées
par Hyperliquid restent actives en l'absence de l'utilisateur, sans garantie de fermeture complète (§6.7) ; le type de
la Target, au marché, décidé le 2026-11-17, raccordé aux §2 et §6.3. Le §13 dit ce qui est désormais observé, et ses
limites. **Aucune acceptation des risques Mainnet.***

*Amendement 3.6 du 2026-11-20, **RATIFIÉ par Vincent le 2026-11-20** à la tête `2b9b2370` (« Je ratifie l'amendement
3.6 sur 2b9b2370 ») — ce qui doit être observé avant l'ouverture, allégé à sa
demande (« est-ce qu'on a besoin de tout ça pour mettre en ligne ? », puis « ok rédige l'amendement avec ces
allègements ») ; le détail est au §1 quinquies. Quatre critères du §11 sont allégés (signature, charge, ordres,
reprise) et un environnement change à l'ouverture (Testnet) ; chaque allègement devient une ligne du fichier des
risques. **Restent entiers** : la révision R7 du contrat de capital, la campagne complète de mutations et la revue
indépendante sur le commit candidat, son propre trade Mainnet, l'acceptation des risques et le GO d'ouverture.
**Aucune acceptation des risques Mainnet.***

*Amendement 3.7 du 2026-11-24, **à ratifier par Vincent** à une tête nommée — la page d'accueil sur le domaine nu,
l'app sur `app.`, **aucun mot de passe devant l'app Mainnet, à aucun moment** ; le détail est au §1 sexies. Il change
les §0, §2, §9.1 et §12 là où ils disaient le contraire. **Restent entiers** : le contrat de capital, le seuil de cinq
secondes des sorties, les conditions du §11, les deux GO (essai privé, puis ouverture), l'arrêt de Testnet à
l'ouverture. Il n'autorise ni déploiement, ni enregistrement DNS, ni publication, ni ouverture.*

*Révision datée du 2026-12-21 (repérage, story 7.4 « Every user gets spotting ») — **la barrière « Aucune notification
aux utilisateurs » du §2 est levée**, par la décision de Vincent du 2026-12-16 : « tu peux supprimer cette barrière »
(epic-spotting-notifications, Notes). Chaque compte relie son propre chat Telegram par le bot existant
(`OI_TG_TOKEN_AGENT`, aucun nouveau secret) depuis sa page Notifications, ouverte à chaque compte, et ne reçoit que les
alertes de sa propre watchlist ; écrans validés par Vincent le 2026-12-16 (dossier `95-spotting-notifications`). Les
autres notifications du §2 (idées, vie du trade) ne changent pas. Rien d'autre ne change.*

*Rédigée par Fable. Elle **remplace** la révision 2 (lisible dans
l'historique Git de ce fichier), dont elle garde les parcours, les stratégies, l'adresse publique et les portes, et
dont elle change l'architecture, la signature, les ordres, la capacité et le budget. Sources : l'étude
`openinterests-reviews/57-beta-mainnet-cadrage/v8/ETUDE-PARCOURS-STANDARD.md` (sept passes Codex, 4/5), la faisabilité
exécutée le 2026-11-16 sur Testnet (`…/faisabilite/BILAN-FINAL.md`, dix-neuf rapports dans `…/faisabilite/reports/`),
les relevés du code (`…/v7/`). Base : `main` `79695ab2`. Autorité de livraison : `docs/LIVRAISON.md`. Code, commits et
textes d'interface en anglais.*

**Ratifié, ce mandat, complément 3.1 compris, autorise la construction des deux chantiers du §10. Il n'autorise jamais à lui seul : un ordre Mainnet, un essai signé, un achat, un changement de `deploy/`, une
révision du contrat de capital, l'ouverture de l'adresse au public. Chacun garde sa porte (§12).**

Six mots, dits une fois. **Compte** : une adresse Hyperliquid ; pour l'application, une donnée. **Wallet principal** :
le wallet de l'utilisateur ; il prouve l'adresse et approuve l'agent, rien d'autre. **Clé d'agent** : la clé qui signe
les ordres ; elle naît et reste dans le navigateur de l'utilisateur ; Hyperliquid ne lui permet ni retrait ni
transfert vers une autre adresse. **Signataire** : la petite page, dans une origine distincte de celle de l'application,
qui garde cette clé et signe. **Protections de position** : le stop et la prise de profit de Hyperliquid liés à la
position, sans quantité propre — ils suivent sa taille. **Automatisme** : une opération que notre code déciderait et
signerait sans l'utilisateur ; ce mandat n'en construit aucun.

## 0 · Le résultat visé

Une personne ouvre l'app et arrive sur Markets, sans connexion (amendement 3.2) ; le domaine nu présente le produit et
mène à l'app (amendement 3.7). Elle
ouvre une idée sur la page de l'actif, connecte le wallet qu'elle possède déjà, active le trading une fois, retrouve la même
idée, confirme : **son navigateur signe, Hyperliquid tient l'ordre et ses protections, nos pages en montrent l'état et
la laissent gérer le trade jusqu'à sa clôture** — modifier les protections, réduire, fermer, modifier ou annuler un
ordre, avec les contrôles de risque d'aujourd'hui. Notre serveur prépare, contrôle, relaie et affiche ; il ne tient
aucune clé et ne décide rien en son absence. La bêta sert à valider la demande avant de décider de poursuivre.

## 1 · Les décisions de Vincent, et où elles sont tenues

| Décision | Où |
|---|---|
| *(2026-11-12)* Bêta Mainnet pour valider la demande ; Testnet pour les vérifications internes ; le wallet que la personne possède déjà ; mode unifié inclus ; analytics reportée ; l'acceptation du risque Mainnet est une décision explicite avant l'ouverture | §0, §8, §12 |
| *(2026-11-13)* Une stratégie appartient à un utilisateur, Vincent par défaut ; *(2026-11-15)* le champ propriétaire actuel n'est pas une identité | §4.4 |
| *(2026-11-16, complément 3.1)* **Parité fonctionnelle avec le produit actuel** : aucun retrait de fonctionnalité sans raison explicitée et validée par lui | §2 |
| *(2026-11-16, complément 3.1)* La création, la duplication, la modification et l'activation de stratégies personnelles sont dans la bêta, avec le Builder existant ; privées par défaut ; leur propriétaire peut les rendre publiques : les autres les consultent, les suivent et les dupliquent ; les notifications personnelles restent reportées | §4.4 |
| *(2026-11-14 et 15)* Strategies pour découvrir, Asset pour examiner et confirmer ; « Copy trade » ; retour sur la même idée | §3 |
| *(2026-11-16)* « Je ne retiens pas comme direction durable une copie complète de l'application par compte » ; deux chantiers ; données et calculs mutualisés | §4, §10 |
| *(2026-11-16)* « Je ne retiens pas par défaut un serveur qui continue à trader en l'absence de l'utilisateur » ; le parcours standard complet ; aucune fonction de gestion manuelle retirée | §0, §6 |
| *(2026-11-16)* Ni clé principale reçue, ni clé d'agent exportable gardée sur notre VPS | §5 |
| *(2026-11-16)* Optimiser l'expérience de base — références : l'app de Hyperliquid, Fomo, pump.fun —, pas les cas rares ; une activation, puis plus aucune signature demandée | §5, §6 |
| *(2026-11-16)* « Je retiens 180 jours pour l'agent nommé, avec expiration et révocation accessibles dans le parcours » | §5 |
| *(2026-11-16)* Pendant qu'une limite n'est remplie qu'en partie : « Move stop » et « Reduce » sont refusés et reviennent une fois le reste annulé | §6.3 |
| *(2026-11-16)* Le wallet existant d'abord ; l'inscription et la création d'un wallet avec Privy ensuite | §2, §5 |
| *(2026-11-16)* Le domaine ouvre Strategies › Ideas sans connexion ni vitrine ; le nom se choisit avant la configuration finale ; aucun achat ni ouverture sans son accord | §9.1, §12 |
| *(2026-11-16)* L'organisation cible du code, par migration des composants touchés ; découpage laissé au builder | §10.3 |
| *(2026-11-16, UX-B1)* « On arrive sur la page market avec les colonnes » — Markets, pas Strategies › Ideas | §0, §3, §9.1, §1 bis |
| *(2026-11-16, UX-B1)* Les 14 décisions de la première itération : « OK, c'est bon, je valide » ; dont aucun quota visible et l'aide de la limite réduite à une ligne | §1 bis |
| *(2026-11-16)* « ok pour wagmi » : notre propre fenêtre de connexion, les wallets du navigateur ; WalletConnect et Privy restent hors de la bêta | §2, §5, §1 bis |
| *(2026-11-24)* La page d'accueil sur le domaine nu, l'app sur `app.` ; « il ne doit jamais y avoir de mot de passe pour accéder à l'app mainnet » ; la page publique avant le GO d'ouverture, indexable à l'ouverture, l'app hors index ; mentions légales et restrictions d'accès à résoudre séparément, avant l'ouverture | §1 sexies, §9.1, §12 |

## 1 sexies · Amendement 3.7 (2026-11-24) — la page d'accueil, `app.`, aucun mot de passe

**Les mots de Vincent (2026-11-24).** « Amendement du mandat : favorable, pour permettre l'accueil et le sous-domaine
app. » ; « Indexation : favorable à l'ouverture, avec l'app hors index. » ; « Mentions légales et restrictions
d'accès : sujet à résoudre séparément, avant l'ouverture. » ; « La page peut etre publique avant le GO d'ouverture de
la beta mainnet. » ; « il ne doit jamais y avoir de mot de passe pour accéder à l'app mainnet ». Et, en confiant
l'intégration : « présentation sur `openinterests.trade`, application sur `app.openinterests.trade` ; présentation
publiable avant l'ouverture du trading ; aucun mot de passe devant l'app Mainnet, avant l'ouverture comprise ;
présentation hors index avant l'ouverture, indexable à l'ouverture ; app toujours hors index ». Conception de la page
close : `openinterests-reviews/70-page-presentation/` (version 4, `4ba9b54`).

**Ce que l'amendement remplace.**

| Passage | Avant | Après |
|---|---|---|
| §9.1, « Ce que l'adresse ouvre » | « Le domaine principal, sans chemin, ouvre Markets […] pas de page vitrine, pas de page d'accueil » | Le domaine nu sert la page d'accueil et sa sous-page « Beta & risks » — fichiers statiques (`web/landing/`), sans connexion, sans cookie, sans script de l'app ; tout autre chemin redirige (301) vers le même chemin sur `app.`, si bien que les liens directs déjà donnés restent utilisables. L'app est servie sur `app.` ; son entrée reste Markets, lisible sans connexion |
| §9.1, « La connexion » | « Un seul hôte canonique : le domaine nu ; `www` y redirige et ne sert rien » | L'hôte canonique de l'app est `app.` : le message de connexion, le cookie de session et le contrôle d'origine portent ce nom (`OI_PUBLIC_ORIGIN`, un seul réglage). Le domaine nu ne sert que l'accueil ; `www` y redirige |
| §9.1, « HTTPS » | « Pointer le nom n'est donc pas ouvrir : la porte reste fermée (mot de passe, comme aujourd'hui) jusqu'au GO d'ouverture » | **Aucun mot de passe devant l'app Mainnet, à aucun moment.** Ce qui ferme le trading avant l'ouverture est le GO, lu par le code à chaque entrée (`docs/machine/MAINNET-GO.md` : « Trading is not open. ») ; les sorties ne sont jamais refusées. Le mot de passe de Testnet n'est pas concerné |
| §9.1, tableau, « Où vit l'app sous ce nom » | « Sur le domaine nu, puisqu'il n'y a pas de vitrine ; aucun sous-domaine `app.` » | Sur `app.` |
| §9.1, indexation | Les pages restent hors des moteurs pendant la bêta | L'app reste hors index (l'en-tête `noindex` de chacun de ses hôtes). La page d'accueil et sa sous-page portent `noindex` dans leurs fichiers jusqu'à l'ouverture ; le commit de l'ouverture le retire, et `deploy/mainnet-env.sh landing <sha>` le met en place sans toucher la version qualifiée |
| §2, ce qui n'entre pas dans la bêta | « un site vitrine et le référencement » | Une page d'accueil entre dans la bêta ; elle ne promet aucune capacité absente de l'app |

**Ce que l'amendement ajoute.**
1. **La page peut être publique avant le GO d'ouverture**, `noindex` jusqu'à l'ouverture, « Open app » actif, avec le
   texte de l'ouverture (Vincent, 2026-11-24 : « supprime Trading opens soon, on assume que la beta est déjà live » ;
   « supprime le tag example » ; « ne mets pas ce genre de petite phrase explicative » ; « une raison plus réaliste ») :
   « Public beta » sans petite phrase grise (« supprime cette petite phrase grise. Dis juste que la beta est live » ;
   « ne jamais utiliser ce genre de petite phrase, sauf contre-argument fort ou raison valable » ; « Beta is live. Ça ne
   se dit pas trop » : le terme établi, « public beta »), un bureau d'exemple
   sans étiquette ni légende, ses raisons celles de la carte d'idée (la lecture et ses mesures, puis le déclencheur). La rendre publique n'ouvre pas le trading : l'essai privé et
   l'ouverture gardent chacun leur GO (§12), et l'absence de mot de passe n'élargit ni l'un ni l'autre. Ce que cela
   implique, dit : entre le moment où les noms pointent et le GO d'ouverture, la page annonce une bêta ouverte quand
   l'app répond encore « Trading is not open. ».
2. **Le signataire garde son origine** (`sign.`) : personne n'a à refaire « Enable trading » ; la règle qui dit quelle
   page peut l'encadrer suit `OI_PUBLIC_ORIGIN` d'elle-même.
3. **Le GO nomme l'origine finale**, `https://app.openinterests.trade` (`docs/machine/MAINNET-GO.md`).
4. **Les mentions légales et les restrictions d'accès** se résolvent séparément, avant l'ouverture ; la page n'en
   affirme aucune d'ici là.

**Ce que le mot de passe protégeait d'autre que le trading, et ce qui le remplace** (relevé dans le code le
2026-11-24, `main` `9b67bc37`). Le mot de passe bornait l'audience aux personnes invitées ; ces mécanismes
comptaient sur cette borne.
- **Le processeur, sous une charge anonyme.** Le rendu d'une page d'actif coûte environ 0,7 s de calcul, pour chaque
  visiteur, sans réutiliser le rendu d'un autre, plus sa compression ; le service n'a qu'un processus Python et la
  machine qu'un processeur. Aucune sortie d'un compte de la bêta ne prend le verrou de ce rendu, mais le calcul se
  partage : **mesuré par Fable le 2026-11-24** (pile locale, relais doublé aux temps de Testnet), sans visiteur Close
  2,06 s et Cancel 3,84 s ; à une page anonyme par seconde 2,86 s et 5,01 s (le seuil de cinq secondes dépassé) ; à
  deux, 5,11 s et 10,37 s ; à huit, le parcours n'atteint plus ses sorties. Ce qui le remplace, exigé avant que les
  noms pointent : un seul rendu de page d'actif à la fois, ces rendus bornés à un quart du temps, leurs octets gardés
  cinq secondes sur une clé réduite à ce que le rendu lit, une file d'attente bornée puis « Busy », une compression
  unique (#1523, fusionnée le 2026-11-24, `8c3565aa`) — mesuré avec des pages toutes différentes et un cache vide
  (Fable, tête finale de la correction `1626ddc1`, pile locale, rendu simulé à 0,7 s, dix essais par case, fichiers
  bruts dans le dépôt des revues, `70-fable-convergence/rendus-anonymes/raw-1626ddc1/`), Close puis Cancel en médiane
  et au 95e centile : sans visiteur 2,10/2,21 s et 3,90/3,98 s ; à huit pages différentes par seconde 2,13/2,34 s et
  3,96/4,20 s ; à huit fois la même page 2,10/2,23 s et 3,87/4,15 s ; le chiffre hébergé vient du parcours Testnet.
  Ce que cela coûte : les pages d'actif refusées (« Busy ») au-delà de cette part, jamais les sorties ; d'où **un
  plafond par adresse IP des pages d'actif qui demandent un rendu** (#1521 : dix d'affilée puis un toutes les dix
  secondes ; une page servie de ses octets gardés ne compte pas), pour qu'une seule adresse ne prenne pas toute la
  part des autres.
- **La connexion.** Les défis de connexion en attente sont plafonnés pour toute la machine (10 000 pour cinq minutes) :
  un seul client qui en demande une trentaine par seconde bloque toutes les connexions ; une session s'ouvre avec
  n'importe quelle clé neuve, sans plafond. Le code le disait : « a limit per client is a condition of the opening, at
  the public door ». Ce qui le remplace, exigé avant que les noms pointent : une limite par adresse IP des quatre appels
  de connexion et un plafond de sessions ouvertes par adresse IP, l'adresse lue du relais local seulement (#1521 :
  30 appels par cinq minutes, soit dix connexions de suite ; 30 sessions ouvertes par heure et 200 vivantes par
  adresse, au-delà une connexion neuve refusée, jamais une session existante fermée ; une session jamais utilisée
  finit après 24 h). Ce qui reste : un réseau de nombreuses adresses n'est pas borné en tout ; les sessions gardent
  une empreinte de l'adresse du client, une donnée personnelle.
- **Les profileurs** (`profile=1`) d'une page d'actif, ouverts à tous : honorés seulement pour une requête venue de la
  machine elle-même, jamais d'une requête passée par le relais public (la garantie, dans l'app : la page d'actif avec le
  rendu ci-dessus, #1523 ; la vue d'un compte et les prix proposés, ses deux voisins encore ouverts, #1526 — une règle,
  `account.limits.from_machine`) ;
  Caddy le refuse aussi en premier filtre (`deploy/mainnet/mainnet.caddy`), contournable par une requête mal formée
  (`…&profile=1&x=;` passe, observé avec Caddy 2.8.4 le 2026-11-24).
- **Les lectures avant l'essai** : sans interrupteur de trading, les lectures d'un visiteur sont comptées mais non
  plafonnées ; dès que l'interrupteur existe (essai privé, ouverture), elles tombent dans la classe plafonnée des
  visiteurs. Sans enjeu de capital avant l'essai ; une limite dite, pas un changement.
- **L'exposition avant la qualification** : sans mot de passe, l'app est publique dès que ses noms pointent sur la
  machine. **Les noms (domaine nu et `app.`) ne pointent qu'une fois ces remplacements dans le candidat
  qualifié** — la limite de connexion, le rendu borné des pages d'actif, son plafond par adresse et la garde du
  profileur, prouvés —, ou
  acceptés tels quels par Vincent.

**Ce que l'amendement ne change pas.** Le contrat de capital, le seuil de cinq secondes des sorties, les conditions du
§11, les deux GO, l'arrêt de Testnet à l'ouverture. Le mot « Mainnet » n'apparaît pas sur la page (règle du
2026-10-19). Le bureau d'exemple ne montre que ce que l'app montre : les trois stratégies de départ à leur unité
(Short build-up · Breakdown en 4H, Volume spike · Breakout en Daily), la raison comme la carte d'idée la dit (la
lecture et ses mesures, puis le déclencheur), aucun temps relatif ; sans étiquette ni légende (Vincent, 2026-11-24).

## 1 quinquies · Amendement 3.6 (2026-11-20)

Décision de Vincent du 2026-11-20, sur la question « est-ce qu'on a besoin de tout ça pour mettre en ligne ? » et la
recommandation qui y répondait : « ok rédige l'amendement avec ces allègements ». Chaque point remplace, pour
l'ouverture, le passage du §11 qu'il nomme ; ce qui n'y est pas repris reste exigé après l'ouverture, avant d'aller
au-delà de ce que le point prouve. **Chaque allègement est une ligne du fichier des risques**
(`57-beta-mainnet-cadrage/RISQUES-A-ACCEPTER-MAINNET.md`), à accepter ou non par Vincent avec les autres ; aucun n'est
accepté par cet amendement.

1. **Signature (§11.2) : Chrome seul à l'ouverture.** Les essais du signataire du produit, sur les vrais noms en
   HTTPS, sont faits sur Chrome, sur ordinateur — l'appareil de préférence de la bêta. Firefox et Safari ne sont pas
   bloqués : la navigation, Markets, les pages d'actif et Portfolio y sont servis, mais leur trading signé n'est pas
   prouvé à l'ouverture. Ce qui peut y manquer : un wallet de navigateur (MetaMask n'existe pas pour Safari sur
   ordinateur), et la clé d'agent du signataire, dont le stockage est plus cloisonné et peut être effacé par Safari
   après quelques jours sans visite — une signature qui échoue, ou « Enable trading » à refaire. Aucun capital n'en
   dépend : chaque action est vérifiée par le serveur, une interruption laisse les protections posées (§6.6). Les
   essais sur Firefox et Safari suivent l'ouverture.
2. **Charge (§11.4) : au nombre de comptes de la bêta.** L'essai est fait sur une machine de la taille du VPS (le même
   passage sur la machine de développement que la campagne de mutations), avec **trente comptes** — le nombre déjà joué
   sur le banc — au lieu de cent, la passe horaire avec trente comptes et cinq stratégies actives chacun. **Les seuils
   sont inchangés**, cinq secondes comprises ; leur état, celui de la mesure, sans assouplissement. Au-delà de trente
   comptes actifs, une nouvelle charge avant d'aller plus loin : le nombre de comptes actifs est relevé par
   l'exploitation (§9.3).
3. **Ordres (§11.5) : la campagne d'essais signés réduite à l'essentiel**, sur Testnet, sur le code du produit, dans le
   GO borné du 2026-11-18 : l'entrée immédiate et ses protections ; une limite, ses protections, son annulation ; les
   gestes de gestion (déplacer le stop, la Target, réduire, modifier un ordre) ; la clôture ; une interruption par
   geste, navigateur fermé ; une réponse perdue. Le reste du §11.5 — chaque geste interrompu à chaque étape, le carnet
   mince, deux déplacements successifs du stop — suit l'ouverture.
4. **Reprise après incident (§11.7) : le redémarrage, et une sauvegarde prouvée.** Redémarrage du service puis de la
   machine : réservations, séquences et arrêt des entrées relus, rien de doublé ; une sauvegarde récente constatée,
   lisible. La restauration chronométrée sur une machine vide et le délai de l'alerte externe suivent l'ouverture. Ce
   qui reste vrai pendant ce temps : les stops et les Targets acceptés vivent chez Hyperliquid et s'exécutent serveur
   arrêté (§6.7, §9.3) ; une panne longue de la machine rend la reprise plus lente, sans laisser une position sans ses
   protections acceptées.
5. **Testnet arrêté à l'ouverture de Mainnet** (§9.2 ; #1443). La copie Testnet et la bêta lisent Hyperliquid Mainnet
   depuis la même adresse IP, sous un même plafond de lectures : plutôt que construire un seul budget de lectures
   partagé entre les deux (#1443), **la copie Testnet publique est arrêtée à l'ouverture**, jusqu'à ce que ce budget
   partagé existe ou qu'elle ait sa propre adresse. Une livraison est alors prouvée par ses tests, ses parcours et la
   relecture du produit servi, sans passage sur Testnet. Ce choix touche `deploy/` : ratifié avec son changement.

**Restent entiers** : la révision R7 du contrat de capital (§12) ; la campagne complète de mutations et la revue
indépendante sur le commit candidat (§11.8, `docs/LIVRAISON.md`) ; les preuves Mainnet du §11.9, dont son propre trade
par la page publique ; l'acceptation des risques ligne par ligne ; le GO d'ouverture nommant le commit et le nom.

Rien de ce paragraphe n'autorise un essai signé hors du GO borné, un ordre Mainnet, un changement de `deploy/` ni une
ouverture : ils gardent leur GO distinct.

## 1 quater · Amendement 3.5 (2026-11-19)

Décisions de Vincent du 2026-11-19. Chaque point remplace le passage qu'il nomme ; là où un passage plus bas dit autre
chose, ce paragraphe prévaut. Vincent : « Je retiens Renew toujours visible, l'affichage de tous les ordres ouverts du
compte, y compris ceux passés sur Hyperliquid, et le retrait de la ligne "Orders, fills, protections, alerts ·
Immediate". Actualise le mandat avec les observations acquises et leurs limites, ainsi que le raccord sur les comptes
unifiés seulement. »

1. **Les deux modes de compte restent servis** (§8, §11.3). Vincent : « Pour un utilisateur ayant déjà un compte
   Hyperliquid standard, pourquoi imposer le passage en mode unifié ? […] Le mandat prévoit encore les deux modes […] Je
   privilégie la compatibilité avec le compte existant, sauf raison valable démontrée. Ne change aucun mode de compte
   automatiquement. » **Le raccord.** « Comptes unifiés seulement à l'ouverture » venait de la proposition
   « accélérer » du coordinateur, le 2026-11-18 : elle appelait « le mode standard » le lot L7 du plan du trading,
   prévu pour adapter le produit au mode unifié et vérifier les deux modes (`trading/PLAN.md`, poste « Mode unifié »
   et lot L7), et proposait de le reporter après l'ouverture, les comptes standard exclus jusque-là ; Vincent a
   accepté l'ensemble des propositions (« ok j'accept tout sauf le report de la réorganisation du code »). Ce mandat n'a jamais été amendé en ce sens, et le code n'a jamais construit l'exclusion. Aucune raison
   technique ne la porte : la marge libre du chemin signé se lit déjà selon le mode (§8). **Cette exclusion est
   retirée** ; l'application ne change le mode d'aucun compte, celui de Vincent compris, qui est en mode standard. Ce
   qui reste à faire et à prouver est au §8.
2. **« Renew » toujours visible** (§5, « Expiration et révocation dans le parcours » ; maquette 12 de UX-B1). Settings
   montre « Trading · Enabled until … » et « Renew » tant que le trading est activé, pas seulement à l'approche de la
   fin ; « Renew » refait « Enable trading ». Remplace « à son approche, « Enable trading » la renouvelle ».
3. **Tous les ordres ouverts du compte sont affichés**, y compris ceux passés directement sur Hyperliquid (§3
   parcours 6, §6.5) : Portfolio et la liste des positions les montrent tels que Hyperliquid les liste. Ce que l'écran
   dit de leur protection reste la règle du §6.5 : sans lien relu, « protection non confirmée », jamais « Protected ».
4. **La ligne « Orders, fills, protections, alerts · Immediate » de Notifications est retirée** à la bascule du
   Testnet : sans négociant, aucun message de remplissage n'est plus envoyé (§6.7, dernière ligne), et la ligne
   deviendrait fausse (décision 13 de `BASCULE-TESTNET.md`).
5. **Les protections acceptées par Hyperliquid restent actives en l'absence de l'utilisateur** (§6.7, §7). Le stop et
   la Target de la position restent tenus par Hyperliquid et s'exécutent à leur déclenchement, selon leurs conditions,
   page fermée et serveur arrêté compris — sans garantie de fermeture complète : un stop déclenché sort au marché et
   peut ne pas tout sortir dans un carnet mince (§6.3, cas 4) ; une Target attachée à une limite n'est active qu'au
   remplissage complet (cas 1). Ce que l'on perd, ce sont **les actions correctives que notre serveur faisait seul** : le
   retrait d'une limite, la fermeture d'urgence, la réparation d'une protection, la fermeture préventive. Le §6.7 est
   corrigé en ce sens ; rien d'autre n'y change.
6. **Le §13 est mis à jour** avec ce qui est observé depuis le 2026-11-16 — la première porte d'essais signés, les
   scènes L1 à L4, les délais mesurés, la revue de sécurité — et les limites de chaque observation. La phrase du §5
   « établi pour un ordre seulement » rejoint l'observation S6 (une signature d'annulation, de modification ou de levier
   refusée après son échéance) que l'amendement 3.4 citait déjà.
7. **Le type de la Target, raccordé** (§2, §6.3, §6.7). Il était décidé depuis le 2026-11-17 sans que le mandat le
   dise : après la première porte d'essais, Vincent a répondu « Ok go » à la recommandation « la Target au marché pour
   la bêta » (`porte-essais-signes/BILAN.md` §7). La Target est une prise de profit tenue par Hyperliquid, au marché ;
   la Target à cours limité n'est pas construite, et sa comparaison n'est plus requise. Ce choix fonctionnel n'accepte
   pas ses conséquences pour du capital réel (frais de preneur, glissement), qui restent au fichier des risques.
8. **Aucune acceptation des risques Mainnet.** Vincent : « Aucune acceptation des risques Mainnet à ce stade. » Le
   fichier des risques (`57-beta-mainnet-cadrage/RISQUES-A-ACCEPTER-MAINNET.md`) reste à décider, ligne par ligne ; la
   porte « Acceptation du risque Mainnet » du §12 est inchangée.

Rien de ce paragraphe n'autorise un essai signé, un ordre Mainnet, un changement de `deploy/` ni une ouverture : ils
gardent leur GO distinct.

## 1 ter · Amendement 3.3 (2026-11-17)

Décisions de Vincent du 2026-11-17. Chaque point remplace le passage qu'il nomme ; là où un passage plus bas dit autre
chose, ce paragraphe prévaut.

1. **Toute stratégie enregistrée est publique** (§4.4, complément 3.1 ; remplace « privées par défaut, publiables »).
   Vincent : « pour cette bêta, toute stratégie enregistrée est publique. Aucun mode privé à ce stade. Une seule
   bibliothèque rassemble les stratégies. Chaque utilisateur peut les consulter, les dupliquer et les suivre
   explicitement ; une création ne déclenche aucun suivi automatique. Seul le propriétaire peut modifier et gérer sa
   stratégie. Les stratégies actives produisent leurs idées selon les règles existantes. Les modifications non
   enregistrées ne sont pas publiées. Les données personnelles du compte restent isolées. » Le parcours Private /
   Publish / Unpublish est retiré, et avec lui le retrait par l'exploitant d'une publication. Un brouillon (modification
   non enregistrée) reste visible de son seul propriétaire.
2. **Le suivi est toujours explicite.** La publication ou la création d'une stratégie par un utilisateur n'entraîne
   aucun suivi automatique ; un compte qui n'a jamais choisi ne suit rien (la revue de sécurité de #1368 l'a déjà mis
   en place).
3. **`wagmi` reste le choix ratifié** (§1 bis point 5). Vincent : « L'essai avec les wallets vérifie la compatibilité ;
   un remplacement demande un avantage concret, au-delà du nombre de dépendances. »
4. **Les lectures.** Vincent : « mesure pics et charge avant de fixer les plafonds. Binance comme source externe fixe
   convient si les mesures Hyperliquid, les colonnes et leur provenance sont préservées. » La passe des faits lit
   Binance comme seule source externe fixe ; aucun plafond de lectures des pages n'est fixé avant la mesure des pics
   (comptage des pages, #1369) et la charge simulée.
5. **Les pages de compte par session** (Portfolio, Settings, Journal, Notifications pour tout compte) : déjà promises
   par la parité (§2). Séquencement confirmé par Vincent : Settings et Notifications d'abord ; Portfolio et le Journal,
   rendus pour une adresse et partagés avec le profil public (§1 bis point 2, compté une seule fois), après le
   rapprochement du journal (§4.3).
6. **La charge simulée** tourne sur la machine éphémère dans son enveloppe existante (`docs/DEVBOX.md`), avec une copie
   des données de marché du VPS sans aucune donnée de compte.
7. **Le budget**, réconcilié le 2026-11-17 : réalisé ≈ 6 590 lignes, reste ≈ 9 350 – 16 020, total ≈ 15 940 – 22 610,
   sans recompter le profil public. Vincent : « Aucun retrait de fonctionnalité ou de preuve pour rentrer dans l'ancienne
   enveloppe. » L'arrêt du §10.2 reste le 104e jour après le premier commit (2026-11-16), soit le 2027-02-28.

Rien de ce paragraphe n'autorise un essai signé, un ordre Mainnet ni une ouverture : ils gardent leur GO distinct.

## 1 bis · Amendement 3.2 (UX-B1, 2026-11-16)

Chaque point remplace le passage qu'il nomme ; là où un passage plus bas dit autre chose, ce paragraphe prévaut.

1. **L'arrivée** (§0, §3 parcours 1, §9.1). Vincent : « N'arrive pas sur un market. On arrive sur la page market avec
   les colonnes. » Le domaine nu ouvre **Markets**, la liste en colonnes, sans connexion ; Strategies › Ideas reste à
   un geste dans la navigation, « All » par défaut pour un visiteur, « Followed » pour un compte.
2. **Sans session, pas d'onglet Portfolio** (§3 parcours 1). Un profil ouvert par son adresse, sans session, se lit
   en lecture seule sur le modèle de pump.fun : adresse, valeur du compte et sa courbe, P&L réalisé et latent,
   positions ouvertes et trades fermés, stratégies publiées ; jamais stratégies privées, préparations, Profil, état de
   la clé ; ses gestes demandent « Connect ». Lu par le navigateur chez Hyperliquid (§4.3), comme l'état vivant d'un
   compte. **Budget : 300 – 600 lignes de plus** au chantier 2.
3. **L'aide d'une limite** (§6.3, « Ce qui n'est pas couvert, et reste nommé à l'écran avant l'envoi d'une limite »).
   Une seule ligne, derrière le ⓘ de la ligne Order : le cas 2, un reste rempli après que le stop a fermé la
   position n'a pas de stop. Les cas 1 et 5 se lisent dans le ticket (« Good till cancelled ») ou ne s'affichent pas ;
   le cas 4 vaut pour tout stop et n'est pas affiché, comme aujourd'hui ; le cas 3 se tranche à la première porte
   d'essais. Les cinq cas restent vrais et restent prouvés au §11 : seul ce que l'écran en dit change.
4. **Aucun quota visible** (§4.4, §11.4, et les mentions du quota au §3). Vincent : « pas de quota en tout cas, pas
   pour l'instant ». Les quotas de stratégies possédées et actives deviennent **un plafond technique silencieux**, haut,
   fixé sur la mesure du §11.4, protection de la machine et non règle produit ; atteint, un toast au moment d'activer.
   Suivre une stratégie n'a jamais de limite.
5. **La connexion** (§2, §5). Vincent : « ok pour wagmi ». Notre propre fenêtre « Connect », construite au design
   system (`docs/DESIGN-SYSTEM.md`, ratifié le 2026-11-16), liste les wallets que le navigateur annonce ; WalletConnect
   et Privy restent hors de la bêta, comme le §2 le disait déjà.
6. **Les erreurs et les états de reprise** (§6.5, §6.6). Un événement s'annonce par un toast ; un état qui dure et
   contraint encore — une position sans stop, une issue d'ordre en cours de confirmation avec les entrées en pause — reste
   dans le bandeau d'alerte en haut de page, avec sa seule action (design system, règles 7 et 8). Les garanties des
   §6.5 et §6.6 ne changent pas : seul leur affichage change ; « UNKNOWN n'est jamais FLAT » côté serveur.

## 2 · La parité avec le produit actuel, et ses écarts

**La règle** (Vincent, 2026-11-16). Tout ce que le produit d'aujourd'hui permet, la bêta le permet à chaque
utilisateur. Un retrait n'existe que s'il est dans le tableau ci-dessous, avec sa raison et la décision de Vincent ;
un retrait qui n'y est pas est un défaut. **UX-B1 porte un inventaire de parité** : chaque écran validé, comparé
élément par élément à sa maquette ; toute différence y est nommée.

| Écart avec le produit actuel | Raison | Statut |
|---|---|---|
| **Aucun automatisme de notre serveur** : il ne retire plus un ordre limite quand son idée se termine, que sa validité passe ou que le prix a touché la Target avant le remplissage ; il ne répare plus une protection, ne referme plus d'urgence | Il faudrait une clé chez nous qui trade en l'absence de l'utilisateur | **Décidé** par Vincent le 2026-11-16 ; ce que l'on y perd est au §6.7 |
| Aucune notification aux utilisateurs — idées, vie du trade | Un canal par utilisateur est un chantier à part | **Décidé** le 2026-11-16 : « les notifications personnelles restent reportées » ; **levé pour les alertes de watchlist** le 2026-12-21 (révision datée en tête, Vincent le 2026-12-16 : « tu peux supprimer cette barrière ») |
| Pendant qu'une limite n'est remplie qu'en partie : « Move stop » et « Reduce » refusés jusqu'à la fin de l'entrée | Le cas le plus rare et le plus coûteux à tenir vrai sans serveur | **Décidé** le 2026-11-16 |
| Les utilisateurs de la bêta ne tradent pas sur Testnet | Bêta Mainnet ; Testnet pour les vérifications internes | **Décidé** le 2026-11-12 |
| « Enable trading » à refaire au bout de 180 jours | Le maximum de Hyperliquid pour un agent nommé | **Décidé** le 2026-11-16 |
| La Target sort au marché au lieu de reposer en limite au carnet | Une vente en limite ordinaire sans position est refusée par Hyperliquid (essai du 2026-11-12), et la poser après le remplissage demanderait un automatisme. **Cela n'écarte pas la prise de profit à cours limité que Hyperliquid propose**, jamais essayée ici | ~~À décider après la première porte d'essais~~ — **Décidé par Vincent le 2026-11-17** après cette porte, où la prise de profit à cours limité n'a pas été observée (S3) : « Ok go » sur la recommandation « la Target au marché pour la bêta » (`porte-essais-signes/BILAN.md` §7) ; la Target à cours limité n'est pas construite (raccord de l'amendement 3.5). Ses conséquences pour du capital réel — frais de preneur, glissement — restent au fichier des risques, à décider |
| Sur une limite remplie en partie, la Target n'est pas active tant que l'ordre est incomplet (aujourd'hui le négociant l'agrandit à chaque remplissage) | Une Target posée sans position pourrait emporter le stop avant le premier remplissage (§6.3) | **À valider.** Recommandé : l'exception, jusqu'au résultat des essais du §6.3 |
| Plus de fermeture préventive quand la liquidation passe avant le stop après le remplissage | Automatisme ; le contrôle reste fait avant l'envoi, en marge isolée | **À valider.** Recommandé : l'exception |
| Page fermée, le journal d'un trade est rapproché à l'heure, pas à l'instant | Conséquence de l'absence de négociant ; page ouverte, il est immédiat | **À valider.** Recommandé : l'exception |
| Un nombre borné de stratégies par compte, et de stratégies actives | La passe horaire a un délai ; rien de tel n'existe aujourd'hui | **À valider.** Recommandé : l'exception, les nombres étant arrêtés sur la mesure (§4.4) |
| « Move target » refusé pendant un remplissage partiel — écrit dans la révision 3 par extension, sans décision de Vincent | Aucune : modifier une Target attachée encore en attente est accepté par Hyperliquid (essai du 2026-11-16) | **Corrigé par ce complément : la parité.** « Move target » reste offert (§6.3) |

**Ne sont pas des retraits** : les stratégies composées de l'ancien Builder, leur scan, leurs enregistrements observés,
leurs recommandations approuvées dans Telegram, l'entrée à la clôture d'une bougie et les sorties sur règle — en pause
dans le parcours depuis le 2026-11-03 (décision de Vincent), leur code est conservé ; le minimum de 10 $ d'un ordre,
qui est celui de Hyperliquid ; un aperçu du Builder à la fois, déjà vrai aujourd'hui. **Le compte de Vincent ne perd
rien** : le négociant actuel et ses messages Telegram continuent de le servir tant qu'il ne décide pas de basculer.

**Ce qui n'a jamais été dans le produit, et n'entre pas dans la bêta** : la copie automatique d'un trader ; une
signature déléguée hors connexion ; l'inscription et la création d'un wallet avec Privy — **l'étape suivante**
(Vincent), pour qu'une personne sans wallet rejoigne simplement le produit ; ce que la première version garde pour ne
pas refaire le trading est au §5 ; le dépôt par carte, le dépôt et le retrait dans l'app (liens vers Hyperliquid) ;
WalletConnect ; portfolio margin et sous-comptes (refusés avec leur raison) ; un audit externe ; la mesure d'audience
du produit (« analytics », reportée le 2026-11-12) — **pas** les statistiques et la courbe de Portfolio, qui existent
et sont conservées pour chaque compte (Trades, Fees, Funding, variation du résultat latent,
`portfolio_page.py:150-251`) ; les frais de l'app ; le référencement de l'app (seule la page d'accueil devient
indexable, à l'ouverture — amendement 3.7) ; un engagement de disponibilité.

## 3 · Les parcours

Maquettes complètes au checkpoint UX-B1, ordinateur d'abord, puis téléphone, avant tout écran construit. Elles
portent l'inventaire de parité du §2 et, pour les stratégies : « Mine », « New », « Duplicate », le Builder, publier
et retirer, la page d'une stratégie publiée vue par un autre, le quota atteint.

1. **J'arrive par Strategies, sans compte** — l'adresse publique nue ouvre Strategies › Ideas. Ideas, Library, Markets
   et la page de l'actif se lisent sans connexion. Portfolio, Settings et le réglage du risque montrent, sans session,
   la seule étape de connexion — jamais un portefeuille vide. Une action personnelle porte la seule étape qui manque :
   « Connect to trade », « Enable trading », « Deposit on Hyperliquid ↗ », puis l'envoi.
2. **J'active le trading, une fois** — le wallet signe l'approbation d'un agent nommé, 180 jours. Ensuite aucune
   signature n'est demandée, comme sur l'app de Hyperliquid.
3. **Je règle mon risque et je prends le plan** — Set my risk et le bloc existants ; retour sur l'actif et sur l'idée.
4. **Mon ordre immédiat** — son stop et sa Target sont posés, puis il part ; l'écran dit l'état relu chez Hyperliquid.
5. **Mon ordre limite** — son stop est posé, puis il repose au carnet de Hyperliquid avec sa Target ; il y reste tant
   que je ne l'annule pas (§6.3).
6. **Je gère mon trade** — déplacer le stop ou la Target, réduire, fermer, modifier ou annuler l'ordre.
7. **Je choisis et je crée mes stratégies** — Library liste le catalogue commun et les miennes ; « Follow » et
   « Unfollow » sont personnels ; « New » et « Duplicate » ouvrent le Builder ; mes stratégies sont privées tant que je
   ne les publie pas ; publiées, les autres les consultent, les suivent et les dupliquent (§4.4).
8. **Je coupe l'accès** — dans Settings : l'autorisation, sa date de fin, « Disable trading », « Revoke on
   Hyperliquid ↗ », les sessions, « Withdraw on Hyperliquid ↗ ».
9. **Je change de wallet dans le même navigateur** — la page revient à l'état sans compte ; rien de l'ancien compte ne
   reste à l'écran ni dans le navigateur (§4.2).
10. **Je n'ai pas de fonds, ou pas de wallet** — liens vers Hyperliquid ; cette bêta ne sert pas encore la personne
    sans wallet (§2).

**Le retour sur la même idée.** Après une connexion, une activation, un réglage du risque ou un passage par Settings,
l'utilisateur retrouve l'actif **et l'idée** qu'il consultait ; une idée terminée ou introuvable entre-temps est dite
(« Ended », « Idea not found »), jamais remplacée par une autre. Le mécanisme existe depuis #1353 : un lien de détour
marqué `data-back` emporte l'adresse de la page, validée à l'arrivée par `profile_page.from()` ; la bêta le réutilise
pour ses détours neufs, sans autre règle.

## 4 · Une application partagée ; le compte est une donnée

**Principe.** Une seule application sert tous les comptes. Après connexion, le serveur tient pour chaque adresse : le
Profil, les stratégies suivies, les plans préparés et leur origine, le journal de ses trades, l'état de ses gestes
(§6.6). **Aucune clé.** Il n'y a pas de négociant pour les utilisateurs de la bêta. L'isolation des comptes est tenue
dans le code et se prouve (§11.1) ; le compte d'un geste n'est jamais celui que la page annonce, toujours celui de la
session.

### 4.1 Ce qui doit devenir personnel, ou commun

Relevés : `v6/RELEVE-CODE.md`, `v7/RELEVE-EXECUTION.md`.

| Objet | Aujourd'hui | Dans la bêta |
|---|---|---|
| Pages dites communes — Markets, Ideas, Library | Le rendu de la minute y écrit des valeurs du compte : positions tenues, idées déjà prises (`ideas.taken`), stratégies suivies, colonnes et listes de Markets, puce du compte | Rendues une fois pour tous, sans aucune valeur de compte ; les valeurs du compte sont servies par session, à la demande |
| Routes du service de décisions ajoutées ou étendues : `/api/asset/pane`, `/api/asset/view` (idée, liste), `/api/markets/facts`, `/api/warm`, `/api/page/asset?timing=1` | Sans identité ; un en-tête fixe protège les écritures | Sur le service partagé, contrôlées par la session ; chacune essayée avec la session d'un autre compte (§11.1) ; les routes de diagnostic fermées à la porte publique |
| Suivi d'une stratégie : `strategies/following.json` | Écrit par l'éditeur (`/api/strategies/<id>/follow`), un seul fichier | Personnel, rangé sous l'adresse du compte ; l'éditeur reste hors de la porte publique |
| Préparations et origine d'un trade : `recommendations/manual/`, `drafts/` | Sous la racine unique ; l'origine nomme l'idée et la stratégie, sans compte | Sous l'adresse du compte ; elles portent la réservation du marché (§6.6) |
| Profil : `profile.json` (risque, colonnes, listes, vues, notifications) | Racine unique | Sous l'adresse du compte |
| Historique du compte : `web-portfolio.json`, `web-ledger.json`, `web-account-fills.json`, `web-spot.json`, `markets-states.json` | Racine unique | Sous l'adresse du compte ; rapproché en lecture seule (§4.3) |
| `trade-ideas/notified.json`, la notification Telegram des idées | Un bot, un destinataire, filtrée par le suivi du compte | Le compte de Vincent seulement |
| `trade-ideas/testnet-listing.json` | Fichier commun écrit par le rendu et le notificateur d'un compte | Écrit par le seul producteur commun |
| La passe des faits de Markets | Choisit ses sources d'après les colonnes du compte (`markets_facts.py:49`) | Un jeu de sources fixe, celui de toutes les colonnes proposées |
| Caches en mémoire du service de décisions | Par processus ; les lectures de compte sont déjà gardées sous l'adresse lue | Un cache commun des lectures de marché, rangé par marché, dans un espace séparé qui ne reçoit que des lectures de marché ; une lecture de compte n'est jamais gardée d'un compte à l'autre |
| En-têtes de cache | `no-store` sur le service de décisions ; `no-cache` et réponses 304 sur les pages de la minute | `no-store` sur toute route de compte ; la porte publique ne garde aucune réponse de compte |

À défaire pour y arriver, déjà relevé : le compte affiché et le nombre de réglages de risque sont des valeurs globales
du processus, échangées par un gestionnaire de contexte dans un serveur à fils (`ui.py:1120-1134`) ; sept valeurs
globales de `portfolio_page.py:192-205` ; les champs de `Service` et de `Desk` qui gardent l'état d'un compte
(`l4/service.py:213`, `web_decide.py:420-424`) ; les pages qui lisent le compte dans le fichier d'état du négociant
(`pages.py:940-944`) ; le rendu de la minute, qui écrit des valeurs de compte dans des pages communes et tourne dans le
processus de la simulation (`scripts/machine/paper.py`). Trois fichiers communs sont écrits par les processus d'un
compte et cessent de l'être : `positioning.json`, `web-funding-rates.json`, le compteur de lectures `reads/`, qui
devient **un seul budget pour la machine**.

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
- L'adresse de retour (§3) ne porte que l'actif, l'idée et les filtres : jamais un compte.
- Preuve (§11.1) : dans le même navigateur, compte A avec une préparation, une position et un suivi, puis compte B —
  aucune valeur de A à l'écran, dans le stockage du navigateur ni dans les réponses ; le retour arrière du navigateur
  et un onglet de A resté ouvert ne montrent rien de A et n'acceptent aucun geste ; puis retour à A, qui retrouve les
  siennes.

### 4.3 Lectures, journal, et ce que le serveur fait quand l'utilisateur est absent

- **Hyperliquid plafonne les lectures par adresse IP** : 1 200 unités par minute ; les positions d'un compte coûtent
  2, ses ordres ouverts 20, ses remplissages 20 ; dix comptes au plus en temps réel (documentation, 2026-11-16).
- **L'état vivant d'un compte est lu par son navigateur**, chez Hyperliquid directement — son API publique répond à un
  navigateur depuis un autre site (constaté le 2026-11-16, non documenté ; si cela cessait, ces lectures reviendraient
  à notre serveur et à son budget).
- **Le serveur ne lit un compte que pour contrôler un geste**, sur une lecture fraîche. Le budget borne donc les gestes
  par minute, pas le nombre de comptes ; **les sorties et les protections passent avant les entrées** ; à saturation
  une entrée est refusée et dite, jamais une fermeture.
- **Le journal d'un trade est rapproché en lecture seule** pour les comptes qui ont un trade ouvert chez nous : à
  chaque visite, et à intervalle fixe en l'absence de l'utilisateur (proposé : chaque heure) ; un curseur durable par
  compte, les remplissages dédoublonnés par leur identifiant, un trade dit « à rapprocher » tant que ses événements
  manquent. **C'est la seule tâche du serveur en l'absence de l'utilisateur : elle lit, elle n'agit pas.**

### 4.4 Les stratégies : catalogue commun, suivi personnel, stratégies personnelles

**Constat** (`v10/RELEVE-STRATEGIES.md`, relevé du code du 2026-11-16). Le propriétaire d'une stratégie est le mot
fixe `"user"` (`store.py:303`) ; le contrôle « propriétaire » de l'éditeur compare la stratégie à cette constante,
jamais à celui qui demande (`editor.py:447-449`). L'éditeur n'a aucune authentification : un en-tête fixe pour écrire,
toutes les lectures ouvertes. Une stratégie simple — celle du Builder d'aujourd'hui — est « Active » quand elle est
observée ; la passe horaire des faits la juge sur chaque marché et écrit **un seul livre d'idées pour tous**
(`trade-ideas/ideas.json`), dont les enregistrements ne portent aucun propriétaire et dont l'identifiant se devine
(`<stratégie>-<marché>-<clôture>`).

**Dans la bêta.**
- **Le catalogue commun** est celui de l'exploitant : ses stratégies et leurs idées, produites une fois, lues par tous.
- **Le suivi** est personnel : « Follow » et « Unfollow », rangés sous l'adresse du compte. Avant le premier choix, un
  compte suit tout le catalogue.
- **Les stratégies personnelles** : chaque utilisateur crée, duplique, modifie, renomme, active, désactive, archive et
  supprime ses stratégies simples, avec le Builder existant. Elles sont **privées par défaut** : seul leur
  propriétaire les voit, dans Library (« Mine »), dans le Builder, et par leurs idées.
- **La publication** (Vincent : « Ne leur impose pas de rester privées »). Le propriétaire publie une stratégie, et
  peut la retirer. Publiée, elle entre dans Library pour tous, comme celles du catalogue — « published » est déjà un
  des états de la Library validée, où tout est publié parce qu'il n'y a qu'un utilisateur. Les autres peuvent **la
  consulter** (sa page, ses règles, en lecture seule), **la suivre**, **la dupliquer** dans leur espace, où la copie
  leur appartient et naît privée. **Seul son propriétaire** la modifie, la renomme, l'active, l'archive, la supprime,
  la retire. Elle est jugée une fois pour tous.
- **Découvrir sans suivre** (Vincent, 2026-11-16 : « Followed » est un filtre, pas une condition d'accès). Les idées
  d'une stratégie publique — du catalogue de l'exploitant comme publiée par un utilisateur — sont **découvrables par
  tous, compte ou non** : Ideas et la liste de gauche d'Asset gardent une vue de **toutes les idées publiques**, et le
  filtre « Followed » ; ouvrir, examiner et copier une idée publique ne demande pas de suivre sa stratégie. Seules les
  idées d'une stratégie privée sont réservées à son propriétaire.
- **Ce que le mandat tranche pour la publication**, sans décision de Vincent et donc réversible à UX-B1 :
  - une stratégie publiée par un utilisateur n'est **pas suivie d'office** : avant son premier choix, un compte suit le
    catalogue de l'exploitant ;
  - Library dit à qui est une stratégie publiée — l'adresse abrégée de son propriétaire, faute de profil ;
  - retirer, archiver ou supprimer une stratégie publiée la fait disparaître de Library et des suivis des autres ; ses
    idées cessent d'être publiques ; un trade déjà pris garde le nom et la version qu'il a figés ; une copie reste à son auteur ;
  - **l'exploitant peut retirer une publication** : un nom est un texte libre, et ses idées paraissent dans la vue de
    tous, visiteurs compris. C'est, avec le quota de stratégies actives, la seule borne à ce qu'un compte peut y
    faire paraître ; elle est dite ici pour être acceptée ou durcie.
- **Hors périmètre** : les stratégies composées de l'ancien Builder, qui restent en pause ; les notifications d'idées
  aux utilisateurs — Telegram ne porte que les idées des stratégies de l'exploitant, pour lui seul (§2).

**Ce qui change dans le code, au-delà de l'isolation des comptes déjà prévue au chantier 2** :

| Changement | Où |
|---|---|
| Le propriétaire est l'adresse du compte, passée à chaque appel ; les stratégies de départ appartiennent à l'exploitant et portent la marque du catalogue commun | `store.py`, `editor.py`, `starting.py`, `playbook.py`, `library.py`, `ideas.py` — une vingtaine de sites d'appel |
| L'éditeur derrière la session : celui qui demande est connu à chaque verbe **et à chaque lecture** ; le catalogue rendu à un compte liste le commun, les publiées et les siennes | `editor.py`, `strategy_editor.py`, `dashboard_server.py` |
| **Les noms et les identifiants sont uniques par propriétaire** : aujourd'hui l'identifiant est dérivé du nom et suffixé s'il est pris (`builder_simple.py:319`, `editor.py:574-590`) — un refus ou un suffixe révélerait la stratégie privée d'un autre. La création ne révèle aucune collision avec ce qui appartient à autrui | `store.py`, `editor.py`, `builder_simple.py` |
| **Visibilité** : un état « privée » ou « publiée » sur la stratégie ; « Publish » et « Unpublish », réservés au propriétaire et, pour retirer, à l'exploitant ; la page d'une stratégie publiée servie en lecture seule à tous ; « Follow » et « Duplicate » ouverts sur une stratégie publiée, refusés sur une privée | `store.py`, `editor.py`, `library.py`, `playbook.py` |
| **Idées selon la visibilité** : le propriétaire sur chaque idée, et un filtre à chaque lecture — une idée d'une stratégie publique paraît à tous, celle d'une stratégie privée à son seul propriétaire ; « Followed » filtre, il n'autorise pas — page Ideas, liste de gauche d'Asset, carte d'idée ouverte par son adresse, « Copy trade », vérification du Builder. Aujourd'hui toutes les idées vivantes sont écrites dans la page et filtrées par le navigateur (`idea_list.py:100-119`) : elles sont filtrées par le serveur | `ideas.py`, `pages.py`, `ideas_page.py`, `idea_list.py`, `asset_page.py`, `idea_card.py`, `manual.py`, `library.py` |
| « Idée déjà prise » par compte : aujourd'hui un trade pris depuis une idée la retire pour tout le monde (`ideas.py:67-81`), idées du catalogue comprises | `ideas.py`, `pages.py` |
| « Duplicate » range la copie chez celui qui demande, privée | `editor.py`, `playbook.py`, `builder_simple.py` |
| **Les vérifications du Builder sont bornées** : « Check » (`/api/strategies/ideas-preview`) parcourt les marchés et recharge leurs bougies à chaque appel, sans verrou ni limite (`ideas.py:366-379`), y compris pour une stratégie non enregistrée ; l'aperçu, lui, est un à la fois pour tout le monde (`strategy_editor.py:148`). Une vérification à la fois par compte, un nombre borné en même temps pour la machine, et elles cèdent le pas aux gestes de trading et à la passe horaire | `store.py`, `strategy_editor.py`, `ideas.py` |
| Pages de stratégie : celles d'une stratégie d'utilisateur ne sont plus écrites dans le site commun ; elles sont servies à la demande, selon la visibilité | `playbook.py`, `library.py`, `dashboard_server.py` |
| Suppression et archive : l'historique compté est celui du propriétaire | `store.py`, `library.py` |
| **Quotas** par compte : stratégies possédées, stratégies actives | `store.py`, `editor.py` |
| **La passe horaire** juge les stratégies actives de tous dans un budget de temps, sans qu'un compte prenne la part des autres ; le livre d'idées n'est plus réécrit en entier après chaque marché | `ideas.py`, `scripts/machine/markets_facts.py`, `strategies/markets_facts.py` |

**Capacité.** Une stratégie simple n'ajoute **aucune lecture** chez Hyperliquid ni chez Binance : la passe lit les
mêmes données par marché quel que soit le nombre de stratégies ; chaque stratégie active ajoute du calcul, un jugement
par marché à chaque clôture de son unité de temps. Mesuré sur la machine le 2026-11-16 : 35 à 42 s de calcul par
passe, pour les stratégies d'aujourd'hui, sur un vCPU ; la passe la plus lourde tient déjà 51 de ses 54 minutes, par
le rythme imposé aux lectures. **Non mesuré : le calcul d'un jugement.** L'ordre de grandeur à tenir : cent comptes ×
cinq stratégies actives × environ trois cents marchés ≈ cent cinquante mille jugements par clôture de quatre heures ;
trois coûts connus croissent avec le nombre de stratégies, sans que l'on sache lequel cède le premier — c'est une
hypothèse à mesurer, pas un diagnostic : le livre d'idées est réécrit en entier après chaque marché ; il est parcouru
deux fois en entier **par marché** (`ideas.py:270-280`) ; et la purge des idées anciennes allège le fichier écrit, pas
le livre gardé en mémoire pendant la passe (`ideas.py:112-117, 463`). La mesure se fait donc avec un historique
d'idées représentatif, et relève le temps, la mémoire et les lectures du disque. **Les quotas se fixent sur une mesure**, pas ici : proposés pour la mesure,
dix stratégies par compte dont trois actives ; atteints, « New » ou le passage à « Active » est refusé avec sa raison.
Les stratégies du catalogue commun et les stratégies publiées sont jugées une fois pour tous : suivre une stratégie
d'un autre n'ajoute aucun calcul ; elle compte dans le quota de son propriétaire.

**Autorisations entre utilisateurs — ce qui doit être prouvé** (§11.1) : chaque verbe et chaque lecture de l'éditeur
essayés avec la session d'un autre compte, refus partout — sur une stratégie publiée, seuls consulter, suivre et
dupliquer passent ; publier, retirer, modifier, renommer, activer, archiver, supprimer la stratégie d'un autre sont
refusés ; une stratégie retirée disparaît de Library, des suivis et des idées de tous les autres à la lecture
suivante ; une
idée privée demandée par son identifiant deviné,
depuis un autre compte ou sans session : « Idea not found », jamais son contenu ; créer une stratégie dont le nom ou
l'identifiant est celui de la stratégie privée d'un autre rend exactement la même réponse que si elle n'existait pas ; la page Ideas et la liste d'Asset
d'un compte ne contiennent, dans leur code comme à l'écran, que les idées publiques et ses idées privées ; la vue de
toutes les idées publiques et le filtre « Followed » rendent chacun ce qu'ils disent, sans compte comme avec ; « Copy
trade » refuse une origine qui nomme l'idée privée d'un autre ; un refus de nom ne révèle rien ; l'aperçu, la
duplication et la suppression n'atteignent que les stratégies de celui qui demande ; Telegram ne porte aucune idée
d'un autre compte ; le quota atteint est refusé.

## 5 · La signature

**Ce que Hyperliquid impose** (code du SDK officiel, documentation, pop-up du wallet vu le 2026-11-16). Les actions du
wallet principal — approuver un agent, retirer, envoyer — sont lisibles dans le wallet. Les actions de trading —
ordre, annulation, modification, levier — sont signées comme un hachage opaque : ni un wallet, ni un service de clés
n'y lisent le marché ou la taille. Une clé d'agent trade sur **tout le compte et ses sous-comptes** ; elle ne retire
ni ne transfère vers une autre adresse ; seul le wallet principal la remplace. L'app de Hyperliquid approuve à
« Enable Trading » un agent sans nom et sans durée ; un agent nommé vit 180 jours au plus.

**Le modèle.**
- **« Enable trading »** : le wallet signe l'approbation d'un **agent nommé, 180 jours**. Nommé, pour coexister avec
  l'agent sans nom de l'app de Hyperliquid (constaté). Ensuite, aucune signature n'est demandée.
- **La clé d'agent naît et reste dans le signataire**, une origine distincte de celle des pages (§9.1). Aucun message
  ne l'exporte. Notre serveur ne reçoit ni clé, ni signature réutilisable.
- **Le signataire borne ce qu'il signe** : seulement un ordre, une annulation, une modification ou un levier ;
  seulement si notre serveur confirme une session vivante ; toujours avec une échéance à trente secondes au plus de
  sa propre horloge, que la page ne peut ni choisir ni omettre, et un numéro d'ordre du moment. Que Hyperliquid
  refuse une action postée après son échéance est établi pour les cinq types, une observation chacun : l'ordre
  (faisabilité), l'annulation, l'annulation par `cloid`, la modification et le levier (première porte d'essais
  signés, S6, 2026-11-17 ; amendement 3.5).
- **Le navigateur ne signe pas à l'aveugle — un contrôle de cohérence technique, qui n'est pas le consentement**
  (amendement 3.4) : le signataire recalcule lui-même le hachage de l'action reçue et vérifie qu'elle porte le marché,
  le sens, la taille, les prix et « réduction seule » du résumé que notre serveur a remis à la page en la préparant,
  pour le compte connecté, son agent et le réseau : une action substituée entre la préparation et la signature est
  refusée. Ce contrôle ne compare pas l'action aux chiffres que l'utilisateur voit sur le ticket et ne tient pas lieu de
  son consentement : le consentement, c'est le geste de l'utilisateur sur l'écran (« Place order », « Close »…), et ce
  qui peut être signé est borné par les paramètres enregistrés et les contrôles de notre serveur, joués avant que
  l'action soit donnée à signer — une seule fois — puis rejoués au relais. Un script dans la page, qui écrit aussi ce
  résumé, peut faire signer tout ce que notre serveur accepte de préparer. **Une signature obtenue peut être envoyée
  directement à Hyperliquid, sans passer par notre relais, tant qu'elle est valide** : son échéance (`expiresAfter`)
  est de trente secondes au plus ; que Hyperliquid refuse une action postée après son échéance est établi pour un
  ordre (faisabilité) et, une observation chacun, pour une annulation, une annulation par `cloid`, une modification et
  un levier (première porte d'essais signés, 2026-11-17, S6) ; nos contrôles au relais protègent le chemin de nos pages, pas une
  signature sortie de la page ; pendant ce temps, l'étape reste réservée jusqu'à son échéance et sa relecture.
- **Expiration et révocation dans le parcours** (Vincent) : Settings montre la date de fin de l'autorisation et
  « Renew », **toujours visible** tant que le trading est activé, qui refait « Enable trading » (amendement 3.5). Trois gestes jamais confondus : **se déconnecter** ferme la session ;
  **effacer la clé** de ce navigateur ne la révoque pas ; **révoquer** est une signature du wallet principal, le seul
  arrêt effectif. « Disable trading » fait les trois ; « Revoke on Hyperliquid ↗ » reste à l'écran dans tous les états.
- **Une interface, deux wallets** : le wallet principal n'est appelé qu'à deux endroits — prouver l'adresse à la
  connexion, approuver l'agent — derrière une seule interface, que le wallet du navigateur remplit aujourd'hui et
  qu'un wallet créé par Privy remplira ensuite. Tout le trading passe par la clé d'agent, la même dans les deux cas.

**Établi par la faisabilité** (prototype jetable, dix-huit essais, Chromium ; un ordre réel sur Testnet) : depuis une
page compromise la clé n'est jamais lue ; un transfert, un retrait, une approbation sont refusés ; les signatures
s'arrêtent à la fin de session ; une signature d'ordre gardée meurt à son échéance, que Hyperliquid fait respecter (« Action
already expired », un ordre) ; la signature du navigateur est identique, octet pour octet, à celle du SDK officiel ; un ordre
signé par le signataire, agent nommé, est accepté sur un compte unifié.

**Le risque à accepter, dit en entier** (§12). Session ouverte, un script malveillant dans notre page peut faire
signer des ordres de tout contenu, hors du Profil, sur **tout le solde de trading du compte et de ses sous-comptes**,
jusqu'à le perdre par des trades perdants ; il ne peut ni retirer ni transférer. Il ne peut pas emporter la clé. **Si
notre serveur entier est compromis, il sert aussi le signataire et la clé est lue** : elle agit alors page fermée,
jusqu'à son expiration ou sa révocation. Ce que le protocole impose et que nous ne pouvons pas modifier : la portée de
l'agent, son expiration, son remplacement par le wallet principal. Ce que A exige de nous : aucun script tiers sur les
pages qui signent ni dans le signataire, une politique de contenu stricte, les bibliothèques de signature épinglées et
servies par nous.

## 6 · Les ordres

### 6.1 Trois natures, jamais confondues

Un **geste** de l'utilisateur, qu'il signe à l'instant. Un **ordre déjà accepté** par Hyperliquid, qui s'exécute sans
nous. Un **automatisme**, que ce mandat ne construit pas. Le serveur fait les contrôles d'aujourd'hui au moment de
préparer l'action, construit l'action exacte et son numéro d'ordre ; le signataire signe ces octets-là ; le serveur
relaie et relit l'issue. Les constructeurs d'actions restent en Python, sous les tests et les mutations existants.

### 6.2 Les protections sont celles de la position, posées avant l'entrée

Une seule forme de protection pour tout le produit, pour que tous les gestes de gestion portent sur les mêmes ordres :
**le stop de la position, sans quantité propre, posé avant l'entrée** ; il suit la taille de la position.

Constaté sur Testnet le 2026-11-16, une observation chacun (`faisabilite/BILAN-FINAL.md`) :
- des protections de position sans quantité sont acceptées avant toute position, restent listées, et protègent le
  premier remplissage partiel (16,7 tenus, 16,7 vendus par le stop) ; elles suivent la position quand elle grandit
  (0,006 puis 0,012 : 0,012 vendus) ; avec une quantité écrite elles sont fixes ;
- des protections **attachées** à une limite ne protègent pas un remplissage partiel : seuil du stop franchi cent
  secondes de suite, rien de vendu tant que l'ordre était incomplet ;
- des protections attachées à une entrée immédiate agissent sur un partiel, à la taille remplie ; elles gardent
  cependant la taille de l'ordre et ne sont pas des protections de position ;
- au retour de la position à zéro, les protections de position n'existent plus ; quand le stop s'exécute, la prise de
  profit sœur est annulée.

**La séquence d'une entrée**, chaque étape écrite côté serveur avant d'être signée (§6.6) :
1. le levier, relu ;
2. les protections, relues listées ;
3. l'entrée.

- Une protection refusée à l'étape 2 : rien d'autre ne part, c'est dit.
- L'entrée refusée, ou non remplie du tout pour une entrée immédiate, après des protections acceptées : elles sont
  retirées dans la même séquence et leur retrait est relu.
- Le navigateur disparu entre 2 et 3 : des protections restent sans position ni entrée. Le serveur le sait (l'état
  durable lie l'entrée à ses protections par leurs identifiants) : le marché reste réservé, l'écran du retour retire
  ces protections avant tout autre geste. **Tant qu'elles existent, elles agiraient sur toute position ouverte sur ce
  marché hors de nos pages** : c'est dit à l'écran.
- La règle « une position par marché » refuse aujourd'hui tout marché qui porte un ordre (`testnet.py:328`) : elle
  admet désormais **les seules protections de la réservation en cours**, reconnues par leurs identifiants, et rien
  d'autre. Une position déjà ouverte sur le marché, ou une autre préparation, fait refuser l'entrée avant l'étape 2.

### 6.3 L'entrée immédiate, et l'entrée en limite

**Immédiate** (`Ioc`, à sa borne). Étape 2 : le stop **et** la prise de profit de la position, ensemble — ils ne
restent sans position que l'instant de l'envoi. La Target est une prise de profit tenue par Hyperliquid, **au marché** (décidé le 2026-11-17, §2) ; elle se
déplace par geste. *Repli éprouvé, si la porte d'essais l'exige* : stop et prise de profit attachés à l'ordre, puis convertis en
protections de position par le navigateur dès l'issue relue.

**Limite** (`Gtc`, au carnet de Hyperliquid — le comportement validé d'aujourd'hui ; elle y reste tant que
l'utilisateur ne l'annule pas). Étape 2 : **le stop de la position, seul**. La Target est **attachée à l'ordre** : elle
ne devient active qu'au remplissage complet, et ne peut donc pas disparaître avant l'entrée.

Pourquoi le stop seul : une prise de profit posée sans position serait franchie dans un cas ordinaire — un achat sous
le marché, le prix monte jusqu'à la Target sans remplir l'ordre, puis revient. Son déclenchement à plat n'a pas été
essayé ; quand un stop s'exécute, sa prise de profit sœur est annulée (constaté) ; si l'inverse vaut à plat, **le stop
disparaîtrait avant le premier remplissage**. Le mandat n'expose pas le stop à ce risque.

**Ce qui n'est pas couvert, et reste nommé à l'écran avant l'envoi d'une limite** :
1. tant que l'ordre n'est rempli qu'en partie, la Target n'est pas active : un gain peut passer ;
2. si le stop ferme la position **pendant qu'un reste de l'entrée repose encore**, plus aucune protection n'existe :
   un remplissage ultérieur de ce reste rouvre une position **sans stop**, que personne ne protège en l'absence de
   l'utilisateur. Ce remplissage n'a pas été observé — dans l'essai, Hyperliquid a annulé le reste parce que la vente
   du stop le rencontrait — ; le risque ne disparaît pas ;
3. un stop de position posé sans position dont le seuil serait franchi au prix de référence avant tout remplissage :
   non essayé (un stop ordinaire, lui, est rejeté et disparaît — essai du 2026-11-12) ;
4. **un stop déclenché n'est pas une position fermée** : il sort au marché, 10 % de tolérance, et peut ne pas tout
   sortir dans un carnet mince ; rien ne le rattrape en l'absence de l'utilisateur. Non essayé ;
5. l'ordre n'est plus retiré quand le prix a touché la Target avant le remplissage, ni quand son idée se termine
   (§6.7).

**À établir à la première porte d'essais signés, avant les écrans de trading** — le mandat ne les tient pas pour
acquis : un stop de position posé **seul** sans position ; une prise de profit attachée seule à une limite, puis son
déplacement ; **une prise de profit à cours limité**, attachée et de position — acceptée, à quel prix elle repose et
sort, avec quels frais, sur un remplissage partiel —, comparée à la Target en limite d'aujourd'hui (§2) : c'est un
scénario de cette même porte, pas un essai signé de plus (non observé ; la Target au marché a été choisie le
2026-11-17, cette comparaison n'est plus requise — amendement 3.5) ; un stop, puis une prise de profit, franchis à plat, suivis du remplissage de l'entrée ; le reste d'une
limite se remplissant après un retour à zéro. Si le stop de position seul n'est pas accepté, le repli est un stop
ordinaire en réduction seule, de la taille de l'ordre, posé avant l'entrée (accepté à plat et couvrant les
remplissages le 2026-11-12 ; un stop plus grand que la position ne vend que la position, 2026-11-16). Si un stop posé
à plat ne tient pas, la limite sort du périmètre de la bêta jusqu'à une décision de Vincent.

**Pendant qu'une limite n'est remplie qu'en partie** (Vincent) : « Cancel », « Close » et « Move target » sont
offerts — la Target attachée se modifie pendant qu'elle attend (constaté) — ; « Move stop » et « Reduce » sont refusés
avec leur raison jusqu'à la fin de l'entrée. Ce parcours est
vérifié de bout en bout sur Testnet, avec des protections de position (reste annulé à 16,6 tenus sur 23,5, stop
déplacé, 14,3 réduits, puis le stop a vendu exactement les 2,3 restants).

### 6.4 Les gestes de gestion

| Geste | Séquence | Ce qui est contrôlé avant |
|---|---|---|
| **Modifier un ordre** non rempli — Entry, Stop ou Target, comme aujourd'hui | La taille est recalculée aux nouveaux prix ; les étapes sont ordonnées pour que **le risque engagé ne dépasse jamais le risque confirmé** (ci-dessous). L'issue est lue ordre par ordre | Au carnet, **rien de rempli**, taille aux nouveaux prix, liquidation au levier tenu, une modification à la fois |
| **Annuler un ordre** | Rien de rempli : annuler la limite, puis retirer le stop de position ; relire les deux. Rempli en partie : annuler le reste — le stop de position reste et couvre la part tenue — puis poser la prise de profit de la position ; relire | État |
| **Déplacer le stop** | Une modification du stop de position | Bon côté du prix ; perte ≤ risque par trade |
| **Déplacer la Target** | Une modification de la prise de profit, attachée ou de position | Bon côté du prix |
| **Réduire** | Un ordre en réduction seule ; le stop de position suit seul ; une Target attachée, plus grande que la position, ne vend que la position | Quarts ; position inchangée depuis la fiche ; **le minimum de 10 $ de Hyperliquid** : une réduction plus petite est refusée avec sa raison |
| **Fermer** | (1) **annuler d'abord le reste d'une entrée**, s'il y en a un : les protections de position ne tombent pas avec lui ; (2) fermer en réduction seule, sur une lecture fraîche — **sans attendre l'issue de l'annulation** si elle est incertaine ; (3) relire ; tant qu'une quantité reste ou qu'un reste d'entrée repose, recommencer | État |

- **L'ordre des étapes d'une modification.** Le stop et la limite sont deux ordres : entre leurs deux modifications,
  l'ordre peut se remplir. Exemple : 10 unités à 100, stop à 99, risque 10 ; le stop demandé à 98 ramène la taille à
  5. Stop d'abord : 10 unités pourraient se remplir avec un stop à 98, risque 20. La règle : (1) la limite passe à son
  nouveau prix et à **la plus grande taille dont le risque reste dans le risque confirmé sous l'ancien stop comme sous
  le nouveau** ; (2) le stop passe à son nouveau niveau ; (3) si la taille visée est plus grande, la limite y passe.
  La Target attachée suit la limite. À chaque état intermédiaire, et si le navigateur disparaît entre deux étapes,
  ce qui peut se remplir reste dans le risque confirmé. Cela vaut pour un stop éloigné ou rapproché et pour un
  changement d'Entry.
- **Modification appliquée à moitié.** La séquence s'arrête à l'état atteint, qui respecte le risque confirmé ; l'écran
  montre les prix, la taille et le niveau du stop réellement tenus, dit que la modification n'est pas terminée et
  propose de la reprendre ou de revenir au plan précédent, par la même règle d'ordre. « Order updated » ne s'affiche
  que lorsque tout est relu au plan demandé.
- **Remplissage pendant une modification.** Elle s'arrête et **le reste de l'entrée est annulé**, comme aujourd'hui
  (`trader.py:1407`) ; l'écran montre la position, le niveau du stop réellement tenu et les gestes d'une position.
- **« Closed »** ne s'affiche qu'avec trois faits relus : plus d'entrée au carnet, position à zéro, aucune action en
  attente. La position garde son stop jusqu'à ce qu'elle soit à zéro. **Fenêtre restante, nommée** : si l'annulation
  du reste est incertaine et que ce reste se remplit après la fermeture, navigateur fermé, une position se rouvre sans
  stop ; l'écran du retour le dit.
- Chaque étape d'une séquence est écrite côté serveur avant d'être signée : si le navigateur disparaît au milieu,
  l'écran du retour dit où elle s'est arrêtée et propose la suite ; « Close » reste toujours disponible.
- Après une modification, l'ordre porte un nouvel identifiant chez Hyperliquid : c'est lui qui est suivi (constaté).

**Contrôles de risque conservés** : taille selon le risque du Profil, plafonds de capital et de volatilité, minimum de
10 $, liquidation au-delà du stop au levier choisi, marge libre, rapport gain/risque minimal, carnet au-delà du stop ou
de la limite, une position par marché. Ceux qui ne vivent aujourd'hui que dans le négociant à l'envoi passent côté
serveur (`v8/RELEVE-GESTES.md`) et **sont rejoués au relais, pas seulement à la préparation** : l'idée encore vivante
(`trader.py:689`), l'ordre encore admissible sur le carnet du moment — jamais ouvert au-delà de son stop
(`trader.py:771`, `quotes.sendable`) —, les chiffres inchangés, les plafonds scellés, le levier relu, un seul ordre en
vol, l'arrêt des entrées du compte (§6.6). Ils le sont aussi entre les étapes d'une séquence d'entrée. Une action
devenue inadmissible n'est pas relayée, même encore valide par sa signature ; si ses chiffres ont changé, une nouvelle
confirmation est demandée.

### 6.5 Ce que l'écran dit d'une protection

Lu chez Hyperliquid, jamais déduit : **active** — une protection de position, marquée telle par Hyperliquid, pour une
position qui existe ; ou une protection attachée dont l'ordre est relu entièrement rempli ; **en attente** — posée
sans position, ou attachée à un ordre incomplet ;
**déclenchée** ; **quantité effectivement sortie**, lue sur les remplissages de l'ordre lui-même. Quand le lien manque
— ordre passé ailleurs, lecture en échec —, « protection non confirmée », jamais « Protected ». Le calcul
d'aujourd'hui (`trades.covered`) additionne les stops listés sans regarder s'ils attendent : il est refait. Une
position sans stop actif est dite « Not protected » et propose le geste. **Tous les ordres ouverts du compte sont
affichés** — dans Portfolio et la liste des positions —, ceux passés directement sur Hyperliquid compris, tels que
Hyperliquid les liste ; leurs protections suivent la règle de ce paragraphe (amendement 3.5).

### 6.6 Un geste à la fois, et l'arrêt des entrées

Le négociant sérialisait tout. Sans lui, deux onglets pourraient préparer chacun une entrée sur un marché vide. Le
serveur tient un état durable par compte : une préparation **réserve** son marché et sa marge pendant ses trente
secondes ; elle ne se relaie **qu'une fois** ; une action envoyée réserve jusqu'à son issue relue ; une **issue
incertaine** bloque le marché jusqu'à la relecture par l'identifiant de l'ordre, jamais par le temps ; les numéros
d'ordre sont attribués un par un pour chaque clé d'agent. **Tant qu'une position est relue « Not protected »,
« non confirmée » ou illisible, ou qu'une séquence est interrompue, aucune entrée n'est préparée ni relayée sur aucun
marché du compte** — vérifié au relais, dans la même opération, depuis tout navigateur, après un redémarrage. Les
sorties et les protections restent toujours possibles. Un ordre passé hors de nos pages est vu à la lecture fraîche
suivante, pas avant.

### 6.7 Ce que l'on perd par rapport à aujourd'hui

**Ce qui reste actif en l'absence de l'utilisateur** (amendement 3.5) : les protections que Hyperliquid a acceptées —
le stop et la Target de la position — restent tenus par Hyperliquid et s'exécutent à leur déclenchement, selon leurs
conditions, page fermée et serveur arrêté compris ; sans garantie de fermeture complète (§6.3, cas 1 et 4). Ce que
l'on perd, ce sont **les actions correctives que notre serveur faisait
seul** :

| Aujourd'hui, notre serveur… | Dans la bêta | Ce que l'utilisateur perd |
|---|---|---|
| retire un ordre limite quand son idée se termine, que sa validité passe ou que le prix a touché la Target avant le remplissage | L'ordre reste au carnet ; présent, la page l'annonce et l'annule sur son geste | **La perte de fond** : absent, l'ordre peut se remplir après la fin de son idée — avec ses protections |
| repose la Target en limite au carnet | Prise de profit tenue par Hyperliquid, au marché (décidé le 2026-11-17, §2) | Au marché : le prix exact et les frais de teneur de la Target |
| referme d'urgence si le stop est franchi sans sortie complète, répare une protection absente | Aucune correction en son absence — les protections acceptées, elles, agissent ; geste proposé à son retour | Une quantité exposée jusqu'à son retour ; la perte peut dépasser le risque calculé |
| contrôle la marge après le remplissage | Avant l'envoi ; liquidation native, marge isolée | La fermeture préventive après un glissement |
| envoie des messages Telegram sur les remplissages (compte de Vincent) | Le journal est rapproché à l'heure ; la ligne « Orders, fills, protections, alerts · Immediate » de Notifications est retirée à la bascule (amendement 3.5) | L'immédiateté, page fermée |

**Le compte de Vincent.** Le négociant actuel continue de servir son compte Testnet tant que le chemin signé n'a pas
passé ses preuves ; il n'est ni étendu ni supprimé. Vincent décide ensuite d'y basculer son compte.

## 7 · Trois délais

| Délai | Utilisateur présent | Utilisateur absent |
|---|---|---|
| Affichage d'un état de compte | Lu par son navigateur, toutes les quelques secondes ; idées et Markets à la minute | Sans objet |
| Contrôle d'une position protégée | À chaque lecture | Hyperliquid tient le stop ; nous ne contrôlons rien |
| Détection et correction d'une protection défaillante | Une lecture, puis un geste | Aucune, jusqu'à son retour |
| Journal d'un trade | À la visite | Rapproché en lecture seule, à l'heure ; jamais d'action |

Les valeurs se fixent à UX-B1 et se mesurent (§11.4) ; mesuré par la session de construction le 2026-11-16 sur
Mainnet : lectures d'ouverture 683 ms en médiane, vue du bloc seul 122 ms (`66-rapidite-lots/mesures/`).

## 8 · Le mode unifié, et le mode standard

Les comptes neufs sont en mode unifié (constaté sur les deux comptes dédiés du 2026-11-16) ; tous les essais de
faisabilité, la première porte d'essais signés et les scènes L1 à L4 y ont tourné. Un compte plus ancien peut être en
mode standard — celui de Vincent l'est sur Testnet (`userAbstraction` lu « disabled ») ; son compte Mainnet était lu
« default », sans choix, qui se comporte en standard (le 2026-09-21, commentaire de `probe_pilot.ACCOUNT_MODES`). **L'utilisateur ne change pas le mode de son compte ; les deux
modes sont servis ; l'application ne change aucun mode de compte** (amendement 3.5 : l'exclusion des comptes standard à
l'ouverture, acceptée le 2026-11-18, est retirée).

**Ce qui existe sur `main`.** Le négociant d'aujourd'hui n'admet que le mode standard et « sans choix »
(`probe_pilot.ACCOUNT_MODES`). Le chemin signé lit la marge libre selon le mode (`orders/relay.py`, `Trading.free`) :
en unifié, l'USDC disponible du solde spot (`tokenToAvailableAfterMaintenance`) ; en standard (« disabled ») ou sans
choix (« default »), le `withdrawable` des perpétuels ; portfolio margin refusé. Le ticket d'un compte signé s'en sert
(`web_decide.py`, `Desk._quote_inputs`). Aucun blocage technique n'écarte donc un compte standard ; ce qui manque est
une preuve, et deux points ci-dessous.

| Sujet | À adapter | À vérifier (§11.3) |
|---|---|---|
| Solde | La valeur du compte (`market.py`, Portfolio, puce) lit le bon état selon le mode. **Pas encore fait** : l'état du compte (`market.py:311`) et les soldes par dex de Portfolio (`trades.py:242`) lisent `marginSummary.accountValue` des perpétuels dans les deux modes — la tête de Portfolio, elle, lit `accountValueHistory`, perpétuels et spot ; en unifié, l'état des perpétuels n'est pas la mesure du compte (lecture de la documentation consignée dans `probe_pilot.py`) : ces valeurs peuvent différer de celle du compte | Égale à celle de Hyperliquid, compte avec position, **dans chaque mode** |
| Marge libre | Fait pour le chemin signé (`Trading.free`, ci-dessus) ; reste la cotation du négociant (`l4/service.py`, « Insufficient margin ») et `trades.py` (« usable »), qui lisent `withdrawable` | Un ordre au plus juste passe ; un ordre trop grand est refusé avec sa raison |
| Liquidation | Rien de prévu : la règle « liquidation au-delà du stop » porte sur la marge isolée | Notre prix calculé égale celui de l'exchange sur une position isolée, dans chaque mode |
| Ordres | Marge isolée, protections attachées, modification : inchangés en principe | Le parcours complet sur un compte dédié de chaque mode ; la limite de 50 000 actions par jour du mode unifié (le mode standard n'en a pas, documentation de Hyperliquid) |
| Porte de retrait | Aucune lecture de solde : inchangée | Le refus du retrait par l'agent, dans chaque mode (observé sur un compte unifié, S0) |
| Marchés HIP-3 (perpétuels ouverts par des tiers, chacun sur son propre « dex ») | En mode standard, chaque dex a sa marge et son solde (« separate DEX balances », [documentation des modes de compte](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/account-abstraction-modes) ; « independent margining », [HIP-3](https://hyperliquid.gitbook.io/hyperliquid-docs/hyperliquid-improvement-proposals-hips/hip-3-builder-deployed-perpetuals)) : le ticket du lot HIP-3 (PR #1423, ouverte) se dimensionne sur le `withdrawable` de ce dex et dit « Insufficient margin » s'il est vide. Y porter de l'USDC est un transfert : Hyperliquid documente une forme signable par un agent, vers la même adresse seulement (`agentSendAsset`, [exchange endpoint](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/exchange-endpoint)), mais le SDK officiel que nous épinglons (0.24.0) ne la construit pas — il n'a que `send_asset`, la forme signée par le wallet principal — et la documentation ne dit pas son schéma de signature (une action signée comme un ordre est une déduction, faute des champs `hyperliquidChain` et `signatureChainId`). C'est donc une capacité du protocole hors du périmètre actuel de l'app, pas une impossibilité : notre signataire ne signe que l'ordre, l'annulation, la modification et le levier, et l'utilisateur fait ce transfert dans l'app de Hyperliquid. Aucun transfert, automatique ou non, ne s'ajoute sans décision explicite de Vincent (2026-11-19). En unifié, un seul solde USDC sert les perpétuels de Hyperliquid et ceux d'un dex nommé par la documentation (« XYZ perps ») ; que cela vaille pour tout dex HIP-3 est une déduction | Un ordre HIP-3 sur un compte standard, sans puis avec USDC sur ce dex ; si l'app de Hyperliquid déplace elle-même ce solde en mode standard : non vérifié |

Portfolio margin est refusé avec sa raison. Le mode « DEX abstraction », abandonné par Hyperliquid (documentation des
modes de compte), n'est pas un mode servi : le contrôle préalable de la bascule le refuse (PR #1426) ; le relais le lit
aujourd'hui comme un compte standard — à aligner au lot L7.

**Ce qui reste à prouver pour le mode standard** : (1) les cinq vérifications ci-dessus par le chemin signé, sur un
compte dédié en mode standard que Vincent nomme — D1 et D2 sont unifiés ; le GO du 2026-11-18 prévoit déjà ce compte,
nommé avant sa scène ; (2) un marché HIP-3 sur ce compte, avec la limite dite plus haut ; (3) en mode unifié, la valeur
du compte affichée (ligne « Solde »).

## 9 · L'adresse publique, la machine, l'exploitation

### 9.1 L'adresse publique

**Ce que l'adresse ouvre** (amendement 3.7). Le domaine nu sert la page d'accueil et sa sous-page « Beta & risks »,
statiques ; tout autre chemin y redirige (301) vers le même chemin sur `app.`, et `www` vers le domaine nu. L'app,
sur `app.`, ouvre Markets, la liste en colonnes (amendement 3.2), sans connexion demandée pour lire et **sans mot de
passe, à aucun moment**.

| Sans connexion | Avec connexion |
|---|---|
| Strategies › Ideas et Library (catalogue entier), Markets, la page de chaque actif avec son graphique, ses faits et le plan d'une idée | Portfolio et son Journal, Settings, le réglage du risque, « Follow » et « Unfollow », « Copy trade », la préparation et l'envoi d'un ordre |

Sans session, une page personnelle montre l'étape de connexion et rien d'autre ; une action personnelle porte « Connect
to trade » (parcours 1). Le visiteur est servi par l'application partagée, sans session (§4). L'app reste hors des moteurs de
recherche (l'en-tête `noindex` de ses hôtes) ; la page d'accueil porte `noindex` dans ses fichiers jusqu'à l'ouverture,
indexable ensuite (amendement 3.7).

**Aujourd'hui** (relevé du 2026-11-16, lecture seule) : la porte publique (Caddy, TLS) ne sert qu'un dossier statique
sous mot de passe, à un nom dérivé de l'adresse IP ; les pages de l'app ne répondent que sur 127.0.0.1 et se lisent par
tunnel SSH. Rien de l'app n'est donc public.

**Ce qui dépend du nom, et pourquoi il se fixe une fois.**
- **Le signataire.** La clé d'agent vit dans une origine distincte de celle des pages (§5). Sous-domaine du même nom,
  ou second nom : un second nom évite qu'elle partage un processus du navigateur avec les pages ; à trancher avec le
  nom, avant la configuration finale. Changer cette origine fait refaire « Enable trading » à chacun.
- **La connexion.** Le message que le wallet signe porte le domaine, et le wallet doit refuser un message dont le
  domaine n'est pas celui de la page (EIP-4361). La session est un cookie de ce seul hôte. Un seul hôte canonique
  pour l'app : `app.` (amendement 3.7) ; le domaine nu ne sert que la page d'accueil, `www` y redirige.
- **HTTPS.** Caddy obtient et renouvelle seul le certificat dès que l'enregistrement DNS pointe sur la machine et que
  les ports 80 et 443 répondent. **Tout certificat émis est publié dans des journaux publics** (Let's Encrypt) : le nom
  devient trouvable à la minute où il est pointé, avant toute annonce. Pointer le nom n'est pas ouvrir le trading :
  **aucun mot de passe ne ferme l'app** (amendement 3.7), c'est le GO, lu par le code à chaque entrée, qui ferme le
  trading ; l'app se lit dès que le nom pointe, d'où l'ordre du §1 sexies (les noms pointés après les protections qui
  remplacent la porte).
- **Les liens.** Les liens des pages sont relatifs et suivent le nom. Portent le nom en dur : ce que les utilisateurs
  enregistrent et partagent (une idée, un actif), les liens des messages Telegram de Vincent, et la permission de site
  que chaque wallet mémorise.
- **Changer de nom après l'ouverture** coûte : chaque utilisateur se reconnecte et son wallet redemande la permission,
  les liens partagés cassent sauf redirection depuis l'ancien nom, gardé un an. Les comptes, les positions et les
  autorisations de trading ne dépendent pas du nom (elles sont rangées par adresse de compte ; l'approbation de l'agent est une signature au domaine de Hyperliquid, vu
  sur le pop-up du wallet le 2026-11-16).
- **Un nom abandonné est un risque** : qui le reprend peut demander des signatures à nos utilisateurs. Renouvellement
  automatique, sur le compte de Vincent.

**Ce qui reste à choisir, par Vincent.**

| Choix | Recommandation |
|---|---|
| Le nom et son extension | À choisir ensemble avant la configuration finale. Disponibilité non vérifiée à ce stade : une recherche envoie le nom à un service extérieur, elle se fait avec lui |
| Où vit l'app sous ce nom | ~~Sur le domaine nu, puisqu'il n'y a pas de vitrine ; aucun sous-domaine `app.`~~ — **Décidé par Vincent le 2026-11-24** : sur `app.`, la page d'accueil sur le domaine nu (amendement 3.7) |
| Titulaire et registrar | Son compte, à son nom, double authentification et renouvellement automatique ; comme la console du VPS, l'agent n'y a pas la main |
| L'adresse des vérifications Testnet | Aucune adresse publique : la copie Testnet reste lue par tunnel. Si un essai de wallet exige une vraie origine, un sous-domaine fermé par mot de passe, ratifié avec `deploy/` |

**Quand.** La construction n'a pas besoin du nom : l'hôte est **un seul réglage**, lu au démarrage par la
connexion, les cookies et les liens absolus ; un nom écrit en dur dans le code fait échouer un test. Le nom est choisi,
puis acheté par Vincent, **avant la configuration finale de l'ouverture et avant la première signature d'un wallet
de navigateur sur la porte publique** (§12). Ordre : charge simulée → décision sur la machine (§9.2) →
nom → DNS pointé sur la machine définitive, porte fermée → certificat → preuves → GO d'ouverture. Pointer le nom avant
de savoir quelle machine sert la bêta oblige à le déplacer ; c'est possible (durée de vie DNS courte), pas souhaitable.
Coût : celui d'un nom de domaine à l'année, lu chez le registrar au moment du choix ; non relevé ici.

### 9.2 La machine et la capacité

La charge est celle de pages et de préparations, sans négociant par compte : un compte inscrit et absent ne
coûte ni processus ni lecture. Cent comptes inscrits et des dizaines simultanés sur le VPS actuel (1 vCPU, 961 Mo)
sont une **estimation**, pas une mesure. La preuve est la charge simulée du §11.4. **Aucun achat sans la décision de
Vincent**, prise sur cette mesure ; si elle le demande, l'option reste une machine pour la bêta (2 vCPU, 4 Go,
10,49 € HT par mois), avec sa propre adresse IP. La copie du code qui sert la bêta est figée sur le commit ouvert,
distincte de celle qui reçoit chaque commit de `main` sous l'autorisation permanente Testnet. **Les deux
environnements ne partagent rien qui s'écrive** : chacun a sa racine de données, ses sessions, ses services, son
utilisateur du système et ses droits — aujourd'hui les unités écrivent toutes sous la même racine fixe
(`deploy/openinterests-momentum-trader.service:23`, `openinterests-markets-facts.service:13`). Une même adresse
utilisée sur les deux réseaux y a deux états distincts. Une mise à jour de la copie Testnet ne peut ni lire ni
modifier l'état, les préparations ou les sessions de la bêta : c'est une preuve du §11. La porte publique ne
sert qu'une liste fermée de routes ; l'éditeur de stratégies, l'admin et les routes de diagnostic n'y répondent pas ;
les processus exposés ne tournent pas en root. Tout changement de `deploy/` est ratifié par Vincent.

### 9.3 L'exploitation continue

L'application tourne sur le serveur, sans l'ordinateur de Vincent ni une session Claude. **Quand notre serveur est
arrêté, les ordres et les protections acceptés par Hyperliquid continuent sans nous** ; personne ne peut préparer,
modifier ni fermer par nos pages — l'utilisateur garde Hyperliquid, où son compte et « Revoke » restent à sa main.

| Interruption | Détection | Reprise |
|---|---|---|
| Un service s'arrête sur une erreur | Relance par systemd ; échecs répétés : alerte à Vincent | Seule dans le cas courant ; sinon intervention |
| La machine redémarre | Signal externe manquant, puis message de reprise | Tous les services repartent seuls ; les réservations et les séquences en cours sont relues (§6.6) |
| La machine est éteinte ou coupée du réseau | Le service extérieur prévient Vincent sans passer par la machine | Aucune sans l'hébergeur ou lui ; restauration sur une machine vide, durée mesurée |
| La porte publique ou le signataire ne répond plus | La machine interroge ses propres adresses publiques | Certificat renouvelé seul ; sinon intervention |
| Hyperliquid ne répond pas, ou lentement | Lectures en échec : état dit inconnu, jamais à plat | Aucun relais avant relecture |

Relevé du 2026-11-16 sur la machine actuelle, à corriger avant l'ouverture : le signal externe
(`scripts/machine/heartbeat.py`) n'a jamais été activé ; sur Testnet, un service en échec est écrit au registre et non
envoyé. Aucune disponibilité n'est promise : une seule machine, Vincent seul prévenu, aucune astreinte ; les
utilisateurs n'ont aucune notification.

## 10 · Deux chantiers, budget, organisation

### 10.1 Chantier 1 — Accès au compte et trading Mainnet

| Poste | Lignes, tests compris |
|---|---|
| Connexion par le wallet, sessions, changement de wallet, retour sur l'idée | 450 – 700 |
| « Enable trading » : signataire dans son origine, agent nommé 180 jours, fin, renouvellement, « Disable », « Revoke » | 550 – 900 |
| Préparation côté serveur : action exacte, contrôles repris du négociant et rejoués au relais, vérification par le navigateur, issue relue | 900 – 1 450 |
| État durable par compte et par marché : réservations, lien entre une entrée et ses protections, séquences, arrêt des entrées | 400 – 700 |
| Rapprochement du journal en lecture seule | 250 – 400 |
| Séquence d'entrée et son nettoyage, entrée immédiate, entrée en limite, les six gestes de gestion et leurs issues partielles | 1 000 – 1 750 |
| Les états d'une protection | 150 – 250 |
| Mode unifié | 300 – 800 |
| Écrans (UX-B1, UX-B2) | 450 – 650 |
| **Total** | **4 450 – 7 600** |

### 10.2 Chantier 2 — Service multi-utilisateur, capacité, organisation

| Poste | Lignes |
|---|---|
| Le compte comme donnée : routes, valeurs globales des pages, un essai par route avec la session d'un autre | 900 – 1 500 |
| Rendu commun une fois, part du compte à la demande ; cache commun des lectures de marché | 400 – 700 |
| Données communes, catalogue et suivi | 350 – 600 |
| **Stratégies personnelles** (complément 3.1, §4.4) : propriétaire, éditeur derrière la session, noms et identifiants par propriétaire, idées privées, duplication, vérifications du Builder bornées, quotas, passe horaire bornée, essais entre comptes | 1 100 – 2 400 |
| **Publication** (complément 3.1, §4.4) : visibilité, publier et retirer, page publique en lecture seule, suivre et dupliquer la stratégie d'un autre, idées selon la visibilité, effets d'un retrait, retrait par l'exploitant, essais entre comptes | 300 – 700 |
| Ouverture, adresse publique, environnements séparés, exploitation | 300 – 500 |
| Charge simulée isolée | 450 – 800 |
| Organisation cible (§10.3) | 700 – 1 200 |
| **Total** | **4 500 – 8 400** |

**Reste à construire : 8 950 – 16 000 lignes · 45 à 80 jours · arrêt au 104e jour après le premier commit** — dont
1 400 – 3 100 lignes et 7 à 16 jours pour le complément 3.1 : stratégies personnelles 1 100 – 2 400, publication
300 – 700, puis 3 à
5 jours de porte. Estimation par postes, non relevée fichier par fichier. La faisabilité, déjà faite, a coûté 1 257
lignes jetables, hors de ce total. Le chantier 2 et la connexion ne dépendent d'aucun essai et commencent les
premiers ; le trading commence après UX-B1 et après la première porte d'essais signés (§6.3). Le nombre de PR n'est pas un objectif.

### 10.3 L'organisation cible du code

```
src/openinterests/
  app/         le service web et les pages
  account/     connexion, session, données personnelles, Profil et risque
  market/      réseau, lectures et leur budget, bougies, faits, captures, graphique
  ideas/       stratégies, moteur, idées
  orders/      plan, tailles et prix, préparation, construction des actions, états d'un trade
  execution/   le négociant, la chaîne d'approbation, le transport
  simulation/  le pilote paper et ses modèles
  notify/      Telegram
```

Relevé `v7/RELEVE-ORGANISATION.md` : 179 modules sur 200 sont exécutés, rien n'est démontré inutilisé. Découpage :
1. **D'abord, sans rien déplacer** : l'empreinte du chemin d'ordre refuse un fichier listé absent (elle l'ignore
   aujourd'hui, `campaign.py:373` : un module d'ordre déplacé en sortirait sans bruit) ; un test fixe, par service, la
   liste des modules atteints.
2. **Un déplacement mécanique** des modules ni mutés ni porteurs d'un écran validé — marché, lectures, bougies,
   simulation —, sans changement de comportement.
3. **Les pages, en une fois**, avec le réépinglage de leurs clés d'écrans validés dans le même commit : une seule
   ratification de Vincent.
4. `account/` et `orders/` naissent à leur place ; les tailles et prix y viennent de `testnet.py`, avec leurs entrées
   de mutation.
5. **L'exécution** bouge en une fois à la porte Mainnet, où la campagne complète de mutations est rejouée de toute
   façon.

Les noms qui vivent sur le serveur — dossiers de données, unités, variables — restent. Chaque déplacement part quand
aucune PR n'est ouverte sur les fichiers touchés, est fait par une seule session, et fournit le script de renommage
aux branches ouvertes. Preuves à chaque pas : suite rapide, écrans comparés au pixel, parcours dans le navigateur, test
de l'empreinte, journaux existants relus, anciens liens suivis.

## 11 · Critères de construction — ce qui doit être observé

Chaque critère est une observation datée, au stade dit. La faisabilité n'en acquiert aucun pour le produit : ses
scripts sont jetables.

1. **Isolation.** Chaque route de compte essayée avec la session d'un autre : refus partout ; une route nouvelle sans
   cet essai fait échouer la suite. Le changement de wallet du §4.2. Aucune page commune ne porte une valeur de compte.
   Les substitutions de compte et de contenu entre préparation et signature sont refusées par le signataire
   (cohérence avec le résumé du serveur) ; entre l'écran et la préparation, par le serveur (devis affiché, chiffres
   inchangés). Ni l'un ni l'autre n'est le consentement de l'utilisateur, qui est son geste à l'écran ; et une
   signature obtenue reste utilisable directement chez Hyperliquid jusqu'à son échéance (trente secondes au plus), hors
   de notre relais (amendement 3.4). De l'extérieur, seules les routes d'utilisateur répondent. **Stratégies personnelles** : les preuves
   d'autorisation du §4.4, chacune un test qui échoue sans le contrôle.
2. **Signature.** Les essais du prototype rejoués sur le signataire du produit, sur de vrais sous-domaines ou noms en
   HTTPS, et sur Chromium, Firefox et Safari : extraction depuis une page compromise, types d'action refusés, arrêt à
   la fin de session — la reconnexion exigeant une signature du wallet —, échéance bornée, signature gardée refusée
   après son échéance. Le cas du serveur compromis est dit, pas défendu.
3. **Mode unifié et mode standard.** Les vérifications du §8 sur un compte unifié et sur un compte standard, par le
   chemin signé ; la valeur du compte affichée dans chaque mode ; un marché HIP-3 sur un compte standard (amendement 3.5).
4. **Charge simulée**, sur une machine isolée de la taille du VPS, sans clé ni ordre réel : un faux Hyperliquid qui
   applique ses plafonds, des latences, des erreurs, des remplissages partiels et des issues incertaines ; cent comptes
   simulés ; vingt confirmations dans la même seconde pendant que d'autres comptes ferment et protègent, le rendu de la
   minute et la passe horaire en même temps ; Hyperliquid lent puis muet, redémarrage pendant une confirmation, disque
   plein. **Seuils fixés avant l'essai** : aucune fermeture ni protection refusée ou retardée de plus de cinq secondes
   au 95e centile ; les entrées au-delà du budget refusées avec leur raison ; aucune réponse portant la valeur d'un
   autre compte ; jamais deux entrées sur un marché depuis deux navigateurs, jamais une action relayée hors de sa
   réservation ni après l'arrêt des entrées du compte, numéros d'ordre sans doublon, y compris après un redémarrage ;
   un trade entièrement exécuté en l'absence de l'utilisateur rapproché ensuite, sans aucune action ; **la passe
   horaire avec cent comptes et cinq stratégies actives chacun, sur un historique d'idées représentatif** : elle finit
   dans son délai ; le temps, la mémoire et les lectures du disque sont relevés ; aucun compte ne prend la part des
   autres ; **vingt « Check » du Builder lancés ensemble** pendant la passe et pendant des confirmations ne retardent
   ni une fermeture ni la passe ; les quotas du §4.4 sont arrêtés sur ces résultats ; une action
   préparée puis devenue inadmissible — idée terminée, prix passé au-delà du stop — refusée au relais. L'essai échoue si
   un seuil n'est pas tenu.
5. **Ordres, sur Testnet, comptes dédiés** — à rejouer sur le code du produit, chacun concluant seulement si le seuil
   est constaté franchi et les remplissages de l'ordre lui-même lus : les dix scénarios de la faisabilité ; **d'abord, à la
   première porte**, ce que le §6.3 ne tient pas pour acquis — stop de position seul posé à plat, prise de profit
   attachée seule, stop puis prise de profit franchis à plat suivis du remplissage, reste d'une limite se remplissant
   après un retour à zéro — et l'échéance d'une annulation, d'une modification et d'un levier (§5) ; puis : la
   séquence d'entrée interrompue après les protections, avec une position préexistante, avec deux préparations, avec
   une entrée refusée ; « Modifier un ordre » sur Entry, Stop et Target — stop éloigné puis rapproché —, interrompu après
   chaque étape, le risque de ce qui peut se remplir calculé à chaque état ; avec un remplissage pendant le changement ; « Close » avec un reste d'entrée, annulation incertaine ; un stop déclenché dans un carnet
   mince ; chaque geste interrompu à chaque étape, navigateur fermé ; deux déplacements successifs du stop.
6. **Environnements.** Une mise à jour de la copie Testnet, puis ses services en marche : aucun fichier, aucune
   session ni aucune préparation de la bêta lu ou modifié ; constaté sur la machine, par les droits du système.
7. **Reprise après incident.** Redémarrage du service puis de la machine : réservations, séquences et arrêt des entrées
   relus ; rien n'est doublé. Restauration depuis la sauvegarde sur une machine vide, durée mesurée. Signal externe
   coupé : délai jusqu'à l'alerte reçue par Vincent.
8. **La chaîne de qualité en vigueur** (`docs/LIVRAISON.md`) : mutations ciblées sur les constructeurs d'actions et les
   contrôles déplacés ; campagne complète sur le commit ouvert ; revue du code par Codex, adverse sur l'isolation, la
   signature et les ordres ; revue de sécurité du diff ; parcours suivis dans le navigateur ; une validation d'écrans =
   un commit ; le produit servi relu après chaque déploiement. Ces vérifications sont internes et ne valent pas un
   test d'intrusion.
9. **Les preuves Mainnet.** Rien de ce mandat n'a été observé sur Mainnet. Avant l'ouverture, chacune à sa porte :
   « Enable trading » depuis un wallet de navigateur sur le vrai nom ; l'entrée immédiate et ses protections, une
   limite et ses protections de position, la gestion et la clôture — le trade de Vincent par la page publique ; le
   solde et la liquidation d'un compte unifié réel et d'un compte standard réel (amendement 3.5) ; une idée sur un marché que Testnet ne traite pas ; la campagne
   complète de mutations. Ce qui ne peut pas être prouvé avant est écrit dans le risque à accepter.

## 12 · Les portes

| Porte | Ce qu'elle demande à Vincent |
|---|---|
| Ratification de ce mandat | Autorise la construction, rien d'autre |
| UX-B1, UX-B2 | Validation des maquettes, puis des vrais écrans |
| Réépinglage des clés d'écrans des pages déplacées | Une ratification, avec la preuve « aucun changement visible » |
| Première porte d'essais signés, sur les comptes dédiés Testnet (§6.3, §5), puis les suivantes | Son GO, et les gestes de wallet de l'annexe |
| Changements de `deploy/` | Ratification, comme toujours |
| Nom de domaine, et origine du signataire | Son choix, puis son achat sur son compte, avant la configuration finale |
| Surveillance externe | La création du contrôle chez le service extérieur, son geste ou son accord |
| Achat d'une machine | Sa décision, seulement si la charge simulée le demande |
| Contrat de capital, révision R7 | « L'utilisateur » remplace Vincent ; la clé d'agent vit dans son navigateur ; aucun automatisme ; le dépôt et le retrait sont ses gestes. Révision hashée, décidée par lui |
| Son propre trade Mainnet par la page publique | Après la campagne complète |
| **Acceptation du risque Mainnet** | Décision explicite avant l'ouverture, sur les résultats du §11 : le §5 en entier ; les cinq écarts du §6.3 et la fenêtre de « Close » (§6.4) ; les pertes du §6.7 ; une seule machine sans astreinte ; aucune épreuve par un tiers |
| Les noms pointés (domaine nu, `app.`) | Son geste DNS, une fois la limite de connexion par adresse IP, le rendu borné des pages d'actif avec son plafond par adresse et la garde du profileur dans le candidat qualifié, prouvés, ou acceptés tels quels par lui ; l'app se lit dès lors sans mot de passe, le trading fermé par le code (amendement 3.7) |
| Ouverture | Son GO nommant le commit et le nom (`https://app.openinterests.trade`) ; jusque-là, aucun compte n'entre, sauf ceux de l'essai privé dans ses bornes (amendement 3.7 : aucun mot de passe, le GO seul) |

## 13 · Limites observées, et ce qui reste non vérifié

*Mis à jour par l'amendement 3.5 (2026-11-19). Chaque observation dit quoi, où, quand, et sa limite. Dossiers cités
sous `openinterests-reviews/57-beta-mainnet-cadrage/`.*

**Limites communes à tout ce qui suit** : Testnet seulement ; les comptes dédiés D1 et D2, **tous deux en mode
unifié** — aucun compte standard n'a encore tradé par le chemin signé ; ETH et SUI (faisabilité), ETH (porte
d'essais), AVAX (scènes), aucun marché HIP-3 ; **une observation par question** ; un seul navigateur, des ports locaux
de ce Mac (`localhost`), ni vrai nom ni HTTPS ; depuis la faisabilité, aucun remplissage partiel tenu. Rien sur
Mainnet.

### Ce qui est observé

- **La faisabilité** (2026-11-16, `faisabilite/BILAN-FINAL.md`) : deux marchés (ETH, SUI) ; des ordres de 11 à 17 $ ;
  scripts jetables. Sept rapports sur dix-neuf écartés pour des défauts de scénario, listés au bilan. Ses agents d'essai
  sont retirés (relu le 2026-11-18).
- **La première porte d'essais signés** (2026-11-17, 20:03 – 20:17 UTC, `porte-essais-signes/BILAN.md`, 34 ordres) :
  l'agent d'un compte unifié **ne peut pas retirer** (S0) ; un **stop de position seul est accepté à plat** et, provoqué,
  vend exactement la part tenue (S1) ; une **prise de profit attachée seule** à une limite est acceptée — l'acceptation
  seulement (S2) ; **l'échéance est respectée** par l'annulation, l'annulation par `cloid`, la modification et le levier
  (S6) — avec l'ordre de la faisabilité, les cinq types du signataire ; un ordre de moins de 10 $ est refusé. *Limite
  propre* : la signature venait du SDK officiel, pas du navigateur ; ETH seulement.
- **Scène L1, « Enable trading »** (2026-11-18 ≈ 09:44 UTC, D2, tête `1d4cff64` de #1397, `trading/SCENE-L1.md`) :
  l'approbation de l'agent nommé, signée par le wallet de Vincent sur la chaîne de sa session, est acceptée
  (`validUntil` ≈ 180 jours) ; une première action, le levier, signée par la clé du navigateur et relayée ; aucune
  seconde fenêtre de wallet.
- **Scène L2, l'entrée immédiate puis « Close »** (≈ 10:29 UTC, D2, AVAX, tête `86c2c682` de #1407,
  `trading/SCENE-L2.md`) : le stop et la Target de la position posés puis l'entrée `Ioc` — 1,74 AVAX, marge isolée
  10× ; « Close » ramène D2 à plat, stop et Target retirés (preuve à plat à 10:31 UTC) ; aucune fenêtre de wallet.
- **Scène L3 + L4, la limite et les gestes de gestion** (après-midi, D2, AVAX, tête `5d8be35f` de #1412,
  `trading/SCENE-L3.md`) : une limite avec le stop de position seul et sa Target attachée, relus chez Hyperliquid ;
  « Modify order » — stop éloigné, stop rapproché (taille recalculée au risque confirmé), Entry — conforme ; une entrée
  immédiate dont le stop est retiré dans l'app de Hyperliquid : « Set stop › » sur la position, « New orders paused » sur
  un autre marché ; « Set stop », « Move stop », « Move target » ; « Reduce » refusé sous les 10 $ de Hyperliquid ;
  « Close » ; D2 à plat. **Six défauts relevés par Vincent** (un état dépassé redessiné, « Closing… » absent, la fenêtre
  de prix ouverte pendant l'attente, la lenteur, « New orders paused » peu visible, une Target modifiée absente de
  l'historique), corrigés dans #1410 et #1412 avant leur merge, tests d'abord ; le sixième est expliqué : le geste a été
  refusé à l'appui, rien n'est parti — sa raison n'avait pas été journalisée, elle l'est désormais.
- **Les délais mesurés** (2026-11-18 ≈ 19:50 UTC, D2, AVAX, après le correctif de rapidité `00b79897` ; journal
  `orders timing` du service, extrait dans `trading/reports/timing-2026-11-18.log`) : de l'appui à l'état final, une
  limite **3,9 s**, « Modify order » sur le stop (trois actions signées) **5,1 s**, une annulation **4,2 s**. Chaque
  envoi à Hyperliquid prend **≈ 0,93 – 1,02 s** — c'est le temps de Hyperliquid, pas le nôtre ; chaque lot de lectures
  ≈ 0,25 – 0,47 s. *Limite* : une mesure par geste, Testnet, depuis ce Mac.
- **La revue de sécurité indépendante** (Fable, 2026-11-18, `trading/REVUE-SECURITE-FABLE-2026-11-18.md`) : aucun
  bloquant ; quatre points importants — les contrôles d'une entrée contournables par des préparations répétées (I1),
  « vérifié contre l'écran » non tenu (I2), l'agent d'un script approuvé à la place du nôtre (I3), deux réglages de
  réseau jamais comparés (I4) — et quatre mineurs, fermés par #1417 ; I2 est dit tel qu'il est par l'amendement 3.4.
  *Non vérifié par elle* : le comportement de Hyperliquid sur un `cloid` réutilisé ; le signataire sur de vrais noms en
  HTTPS, Firefox et Safari ; la politique de contenu appliquée (lot L6, PR #1425, ouverte) ; le paquet du signataire
  non reconstruit depuis ses sources.

### Ce qui n'est pas observé

Les scénarios de la porte restés sans observation sont clos sans nouveau montage, sur décision de Vincent
(2026-11-17, 20:35 UTC : « Clôture les scénarios dont les tentatives sont épuisées, sans nouveau montage ») : sur
Testnet, des robots prennent tout ordre posé dans l'écart, et ni la porte ni les scènes n'ont pu tenir un remplissage
partiel. **Cette clôture est celle de la porte, pas une dispense de preuve** : le §11.5 exige toujours ces scénarios
sur le code du produit, seuil constaté franchi et remplissages lus (la campagne L9, encore à jouer) ; les tests sur le
faux Hyperliquid ne les remplacent pas ; ce qui ne pourra pas être observé avant l'ouverture passe au fichier des
risques, à décider explicitement (§11.9, §12). Seuls le stop de position seul, la Target attachée seule et l'échéance
des signatures, préalables du §6.3 aux écrans de trading, sont établis (ci-dessus).

- **Les remplissages partiels sur le code du produit** — la faisabilité en a tenu (§6.2, §6.3), pas la porte ni les
  scènes : le stop seul sur un partiel (S1) ; la Target attachée en attente pendant un partiel,
  son déplacement, son déclenchement à l'ordre complet (S2) ; l'écran 09 ; « Move stop » et « Reduce » refusés pendant
  un partiel — couverts par les tests sur le faux Hyperliquid, pas vus ; la campagne L9 (la campagne Testnet du §11.5)
  reste prévue pour les observer.
- Le reste d'une limite rempli après un retour à zéro (S5, cas 2 du §6.3) ; un stop puis une prise de profit de position
  franchis à plat, puis l'entrée remplie (S4 a et b ; cas 3) ; stop et prise de profit de position posés à plat puis une
  entrée immédiate **partielle** (S7) ; un stop déclenché sans liquidité (cas 4) ; qu'une protection attachée modifiée
  reste en attente.
- La prise de profit à cours limité (S3) : non observée, et plus requise — la Target est au marché, décidé par Vincent
  le 2026-11-17 (§2).
- Un « Reduce » réussi : sous le plafond de 20 $ du GO, toute part laisse moins de 10 $.
- Une séquence interrompue navigateur fermé (écran 11) : tenue par les tests, pas attrapée à la main.
- **Un compte standard** par le chemin signé ; **un marché HIP-3** (PR #1423, ouverte) ; la valeur du compte affichée
  en mode unifié (§8).

**Une correction du bilan de la porte.** `porte-essais-signes/BILAN.md` §4 dit les cas 2 et 3 du §6.3 « déjà nommés à
l'écran ». Seul le cas 2 l'est (amendement 3.2, point 3). Le cas 3 — S4a, un stop de position franchi à plat puis
l'entrée remplie — n'a **rien à l'écran**, par décision de Vincent (GO du 2026-11-18, point 3) ; il est au fichier des
risques, à décider.

### Ce qui n'est ni mesuré ni vérifié

- **Non mesuré** : le calcul d'un jugement de stratégie, le coût d'un « Check » du Builder, donc le nombre de
  stratégies actives et de vérifications que la machine tient ; l'estimation des stratégies personnelles vient d'un
  relevé d'agent classé par taille, non relu ligne à ligne.
- **Non vérifié** : que l'API de Hyperliquid reste ouverte aux navigateurs ; le signataire sur de vrais noms, Firefox
  et Safari (lot L10) ; que le wallet créé par Privy remplisse les deux signatures du §5 sans son interface React ; la
  capacité, objet de la charge simulée ; la disponibilité et le prix d'un nom ; la restauration ; tout Mainnet.
- Les fourchettes de lignes sont des estimations par postes.
- ETH et SUI restent « indéterminés » sur le compte Testnet de Vincent depuis le 2026-11-12, sans effet sur ce mandat.

## Annexe · Les gestes du wallet de Vincent pour des essais signés (Testnet seulement)

1. Deux adresses dédiées dans son wallet ; celles du 2026-11-16 (D1, D2) peuvent resservir.
2. Les alimenter en USDC de Testnet depuis son compte d'essai (un envoi signé par son wallet).
3. Sur `app.hyperliquid-testnet.xyz`, page API, connecté au compte dédié : **coller l'adresse d'agent fournie**, sans
   « Generate », sous son nom, pour 7 jours. Les clés d'essai restent sur la machine des essais, jamais affichées.
4. À la fin : retirer les agents ; les comptes sont relus sans position ni ordre avant de clore.

Vingt dollars au plus par ordre ; aucun compte habituel ne trade ; aucun geste Mainnet.
