# Plan d'exécution externe L3 — soumis pour autorisation

**Rien de ce document n'a été exécuté.** Aucun appel Hyperliquid, aucune
signature, aucune utilisation de clé, aucune modification de serveur, aucun
réseau d'essai contacté, aucun capital engagé.

Ce fichier est un **document**, et l'autorisation qui l'a fait écrire ne
porte que sur lui et sur sa revue. **Le lancer exige une autorisation
explicite et séparée de Vincent.**

Prérequis satisfait : **L3-2 est mergée** (PR #430, SHA jugé `30244247`,
contrôle qualité PASS 17/17, merge `ea62d40`). Sans l'enregistreur, une
tentative ne produit aucune preuve, et une campagne sans preuve est une
dépense sans résultat.

---

## 1 · Ce que la campagne doit produire, et rien d'autre

Les scénarios de classe C de **§2ter.5, révision R7**, et rien d'autre.
**Chaque condition de PASS est atteignable par le seul fait de
l'exécuteur : aucune n'attend un mouvement du marché.** Deux primitives
les portent — **l'ordre qui repose** (`Alo` posté à l'écart du carnet, non
exécutable à l'envoi) et **l'ordre qui s'exécute** (limite IOC traversante,
dont le fill est causé).

| # | scénario | ce qu'il doit établir | identités |
|---|---|---|---|
| 1 | C1-repos | `Alo` à l'écart du carnet, **observé ouvert** (`orderStatus(cloid)` et `openOrders` rendent l'`oid` de l'accusé), puis **annulé et relu terminal** : même `oid`, classe Annulé, zéro fill | ouverture |
| 2 | C1-repos-sans-accusé | même posture, accusé **PERDU** côté client → `orderStatus(cloid)` finit par rendre un `oid` et un statut, jamais un `unknownOid` définitif | ouverture |
| 3 | C1-exécutable | ordre **distinct, volontairement exécutable** (limite IOC traversante) → `orderStatus(cloid)` rend l'`oid` de l'accusé et un statut terminal Exécuté | ouverture + clôture reduce-only |
| 4 | C2 | fills par `oid` de **C1-exécutable et de sa clôture reduce-only**, dans `userFills` ET `userFillsByTime` ; puis **position relue nulle** | aucune — lecture |
| 5 | C3 | latence d'indexation entre l'envoi dont l'accusé a été jeté et la première réponse non `unknownOid` | emprunte celle de C1-repos-sans-accusé |
| 6 | C4-repos | annulation après accusé perdu, ordre encore ouvert → `success`, relecture terminale Annulé, zéro fill | ouverture |
| 7 | C4-après-fill | **tentative d'annulation après le fill** de C1-exécutable → erreur documentée, puis relecture terminale Exécuté et fills par `oid` | aucune — sur C1-exécutable |
| 8 | C4-concurrence | concurrence provoquée : quelle que soit la réponse, `orderStatus` + fills + position concluent, et rien n'est conclu avant | ouverture |
| 9 | flat | mise à plat après accusé perdu (scénario `flat` de la campagne) ; **et** après un redémarrage du processus avec position ouverte — **provoqué**, dans un run dédié, par le verbe `restart` puis `recover` (addendum 1.8 §3) | ouverture ; pour le redémarrage, l'ordre traversant de `remplissage-clos` sous un candidat suffixé |

**Observations facultatives, jamais des conditions de PASS.** Un **fill
partiel naturel** et le passage **repos → exécuté** sont enregistrés et
publiés s'ils surviennent. Leur absence n'empêche aucun verdict terminal et
ne vaut jamais échec ; leur survenue ne remplace la mesure d'aucun
scénario. Si un ordre qui repose s'exécute avant son annulation,
l'annulation rend l'erreur documentée, la relecture terminale rend Exécuté,
et **la position ouverte est soldée comme celle de C1-exécutable** —
clôture reduce-only, fills par `oid`, position relue nulle.

