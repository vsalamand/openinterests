---
resultat_executable: le verdict de position nulle prouvée se lit des octets laissés par la reprise, jamais d'une valeur tenue en mémoire
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.5-ADDENDUM.md
lignes_production_estimees: 297
branches_non_nominales: 7
budget_semantique: 4
---

# Tranche — le lecteur de position nulle prouvée (unité C, C1b)

*Deuxième des trois morceaux. C1 a livré l'écriture (§6.2, §6.3) et est
mergée (`8356b2b`) ; celui-ci livre la lecture (§6.4). Le rejeu (§6.5) est
C2 et n'entre pas ici.*

*Cadrage refait une fois, après une première implémentation mesurée à 325
lignes : le périmètre n'a **pas** été réduit — il est indivisible, un
lecteur qui conclurait sans le contrôle des orphelins rendrait un faux
positif — et le dépassement a été résorbé par trois passes de compaction du
code et de la prose, non par un retrait de condition. **297 lignes
mesurées**, sous le plafond de 300. Le chiffre déclaré ici est la mesure,
pas une estimation revue à la hausse pour faire passer du code.*

**Autorité applicable** : contrat 1.2 consolidé + addenda 1.3, 1.4 et
**1.5** (`a7849983e4eeae658e2ff4cdab3f92d6eec748733cc4886d12723b5e067f60d0`,
mergé par la PR #445). L'addendum 1.5 définit l'**identité engagée de la
tentative rompue** et borne à ces identités la condition de statut terminal
du §6.4. Sans lui cette tranche ne pouvait pas s'écrire : le §6.4 ne disait
pas de qui il exigeait quoi.

## Incertitude décisionnelle réduite

*Ce que la reprise a écrit permet-il de conclure ?* C1 rend `ARMED` en
toutes circonstances — délibérément : §6.1 met toute rupture en `ARMED`, et
seul §6.4 peut en sortir. Tant que ce lecteur n'existe pas, **aucune
tentative rompue ne peut redevenir sûre**, donc aucune campagne
interrompue ne reprend, donc le rejeu de C2 n'a pas d'entrée et le premier
ordre réel reste bloqué. C'est le seul morceau qui ferme cette question.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Protégés et immobiles : capital,
secrets, ordres indéterminés, mise à plat, récupération. Ce lecteur rend la
récupération **exploitable** ; sans lui, C1 est une trace que personne ne
sait lire, et « récupération impossible » est un BLOCKER de
`docs/LIVRAISON.md`.

## Chemin nominal

Une fonction **pure** reçoit le répertoire de tentative, le journal L1, le
plan et une borne de sondages. Elle n'appelle rien, n'écrit rien, ne
construit aucun transport. Elle relit, dans cet ordre :

1. `recovery-transcript.jsonl` — la chaîne se relit depuis son `genesis` ;
2. **l'ancrage** : le préfixe du journal tronqué à `journal_len_at_open`
   retrouve exactement `journal_sha_at_open`. C'est ce qui rattache le
   verdict au journal *tel que la panne l'a laissé*, et non à celui qu'a
   écrit la reprise elle-même ;
3. **les identités engagées** (addendum 1.5) : dans la chaîne valide du
   transcript **brisé**, avant la rupture, les `cloid` qui figurent à la
   fois dans les intentions d'une ligne `plan` lisible **et** dans les
   arguments d'une ligne `call place` lisible. Les deux conditions sont
   cumulatives ;
4. **l'inventaire** reconstruit sur le préfixe par la fonction L2 gelée ;
5. **le journal lié** : une ligne `block`, et une ligne `neutralise` pour
   **chaque `cloid` de l'inventaire** — l'inventaire L2 reste l'autorité
   pour la neutralisation, et l'addendum 1.5 ne le borne pas ;
6. **la borne** : le `seq` de la dernière neutralisation enregistrée. Les
   lectures qui prouvent lui sont **postérieures** — une lecture antérieure
   décrit l'exchange d'avant l'annulation ;
7. **les cinq catégories de lectures de clôture** — `orderStatus`,
   `clearinghouseState`, `openOrders`, `userFills`, `userFillsByTime` —
   **présentes et conclusives**. Une catégorie absente, un `no_answer`,
   une enveloppe inconnue : le transcript est incomplet, et **aucun
   transcript de récupération incomplet ne produit une position nulle
   prouvée** ;
8. **par identité engagée**, une `answer orderStatus` de classe
   **terminale** portant un **`oid`**. Un `unknownOid` sur une identité
   **jamais engagée** est attendu, enregistré, **non bloquant** ;
9. **aucune position** sur les coins du plan à la dernière lecture d'état ;
10. **aucune identité du plan encore ouverte** dans `openOrders` ;
11. **l'attribution du §5.6** appliquée aux `openOrders` et aux `userFills`
    du transcript de récupération : tout ordre ou fill **orphelin dans la
    fenêtre du run** laisse `ARMED` ;
12. **toute réduction exécutée est suivie d'une relecture établissant une
    position nulle**. Une position qui disparaît sans qu'aucun ordre ne
    soit parti n'a pas été soldée : elle a été perdue de vue. **EFFET, PAS
    INVOCATION** : la sortie doit porter une `answer` établissante et être
    reduce-only — un ordre rejeté, ou un ordre d'ouverture, ne solde rien.

Les douze conditions tenues, le verdict est **position nulle prouvée**.

**Pourquoi 11 et 12 restent obligatoires malgré 3.** La définition des
identités engagées ne suffit pas à elle seule : une réduction peut
atteindre l'exchange **sans ligne `call` durable** quand le témoin est
brisé — c'est exactement le cas que §6.2 décrit. Les conditions 9 à 12
portent sur des faits d'exchange **relus**, pas sur des identités
déclarées : elles couvrent ce qu'une identité « jamais engagée » selon le
transcript aurait pu faire malgré tout.

## Chemin d'erreur

Le verdict par défaut est `ARMED` ; il faut réunir **toutes** les
conditions pour en sortir. Cinq des sept actions correctives distinctes :

1. **rien à lire** — pas de transcript de récupération. `ARMED`.
   *Lancer la reprise (C1) sur ce répertoire.*
2. **la tentative est inexploitable** — la chaîne du transcript de
   récupération ne se relit pas, **ou** le transcript brisé porte un
   `call place` sans ligne `plan` antérieure correspondante, ce que
   l'addendum 1.5 déclare **incohérent**. `ARMED`. *Décision de Vincent :
   sonder encore ne réparera jamais une trace incohérente.*
3. **ancrage incohérent** — le préfixe ne retrouve pas son empreinte, ou le
   journal est illisible. Le verdict ne se prononce pas sur un journal
   qu'il ne peut pas rattacher. `ARMED`. *Mettre la fin de fichier de côté,
   restaurer le journal lié.*
4. **non probant** — l'une quelconque des conditions 4 à 12 manque :
   `block` absent, `neutralise` manquante, catégorie absente ou non
   conclusive, lecture antérieure à la neutralisation, `unknownOid`
   persistant sur une **identité engagée**, position résiduelle, identité
   du plan encore ouverte, orphelin dans la fenêtre, réduction sans
   relecture nulle. `ARMED`, **et la raison est nommée** : un verdict qui
   ne dit pas ce qui manque oblige à relire tout le répertoire à la main.
   *Sonder encore, dans la borne.*
5. **borne épuisée** — la borne est à zéro sans que les conditions
   tiennent. `BLOCK_TERMINAL` : la campagne est finie. *Vincent décide.*

`UNKNOWN` n'est jamais `FLAT`. Aucune absence, aucune réponse inconnue,
aucune lecture interrompue, aucune incohérence d'ancrage ne produit une
position nulle prouvée.

**Le compte de l'en-tête est SEPT** : ces cinq, plus l'interruption et la
reprise. Aucune n'a été fusionnée pour faire baisser le nombre ; les deux
causes du point 2 sont réunies parce qu'elles appellent **la même** action.

## Interruption

Le lecteur est **pur** : aucune écriture, aucun verrou, aucun appel réseau,
aucune ressource durable. Interrompu, il ne laisse aucun état partiel — le
répertoire et le journal sont ceux d'avant. C'est une propriété de
conception : un lecteur qui écrirait, ne serait-ce qu'un cache, deviendrait
un acteur, et son verdict porterait sur des octets qu'il aurait touchés.

## Reprise

Relancer **est** la reprise, et deux exécutions sur les mêmes octets
rendent le même verdict : le lecteur n'a aucune mémoire entre deux appels.
C'est ce qui le rend rejouable par un tiers — Vincent, une revue, un audit
— sans rejouer la campagne. Corollaire tenu par un test : le verdict **ne
dépend pas** de ce que `recover()` a rendu, et il tombe si l'on retire le
fichier qu'il relit.

## Surfaces jumelles

- **l'inventaire** — le lecteur calcule **exactement** celui de la reprise,
  sinon les deux divergent et l'un exige une neutralisation que l'autre
  n'attend pas. `recovery._inventory` est appelé, jamais réécrit ; il
  reçoit un objet de préfixe en lecture seule. C'est la surface jumelle la
  plus dangereuse de l'unité C.
- **la définition de l'identité engagée** — elle vit dans l'addendum 1.5 et
  s'implémente **une fois**, ici. `recovery.py` ne la connaît pas et n'en a
  pas besoin : il n'a rien à conclure.
- **la classe d'un statut terminal** — `classify_status`,
  `TERMINAL_STATUS`, gelées.
- **la lecture d'un `oid`** — `read_oid`, gelée.
- **les noms et les états** — `recovery.RECOVERY_TRANSCRIPT`, `ARMED`,
  `FLAT_PROVEN`, `BLOCK_TERMINAL`, importés, jamais redéclarés.
- **la relecture d'un transcript** — `transcript.read`, qui sait déjà dire
  chaîne, troncature et lignes lisibles.

## Doubles nécessaires

Aucun double neuf, et **aucun transport** : ce lecteur n'appelle rien.

**La fixture de C1 est NON-ORACLE pour ce lecteur, et c'est nommé.** Elle
pilote `Executor.open_position` directement, donc le transcript brisé
qu'elle produit ne porte **aucune ligne `plan`** — mesuré. Or la ligne
`plan` est la moitié de la définition d'identité engagée. Une fixture qui
ne peut pas produire le fait que le lecteur doit lire ne peut pas l'attester.

Les tentatives rompues de C1b sont donc produites **par le vrai
`Pilot.run`** — montage `_campagne` de `tests/test_probe_pilot.py`,
autorisation sur disque, doublure stricte — **interrompu par
`crash_harness`**, ou par une fixture dont l'équivalence est **explicitement
démontrée** ligne à ligne. La preuve doit contenir, et un test le vérifie :

1. la **ligne `plan` réelle** ;
2. la **ligne `call place` durable** ;
3. le **journal L1 correspondant** ;
4. le **point d'interruption contrôlé** ;
5. au moins une **identité engagée** ;
6. au moins une **identité du plan jamais engagée** ;
7. un cas **reduce-only potentiellement parti sans ligne `call`** ;
8. un **`call place` orphelin de ligne `plan`**, qui doit laisser `ARMED`.

Les cas non probants s'obtiennent en **retirant** des octets d'un
répertoire réel — une ligne `block`, une lecture de clôture — ou en
pilotant la doublure, jamais en fabriquant un fichier qui n'aurait pas pu
exister. Retirer une ligne au milieu du transcript casserait la chaîne et
exercerait la mauvaise branche : les troncatures se font **en fin de
fichier**, et les autres cas viennent de la trace de la doublure.

## Bloqueur MVP contre dette

**Bloqueur, tenu ici** : les douze conditions ; le verdict dérivé des seuls
fichiers ; `ARMED` par défaut ; `BLOCK_TERMINAL` à la borne ; la raison
nommée à chaque refus ; les sept branches fermées.

**Dette D4, déclarée** : le lecteur appelle `recovery._inventory`, nom privé
du module frère, pour garder **une seule** définition de l'inventaire.
C'est le compromis de D3 appliqué à l'intérieur de l'unité : un renommage
casserait le lecteur **de manière fermée** — il lèverait, il ne rendrait pas
un verdict sur un inventaire vide. *Fermeture* : à la prochaine ouverture
de `recovery.py`, exposer l'inventaire publiquement. **`recovery.py` n'est
pas modifié dans C1b** ; recopier trois lignes de filtrage créerait la
surface jumelle que ce brief nomme comme la plus dangereuse, ce qui serait
plus grave que la dette. Non bloquante pour le testnet.

**D1, D2 et D3 de C1 restent ouvertes, inchangées**, avec leurs
checkpoints. Aucune n'est rouverte ici.

**C2, le rejeu (§6.5), n'est pas cette tranche** : ouvrir une tentative de
numéro incrémenté est un second résultat exécutable.

## Tests d'effet attendus

Pour chaque condition, le test qui **tombe si elle disparaît**, obtenu en
retirant des octets d'un répertoire réellement produit par `Pilot.run` :

| Le comportement retiré | Le test qui tombe |
|---|---|
| le verdict dérivé des fichiers | il survit à la suppression du transcript de récupération |
| la vérification de l'ancrage | un journal dont le préfixe ne retrouve pas son empreinte passe |
| l'inventaire pris sur le préfixe | il est calculé après la mise à plat, donc vide, donc toute `neutralise` manquante passe |
| l'exigence de `block` | un journal sans `block` prouve la platitude |
| une `neutralise` par `cloid` de l'inventaire | un `cloid` inventorié jamais neutralisé passe |
| la borne de postériorité | une lecture antérieure à la dernière neutralisation prouve |
| les cinq catégories présentes | un transcript amputé d'`openOrders` ou de `userFills` prouve |
| la conclusivité de chaque lecture | un `no_answer` sur une lecture de clôture prouve |
| les deux conditions de l'identité engagée | une identité sans ligne `plan`, ou sans `call place`, est exigée — ou une identité engagée cesse de l'être |
| le statut terminal **avec** `oid` sur une identité engagée | un `unknownOid` sur une identité engagée clôt la tentative |
| la tolérance aux identités jamais engagées | les neuf `unknownOid` attendus bloquent, et rien ne peut plus prouver |
| le refus du `call place` orphelin | un transcript incohérent prouve |
| aucune position sur les coins | une position résiduelle relue prouve |
| aucune identité du plan ouverte | un `oid` du plan encore dans `openOrders` passe |
| l'attribution §5.6 | un fill orphelin dans la fenêtre prouve |
| la réduction suivie d'une relecture nulle | une position qui disparaît sans ordre parti prouve |
| l'**effet** de la sortie, pas son invocation | une sortie reduce-only REJETÉE par l'exchange fait prouver |
| la sortie doit être **reduce-only** | un `place` d'ouverture accepté solde une position |
| `BLOCK_TERMINAL` à la borne | la borne épuisée rend encore `ARMED` |

Le chemin nominal est exercé de bout en bout par une campagne réelle
interrompue, une reprise, puis le lecteur — et le verdict est relu par un
**second appel** du lecteur, pas par celui qu'a rendu la reprise.

## Règle d'arrêt

- **Plus de 297 lignes de production** : la tranche se scinde avant
  d'écrire une ligne de plus, et le morceau qui **conclut** garde toutes
  les conditions — un lecteur qui prouverait sans le contrôle des orphelins
  rendrait un faux positif, ce qui est pire que pas de lecteur. Le plafond
  dur reste 300 et ne souffre aucune exception.
- **Une modification de `recovery.py` qui deviendrait nécessaire** : elle
  s'établit **avant** le code, dans ce brief, ou l'unité s'arrête. Aucune
  n'est prévue.
- **Toute nouvelle question normative** arrête C1b avant le code : elle ne
  se tranche pas dans une ligne de programme.
- **Trois refus locaux du préflight** : retour au cadrage.
- **Second BLOCK de la même famille** après le premier push : arrêt et
  rapport. Deux cycles CI au maximum.
