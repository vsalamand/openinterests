---
resultat_executable: Les trois lecteurs du canary — taux du stop, marque, fiche scellée — sont TOTAUX : sur toute réponse admissible ils rendent une valeur exploitable ou une cause nommée par eux-mêmes, jamais une exception technique, et le taux du stop n'a qu'une source, le plan.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 218
branches_non_nominales: 5
budget_semantique: 4
base_integree: 615b4bef2c53ab20e34fc0e016deaee7139d7958
fichiers_declares: 7
---

# Tranche — Lire le plan, la marque et la fiche du canary

*Première unité de la livraison 3b du lot « Runner canary » (L4b), après
« Préparer et ouvrir un run ». Hors ligne, fonctions pures : aucun
journal, aucun run, aucun envoi. Base réelle : `main` au 2026-09-17.*

**Remplacement, pas correctif.** La PR #512 est close sans fusion
(décision de Vincent, 2026-09-17) : une frontière centrale garantissait
l'ÉCRITURE d'une cause, pas sa VÉRITÉ ni sa PROPRIÉTÉ. Le remplacement
repart du `main` courant. Mesuré depuis cette base, il pesait 482 lignes
de production, au-dessus du refus dur de 450 : il se coupe donc en deux
unités, **sur une ligne qui ne sépare aucune cause de son écriture** —
ici les lecteurs, qui PRODUISENT les causes sans rien écrire ; ensuite
« Proposer l'entrée du canary et obtenir son accord », qui les transporte
au journal sans les recomposer.

## Incertitude décisionnelle réduite

**Une réponse d'exchange inattendue peut-elle sortir d'un lecteur sous
forme d'exception technique, obligeant l'appelant à inventer une cause
qu'il ne connaît pas ?** Et **le taux du stop peut-il diverger du plan
approuvé ?** §2quater.2.7 juge un run sur ses journaux : une cause
inventée au point d'écriture y devient un fait.

## Métrique primaire

Métrique 6 : le chemin vers le premier fill commence par une fiche du
plan, à son taux, dérivée d'une marque lue et datée. Métrique 7 protégée :
rien n'est envoyé ici.

## Chemin nominal

Un module neuf, `l4/canary_entry.py`, trois lecteurs qui rendent
`(valeur, cause)` :

1. `taux_stop(plan)` : `plan["stop"]["pct"]` en `Decimal`, dans `]0, 1[`.
   **Unique source** du taux : la fiche l'annonce et en estime le risque,
   et la protection le soumettra par cette même lecture.
2. `lire_marque(transport, coin)` : `markPx`, `szDecimals` et le `funding`
   de CET instrument, d'une seule réponse `metaAndAssetCtxs`, par
   `probe_port._read_mark` réutilisé. **Le funding se lit au rang que
   l'instrument occupe dans la réponse**, apparié à sa ligne d'univers —
   jamais par un rang calculé sur une liste filtrée puis appliqué à une
   liste qui ne l'est pas.
3. `fiche_du_canary(plan, lecture, …)` : la fiche scellée d'une ouverture
   — prix limite par l'arrondi unique de la couche, fenêtre de dix
   minutes, `cloid` de la séquence, estimations nommées comme telles.

`representable_price` reçoit désormais un écart (0,5 % par défaut,
inchangé) : la fiche estime son stop côté vente avec le taux du plan, et
il n'existe toujours qu'un seul arrondi de prix dans la couche.

## Chemin d'erreur

