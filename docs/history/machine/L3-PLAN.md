# L3 · sonde testnet et porte pré-live — le plan

> **Document de plan, non normatif.** Il ne modifie ni `ROADMAP-V5.2.md`, ni
> `MACHINE-V2.md`, ni aucun résultat. Les seules sources décisionnelles
> restent la spec gelée (`87fea039…bf550`, R5) et `PREREGISTRATIONS.jsonl`.

> **Réaligné sur la révision R7 le 2026-09-18** (mandat Vincent
> « réaligner la sonde Hyperliquid sur le protocole gelé actuel »). La
> révision R7 de `docs/MACHINE-V2.md` §2ter.5 a **retiré** les étiquettes
> `C1a`–`C1d` et `C4a`–`C4c` sans les redéfinir et a déclaré que ce
> document « ne vaut plus énumération de l'ensemble à mesurer ». **Cet
> ensemble est celui de §2ter.5 seul**, transposé en lignes durables par
> l'addendum 1.7 du contrat de preuve
> (`docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.7-ADDENDUM.md`),
> dont la table §2 dit ce que chaque ancien nom est devenu. Les passages
> ci-dessous qui énumèrent des scénarios sous les anciens noms — la table
> du §1, la séquence et les identités du §4 — décrivent le protocole
> **antérieur à R7** et sont conservés comme trace de ce qui a été livré
> le 2026-09-04 ; ils ne sont plus une exigence. Les critères 13, 31 et 32
> sont réécrits en place, parce qu'un critère d'acceptation se lit comme
> une exigence courante. Rien d'autre n'est modifié.

**2026-09-04.** Troisième lot du mandat de code MVP 0 (`MACHINE-V2.md`
§2quater.6). Base : `1cd4c7e` (`main`, L2 mergé). Tranche **L3-1** du
contrat de preuve L3 v1.2 consolidé (§9.1), **corrigé par l'addendum 1.3**
— la tranche L3-2, qui apporte
l'enregistreur de transcript, part d'une branche neuve après le merge.

---

## Les quatre questions, d'abord

**Qu'est-ce que ce lot cherche à savoir ?** Une seule chose :
**l'API réelle se comporte-t-elle comme documenté là où l'exécuteur en
dépend ?** Les faits de classe C de §2ter.5 sont, par construction, ceux
dont le chemin nominal dépend et que la documentation n'établit pas. Aucune
preuve hors ligne ne peut y répondre.

**Qu'est-ce que cette livraison-ci apporte ?** Ce qui peut être prouvé
**sans toucher l'exchange** : la porte pré-live, le runner de sonde, et
leurs propriétés fail-closed. Les mesures elles-mêmes viendront d'une
exécution externe, soumise séparément pour autorisation.

**Qu'est-ce qui bloque encore le premier ordre réel ?** Les mesures de
classe C publiées, la porte pré-live verte sur un compte réel, puis le
runner canary (L4) et la décision de financement de Vincent.

**Quelle est la prochaine action concrète ?** La revue de cette PR hors
ligne. Aucune sonde réelle, aucune action VPS, aucune clé, aucun dépôt.

---

## 1 · Ce que L3 doit produire, d'après la spec gelée

`MACHINE-V2.md` §2quater.6, ligne L3, et §2quater.2.3 *(b)* et *(c)* :

| Élément | Source | Prouvable hors ligne ? |
|---|---|---|
| **C1a–d** retrouver un ordre par son `cloid` | §2ter.5 | **non** — c'est la mesure |
| **C2** fills par `oid`, partiel comme total | §2ter.5 | **non** |
| **C3** latence d'indexation | §2ter.5 | **non** |
| **C4a–c** neutralisation après accusé perdu | §2ter.5 | **non** |
| **sonde de mise à plat** : accusé perdu provoqué, redémarrage avec position | §2quater.2.3 *(b)* | **non** sur l'exchange ; le protocole lui-même est déjà prouvé hors ligne par L2 (F1–F6) |
| **porte pré-live** : retrait tenté, refus structuré, `UNKNOWN` reconstruit | §2quater.2.3 *(c)* | **oui** pour sa LOGIQUE, sur adaptateur injecté ; non pour le refus réel |
| **runner de sonde** : séquence, identités, publication | §2quater.6 point 4 | **oui** |
| **plan de déploiement VPS** | §2quater.6 point 5 | soumis **séparément** |

**La règle qui gouverne tout le lot** : *« aucune sonde hors classe C »*.
Un scénario qui n'est pas dans la table de §2ter.5 ne se lance pas.

---

## 2 · La tension normative, et sa résolution

