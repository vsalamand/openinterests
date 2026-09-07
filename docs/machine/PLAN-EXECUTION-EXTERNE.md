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

Dix scénarios de classe C, dans l'ordre que `Probe.plan()` rend :

| # | scénario | ce qu'il doit établir | identités |
|---|---|---|---|
| 1 | C1a | accepté `resting`, laissé se remplir → `orderStatus(cloid)` rend l'`oid` de l'accusé et `filled` | ouverture + clôture reduce-only |
| 2 | C1b | accepté `resting`, annulé sans fill → même `oid`, classe Annulé | ouverture |
| 3 | C1c | accepté, partiellement rempli, puis annulé → même `oid`, partiels retrouvés en C2 | ouverture + clôture |
| 4 | C1d | accusé PERDU côté client → `orderStatus(cloid)` finit par rendre un `oid` | ouverture |
| 5 | C2 | fills par `oid` pour C1a et C1c, dans `userFills` ET `userFillsByTime` | aucune — lecture |
| 6 | C3 | latence d'indexation entre l'accusé et la première réponse non `unknownOid` | emprunte celle de C1d |
| 7 | C4a | annulation après accusé perdu, ordre encore `resting` | ouverture |
| 8 | C4b | annulation après accusé perdu, ordre déjà rempli | ouverture |
| 9 | C4c | concurrence provoquée | ouverture |
| 10 | flat | mise à plat après accusé perdu, puis après redémarrage avec position ouverte | ouverture |

Plus la **porte de retrait** : un retrait tenté, cinq issues, une seule vaut
PASS. La politique de retrait étant **vide et gelée**, aucune n'est
atteignable aujourd'hui — c'est voulu. Le premier résultat d'essai fournira
la chaîne à qualifier, gelée ensuite par une révision relue.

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

### 3.2 L'identité de la clé — DEUX VERDICTS, ET ILS NE SE MÉLANGENT PAS

**Une preuve locale et une preuve externe ne sont pas la même preuve**, et
les additionner ne les transforme pas l'une en l'autre. `identity_check`
rend donc deux verdicts séparés, et il n'existe dans ce module **aucune
valeur** capable de dire « agent autorisé » — un module qui ne PEUT pas
l'écrire est plus sûr qu'un module qui choisit de ne pas l'écrire.

**`LOCAL_IDENTITY_PASS` — ce qui se prouve hors ligne, et se prouve
vraiment :**

1. les variables obligatoires **existent** (`HL_AGENT_KEY`,
   `HL_ACCOUNT_ADDRESS`) ;
2. `HL_AGENT_KEY` est **syntaxiquement exploitable** : 64 caractères
   hexadécimaux, scalaire de `[1, n−1]` sur secp256k1 ;
3. l'**adresse publique** est dérivée localement — un calcul, aucun réseau,
   aucune signature ;
4. cette adresse **diffère** de `HL_ACCOUNT_ADDRESS`, comparaison faite sur
   la forme normalisée : deux écritures de la même adresse SONT la même
   adresse, et déclarer une séparation sur une différence de casse serait
   la déclarer sur rien ;
5. **aucune valeur secrète n'est affichée** — ni rapport, ni sortie, ni
   message de refus, ni trace d'exception. La dernière est celle qu'on
   oublie : une trace voyage dans les journaux et les tickets.

**`TESTNET_AUTHORIZATION_NOT_RUN` — ce qui NE se prouve pas ici.** Que
l'adresse dérivée soit **un agent autorisé sur Hyperliquid testnet** est un
fait qui vit chez l'exchange. Aucune combinaison des cinq preuves
ci-dessus ne l'établit, et le rapport le dit en toutes lettres plutôt que
de laisser un lecteur pressé conclure.

**La preuve d'autorisation d'essai est une ACTION EXTERNE distincte**,
après le merge de ce lot et sous une autorisation explicite de Vincent.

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

### 3.5 Aucun serveur — **hors de cette étape**

