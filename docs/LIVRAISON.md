# Livraison — le contrat

*Mandat Vincent 2026-09-08. Ce fichier est la source autoritative du
système de livraison : ce que la CI exige, ce que les Skills exécutent, ce
qui bloque. Il REMPLACE le Skill `ship`, dont l'invocation automatique est
coupée le même jour et dont le fichier est supprimé par la tranche 2 —
une seule autorité, pas deux.*

## Le chemin, et rien d'autre

```
cadrage de tranche → implémentation → préflight → UN push → QA bornée → merge ou arrêt franc
```

- **Une livraison = un résultat exécutable unique.** Un brief sous
  `docs/tranches/`, validé par `scripts/ci/tranche_brief.py`, en est la
  mesure mécanique : deux briefs sont deux résultats.
- **Deux rounds maximum par livraison** : une soumission, un round
  correctif. Un second blocage de la même famille est un arrêt franc —
  pas un troisième round.
- **Aucun addendum de contrat pendant une unité.** Si la spec manque,
  l'unité s'arrête ; elle ne se re-négocie pas en vol.

## Les plafonds du découpage

Déclarés dans le brief, vérifiés avant toute installation coûteuse.

| grandeur | plafond | ce qu'elle borne |
|---|---|---|
| `lignes_production_estimees` | 300 | le coût de la revue |
| `branches_non_nominales` | 8 | les chemins découverts en production |
| `budget_semantique` | 6 | les appels au modèle du gate |

Un dépassement n'est pas un défaut de code : c'est une livraison qui doit
être **découpée avant d'être écrite**.

## Ce qui reste vrai de la mécanique CI

**Le marqueur `deploy/.qa` voyage DANS le commit de code, jamais seul.**
`git add <code> deploy/.qa && git commit && git push` — un commit, un
push. Un commit marqueur-seul paie une suite complète dont le vert
n'atteste rien de neuf, puis le gate attend cette suite.

**Un push sans marqueur n'est pas testé du tout.** Le déclencheur de
`tests.yml` est `paths: ["deploy/.qa"]` : pousser « pour voir si ça
passe » ne montre plus rien.

**Toute réécriture d'histoire coûte un gate.** `--amend`, `push --force`,
`checkout -B` : le job est `skipped`, et un run `skipped` ressemble à un
run terminé. Après toute réécriture, relire la conclusion du gate ; ne
jamais lire `skipped` comme un feu vert. Pour rejuger, il faut un push
NON forcé — un commit porteur, jamais un commit vide.

**Le verdict se lit dans le job `qa / qa` du run `tests.yml`**, pas dans
un run `qa` séparé : chercher « le dernier run qa » ne trouve rien et
ferait conclure à tort qu'il n'a pas tourné.

    gh run view <run-id-de-tests> --log | grep "^QA:"

Le gate lui-même est `analysis/qa.py`. En local, avec une clé :
`python3 analysis/qa.py --base origin/main`.

**On n'écrit plus de boucle d'attente à la main.** Six versions écrites à
la main ont tourné une heure chacune sans rien dire (`set -- $R` ne
découpe pas sous zsh). La procédure est un script :

    bash scripts/ci/await_run.sh --sha <sha40> [--workflow tests.yml] \
                                 [--timeout-seconds 2400]

Codes : `0` vert · `1` rouge · `2` run pas encore créé · `3` délai
dépassé · `4` SHA relu différent. **Ne jamais conclure d'un guetteur qui
n'a rien dit** : son silence peut être un run en cours ou une boucle
cassée, et les deux se ressemblent exactement.

**Relancer ne repaie jamais la suite** (mandat Vincent 2026-09-13). SHA
inchangé, job `tests` vert, job `qa / qa` échoué → relancer UNIQUEMENT les
jobs échoués du même run :

    gh run rerun <run-id-de-tests> --failed

Jamais un commit porteur, jamais un push : ils referaient payer la suite à
un SHA qui l'a déjà gagnée. Ce comportement n'a pas été provoqué pour être
démontré ; il se vérifie à sa prochaine occurrence naturelle, dans le run
qui doit montrer `tests` non relancé.

**La clôture se remplit au merge, avec les coûts RÉELS.** La section
`## Clôture` du brief porte, en plus de ses lignes existantes :
`minutes_hebergees` — la somme des durées des jobs sur runner GitHub de
chaque run de la livraison (`gh run view <id> --json jobs`), relances
comprises ; le gate tourne sur le VPS et n'en consomme pas —, et
`appels_modele` — le nombre d'appels au modèle réellement faits par le
gate, lu dans son journal (`QA:` … `morceaux`), relances comprises. Un
chiffre estimé n'est pas une clôture. Les mises à jour du manifeste
historique paient `full` : leurs minutes ne s'inscrivent jamais comme une
économie, et deux gains rétrospectifs ne s'additionnent pas sans vérifier
qu'ils ne comptent pas les mêmes runs.

**Aucun auto-merge** (exception en cours depuis le 2026-09-04). Livrer,
rapporter, attendre l'arbitrage.

**Ne jamais imprimer un secret** (`VPS_*`, jetons, valeurs de `.env`).

## Sévérité — deux classes, et une seule bloque

- **BLOCKER** : capital, secret, faux verdict, ordre ou position
  indéterminé, récupération impossible, violation de la spec gelée.
- **DETTE** : défaut réel sans effet démontré sur ces invariants.

Seul BLOCKER rend le check rouge. **En cas d'incertitude de
classification, BLOCKER.** Une dette se publie avec le comportement
concerné, le test manquant (ou la raison qu'aucun test n'existe), et le
checkpoint avant lequel elle doit être fermée.

## Ce que la CI n'atteste jamais

Tout tourne sur doublures — `docs/CI-LIMITS.md`. Aucun code candidat ne
s'exécute sur le VPS avant le niveau de tests autorisé par l'architecture
validée. Aucun testnet, aucune clé, aucun capital sans un GO explicite de
Vincent : c'est l'objet du Skill `checkpoint`, et de lui seul.

## Les trois Skills

| Skill | Quand | Invocation |
|---|---|---|
| `tranche` | avant d'écrire une ligne d'une unité neuve | automatique autorisée ; l'absence est rattrapée par le contrôle CI |
| `preflight` | avant de préparer un push | automatique autorisée ; la garantie est le contrôle déterministe, pas l'invocation |
| `checkpoint` | une mesure externe déjà autorisée | **manuelle seulement**, après GO de Vincent |

Un Skill peut être oublié : c'est pourquoi aucune de ces garanties ne
repose sur son invocation. `scripts/ci/tranche_brief.py` tourne dans la
CI, avant toute installation, et fait ÉCHOUER le job.
