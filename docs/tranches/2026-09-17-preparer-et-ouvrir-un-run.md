---
resultat_executable: Un run du canary se prépare armé en première ligne avec son plan publié, ne s'ouvre qu'après un désarmement d'opérateur constaté à son nom, et n'atteint le premier ordre qu'avec quatre preuves — GO conforme, refus de retrait qualifié, solde lu égal à l'attendu, déclaration datée — sinon il se réarme et s'arrête.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 330
branches_non_nominales: 5
budget_semantique: 4
base_integree: 0000000000000000000000000000000000000000
fichiers_declares: 7
---

# Tranche — Préparer et ouvrir un run du canary

*Troisième livraison du lot « Runner canary » (L4b), après « Geler le plan
du canary » (#508) et « Juger un run du canary ». Hors ligne : aucun
réseau, aucune clé, aucun ordre. Base réelle : `main` après la livraison 2.*

**Découpage mis à jour.** L'estimation initiale plaçait « ouvrir et
protéger » sous le refus dur ; au cadrage, la séquence complète le
dépassait. Elle est coupée avant d'être écrite : **3a** (celle-ci, ouvrir
un run) et **3b** (proposer, attendre la décision, envoyer, protéger). Le
chantier compte désormais six livraisons.

## Incertitude décisionnelle réduite

**Un run peut-il atteindre son premier ordre sans GO conforme, sans porte
verte, avec un solde inattendu, ou en levant lui-même son coupe-circuit ?**
§2quater.2.3 *(c)–(e)* et §2quater.2.4 en font des préalables ; C1, C2,
C3 et C11 les jugent.

## Métrique primaire

Métrique 7 : aucun capital engagé sans solde constaté égal à l'attendu.
Métrique 6 protégée : aucun premier fill sans les quatre preuves.

## Chemin nominal

Un module neuf, `l4/canary_run.py`, et un objet `CanaryRun` dont le
répertoire vit hors de l'arbre git :

1. `preparer()` : refuse un journal existant ; écrit l'armement en
   première ligne du journal d'exécution (C11) ; publie le plan et son
   empreinte dans le journal d'acceptation (registre chaîné, écrivain
   unique) ; rend le candidat et le run qu'un opérateur doit désarmer ;
2. l'opérateur écrit `unblock` par `scripts/machine/probe_unblock.py`,
   au nom de `canary-<run>` et du run — le runner n'a aucun verbe pour le
   faire ;
3. `ouvrir()` : constate l'armement en tête et le désarmement à son nom en
   dernière ligne ; lit le GO (C2) ; rejoue la porte de retrait (C1) ; lit
   `accountValue` et le compare au solde attendu à un cent près (C3) ;
   écrit la déclaration datée (§2quater.2.3 *(e)*).

Le seuil d'un cent est déclaré : `accountValue` est servi en chaîne
décimale, et un écart au-delà n'est plus expliqué par l'arrondi.

## Chemin d'erreur

1. **Répertoire sous git, ou journal déjà présent** → refus. Geste : un
   répertoire neuf hors de l'arbre.
2. **Run non préparé, ou désarmement absent, anonyme ou d'un autre run** →
   refus, rien n'est lu ni appelé. Geste : préparer, puis désarmer au nom
   de ce run.
3. **GO refusé** → réarmement, trace `go_refuse`, refus. Geste : un GO
   conforme.
