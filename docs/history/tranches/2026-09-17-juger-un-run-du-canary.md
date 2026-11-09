---
resultat_executable: Un run du canary se juge sur quatorze constats — chacun en exactement une classe, C13 dérivé —, rend l'un des quatre verdicts par priorité avec la liste de ses constats, prouve l'absence d'exécution sans vacuité, et se publie en CANARY-REPORT.json hashé portant les métriques 6 et 7.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 412
branches_non_nominales: 3
budget_semantique: 4
base_integree: d96b44f4c54618ec2677fca184799c89c5715372
fichiers_declares: 6
---

# Tranche — Juger un run du canary

*Deuxième livraison du lot « Runner canary » (L4b), après « Geler le plan
du canary et lier le feu vert à son empreinte ». Hors ligne : des valeurs
et un fichier temporaire. Base réelle : `main` après la livraison 1.*

## Incertitude décisionnelle réduite

**Un run peut-il être déclaré PASS alors qu'un fait le contredit, qu'un
état reste inconnu ou qu'une preuve manque ?** §2quater.2.7 fixe quatre
classes, quatre verdicts et leur priorité (N1, N7–N9) ; rien ne les
applique aujourd'hui.

## Métrique primaire

Métriques 6 et 7 : le rapport porte le premier fill (ou son absence) et
chaque coût constaté, un coût non constaté valant `null`, jamais zéro.

## Chemin nominal

Un module neuf, `l4/canary_report.py`, pur sauf la publication :

- `constat(classe, preuve, exerce)` : une classe parmi établi, contredit,
  inconnu, non établi ; « non exercé » seulement comme sous-classe de non
  établi ;
