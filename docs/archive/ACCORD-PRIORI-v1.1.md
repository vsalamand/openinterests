# Accord de fourniture de données — OpenInterests vers Priori

**Version 1.1 — 16 août 2026**
Contre-proposition d'OpenInterests sur la v1.0 rédigée par Priori.
Sans valeur juridique. Document de travail entre deux projets du même
propriétaire, destiné à figer les attentes de part et d'autre.

**Ce qui change depuis la v1.0**, dans l'ordre d'importance :
1. §6 — le mécanisme d'accès est nommé, pas seulement son intention.
2. §5 — « jamais purgé » est distingué de « sauvegardé », et la
   sauvegarde devient une garantie explicite.
3. §4 — l'export §2.2 déclare sa dépendance au pipeline de briefs.
4. §2.3 — le hash porte sur le contenu décompressé (le gzip n'est pas
   déterministe).
5. §4 — date de début ETH corrigée (31 juillet, pas 30).
6. §9 — une demande de calcul est refusée, elle ne résilie plus.

---

## 1. Objet

OpenInterests collecte et expose des **données de marché brutes**.
Priori les consomme pour calculer ses propres signaux et décider de ses
propres allocations.

**OpenInterests ne calcule aucun signal de décision pour Priori.** Ce
point est le principe fondateur de cet accord et ne peut pas être
modifié par un avenant tacite.

---

## 2. Ce qu'OpenInterests fournit

### 2.1 Journal de collecte HIP-3

| | |
|---|---|
| Source | API Hyperliquid, `perpDexs` puis `metaAndAssetCtxs` par dex, natif inclus |
| Périmètre | Tout marché renvoyé par l'API, sans filtrage |
| Cadence de collecte | Horaire |
| Champs | `openInterest` (unités de base), `markPx`, `midPx`, `oraclePx`, `prevDayPx`, `premium`, `funding`, `dayNtlVlm`, `dayBaseVlm`, `impactPxs` |
| Champs statiques | `maxLeverage`, `szDecimals`, dans un fichier de métadonnées séparé |
| Rétention | **Permanente, jamais purgée** (voir §5 sur ce que cela garantit et ne garantit pas) |
| Format d'export | Un fichier par jour contenant les 24 relevés horaires |
| Compression | Le fichier de la veille est gzippé après rotation. Priori tire du `.gz` |

**Sur le champ `premium`** : OpenInterests ne l'a jamais capté à ce
jour (le code existant ne collecte que `funding`). Sa présence dans la
réponse de l'API a été vérifiée par Priori le 16 août 2026 ;
OpenInterests la confirmera à la première collecte réelle. Si l'API ne
le sert pas comme attendu, le champ vaut `null` et le §5 s'applique
(aucune valeur devinée).

### 2.2 Export des données déjà archivées

Prix quotidien, IV et skew 25-delta, Coinbase premium, issus de
`market_history.jsonl`.

**Dépendance à déclarer, et elle n'est pas la même que celle du §2.1**
(ajout v1.1) : ces données sont un **sous-produit du pipeline de briefs
d'OpenInterests**, écrites une fois par jour par le run de 06:30 UTC.
Ce produit est en shadow depuis le 15 août 2026 — l'archive continue de
tourner, vérifié le 16 août — mais la sortie du shadow est une décision
ouverte côté OpenInterests. Si ce pipeline est un jour retiré, le flux
§2.2 s'arrête avec lui.

Le journal §2.1 est autonome et ne porte pas cette dépendance. Les deux
flux n'ont donc pas la même espérance de vie, et Priori en tient compte
dans sa conception.

### 2.3 Intégrité

Chaque fichier exporté porte un hash et une version de format.

**Le hash est calculé sur le CONTENU DÉCOMPRESSÉ du fichier**
(précision v1.1), jamais sur l'archive `.gz` ni sur une métadonnée
séparée. Raison : gzip embarque un horodatage dans son en-tête, donc
recompresser un contenu identique produit des octets différents et
donc un hash différent. Hasher le `.gz` ferait échouer la vérification
du §6 sur un contenu pourtant intact — et le §6 fait s'arrêter Priori
en cas d'échec, ce qui transformerait un détail de compression en
panne.

---

## 3. Ce qu'OpenInterests ne fournit pas

- Aucun calcul de `s_mom`, `s_flow`, `s_fund`, `s_cbp`, `s_risk`, ni de
  `E[r]`
- Aucun paramètre de décision : coefficients, fenêtres, bornes, seuils
- Aucune API ni base de données accessible en direct
- Aucune donnée sur un actif ou une classe non listés en §4

---

## 4. Couverture réelle, telle que mesurée le 16 août 2026

Ce tableau est la partie la plus importante de l'accord. Il évite que
Priori construise sur une couverture supposée. Les chiffres viennent
d'une sonde en lecture seule exécutée sur le VPS le 16 août 2026
(run GitHub Actions `31961194203`).

