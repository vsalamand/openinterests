---
resultat_executable: Un accord se juge consommable hors écriture — proposition intacte, décision approuvée, publication concordante, fenêtre ouverte, aucune fin terminale.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 225
branches_non_nominales: 6
budget_semantique: 4
---

# Tranche — Juger un accord consommable

*Unité **C1** du chantier « Utiliser un accord une seule fois »
(§2quinquies.4–5), depuis `ba51d47b`. L'unité **C2** — « Consommer une
fois, rattaché au journal d'exécution » — vient après, depuis le `main`
qui contiendra celle-ci, et **appelle ce jugement sous son verrou**.*

## Incertitude décisionnelle réduite

**Qu'est-ce qui rend une intention consommable, exactement ?**

§2quinquies.4 l'énumère : le runner relit la ligne `proposée`, recalcule
le hash, exige `approuvée` **et** `publiée` concordantes, vérifie
`not_before ≤ now ≤ not_after`. §2quinquies.1.3 ajoute que registre
absent, illisible, tronqué, hash divergent, fenêtre close ou publication
absente rendent chacun « aucun ordre ». §2quinquies.4 (table des fins
locales) : une intention `consommée`, `expirée` ou `invalidée` est
terminale.

Aucun code ne l'établit aujourd'hui : `intention.py` scelle une fiche,
`publication.py` publie une décision, et **rien ne relie les deux**.
Cette unité ferme la question par une **fonction de valeurs vers un
verdict** — sans fichier, sans verrou, sans horloge — comme
`l4/decision.py` l'a fait pour la décision seule.

**Pourquoi la séparer de la consommation.** Le jugement est la partie
dont les branches SONT l'objet ; l'écriture, le verrou et l'ancrage L1
sont une autre garantie. Les livrer ensemble dépasserait le plafond
(estimation du paquet complet ~435 lignes), et **C1 n'écrit aucune
ligne** : elle ne peut pas laisser au registre une `consommée` non
conforme en attendant C2.

## Métrique primaire

Métrique protégée 7 de §2quinquies (préambule) : aucune intention
augmentant le risque ne part sans fiche proposée, approuvée, publiée,
consommée. C1 en fournit le **préalable vérifiable**.

## Chemin nominal

    juger(intentions, decisions, intention_id, maintenant)

`intentions` et `decisions` sont des états **déjà lus** par
`registry.read` ; `maintenant` est FOURNI. Le verdict rend la proposition,
la décision et la publication retenues, prêtes à être consommées.

Ordre des contrôles, parce que chacun lit ce que le précédent a établi :

1. les deux registres sont **INTACTS** ;
2. **une et une seule** ligne `proposée` porte l'identifiant ; la fiche
   qu'elle porte passe la **liste blanche exacte** de `intention.py`, et
   son hash **recalculé** égale le hash porté ;
3. **aucune ligne terminale** — `consommée`, `expirée`, `invalidée` —
   ne porte l'identifiant ;
4. **une et une seule** décision porte l'identifiant, elle est
   `approuvée`, et elle satisfait le contrat de `decision.py` ;
5. une ligne `publiée` est **concordante** : même identifiant, même nonce,
   `decision_sha256` égal à l'empreinte de la ligne de décision ;
6. la fenêtre de la décision **est celle de la fiche** — §2quinquies.3 :
   l'approbation lie `not_before` et `not_after` — et elle est **ouverte**
   à l'instant fourni, bornes incluses.

## Chemin d'erreur

Six branches, six actions correctives distinctes pour qui reçoit le
refus :

1. **Registre non intact** — absent, tronqué, chaîne rompue → diagnostiquer
   le registre ; rien ne se consomme sur ce qu'on ne sait pas lire.
2. **Proposition absente, dupliquée ou altérée** — hash divergent, champ
   hors liste → incident de fichier ; proposer à nouveau sous un nouvel
   identifiant.
3. **Intention déjà terminale** → rien à faire : **une consommation par
   intention, jamais rejouée** (§2quinquies.1.4).
4. **Aucune décision approuvée** — absente, `refusée`, multiple,
   incomplète → attendre ou obtenir la décision ; un refus est définitif.
5. **Publication absente ou discordante** → attendre la publication du
   récepteur ; une `publiée` d'empreinte discordante n'autorise rien
   (§2quinquies.5.2).
6. **Fenêtre fermée, ou fenêtres de la fiche et de la décision
   différentes** → l'intention expire ; en proposer une nouvelle.

Le verdict nomme la **première** raison dans l'ordre ci-dessus : chaque
contrôle lit ce que le précédent a retenu, donc « toutes les raisons »
n'aurait pas de sens au-delà de la première.

## Interruption

Sans objet : C1 ne lit aucun fichier et n'écrit rien. Un arrêt ne laisse
aucune trace.

## Reprise

Sans objet pour la même raison. **La règle de reprise** — `approuvée` non
consommée → `expirée (restart)` — est l'écriture d'une ligne terminale,
exclue de ce mandat (aucune reprise automatique nouvelle) ; le jugement,
lui, **refuse déjà** toute intention portant une ligne `expirée`.

## Surfaces jumelles

**Celles qu'il ne faut pas créer** : la liste blanche et le hash viennent
de `intention.py`, le contrat et la fenêtre de `decision.py` — IMPORTÉS.
Un test compare les objets.

