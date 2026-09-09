---
resultat_executable: le contrôle qualité juge ses morceaux en parallèle sans rien changer à ce qu'il juge
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 90
branches_non_nominales: 6
budget_semantique: 3
---

# Tranche — le gate attend trois fois moins

## Incertitude décisionnelle réduite

*Le contrôle qualité peut-il coûter moins de temps sans juger autre chose ?*
Mesuré sur les trois passages de la livraison précédente : 8 min 19 s,
10 min 21 s et 9 min 16 s pour cinq à six morceaux — soit **environ 100
secondes par morceau, tous passés à ATTENDRE une réponse**. Le processeur
ne fait rien pendant ce temps ; les appels sont séquentiels par
construction, pas par nécessité.

## Métrique primaire

Métrique 2, *time-to-first-real-risk* : le délai entre une décision et une
information externe utile. Ce qui est protégé et **ne bouge pas d'un
octet** : les morceaux, le modèle, les prompts, les budgets, le nombre
d'appels, le nombre de jetons, et le verdict rendu sur chaque morceau.

## Chemin nominal

Les morceaux sont préparés comme aujourd'hui, dans le même ordre. Les
appels partent dans un pool de **trois au plus**, dans le même processus,
sur le même job VPS. Les réponses sont **bufferisées**, puis relues dans
l'ordre initial : le journal, les constats et le récapitulatif sortent
exactement comme en séquentiel. Un appel par morceau, jamais deux.

## Chemin d'erreur

Six actions correctives distinctes, inchangées sauf la quatrième :

1. **écrire ou corriger le brief** ;
2. **découper la livraison** — plafonds du cadrage ;
3. **alléger le lot** — plus de douze fichiers, ligne indécoupable ;
4. **relancer le gate** — un appel qui lève, qui expire, ou qui rend
   vide : ce morceau est **BLOCK**, les autres sont jugés quand même, et
   un seul morceau bloquant bloque la livraison entière ;
5. **corriger un BLOCKER** — le verdict du modèle ;
6. **réparer l'environnement** — git muet, clé absente.

Aucun repli vers un second modèle : un gate qui ne peut pas juger bloque,
il n'achète pas un autre juge.

## Interruption

Le pool est ouvert dans un `with` : à la sortie — normale ou par
exception — aucun fil ne survit. Le verdict n'existe qu'à la dernière
ligne ; interrompu avant, le gate ne rend rien, et l'absence de verdict
est lue comme un blocage, comme aujourd'hui.

## Reprise

Relancer le gate sur le même SHA rejuge le même diff : aucune mémoire
entre deux passages, aucun cache de verdict. Le coût d'une reprise reste
le nombre de morceaux, inchangé.

## Surfaces jumelles

- **le nombre d'appels et le nombre de morceaux** — le même fait tenu à
  deux endroits (ce qui est soumis, ce qui est facturé) : un test exige
  exactement un appel par morceau, ni plus ni moins ;
- **l'ordre de soumission et l'ordre de restitution** — deux ordres qui
  peuvent diverger dès que les réponses ne rentrent plus dans l'ordre :
  un test fait terminer les réponses à l'envers et exige la sortie
  d'origine.

## Doubles nécessaires

Le modèle est doublé par une fonction `call` injectée, **stricte** : elle
enregistre chaque appel, mesure la concurrence réelle sous verrou, et fait
échouer le test sur tout appel non déclaré par le scénario. Aucun appel
réel à l'API dans la suite, aucun jeton dépensé.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : le parallélisme borné à trois, la conservation
exacte des morceaux, l'ordre de restitution, et les trois formes de panne
d'appel qui bloquent leur morceau.

**Hors périmètre, et pas une dette de cette tranche** : la simultanéité des
suites et le routage du périmètre historique, qui sont leurs propres
livraisons.

## Tests d'effet attendus

Six scènes, chacune vérifiée en cassant sa propriété :

- `tests/test_qa_gate.py::test_at_most_three_calls_are_in_flight_at_once` ;
- `tests/test_qa_gate.py::test_answers_finishing_out_of_order_are_read_in_order` ;
- `tests/test_qa_gate.py::test_every_chunk_is_called_exactly_once` ;
- `tests/test_qa_gate.py::test_a_call_that_raises_blocks_only_its_chunk_and_the_run` ;
- `tests/test_qa_gate.py::test_an_empty_answer_blocks_its_chunk_in_parallel` ;
- `tests/test_qa_gate.py::test_one_blocking_verdict_survives_the_parallel_return`.

Aucune campagne générale de mutations : seulement les mutations ciblées de
ces six propriétés.

## Règle d'arrêt

Si tenir la durée exigeait de changer les morceaux, le modèle, les prompts,
les budgets, d'augmenter le nombre d'appels ou de perdre un verdict, la
tranche s'arrête. Si le premier passage bloque, seul le constat nommé de
cette famille est corrigé ; si le second bloque, la livraison s'arrête.

## Clôture

*Six lignes, remplies au merge. Les deux dernières demandent un jugement
humain : Vincent les renseigne.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)
