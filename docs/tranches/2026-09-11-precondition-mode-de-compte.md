---
resultat_executable: La campagne refuse de s'ouvrir, nommément et fail-closed, tant que le mode du compte maître et le rattachement de l'agent ne sont pas LUS PAR LE TÉMOIN et relus du transcript ; et la porte de retrait ne conclut pas si le mode a bougé.
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 300
branches_non_nominales: 7
budget_semantique: 4
---

# Tranche — La précondition d'exécution du mode de compte

> **Budget de lignes — la trace, pas seulement le chiffre.** Estimation
> initiale **150** · mesure après implémentation **219** · **recalibrage
> owner avant le premier push**, borne ferme **≤ 300**. Ce n'est pas une
> exception : le périmètre fonctionnel est identique à celui qui a été
> arrêté, et **les douze fichiers restent la vraie limite** — `prelive.py`
> est sorti du diff au profit de `tests/test_probe_run.py`, sans en ajouter
> un treizième.

> **Troisième d'un découpage contractuel en trois.** Elle CONSOMME ce que
> les deux premières livrent : l'**addendum 1.6** au contrat de preuve L3,
> qui admet exactement deux verbes publics de plus, et leur **implémentation
> au témoin et au port**. Sans elles, cette tranche ne se construit pas —
> c'est voulu, et c'est ce qui la garde sous ses bornes.

> **L'observation qui sert de base, datée.** Le compte maître a été basculé
> manuellement de Unified vers Standard, avec zéro position et zéro ordre
> avant l'action. Lu le **2026-09-11T07:36:24Z** :
> `{"type":"userAbstraction","user":"0x2e50…6ba7"}` → **la chaîne
> `"disabled"`**. Aucune valeur n'avait été supposée d'avance. C'est celle
> que l'API rend, et c'est elle que la constante fermée retient.

## Incertitude décisionnelle réduite

**La campagne tourne-t-elle sur le compte qu'on croit, dans le mode qu'on
croit — et peut-on le RELIRE après coup ?** Aujourd'hui rien ne le
vérifie : le mot « unified » n'apparaît ni dans `src/`, ni dans `scripts/`,
ni dans aucun texte gelé. Le mode est une **hypothèse tacite**.

Elle a déjà coûté. Sur un compte Unified, `clearinghouseState` rend
`accountValue = 0` et `withdrawable = 0` alors que le collatéral vaut
999 USDC en spot. Le code ne bloque pas — `_positions([])` rend « plat »,
`_balance_of("0.0")` rend zéro, qui est un solde parfaitement lisible. Il
**publie une conclusion ambiguë** : le détecteur de `prelive._moved`, qui
conclut `ACCEPTED` sur un `withdrawable` diminué, ne peut jamais se
déclencher, et §7.4 — « un solde `withdrawable` supérieur au montant […]
est nécessaire pour retenir une observation » — devient **insatisfiable**.
La campagne aurait tourné jusqu'au bout sans rien pouvoir établir.

## Métrique primaire

Aucune métrique économique. Elle **protège** l'OPÉRABILITÉ de classe C
(`ROADMAP-V5.2` §1.0bis) : une campagne dont le mode rend la porte de
retrait insatisfiable ne mesure pas une opérabilité faible — elle consomme
du temps et du capital pour rien.

## Chemin nominal

**Trois lectures de mode, toutes par le témoin, toutes durables.**

