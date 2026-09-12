---
resultat_executable: Toute opération signée du produit reçoit un `Cloid` du SDK là où le SDK en exige un, sans qu'un octet gelé bouge et sans que le domaine cesse de parler en chaîne hexadécimale.
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 224
branches_non_nominales: 3
budget_semantique: 3
---

# Tranche — Le `cloid` à la frontière signée

> **Écrite après une campagne réelle, et c'est elle qui la cadre.**
> `testnet-2026-09-11-02` a rendu `BLOCK` au premier scénario :
> `AttributeError: 'str' object has no attribute 'to_raw'`. L'ordre n'est
> jamais parti — `orderStatus` a rendu `unknownOid` deux fois — mais du
> point de vue du client, « exception avant réponse » ne se distingue pas
> de « envoyé et perdu ». La machine a donc classé INDÉTERMINÉ et armé le
> coupe-circuit. Elle a eu raison ; c'est l'appel qui était faux.

## Incertitude décisionnelle réduite

**Les objets que le produit passe au SDK ont-ils la forme que le SDK
exige ?** Non, pour le `cloid`. `hyperliquid-python-sdk 0.24.0` type ses
paramètres `cloid: Optional[Cloid]` et appelle `.to_raw()` pendant la
sérialisation ; le produit transmet la chaîne hexadécimale du domaine.
L'échec tombe **pendant `to_raw()`, avant signature et avant envoi**.

C'est la **deuxième fois** que cette classe coûte une campagne. La
première : `getattr(signataire, "address")` sur un objet qui n'a que
`wallet.address`. La cause est la même — **une doublure plus permissive
que l'objet réel** : nos doubles acceptent une chaîne, le SDK non.

## Estimation, mesure, et l'écart entre les deux

**Estimé 90. Mesuré 224.** Les deux chiffres restent écrits : celui qui a
cadré la tranche et celui qu'elle a coûté. Recalibrage autorisé par Vincent
le 2026-09-11 — résultat exécutable identique, aucun comportement ajouté,
mêmes fichiers, plafond absolu de 300 tenu.

L'écart ne vient pas de code supplémentaire :

| | ajoutées | ce que c'est |
|---|---|---|
| `wiring.py` | 120 | **28 lignes exécutables** ; 64 de docstring, 23 vides, 5 de commentaire |
| `scripts/mutate_execution.py` | 104 | une **table de 14 mutations** — de la donnée, pas de la logique |

Ce que l'estimation avait manqué : la table de mutations qu'exigent les
preuves par famille d'appel — conversion, `reduce_only`, sens, quantité,
`cloid`, `market_close` —, et la densité de documentation qu'impose une
frontière dont l'existence même est une décision de gel. Ni l'une ni
l'autre ne se réduit sans retirer une preuve ou une raison.

## Métrique primaire

Aucune métrique économique. Elle **protège** l'OPÉRABILITÉ de classe C
(`ROADMAP-V5.2` §1.0bis) : une machine dont les appels signés ne sont pas
conformes au contrat réel de sa bibliothèque ne peut établir aucune mesure,
et laisse derrière elle un coin bloqué en issue indéterminée.

## Chemin nominal

**Une conversion unique, à la dernière frontière signée, et hors du gel.**

`hl_transport.py` est gelé octet pour octet (table de gel, quatre
empreintes). Les trois appels `order`, `market_open` et `cancel_by_cloid` y
vivent, et le quatrième — l'ordre limite direct — vit dans `probe_port.py`.
Aucun des quatre ne construit son signataire : **tous les quatre appellent
`transport._signing()`**. C'est cette méthode, et elle seule, qui est le
point de passage.

`wiring.py` construit donc un **transport spécialisé** du transport gelé,
dont la seule responsabilité supplémentaire est de **surcharger
`_signing()`** :

1. il appelle `super()._signing()` — la méthode GELÉE lit la clé, importe
   le SDK tardivement et construit le vrai `Exchange` ;
2. il enveloppe le signataire brut avant de le rendre au premier
   consommateur ;
