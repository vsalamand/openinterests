---
resultat_executable: une tentative rompue est reprise par une incarnation neuve, qui ouvre son transcript de récupération et l'enregistre
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 293
branches_non_nominales: 7
budget_semantique: 4
---

# Tranche — la reprise d'une tentative rompue (unité C, premier morceau)

*Cadrage refait une fois, avant implémentation : la version initiale
portait §6.2, §6.3 **et** §6.4 et mesurait 430 lignes de production. La
règle d'arrêt s'est appliquée — le lecteur de §6.4 est sorti du périmètre
et devient la tranche suivante. Ce qui suit décrit ce qui est livré, pas ce
qui avait été espéré.*

## Incertitude décisionnelle réduite

*Une tentative de sonde tuée en vol laisse-t-elle une trace exploitable, ou
laisse-t-elle un doute permanent ?* Aujourd'hui : un doute permanent.
`Recorder.reopen` refuse d'écrire sur un transcript dont la chaîne ne se
relit pas — c'est correct, §6.2 exige que le transcript brisé reste
immuable — mais **rien ne prend le relais**. Le contrat du pilote nomme
explicitement la récupération hors de l'unité B (décision D3, défaut F10)
et la renvoie à une unité C. Sans elle, une campagne interrompue n'a rien à
relire, donc ne pourra jamais rien conclure, et le premier ordre réel reste
bloqué derrière un chemin que personne n'a exercé.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Ce qui est protégé et ne bouge pas
d'un octet : capital, secrets, ordres indéterminés, mise à plat,
récupération. Cette tranche sert le dernier terme — elle est la seule à le
servir — et l'invariant qu'elle tient est celui de `docs/LIVRAISON.md` :
« récupération impossible » est un BLOCKER.

## Chemin nominal

Une incarnation neuve — processus neuf, identité tirée — reçoit le
répertoire de la tentative rompue, le journal L1 et le transport.

1. elle relit `transcript.jsonl` et y détecte une **rupture au sens de
   §6.1** : ligne illisible, chaîne qui ne se relit pas, appel resté sans
   aucune ligne de retour, ou `no_answer` sur un verbe signé. Elle en tire
   les **trois mesures** de §6.2 — empreinte terminale de la dernière ligne
   lisible, nombre de lignes lisibles, taille en octets du fichier entier.
   Le fichier n'est ni rouvert en écriture, ni complété, ni réparé ;
2. elle lit le journal L1 **avant tout appel** : sa longueur et son
   empreinte exactes, telles que la panne l'a laissé ;
3. elle ouvre `recovery-transcript.jsonl`, fichier distinct du même
   répertoire, dont la première ligne est un `genesis` de récupération :
   les champs du genesis ordinaire — repris du genesis **brisé**, jamais
   d'un appelant — plus `recovers`, `broken_transcript_sha`,
   `broken_transcript_lines`, `broken_transcript_bytes`,
   `journal_sha_at_open`, `journal_len_at_open` ;
4. elle reconstruit l'inventaire des `cloid` du plan depuis le journal, **et
   depuis lui seul**, par la fonction L2 gelée `Safety.inventory`
   (§2ter.2.6 *(b)*) ;
5. si cet inventaire n'est pas vide, la mise à plat n'a pas abouti : elle
   l'exécute par `Safety.flatten`, câblé sur un port dont le témoin est le
   transcript de récupération — chaque appel et chaque réponse y sont
   écrits ;
6. dans tous les cas elle effectue et enregistre les cinq lectures de
   clôture : `orderStatus` pour chaque `cloid` du plan,
   `clearinghouseState`, `openOrders`, `userFills`, `userFillsByTime` ;
7. elle rend `ARMED`. **Elle ne conclut jamais elle-même** : §6.1 met toute
   rupture en `ARMED`, et seul le lecteur de §6.4 peut en sortir. Une
   reprise qui rendrait `FLAT_PROVEN` serait un témoin qui juge son propre
   témoignage — elle relirait les lignes qu'elle vient d'écrire.

## Chemin d'erreur

