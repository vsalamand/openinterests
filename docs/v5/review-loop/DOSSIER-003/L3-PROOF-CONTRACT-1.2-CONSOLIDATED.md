# Contrat de preuve L3 — version 1.2 consolidée

## Statut

Ce document est le contrat de preuve du lot L3 (sonde testnet de classe C
et porte pré-live, `MACHINE-V2.md` §2ter.5 et §2quater.2.3, mandat
§2quater.6), dans sa version consolidée 1.2. Il intègre matériellement :

- le contrat version 1.0, adjugé le 2026-09-04 en revue adverse de la
  PR #415 au commit `ca4e7159fa7a9af54a2df8e0cf0a35dab2a67729` ;
- les remplacements de l'addendum terminal 1.1 (349 lignes, 18 781 octets,
  sha256 `fcc01e5b3f74bf95d15c8b7b88633479b8fc88618753ebc6f4be8106dc3631a9`) ;
- les remplacements A.1 et E.1 de l'erratum terminal 1.2 (134 lignes,
  7 341 octets, sha256
  `c22b35102002914875ffc85dd0e7f9fc0ad284646d57f9aa6fbe28018ba9cdff`).

Il se lit seul : aucun renvoi à un texte de conversation n'est nécessaire.
Il ne modifie aucun fichier du dépôt, aucune branche, ni #415, ni le
testnet, ni le VPS, ni L4. Il ne contient aucune modification de
conception au-delà des substitutions listées dans le changelog final.

**Statut de décision.** SUFFISANT pour ouvrir L3-2 après le merge de
L3-1. INSUFFISANT pour ouvrir le testnet, qui relève du plan externe et de
l'autorisation de Vincent.

**Contraintes permanentes.** Aucune modification de `execution.py`,
`hl_transport.py` ni `safety.py`, gelés octet pour octet. Aucune action
testnet, VPS, clé ou dépôt. Aucune sonde hors classe C. Un invariant
structurel plutôt qu'une liste de corrections locales.

---

## 0 · Origine : les faits qui fondent le contrat

Reproductions exécutées sur le commit `ca4e715` de la PR #415, toutes
confirmées :

| Cas | Entrée | Sortie observée |
|---|---|---|
| C2 avec `user_fills` et `user_fills_by_time` réduits à l'oid 7000 | attend 7000 et 7002 | `pass`, campagne `passed=True` |
| C4c sans aucun oid, `fills=[]` | booléens fournis | `pass` |
| C3 `{ack_at:1, first_seen_at:1, latency_s:0}` sans cloid | aucun lien à un ordre | `pass` |
| Sonde de mise à plat, sous-cas `restart` copié de `lost_ack` | même dictionnaire | `pass`, campagne `passed=True` |
| Porte avec `permission_signatures=("Withdrawal is smaller than fee.",)` et journal vide | l'erreur de frais rendue | `refused_permission`, `green=True` |

Le défaut n'est pas une liste de trous, c'est une frontière. Le validateur
de la sonde reçoit des mesures déjà interprétées, donc des conclusions, et
une conclusion fournie par l'appelant ne se vérifie pas : l'entrée du
validateur est au même niveau sémantique que sa sortie, et il ne peut que
recopier. La porte a le même défaut sous une autre forme : la politique de
qualification du refus est une donnée de construction, donc injectable,
donc ni gelée ni hashée.

Le contrat ferme les deux familles par un seul invariant : **le runner ne
reçoit que des observations brutes, et il calcule toute conclusion.**

---

## 1 · Réponses aux cinq objections de la revue indépendante

| Objection | Réponse | Ce qui la ferme |
|---|---|---|
| 1. La chaîne de hachage n'établit pas la provenance ; « corps copié verbatim » est inexact quand le SDK a déjà décodé la réponse | VALID | Vérifié dans le SDK installé : `post` rend `response.json()`, un objet décodé, et fabrique localement un dictionnaire d'erreur quand le JSON ne se lit pas. Ligne genesis ancrée, deux niveaux de capture déclarés par ligne, copie committée du transcript, limite écrite sur ce que la chaîne ne prouve pas (sections 2, 3, 4) |
| 2. « Campagne nulle à rejouer » ne protège pas l'exposition | VALID | Le transcript ne décrit pas l'état ; le journal L1 et l'exchange le décrivent. Toute rupture arme le coupe-circuit et passe par la mise à plat L2 avant tout rejeu. Aucune tentative ne disparaît (section 6) |
| 3. Ordre temporel et redémarrage insuffisamment définis | VALID | L'horloge monotone ne traverse pas une incarnation, le PID se réutilise, un `restart` fourni comme donnée est une conclusion déguisée. Identité d'incarnation aléatoire écrite par l'enregistreur, domaines temporels séparés, concurrence formalisée par `seq` (sections 3, 5) |
| 4. La politique de retrait reste trop permissive | VALID, avec une part UNCERTAIN | Sous-chaîne retirée, correspondance exacte sur structure normalisée, base de preuve fermée à deux valeurs. Reste incertain, et seule la mesure externe le lève : Hyperliquid rend-il un code structuré pour un refus de permission, ou seulement une chaîne (section 7) |
| 5. Périmètre d'implémentation non borné | VALID | Le contrat non borné donnait quatorze fichiers. Découpage en deux tranches, douze puis onze fichiers, sur la branche conservée (section 9) |

---

## 2 · Modèle de menace et limites exactes de la preuve

### 2.1 Ce que le lecteur prouve

Que le transcript est internement cohérent, ordonné, lié à un commit, un
plan, un réseau et un compte, et que chaque prédicat se déduit de lignes
qu'il cite. Ce qu'il exclut : une conclusion fournie par l'appelant, une
réécriture partielle, une réponse déplacée, un scénario sans ses appels,
un rejeu qui efface une tentative.

### 2.2 Première limite : l'exchange ne signe pas ses réponses

Un transcript entièrement refabriqué, avec sa chaîne recalculée et un
genesis cohérent, est indistinguable hors ligne d'un vrai. Cette limite
est déclarée dans le rapport. Sa seule mitigation est la ré-observation
publique, dont la portée est bornée prédicat par prédicat en 2.4 à 2.6 ;
elle n'est jamais présentée comme une attestation générale du transcript.

### 2.3 Seconde limite : la frontière de capture est le SDK, pas le socket