*Avant l'ouverture de la tentative* — `userAbstraction(compte maître)` doit
rendre **exactement** `ACCOUNT_MODE`, la constante fermée `"disabled"`
établie par l'observation datée ci-dessus ; et `userRole(adresse dérivée de
la clé)` doit rendre `role == "agent"` et un `data.user` qui, **normalisé**
par la règle d'adresse du dépôt — minuscules, sans `0x` —, égale le compte
maître.

*À la porte de retrait* — `userAbstraction` est relu **immédiatement avant
la première lecture de solde**, puis **à la clôture de la porte**. Un mode
qui bouge entre les deux est un compte qui n'est plus celui qu'on mesure.

**Les cinq lectures passent par le crochet HTTP déjà en place**, donc
chacune produit un couple `call`/`answer` durable, capturé et chaîné comme
toute autre lecture du transcript. Ce n'est pas un détail de plomberie :
c'est la différence entre une preuve et une affirmation.

**Le rapport ne connaît pas ces valeurs.** Il ne les tient d'aucune
variable : il **relit les lignes du transcript**, en extrait le mode et le
rôle, et publie les `seq` des lignes dont il les tire. Une valeur d'exchange
qui deviendrait un fait local déclaré depuis la mémoire serait exactement
ce que le transcript existe pour empêcher — et un rapport qui l'affirmerait
serait invérifiable.

## Chemin d'erreur

**Avant l'ouverture → `NOT_RUN`. Après l'ouverture → `UNKNOWN`/`BLOCK`.
Jamais `PASS`, sur aucun chemin.**

1. **Mode différent de la constante** — `NOT_RUN` nommé, qui dit la valeur
   lue et celle attendue. Un compte Unified tombe ici, avant tout appel.
2. **Lecture de mode absente ou illisible** — `NOT_RUN`. Ne pas savoir dans
   quel mode on est n'est pas la même chose que savoir qu'on est dans le
   bon, et c'est une branche distincte parce que l'action diffère :
   recommencer la lecture, pas changer le compte.
3. **Agent non rattaché, ou rattaché à un autre compte** — `NOT_RUN` nommé,
   sur adresses **normalisées** : deux écritures de la même adresse sont la
   même adresse.
4. **Adresse d'agent indisponible** — le signataire ne l'expose pas :
   `NOT_RUN`, jamais un contrôle sauté en silence.
5. **Mode divergent avant la première lecture de solde** — la porte rend
   `UNKNOWN` sans tenter le retrait.
6. **Mode divergent à la clôture** — `UNKNOWN` : la porte a commencé, elle
   ne conclura pas sur un compte qui a changé sous elle.
7. **Ligne de mode absente du transcript à la relecture** — le rapport ne
   publie rien plutôt qu'une valeur de mémoire, et la campagne n'est pas
   verte.

## Interruption

Les lectures d'avant-ouverture ont lieu **avant** qu'un transcript existe :
une interruption n'y laisse rien. Les relectures de la porte sont des
lectures, que §6.2 laisse passer même sur témoin rompu — et si le témoin ne
peut plus écrire, le couple `call`/`answer` manque, donc la relecture ne
trouve rien, donc la porte ne conclut pas. La panne se voit ; elle ne se
comble pas.

## Reprise

Aucune reprise nouvelle. `recovery.py` et `replay.py` sont inchangés.
Aucune identité, aucun `cloid`, aucune ligne de plan ne bouge : **le
`plan_sha256` ne change pas**, et aucune campagne antérieure n'est
invalidée.

## Surfaces jumelles

- **La normalisation d'adresse** : la règle existe dans
  `identity_check._address`. On l'**importe** ; **une seule** normalisation,
  car deux divergeraient et la divergence se lirait comme un agent non
  rattaché.
- **Le mode admis** : une seule constante `ACCOUNT_MODE`, avec sa base
  d'observation, **dans la frontière qui la consomme**. La ranger dans la
  porte de retrait — qui ne l'emploie pas — ferait d'un module le
  propriétaire de ce dont il ne se sert pas.
- **L'adresse du compte et les lectures de mode** sont **deux clés
  distinctes** du rapport : `account` reste la chaîne d'adresse,
  `account_checks` porte les lectures. Une seconde clé `account` avait
  écrasé l'adresse — le rapport annonçait un dictionnaire là où un lecteur
  attend une adresse.
- **La valeur publiée et la valeur lue** : il n'y a **qu'une** source, la
  ligne du transcript. Le rapport n'en garde pas de copie en mémoire — la
  jumelle serait précisément le défaut que l'arbitrage a bloqué.
- **`withdrawable` et l'enveloppe restent DEUX seuils distincts.**
  L'enveloppe est opérationnelle — au moins **83,99 USDC** disponibles,
  **cible 100, qui n'est pas une condition**. `withdrawable` reste régi par
  **la règle existante** de §7.4 pour le retrait de 2 USDC et son frais, et
  sa définition ne bouge pas.

## Doubles nécessaires

`tests/exchange_double.py`, **strict par défaut**. `modes=None` et
`agent_role=None` font **ÉCHOUER** le double : un mode servi par défaut
serait un mode deviné, et fabriquer `data.user` depuis le compte qu'on
vient d'interroger ferait dire à la scène ce que le code voulait entendre —
la classe exacte de défaut que cette tranche existe pour fermer. **Toute
scène qui traverse `run` déclare donc explicitement mode et rôle**, y
compris celles du runner. Le double sait aussi **changer de mode entre deux
lectures**, sans quoi les deux relectures de la porte ne seraient pas
exerçables.

## Bloqueur MVP contre dette

**Bloqueur, maintenant :** les trois lectures de mode par le témoin, la
lecture de rôle, leurs sept refus nommés, et la dérivation du rapport
**depuis le disque** avec publication des `seq`.

**Ce qui ne bouge pas, et doit être vérifié à la revue** : aucun octet de
`MACHINE-V2.md` ni de R7 ; aucune révision R8 ; aucun support de Unified ;
la définition de `withdrawable` inchangée ; la §3.5 du plan externe
préservée — il n'est réaligné que comme **précondition d'exécution**.

**Dette nommée, checkpoint de fermeture :**
- *Le comportement de `withdrawable` sous une position ouverte en Standard*
  n'est pas vérifié — il exigerait d'ouvrir une position. Fermeture : à la
  première campagne réelle.
- *La fenêtre de 24 h* porte **exclusivement sur les fills** ; ni la
  bascule vers Standard ni un transfert ne la redémarrent. Sa vérification
  reste une lecture d'opérateur avant le run, pas une garde de cette
  tranche.

## Tests d'effet attendus

1. **Mauvais mode initial** — la scène rend `"unifiedAccount"` : `NOT_RUN`,
   le message porte la valeur lue et l'attendue, et **aucun appel
   d'ouverture n'est parti**. Tombe si la comparaison disparaît.
2. **Relation d'agent incorrecte** — `data.user` désigne un autre compte :
   `NOT_RUN`. Et la normalisation est exercée dans les deux sens — une
   casse différente reste reconnue, une autre adresse est refusée. Tombe si
   la normalisation est retirée.
3. **Changement de mode avant la porte** — le mode devient autre juste
   avant la première lecture de solde : `UNKNOWN`, aucun retrait tenté.
   Tombe si cette relecture-là est supprimée.
4. **Changement de mode à la clôture** — il change après l'appel :
   `UNKNOWN`, jamais `PASS`. Tombe si la seconde relecture est supprimée —
   et c'est une branche distincte de la précédente, donc un test distinct.
5. **Réponse absente** — la lecture ne rend rien : `NOT_RUN` avant
   ouverture, `UNKNOWN` après. Tombe si l'absence retombe sur la valeur
   admise.
6. **Le rapport est reconstruit depuis le disque** — on altère la valeur en
   mémoire après la lecture ; le rapport publie **celle du transcript**, et
   les `seq` qu'il cite désignent des lignes qui existent. Tombe si une
   valeur remonte de la mémoire.
7. **Une forme inattendue de `userRole` refuse sans être déréférencée** —
   une chaîne, une liste, un dictionnaire mal formé : `NOT_RUN` nommé,
   aucun fichier. Tombe si le message rappelle `.get()` sur une valeur qui
   n'est pas un dictionnaire — une `AttributeError` nue au moment précis
   où l'on explique un refus.
8. **Le schéma du rapport est exact après reconstruction** — `account` est
   la chaîne d'adresse de la sonde, `account_checks` porte exactement
   `{modes, roles}`. Tombe si une clé en écrase une autre.
9. **L'essai à blanc ne construit aucun transport** — propriété existante
   conservée : la précondition vit dans le verbe `run`. Tombe si une
   lecture de mode remonte dans le chemin sec.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- elle exige de toucher l'un des **quatre fichiers gelés**, un octet de
  `MACHINE-V2.md`/R7, ou d'élargir la table des verbes **au-delà des deux**
  que l'addendum 1.6 admet — le défaut remonte en adjudication ;
- elle exige un support de Unified, une révision R8, ou de redéfinir
  `withdrawable` — ce sont des décisions de Vincent ;
- rendre le mode lisible exigeait une clé, une signature ou un appel privé
  — la précondition n'existe que parce qu'elle est **publique** ;
- les bornes de l'en-tête ou les douze fichiers sont franchis — la tranche
  se découpe avant d'être écrite ;
- **second BLOCK de la même famille** en CI : arrêt et rapport.