Le serveur n'est pas touché : ni installation, ni cron, ni fichier. La
campagne tourne dans un clone jetable, sur une machine de développement.
Le déploiement serveur est un plan distinct, soumis séparément le jour où
il aura un objet.

---

## 4 · Le plan de sonde

### 4.0 LE COMMIT ÉPINGLÉ — `<SHA-OUTILS>`, et pas un autre

Le plan citait `ea62d40`, le merge de L3-2. **Ce commit ne contient ni
`identity_check` ni `probe_run`** : l'exécution s'y serait cassée sur un
module absent, après avoir cloné et installé. Un plan qui épingle un commit
où ses propres commandes n'existent pas n'est pas un plan.

`<SHA-OUTILS>` est un **marqueur autoritaire tant que ce lot n'est pas
mergé**. Il est remplacé, dans la PR qui suit ce merge, par le SHA exact du
commit mergé portant **les quatre** : les deux commandes, leurs tests, ce
plan corrigé, et les dépendances épinglées. Tant qu'il reste un marqueur,
il n'y a rien à exécuter.

**Et l'exécution vérifie HEAD avant de lire le moindre secret.** L'ordre
compte : constater après coup qu'on a tourné sur le mauvais code, c'est
l'avoir déjà lu.

```
git rev-parse HEAD    # doit valoir <SHA-OUTILS>, sinon on s'arrête ici
```

### 4.1 Commandes exactes, dans l'ordre

```
# 1. clone propre, au commit exact du lot OUTILS — voir §4.0
git clone <dépôt> /tmp/l3-run && cd /tmp/l3-run && git checkout <SHA-OUTILS>

# 2. dépendances ÉPINGLÉES, dans un environnement ISOLÉ, jamais globalement
#    Aucune version « latest » : la seule source autorisée est le fichier
#    d'épingles du dépôt, et le contrôle préalable REFUSE si ce qui est
#    installé diverge de ce qui y est écrit.
uv venv && uv pip install --no-deps -r deploy/probe-requirements.txt

# 3. préconditions 3.2 et 3.3, qui ne signent rien et n'appellent personne
uv run python -m openinterests.research.machine.identity_check

# 4. la campagne, réseau DÉCLARÉ, secrets lus de l'environnement
uv run python -m openinterests.research.machine.probe_run \
    --network testnet --candidate M1-C1-V2
```

**Les étapes 3 et 4 existent désormais** — `identity_check` et
`probe_run`, livrés par ce lot, prouvés hors ligne sur doublures. Les
nommer ne les autorise pas : **rien ne se lance sans une autorisation
explicite et séparée de Vincent.**

`identity_check` rend `LOCAL_IDENTITY_PASS` ou `LOCAL_IDENTITY_BLOCK`, et
`TESTNET_AUTHORIZATION_NOT_RUN` dans tous les cas. `probe_run --dry-run`
n'appelle **aucun** transport : ce n'est pas une intention affichée, c'est
une propriété qu'une doublure qui compte ses appels vérifie.

### 4.2 Fichiers créés ou modifiés, et eux seuls

`data/probe/<réseau>/<run>/<tentative>/` — transcript, journal L1 copié à
côté, rapport. **Rien d'autre.** La sonde refuse déjà de publier un commit
si l'arbre s'écarte de HEAD hors de ce chemin : un écart ailleurs est un
refus, pas un avertissement.

### 4.3 Ordre des contrôles

1. préconditions 3.1 à 3.4 — un seul refus arrête tout ;
2. lecture d'ouverture : `clearinghouseState`, position nulle attendue ;
3. les dix scénarios dans l'ordre du tableau §1 ;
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
- **le clone est jetable** : `rm -rf /tmp/l3-run` après copie de
  `data/probe/` dans le dépôt ; rien n'est installé sur le système ;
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

Le mainnet. Le capital réel. Le serveur de production. Une modification des
crons. Une clé maître. Le lot L4.

**Et il ne se lance pas de lui-même.** Les préconditions §3.2 et §3.3 ne
sont pas prouvées ; tant qu'elles ne le sont pas, il n'y a rien à autoriser
d'autre que ce document.