4. **Porte non verte** → C1 non établi (refus non qualifié — c'est le cas
   de la politique gelée vide aujourd'hui), contredit (retrait accepté) ou
   inconnu (réponse illisible, exception) ; réarmement, arrêt avant tout
   ordre. Geste : qualifier la politique par une révision autorisée, ou
   escalader.
5. **Solde illisible ou divergent** → C3 inconnu ou contredit ; réarmement,
   arrêt. Geste : constater le solde, nouveau GO.

## Interruption

Chaque ligne passe par l'écriture durable. Arrêté entre deux étapes, le run
reste armé ou désarmé tel que le journal le dit ; aucun ordre n'existe à
ce stade.

## Reprise

Un run arrêté ne se rouvre pas : un nouveau plan ou un nouveau GO, un
nouveau répertoire.

## Surfaces jumelles

- **`docs/PILOTAGE.md`** : son bloc « Runner canary » annonce six
  livraisons et la politique de retrait vide — il doit dire la même chose
  que ce brief.
- **Fermée** : le désarmement reste la seule commande opérateur existante,
  réutilisée ; le runner ne l'importe pas.
- **Fermée** : la porte est `PreLiveGate`, gelée, appelée telle quelle ; le
  GO est `lire_go` de la livraison 1 ; les constats sont `constat` de la
  livraison 2.
- **Tenue deux fois, déclarée** : la lecture de `clearinghouseState` —
  ici `accountValue`, dans le transport gelé les positions. La seconde ne
  se modifie pas (gel L1–L3).

## Doubles nécessaires

Une lecture `http` stricte qui ne répond qu'au `clearinghouseState` du
compte ; un adaptateur de retrait qui rend la forme documentée ; un seam de
qualification posé sur `prelive.qualify`, parce que la politique gelée est
vide et qu'aucune révision n'est autorisée ici.

## Bloqueur MVP contre dette

**Bloqueur** : aucun premier ordre sans les quatre preuves ; aucun
désarmement par le runner.

**Dette nommée** : la politique de retrait reste vide ; la porte ne sera
verte sur un compte réel qu'après sa révision, sur mesures de classe C —
préalable déjà nommé par la spec.

## Justification de cohésion

Les quatre preuves se jugent ensemble : aucune n'autorise seule l'ouverture,
et chacune réarme par le même chemin. Mesure : environ 190 lignes de module
et 140 de catalogue (26 mutations).

## Tests d'effet attendus

Préparation armée en tête et plan publié ; répertoire sous git refusé ;
ouverture nominale et ses traces ; désarmement absent, d'un autre candidat
ou d'un autre run ; run non préparé ; GO divergent réarmé ; chaque issue de
porte non verte ; la politique gelée vide n'ouvre jamais ; chaque solde
illisible ou divergent ; l'arrondi d'un cent ; le run de suite.

## Règle d'arrêt

Une mutation survivante, ou un chemin qui atteint la déclaration sans les
trois preuves précédentes → pas de merge.

## Garanties et preuves

### Le run est armé en tête et seul un opérateur le désarme
- preuve: `tests/test_l4_canary_run.py::test_preparing_arms_first_and_publishes_the_plan`, `tests/test_l4_canary_run.py::test_without_the_operator_disarm_nothing_opens`, `tests/test_l4_canary_run.py::test_an_unprepared_run_does_not_open`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_run.py`, `tests/test_l4_canary_run.py`, `scripts/machine/probe_unblock.py`
- autorité: autonome

### Quatre preuves avant tout ordre, sinon réarmement et arrêt
- preuve: `tests/test_l4_canary_run.py::test_a_disarmed_run_with_its_four_proofs_opens`, `tests/test_l4_canary_run.py::test_a_divergent_go_rearms_and_refuses`, `tests/test_l4_canary_run.py::test_a_gate_that_is_not_a_qualified_refusal_stops_before_any_order`, `tests/test_l4_canary_run.py::test_the_empty_frozen_policy_never_opens_a_run`, `tests/test_l4_canary_run.py::test_a_deposit_that_is_not_the_expected_balance_stops`, `tests/test_l4_canary_run.py::test_a_rounding_cent_is_an_explained_gap`, `tests/test_l4_canary_run.py::test_a_follow_up_run_compares_to_its_declared_balance`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_run.py`, `tests/test_l4_canary_run.py`
- autorité: autonome

### Le journal d'acceptation vit hors de l'arbre git
- preuve: `tests/test_l4_canary_run.py::test_a_run_directory_inside_git_is_refused`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_run.py`, `tests/test_l4_canary_run.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 26 mutations de l'ouverture comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