Pour les verbes signés, la ligne capture l'objet rendu par le SDK,
sérialisé canoniquement avant toute interprétation, et le déclare
`capture: sdk_decoded`. Pour les lectures publiques, l'enregistreur
possède la fonction HTTP injectée au transport et conserve les octets
reçus avec leur empreinte, déclarés `capture: http_bytes`. Une ligne dont
le corps est le dictionnaire d'erreur fabriqué par le SDK sur un JSON
illisible est une observation indéterminée, jamais une panne
d'enregistreur.

### 2.4 Ce que la ré-observation publique est, et n'est pas

La ré-observation est la relecture, par un relecteur sans clé, des
endpoints d'information publics du compte publié. Elle atteste des
identifiants et des exécutions persistants, à la date où le relecteur les
interroge, et rien d'autre. Elle n'atteste pas le transcript : ni son
ordre, ni ses horodatages locaux, ni ses réponses transitoires, ni ses
lectures instantanées. Le rapport la présente comme la colonne
« ré-observable » du tableau 2.6.

### 2.5 Trois natures de fait

- **Ré-observable** : l'`oid` d'un ordre, son statut terminal, son
  `statusTimestamp`, son `origSz` et son `sz` résiduel, par `orderStatus`
  interrogé sur l'`oid` ; chaque fill par `userFills` et
  `userFillsByTime`, avec `tid`, `hash`, `time`, `oid`, `sz`, `px`. Limite
  déclarée : ces endpoints sont bornés en profondeur (`userFills` aux
  derniers fills du compte, `historicalOrders` aux 2 000 derniers ordres) ;
  la ré-observation a une durée de vie, et le rapport publie la date de la
  dernière ré-observation réussie.
