# L3 · sonde testnet et porte pré-live — le plan

> **Document de plan, non normatif.** Il ne modifie ni `ROADMAP-V5.2.md`, ni
> `MACHINE-V2.md`, ni aucun résultat. Les seules sources décisionnelles
> restent la spec gelée (`87fea039…bf550`, R5) et `PREREGISTRATIONS.jsonl`.

**2026-09-04.** Troisième lot du mandat de code MVP 0 (`MACHINE-V2.md`
§2quater.6). Base : `1cd4c7e` (`main`, L2 mergé).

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

**Et une condition qui vient de la revue, plus forte que le partage** :
partager le signataire ne prouve pas que le retrait a été TENTÉ. L'oracle
est donc posé **à la dernière frontière avant l'exchange** — sur
l'adaptateur de retrait lui-même, dont on compte les appels.

Les trois empreintes gelées par ce lot, contrôlées octet pour octet à
chaque exécution de la suite :

```
execution.py     15d8cd8c6d6698f8a363e7f6389928faf60740f57627822b0abdb3a09cdb5cd2
hl_transport.py  4b947ed173d6ba32e8b3c07e3d2baa479dde8be8f7ad23f5574431f5024d1b6e
safety.py        5cc5268f011aee59a00c3c3ca056984440d7ff8da3244d757d9e5ff0a4d60b73
```

---

## 3 · La porte pré-live — cinq issues, et une seule vaut PASS

La leçon de #404 §3.2 est le cœur du contrôle : *un contrôle qui n'a pas
appelé n'est pas un contrôle*. La livraison rejetée rapportait « retrait
refusé » sans avoir jamais atteint l'exchange — le contrôle le mieux noté
aurait été celui qui n'appelle rien.

| Issue | Quand | Verdict |
|---|---|---|
| `REFUSED_PERMISSION` | appelé **et** refus dont la signature est **déclarée** comme prouvant l'interdiction de la clé d'agent | **PASS** — et c'est le seul |
| `TO_QUALIFY` | appelé, refusé, mais pour une raison qui ne prouve rien sur la permission — montant, frais, solde, compte, message générique | jamais PASS |
| `ACCEPTED` | l'appel a eu lieu, l'exchange n'a pas refusé | **FAIL** — la clé d'agent peut retirer, la précondition est fausse |
| `UNKNOWN` | réponse vide, illisible, enveloppe inconnue, forme empruntée aux ordres, ou l'appel a levé | jamais PASS |
| `NOT_RUN` | clé absente, SDK absent, réseau non déclaré, compte absent — l'appel n'a **pas** eu lieu | jamais PASS |

**Et la table des signatures est VIDE.** Aucun code officiel n'établit que
la clé d'agent est interdite de retrait — la documentation dit seulement que
les API wallets « servent uniquement à signer ». La remplir au jugé ferait
passer la porte sur une chaîne que personne n'a documentée. Tant qu'elle est
vide, **aucun refus n'ouvre la porte** : le premier résultat testnet est une
**mesure à qualifier**, et la forme admise sera revue et gelée par une
révision hashée avant qu'un run puisse passer.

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

Il **planifie** et il **publie**. Il ne mesure pas hors ligne, et il ne
fabrique aucun résultat d'exchange.

- **Séquence** : C1a, C1b, C1c, C1d, C2, C3, C4a, C4b, C4c, puis la sonde
  de mise à plat. Ordre fixe, parce que C2 se lit sur les ordres de C1 et
  que C4 exige un accusé perdu comme C1d.
- **Identités** : chaque scénario est un **ordre distinct**, avec son
  propre `cloid` déterministe (§2ter.5). Deux scénarios ne partagent jamais
  une identité — ils seraient indiscernables dans les mesures.
- **Publication** : commit, run, réseau, compte public, date — les cinq
  champs exigés, sur chaque mesure.
- **Fail-closed** : un scénario sans réponse d'exchange exploitable vaut
  `non mesuré`, jamais `pass`. Hors ligne, tous valent `non mesuré`.

---

## 5 · Critères d'acceptation hors ligne

1. la porte appelle **exactement une fois** l'adaptateur de retrait injecté ;
2. seul un refus dont la signature est **déclarée**, produit **après cet
   appel**, vaut le contrôle — et la table est vide, donc rien ne passe
   aujourd'hui ;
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
8. les trois empreintes L1/L2 sont contrôlées **octet pour octet** ;
9. le runner publie les cinq champs et ne fabrique aucun résultat
   d'exchange hors ligne ;
10. P1–P8, L1 et L2 restent verts ; mutations régénérées, zéro survivante.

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
