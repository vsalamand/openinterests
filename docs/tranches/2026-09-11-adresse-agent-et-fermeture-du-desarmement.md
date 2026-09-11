---
resultat_executable: L'adresse de l'agent se dérive de la forme RÉELLE du signataire du SDK, et toute sortie postérieure à un désarmement accepté réarme le coupe-circuit.
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 120
branches_non_nominales: 5
budget_semantique: 3
---

# Tranche — L'adresse de l'agent, et la fermeture du désarmement

> **Écrite après un échec réel, et c'est lui qui la cadre.** La campagne
> `testnet-2026-09-11-01` a rendu `NOT_RUN` avant toute ouverture :
> *« l'adresse de l'agent n'est pas exposée par le signataire »*. Rien n'a
> atteint l'exchange — aucun ordre, aucun fill, aucun répertoire — mais le
> journal est resté **désarmé**. Deux défauts, une tranche.

## Incertitude décisionnelle réduite

**La précondition de mode peut-elle lire ce dont elle dépend ?** Non. Elle
lit `getattr(signataire, "address", None)`, et le signataire réel est
`hyperliquid.exchange.Exchange`, **qui n'a pas d'attribut `address`**.
Établi hors ligne, sur l'objet réel construit avec une clé jetable, sans
aucun appel :

```
getattr(ex, "address")  →  None
ex.wallet.address       →  0x19E7…ff2A   (l'agent : dérivée de la clé)
ex.account_address      →  0xc2c2…c2c2   (le compte maître)
```

**La doublure masquait le défaut** : je lui avais donné un `address`
direct, donc les tests prouvaient la propriété sur une forme que l'objet
réel ne rend jamais. C'est la classe de défaut que ce dépôt paie en
boucle — la même qu'un `Ioc` qui reposerait.

**Et le désarmement est resté ouvert.** Le refus est tombé après
l'acceptation de l'autorisation et de son `unblock` : le pilote a rendu
`NOT_RUN` sans réarmer, laissant un journal dont le dernier événement
autorisait encore. Le coupe-circuit a dû être réarmé à la main par un
opérateur.

## Métrique primaire

Aucune métrique économique. Elle **protège** l'OPÉRABILITÉ de classe C
(`ROADMAP-V5.2` §1.0bis) : une précondition qui ne sait pas lire ce dont
elle dépend refuse toujours, et une campagne qui laisse le coupe-circuit
désarmé après un refus laisse une autorisation vivante derrière elle.

## Chemin nominal

**Une frontière explicite du câblage** rend l'adresse de l'agent. Elle la
dérive de la forme réellement fournie par le SDK — `wallet.address` — et
non d'un attribut que l'objet n'a pas. Le pilote la demande au câblage ;
il ne fouille plus le signataire lui-même.

`account_address` n'est **pas** l'adresse de l'agent : c'est le compte
maître pour lequel on signe. Les confondre ferait comparer le compte à
lui-même, et le rattachement passerait toujours.

**Le désarmement se referme — sur le CHEMIN RÉEL seulement.** Dès que
l'autorisation et son `unblock` ont été acceptés, toute sortie suivante de
`run` écrit un événement `block` par la primitive existante : y compris un
`NOT_RUN` de prélecture, avant même la création du répertoire, et y compris
une exception levée en dérivant le signataire. Une seconde invocation sans
nouveau désarmement est alors refusée d'elle-même.

**L'essai à blanc, lui, ne consomme rien** — et c'est son **retour
anticipé réel** qui le garantit, pas un garde ajouté dans `_rearm`. Une
campagne de mutations a montré qu'un tel garde survivait à son retrait :
le dry-run rend la main bien avant tout appel, donc la branche était morte,
et une branche que le produit n'exécute jamais ne protège rien. Ce qui la
tient est le test d'enchaînement **public** : si un refactor déplaçait ce
retour, il tomberait.

**Le répertoire de lancement est une PRÉCONDITION D'ENVIRONNEMENT**, pas
un détecteur dans le code. Un module local qui masque un module de la
bibliothèque standard fait échouer le runner au premier import d'une
dépendance tierce — c'est ce qui est arrivé avec un `queue.py` traînant
dans le répertoire de travail. Le protocole d'exécution exige donc un
**répertoire neutre** et la **vérification de l'origine du module
standard** avant de lancer le runner. Le code du runner n'est pas touché :
un contrôle général d'environnement y serait une autre unité, et la placer
ici l'élargirait sans la rendre plus sûre.