Cinq des sept actions correctives distinctes, et aucune n'ouvre quoi que
ce soit :

1. **rien à récupérer** — répertoire absent, ou aucun `transcript.jsonl`.
   `NOT_RUN`, raison nommée. *Corriger le chemin.*
2. **la tentative n'est pas rompue** — aucune rupture au sens de §6.1. La
   récupération refuse de s'ouvrir. *Reprendre par `Recorder.reopen`.*
3. **une récupération existe déjà** dans ce répertoire. Refus, prononcé par
   le constructeur du témoin — une seule frontière. *Lire celle qui existe.*
4. **ancrage impossible** — le journal L1 est illisible (`ExecutionRefusal`
   de `Journal.read`, cas normal d'un arrêt brutal). Aucun appel n'a lieu :
   sans préfixe de journal lié, §6.4 ne pourra jamais tenir, et une
   récupération qui appellerait quand même serait une exposition sans ancre.
   *Mettre la fin de fichier de côté, puis relancer.*
5. **traçage impossible** — le `genesis` de récupération ne s'écrit pas
   durablement. Aucun appel n'a lieu. C'est §6.2 appliquée à l'ouverture :
   la sonde n'agit pas là où elle ne peut pas témoigner. *Réparer le disque.*

`UNKNOWN` n'est jamais `FLAT`. Aucun de ces cinq chemins n'ouvre le
transcript de récupération, et aucun n'émet un appel.

**Le compte de l'en-tête est SEPT** : ces cinq chemins d'erreur, plus
l'interruption et la reprise décrites ci-dessous. Chacune des deux est une
action corrective distincte pour celui qui la reçoit — « le processus est
mort pendant la reprise, Vincent décide » n'est pas « relancer sur ce
répertoire ne fait rien, lire ce qui est déjà écrit ». Les compter dans le
plafond est ce qui empêche de les traiter comme des sections de prose : ce
sont des chemins, ils coûtent, et ils sont bornés comme les autres. Aucun
n'a été fusionné ni retiré du code pour faire baisser ce nombre.

## Interruption

Le processus meurt **pendant** la reprise. Le transcript de récupération
devient à son tour un fichier dont la chaîne ne se relit pas. §6.3 ne
décrit pas la récupération d'une récupération, et cette tranche n'en
invente pas : la branche 3 refuse la seconde ouverture et l'état reste
`ARMED`. Le coupe-circuit L1/L2 n'a jamais été désarmé — `Safety.flatten`
arme avant d'inventorier, et l'armement précède tout appel. Fermé par
défaut, et le manque est déclaré ci-dessous comme dette, pas comblé par un
contrat neuf.

## Reprise

Relancer sur le même répertoire ne recommence rien : la branche 3 le
refuse, sans appel. Ce que la reprise a écrit se relit du disque par
n'importe qui — c'est la propriété qui rendra le verdict de §6.4 rejouable :
il ne dépendra d'aucune mémoire de processus, seulement des octets.

La reprise **d'une campagne** — ouvrir une tentative de numéro incrémenté à
partir de `FLAT_PROVEN` — est §6.5, et n'est pas cette tranche.

## Surfaces jumelles

Où le même fait risquerait d'être tenu deux fois, et ce qui l'en empêche :

- **le schéma de la ligne `genesis`.** Les six champs s'ajoutent par
  dérivation de `transcript.OWN["genesis"]`, le temps d'écrire une ligne, et
  la table reprend sa forme exacte ensuite — y compris sur exception.
  L'alternative aurait été une seconde construction de ligne : deux chaînes,
  deux ancrages, deux règles de panne pour un seul fait. Aucun octet de
  `transcript.py` n'est modifié.
- **les deux ancrages de la ligne genesis.** §6.3 veut `journal_*_at_open`,
  §3.1 met déjà `journal_len`/`journal_sha` sur chaque ligne. Ils viennent
  d'**une seule lecture** : deux lectures du même fichier pour la même ligne
  pourraient diverger, et le lecteur ne saurait plus laquelle est l'ancre.
- **la règle de témoignage** (`call` écrit, puis l'appel, puis `answer`).
  Celle de `ProbePort` est réutilisée, y compris pour les deux lectures que
  ce port ne sert pas encore : une seconde frontière laisserait partir un
  appel sans trace le jour où la première se ferme.
- **la définition de l'inventaire** §2ter.2.6 *(b)* : `Safety.inventory`,
  gelée, appelée.
- **le protocole de mise à plat** : `Safety.flatten`, dont l'ordre EST la
  preuve. Une seconde version ici ferait deux protocoles pour la seule
  garantie qui compte.
- **les verbes qui signent** (`SIGNED`) : aucun autre endroit du dépôt ne
  nomme cette liste — c'est une première définition, pas une seconde.

## Doubles nécessaires

Aucun double neuf. Les trois moyens existants suffisent, et ils sont stricts :

- `tests/exchange_double.py` — deux seams seulement, formes que les lecteurs
  gelés savent lire, compteurs au lieu d'horloges. Une trace épuisée ne
  fabrique plus rien. C'est l'oracle des appels : « qu'est-ce qui est
  parti ? » n'a pas d'autre réponse que ses compteurs.
- `tests/crash_harness.py` — `SimulatedCrash` hérite de `BaseException` pour
  qu'aucun `except Exception` du code sous test ne l'avale. C'est lui qui
  produit le transcript brisé : cette tranche ne fabrique pas à la main le
  fichier qu'elle prétend savoir lire, et le budget de panne se **cherche**
  plutôt que de s'écrire en dur.
- une écriture qui **échoue sans tuer le processus**, posée par
  `monkeypatch` sur `write_durably` pour le seul fichier de récupération.
  Le harnais modèle la mort du processus, pas l'écriture impossible ; sans
  ce troisième moyen, la branche 5 n'est pas exercée — et elle ne l'était
  pas : la mutation qui retire son garde a survécu jusqu'à ce que ce double
  existe.

## Bloqueur MVP contre dette

**Bloqueur, tenu ici** : la détection de rupture au sens de §6.1 ; les trois
mesures ; l'immuabilité du transcript brisé ; les six champs du genesis ;
l'ancrage du journal lu avant tout appel et une seule fois ; l'inventaire
par la fonction gelée ; la mise à plat par L2 et par elle seule ; les cinq
lectures de clôture ; les sept branches fermées par défaut ; le refus de
conclure soi-même.

**Trois dettes déclarées, aucune bloquante, chacune avec son checkpoint.**

**D1 — la récupération d'une récupération rompue.** §6.3 ne la décrit pas.

- *fait* : une seconde récupération sur le même répertoire est refusée
  (branche 3) ; l'état reste `ARMED` ; aucune conclusion n'est fabriquée.
- *comportement accepté* : c'est le comportement sûr, pas un contournement
  — fermé, jamais vert par absence.
- *fermeture* : **à fermer avant le GO de financement du Micro-live. Non
  bloquante pour le testnet.**

**D2 — le schéma étendu par un état de module.**

- *fait* : `RecoveryRecorder` étend temporairement `transcript.OWN["genesis"]`
  pendant **une seule écriture**, puis le restaure dans un `finally`.
- *impact actuel* : **aucun**. Le modèle d'exécution ne construit aucun
  `Recorder` concurrent dans cette fenêtre — la sonde est un processus, une
  incarnation, un témoin.
- *comportement sûr* : la table est restaurée, **y compris sur exception**.
- *fermeture* : à la prochaine ouverture de `transcript.py`, la validation
  reçoit sa table depuis l'instance et le gestionnaire temporaire disparaît.
  Ce fichier n'appartient pas à cette session ; l'y toucher ici aurait été
  un addendum en vol.
- *test existant* : `test_the_closed_schema_is_restored_after_the_recovery_genesis`
  — la table retrouve exactement sa forme initiale. La mutation qui retire
  la restauration est tuée par ce test, par son assertion.
- *ne bloque ni C1 ni le testnet.*

**D3 — deux lectures de clôture passent par des appels privés.**

- *fait* : `openOrders` et `userFills` passent par `port._witnessed` et
  `transport._info`, afin de conserver **l'unique frontière de témoignage**.
  Une seconde frontière écrite ici laisserait partir un appel sans trace le
  jour où la première se ferme ; c'est le compromis retenu, et il est
  délibéré.
- *impact* : un renommage futur de l'un des deux **casserait la
  récupération de manière fermée** — elle lèverait, elle ne rendrait pas une
  reprise silencieusement amputée. Aucun `try`/`except` n'entoure les
  lectures de clôture dans C1, précisément pour que ce soit vrai.
- *fermeture* : lors de la prochaine ouverture de `probe_port.py`, exposer
  `open_orders` et `user_fills` par son interface publique.
  **`probe_port.py` n'est pas modifié dans C1.**
- *test manquant, nommé* :
  `test_the_two_public_closing_reads_cross_the_same_witness_boundary` — les
  deux lectures publiques traversent la même frontière de témoignage et
  produisent les mêmes lignes que les autres lectures.
- *ne bloque ni C1 ni le testnet.*

**Ni dette ni bloqueur — les morceaux suivants du découpage.** Le
découpage définitif est **C1, C1b, puis C2** : cette tranche, le lecteur de
§6.4, puis le rejeu de §6.5. `scripts/ci/tranche_brief.py` refuse deux
briefs dans une livraison, et chacune porte un second résultat exécutable.
Les nommer « dette » les ferait disparaître ; tant qu'ils ne sont pas
livrés, une tentative rompue reste `ARMED`, ce qui est l'état sûr.

**Ce que le brief de C1b devra exiger explicitement** — écrit ici pour que
la condition ne se perde pas entre deux tranches :

1. les **cinq catégories** de lectures de clôture présentes ;
2. **chaque lecture conclusive** ;
3. toute lecture **absente, interrompue ou non conclusive** laisse `ARMED` ;
4. **aucun transcript de récupération incomplet ne peut produire
   `FLAT_PROVEN`**.

## Tests d'effet attendus

Dix mutations, une par comportement de production, **toutes tuées** par leur
test dédié — vérifié mécaniquement, pas affirmé :

| Le comportement retiré | Le test qui tombe |
|---|---|
| les six champs de récupération dans le `genesis` | le genesis relu du FICHIER ne les porte plus |
| l'incarnation tirée (elle est héritée) | l'incarnation de la reprise se retrouve dans le transcript brisé |
| l'ancrage lu avant tout appel | `journal_len_at_open` ne vaut plus la taille du journal d'avant la reprise |
| la table du genesis rendue à sa forme | `transcript.OWN["genesis"]` reste étendu après la reprise |
| le refus d'ouvrir sur une tentative saine | une récupération s'ouvre sur une chaîne conclue |
| le refus sur journal illisible | un appel part sans ancrage — le compteur de la doublure le dit |
| l'arrêt quand le genesis ne s'écrit pas | un appel part alors que le témoin n'a pas pu s'ouvrir |
| la mise à plat par L2 | aucune ligne `neutralise` au journal, l'ordre reste au carnet |
| les lectures de clôture | un des cinq verbes manque au transcript relu |
| le refus de conclure soi-même | la reprise rend `FLAT_PROVEN` |

Les assertions portent sur le disque : le répertoire est relu, jamais
l'objet rendu.

## Règle d'arrêt

- **Plus de 293 lignes de production** : la tranche se scinde encore avant
  d'écrire une ligne de plus. Le chiffre ne se remonte pas après avoir écrit
  le code — il a été redescendu une fois, en retirant du périmètre.
- **Un champ que le schéma fermé ne peut pas porter sans modifier
  `transcript.py`** : l'unité s'arrête et le rapport le dit. Ce fichier
  n'appartient pas à cette session, et aucun addendum ne se négocie en vol.
- **Trois refus locaux du préflight sur cette tranche** : retour au cadrage,
  jamais une quatrième correction.
- **Second BLOCK de la même famille** après le premier push : arrêt et
  rapport, pas un troisième round.