3. il range l'enveloppe dans le cache du transport ;
4. les appels suivants rendent la même enveloppe.

**Zéro octet gelé modifié**, et c'est très exactement la raison d'être de
`wiring.py`, écrite dans son en-tête : *« Ajouter ce verbe au transport
violerait le gel ; le réimplémenter ailleurs recréerait la surface jumelle
que ce projet paie en boucle. »*

**L'enveloppe convertit trois appels, et rien d'autre.** `order`,
`market_open`, `cancel_by_cloid` : la chaîne du domaine devient
`Cloid.from_str(...)`, par la classe officielle du SDK, **importée
tardivement**. Tout le reste — `wallet`, `account_address`,
`withdraw_from_bridge`, `info`, `post` — est délégué sans transformation.

**`orderStatus` n'est pas concerné, par construction.** Il part par
`_info()`, la voie HTTP publique, qui ne voit jamais le signataire : la
chaîne hexadécimale y reste la chaîne hexadécimale, et aucune ligne n'a
besoin de le garantir.

**`probe_port.py` n'a pas de conversion locale** : son signataire vient
déjà de cette frontière. Une conversion de plus y serait la surface jumelle
que la tranche existe pour éviter.

## Chemin d'erreur

1. **Le signataire ne peut pas être construit** — `TransportUnavailable`
   traverse, levée par la méthode GELÉE : le câblage ne lit jamais la clé,
   ne construit ni `Account` ni `Exchange`, et n'ajoute aucun refus à elle.
2. **Un signataire est injecté par un appelant** — cas des tests sans SDK.
   Il est rendu **tel quel** : aucune enveloppe, donc aucun import du SDK.
   Le chemin de production, lui, n'injecte rien et traverse donc
   obligatoirement l'adaptateur.
3. **La conversion échoue** — `Cloid` refuse ce qui n'est pas 16 octets
   hexadécimaux. L'exception part **dans** l'appel du transport, donc sous
   la doctrine existante : `UNKNOWN`. **Aucun tri de l'`AttributeError`,
   aucun tri d'aucun type** — après l'entrée dans le transport, une
   exception ne distingue plus « rien n'est parti » de « l'ordre est passé
   et la réponse s'est perdue ».

## Interruption

Aucune écriture durable nouvelle. L'enveloppe est un objet en mémoire posé
sur un objet en mémoire : une interruption la perd avec le processus, et le
processus suivant la reconstruit au premier `_signing()`. Le coupe-circuit,
le journal et les tentatives ne changent pas de protocole.

## Reprise

Aucune reprise nouvelle. `recovery.py` et `replay.py` sont inchangés.
`R7`, le plan des cinq scénarios, la politique de retrait et `orderStatus`
ne bougent pas : **le `plan_sha256` ne change pas**. L'empreinte de
`wiring.py` change — il est dans la table des modules — donc **toute
autorisation antérieure devient caduque**, et c'est voulu.

## Surfaces jumelles

- **La conversion n'existe qu'à un seul endroit**, l'enveloppe du
  câblage. Ni `probe_port.py`, ni le pilote, ni un appelant n'en portent
  une seconde.
- **La construction du transport gelé n'existe qu'à un seul endroit**, et
  un contrôle de topologie par AST le tient : aucun code de production hors
  `wiring.py` ne construit `HyperliquidTransport` directement. Sans ce
  contrôle, un futur consommateur contournerait la frontière sans que rien
  ne le dise — exactement la façon dont ce défaut est né.
- **La clé n'entre en mémoire qu'à un seul endroit**, la méthode gelée.
  Le câblage appelle `super()`, il ne recopie rien.

## Doubles nécessaires

Les doubles de test restent, mais **ils ne suffisent plus, et c'est le
point** : c'est une doublure permissive qui a masqué le défaut. La preuve
se fait donc sur **le vrai SDK épinglé**, hors réseau, avec une **clé
jetable** — et elle traverse la **sérialisation réelle**, pas une signature
Python inspectée de loin :

- `meta` et `spot_meta` sont fournis explicitement, ce qui supprime les
  lectures que `Info` ferait sinon à la construction ;
