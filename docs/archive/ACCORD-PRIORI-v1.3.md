# Accord de fourniture de données — OpenInterests vers Priori

**Version 1.3 — 16 août 2026.** Version de référence, prête à valider.
Sans valeur juridique. Document de travail entre deux projets du même
propriétaire, destiné à figer les attentes de part et d'autre.

**Historique** : v1.0 rédigée par Priori · v1.1 contre-proposition
d'OpenInterests (six modifications) · v1.2 intègre l'acceptation des
six modifications par Priori et sa **réduction de périmètre** (la
FEATURE 2 est abandonnée, l'accord ne porte plus que sur un seul
livrable) · v1.3 précise la **nature bilatérale** de l'accord, sur
demande de Vincent.

**Ce qui change depuis la v1.2**
1. **§1** — l'accord porte sur une intégration bilatérale, pas sur un
   service de données multi-consommateurs. Le flux est construit de
   façon générique (rien de propre à Priori dans le mécanisme), mais
   ça ne fait de personne d'autre un consommateur légitime.
2. **§10** — un second consommateur intégrant ce flux rejoint la liste
   des déclencheurs de révision : l'engagement de stabilité de format
   change de nature au-delà d'un seul lecteur.

**Ce qui a changé depuis la v1.1** (rappel, toujours valable en v1.3) :
1. **§2.2 supprimé** — Priori ne demande plus l'export des données
   archivées de `market_history.jsonl`. Numérotation conservée telle
   quelle pour que la comparaison entre versions reste lisible.
2. **§2.3** — manifeste cumulatif append-only, pour distinguer un
   fichier absent d'un fichier pas encore produit.
3. **§2.1** — heure de rotation fixée ; présence de `premium` vérifiée
   sur les deux univers.
4. **§3** — l'export des données archivées rejoint la liste de ce qui
   n'est pas fourni.
5. **§4** — réduit au flux Hyperliquid, couverture uniforme ; le
   tableau d'exceptions disparaît.
6. **§5** — la sauvegarde étant quotidienne, une perte peut coûter
   jusqu'à 24 heures de relevés ; la disparition d'un CHAMP rejoint les
   discontinuités possibles.

---

## 1. Objet

OpenInterests collecte et expose des **données de marché brutes**.
Priori les consomme pour calculer ses propres signaux et décider de ses
propres allocations.

**OpenInterests ne calcule aucun signal de décision pour Priori.** Ce
point est le principe fondateur de cet accord et ne peut pas être
modifié par un avenant tacite.

**Cet accord porte sur une intégration bilatérale, pas sur un service
de données multi-consommateurs** (précision v1.3). Le mécanisme est
construit de façon générique — rien dans le code, les noms de fichiers
ou l'accès n'est propre à Priori — mais cette généricité est de
l'hygiène de conception, pas un engagement envers un tiers. En
particulier, les garanties du §5 (pas de purge, sauvegarde, hash) et
les obligations réciproques des §7-8 lient **OpenInterests et Priori**,
et seulement eux. Un futur second consommateur ne bénéficie d'aucune de
ces clauses par défaut — il fait l'objet d'un nouvel accord, pas d'une
adhésion au présent document.

---

## 2. Ce qu'OpenInterests fournit

### 2.1 Journal de collecte HIP-3 — le seul livrable

| | |
|---|---|
| Source | API Hyperliquid, `perpDexs` puis `metaAndAssetCtxs` par dex, natif inclus |
| Périmètre | Tout marché renvoyé par l'API, sans filtrage |
| Cadence de collecte | Horaire |
| Champs | `openInterest` (unités de base), `markPx`, `midPx`, `oraclePx`, `prevDayPx`, `premium`, `funding`, `dayNtlVlm`, `dayBaseVlm`, `impactPxs` |
| Champs statiques | `maxLeverage`, `szDecimals`, dans un fichier de métadonnées séparé, mis à jour seulement quand une valeur change |
| Rétention | **Permanente, jamais purgée** (voir §5 sur ce que cela garantit et ne garantit pas) |
| Format d'export | Un fichier par jour, contenant les 24 relevés horaires du jour (00:00 à 23:00 UTC) |
| Rotation et compression | **01:00 UTC** : le fichier de la veille est clos, gzippé, et sa ligne est écrite au manifeste. Priori tire du `.gz` |