## Chemin d'erreur

0. **Le signataire ne peut pas être construit** — `TransportUnavailable`
   traverse : rien n'a été demandé à l'exchange. Sur le chemin réel, le
   coupe-circuit est **réarmé** avant que l'exception quitte la fonction.
1. **Le signataire n'expose pas de `wallet`** — la frontière rend `None`,
   le pilote refuse nommément. Un attribut absent ne se remplace pas par
   une valeur plausible.
2. **`wallet` sans `address`** — même refus, branche distincte : la forme
   est là, le fait n'y est pas.
3. **Refus après désarmement accepté, sur le chemin réel** — `NOT_RUN`,
   **et le coupe-circuit est réarmé** avant que la fonction rende la main.
4. **Essai à blanc** — il rend la main avant toute section qui réarme :
   il ne consomme pas le désarmement, et la campagne peut suivre.

## Interruption

La garantie, énoncée sans la surpromettre : **toute sortie Python
contrôlée du chemin réel réarme avant de rendre la main** — retour normal,
refus, ou exception qui traverse. Ce que cela ne couvre pas, et qu'il
serait malhonnête de déclarer impossible : une **interruption brutale**
entre deux écritures — coupure de courant, `SIGKILL` — peut laisser le
journal désarmé. C'est la même limite que toute écriture durable de ce
dépôt, et le chemin de reprise existe pour cela.

La frontière d'adresse ne touche rien : elle lit un objet déjà construit.

## Reprise

Aucune reprise nouvelle. `recovery.py` et `replay.py` sont inchangés. Ni
R7, ni le plan des cinq scénarios, ni la politique de retrait ne bougent :
**le `plan_sha256` ne change pas**. Les empreintes de modules, elles,
changent — `wiring.py` et `probe_pilot.py` sont dans la table — donc toute
autorisation antérieure devient caduque, et c'est voulu.

## Surfaces jumelles

- **L'adresse de l'agent** n'est dérivée qu'à **un seul endroit**, la
  frontière du câblage. Le pilote la demande ; il ne la recalcule pas.
- **La forme du signataire** est tenue par la doublure ET par un test sur
  l'objet réel du SDK. Deux formes divergentes sont précisément ce qui a
  produit ce défaut : la doublure seule ne suffit plus.
- **Le réarmement** passe par `Safety.arm`, la primitive existante — jamais
  par une écriture de journal à la main, qui serait un second protocole
  pour la seule garantie qui compte.

## Doubles nécessaires

`tests/exchange_double.py`, **strict**. Elle perd son attribut `address`
direct et expose un `wallet` porteur d'une `address`, **comme l'objet
réel** : aucun attribut artificiel ne doit permettre au test de passer là
où la production échouerait.

Et parce qu'une doublure ne prouve jamais la forme de l'objet qu'elle
double, **deux tests d'intégration hors réseau** construisent le vrai
`hyperliquid.exchange.Exchange` avec une **clé jetable** — aucun compte,
aucun appel, le constructeur ne parle à personne — et exigent que l'adresse
rendue par la frontière soit **celle de son wallet**.

**Leurs imports sont OBLIGATOIRES.** Un `importorskip` les rendrait
facultatifs : ils seraient sautés là où la dépendance manque et le job
resterait vert — exactement la forme de test vacant qui a laissé passer
l'incident. Une dépendance absente doit les faire **échouer**.

Ils portent le marqueur **`sdk_contract`**, qui les tient hors de la suite
normale et hors de l'arbre de mutation — celui-ci tourne délibérément sans
le SDK, parce qu'`identity_check` doit y rendre `LOCAL_IDENTITY_NOT_RUN`.

La CI, elle, les exécute dans une **étape dédiée** avec l'environnement
exact de `deploy/probe-requirements.txt` — **source unique des versions,
jamais recopiées dans le workflow** — et elle les **nomme par leurs deux
node IDs** au lieu de filtrer `tests` par le marqueur. La raison est un
échec mesuré (run `34602084278`) : `pytest tests -m sdk_contract` **collecte
tout l'arbre avant de désélectionner**, et dans un environnement qui ne
porte que le SDK, le premier module de test important une dépendance
absente interrompt la collecte — ici un `import yaml`. Le contrat n'était
alors pas vérifié du tout. Deux identités closes se citent ; elles ne se
découvrent pas.