| Donnée | Actifs couverts | Disponibilité |
|---|---|---|
| OI, funding, premium, prix (Hyperliquid) | **Tous les marchés**, natifs et HIP-3 | Dès démarrage de la collecte |
| Prix quotidien (`market_history.jsonl`) | BTC depuis le **30 juillet 2026**, ETH depuis le **31 juillet 2026** | Immédiate |
| IV et skew 25-delta | **BTC uniquement.** Zéro ligne sur ETH | Immédiate |
| Coinbase premium | BTC et ETH, **avec trous** (13/18 et 12/15 lignes) | Immédiate |

### Conséquences que Priori acte explicitement

**`s_flow` n'est pas calculable avant 90 jours de collecte.** La série
`oi_btc` de `market_history.jsonl` est de l'OI **Binance**, pas
Hyperliquid. Elle ne se raccorde pas à l'historique HIP-3 : changement
de vénue, pas continuation. Aucun raccourci n'existe.

**Le champ `oi_btc` est mal nommé** (précision v1.1) : sur une ligne
`asset=ETH`, il contient l'open interest d'**ETH**, pas de BTC. Nom
hérité de l'époque mono-actif du projet, jamais renommé. Il est en
unités de base, arrondi à l'entier.

**`s_risk` et `s_cbp` ne couvriront jamais que BTC et ETH** dans le
périmètre du présent accord. Sur PAXG, LINK, AAVE, `xyz:GOLD`,
`xyz:NVDA` et tout autre actif, ces deux slots valent `null` de façon
permanente. Étendre les pipelines Deribit et Coinbase à d'autres actifs
serait une demande nouvelle, hors accord.

**Sur les actifs à 4 slots**, Priori recalibre son plafond de
prétention à 150 bps au lieu de 240. C'est une conséquence de
conception assumée, pas un défaut de fourniture.

---

## 5. Ce qui est garanti et ce qui ne l'est pas

### Garanti

- Le principe du §1 ne change pas sans accord écrit des deux côtés
- Les données exportées sont celles réellement collectées, vérifiable
  par le hash
- Une donnée manquante vaut `null`, **jamais une valeur devinée,
  interpolée ou reportée**
- Un changement de format est précédé d'un changement de version et
  d'un préavis à Priori
- **Aucune suppression volontaire** : le journal de collecte ne porte
  aucune logique de purge, de rotation destructrice ou de TTL
- **Sauvegarde hors site quotidienne** (garantie ajoutée en v1.1) : le
  journal de collecte est inscrit dans la sauvegarde quotidienne
  existante d'OpenInterests (07:15 UTC, vers un dépôt distinct du VPS)

### La distinction que la v1.0 laissait passer

« Jamais purgé » garantit qu'OpenInterests **ne supprime rien
volontairement**. Cela ne garantit pas la **durabilité** du fichier :
un disque perdu, un VPS détruit ou une corruption emportent
l'historique, et cet historique est irrécupérable par construction —
c'est toute la raison d'être de cette collecte.

La v1.0 listait « jamais purgé » parmi les garanties sans cette
distinction, ce qui se lisait plus fort que ce que le code livrait.
D'où la garantie de sauvegarde ajoutée ci-dessus. **Elle exige une
action côté OpenInterests** : la sauvegarde quotidienne existante liste
ses fichiers en dur, et un nouveau journal n'y figure pas
automatiquement. L'inscrire fait partie de la livraison de la
feature 1, pas d'un chantier ultérieur.

Le §9 de Priori couvre l'arrêt du **service** (bascule vers sa propre
collecte). Il ne couvre pas la perte de l'**historique**, que rien ne
rattrape.

### Non garanti — best-effort, aucun SLA

- **Aucune disponibilité.** Le VPS peut tomber, l'API Hyperliquid peut
  changer, la collecte peut s'arrêter
- **Aucune complétude.** Un relevé manqué crée un trou. Le trou est
  journalisé, jamais comblé par interpolation
- **Aucun délai de correction** en cas d'incident
- **Aucune exactitude des données amont.** OpenInterests transmet ce
  que l'API renvoie, sans validation ni correction
- **Aucune continuité de périmètre.** Un dex HIP-3 peut disparaître,
  ses lignes cessent
- **Aucune durabilité au-delà de la sauvegarde quotidienne.** Une perte
  survenue entre deux sauvegardes est définitive

Priori conçoit son système en supposant que **chacun de ces points se
produira**. Un trou dans les données ne doit jamais produire une
décision d'allocation silencieusement fausse.

---

## 6. Accès

**Pull par Priori en SSH, sur un accès techniquement contraint.**

OpenInterests ne pousse rien, n'ouvre aucun port supplémentaire, ne
maintient aucun service.

### Le mécanisme, et pourquoi il est écrit ici (révision v1.1)

