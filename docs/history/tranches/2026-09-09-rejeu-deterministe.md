---
resultat_executable: une tentative rompue et prouvée plate ouvre une tentative successeur entièrement neuve, dont rien de la précédente n'entre
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 260
branches_non_nominales: 7
budget_semantique: 4
---

# Tranche — le rejeu déterministe (unité C, C2)

*Mesure finale : **185 lignes de production**, sous les 260 estimées — le
rejeu délègue plus qu'il ne calcule (`flat_proven.verdict` pour la preuve,
`append_validated` pour l'append-only, `client_id` et `Probe` pour les
identités). L'écart va dans le bon sens et le chiffre déclaré reste
l'engagement pris avant d'écrire.*

*Troisième et dernier morceau. C1 a livré l'écriture (§6.2, §6.3, merge
`8356b2b`), C1b la lecture (§6.4, merge `05de814`), borné par l'addendum
1.5. Celui-ci livre §6.5 et ferme l'unité C.*

## Incertitude décisionnelle réduite

*Une campagne interrompue peut-elle repartir, et à quelle condition ?*
C1b sait dire `FLAT_PROVEN` ; personne ne sait encore s'en servir. Sans ce
morceau, une tentative rompue prouvée plate reste un cul-de-sac : la
campagne s'arrête sur un verdict favorable que rien ne consomme. §6.5 est
la seule porte de sortie, et c'est la dernière question ouverte de l'unité.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Protégés et immobiles : capital,
secrets, ordres indéterminés, mise à plat, récupération. Ce morceau ferme
la boucle « rupture → reprise → verdict → rejeu » sans laquelle une
interruption coûte la campagne entière.

## Chemin nominal

Le rejeu reçoit le répertoire de la tentative rompue, la racine des
tentatives, le journal et le plan. Il ne reçoit **jamais** un verdict.

1. il **relit le verdict par le lecteur de C1b**, sur les fichiers. Un
   verdict fourni par l'appelant serait une preuve que personne ne peut
   refaire — et l'appelant le plus motivé à le fournir est celui qui veut
   rejouer ;
2. `FLAT_PROVEN` est la **seule** entrée. Toute autre issue : aucun rejeu,
   `BLOCK_TERMINAL`, la campagne est finie et Vincent décide ;
3. la tentative rompue est **publiée avec le statut `rompue`** — son
   transcript brisé, son transcript de récupération et son journal sont
   conservés tels quels, jamais réécrits, et elle **figure dans la liste
   des tentatives du run** ;
4. l'identifiant de tentative est **strictement incrémenté dans le même
   run** : `tentative-1` → `tentative-2`. Un identifiant réutilisé ferait
   deux tentatives d'un seul répertoire ;
5. le successeur reçoit **de nouvelles identités d'ordres**. C'est le point
   technique central, et il est contraint : `client_id` est **déterministe**
   sur `(candidat, coin, frontière, intention)`, et l'étiquette de la sonde
   ne porte pas la tentative — rejouer le même plan rendrait donc les
   **mêmes `cloid`**, que L1 refuse (« aucun renvoi d'un identifiant déjà
   connu, quelle que soit son issue »). La tentative est donc portée par
   **l'étiquette**, d'où tous les `cloid` dérivent. La propriété que
   l'étiquette existe pour tenir — « les identités du plan sont celles que
   le journal écrit » — est conservée : le journal porte la même étiquette ;
6. l'incarnation est **neuve et tirée**, jamais héritée : c'est le
   `Recorder` gelé qui la tire à l'ouverture ;
7. **tous les scénarios du plan recommencent depuis leur début.** Aucun
   scénario, résultat, borne, accusé, ordre ni fill de la tentative rompue
   n'est repris comme preuve. §6.5 est explicite : « il ne sauve rien de la
   précédente », y compris les scénarios dont toutes les lignes précèdent
   la rupture — parce qu'un scénario se prouve aussi par ses bornes de
   position nulle, postérieures à elle.

Le rejeu **ouvre** la tentative ; il ne l'exécute pas. L'exécution reste
`Pilot.run`, inchangé.

## Chemin d'erreur

Cinq des sept actions correctives distinctes ; aucune n'ouvre de successeur :

1. **pas de position nulle prouvée** — le lecteur rend `ARMED` ou
   `BLOCK_TERMINAL`. Aucun rejeu, `BLOCK_TERMINAL`. *La campagne est finie ;
   Vincent décide.*
2. **rien à rejouer** — répertoire de tentative absent, ou illisible.
   *Corriger le chemin.*
3. **un successeur existe déjà** — le rejeu est **idempotent** : un second
   appel ne crée pas un deuxième successeur, il rend le premier. *Lire le
   successeur qui existe.* Sans cette branche, deux appels ouvriraient deux
   tentatives concurrentes sur le même run, avec deux jeux d'ordres.
4. **le successeur ne peut pas être ouvert** — identifiant de tentative
   illisible ou non incrémentable, répertoire occupé par autre chose.
   *Corriger la racine des tentatives.*
5. **traçage impossible** — le statut `rompue` ou le registre du run ne
   s'écrit pas durablement. Aucun successeur : §6.2 appliquée au rejeu, la
   sonde n'agit pas là où elle ne peut pas témoigner. *Réparer le disque.*

`UNKNOWN` n'est jamais `FLAT`. Aucun de ces chemins n'ouvre de tentative.