Le job devient rouge si les deux ne sont pas **exécutés et passés**, et le
**code de sortie de pytest** le dit seul : `0` les deux passent, `4` un node
ID n'existe plus, `5` rien n'a été collecté. S'y ajoute le refus de toute
ligne `SKIPPED` — la forme qu'aurait prise le retour d'un `importorskip`.
Aucun compte de lignes désélectionnées ne sert d'oracle : avec deux node
IDs il n'y en a pas.

## Bloqueur MVP contre dette

**Bloqueur, maintenant :** la frontière d'adresse alignée sur la forme
réelle ; la doublure alignée sur cette même forme ; le test d'intégration
sur l'objet du SDK ; le réarmement de toute sortie contrôlée du **chemin
réel** postérieure à un désarmement accepté, l'essai à blanc restant non
consommant ; la précondition d'environnement sur le répertoire de
lancement, dans le protocole et non dans le runner.

**Ce qui ne bouge pas, et doit être vérifié à la revue** : R7, le plan des
cinq scénarios, la politique de retrait, `MACHINE-V2.md`, l'addendum 1.6,
`identity_check.py`. Aucun ordre, aucun retrait, aucun désarmement, aucun
appel Hyperliquid pendant cette tranche.

**Dette nommée, checkpoint de fermeture :**
- *La campagne testnet n'a toujours pas tourné.* Ce qu'elle établira reste
  entier. Fermeture : au premier run sous un nouveau GO explicite.

## Tests d'effet attendus

1. **L'adresse vient du wallet de l'objet RÉEL** — test d'intégration hors
   réseau sur `hyperliquid.exchange.Exchange` construit avec une clé
   jetable : la frontière rend `ex.wallet.address`. Tombe si l'on revient à
   `getattr(signer, "address")`, qui vaut `None` sur cet objet.
2. **`account_address` n'est pas l'adresse de l'agent** — sur un objet dont
   les deux diffèrent, la frontière rend celle du wallet. Tombe si elles
   sont confondues, ce qui ferait comparer le compte à lui-même.
3. **Un signataire sans `wallet` refuse nommément** — et un `wallet` sans
   `address` refuse aussi, par une branche distincte.
4. **La doublure n'a plus d'attribut `address` direct** — introspection :
   l'attribut n'existe pas, et le `wallet` porte l'adresse. Tombe si un
   raccourci artificiel réapparaît.
5. **Un refus de prélecture après désarmement réarme** — verdict
   `NOT_RUN`, **dernier événement `block`**, aucun répertoire, aucun appel
   réseau. Tombe si le réarmement est retiré de ce chemin.
6. **Une exception de dérivation du signataire réarme aussi** —
   `TransportUnavailable` levée après le désarmement : aucun appel réseau,
   aucun répertoire, **dernier événement `block`**, et la seconde
   invocation sans nouveau désarmement est refusée. C'est une branche
   distincte du refus de prélecture : l'une rend, l'autre lève.
7. **L'enchaînement documenté tient** — dry-run vert : le dernier événement
   reste **`unblock`** ; run réel, terminé ou refusé : il devient
   **`block`**. Tombe si le dry-run se met à consommer le désarmement, ce
   qui rendrait la campagne suivante impossible.
8. **Une seconde invocation sans nouveau désarmement est refusée** — elle
   rend `NOT_RUN` en nommant le coupe-circuit armé, pas la prélecture.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- l'alignement exige de toucher l'un des **quatre fichiers gelés** —
  `hl_transport.py` en fait partie, donc la frontière vit dans le câblage ;
- il exige de modifier R7, le plan des cinq scénarios, la politique de
  retrait ou l'addendum 1.6 ;
- il exige un appel Hyperliquid, une clé réelle ou un désarmement pour être
  vérifié — le test d'intégration est hors réseau, ou il n'est pas ;
- les bornes de l'en-tête ou les douze fichiers sont franchis ;
- **second BLOCK de la même famille** en CI : arrêt et rapport.