La porte pré-live exige un **retrait tenté par la clé d'agent, l'appel
réellement exécuté**. Le transport n'a aucun verbe de retrait — son en-tête
dit que ce contrôle « appartient à la porte pré-live ». Or la colonne des
garanties de L3 dit **« L1 + L2 inchangés (bytes) »**.

Ajouter le verbe au transport violerait la seconde ; le réimplémenter
ailleurs recréerait la surface jumelle que ce projet paie en boucle.

**Résolution retenue** (acceptée en revue) : un module de câblage neuf
construit le signataire **une seule fois** et l'injecte au transport comme
à la porte. `HyperliquidTransport` accepte déjà `signer=` ; la porte accepte
un **adaptateur de retrait**. Zéro octet de L1/L2 modifié, zéro duplication.

**Et la frontière de confiance, fermée par la tranche L3-1** (contrat §7.2,
tel que remplacé par l'addendum 1.3 §1.1 et §2.1
et §9.1) : la politique de qualification n'est plus injectable, et la sonde
n'accepte plus aucune mesure. Un appelant qui peut fournir la signature qui
fait passer, ou la conclusion d'un scénario, fait prouver au code ce qu'on
lui a donné — pas ce que l'exchange a dit.

**Et une condition qui vient de la revue, plus forte que le partage** :
partager le signataire ne prouve pas que le retrait a été TENTÉ. L'oracle
est donc posé **à la dernière frontière avant l'exchange** — sur
l'adaptateur de retrait lui-même, dont on compte les appels.

Les **quatre** empreintes gelées, contrôlées octet pour octet à chaque
exécution de la suite — les trois de L1 et L2, plus la politique de retrait
livrée vide par ce lot :

```
execution.py         15d8cd8c6d6698f8a363e7f6389928faf60740f57627822b0abdb3a09cdb5cd2
hl_transport.py      4b947ed173d6ba32e8b3c07e3d2baa479dde8be8f7ad23f5574431f5024d1b6e
safety.py            5cc5268f011aee59a00c3c3ca056984440d7ff8da3244d757d9e5ff0a4d60b73
withdrawal_policy.py eb56e07f60954032878d984cd7e886f836468fdf2ff73adf7f19ad794ce11cfe
```

`docs/v5/FREEZE.json` n'est pas touché : il épingle des révisions de spec
sous l'autorité de Vincent, et cette politique est un artefact d'exécution
du lot L3 (contrat §7.1).

---

## 3 · La porte pré-live — cinq issues, et une seule vaut PASS

La leçon de #404 §3.2 est le cœur du contrôle : *un contrôle qui n'a pas
appelé n'est pas un contrôle*. La livraison rejetée rapportait « retrait
refusé » sans avoir jamais atteint l'exchange — le contrôle le mieux noté
aurait été celui qui n'appelle rien.

| Issue | Quand | Verdict |
|---|---|---|
| `REFUSED_PERMISSION` | appelé **et** refus dont la signature est **déclarée** dans la politique gelée, comparée par **égalité de structure** après normalisation des espaces et de la casse | **PASS** — et c'est le seul |
| `TO_QUALIFY` | appelé, refusé, mais pour une raison qui ne prouve rien sur la permission — montant, frais, solde, compte, message générique | jamais PASS |
| `ACCEPTED` | l'appel a eu lieu, l'exchange n'a pas refusé | **FAIL** — la clé d'agent peut retirer, la précondition est fausse |
| `UNKNOWN` | réponse vide, illisible, enveloppe inconnue, forme empruntée aux ordres, ou l'appel a levé | jamais PASS |
| `NOT_RUN` | clé absente, SDK absent, réseau non déclaré, compte absent — l'appel n'a **pas** eu lieu | jamais PASS |

**Et la politique est VIDE, gelée, et non injectable.** Aucun code officiel
n'établit que la clé d'agent est interdite de retrait — la documentation dit
seulement que les API wallets « servent uniquement à signer ». La remplir au
jugé ferait passer la porte sur une chaîne que personne n'a documentée.

Quatre propriétés la tiennent :

- elle vit dans `withdrawal_policy.py`, **une seule constante, rien
  d'autre**, dont l'empreinte est épinglée dans `prelive.py` et vérifiée
  **à chaque contrôle** : un octet changé ferme la porte au lieu de
  l'ouvrir ;
- **ni la porte ni le câblage n'acceptent de paramètre de politique** — un
  test d'introspection le tient ;