**Le compte de l'en-tête est SEPT** : ces cinq, plus l'interruption et la
reprise. Aucune n'a été fusionnée pour faire baisser le nombre.

## Interruption

Le processus meurt **pendant** le rejeu. Deux instants, et les deux sont
fermés : avant que le successeur ne soit inscrit, rien n'a été ouvert et un
relancement repart de zéro ; après, le successeur existe et la branche 3 le
rend au lieu d'en créer un second. Si le successeur a commencé à écrire et
meurt, **c'est une nouvelle rupture** : elle passe par C1 et C1b comme la
première, l'état reste `ARMED`, et **jamais une réussite implicite**. Une
tentative ouverte n'est pas une tentative réussie.

## Reprise

Relancer le rejeu sur la même tentative rompue rend **le même successeur**,
sans en créer d'autre : l'opération est idempotente parce que son effet est
inscrit sur le disque et relu, jamais tenu en mémoire. Deux exécutions
s'accordent, et un tiers peut vérifier quelle tentative a succédé à
laquelle sans rejouer la campagne.

## Surfaces jumelles

- **le verdict** — `flat_proven.verdict` est appelé, jamais réimplémenté,
  et jamais court-circuité par un paramètre. Une seconde façon d'établir la
  position nulle prouvée divergerait le jour où l'une bouge, et ce jour-là
  le rejeu partirait sur une preuve que le lecteur refuse.
- **la dérivation des identités** — `client_id`, gelée, et l'étiquette de
  `Probe`. Aucun `cloid` n'est fabriqué ici.
- **le nom du transcript de récupération et les états** — importés de
  `recovery` et `flat_proven`, jamais redéclarés.
- **le plan** — celui de la sonde du successeur, construit par `Probe`,
  jamais recopié ni amendé.

## Doubles nécessaires

Aucun double neuf, et **aucun transport** : ouvrir une tentative n'appelle
rien. Les tentatives rompues viennent du **vrai `Pilot.run`** interrompu par
`crash_harness`, puis reprises par C1 — le montage de C1b, réutilisé tel
quel. La fixture de C1 reste **non-oracle** : elle ne produit pas de ligne
`plan`, donc aucune identité engagée, donc aucun `FLAT_PROVEN` possible.

Les cas de refus s'obtiennent en **retirant** des octets d'un répertoire
réel — une lecture de clôture, une ligne `block` — pour faire tomber le
verdict, jamais en fabriquant un verdict.

## Bloqueur MVP contre dette

**Bloqueur, tenu ici** : le verdict relu et jamais fourni ; `FLAT_PROVEN`
seule entrée ; `BLOCK_TERMINAL` sinon ; l'identifiant strictement
incrémenté ; l'incarnation neuve ; les identités neuves ; le statut
`rompue` publié et la tentative rompue présente dans la liste du run ; tous
les scénarios repris depuis leur début ; l'idempotence ; l'interruption
fermée ; les sept branches.

**Dette D5, déclarée** : le rejeu **ouvre** la tentative sans l'exécuter.
L'enchaînement automatique — ouvrir puis lancer `Pilot.run` sur le
successeur — n'est pas livré : il exigerait une autorisation d'opérateur
pour la tentative neuve, et une autorisation qu'un programme s'accorde
lui-même n'est plus une autorisation. *Fermeture* : à la tranche du runner
canary (L4), avec le mécanisme d'autorisation par tentative. Non bloquante
pour le testnet : un opérateur ouvre le rejeu puis lance la tentative, ce
qui est le comportement voulu tant que la porte reste humaine.

**D1 à D4 restent ouvertes, inchangées**, avec leurs checkpoints.

## Tests d'effet attendus

| Le comportement retiré | Le test qui tombe |
|---|---|
| le verdict relu des fichiers | un verdict passé en paramètre ouvre un rejeu |
| `FLAT_PROVEN` seule entrée | une tentative `ARMED` se rejoue |
| `BLOCK_TERMINAL` sans preuve | l'absence de preuve rend autre chose |
| l'incrément strict de l'identifiant | le successeur réutilise `tentative-1` |
| les identités neuves | les `cloid` du successeur sont ceux de la rompue |
| l'incarnation neuve | l'incarnation du successeur figure dans la rompue |
| le statut `rompue` publié | le répertoire rompu ne porte aucun statut |
| la tentative rompue dans la liste du run | elle disparaît du registre |
| tous les scénarios repris | un scénario de la rompue est compté comme acquis |
| l'idempotence | deux appels créent deux successeurs |
| le refus quand le traçage échoue | un successeur s'ouvre sans que le statut soit écrit |

Les assertions portent sur le **disque** : le registre et les répertoires
sont relus, jamais l'objet rendu.

## Règle d'arrêt

- **Plus de 260 lignes de production** : la tranche se scinde avant
  d'écrire une ligne de plus — la décision de rejeu d'un côté, l'ouverture
  du successeur de l'autre — et le morceau qui **décide** garde le verdict
  relu. Le plafond dur reste 300, sans exception.
- **Un changement nécessaire dans C1, C1b, `probe.py` ou `execution.py`** :
  l'unité s'arrête et le rapport le dit. Aucun n'est prévu — la tentative
  est portée par l'étiquette précisément pour n'en toucher aucun.
- **Toute nouvelle question normative** arrête C2 avant le code.
- **Trois refus locaux du préflight** : retour au cadrage.
- **Second BLOCK de la même famille** : arrêt et rapport. Deux cycles CI.