- `juger(constats, execution)` : les quatorze classes (un critère absent
  est non établi et compté exercé — le runner doit dire « non exercé »),
  C13 dérivé de l'absence d'inconnu, les requis (tous avec exécution ;
  sinon C1, C2, C3, C9, C11–C14, plus C4, C5, C10 s'ils sont exercés), le
  verdict par priorité — inconnu → NON TERMINÉ, contredit → FAIL, requis
  non établi → NON TERMINÉ, exécution → PASS, sinon NON OUVERT — et la
  liste des constats qui ne sont pas établis ;
- `execution_etablie(issues, lectures)` : vrai sur un fill réconcilié ;
  faux seulement si chaque intention consommée est non envoyée, rejetée
  sans `oid`, ou accusée avec `oid` et réconciliée à zéro fill, et si les
  deux lectures finales sont exploitables, plates, sans fill d'`oid`
  inconnu ; sinon `None` ;
- `rapport(...)` et `publier(chemin, rapport)` : champs fermés,
  `exploratory: true`, empreinte canonique vérifiée avant l'écriture
  durable.

## Chemin d'erreur

1. **Constat ou jugement mal formé** (classe inconnue, preuve vide,
   « non exercé » hors non établi, critère hors liste, C13 fourni,
   exécution non booléenne) → refus. Geste : corriger le rassemblement.
2. **Rapport mal formé** (compteur non entier, coût textuel, champ de
   trop, premier fill contraire à l'exécution) → refus. Geste : idem.
3. **Rapport altéré** → rien n'est écrit. Geste : le reconstruire.

## Interruption

`publier` passe par `write_durably` : le fichier est complet ou absent.

## Reprise

Un rapport se relit et son empreinte se recalcule.

## Surfaces jumelles

- **Fermée** : C13 n'est jamais fourni, seul le juge le dérive.
- **Tenue deux fois, déclarée** : le tableau des critères et de leurs
  niveaux recopie §2quater.2.7 ; il change seulement par révision hashée.
- **Tenue deux fois, déclarée** : le champ `exploratory` du plan et du
  rapport ; les deux se lisent dans le rapport final.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : aucun PASS en présence d'un inconnu, d'une contradiction ou
d'un requis manquant ; aucune absence d'exécution par vacuité.

**Dette nommée** : rassembler les constats depuis le journal et les
lectures — livraisons 3 et 4.

## Justification de cohésion

Le verdict sans les classes n'a rien à juger ; les classes sans le
rapport ne se publient pas ; « aucune exécution » conditionne le choix
entre PASS et NON OUVERT. Un seul contrat, inséparable. Mesure : environ
235 lignes de module et 165 de catalogue (39 mutations).

## Tests d'effet attendus

PASS, NON OUVERT, chaque priorité et ses croisements ; facultatifs exercés
devenus requis ; absence comptée exercée ; chaque refus de forme ; les
trois fins d'une consommation sans exécution et chaque fin non prouvée ;
les lectures finales insuffisantes ; rapport publié relu, altéré refusé.

## Règle d'arrêt

Une mutation survivante, ou un PASS possible avec un constat non établi →
pas de merge.

## Garanties et preuves

### Le verdict suit la priorité gelée, constats à côté
- preuve: `tests/test_l4_canary_report.py::test_an_unknown_wins_over_a_contradiction`, `tests/test_l4_canary_report.py::test_a_contradiction_fails_even_without_execution`, `tests/test_l4_canary_report.py::test_a_missing_required_proof_is_not_finished_never_a_failure`, `tests/test_l4_canary_report.py::test_an_executed_run_with_every_criterion_established_passes`, `tests/test_l4_canary_report.py::test_a_run_without_execution_and_its_requirements_is_not_opened`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_report.py`, `tests/test_l4_canary_report.py`
- autorité: autonome

### C13 se dérive et un facultatif exercé devient requis
- preuve: `tests/test_l4_canary_report.py::test_a_malformed_judgment_is_refused`, `tests/test_l4_canary_report.py::test_an_exercised_optional_criterion_becomes_required`, `tests/test_l4_canary_report.py::test_an_absent_optional_fact_counts_as_exercised_and_missing`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_report.py`, `tests/test_l4_canary_report.py`
- autorité: autonome

### Aucune exécution ne se prouve par vacuité
- preuve: `tests/test_l4_canary_report.py::test_no_execution_is_proven_only_by_the_three_endings`, `tests/test_l4_canary_report.py::test_an_unproven_ending_is_unknown`, `tests/test_l4_canary_report.py::test_final_readings_that_do_not_prove_flat_are_unknown`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_report.py`, `tests/test_l4_canary_report.py`
- autorité: autonome

### Un booléen n'est jamais un zéro, un vrai zéro reste valide
- preuve: `tests/test_l4_canary_report.py::test_only_a_numeric_zero_is_a_zero`, `tests/test_l4_canary_report.py::test_a_final_reading_counts_only_numeric_zeros`, `tests/test_l4_canary_report.py::test_a_reconciled_fill_counts_only_numeric_zeros`, `tests/test_l4_canary_report.py::test_a_malformed_judgment_is_refused`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_report.py`, `tests/test_l4_canary_report.py`
- autorité: autonome

### Le rapport publié est celui qui a été jugé
- preuve: `tests/test_l4_canary_report.py::test_the_report_carries_everything_and_its_hash`, `tests/test_l4_canary_report.py::test_a_tampered_report_is_not_published`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_report.py`, `tests/test_l4_canary_report.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 44 mutations du juge comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Round correctif du gate (#509)

Constat fondé : `fills == 0` acceptait `False`, le piège déjà gardé pour
`oid`. Corrigé (`type(fills) in (int, float)`), avec les scènes `False`,
`"0"` et `-1`. Constat infondé : « un fill nul déclenche l'exécution » —
`read_quantity(0)` rend `None`, et la scène « accusé, fills 0 → aucune
exécution » le prouve. Base réintégrée : `036a5d7` (#506), qui ajoute
les champs `base_integree`, `fichiers_declares` et cette section.

## Troisième et dernier round (GO Vincent, 2026-09-17)

Le second round a bloqué sur la même famille : `position == 0` et
`fills_oid_inconnu == 0` acceptaient `False` (vérifié par exécution) — un
champ corrigé au lieu du motif. Arrêt franc, puis GO de Vincent. La famille
est fermée entière : un seul prédicat `zero_reel` pour les trois
comparaisons à zéro de la preuve d'absence d'exécution, et, dans le même
module, `juger` refuse `1` et `0` là où il attend un booléen
(`execution not in (True, False)` les admettait). Scènes : chaque champ
avec `False`, `"0"`, `None`, et les vrais zéros `0`, `0.0` ; cinq mutations
de plus, une par garde. Les deux autres constats du second round sont
infondés et réfutés sur la PR (`read_quantity(0)` rend `None` ; avec
exécution, les quatorze critères sont requis).

**Deux chiffres.** Estimé au cadrage : 400 ; mesuré après ce round : 412
(227 de module, 185 de catalogue) — le prédicat de famille et ses cinq
mutations. Même résultat, sous le refus dur de 450.

## Clôture

Voir le commentaire de clôture de la PR.
