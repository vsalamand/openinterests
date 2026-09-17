---
resultat_executable: Un run du canary se juge sur quatorze constats — chacun en exactement une classe, C13 dérivé —, rend l'un des quatre verdicts par priorité avec la liste de ses constats, prouve l'absence d'exécution sans vacuité, et se publie en CANARY-REPORT.json hashé portant les métriques 6 et 7.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 400
branches_non_nominales: 3
budget_semantique: 4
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

## Clôture

Voir le commentaire de clôture de la PR.