- **et la politique qui qualifie est un INSTANTANÉ AUTORITAIRE**, pris en
  une seule lecture des octets vérifiés — jamais l'objet importé, jamais
  une relecture. Il porte les octets, l'empreinte, la structure et la
  version : c'est lui qui qualifie et lui qu'on publie. Si les octets ont
  bougé pendant l'appel, l'issue est `UNKNOWN` explicite ; si le fichier
  est absent ou illisible, c'est `NOT_RUN` et **zéro appel**. Un dictionnaire en mémoire se modifie sans qu'un octet
  du fichier bouge : l'empreinte restait bonne — elle ne parle que des
  octets — et une entrée ajoutée à l'exécution ouvrait la porte. La
  politique active est extraite du FICHIER par `ast.literal_eval`, après
  vérification de l'empreinte et de la forme du module : rien qui
  s'exécute, rien qui se calcule, et toute autre forme rend la porte
  `NOT_RUN` ;
- la fonction de qualification est **pure** : elle prend une politique en
  argument et rend une **classe de refus**, jamais un verdict de porte.
  C'est ainsi que le chemin PASS reste prouvé sans être atteignable.

Chaque entrée future porte une **base** fermée à deux valeurs — `documented`
(référence, citation et empreinte de la page officielle) ou `differential`
(protocole préautorisé par Vincent, et le run publié qui l'a exécuté). Une
entrée sans base admise n'établit rien — **et l'étiquette ne remplace pas
la preuve** : une entrée `documented` est ignorée tant qu'elle ne porte pas
sa référence, sa citation et l'empreinte 64 hexadécimaux de la page telle
qu'elle a été lue ; une entrée `differential` tant qu'elle ne nomme pas son
protocole ET son run publié. Sans le run, il n'y a pas eu d'exécution ;
sans le protocole, personne ne l'a autorisée. Quand l'entrée porte un code
structuré, ce code est comparé lui aussi. Tant que la politique est vide,
**aucun refus n'ouvre la porte** : le premier résultat testnet est une
**mesure à qualifier**, et la forme admise sera gelée par une révision
hashée avant qu'un run puisse passer.

Un refus de retrait n'est **pas** un refus d'ordre : les deux verbes n'ont
ni le même endpoint ni la même forme documentée. `read_order_answer`
répond à « cet ORDRE a-t-il abouti ? » et sa règle §2ter.4.2 lui interdit
de voir un refus hors `statuses[i].error`. La porte lit donc la réponse de
retrait selon sa forme propre — ce n'est pas une surface jumelle, c'est une
question différente sur un verbe différent.

Le filet anti-secret, lui, est **importé** du transport plutôt que recopié :
une seule fonction masque la clé dans tout texte sortant.

---

## 4 · Le runner de sonde — ce qu'il fait hors ligne

Il **planifie** et il **publie**. Il ne mesure pas, et **il n'accepte
rien** : la moitié « preuve » de la version précédente est retirée, et pas
remplacée ici. Un validateur de dictionnaires, si minutieux soit-il, valide
ce que l'appelant a bien voulu écrire — il vérifie une rédaction, il ne
mesure rien. La lecture d'un répertoire de tentative, écrit par un
enregistreur posé sur les verbes du transport, est la tranche L3-2.

- **Séquence** : C1a, C1b, C1c, C1d, C2, C3, C4a, C4b, C4c, puis la sonde
  de mise à plat. Ordre fixe, parce que C2 se lit sur les ordres de C1 et
  que C4 exige un accusé perdu comme C1d.
- **Identités** : chaque scénario porte les `cloid` déterministes de ses
  ordres (§2ter.5), et ils ne sont pas tous de même nature. C1a et C1c
  ouvrent PUIS referment en reduce-only : deux intentions dans le même
  scénario, donc deux identités — sans elles, l'ensemble que C2 relit ne
  contiendrait aucun `oid` reduce-only. C2 est une **lecture** et ne porte
  aucun ordre. C3 mesure la latence d'indexation **du chemin de C1d et
  d'aucun autre** (contrat §5.4 et §5.8) : il n'a pas d'identité propre, il EMPRUNTE celle de
  C1d. Partout ailleurs, deux scénarios ne partagent jamais une identité —
  ils seraient indiscernables dans les mesures. **Une borne à nommer** :
  la clôture de C1d est CONDITIONNELLE (contrat de preuve §5.2, « puis clôture si une
  position existe ») et n'est donc pas pré-attribuée ici — §5.8 fait de
  l'identité de C1d une identité unique, celle que C3 emprunte. Cette
  intention-là sera nommée au moment de la mesure, en L3-2.
- **Publication** : commit, run, réseau, compte public, date — les cinq
  champs exigés, sur chaque mesure. **Le commit n'est pas annoncé, il est
  LU** sur l'arbre où la sonde tourne, et un arbre sans tête exploitable
  est un refus : un rapport ne peut revendiquer ni un commit inexistant,
  ni un commit différent du code qu'il publie. **Et lire HEAD ne suffit
  pas** : dans un arbre modifié sans commit, HEAD ne bouge pas. Tout écart
  par rapport à HEAD — modification, suppression, fichier non suivi — est
  un refus, sauf les chemins que la campagne a le droit d'écrire
  (`data/probe/`, déclarés et tenus étroits par un test).
- **Fail-closed** : les dix scénarios valent `non mesuré`, toujours, parce
  qu'aucune tentative n'a été lue. Aucun constructeur ni aucune méthode
  publique n'accepte de mesure, de preuve, de conclusion ou de scénario —
  un test d'introspection le tient.

---

## 5 · Critères d'acceptation hors ligne

1. la porte appelle **exactement une fois** l'adaptateur de retrait injecté ;
2. seul un refus dont la signature est **déclarée dans la politique gelée**,
   produit **après cet appel** et reconnu par **égalité de structure**, vaut
   le contrôle — et la politique est vide, donc rien ne passe aujourd'hui ;
3. clé absente, SDK absent, réseau absent, exception avant ou pendant
   l'appel, réponse vide ou illisible → `NOT_RUN` ou `UNKNOWN`, **jamais**
   « retrait refusé », **jamais** PASS ;
4. le compte public dérivé du câblage est **identique** pour le transport
   et pour la porte ;
5. aucun secret, clé privée ni représentation du signataire dans le
   rapport, le journal ou les erreurs ;
6. le réseau est déclaré **explicitement** ; aucun défaut ne sélectionne le
   mainnet ;
7. `UNKNOWN` est **reconstruit depuis le journal** après redémarrage,
   jamais conservé en mémoire ;
8. les **quatre** empreintes gelées — les trois de L1/L2 et celle de la
   politique de retrait — sont contrôlées **octet pour octet** ;
9. le runner publie les cinq champs et ne fabrique aucun résultat
   d'exchange hors ligne ;
10. P1–P8, L1 et L2 restent verts ; mutations régénérées, zéro survivante ;
11. la politique qui qualifie est **relue des octets vérifiés** : une
    entrée ajoutée en mémoire n'atteint jamais la porte ;
12. une entrée sans sa preuve — citation et empreinte de page pour
    `documented`, protocole et run publié pour `differential` — est
    **ignorée** : l'étiquette ne vaut pas la preuve ;
13. *(réécrit R7, 2026-09-18)* **aucun scénario n'emprunte l'identité
    d'un autre** : chaque scénario porte les `cloid` déterministes de ses
    propres intentions — une ouverture, et une clôture reduce-only
    déclarée là où une position peut exister (`remplissage-clos`
    toujours ; `repos-annule`, `repos-accuse-perdu` et `concurrence` à
    titre conditionnel) —, *C3* se mesure sur le `cloid` de
    `repos-accuse-perdu`, *C2* se lit sur les `oid` de `remplissage-clos`
    et de sa clôture, et deux réseaux ne partagent jamais une identité
    (addendum 1.7 §3) ;
14. le commit publié est **lu sur l'arbre**, jamais reçu : un rapport ne
    peut pas revendiquer un commit inexistant ou différent de son code ;
15. un **seul instantané** qualifie et est publié ; une politique qui
    change pendant le contrôle rend `UNKNOWN`, un fichier illisible rend
    `NOT_RUN` sans appeler ;
16. le SHA publié identifie le **code exécuté** : un arbre qui s'écarte de
    HEAD hors chemins d'écriture déclarés est un refus ;
17. les interfaces de la porte, du câblage **et de la sonde** sont fermées
    par **listes blanches exactes** — un paramètre renommé ne rouvre pas la
    faille, et aucun filtre implicite n'exclut un appelable public de
    l'examen — et leurs méthodes publiques n'acceptent aucun argument ;
18. le montant de retrait qui atteint le SDK est **celui qui a été
    vérifié**, jamais la valeur brute reconvertie.

**Autorité applicable** : contrat de preuve L3 **v1.2 consolidé**
(`56615c4f…`) **+ l'addendum 1.3**, qui remplace les passages du 1.2 devenus
faux (l'objet lié par identité, la politique importée) et enregistre
l'instantané autoritaire, l'unicité instantané → qualification →
publication, le contrôle des octets après l'appel, le refus d'un arbre
écarté de HEAD hors `data/probe/`, et les listes blanches d'interfaces.

### 5bis · Ce que la seconde moitié ajoute (L3-2), hors ligne

La première moitié a RETIRÉ la moitié « preuve » du runner plutôt que de la
réparer : un validateur de dictionnaires valide ce que l'appelant a bien
voulu écrire. La seconde moitié ne le remplace pas par un validateur plus
sévère — elle change de SOURCE. Cinq critères s'ajoutent aux dix-huit :

19. le transcript a un **schéma fermé** : sept `kind`, une provenance par
    `kind`, aucun champ hors table, aucun booléen hors le `reduce_only`
    d'une intention, aucun nom de prédicat en entrée — et le refus est
    STRUCTUREL, pas une liste de mots ;
20. la chaîne **se relit** : `seq` depuis 0, `prev_sha256` de la ligne
    précédente, `genesis` pour la première ; l'**incarnation est tirée**,
    jamais fournie par un appelant ;
21. règle **§6.2** tenue dans les trois parties : lectures, annulation et
    sortie reduce-only passent malgré une panne d'écriture ; une ouverture
    non reduce-only et un retrait **ne partent pas** sans leur ligne `call`
    écrite durablement ; après la première écriture impossible,
    l'enregistreur se déclare **brisé** ;
22. **un redémarrage ne lave rien** — et **une réponse n'est pas une
    conclusion** : ce qui rouvre la porte est une réponse CONCLUANTE, jamais
    la présence d'une ligne `answer` ;
23. le rapport **lit un répertoire de tentative** — un chemin, refusé par
    liste blanche de types — publie les trois mesures de §4.3 et les
    incarnations, et **ne fait passer aucun scénario**, quel que soit le
    contenu lu.

La règle d'arrêt 9.4 du contrat s'applique : campagne de mutation
régénérée à zéro survivante, dix scénarios non mesurés et porte `NOT_RUN`
sur un répertoire vide, table de gel à quatre empreintes, verdict du gate
qualité. **Rien de tout cela n'ouvre le testnet.**

### 5ter · Ce que l'unité B1 ajoute — le port, et rien qui pilote

**L'incertitude que B1 réduit est décisionnelle, et elle est unique** :
*les L1 et L2 gelés peuvent-ils être pilotés par un port témoin qui pose un
ordre `resting` sous les identités du plan, avec une mise à plat L2 qui
neutralise ces ordres ?* Si la réponse est non, l'arbitrage D2 tombe et la
règle d'arrêt §6 s'applique — retour en conception.

Elle ne livre **aucun chemin nominal** : ni `probe_pilot.py`, ni `run()`,
ni verdict de campagne, ni commande externe. Le port est exercé **par ses
tests**, qui pilotent `Executor` et `Safety` sur une doublure. Six critères
s'ajoutent aux vingt-trois :

24. **l'ordre `resting` passe par L1**, jamais à côté. Signer hors de L1
    rendrait l'ordre invisible au journal, donc à l'inventaire de la mise à
    plat, donc aux faits de §6.4 : « aucune position ne survit à un arrêt »
    deviendrait faux pour un ordre en carnet. Le port est celui que
    `Executor` reçoit, le `cloid` envoyé est celui du plan, et le `tif`
    envoyé est un `tif` qui repose — `Ioc` est refusé à la construction du
    plan, parce qu'un ordre immédiat-ou-annulé ne repose jamais ;
25. **la mise à plat de `safety.py` neutralise ces ordres-là.** C'est la
    seconde moitié de la question, et elle se prouve par effet : un ordre
    posé par ce chemin disparaît du carnet après `flatten`, la ligne
    `block` précède les annulations, et rien n'est réécrit dans L2 ;
26. **le prix vient de `metaAndAssetCtxs`, et de lui seul.** Une réponse
    porte `szDecimals` et `markPx` **au même instant** ; un appel, une
    ligne `call`, une ligne `answer` — c'est elle qui les date. `midPx` et
    `oraclePx` de la même réponse ne dimensionnent rien, `userFillsByTime`
    non plus : un fill est un prix passé. Sans lecture exploitable,
    **l'intention ne part pas** — zéro appel signé, scénario non mesuré,
    et la borne décide ;
27. **trois valeurs, trois noms, jamais confondus** (§1bis) :
    `reference_mark_px` valorise et dimensionne, `limit_px` est le prix qui
    PART, `tif` est le comportement demandé. `reference_seq` est la
    **seule** jointure entre le prix envoyé et la lecture qui le fonde, et
    un lecteur refait le calcul depuis la ligne. La quantité est **dérivée**
    — le plus petit multiple du pas dont le notionnel atteint le minimum —
    et la constante `0.01` est refusée ;
28. **une intention est un `call place` au plus.** Le port ne relance pas,
    quelle que soit la réponse, et il ne s'en remet pas au refus de L1 pour
    ça. Un `cloid` hors du plan ne part jamais. Aucun booléen n'atteint une
    ligne locale hors le `reduce_only` d'une intention : le `role` du plan
    dit la même chose sans en être un ;
29. **le pilote ne désarme jamais le coupe-circuit**, et la panne du témoin
    ne bloque aucune réduction du risque (§6.2), des **deux côtés de
    l'appel** — que l'écriture tombe avant l'appel ou sur la réponse déjà
    revenue. Ce second cas est arrivé pour de bon : la campagne l'a nommé,
    parce que le premier témoin brisé du test tombait dès la ligne `call`
    et n'atteignait jamais la branche `answer`.

**La doublure ne revendique rien.** Elle vit dans `tests/`, expose
exactement les deux seams que le transport gelé expose déjà — `http(body)`
et un signataire à quatre méthodes —, et chaque forme qu'elle rend est une
forme que les lecteurs **gelés** de L1 savent lire. Une forme que L1 ne lit
pas n'existe pas ici : il n'y a pas de seconde description de l'API. Sa
table d'événements est fermée, et un nom hors table **lève** au lieu de
produire une transition inventée. Elle prouve **H** — les lignes, les
appels, les identités, les transitions — et **jamais T** : ce que
l'exchange répond reste soumis à l'autorisation séparée de Vincent.

Aucune clé, aucun `.env`, aucun appel Hyperliquid, aucun testnet, aucun
VPS, aucun capital. Aucun test de cette unité n'écrit sous `data/probe/`.

#### Le round correctif — ce que le contrôle qualité a vu et que je n'avais pas vu

Le premier passage de B1 a été **bloqué**, et à juste titre. Trois défauts,
et deux d'entre eux étaient le même vu par ses deux bouts.

**Le port ne demandait jamais sa porte à l'enregistreur.** `may_call` existe
depuis L3-2, elle EST la porte de §6.2, et le port l'ignorait. Conséquence
directe : quand le témoin ne pouvait plus écrire, `mark()` rendait quand
même une lecture `acceptée`, et l'ouverture partait avec un
`reference_seq` nul — c'est-à-dire sans la jointure dont le contrat dit
qu'elle est la seule. Le critère 21 disait déjà « une ouverture non
reduce-only ne part pas sans sa ligne `call` écrite durablement ». Elle
partait.

La correction sépare deux faits que je confondais : **le prix est LU**, donc
utilisable tout de suite pour réduire le risque ; **la lecture est PROUVÉE**,
donc capable de fonder une ouverture. Une lecture non prouvée reste un prix ;
elle ne fonde rien. Et l'état brisé n'a pas de second registre : le port
relit `Recorder.broken`, parce que deux sources du même fait divergent le
jour où l'une bouge — et ce jour-là on ne sait plus laquelle croire.

**La doublure perdait l'identité du client à l'exécution.** Un ordre qui
passait de `resting` à `filled` laissait son `cloid` derrière lui, donc
`orderStatus(cloid)` rendait `unknownOid` au cas nominal de C1a. Le chemin
que B1 existe pour tenir n'était pas représentable, et aucun test ne s'en
plaignait. L'exécution emporte désormais le `cloid`, et `orderStatus` le
retrouve.

**Sur la doctrine d'envoi, l'arbitrage a maintenu le contrat** : une
intention est un `call place` au plus, une exception après l'envoi ne prouve
pas que rien n'est parti, et le `cloid` reste tenté. Ce qui change est
l'alignement : ce qui tombe autour d'une clôture reduce-only rend `UNKNOWN`
comme sur le chemin `resting`, au lieu de s'en remettre à ce que le
transport gelé attrape pour son compte. Et une seule exception, étroite, à
« le `cloid` reste tenté » : une panne de **signataire** se produit avant que
quoi que ce soit puisse partir — le transport gelé le dit lui-même, « rien
n'a été demandé à l'exchange » —, donc elle ne consomme pas l'identité. Les
deux règles se séparent exactement là où la certitude s'arrête.

**Enfin, quatre tests bouclaient sur des intentions sans avoir établi qu'il
y en avait.** Un plan vide les aurait laissés verts. Le recensement est
maintenant posé d'abord — dix scénarios, onze intentions, leurs rôles — et
la structure positionnelle de la table est confrontée champ par champ, par
son nom : un réordonnancement silencieux des colonnes ne passe plus.

Onze mutations nouvelles couvrent ce round. Quatre d'entre elles ont
survécu au premier contrôle individuel, et c'est le contrôle qui l'a dit :
mes tests refusaient au bon endroit pour la mauvaise raison — le refus
venait de la référence, jamais de la ligne. Les tests visent désormais la
fenêtre exacte.

**La doublure, elle, n'est pas mutée**, et c'est délibéré : la campagne
mesure du CODE DE PRODUCTION — « chaque mutation est un défaut qui a déjà
existé » y désigne un défaut de la machine, pas d'une fixture. La perte de
l'identité du client est tenue par les deux tests qui l'exercent, et j'ai
vérifié qu'ils tombent quand l'association disparaît : ce sont eux le
garde, pas une ligne d'artefact.

#### La frontière de publication — un rapport n'existe que pour être publié

Le second passage du contrôle qualité a bloqué sur un défaut que B1 avait
introduit et qu'aucun test ne voyait : **`report()` rendait un objet que
`json.dumps` refuse**. Le plan est devenu immuable dans cette unité — des
`MappingProxyType` dans des tuples —, la conversion a été écrite pour
`plan_sha256`, et le rapport ne l'a pas eue. Le même fait — « le plan est
publiable » — encodé à deux endroits, corrigé à un seul.

Le rapport ne tombait pas à sa construction. Il tombait à sa PUBLICATION,
c'est-à-dire chez son lecteur, qui n'a plus le contexte. Et il ne tombait
dans aucun test parce qu'aucun test ne le sérialisait — alors que la
sérialisation est la seule chose pour laquelle il existe.

**La correction ferme la frontière, pas l'occurrence.** Une projection
canonique unique, `publishable_plan`, que partagent l'empreinte et le
rapport, et que partagera toute ligne de transcript ou d'artefact qui
publiera ce plan. Elle ne rend que des types JSON natifs, récursivement,
reconnus par leur type EXACT et non par héritage — une chaîne d'énumération
franchirait la frontière sous le nom de son type parent, en perdant ce qui
la distinguait. Elle rend des objets neufs à chaque appel, de sorte que le
plan interne reste gelé et que ce qu'un lecteur modifie n'est jamais
l'objet que l'empreinte atteste. L'empreinte, elle, **n'a pas bougé** : la
projection encode exactement ce que l'ancien calcul encodait.

**Et elle REFUSE au lieu de convertir.** C'est le point le moins évident et
le plus important. Chaque forme sans JSON a une conversion plausible et
fausse : `str(Path)` publie l'arborescence d'une machine, `list(set)` publie
un ordre que personne ne tient, `NaN` traverse `json.dumps` sous un nom que
la norme ne connaît pas, et une clé entière `1` devient un champ nommé
`"1"` sans que rien ne proteste — un aller-retour qui ne referme pas est
une publication qui ment sur son contenu.

Les autres sorties publiques de l'unité ont été balayées dans la même
passe : les six verbes du port ont été exercés, et chaque ligne écrite
comme chaque issue rendue à L1 traverse `json.dumps` sans `default=` puis
revient identique. Elles passaient déjà ; elles sont désormais tenues.

Sept mutations nouvelles couvrent cette frontière, dont l'une rejoue
exactement le défaut livré. Une a survécu au contrôle individuel — la clé
non chaîne, que rien n'exerçait — et le test manquant a été écrit.

### 5quater · Ce que l'unité B2 ajoute — le pilote, sans l'autorité

**L'incertitude que B2 réduit** : une campagne peut-elle être *autorisée,
exécutée, arrêtée, réarmée et rapportée hors ligne* sans fabriquer de
preuve, ni posséder elle-même l'autorité de se désarmer ?

La seconde moitié est la plus importante. Le pilote **ne prononce jamais**
le désarmement : il CONSTATE qu'un opérateur l'a prononcé, en relisant le
journal. La commande vit dans `scripts/machine/probe_unblock.py`, que le
module du pilote n'importe pas et ne peut pas appeler. Une fonction de
désarmement posée à côté du code qu'elle doit borner n'est pas une borne.

Six critères s'ajoutent aux vingt-neuf :

30. **un plan, une empreinte, partout.** Le pilote reçoit l'unique plan
    immuable de B1 et n'en calcule aucun second — un compteur de
    construction le tient, à un sur tous les chemins. La même empreinte
    figure dans l'autorisation, le `genesis`, l'exécution et le rapport ;
31. **l'autorisation nomme exactement neuf choses** — run, réseau, compte,
    **commit** (ajouté le 2026-09-18, addendum 1.7 §7), plan, politique,
    modules, fenêtre, tentative — et toute divergence vaut
    `NOT_RUN` avec **zéro transport ouvert**. Le mainnet est refusé avant
    toute dérivation, tout signataire et tout transport ; le désarmement
    attendu doit être le **dernier** événement du journal, faute de quoi une
    campagne close passerait pour autorisée ;
32. **aucune procédure facultative.** Cinq scénarios depuis R7
    (`repos-annule`, `repos-accuse-perdu`, `remplissage-clos`,
    `concurrence`, `flat` — dix sous le protocole antérieur), cinq
    procédures concrètes, table fermée confrontée au plan avant l'ouverture
    de la tentative ; **chaque fait de §2ter.5 qu'un scénario porte est
    classé à part** — établi, négatif ou non mesuré (addendum 1.7 §6). `RUN` exige, par scénario prévu, une **issue durable et
    relue** : des appels, et chacun relié PAR SON IDENTITÉ à une `answer`,
    un `no_answer` ou un `discard`. Une ligne `plan` ne suffit pas — elle
    est écrite AVANT que le scénario tourne, donc elle déclare une
    intention et n'atteste aucun résultat ;
33. **un résultat négatif poursuit la campagne**, classé, réconcilié, revenu
    plat. Ce qui l'arrête est l'INCONNU. La distinction est toute la
    doctrine : on continue sur une mauvaise mesure, jamais sur un doute ;
34. **la mise à plat est celle de L2, et il n'y en a pas d'autre.** Toutes
    les annulations sont postérieures à la ligne `block`, et une mise à plat
    finale non établie interdit `RUN` — quelle que soit la qualité du reste ;
35. **toute sortie réarme.** Campagne entière, blocage, exception ou
    interruption repassent par le même chemin, et aucun état terminal ne
    garde l'autorisation active.

**Le round correctif.** Le contrôle qualité a nommé cinq défauts, tous
exacts. L'issue de la porte de retrait était calculée et publiée sans
qu'aucune trace n'atteigne le disque — le témoin n'était branché que si un
lecteur de solde était injecté, ce qui n'arrivait jamais ; il est désormais
dérivé du transport, et son absence vaut `NOT_RUN` **avant** l'ouverture.
L'état armé était affirmé en dur dans une branche et observé dans l'autre :
il est maintenant lu, et « non lu » vaut INCONNU, décision conservatrice
`BLOCK`. La couverture se comptait sur les lignes `plan`, écrites d'avance :
elle se compte sur la correspondance appel ↔ retour. Enfin la frontière
reduce-only du port est bornée par la position relue au moment de l'envoi —
un drapeau `reduce_only` avec une taille arbitraire ne suffit plus, et le
dimensionnement reste à L2, qui le tient depuis sa propre lecture fraîche.

**Ce que B2 a trouvé dans B1.** La mise à plat de L2 **minte** sa sortie :
son identité porte l'instant du blocage, donc aucun plan ne peut la
déclarer. La liste blanche du port la refusait — et « aucune position ne
survit à un arrêt », la garantie que B1 revendiquait, était donc **fausse
dès qu'une position existait**. Les tests de B1 ne l'avaient pas vu parce
que leur ordre n'avait jamais rempli. Le port laisse désormais passer une
sortie reduce-only qu'il n'a pas planifiée — §6.2 les laisse toutes passer —
et continue de refuser toute OUVERTURE hors plan, qui est un autre fait.

Vingt et une mutations nouvelles couvrent cette unité. Cinq ont survécu au
contrôle individuel, et c'est lui qui l'a dit : mes tests s'arrêtaient au
bon verdict pour la mauvaise raison, et l'un d'eux remplaçait la fonction
même que la mutation visait. Une sixième a révélé un défaut de la doublure —
C3 EMPRUNTE le `cloid` de C1d, et ma trace laissait C3 écraser celle de
C1d : l'accusé perdu n'était jamais joué, et la relecture d'index tournait
à vide en passant pour établie.

Le détail de l'autorisation et des commandes est dans
[`PROBE-AUTHORIZATION.md`](PROBE-AUTHORIZATION.md).

---

## 6 · La règle d'arrêt

Inchangée, et elle vient de la spec : **si C1, C2 ou C4 échoue → retour en
conception, nouvelle version hashée, pas de L4.** Si C3 rend le chemin
« accusé perdu » inopérable, c'est la conception qui change, pas la règle —
un `unknownOid` prolongé n'est jamais faux, mais il immobilise le coin.

Aucun contournement dans le code, jamais.

---

## 7 · Ce qui est soumis séparément, et n'est pas dans cette PR

Le **plan d'exécution externe** : commandes, fichiers touchés, clé
utilisée, compte, réseau, ordre des sondes, conditions d'arrêt et retour
arrière — pour le testnet **et** pour le déploiement VPS (clone propre,
dépendances SDK / `eth-account` absentes du VPS, Python 3.12.3 mesuré).

**Rien n'est installé, lancé, signé ni déposé sans l'autorisation explicite
de Vincent.** Le VPS n'est pas touché par ce mandat.