1. **Taux illisible** (champ absent, valeur non décimale) → cause nommée.
2. **Taux hors de ]0, 1[ ou non fini** → cause nommée.
3. **Panne de lecture** de la marque → cause nommée, portant le type.
4. **Marque absente de la réponse, ou réponse mal formée** → cause nommée
   ; aucune exception ne s'échappe, quelle que soit la structure reçue.
5. **Aucun prix représentable** → cause nommée ; la fiche transmet la
   cause du taux quand c'est lui qui manque, sans en fabriquer une autre.

## Interruption

Sans objet : ces lecteurs n'écrivent rien et ne conservent aucun état.

## Reprise

Sans objet pour la même raison ; la reprise des registres reste celle des
livraisons L4a.

## Surfaces jumelles

- **Fermée** : le taux du stop n'a qu'une source, `plan["stop"]["pct"]` —
  aucune constante indépendante n'existe dans la couche.
- **Fermée** : l'arrondi du prix est `representable_price`, pour la fiche
  et pour son estimation de stop ; l'écart est un paramètre, pas une
  seconde règle.
- **Fermée** : le lecteur de marque est `probe_port._read_mark`, enveloppé
  pour être total, jamais recopié.
- **Fermée** : « cet instrument » se retrouve par la POSITION dans la
  réponse, la même que celle sur laquelle `_read_mark` lit la marque —
  aucune seconde recherche désalignée.
- **Tenue deux fois, déclarée** : la cause d'un taux inutilisable est
  produite par `taux_stop` et **transmise telle quelle** par
  `fiche_du_canary` — une scène vérifie l'égalité des deux textes.

## Doubles nécessaires

Aucun double d'exchange : un transport de test minimal, qui rend la
réponse voulue ou lève, suffit à ces fonctions pures.

## Bloqueur MVP contre dette

**Bloqueur** : la totalité des trois lecteurs, et l'unicité du taux.

**Dette nommée** : les fins et leur journal, l'attente bornée et
l'orchestration — unité suivante, « Proposer l'entrée du canary et obtenir
son accord » ; puis l'envoi et la protection, ensemble ; puis sortie,
mise à plat, comptes et rapport.

## Justification de cohésion

Les trois lecteurs forment une seule chaîne — le taux entre dans la fiche,
la marque aussi — et la propriété prouvée ici, « une valeur ou une cause,
jamais une exception », n'a de sens que sur la chaîne entière : la couper
laisserait un maillon capable de faire inventer une cause au suivant.
Mesure : environ 125 lignes de module, 6 de l'arrondi partagé, 90 de
catalogue (22 mutations) : 218 lignes mesurées pour 209 au cadrage, l'écart
étant le correctif ci-dessous. Sous la cible de 300.

**Round correctif 1** (BLOCK du gate, run 35265389256, fondé) : le rang du
funding était cherché dans la liste d'univers FILTRÉE des entrées
non-dict, puis appliqué aux contextes non filtrés — une entrée parasite
avant l'instrument rendait le funding du voisin, sans cause et sans
exception. Reproduit, puis corrigé par appariement positionnel ; une scène
et une mutation de plus.

## Tests d'effet attendus

Le taux du plan, ses six formes inutilisables ; la marque de CET
instrument et son funding à son rang ; un transport coupé ; une réponse
mal formée ou piégée ; la fiche du plan et ses estimations ; la règle et
le risque annoncés au taux du plan ; un prix non représentable ; la cause
du taux transmise sans recomposition ; le funding au rang de son propre
instrument, entrée parasite comprise.

## Règle d'arrêt

Une mutation survivante, ou une exception technique échappée d'un lecteur
→ pas de merge.

## Garanties et preuves

### Le taux du stop vient du plan, et de nulle part ailleurs
- preuve: `tests/test_l4_canary_entry.py::test_the_fiche_announces_the_plan_rate`, `tests/test_l4_canary_entry.py::test_an_unusable_stop_rate_is_a_named_cause`, `tests/test_l4_canary_entry.py::test_an_unusable_rate_gives_the_fiche_the_rate_cause`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `src/openinterests/research/machine/l4/intention.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### Aucune exception technique ne s'échappe d'un lecteur
- preuve: `tests/test_l4_canary_entry.py::test_a_broken_transport_is_a_named_cause_not_an_exception`, `tests/test_l4_canary_entry.py::test_a_structural_surprise_never_escapes_the_mark_reader`, `tests/test_l4_canary_entry.py::test_the_mark_is_read_for_this_coin_only`, `tests/test_l4_canary_entry.py::test_the_funding_is_read_at_the_rank_of_its_own_instrument`, `tests/test_l4_canary_entry.py::test_an_unrepresentable_price_gives_a_named_cause`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### La fiche est celle du plan, datée de sa marque
- preuve: `tests/test_l4_canary_entry.py::test_the_fiche_is_the_plan_and_a_dated_mark`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée — valeur, cause, totalité
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 22 mutations des lecteurs comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