- **Instantané, non ré-observable** : `clearinghouseState` et `openOrders`
  à un instant donné, la réponse `unknownOid`, la réponse d'un `cancel`
  (`success` ou l'erreur documentée), l'accusé d'un `place`, le solde
  `withdrawable` au moment d'un retrait, la réponse d'un retrait. Ces
  lignes ne se relisent pas : elles ne valent que par le transcript
  capturé.
- **Transcript seul** : tout ce qui est local, à savoir `discard`, `seq`,
  `incarnation`, `t_mono`, `journal_len`, `journal_sha`, le plan et son
  `reduce_only`, et toute relation d'ordre entre lignes.

### 2.6 Prédicat par prédicat

| Prédicat | Ré-observable | Instantané, transcript capturé | Transcript seul |
|---|---|---|---|
| C1a | `oid`, `filled`, fills et leur somme | l'accusé `resting` | égalité accusé / `orderStatus` par `cloid` du plan |
| C1b | `oid`, classe Annulé, absence de fill dans la borne de profondeur | réponse `success` du `cancel` | identité `cloid` |
| C1c | `oid`, classe Annulé, `origSz − sz`, fills partiels | réponse du `cancel` | identité `cloid` |
| C1d | `oid` final et statut terminal | les `unknownOid` intermédiaires, l'accusé jeté | `discard`, journal sans `ack` |
| C2 | chaque fill, dans les deux sources | aucun | attribution `oid → intention`, `reduce_only`, cardinalités, orphelins |
| C3 | aucun | les réponses encadrantes | latence entière : `t_mono`, `incarnation` |
| C4a | classe Annulé, absence de fill | `success`, positions avant et après | accusé perdu, ordre des appels |
| C4b | `filled`, fills, `time ≤ statusTimestamp` | l'erreur documentée du `cancel` | accusé perdu, ordre des appels |
| C4c | statut terminal, fills | position relue | concurrence `call(place) < call(cancel) < answer(place)`, « rien avant » |
| Mise à plat, deux sous-cas | statuts terminaux par `oid` | position nulle et `openOrders` vides à l'instant de la lecture | `block` avant le premier `cancel`, inventaire, `incarnation` nouvelle, `journal_sha` |
| Porte de retrait | aucun | la réponse du retrait, `withdrawable` avant et après | ordre des lectures |

Conséquence publiée : une revue qui ne dispose que du rapport et de la
ré-observation peut confirmer la première colonne et rien de plus. Les
deux autres colonnes reposent sur le transcript capturé, sous la limite
2.2.

---

## 3 · Schéma fermé du transcript

Un fichier JSONL, une ligne par événement, aucun champ hors table, aucune
valeur booléenne hors `reduce_only` d'une intention. Un `kind` inconnu ou
un champ en trop refuse l'écriture et refuse la lecture.

### 3.1 Champs communs

| Champ | Sens |
|---|---|
| `seq` | entier, strictement croissant depuis 0 |
| `incarnation` | 128 bits aléatoires tirés à l'ouverture de l'enregistreur, jamais fournis par un appelant |
| `t_mono` | horloge monotone, comparable seulement à `incarnation` égale |
| `t_wall` | UTC du processus |
| `journal_len`, `journal_sha` | longueur et empreinte du préfixe exact du journal L1 à cet instant |
| `prev_sha256` | empreinte de la ligne précédente ; `genesis` pour la première |
| `origin` | `local` ou `exchange` |
| `kind` | un des sept de la table 3.2 |

### 3.2 Événements autorisés et provenance

| `origin` | `kind` | Champs propres |
|---|---|---|
| local | `genesis` | version de schéma, SHA du code, empreinte du plan, réseau, compte public, identifiant de run, identifiant de tentative, empreinte de la politique de retrait ; pour un transcript de récupération, les champs supplémentaires de 6.3 |
| local | `incarnation` | première ligne de tout processus qui ouvre le transcript ; `journal_sha` au démarrage |
| local | `plan` | scénario et ses intentions : `cloid`, coin, sens, quantité, prix, `reduce_only`, rôle `open` ou `close` |
| local | `call` | verbe fermé parmi `place`, `cancel`, `orderStatus`, `openOrders`, `clearinghouseState`, `userFills`, `userFillsByTime`, `withdraw` ; arguments ; nonce signé le cas échéant |
| local | `discard` | `call_seq` de l'accusé que l'exécuteur ne recevra pas |
| exchange | `answer` | `call_seq`, `capture` (`sdk_decoded` ou `http_bytes`), `body` canonique ou octets, empreinte du corps |
| exchange | `no_answer` | `call_seq`, nom de l'exception, texte masqué ; observation indéterminée |

### 3.3 Ce qui ne se déclare jamais

Un accusé perdu est la conjonction d'une ligne `discard` et, dans le
journal L1, d'une ligne `undetermined` sans `ack` antérieur pour ce
`cloid`. Un blocage est la ligne `block` du journal, repérée par son index.
Un redémarrage est une ligne `incarnation` dont la valeur diffère de toutes
les précédentes. Aucun de ces faits ne se déclare.

### 3.4 Champs interdits en entrée

Toute clé dont la valeur est un booléen, sur une ligne locale, hors
`reduce_only` d'une intention. Toute clé nommée comme un prédicat ou une
classe : `partial`, `total`, `concurrent`, `block`, `residual_unknown`,
`concluded_before`, `ack`, `cancel`, `status`, `latency_s`,
`first_seen_at`, `terminal_oids`, `oids`, `fills`. Une ligne exchange dont
le `body` n'est pas la capture déclarée. Le refus est structurel : le
schéma des lignes locales est fermé, donc une clé inconnue est refusée
sans qu'on ait à nommer chaque mot interdit.

---

## 4 · Ancrage, conservation et publication des preuves

### 4.1 Ancrage

Le genesis lie schéma, SHA du code, empreinte du plan, réseau, compte,
run, tentative et politique. Un transcript dont le genesis ne correspond
pas au plan recalculé, au commit du rapport ou à la politique gelée est
refusé en bloc.

### 4.2 Conservation

À la fin de chaque tentative, valide, rompue ou non mesurée, le transcript
est copié dans `data/probe/<réseau>/<run>/<tentative>/` et committé, comme
l'archive de marché l'est déjà. Le journal L1 de la tentative est copié à
côté. Les numéros de lignes du rapport pointent vers cette copie, jamais
vers un fichier hors arbre.

### 4.3 Publication

Le rapport porte les cinq champs exigés par §2ter.5 (commit, run, réseau,
compte public, date) plus :

- empreinte terminale, nombre de lignes et taille en octets de chaque
  transcript de la tentative, transcript de récupération compris ;
- empreinte de la copie committée et empreinte du journal L1 au terme ;
- liste des incarnations ;
- borne de désynchronisation mesurée, ou la mention qu'elle ne l'est pas ;
- la table 2.6 recopiée, avec pour chaque prédicat les numéros de lignes
  qui le fondent ;
- une section de ré-observation listant les `oid`, `statusTimestamp`,
  `tid` et `hash` publiés, la date de la dernière ré-observation réussie,
  et la phrase que cette ré-observation n'atteste que la première colonne
  de la table 2.6 ;
- la liste de toutes les tentatives du run avec leur issue, y compris
  `rompue` et non mesurée ;
- la liste des fills orphelins, section 5.6 ;
- version et empreinte de la politique de retrait utilisée.

### 4.4 Frontière de production

Seul l'enregistreur placé sur les quatre verbes du transport et sur
l'adaptateur de retrait écrit des lignes `exchange`. Le lecteur n'a aucune
autre entrée que le chemin du répertoire de tentative et celui du journal.

---

## 5 · Prédicats dérivés

Tous se déduisent des lignes citées ; aucun ne lit un champ nommé comme
lui.

### 5.1 Positions nulles aux bornes

Chaque scénario commence après une `answer clearinghouseState` de position
nulle sur son coin et une `answer openOrders` sans `cloid` du plan, et
finit de même, lues après sa dernière réponse. Une borne manquante arrête
la campagne selon la section 6.

### 5.2 C1, retrouver par `cloid`

- **C1a.** `call place(cloid_open)` puis `answer` portant un `oid`
  lisible, puis `answer orderStatus` `filled` avec cet `oid`, fills à cet
  `oid` de somme `origSz`. Puis `call place(cloid_close)` reduce-only,
  même chaîne, `filled`, et position nulle relue.
- **C1b.** Même chaîne, `cancel` répondu `success`, `orderStatus` classe
  Annulé, même `oid`, aucun fill à cet `oid` dans une lecture postérieure.
- **C1c.** `orderStatus` classe Annulé, `origSz − sz` strictement entre
  zéro et `origSz`, somme des fills égale à cette différence ; puis clôture
  reduce-only de cette quantité, `filled`, position nulle relue.
- **C1d.** `place`, `discard` du même `call_seq`, journal sans `ack` et
  avec `undetermined`, au moins une `answer orderStatus`, la dernière
  rendant l'`oid` que l'enregistreur a vu dans l'accusé jeté, statut
  terminal, puis clôture si une position existe.

### 5.3 C2, fills par `oid`

Arbitrage de Vincent intégré : la clôture reduce-only est une intention
supplémentaire à l'intérieur des scénarios C1a et C1c, jamais un nouveau
scénario ; chaque ordre d'entrée et de clôture a son propre `cloid` et son
propre `oid`.

Soit P l'ensemble des `oid` de toutes les intentions de C1a et C1c,
ouvertures et clôtures, rapprochés par `cloid` via les accusés
enregistrés. Pour chaque `oid` de P :

- présence dans `userFills` et dans `userFillsByTime` ;
- égalité des sommes de fills entre les deux lectures ;
- égalité avec la quantité établie par `orderStatus` ;
- `reduce_only` égal à celui de l'intention locale correspondante.

P doit contenir au moins un `oid` reduce-only. Les lignes de fill
étrangères au plan sont traitées par la règle d'attribution 5.6 : jamais
assimilées, publiées comme orphelines et bloquantes si elles tombent dans
la fenêtre du run.

### 5.4 C3, latence d'indexation

Sur le `cloid` de C1d uniquement, à `incarnation` égale : `t_mono` de
l'`answer` de l'accusé jeté et `t_mono` de la première `answer` non
`unknownOid` parmi `orderStatus`, `openOrders`, `userFills` pour ce
`cloid`. Latence calculée, encadrée par les deux sondages voisins, jamais
lue. Une incarnation qui change entre les deux bornes rend C3 non mesuré.

### 5.5 C4, neutralisation après accusé perdu

- **C4a.** Accusé perdu comme C1d, `cancel` répondu `success`,
  `orderStatus` classe Annulé avec l'`oid` de l'accusé jeté, aucun fill à
  cet `oid`, position relue après égale à la position relue avant.
- **C4b.** Accusé perdu, `cancel` répondu par l'erreur documentée,
  `orderStatus` `filled`, fills de somme `origSz`, et chaque `time` de fill
  inférieur ou égal au `statusTimestamp` du statut `filled`. Domaine
  exchange seulement. Clôture reduce-only ensuite.
- **C4c.** Concurrence formalisée : `seq(call place) < seq(call cancel) <
  seq(answer place)`. Puis `orderStatus` terminal avec `oid`, fills filtrés
  à cet `oid`, position relue. « Rien avant » : aucune ligne `fill`,
  `closed` ou `reconciled` du journal pour ce `cloid` à un index inférieur
  au `journal_len` de la dernière `answer` exchange du scénario. Résiduel :
  `exposure()` du journal sans `UNDETERMINED` sur le coin.

### 5.6 Attribution des fills, tentatives précédentes et orphelins

**Attribution.** Un fill est attribué s'il existe, dans une tentative
publiée du même run, probante ou rompue, une intention du plan dont l'`oid`
est celui du fill. La clé d'attribution est le triplet `(run, tentative,
oid)`. L'`oid` d'une intention est établi de trois manières, toutes
transcrites : l'accusé enregistré de son `place` ; à défaut, une `answer
orderStatus` sur son `cloid` rendant un `oid` ; à défaut, pour une
tentative rompue, l'`orderStatus` de clôture du transcript de récupération
(6.3). Une intention dont aucun `oid` n'est établi laisse la tentative en
`ARMED` (6.4) : elle ne peut pas exister sans laisser un fill
inattribuable possible.

Un fill attribué à une tentative rompue n'est pas un orphelin, et il n'est
pas une preuve C2 : il est publié dans la tentative qui le porte, avec son
statut `rompue`.

**Fenêtre.** Soit `T0` le `t_wall` du `genesis` de la première tentative
du run, `T1` le `t_wall` de la dernière ligne lisible de la dernière
tentative publiée, et `Δ` la borne de désynchronisation mesurée et
publiée ; si elle n'est pas mesurée, `Δ = 24 h`. La fenêtre est
`[T0 − Δ, T1 + Δ]`, comparée au champ `time` du fill, horodatage exchange.

| Situation du fill | Traitement |
|---|---|
| dans la fenêtre, `oid` attribué | pris, dans sa tentative |
| dans la fenêtre, `oid` non attribué | orphelin, publié avec `tid`, `hash`, `oid`, `time`, `sz` ; interdit PASS à la campagne entière |
| hors fenêtre | historique, compté dans le rapport, jamais assimilé, jamais bloquant |

**Précondition de run.** Au `genesis` de la première tentative, une
`answer clearinghouseState` sans position et une `answer openOrders` vide
sont obligatoires. Elles n'empêchent pas un fill antérieur d'entrer dans
`[T0 − Δ, T0]` : un tel fill est un orphelin et bloque. Le compte
d'acceptation doit donc être vierge de toute exécution pendant `Δ` avant
le run, condition du plan externe, pas du code.

### 5.7 Sonde de mise à plat, deux sous-cas

- **Accusé perdu.** Ligne `block` du journal à un index strictement
  inférieur au `journal_len` du premier `call cancel` du segment.
  Inventaire recalculé par le lecteur depuis le préfixe du journal, égal à
  l'ensemble des `cloid` annulés. `orderStatus` terminale par `cloid`.
  Position et ordres ouverts nuls, lus après la dernière annulation et
  après la sortie reduce-only.
- **Redémarrage.** Segment ouvert par une ligne `incarnation` nouvelle,
  dont `journal_sha` égale l'empreinte du préfixe laissé par l'incarnation
  précédente, sans aucune ligne `call` de l'incarnation précédente après
  elle. Inventaire recalculé sur ce préfixe exact. Mêmes prédicats
  ensuite. Deux segments ne partagent aucune ligne.

### 5.8 Relations croisées obligatoires

Le `cloid` de C3 est celui de C1d. Les `oid` de C4a, C4b, C4c sont ceux
que l'enregistreur a lus dans les accusés jetés. Chaque scénario commence
et finit avec une position prouvée nulle (5.1). Deux segments de mise à
plat ne partagent aucune ligne. Un `oid` ne figure que dans un seul
scénario. Le rapport publie des intervalles de `seq` par scénario et
refuse si deux intervalles se chevauchent hors du cas C2, qui est une
lecture.

### 5.9 Ordre réel d'exécution

Trois preuves indépendantes, et le lecteur exige les trois : le `seq` et
la chaîne de hachage, qui rendent toute réécriture visible ; `journal_len`
et `journal_sha`, qui ordonnent le journal L1 par rapport aux appels ; les
horodatages exchange, `statusTimestamp` et `time` des fills, qui doivent
être monotones avec l'ordre des réponses qui les portent. Le temps local
et le temps exchange ne se comparent que si une borne de désynchronisation
est mesurée et publiée.

---

## 6 · Machine d'arrêt, neutralisation et rejeu

### 6.1 États et définitions

États de campagne : `RUNNING`, `ARMED`, `FLAT_PROVEN`, `BLOCK_TERMINAL`.

Est une **rupture technique** ce que le lecteur détecte sur les champs
locaux du transcript : échec d'écriture de l'enregistreur, ligne illisible,
`prev_sha256` faux, `seq`, `journal_len` ou `journal_sha` incohérent,
`incarnation` perdue avec journal lisible, `no_answer` sur un verbe signé.
Toute rupture fait passer en `ARMED`.

Est un **résultat C négatif ou indéterminé** ce que le lecteur lit dans un
`body` d'origine exchange : réponse vide, enveloppe inconnue, `unknownOid`
au-delà du budget de sondages, dictionnaire d'erreur du SDK. Ce n'est
jamais une rupture et jamais reclassé comme panne d'enregistreur : le
scénario vaut non mesuré ou échoué, il est publié, et la campagne continue
seulement si la position nulle de borne est prouvée. Un `unknownOid`
persistant immobilise le coin et déclenche la mise à plat.

### 6.2 Panne de l'enregistreur : ce qui passe, ce qui ne part pas

L'enregistreur du transcript est un témoin, jamais une condition de la
neutralisation. Il enveloppe les quatre verbes du transport et
l'adaptateur de retrait par injection. Sa règle en cas d'écriture
impossible est en trois parties, et les trois sont fermées.

**Ce qui passe malgré la rupture.** Une annulation, une lecture
(`orderStatus`, `openOrders`, `clearinghouseState`, `userFills`,
`userFillsByTime`) et une sortie reduce-only passent même quand
l'enregistreur ne peut plus écrire, parce qu'elles servent la mise à plat
L2 et que L2 n'a besoin d'aucune ligne de transcript pour s'exécuter. Le
refus de les laisser passer transformerait une panne de témoin en
exposition maintenue.

**Ce qui ne part pas.** Un `place` non reduce-only ne part pas si sa ligne
`call` n'a pas été écrite durablement : la sonde n'ouvre pas une
exposition qu'elle ne peut pas tracer. Un retrait ne part pas non plus, et
**`withdraw` est exclu explicitement de l'exception ci-dessus** : un
retrait n'est ni une lecture ni une neutralisation de position, c'est un
mouvement de fonds. La règle pour le verbe `withdraw` est la suivante,
dans l'ordre des faits :

| Moment de l'échec d'écriture | Effet |
|---|---|
| avant l'appel : la ligne `call withdraw` ne peut pas être écrite durablement | aucun appel de retrait n'a lieu ; la porte rend `NOT_RUN` avec la raison « traçage impossible », jamais `UNKNOWN`, jamais PASS |
| après un appel possiblement parti : la ligne `call` est écrite, la ligne `answer` ou `no_answer` ne peut pas l'être | issue `UNKNOWN` ; relecture obligatoire du solde `withdrawable` par `clearinghouseState`, qui passe au titre des lectures autorisées ; un `withdrawable` diminué vaut `ACCEPTED`, donc FAIL ; sinon `UNKNOWN` reste `UNKNOWN` ; jamais PASS, jamais de nouvel appel automatique ; un second retrait est une décision de Vincent, dans le plan externe |

« Écrite durablement » a le sens de `write_durably` du noyau gelé : la
ligne est rendue, synchronisée, et sa lecture immédiate la retrouve.
L'appel `withdraw` n'est émis qu'après ce retour, jamais avant, et la
séquence `call` puis appel puis `answer` est la seule admise pour ce verbe.
Une ligne `answer withdraw` sans ligne `call withdraw` de `seq` inférieur
dans la même incarnation est un transcript refusé en bloc.

**Après la première écriture impossible.** L'enregistreur se déclare brisé
pour le reste de son incarnation, la sonde cesse d'émettre tout nouvel
appel de scénario et tout appel de retrait, et la campagne passe en
`ARMED`. Le coupe-circuit L2 écrit sa ligne `block` dans le journal L1,
puis la mise à plat L2 se déroule depuis son propre journal : inventaire,
neutralisation, réconciliation, sortie reduce-only et verdict sont ceux de
`safety.py`, gelé.

**Le transcript brisé reste immuable.** Le fichier laissé par
l'incarnation défaillante n'est jamais rouvert en écriture, ni complété,
ni réparé. Il est copié tel quel, avec sa dernière ligne éventuellement
tronquée, dans le répertoire de la tentative, et ses trois mesures,
empreinte terminale de la dernière ligne lisible, nombre de lignes
lisibles, taille en octets du fichier entier, sont publiées. Une ligne
tronquée en fin de fichier est un fait, pas une erreur à corriger.
L'enregistreur défaillant ne prouve pas la neutralisation : il ne prouve
rien après sa rupture, et le contrat ne lui demande rien.

### 6.3 Le transcript de récupération

Une nouvelle incarnation, processus neuf avec une identité d'incarnation
aléatoire neuve, ouvre un transcript de récupération, fichier distinct,
dans le même répertoire de tentative. Sa première ligne est un `genesis`
de récupération, dont les champs propres sont ceux du genesis ordinaire
plus :

| Champ | Sens |
|---|---|
| `recovers` | identifiant de la tentative rompue |
| `broken_transcript_sha` | empreinte terminale de la dernière ligne lisible du transcript brisé |
| `broken_transcript_lines`, `broken_transcript_bytes` | ses deux autres mesures |
| `journal_sha_at_open`, `journal_len_at_open` | empreinte et longueur exactes du préfixe du journal L1 tel que la panne l'a laissé, lues avant tout appel |

Le journal L1 n'est pas copié dans le transcript de récupération : il est
lié par son empreinte, puis copié à côté à la fin de la tentative.

Ce que la nouvelle incarnation fait ensuite, et enregistre :

1. elle relit le journal, et seulement lui, pour reconstruire
   l'inventaire des `cloid` du plan de la tentative rompue dont l'issue
   n'est pas positivement terminale et réconciliée, définition
   §2ter.2.6 *(b)*, calculée par la fonction L2 gelée ;
2. si l'incarnation défaillante n'a pas terminé la mise à plat, elle
   l'exécute elle-même, par L2, et le transcript de récupération enregistre
   chaque appel et chaque réponse ;
3. dans tous les cas, elle effectue et enregistre les lectures de
   clôture : `orderStatus` pour chaque `cloid` du plan de la tentative
   rompue, `clearinghouseState`, `openOrders`, puis `userFills` et
   `userFillsByTime`.

### 6.4 `FLAT_PROVEN` après panne

Le lecteur établit `FLAT_PROVEN` sur la tentative rompue si, et seulement
si, les faits suivants se lisent sans aucune ligne du transcript brisé
postérieure à sa rupture :

- dans le journal L1 lié par `journal_sha_at_open` : une ligne `block`, et
  pour chaque `cloid` de l'inventaire reconstruit, une ligne `neutralise` ;
- dans le transcript de récupération : pour chaque `cloid` du plan de la
  tentative rompue, une `answer orderStatus` de statut terminal (classes
  Exécuté, Annulé ou Rejeté) portant un `oid` ; une `answer
  clearinghouseState` de position nulle sur chaque coin du plan ; une
  `answer openOrders` sans aucun `oid` du plan ; ces trois lectures
  postérieures, en `seq`, à la dernière neutralisation enregistrée ;
- toute position non nulle relue a été soldée par une sortie reduce-only
  enregistrée, elle-même suivie d'une relecture nulle.

Un `unknownOid` persistant sur un `cloid` du plan, une ligne `no_answer`
sur une lecture de clôture, ou une position non nulle après sortie
laissent la tentative en `ARMED` ; au terme du budget de sondages de la
surveillance, c'est `BLOCK_TERMINAL`, et Vincent décide.

### 6.5 La tentative rompue reste non probante, et le rejeu

Quelle que soit l'issue de la mise à plat, aucun scénario de la tentative
rompue ne vaut `pass`, y compris ceux dont toutes les lignes précèdent la
rupture. La raison est structurelle : un scénario se prouve aussi par ses
bornes de position nulle et par C2, et ces lectures sont postérieures à la
rupture.

`FLAT_PROVEN` ouvre une nouvelle tentative, sous une incarnation nouvelle,
avec un identifiant de tentative incrémenté dans le même run ; il ne sauve
rien de la précédente. Un rejeu n'existe qu'à partir de `FLAT_PROVEN`. La
tentative rompue, son transcript brisé, son transcript de récupération et
son journal sont publiés avec le statut `rompue`, et comptés dans la liste
des tentatives du run. Sans `FLAT_PROVEN`, la campagne est en
`BLOCK_TERMINAL` : elle est finie, Vincent décide.

---

## 7 · Politique de retrait non injectable et règle de qualification

### 7.1 Emplacement et gel

Un module `withdrawal_policy.py` contenant une seule constante : version,
liste fermée d'entrées de refus qualifiés, et rien d'autre. Son empreinte
octet pour octet est épinglée dans la table de gel du test L3, à côté des
trois fichiers L1 et L2, et publiée dans le dossier des propriétés. Le
fichier de gel R5 `docs/v5/FREEZE.json` n'est pas touché : il épingle des
révisions de spec sous autorité de Vincent, et cette politique est un
artefact d'exécution du lot L3, sous l'autorité du mandat §2quater.6. Une
future entrée est un commit qui casse l'empreinte, donc une révision
hashée relue.

### 7.2 Non-injectabilité

Le constructeur de la porte et celui du câblage n'acceptent aucun
paramètre de politique ; un test d'introspection le tient. La fonction
pure de qualification prend une politique en argument et rend une classe
de refus, jamais un verdict de porte ; seul l'objet porte, lié par
identité à la constante de production, rend un verdict. Un test prouve
qu'avec la constante actuelle aucune chaîne, y compris la signature de
fixture, ne rend `refused_permission`. Le verdict publie version et
empreinte de la politique utilisée.

### 7.3 Forme d'une entrée

Une structure normalisée : `status` exact, `response` exact après
normalisation des espaces et de la casse, et, s'il existe, le code
structuré. Comparaison par égalité de structure, jamais par sous-chaîne,
expression régulière ou fragment.

### 7.4 Ce qui ne suffit pas

Un message de refus exactement égal à une entrée gelée, un solde
`withdrawable` supérieur au montant et un montant supérieur au frais
documenté sont nécessaires pour retenir une observation, et ils restent
exigés : les deux lectures de solde sont enregistrées dans le transcript,
avant et après l'appel. Ils ne suffisent pas à établir que le refus vient
de la permission de la clé d'agent : ils éliminent trois causes, ils n'en
désignent aucune. Une chaîne observée une fois est une corrélation.

### 7.5 Les deux seules bases admises pour une entrée `REFUSED_PERMISSION`

Chaque entrée de la politique gelée porte un champ `basis`, fermé à deux
valeurs, et une entrée sans base valide est refusée par le test de gel :

| `basis` | Ce que l'entrée doit porter | Ce qui l'établit |
|---|---|---|
| `documented` | référence exacte de la documentation officielle Hyperliquid, citation textuelle et empreinte de la page telle que lue, code ou sémantique explicitement permissionnelle | une lecture de la documentation, vérifiable par quiconque |
| `differential` | identifiant d'un protocole différentiel préautorisé par Vincent dans le plan externe, et le run publié qui l'a exécuté | une exécution externe autorisée, dont le transcript montre que toutes les autres causes ont été éliminées par comparaison contrôlée : même montant, même destination, même compte, même réseau, et seule la clé signataire diffère |

Le protocole différentiel n'est pas conçu ici. Ses contraintes le sont :
il ne tourne que sur testnet ; si la comparaison exige une signature par
la clé maître, cette signature est produite hors de la machine, par
Vincent, à la main, et la machine ne détient jamais cette clé ; ses appels
de retrait sont enregistrés dans un transcript ordinaire ; son résultat est
publié comme toute tentative.

### 7.6 Règle de fermeture

Tant qu'aucune entrée ne porte l'une de ces deux bases, la politique reste
vide, tout refus exact ou non vaut `TO_QUALIFY`, et la porte ne passe pas.
La première mesure testnet fournit une chaîne à qualifier ; elle ne
qualifie rien par elle-même. Le passage de `TO_QUALIFY` à
`REFUSED_PERMISSION` est toujours un commit qui casse l'empreinte gelée de
la politique, relu et autorisé.

### 7.7 Ambiguïté

Une réponse de retrait vide, inconnue ou levée est `UNKNOWN`, et une
lecture `clearinghouseState` postérieure est obligatoire : `withdrawable`
diminué vaut `ACCEPTED`, donc FAIL. Aucun nouvel appel automatique après
un `UNKNOWN`, règle 6.2.

---

## 8 · Critères de mutation

Chaque mutation dégrade une ligne brute ou un octet, jamais un
dictionnaire de conclusions, et doit être tuée. Campagne régénérée, zéro
survivante.

### 8.1 Mutations du contrat 1.0

| Mutation | Issue exigée |
|---|---|
| retirer un fill de C1c d'une seule des deux lectures | C2 non mesuré |
| ajouter un fill orphelin dans la fenêtre du run | C2 non mesuré, orphelin publié |
| retirer la clôture reduce-only de C1a | C2 non mesuré |
| supprimer la ligne `discard` de C1d, C4a, C4b ou C4c | non mesuré |
| déplacer `call cancel` de C4c après `answer place` | non mesuré |
| ligne `block` après le premier `call cancel` | mise à plat non mesurée |
| réutiliser le segment accusé perdu pour le redémarrage | non mesuré |
| `incarnation` du redémarrage égale à la précédente | non mesuré |
| C3 sur un autre `cloid` que C1d, ou à cheval sur deux incarnations | non mesuré |
| genesis dont l'empreinte de plan, de code ou de politique diverge | transcript refusé |
| `prev_sha256`, `seq`, `journal_len` ou `journal_sha` incohérent | transcript refusé, campagne `ARMED` |
| clé inconnue ou booléen sur une ligne locale | écriture refusée, lecture refusée |
| conclusion fabriquée avec les bons noms de clés | refusée par le schéma fermé |
| position de borne absente entre deux scénarios | campagne `BLOCK_TERMINAL` |
| un octet de la politique modifié | test de gel rouge, porte `NOT_RUN` |
| paramètre de politique passé au constructeur | erreur de signature |
| erreur de frais avec `withdrawable` insuffisant | `to_qualify`, jamais vert |
| retrait `UNKNOWN` sans relecture de solde | verdict non vert |
| hors ligne, répertoire de tentative vide | dix scénarios non mesurés |

### 8.2 Mutations ajoutées par l'addendum 1.1

| Mutation | Issue exigée |
|---|---|
| transcript brisé rouvert en écriture | refusé |
| `genesis` de récupération sans `journal_sha_at_open`, ou avec une empreinte qui ne correspond pas au journal copié | refusé |
| `FLAT_PROVEN` lu sur une ligne postérieure à la rupture | non prouvé |
| tentative rompue rendant un `pass` | refusé |
| entrée de politique sans `basis` | test de gel rouge |
| orphelin dans la fenêtre laissé passer | refusé |
| fill d'une tentative rompue compté comme preuve C2 | C2 non mesuré |

### 8.3 Mutations ajoutées par l'erratum 1.2

| Mutation | Issue exigée |
|---|---|
| `withdraw` émis alors que l'écriture de sa ligne `call` a échoué | refusé, `NOT_RUN` |
| `withdraw` émis avant le retour durable de sa ligne `call` | refusé |
| issue autre que `UNKNOWN` après un `call withdraw` sans `answer` ni `no_answer` | refusé |
| second appel de retrait dans la même incarnation | refusé |
| `UNKNOWN` de retrait sans relecture de `withdrawable` | verdict non vert |
| `withdrawable` diminué rendu autrement que `ACCEPTED` | refusé |

---

## 9 · Découpage d'implémentation, plafond de douze fichiers

Le plafond de douze fichiers par livraison est celui de §2quater.6. Les
deux tranches vivent sur la branche conservée de #415, sans réécriture
d'historique. Dans les deux tranches, `execution.py`, `hl_transport.py` et
`safety.py` restent gelés octet pour octet ; l'enregistreur enveloppe le
transport par injection, il ne le modifie pas.

### 9.1 Tranche L3-1 : correction de #415 sur sa branche, douze fichiers

| # | Fichier | État |
|---|---|---|
| 1 | `src/openinterests/research/machine/prelive.py` | modifié : paramètre de politique retiré, politique importée du module gelé |
| 2 | `src/openinterests/research/machine/wiring.py` | modifié : paramètre de politique retiré |
| 3 | `src/openinterests/research/machine/probe.py` | modifié : la moitié « preuve » est retirée, pas remplacée ; le rapport publie le plan, les identités, les cinq champs, et dix scénarios non mesurés, sans aucun paramètre de mesures |
| 4 | `src/openinterests/research/machine/withdrawal_policy.py` | ajouté : constante vide, version 1, gelée |
| 5 | `tests/test_prelive.py` | modifié : test d'introspection, chemin PASS par composition, aucune injection |
| 6 | `tests/test_probe.py` | modifié : les tests à dictionnaires de conclusions disparaissent ; table de gel à quatre empreintes |
| 7 | `docs/machine/L3-PLAN.md` | modifié |
| 8 | `docs/machine/EXECUTION-PROPRIETES.md` | modifié |
| 9 | `docs/PILOTAGE.md` | modifié |
| 10 | `docs/machine/MUTATION-EXECUTION.json` | modifié : campagne régénérée |
| 11 | `scripts/mutate_execution.py` | modifié |
| 12 | `deploy/.qa` | modifié : horodatage neuf, qui déclenche le gate QA |

Règle d'arrêt de L3-1 : gel L1, L2 et politique verts ; porte prouvée
incapable de passer avec la constante de production ; sonde prouvée
incapable de rendre `pass` ; mutations régénérées à zéro survivante ;
verdict du gate QA.

### 9.2 Tranche L3-2 : nouvelle PR, onze fichiers

| # | Fichier | État |
|---|---|---|
| 1 | `src/openinterests/research/machine/transcript.py` | ajouté : enregistreur, lecteur, prédicats dérivés, récupération |
| 2 | `tests/test_transcript.py` | ajouté |
| 3 | `src/openinterests/research/machine/probe.py` | modifié : le rapport lit un répertoire de tentative, jamais un dictionnaire |
| 4 | `tests/test_probe.py` | modifié |
| 5 | `src/openinterests/research/machine/prelive.py` | modifié : règle 6.2 du retrait, lectures `withdrawable` avant et après, enregistrées ; base `basis` des entrées ; aucun paramètre de politique |
| 6 | `tests/test_prelive.py` | modifié |
| 7 | `docs/machine/L3-PLAN.md` | modifié |
| 8 | `docs/machine/EXECUTION-PROPRIETES.md` | modifié : section 10, table 2.6 recopiée, règle 6.2 recopiée |
| 9 | `docs/machine/MUTATION-EXECUTION.json` | modifié : campagne régénérée |
| 10 | `scripts/mutate_execution.py` | modifié : cibles `transcript.py`, `probe.py`, `prelive.py` |
| 11 | `deploy/.qa` | modifié : horodatage neuf, qui déclenche le gate QA |

Onze fichiers, plafond de douze respecté.

`deploy/.qa` est explicitement le onzième fichier de L3-2 parce que le
gate QA est requis par la règle d'arrêt 9.4 et que, dans le dépôt actuel,
`.github/workflows/qa.yml` ne se déclenche que par un push touchant ce
fichier sur une branche autre que `main`, ou à la main. Une règle d'arrêt
qui exige un verdict que la livraison ne peut pas déclencher n'est pas une
règle d'arrêt : le fichier qui déclenche le gate fait partie de la
livraison.

`docs/PILOTAGE.md` reste la livraison documentaire suivante, mise à jour
par la première PR qui suit le merge de L3-2. S'il devait entrer dans
L3-2, le total serait douze, et le plafond tiendrait encore ; aucun autre
fichier ne peut alors entrer.

`withdrawal_policy.py` n'est pas dans L3-2 : il est livré vide et gelé par
L3-1, et sa première entrée sera une révision hashée séparée. Aucun
fichier sous `data/probe/` n'est livré : ce répertoire est produit par des
runs, et il n'y a pas de run. Aucun fichier de L3-2 ne contient de
commande, de clé, de compte ni d'adresse de réseau réel.

### 9.3 Ordre

1. L3-1 est mergée sur `main` après son gate QA, avec sa règle d'arrêt
   9.1 ;
2. L3-2 s'ouvre sur une branche neuve à partir de ce `main`, jamais
   avant, et ne reprend aucun commit de #415 autrement que par ce merge ;
3. la première PR qui suit le merge de L3-2 met à jour `docs/PILOTAGE.md`.

### 9.4 Règle d'arrêt de L3-2

L3-2 est fermée quand, et seulement quand :

- toutes les mutations des tables 8.1, 8.2 et 8.3 sont tuées, campagne
  régénérée, zéro survivante ;
- hors ligne, avec un répertoire de tentative vide, les dix scénarios
  valent non mesuré et la porte rend `NOT_RUN` ;
- la table de gel tient les quatre empreintes : `execution.py`,
  `hl_transport.py`, `safety.py`, `withdrawal_policy.py` ;
- le gate QA a rendu son verdict.

Rien dans cette règle n'ouvre le testnet : la campagne réelle relève du
plan externe et de l'autorisation de Vincent.

---

## 10 · Mandat Opus proposé

Thread neuf depuis ce contrat et la spec gelée. Tests rouges d'abord, une
mutation par ligne des tables 8.1 à 8.3. Tranche L3-1 en premier, livrée
seule, relue au gate QA. Tranche L3-2 ensuite, avec le schéma fermé de la
section 3 recopié dans un test qui compare la table du code à celle du
contrat.

Interdits : tout paramètre de conclusions ; toute politique en argument de
constructeur ; toute lecture d'un champ nommé comme un prédicat ; tout
`restart` ou `incarnation` fourni par un appelant ; toute ligne `exchange`
écrite hors de l'enregistreur ; tout appel `withdraw` sans ligne `call`
durable préalable ; tout second appel de retrait automatique.

Le plan externe de la campagne testnet est un livrable séparé, soumis à
Vincent, hors des deux tranches.

---

## 11 · Contre-exemples cherchés avant de conclure

- **Transcript entièrement refabriqué.** Non exclu hors ligne ; déclaré
  comme limite en 2.2, mitigé par la ré-observation publique bornée à la
  première colonne de la table 2.6. Aucune revue ne doit lire le rapport
  sans exécuter cette ré-observation.
- **Réponse SDK déjà décodée.** Traité par les deux niveaux de capture
  déclarés par ligne (2.3).
- **Crash entre le transcript et le journal.** Un `call` sans `answer` est
  indéterminé et arme ; une `answer` sans `ack` au journal a la forme
  exacte de l'accusé perdu et suit la mise à plat. Le journal dit ce que
  l'exécuteur savait, le transcript ce que l'exchange a dit, et leur
  divergence est une observation.
- **Panne de l'enregistreur pendant un retrait.** Le retrait ne part pas
  sans sa ligne `call` durable ; parti, il est `UNKNOWN` avec relecture de
  solde et sans nouvel appel (6.2).
- **PID réutilisé.** Le PID n'est plus une identité ; l'incarnation
  aléatoire l'est.
- **Horloge exchange décalée.** Aucune comparaison inter-domaines sans
  borne mesurée et publiée ; C4b reste dans le domaine exchange, C3 dans
  le domaine local d'une seule incarnation.
- **Fill étranger au run.** Orphelin publié et bloquant dans la fenêtre,
  historique hors fenêtre, fill d'une tentative rompue attribué mais non
  probant (5.6).
- **Nettoyage reduce-only manquant.** Position de borne absente vaut
  `BLOCK_TERMINAL` (5.1, 6.1).
- **Réponse de retrait ambiguë.** `UNKNOWN` avec relecture de solde
  obligatoire (7.7).
- **Rejeu après exposition.** Impossible sans `FLAT_PROVEN` sous une
  incarnation nouvelle, et la tentative rompue reste publiée et non
  probante (6.5).

---

## 12 · Verdict

Le contrat ferme les deux familles de défauts par un invariant unique : le
runner ne reçoit que des observations brutes et calcule toute conclusion ;
la politique de retrait est une constante gelée, hors de tout constructeur,
et ne qualifie un refus que sur une base documentée ou différentielle.

- **SUFFISANT pour ouvrir L3-2**, après le merge de L3-1 sur `main`.
- **INSUFFISANT pour ouvrir le testnet.** Ce n'est pas l'objet du contrat :
  la campagne réelle relève du plan externe et de l'autorisation de
  Vincent. #415, le testnet, le VPS et L4 restent intacts.

Deux réserves nommées, non bloquantes pour le code : la forme réelle d'un
refus de permission reste UNCERTAIN jusqu'à la mesure externe autorisée,
et l'origine exchange n'est pas attestable cryptographiquement, ce que le
rapport déclare et borne.

---

## Changelog

Cette version consolidée ne contient que les substitutions suivantes ; le
reste est le texte du contrat 1.0.

| Version | Section 1.0 remplacée | Contenu de la substitution | Section consolidée |
|---|---|---|---|
| 1.1 A | section 6, transitions « rupture technique » et « rejeu » | panne de l'enregistreur, transcript brisé immuable, transcript de récupération, `FLAT_PROVEN` après panne, tentative rompue non probante | 6.2 à 6.5 ; 4.2 reprend le chemin par tentative précisé en 1.1 A.2 |
| 1.1 B | section 7, « niveau de preuve exigé » | base `basis` fermée à `documented` et `differential`, règle de fermeture | 7.4 à 7.6 |
| 1.1 C | section 2, paragraphe « mitigation publique » ; section 4, « publication » | limite de la ré-observation, trois natures de fait, table prédicat par prédicat | 2.2, 2.4 à 2.6, 4.3 |
| 1.1 D | section 5, prédicat C2, phrase sur les lignes orphelines | attribution par `(run, tentative, oid)`, fenêtre `[T0 − Δ, T1 + Δ]`, précondition de run | 5.3, 5.6 |
| 1.1 E | section 9, tranche L3-2 | liste des fichiers, ordre, règle d'arrêt | 9.2 à 9.4 |
| 1.2 A.1 | 1.1 A.1 | `withdraw` exclu explicitement des actions autorisées après rupture de l'enregistreur, règle avant / après appel, `UNKNOWN` sans nouvel appel | 6.2 |
| 1.2 E.1 | 1.1 E.1 | `deploy/.qa` onzième fichier de L3-2, onze fichiers, plafond de douze | 9.2 |

Les mutations propres à 1.1 (E.3) et à 1.2 (A.1.3) sont regroupées en 8.2
et 8.3 sans modification.