**Constat, non corrigé ici** : `decision.py` n'exige pas le **hash
d'intention** parmi les champs d'une décision, alors que §2quinquies.3
l'inclut dans ce que l'approbation lie. Le jugement lie donc la décision
à la fiche par l'identifiant, la chaîne intacte d'`intentions.jsonl` et
le refus d'une proposition dupliquée. Exiger ce champ changerait le
contrat de décision déjà livré : **ce n'est pas fait ici**, et c'est
rapporté à la clôture.

## Doubles nécessaires

**Aucun.** Les états sont écrits par les vrais écrivains — `registry.Writer`
pour les intentions, `Publisher` pour les décisions — puis relus par
`registry.read`. Le jugement ne voit que ce que la production écrira.

## Bloqueur MVP contre dette

**Bloqueur** : le jugement. C2 ne peut pas consommer sans lui.

**Dette nommée, hors de ce mandat** : l'écriture de `proposée`, avec
l'unicité par `(strategy_id, coin)` et `invalidée` ; les fins locales
`expirée` et `issue` ; la règle de reprise. **Checkpoint de fermeture** :
l'intégration du runner.

## Tests d'effet attendus

| garantie | test qui tombe si on la retire |
|---|---|
| un accord conforme est consommable | `test_a_conforming_agreement_is_consumable` |
| registre non intact → refus | `test_a_registry_that_is_not_intact_is_refused` |
| proposition absente → refus | `test_an_intention_never_proposed_is_refused` |
| proposition dupliquée → refus | `test_an_intention_proposed_twice_is_refused` |
| hash recalculé divergent → refus | `test_a_proposal_whose_hash_does_not_recompute_is_refused` |
| champ hors liste blanche → refus | `test_a_proposal_with_a_field_outside_the_whitelist_is_refused` |
| chaque fin terminale → refus | `test_every_terminal_end_is_refused` |
| aucune décision → refus | `test_an_intention_without_a_decision_is_refused` |
| décision `refusée` → refus | `test_a_refused_decision_authorises_nothing` |
| décisions multiples → refus | `test_two_decisions_for_one_intention_are_refused` |
| publication absente → refus | `test_an_approval_never_published_is_refused` |
| publication discordante → refus | `test_a_publication_of_another_decision_is_refused` |
| fenêtre fiche ≠ décision → refus | `test_a_decision_window_that_is_not_the_fiches_is_refused` |
| bornes incluses, dehors refusé | `test_the_window_holds_at_both_bounds` |
| le jugement n'écrit rien | `test_judging_writes_nothing` |
| importé, jamais recopié | `test_the_whitelist_the_hash_and_the_window_are_imported` |

**Le contrôle** : `test_a_conforming_agreement_is_consumable` — sans lui,
un juge qui refuserait tout passerait toutes les autres scènes.

## Règle d'arrêt

L'unité s'abandonne si elle exige : d'écrire une ligne, de modifier le
contrat de décision ou de fiche déjà livré, d'ajouter un champ de registre,
ou de toucher un octet de L1–L3.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge |
|---|---|---|---|
| `lignes_production_estimees` | 225 | **214** | 86 sur 300 |
| `branches_non_nominales` | 6 | 6 | 2 sur 8 |
| `budget_semantique` | 4 | à relever à la clôture | 2 sur 6 |

**D'où vient 225.** `l4/consumable.py` ≈ 165 — en-tête ~35, `juger` ~95
avec six familles de refus, extraction de la fiche ~15, constantes ~20.
Mutations ≈ 60 : une par contrôle, dix.

**Paquet complet du chantier** : C1 ~225 + C2 ~210 (écrivain, verrou,
lectures L1 locales, ancrage, écriture de `consommée`, refactor de la
discipline de rupture pour ne pas la recopier) ≈ **435**. D'où la coupe.

**Mesuré à 214 — sous l'estimation de 11 lignes**, pour la première fois
sur neuf estimations. `l4/consumable.py` fait 137 lignes (165 estimées) ;
les mutations 77 (60 estimées), parce qu'il y en a **quatorze** et non
dix : chaque contrôle en porte une, et quatre d'entre eux se sont révélés
distincts en écrivant — le nonce et l'empreinte de la publication, la
proposition absente et dupliquée. Deux chiffres conservés, comme l'exige
la règle, même quand l'écart est favorable.

## Ce que le contrôle ciblé a établi

**Quatorze mutations sur `consumable.py`, zéro survivante au premier
passage**, et chacune tuée par la scène qui lui est dédiée — pas par un
dégât collatéral. Artefact officiel intact à l'octet.

Une mutation aurait survécu sans une scène ajoutée avant le contrôle :
« une décision incomplète passe ». `Publisher.decide` n'écrit jamais une
décision incomplète, donc aucune scène n'en posait. La scène neuve l'écrit
par la voie normale de l'écrivain, chaînage intact, pour que ce soit **le
jugement** qui la refuse — pas l'écrivain en amont.

La constante `TERMINALES` est protégée par une liste écrite en toutes
lettres dans le test : la dériver de la constante ferait disparaître un
cas avec la mutation, le piège déjà rencontré deux fois dans ce chantier.

**`budget_semantique` réestimé sur le diff final** : 33 467 caractères,
aucun fichier ne dépasse seul la limite de découpage de 18 000, borne
haute 5 — sous le plafond. Déclaré 4.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
après le merge.