**Sur l'heure de rotation** : Priori acceptait n'importe quelle heure
entre 00:00 et 06:00 UTC, le seul impératif étant que rotation,
compression et manifeste soient terminés avant le pull (~07:00).
**01:00 UTC** est retenu — assez tard pour que le relevé de 23:00 soit
écrit, à l'écart de la régénération événementielle d'OpenInterests
(~00:10 UTC), et six heures avant le pull. Changer cette heure suit
le §10 (nouvelle version, pas de modification tacite).

**Tous les champs sont collectés, y compris ceux que Priori n'utilise
pas.** Priori n'exploite que `markPx`, `openInterest`, `premium` et
`funding`, mais demande explicitement la liste complète. La raison est
celle qui fonde déjà le « aucun filtrage de marché » : le coût marginal
est nul, et **un champ non collecté aujourd'hui n'aura jamais
d'historique**. `impactPxs` en particulier porte une information de
profondeur de carnet qui n'existe nulle part ailleurs.

**Sur le champ `premium`** : la v1.1 notait qu'OpenInterests ne l'avait
jamais capté et le confirmerait à la première collecte. **Priori l'a
vérifié en direct le 16 août 2026, sur les deux univers**, sans
paramètre supplémentaire :

```json
// perp natif, BTC
{ "funding": "0.0000125", "openInterest": "44499.82624",
  "premium": "-0.0003774195", "markPx": "63035.0" }

// dex HIP-3 xyz, XYZ100
{ "funding": "0.00000625", "openInterest": "7765.9192",
  "premium": "0.0001164299", "markPx": "30064.0" }
```

Point de dépendance, signalé par Priori et à connaître des deux côtés :
depuis l'abandon de la FEATURE 2, `premium` est le seul champ
alimentant l'un des signaux de Priori. S'il disparaissait de l'API, le
signal disparaîtrait avec lui — cas couvert par le §5. Le repli
(reconstruire l'écart depuis `funding` moins le taux de base du dex)
est du ressort de Priori ; **aucune action n'est demandée à
OpenInterests sur ce point.**

### 2.2 — SUPPRIMÉ en v1.2

L'export des données archivées de `market_history.jsonl` (prix
quotidien, IV et skew 25-delta, Coinbase premium) **n'est plus
demandé**. Priori a jugé que la couverture inégale entre actifs —
options sur BTC seul, Coinbase premium avec trous, rien ailleurs —
imposait à son système trois mécanismes conçus uniquement pour la
gérer, pour deux signaux couvrant deux actifs sur quinze.

La section est laissée vide plutôt que renumérotée, pour que la
comparaison avec les versions précédentes reste lisible.

**Deux conséquences directes, toutes deux favorables** : la dépendance
au pipeline de briefs d'OpenInterests, que la v1.1 signalait comme une
espérance de vie différente, **disparaît entièrement** — le journal
§2.1 est autonome et c'est désormais le seul flux. Et le tableau
d'exceptions de couverture du §4 disparaît avec elle.

### 2.3 Intégrité

Chaque fichier exporté porte un hash et une version de format.

**Le hash est calculé sur le CONTENU DÉCOMPRESSÉ du fichier**, jamais
sur l'archive `.gz` ni sur une métadonnée séparée. Raison : gzip
embarque un horodatage dans son en-tête, donc recompresser un contenu
identique produit des octets différents et donc un hash différent.
Hasher le `.gz` ferait échouer la vérification du §6 sur un contenu
pourtant intact — et le §6 fait s'arrêter Priori en cas d'échec, ce qui
transformerait un détail de compression en panne.

**Manifeste cumulatif** (ajout v1.2, demandé par Priori) : un fichier
unique, **append-only**, une ligne par jour produit, portant la date,
le hash du contenu décompressé et la version de format.

La raison est juste et vaut d'être écrite : un hash par fichier permet
de détecter un fichier **corrompu**, jamais un fichier **absent**. Sans
manifeste cumulatif, l'absence du fichier du jour N est indistinguable
entre « pas encore produit » et « perdu » — deux situations qui
appellent des réactions opposées, attendre ou signaler un trou
définitif. Le manifeste transforme une ambiguïté silencieuse en signal
explicite, pour quelques lignes de code.

Le manifeste est écrit à la rotation (01:00 UTC), après la compression,
de sorte qu'une ligne présente au manifeste garantit un fichier
complet.

---

## 3. Ce qu'OpenInterests ne fournit pas