- `post` et `info.all_mids` sont **neutralisés et capturants** : rien ne
  part, et le message construit est lisible.

Ce harnais est la seule forme qui prouve quelque chose : le `to_raw()` qui
a cassé la campagne s'exécute dedans.

## Bloqueur MVP contre dette

**Bloqueur, maintenant :** la frontière de conversion dans le câblage ;
les quatre familles d'appel signées couvertes ; `orderStatus` intact ; la
doctrine `UNKNOWN` intacte ; les cinq tests sur le SDK réel dans l'étape CI
du contrat, par node IDs explicites et sans skip admis ; les mutations par
famille d'appel.

**Ce qui ne bouge pas, et doit être vérifié à la revue :** `hl_transport.py`
(octet pour octet), `R7`, le plan des cinq scénarios, la politique de
retrait, `orderStatus`.

**Dette nommée, checkpoint de fermeture :**
- *Le transport gelé, utilisé DIRECTEMENT, reste incompatible avec le SDK
  réel.* Sa correction demanderait d'ouvrir L2. Il est aujourd'hui hors du
  chemin du produit — tout passe par le câblage, et le contrôle de
  topologie le tient — donc la dette est bornée. Fermeture : à la première
  ouverture explicite de L2, jamais avant, jamais par effet de bord.
- *La campagne testnet n'a toujours rien établi.* La porte de retrait n'a
  jamais été atteinte. Fermeture : au premier run sous un nouveau GO.

## Tests d'effet attendus

1. **Ordre limite** — vrai `Exchange`, frontière réseau neutralisée : le
   message signé porte `"c" == "0x…"`, la chaîne INITIALE, après le
   round-trip `Cloid`. Tombe si la conversion est retirée (`to_raw` sur une
   chaîne).
2. **Ordre stop** — même preuve sur le chemin `trigger`/`sl`.
3. **`market_open`** — même preuve, `tif: "Ioc"`.
4. **`cancel_by_cloid`** — le message porte `{"asset": …, "cloid": "0x…"}`.
5. **`withdraw_from_bridge(amount, destination)`** — délégué sans
   transformation : `type: "withdraw3"`, `destination` et `amount` intacts.
   Tombe si l'enveloppe s'interpose.
6. **`orderStatus` reçoit la chaîne** — jamais un objet `Cloid`. Tombe si
   la conversion déborde sur la voie publique.
7. **L'enveloppe est idempotente** — deux `_signing()` rendent le MÊME
   objet, et `super()` n'a construit qu'une fois. Tombe si le cache est
   contourné ou si l'ordre des appels compte.
8. **Un signataire injecté n'est pas enveloppé** — et n'importe pas le
   SDK. Tombe si l'enveloppe devient inconditionnelle.
9. **Topologie par AST** — aucun code de production hors `wiring.py` ne
   construit `HyperliquidTransport`. Tombe si un consommateur nouveau
   court-circuite la frontière.
10. **Aucun test du contrat n'échappe à l'étape CI** — et la comparaison
    est une ÉGALITÉ de node id, pas une inclusion de sous-chaîne. Le garde
    écrit pour fermer le vert muet en rouvrait un : `test_x` oublié dans
    l'étape passait pour nommé dès que `test_x_twice` y figurait. Un test
    de régression exerce la MÊME comparaison — recopier la logique au lieu
    de l'appeler l'aurait rendu vacant — et tombe si l'inclusion revient.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- l'alignement exige de modifier un octet de l'un des **quatre fichiers
  gelés** — c'est la condition qui a produit cette conception ;
- il exige de modifier `R7`, le plan des cinq scénarios, la politique de
  retrait ou `orderStatus` ;
- il exige que le câblage lise la clé ou construise `Account`/`Exchange` ;
- il exige un appel Hyperliquid, une clé réelle ou un désarmement pour être
  vérifié — les tests sont hors réseau, ou ils ne sont pas ;
- les bornes de l'en-tête ou les douze fichiers sont franchis ;
- **deux cycles CI** sont consommés : arrêt et rapport.