La v1.0 disait « clé en lecture seule ». Sur une machine Linux, une clé
SSH n'est pas en lecture seule par nature : telle quelle, elle donne un
**accès shell complet**. Or ce VPS porte le fichier d'environnement
d'OpenInterests (clés API de tous ses fournisseurs, jetons de bots,
mot de passe du tableau de bord), ses journaux de cartes privés et
l'intégralité de son système.

Le §7 engage Priori à ne jamais écrire. C'est une **obligation**, donc
une promesse — et une promesse ne borne pas un accès. L'accord nomme
donc le mécanisme :

- un **utilisateur Unix dédié** sur le VPS, distinct de celui qui fait
  tourner OpenInterests ;
- sa clé publique déclarée dans `authorized_keys` avec les options
  `restrict` et une **commande forcée** (`command="…"`, transfert
  contraint type `rrsync` ou sous-système SFTP confiné) ;
- l'accès **confiné au seul répertoire d'export**, sans lecture
  possible du reste du système de fichiers ;
- aucun shell interactif, aucun transfert de port, aucun agent.

Priori ne doit pas *s'engager* à ne rien lire d'autre : il doit être
dans l'**incapacité** de le faire. C'est la seule clause de cet accord
qu'OpenInterests considère comme non négociable.

### Fonctionnement nominal

Un cron côté Priori tire les fichiers de la veille et **vérifie le hash
contre le manifeste** (hash du contenu décompressé, §2.3). En cas
d'échec de vérification, Priori s'arrête plutôt que de continuer sur
une donnée douteuse.

---

## 7. Obligations de Priori

- **Ne jamais écrire** sur le VPS d'OpenInterests. Accès en lecture
  seule, strictement — et techniquement contraint par le §6, l'un ne
  remplaçant pas l'autre
- **Ne pas dépasser un pull par jour** en fonctionnement nominal
- **Ne rien renvoyer** vers OpenInterests : ni signal, ni résultat, ni
  retour de performance. Le flux est unidirectionnel
- **Ne pas traiter une donnée manquante comme un zéro.** Un slot
  indisponible est exclu du calcul et du décompte de slots
- **Gérer les trous, les arrêts et les changements de format** sans
  qu'une décision d'allocation en dépende silencieusement

**Sur le flux unidirectionnel**, qu'OpenInterests tient à souligner
plutôt qu'à amender : cette clause ne protège pas seulement la
propreté de l'architecture. Elle empêche la performance de Priori de
remonter un jour dans la mesure d'OpenInterests, dont toute la
crédibilité repose sur une chaîne de R non contaminée par des
résultats extérieurs. OpenInterests la considère comme un actif de
l'accord, pas comme une contrainte subie.

---

## 8. Garde-fou côté OpenInterests

Le journal de collecte HIP-3 **ne nourrit jamais** un détecteur, une
carte ou un journal de trading d'OpenInterests sans repasser par le
pré-enregistrement du projet.

Il est isolé du pipeline existant. Cet accord ne crée aucune dépendance
d'OpenInterests envers Priori.

**Contrainte d'écriture** (ajout v1.1, trouvée en sondant le VPS) : le
collecteur écrit en **append pur**, sans jamais relire le fichier
existant. Le journal comparable déjà en production relit le fichier
entier à chaque écriture — sans conséquence sur un fichier purgé à 14
jours, fatal sur un journal permanent, la mémoire de cette machine
étant sa vraie contrainte (961 Mo, incident de saturation déjà vécu).
Cette règle appartient à l'accord parce que sa violation ne casserait
pas la collecte bruyamment : elle la tuerait lentement, à mesure que le
fichier grossit.

---

## 9. Ce qui met fin à l'accord

- Décision unilatérale de l'un des deux côtés, sans préavis ni
  justification

**Sur les demandes de calcul de signal** (révision v1.1) : la v1.0
faisait de « toute demande » un motif de résiliation. C'est trop large
— une question ne devrait pas couper un flux de données. Une demande
de calcul est **refusée** au titre du §1, sans autre conséquence. Seule
une mise en œuvre effective sortirait du présent accord, et elle
suppose de toute façon une nouvelle version signée des deux côtés
(§10).

**Priori n'a aucune créance sur la continuité de ce service.** Si la
fourniture s'arrête, Priori bascule sur sa propre collecte. Cette
bascule doit rester possible à tout moment : Priori ne construit aucun
composant qui ne pourrait pas être réalimenté depuis une source
alternative.

---

## 10. Révision

Ce document est révisé si la couverture du §4 change, si le format
change, ou si le principe du §1 est remis en cause.

Toute révision crée une nouvelle version datée. Aucune modification
tacite.

---

**Priori** — v1.0 proposée le 16 août 2026
**OpenInterests** — v1.1 en contre-proposition le 16 août 2026, en
attente de retour de Priori sur les six modifications listées en tête