- Aucun calcul de `s_mom`, `s_flow`, `s_fund`, `s_cbp`, `s_risk`, ni de
  `E[r]`
- Aucun paramètre de décision : coefficients, fenêtres, bornes, seuils
- Aucune API ni base de données accessible en direct
- **Aucun export des données archivées d'OpenInterests** (ajout v1.2) :
  ni prix quotidien, ni IV, ni skew 25-delta, ni Coinbase premium, ni
  aucun autre contenu de `market_history.jsonl`. Un enrichissement de
  ce type serait une demande nouvelle, sans effet sur le présent accord
- Aucune donnée hors du flux Hyperliquid décrit en §2.1

---

## 4. Couverture

**Uniforme, et c'est le point de la réduction de périmètre.** Le flux
§2.1 sert `markPx`, `openInterest`, `premium` et `funding` sur **tous
les marchés** renvoyés par l'API Hyperliquid, natifs et HIP-3, sans
exception ni cas particulier. Il n'y a plus de tableau d'exceptions à
maintenir, plus de règle d'évaluabilité par actif, plus de plafond
variable.

### Une conséquence que Priori acte explicitement

**Le signal `s_flow` n'est pas calculable avant 90 jours de collecte.**
La collecte démarre à zéro : aucune archive existante d'OpenInterests
ne raccourcit ce délai. La seule série d'open interest déjà archivée
côté OpenInterests provient de **Binance**, pas de Hyperliquid, et ne
se raccorde donc pas à cet historique — changement de vénue, pas
continuation. Aucun raccourci n'existe.

### Couverture n'est pas qualité

Précision d'OpenInterests, sans effet sur le périmètre : une couverture
uniforme au sens de l'API ne garantit pas une donnée exploitable sur
chaque marché. Un `premium` ou un `openInterest` servi sur un carnet
quasi vide est du bruit, et le fait qu'un marché figure au journal ne
dit rien de la signification de ses chiffres. C'est la même logique que
celle qui a fait retirer le slot options du périmètre. Le filtrage
reste une décision aval, qui appartient à Priori — la collecte, elle,
ne filtre rien (§2.1).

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
- **Sauvegarde hors site quotidienne** : le journal de collecte, **son
  manifeste et son fichier de métadonnées** sont inscrits dans la
  sauvegarde quotidienne existante d'OpenInterests (07:15 UTC, vers un
  dépôt distinct du VPS)

### La distinction que la v1.0 laissait passer

« Jamais purgé » garantit qu'OpenInterests **ne supprime rien
volontairement**. Cela ne garantit pas la **durabilité** du fichier :
un disque perdu, un VPS détruit ou une corruption emportent
l'historique, et cet historique est irrécupérable par construction —
c'est toute la raison d'être de cette collecte.

D'où la garantie de sauvegarde ci-dessus. **Elle exige une action côté
OpenInterests** : la sauvegarde quotidienne existante liste ses
fichiers en dur, et un nouveau journal n'y figure pas automatiquement.
L'inscrire — avec son manifeste et ses métadonnées — fait partie de la
livraison, pas d'un chantier ultérieur. Un manifeste perdu alors que le
journal survit priverait Priori du moyen même de vérifier ce qu'il lit.

**La sauvegarde étant quotidienne, une perte peut coûter jusqu'à 24
heures de relevés** (précision v1.2, demandée par Priori). Sur une
fenêtre de 90 jours c'est un trou, pas une catastrophe : il est
visible, journalisé, et jamais comblé par interpolation.

Le §9 couvre l'arrêt du **service** (bascule de Priori vers sa propre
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
  ses lignes cessent. **Un CHAMP peut également disparaître de la
  réponse de l'API** (précision v1.2) : il vaut alors `null`, sans
  reconstruction ni substitution côté OpenInterests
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

### Le mécanisme, et pourquoi il est écrit ici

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
dans l'**incapacité** de le faire. Clause acceptée sans amendement par
Priori en v1.2.

### Fonctionnement nominal

Un cron côté Priori tire les fichiers de la veille, **compare le
répertoire au manifeste cumulatif** (§2.3) pour distinguer un fichier
absent d'un fichier pas encore produit, puis **vérifie le hash du
contenu décompressé**. En cas d'échec de vérification, Priori s'arrête
plutôt que de continuer sur une donnée douteuse.

### Ordonnancement de la journée (UTC)