**Les étiquettes `C1a`–`C1d` et `C4a`–`C4c` sont retirées** (§2ter.5, R7),
et la dette que R7 déclarait est **fermée le 2026-09-18** par trois
livraisons : les contrats de code réalignés (« Réaligner les contrats de
la sonde sur la révision R7 », #532 — addendum 1.7 du contrat de preuve,
qui transpose §2ter.5 fait par fait en lignes durables), le pilote qui
classe chaque fait dans une classe fermée (« Classer chaque fait de
§2ter.5 », #533), et le pilote qui fait les lectures que chaque fait exige
(« Les lectures que chaque fait exige », #534). Ce plan décrit donc le runner
qui existe : les neuf faits de la table ci-dessus, chacun classé
**établi**, **négatif** ou **non mesuré** (addendum 1.7 §6), publiés à
plat dans `report.json`. **Un fait non mesuré bloque la porte pré-live
sans ordonner de nouvelle version** ; un fait négatif ordonne le retour en
conception de §2ter.5. Le sous-cas « redémarrage avec position ouverte »
de la sonde de mise à plat (ligne 9) **se provoque** (addendum 1.8 §3,
après le verdict de revue du 2026-09-19) : un run dédié, le verbe
`restart` qui ouvre une position réelle, écrit la déclaration durable du
redémarrage et meurt sur un appel sans retour, puis la voie d'incident
`recover` et le lecteur de §6.4 — `FLAT_PROVEN` sur cette tentative est la
mesure « §2ter.2.6 exécuté après un redémarrage du processus avec position
ouverte ». Une rupture accidentelle future n'est pas une précondition
planifiée.

Plus la **porte de retrait** : un retrait tenté, cinq issues, une seule vaut
PASS. La politique de retrait est **qualifiée depuis le 2026-09-21** (#548,
base `documented`) pour la clé d'agent du compte d'essai, et la porte a rendu
`refused_permission` sur un appel réel ; une autre clé d'agent se requalifie
par le même chemin. Rapport : `docs/machine/PORTE-PRE-LIVE.md`.

---

## 2 · Les faits connus au 2026-09-07, et ce qu'ils ne disent pas

| fait | état | ce qu'il n'établit PAS |
|---|---|---|
| **999 USDC d'essai** disponibles sur le compte | rapporté par Vincent | rien sur l'identité de la clé ni sur ses droits |
| **une clé existe dans le `.env` local** | rapporté par Vincent | **son rôle n'est pas établi** |
| `.env` ignoré, non suivi, absent de toute l'histoire atteignable | **vérifié** (voir §3.1) | rien sur ce que la clé EST |

**LA CLÉ EST NON QUALIFIÉE, et le rester est le point de départ.** Une
variable nommée `HL_AGENT_KEY` ne contient pas une clé d'agent parce qu'elle
s'appelle ainsi : le nom est une intention d'auteur, pas une propriété
vérifiée. Tant que son adresse publique n'a pas été dérivée et confrontée
aux droits réellement accordés sur le réseau d'essai, elle peut être une
clé d'agent, une clé de wallet principal, ou une chaîne qui n'est ni l'une
ni l'autre. **Les trois se ressemblent dans un fichier ; les conséquences ne
se ressemblent pas.**

---

## 3 · Préconditions obligatoires, avant toute exécution

Chacune est un **refus** tant qu'elle n'est pas prouvée. Aucune ne
s'accorde par défaut, et « je n'ai pas pu regarder » n'est jamais « rien
n'a changé ».

### 3.1 Le secret n'est pas exposé — **PROUVÉ pour le dépôt**

| contrôle | résultat |
|---|---|
| `.env` est ignoré | **oui** — `.gitignore:34`, plus `.env.*` |
| `.env` est suivi par git | **non** |
| un commit le contient, sur une branche quelconque | **aucun** |
| un fichier `.env*` ajouté ailleurs dans l'histoire | **aucun** |
| un secret de 64 hex dans un fichier suivi | **aucun** |

**Limite déclarée** : ces contrôles portent sur l'**histoire atteignable du
clone local**. Un commit qui n'aurait existé que sur une branche distante
depuis supprimée n'y figurerait pas. Le dire est la seule façon de ne pas
faire passer une vérification bornée pour une garantie totale.

**Et la valeur n'est jamais lue.** Elle n'est ni affichée, ni journalisée,
ni copiée dans une PR, ni transmise — ce document compris. La tentative de
lire ne serait-ce que les NOMS de variables de `.env` a été refusée par la
barrière d'outillage, et elle n'a pas été contournée.

**Si `.env` avait été committé un jour, la clé serait COMPROMISE** et sa
rotation serait exigée avant tout autre pas. Ce n'est pas le cas ici.

### 3.2 L'identité de la clé — TROIS VERDICTS, ET AUCUN NE SE MÉLANGE

`identity_check` (livré) rend **trois** valeurs, et leur séparation est le
cœur de cette unité : additionner des preuves n'en fabrique pas une autre,
et deux ignorances différentes ne se lèvent pas par le même geste.

**`LOCAL_IDENTITY_PASS` — les cinq preuves locales tiennent :**

1. les variables obligatoires **existent** (`HL_AGENT_KEY`,
   `HL_ACCOUNT_ADDRESS`) ;
2. `HL_AGENT_KEY` est **syntaxiquement exploitable** : 64 caractères
   hexadécimaux, scalaire de `[1, n−1]` sur secp256k1 ;
3. `HL_ACCOUNT_ADDRESS` a une **forme exploitable** : 40 caractères
   hexadécimaux, non nulle — « la variable est remplie » n'est pas « la
   variable est exploitable » ;
4. l'**adresse publique** de la clé est dérivée localement, et elle
   **diffère** de celle du compte, comparaison faite sur la forme
   normalisée : deux écritures d'une adresse SONT une adresse, et déclarer
   une séparation sur une casse la déclarerait sur rien ;
5. **aucune valeur secrète n'est affichée** — ni rapport, ni sortie, ni
   message de refus, ni trace d'exception.

**`LOCAL_IDENTITY_NOT_RUN` — le contrôle n'a pas pu avoir lieu.** Tant que
les dépendances épinglées ne sont pas résolues, la vraie dérivation n'a pas
pu tourner : l'adresse vient d'une doublure, et conclure « identité locale
validée » dessus serait affirmer une mesure qu'on n'a pas faite. **C'est le
verdict du dépôt aujourd'hui**, et un test le constate — il tombera le jour
où les épingles seront posées, pour que « non fait » ne se fige pas en
vérité permanente.

**`TESTNET_AUTHORIZATION_NOT_RUN` — la question n'a pas été posée.** Que
l'adresse dérivée soit un agent **autorisé** sur Hyperliquid testnet est un
fait qui vit chez l'exchange. Aucune combinaison de preuves locales ne
l'établit, et il n'existe dans le module **aucune valeur** capable de dire
« autorisé » — un module qui ne PEUT pas l'écrire est plus sûr qu'un module
qui choisit de ne pas l'écrire.

**Les deux « non faits » ne se confondent pas** : résoudre les épingles ne
dit rien de l'autorisation, et l'autorisation ne dit rien des épingles. Les
fondre ferait croire qu'un seul geste suffit.

**BLOCK, et création d'un agent d'essai dédié**, dans deux cas :
- l'adresse dérivée est celle du wallet principal ;
- l'origine de la clé est incertaine.

La règle du projet est plus ancienne que ce lot : **la clé d'exécution
n'est jamais la clé maître.**

### 3.3 La séparation des identités — **NON PROUVÉE**

| variable | ce qu'elle doit porter |
|---|---|
| `HL_AGENT_KEY` | la clé privée de l'**agent** d'essai |
| `HL_ACCOUNT_ADDRESS` | l'adresse publique du **compte** d'essai portant les 999 USDC |

À vérifier : **l'adresse de l'agent et celle du compte sont distinctes**.
Si elles coïncident, la séparation n'existe pas, quel que soit le nom des
variables. Et **aucune clé principale ne se trouve dans l'environnement
d'exécution** — pas « n'est pas utilisée » : **n'y est pas**.

### 3.4 Le réseau — **imposé, jamais déduit**

- `--network testnet` est **explicite** ; le code refuse déjà tout défaut
  implicite, et le mainnet exige en plus `i_know_this_is_real=True` ;
- `testnet` → `https://api.hyperliquid-testnet.xyz` ;
- **toute URL ou configuration mainnet provoque un refus AVANT signature** ;
- une valeur absente ne bascule sur rien : elle refuse.

### 3.5 Le lieu d'exécution — **le VPS Scaleway d'exécution, dans un répertoire jetable**

*Décision Vincent du 2026-09-21, frontière opérationnelle seulement : aucune
garantie, aucun scénario, aucun verdict de ce plan ne change.*

Les appels Hyperliquid réels — testnet, puis mainnet — s'exécutent sur le
**VPS Scaleway d'exécution**, jamais sur la machine Scaleway de
développement : celle-ci reste réservée aux tests, aux suites lourdes et
aux campagnes de mutations, ne reçoit aucun secret de trading et ne peut
joindre aucun exchange (`docs/DEVBOX.md`). Sur le VPS :

- un **clone ou répertoire de travail isolé au SHA exact autorisé**, jetable ;
- **aucune modification des services existants, aucun cron, aucun
  démarrage automatique** : le runner est lancé à la main, une fois ;
- **le compte et la clé d'agent testnet sont dédiés** ;
- **les secrets sont temporaires, dans `/run`** (mémoire), jamais dans le
  dépôt, un `.env` persistant, une ligne de commande, un journal ni la
  conversation ; ils sont exportés depuis ce fichier, et le fichier est
  supprimé à la clôture ;
- **les artefacts sont copiés et vérifiés** (empreintes) avant tout
  nettoyage ; puis les secrets temporaires et le répertoire jetable sont
  supprimés.

Le mainnet utilisera plus tard le **même environnement d'exécution**, sous
une autorisation, un compte, une clé et un GO **distincts**. Rien de
mainnet n'est autorisé aujourd'hui.

### 3.6 Le mode du compte — **LU, jamais supposé**

*Ajouté le 2026-09-11. La §3.5 ci-dessus est inchangée : son numéro n'est
pas recyclé.*

Le mode d'un compte décide de ce que ses lectures de solde veulent dire.
Sur un compte **unifié**, `clearinghouseState` rend `accountValue = 0` et
`withdrawable = 0` alors que le collatéral existe en spot : la porte de
retrait tourne sans pouvoir rien retenir, parce que la condition
nécessaire de §7.4 — « un solde `withdrawable` supérieur au montant » —
devient insatisfiable.

**Précondition d'exécution, donc, et non une mesure.** Avant toute
campagne :

| ce qui est lu | corps `info` | valeur exigée |
|---|---|---|
| mode du compte maître | `userAbstraction` | la chaîne **`disabled`** |
| rattachement de l'agent | `userRole` de l'adresse dérivée | `role = agent` et `data.user` = compte maître **normalisé** |

**`disabled` est une observation datée**, pas une supposition : lue le
2026-09-11T07:36:24Z sur le compte d'essai, après sa bascule manuelle du
mode unifié vers le mode standard. Le même appel rendait `unifiedAccount`
la veille.

**Deux moments, deux issues.** Une prélecture publique a lieu **avant** la
ligne `genesis` : elle n'est pas témoignée, elle n'est **jamais publiée**
comme une mesure, et son seul effet admis est un refus — `NOT_RUN`, sans
répertoire de tentative ni fichier. Après `genesis`, les mêmes valeurs sont
**relues par le témoin** : c'est cette relecture, et elle seule, qui a
valeur de preuve. `userAbstraction` est relu deux fois de plus, juste avant
la première lecture de solde de la porte de retrait et juste après. Toute
divergence, toute réponse manquante, tout couple non écrit vaut **BLOCK**
— jamais `PASS`.

**Ce que `userRole` n'établit pas** : il établit un rattachement, jamais
les permissions effectives de retrait. Le `TESTNET_AUTHORIZATION_NOT_RUN`
du contrôle local reste exact.

Contrat applicable : **addendum 1.6** au contrat de preuve L3, qui porte la
table des onze verbes.

### 3.7 L'enveloppe et le solde de retrait — **DEUX seuils, jamais fondus**

*Ajouté le 2026-09-11.*

- **Enveloppe opérationnelle** : de quoi faire tourner la campagne. Le
  protocole mergé engage **80,99 $** de notionnel cumulé au prix observé,
  plus **3 USDC** de réserve pour le retrait d'essai — soit un plancher de
  **83,99 USDC** disponibles. **La cible est 100 USDC**, et c'est une
  **cible**, pas une condition.
- **Solde de retrait** : `withdrawable` doit être suffisant pour les
  **2 USDC** d'essai et leur frais documenté, **selon la règle existante**
  de §7.4. Sa définition ne change pas.

`withdrawable ≥ 100` n'est **pas** une condition normative et ne le devient
pas.

**La fenêtre de 24 heures** de §6.4 porte **exclusivement sur les fills**.
Ni un changement de mode, ni un transfert ne la redémarrent : avant de
désarmer, on vérifie simplement qu'aucun fill n'existe dans les vingt-quatre
heures précédentes ; les fills plus anciens sont historiques (révision R9).

### 3.8 Le répertoire de lancement — **neutre, et vérifié**

*Ajouté le 2026-09-11, après un incident réel.*

Un fichier local qui porte le nom d'un module de la bibliothèque standard
le **masque** : Python met le répertoire de lancement en tête de
`sys.path`. Un `queue.py` traînant dans le répertoire de travail a ainsi
fait échouer le runner sur `AttributeError: module 'queue' has no attribute
'LifoQueue'`, levée depuis `requests` — une erreur qui ne nomme ni le
fichier fautif, ni la cause.

**C'est une précondition d'environnement, pas un contrôle du code.** Le
runner n'est pas modifié : un détecteur général d'environnement y serait
une autre unité, et l'y placer l'élargirait sans le rendre plus sûr.

Avant de lancer le runner, depuis le répertoire d'où il sera lancé :

```
# 1. aucun fichier ne doit porter le nom d'un module standard
ls *.py

# 2. et l'origine du module est VÉRIFIÉE, pas supposée
python -c "import queue, pathlib; \
    print(queue.__file__); \
    assert 'lib/python' in queue.__file__, \
        'un module local masque la bibliotheque standard'"
```

La campagne tourne dans un **clone jetable** (§3.5) ; le répertoire de
lancement doit l'être aussi — il ne contient que ce que le run écrit.

---

## 4 · Le plan de sonde

### 4.1 Commandes exactes, dans l'ordre

**Quatre niveaux, et ils ne se confondent pas.** Une vérification locale
d'identité n'est pas une autorisation ; une autorisation conforme n'est pas
une répétition ; une répétition sans ordre n'est pas une campagne. Chacun
répond à une question différente, et aucun ne vaut pour le suivant.

| niveau | ce qu'il établit | ce qu'il n'établit pas |
|---|---|---|
| **identité locale** | la clé et le compte sont exploitables, les épingles résolues, l'installé conforme | rien de l'exchange — aucun appel n'est émis |
| **autorisation conforme** | le document nomme ce commit, ces modules, ce run, ce compte, ce réseau | que la campagne réussira |
| **répétition sans ordre** | tous les contrôles passent et **aucun transport n'est construit** | qu'un ordre partirait, ni ce que l'exchange répondrait |
| **campagne exécutée** | ce que l'exchange a répondu, ligne à ligne, dans le transcript | rien tant qu'elle n'a pas tourné |

**Correction du 2026-09-18 (autorisation Vincent, chemin d'exécution
seulement — aucun changement de protocole).** La séquence précédente ne
pouvait pas rendre `LOCAL_IDENTITY_PASS`, même avec des variables
valides : `uv run` **resynchronise** l'environnement depuis les
métadonnées du projet et défaisait les épingles qu'on venait de poser.
Mesuré sur un clone propre au commit `6345999` : sans `--no-sync`, le
contrôle refuse de conclure — *« dépendances non résolues : idna épinglé
3.19, installé 3.20 — le verrou et l'installation divergent »* ; avec
`--no-sync`, ce refus disparaît et seuls restent les refus portant sur
les variables. Le contrôle était donc bien fail-closed ; c'est la
commande qui était fausse. Deuxième moitié de la même correction : les
épingles ne couvrent **que les dépendances**, jamais le projet, que
`uv run` installait silencieusement — il s'installe désormais à part.

#### Chemin NOMINAL

```
# 0. SUR LE VPS D'EXÉCUTION (§3.5), et nulle part ailleurs. Les secrets
#    viennent d'un fichier temporaire en mémoire, jamais de la ligne de
#    commande : `set -a; . /run/<fichier>; set +a` — supprimé à la clôture.

# 1. clone propre, au commit exact autorisé, dans un répertoire jetable
git clone <dépôt> /tmp/l3-run && cd /tmp/l3-run && git checkout <sha40>

# 2. dépendances ÉPINGLÉES, environnement ISOLÉ. La fermeture transitive
#    est écrite EN ENTIER dans le fichier d'épingles ; `--no-deps` interdit
#    d'en résoudre une de plus. Python 3.12, la version pour laquelle la
#    fermeture a été compilée.
uv venv --python 3.12
uv pip install --no-deps -r deploy/probe-requirements.txt
#    LE PROJET LUI-MÊME N'EST PAS DANS LES ÉPINGLES — la fermeture ne
#    couvre que ses dépendances. Il s'installe donc à part, toujours
#    `--no-deps` : rien ne doit pouvoir en résoudre une de plus.
uv pip install --no-deps -e .
#    ÉDITABLE, et c'est une correction du 2026-09-21 : installé en copie,
#    le projet cherche ses épingles à côté de la copie (`parents[4]`) et
#    `identity` ne peut jamais rendre LOCAL_IDENTITY_PASS. Éditable, le code
#    exécuté est exactement le fichier du commit.

# 3. IDENTITÉ LOCALE — ne signe rien, n'appelle personne.
#    Sort 0 sur le seul LOCAL_IDENTITY_PASS ; 1 sur NOT_RUN, sur BLOCK et
#    sur toute exception. TESTNET_AUTHORIZATION_NOT_RUN est imprimé comme
#    information : le contrôle testnet n'a pas tourné, et cela ne
#    transforme pas un PASS local en échec.
uv run --no-sync python -m openinterests.research.machine.probe_run identity

# 4. RÉPÉTITION SANS ORDRE — épingles, identité et autorisation
#    confrontées. AUCUN transport n'est construit. Sort 0 si et seulement
#    si le verdict est NOT_RUN ET authorized=true ; une autorisation
#    divergente rend le même verdict avec authorized=false, donc 1.
uv run --no-sync python -m openinterests.research.machine.probe_run dry-run \
    --network <réseau> --candidate <candidat> --account <compte> \
    --run <run> --authorization <chemin> --journal <chemin> \
    --attempt-root <chemin>

# 5. DÉSARMEMENT — acte d'OPÉRATEUR, jamais du programme. Le coupe-circuit
#    est armé par défaut et aucun code ne se l'accorde.

# 6. CAMPAGNE. Réseau, run, compte, autorisation et MONTANT explicitement
#    fournis : aucun de ces arguments n'a de défaut. Sort 0 si et seulement
#    si le verdict est RUN.
uv run --no-sync python -m openinterests.research.machine.probe_run run \
    --network <réseau> --candidate <candidat> --account <compte> \
    --run <run> --authorization <chemin> --journal <chemin> \
    --attempt-root <chemin> --withdraw-amount <montant du GO>
```

#### Chemin de REDÉMARRAGE PROVOQUÉ — `restart`, puis `recover` (addendum 1.8 §3)

Un **run dédié** : son journal L1, son désarmement d'opérateur, son
autorisation (neuf noms, plan hashé sous le candidat suffixé), ses
identités distinctes de celles de la campagne — le candidat porte le
suffixe `@redemarrage`, que le verbe **exige** avant tout câblage. Séparé de
la campagne d'au moins `Δ = 24 h` (§5.6), ou sur un compte distinct, **ou sur
un journal qui prolonge celui de la campagne** : ses identités durables
attribuent alors ses fills (addendum 1.10 §1). Exécuté ainsi le 2026-09-21.

```
# 7. REDÉMARRAGE PROVOQUÉ. Même autorisation que `run` (fenêtre, commit,
#    plan sous le candidat suffixé), pas de montant : la porte de retrait
#    n'a pas lieu. Le processus MEURT avec le code 75 après avoir ouvert
#    l'ordre traversant de `remplissage-clos`, relu le statut Exécuté et la
#    position non nulle, écrit `restart.json`, et écrit la ligne `call` de
#    la lecture d'état suivante — sans mise à plat ni réarmement. Toute
#    autre sortie (1) est un redémarrage qui n'a PAS eu lieu, et son motif
#    est publié (rien n'est parti, ordre non exécuté, position relue nulle).
uv run --no-sync python -m openinterests.research.machine.probe_run restart \
    --network <réseau> --candidate <candidat>@redemarrage --account <compte> \
    --run <run de redémarrage> --authorization <chemin> --journal <journal dédié> \
    --attempt-root <chemin>

# 8. LA REPRISE, PAR LA VOIE D'INCIDENT — même candidat suffixé, même
#    journal dédié. Sort 0 sur la seule position nulle prouvée : c'est la
#    mesure. Elle est écrite dans `verdict.json` de la tentative, dont le
#    champ `restart` n'est vrai que si `restart.json` est relu et concorde
#    avec la genèse, la sonde, le répertoire et le transcript rompu
#    (addendum 1.8 §3, point 6) ; sinon `restart_why` nomme l'écart.
uv run --no-sync python -m openinterests.research.machine.probe_run recover \
    --network <réseau> --candidate <candidat>@redemarrage --account <compte> \
    --run <run de redémarrage> --directory <répertoire de la tentative> \
    --journal <journal dédié>
```

#### Chemin d'INCIDENT — `recover`, et seulement après une rupture

```
uv run --no-sync python -m openinterests.research.machine.probe_run recover \
    --network <réseau> --candidate <candidat> --account <compte> \
    --run <run> --directory <répertoire de la tentative rompue> \
    --journal <chemin>
```

Il n'est **jamais** une étape automatique du chemin nominal : une reprise
qui s'enchaînerait seule ferait d'une rupture un incident invisible.
L'ordre est fail-closed — le `genesis` rompu est confronté au plan, au run,
au compte, au réseau et au commit **avant tout appel** ; une queue de
journal tronquée est isolée et **ce qui a été isolé est publié** ; puis le
verdict, **relu des fichiers**, avec un budget de sondages épuisé. Sort 0
sur la seule position nulle prouvée ; un verdict non probant y vaut
`BLOCK_TERMINAL`, et Vincent décide.

**Le runner n'expose aucun verbe `replay`** : ouvrir une tentative
successeur (§6.5) reste une décision d'opérateur. `restart` n'en est pas
un : il ouvre une tentative de son propre run, jamais un successeur.

#### Codes de sortie, et il n'y en a pas de quatrième

`0` sur le seul succès du verbe ; `1` sinon ; **`75`** pour la seule mort
provoquée de `restart`, qui n'est ni un succès ni un refus. Tout refus sort
sur **stderr**, préfixé `REFUS:`. Aucun secret n'apparaît sur aucune voie — sortie, erreur,
ou texte d'exception.

#### Ce qu'une campagne terminée publie

Dans le répertoire de tentative : `transcript.jsonl`, `report.json`,
`verdict.json`, et une **copie du journal L1** tronquée au préfixe que le
transcript a ancré — sur `journal_len` octets, son empreinte est le dernier
`journal_sha` publié. Un rapport qui ne vivrait que dans un terminal
disparaîtrait avec lui.

#### Le montant de retrait

Il **n'est pas écrit ici**, et ce n'est pas un oubli : il sera fixé dans le
GO externe. L'inventer dans le dépôt en ferait un fait que personne n'a
décidé. La commande l'exige explicitement, sans défaut, et une valeur que
la règle gelée ne sait pas lire — zéro, négative, `nan`, `inf` — refuse
avant qu'aucun câblage ne soit construit.

#### Précondition — aucun fill dans la fenêtre du run

*Révision R9 de la spécification (« Un fill ancien ne bloque pas le coin »,
2026-09-21) et addendum 1.9 du contrat de preuve.*

Le compte d'acceptation doit être **vierge de toute exécution pendant les
`Δ` qui précèdent la première ligne du journal du run** — le désarmement
de l'opérateur —, `Δ = 24 h` tant qu'aucune borne de désynchronisation
n'est mesurée. Raison : la fenêtre `[T0 − Δ, T1 + Δ]` part de cette ligne,
pour le noyau comme pour le lecteur final ; un fill de cette plage n'est
attribuable à aucune intention du plan, il est **orphelin**, il rend le
coin indéterminé au noyau et **interdit PASS à la campagne entière**.

**Un fill plus ancien ne bloque plus** : il est historique, compté et
publié dans le rapport de campagne (`historical_fills`), jamais attribué.
La précondition du 2026-09-21 — « aucun fill pendant les vingt-quatre
heures précédentes » — était tenue, et la campagne s'est pourtant arrêtée :
le noyau n'avait pas de fenêtre. Il en a une depuis R9. C'est une condition
du plan externe, pas du code : aucun programme ne peut l'établir à la place
de l'opérateur, qui la vérifie par une lecture publique avant de désarmer.

### 4.2 Fichiers créés ou modifiés, et eux seuls

`data/probe/<réseau>/<run>/<tentative>/` — transcript, journal L1 copié à
côté, rapport ; pour une tentative reprise, le transcript de récupération
et `verdict.json` ; pour un redémarrage provoqué, `restart.json`. **Rien
d'autre.** La sonde refuse déjà de publier un commit
si l'arbre s'écarte de HEAD hors de ce chemin : un écart ailleurs est un
refus, pas un avertissement.

### 4.3 Ordre des contrôles

1. préconditions 3.1 à 3.4 — un seul refus arrête tout ;
2. lecture d'ouverture : `clearinghouseState`, position nulle attendue ;
3. les cinq scénarios de la campagne dans l'ordre de l'addendum 1.7 §3 —
   puis, dans le run de redémarrage, `restart` et `recover` ;
4. porte de retrait : lecture `withdrawable`, retrait tenté, relecture ;
5. lecture de clôture : position nulle, `openOrders` vides ;
6. copie des artefacts, publication du rapport.

### 4.4 La preuve qu'un retrait a été REFUSÉ

C'est l'objet de la porte, et elle ne se déclare pas :

- la ligne `call withdraw` est écrite **durablement AVANT** l'appel ;
- la réponse est écrite après, avec l'empreinte de son corps ;
- la classification suit §7 sur la politique **gelée et vide**, donc
  `TO_QUALIFY` — jamais `REFUSED_PERMISSION` tant qu'aucune signature
  déclarée n'existe ;
- les lectures de `withdrawable` **avant et après** encadrent l'appel et
  sont enregistrées ;
- un solde **diminué** vaut `ACCEPTED`, donc **FAIL** — c'est le seul
  chemin qui conclut sans avoir pu lire la réponse.

### 4.5 La preuve qu'il ne reste ni ordre ni position

- `openOrders` **vide** à la clôture, lu et enregistré ;
- position **nulle** relue par `clearinghouseState` ;
- toute position non nulle est soldée par une sortie **reduce-only
  enregistrée**, elle-même suivie d'une **relecture nulle** ;
- ces lectures sont **postérieures** aux scénarios : c'est ce qui les rend
  probantes, et c'est aussi pourquoi une tentative rompue ne sauve rien.

### 4.6 Conditions d'arrêt

Elles viennent de la spec gelée et ne se négocient pas.

- **Si C1, C2 ou C4 échoue → retour en conception**, nouvelle version
  hashée, pas de L4. Aucun contournement dans le code, jamais.
- **Une observation facultative absente n'est jamais un échec** — ni le
  fill partiel naturel, ni le passage repos → exécuté. Elle n'est pas non
  plus une tolérance : elle ne relâche aucune des règles ci-dessous.
- **Le réalignement sur §2ter.5 R7 est tenu** (#532, #533, #534) : le runner mesure l'ensemble exigé et
  rien d'autre. Toute campagne se lance sur un commit qui contient ces
  trois merges, et l'autorisation nomme ce commit (neuf noms).
- **Un ordre rejeté à l'entrée ne mesure rien** — notionnel minimal, marge
  insuffisante, refus du port : le scénario est **non mesuré**, publié comme
  tel ; il bloque la porte pré-live et n'ordonne **pas** de retour en
  conception, cette clause ne visant qu'une propriété mesurée et contredite.
- **Aucune conclusion tant qu'un ordre est potentiellement vivant**, et
  **aucun PASS sur une mise à plat non établie** : `openOrders` non lu
  vide ou position non relue nulle = arrêt, jamais un verdict favorable.
  L'épuisement d'un budget de sondages est un arrêt sur inconnu.
- **Toute rupture technique fait passer en `ARMED`** : échec d'écriture de
  l'enregistreur, ligne illisible, `prev_sha256` faux, `seq` incohérent,
  incarnation perdue, `no_answer` sur un verbe signé.
- **`ARMED` déclenche la mise à plat** de `safety.py`, gelé : coupe-circuit,
  ligne `block`, inventaire, neutralisation, réconciliation, sortie
  reduce-only, verdict.
- **Un `unknownOid` persistant immobilise le coin** et déclenche la mise à
  plat ; au terme du budget de sondages, `BLOCK_TERMINAL`, et Vincent
  décide.
- **La tentative rompue reste non probante**, y compris les scénarios
  antérieurs à la rupture.
- **Un retrait ne part jamais sans sa trace** : ligne `call` non écrite →
  `NOT_RUN`, jamais `UNKNOWN`, jamais PASS. Réponse non écrite → `UNKNOWN`,
  relecture obligatoire du solde, **aucun second retrait automatique**.

### 4.7 Retour arrière

- **aucune position ne survit à un arrêt** : la mise à plat L2 est le chemin
  de sortie, et elle n'a besoin d'aucune ligne de transcript pour
  s'exécuter ;
- **le clone est jetable** : `rm -rf /tmp/l3-run` après copie et
  vérification de `data/probe/` dans le dépôt ; rien n'est installé sur le
  système, et le fichier de secrets temporaire de `/run` est supprimé avec
  lui (§3.5) ;
- **la clé d'essai est révocable** par Vincent, indépendamment du compte —
  c'est la raison d'être de la séparation ;
- **aucun état persistant** hors `data/probe/`, committé comme l'archive de
  marché l'est déjà.

### 4.8 Artefacts publiés, sans secret

Le rapport porte les cinq champs de §2ter.5 — commit, run, réseau, **compte
public**, date — plus les mesures de §4.3 du contrat : empreinte terminale,
lignes lisibles et octets de chaque transcript, liste des incarnations,
empreinte de la copie committée.

**Aucune clé privée, aucune représentation du signataire, aucun secret**
n'apparaît dans le rapport, le journal ou les messages d'erreur. C'est déjà
tenu par des tests de L3-1, et ces tests restent verts.

---

## 5 · Ce que ce plan ne demande PAS

Le mainnet. Le capital réel. Une modification des services, des crons ou
du démarrage automatique du VPS d'exécution (§3.5 : il est le lieu
d'exécution, pas l'objet d'un déploiement). Une clé maître. Le lot L4.

**Et il ne se lance pas de lui-même.** Les préconditions §3.2 et §3.3 ne
sont pas prouvées ; tant qu'elles ne le sont pas, il n'y a rien à autoriser
d'autre que ce document.
