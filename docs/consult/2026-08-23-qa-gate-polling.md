# Le gate QA attend la suite de tests sur un runner facturé — question au siège CTO

MARQUEUR DE VERSION : `qa-gate-polling-v1`

Vincent, 2026-08-23, à 90 % du quota Actions pour la deuxième fois du
mois : *« Pour GitHub je choisis l'option C »* (réduire ce que le
système consomme), puis *« Oui »* pour lancer ce round.

Décision d'architecture au sens de la clause du 2026-08-13 — elle change
la **sémantique de déclenchement et d'échec** d'un garde-fou de
livraison. Elle passe donc par ce siège AVANT de partir en production.

## Le fait, mesuré

Recensement des 950 runs depuis le 2026-08-01 (durées exactes,
réconciliées à ±3,7 % du compteur GitHub) :

| workflow | runs | min facturées | % du quota |
|---|---:|---:|---:|
| tests | 214 | 804 | 29,7 % |
| qa | 177 | 754 | 27,9 % |
| probe | 319 | 425 | 15,7 % |

Dans `qa`, la répartition par étape sur 5 runs postérieurs au verrou du
2026-08-15 :

| run | étape « attendre un check tests vert » | étape du gate lui-même |
|---|---:|---:|
| 32635867836 | 3:50 | 0:44 |
| 31934995686 | 3:51 | 1:04 |
| 31932083118 | 4:07 | 2:22 |
| 32641267791 | 3:52 | 2:21 |
| 32658994534 | 4:20 | 2:35 |

**Moyenne : 4,00 min d'attente contre 1,82 min de jugement. 69 % de
chaque run du gate est un runner facturé qui exécute `curl` + `sleep`.**
Sur les 68 runs concernés : **≈272 minutes, 10 % du quota entier.**

## Le mécanisme actuel, et pourquoi il est ainsi

`.github/workflows/qa.yml`, étape 2 :

```yaml
for i in $(seq 1 40); do
  st=$(curl -s -H "Authorization: ***" \
    ".../commits/${{ github.sha }}/check-runs?check_name=tests" | ...)
  case "$st" in
    completed/success) exit 0 ;;
    completed/*) echo "::error::le check tests est $st — le gate refuse
                       de juger un SHA rouge"; exit 1 ;;
  esac
  sleep 15
done
echo "::error::aucun check tests vert en 10 minutes — le gate refuse de
      juger sans preuve d'exécution"
exit 1
```

Ce verrou existe pour une raison qui tient : **l'agent fusionne par
API**, donc un check rouge seul n'arrête rien. Le refus du gate EST le
filet ; la protection de branche est la ceinture. Il échoue FERMÉ —
absence de check, check rouge, ou dix minutes sans verdict bloquent
tous.

Une moitié du gaspillage a déjà été traitée le même jour, par
discipline : le marqueur `deploy/.qa` voyage désormais dans le commit de
code, ce qui supprime la SECONDE suite de tests (un commit marqueur-seul
en payait une entière dont le vert n'attestait rien). Reste l'attente
elle-même, qui est structurelle.

## Le changement envisagé

Déclencher `qa.yml` sur `workflow_run` de `tests` (type `completed`) au
lieu de le faire démarrer en parallèle et sonder. Le gate commencerait
quand la suite FINIT : l'attente disparaît, pas le verrou.

## Les questions au siège CTO — ce qui casse EN SILENCE

1. **Un gate qui ne se déclenche plus est pire qu'un gate lent.** Avec
   `workflow_run`, le job doit lui-même retrouver si le push jugé
   touchait `deploy/.qa`, et travailler sur
   `github.event.workflow_run.head_sha` et non sur `github.sha` (qui
   pointe la branche par défaut dans ce contexte). Quel est le mode de
   panne où le gate ne part PAS, et rien ne le dit ? Comment le rendre
   bruyant plutôt que muet — sachant que « vert par absence » est la
   classe de défaut la plus chère de ce projet ?

2. **La sémantique d'échec change-t-elle ?** Aujourd'hui « pas de check
   tests en 10 min » bloque explicitement. Avec `workflow_run`, une
   suite qui n'est jamais lancée (parce que `paths-ignore` l'a exclue,
   par exemple) ne produit AUCUN événement — donc aucun gate, donc
   aucun blocage. Est-ce acceptable, et si non quel garde-fou ?

3. **Le verrou d'arbre du VPS.** `workflow_run` peut faire démarrer
   plusieurs gates de branches différentes au même instant (aujourd'hui
   la sonde de 4 min les décale de fait). `/tmp/oi-tree.lock` a un
   `flock -w 900` — suffisant, ou faut-il une file côté runner
   (`concurrency`) comme `preview.yml` en a une ?

4. **Y a-t-il moins cher et moins risqué ?** Par exemple laisser le
   mécanisme tel quel et ne réduire que le plafond (40 × 15 s = 10 min)
   au temps réel d'une suite plus une marge. Cela récupère une part de
   l'attente sans toucher au déclenchement — donc sans ouvrir aucune des
   trois questions ci-dessus. Le siège préfère-t-il ce chemin, et à
   quel plafond ?

**Contrainte permanente, rappelée** : toute recommandation d'ATTENDRE
doit chiffrer ce que l'attente coûte, pas seulement ce qu'elle protège.
Ici le coût de l'inaction est explicite — 272 minutes par cycle, sur un
quota déjà consommé à 90 % avec 9 jours à tenir.