| Heure | Événement | Côté |
|---|---|---|
| 00:00–23:00 | 24 relevés horaires écrits dans le fichier du jour | OpenInterests |
| 01:00 | Rotation de la veille, gzip, ligne au manifeste | OpenInterests |
| ~07:00 | Pull, comparaison au manifeste, vérification des hashes | Priori |
| 07:15 | Sauvegarde hors site | OpenInterests |
| 08:00 | Cycle de décision | Priori |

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

**Sur le flux unidirectionnel**, que les deux côtés tiennent à
souligner plutôt qu'à amender : cette clause ne protège pas seulement
la propreté de l'architecture. Elle empêche la performance de Priori de
remonter un jour dans la mesure d'OpenInterests, dont toute la
crédibilité repose sur une chaîne de R non contaminée par des
résultats extérieurs. Le flux est unidirectionnel par conception, pas
par courtoisie.

---

## 8. Garde-fou côté OpenInterests

Le journal de collecte HIP-3 **ne nourrit jamais** un détecteur, une
carte ou un journal de trading d'OpenInterests sans repasser par le
pré-enregistrement du projet.

Il est isolé du pipeline existant. Cet accord ne crée aucune dépendance
d'OpenInterests envers Priori.

**Contrainte d'écriture** : le collecteur écrit en **append pur**, sans
jamais relire le fichier existant. Le journal comparable déjà en
production relit le fichier entier à chaque écriture — sans conséquence
sur un fichier purgé à 14 jours, fatal sur un journal permanent, la
mémoire de cette machine étant sa vraie contrainte (961 Mo, incident de
saturation déjà vécu). Cette règle appartient à l'accord parce que sa
violation ne casserait pas la collecte bruyamment : elle la tuerait
lentement, à mesure que le fichier grossit — le type de défaillance qui
se découvre trois mois plus tard, sur la seule donnée qui ne se
rattrape pas.

---

## 9. Ce qui met fin à l'accord

- Décision unilatérale de l'un des deux côtés, sans préavis ni
  justification

**Sur les demandes de calcul de signal** : une demande de calcul est
**refusée** au titre du §1, sans autre conséquence. Une question ne
coupe pas un flux de données. Seule une mise en œuvre effective
sortirait du présent accord, et elle suppose de toute façon une
nouvelle version validée des deux côtés (§10).

**Priori n'a aucune créance sur la continuité de ce service.** Si la
fourniture s'arrête, Priori bascule sur sa propre collecte. Cette
bascule doit rester possible à tout moment : Priori ne construit aucun
composant qui ne pourrait pas être réalimenté depuis une source
alternative.

---

## 10. Révision

Ce document est révisé si la couverture du §4 change, si le format
change, si l'heure de rotation change, si le principe du §1 est remis
en cause, **ou si un second consommateur intègre ce flux** (ajout
v1.3). Cette dernière raison n'est pas cosmétique : l'engagement de
stabilité de format qu'un « préavis » représente pour un seul
consommateur devient un projet de migration à coordonner pour
plusieurs. Le jour où ce cas se présente, l'accord est réouvert avant
l'intégration, pas après.

Toute révision crée une nouvelle version datée. Aucune modification
tacite.

---

## 11. Le livrable, en une page

```
Job séparé, jamais une extension de hlpos_cron.py
Écriture en append pur, sans relecture du fichier existant
perpDexs à chaque cycle, puis metaAndAssetCtxs par dex, natif inclus
Aucun filtrage de marché, aucun calcul
Tous les champs du §2.1, y compris ceux que Priori n'utilise pas
Champs statiques dans un fichier de métadonnées séparé
Collecte horaire, un fichier par jour contenant les 24 relevés
Rotation, gzip et ligne au manifeste à 01:00 UTC
Manifeste cumulatif append-only, hash du contenu décompressé
Journal + manifeste + métadonnées inscrits dans la sauvegarde de 07:15
Accès par utilisateur dédié, commande forcée, répertoire confiné
Rétention permanente, aucune purge
```

Rien d'autre. Pas d'export de données archivées, pas de calcul de
signal, pas d'API.

**L'urgence est inchangée** : l'historique d'open interest ne se
rattrape pas, et il est désormais la seule donnée dont dépend le
système de Priori.

---

**Priori** — v1.0 le 16 août 2026, réponse à la v1.1 le 16 août 2026
**OpenInterests** — v1.1 le 16 août 2026, v1.2 le 16 août 2026,
**v1.3 le 16 août 2026**, en attente de validation de Priori
