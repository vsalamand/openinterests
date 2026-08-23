# Ce que la CI ne prouve jamais

Adopté le 2026-08-15 (question `consult/2026-08-15-ci-enforcement.md`,
siège Risk et CTO, 3 voix le demandant nommément ; arbitré par
Vincent). Le workflow `tests.yml` exécute 1 400+ tests sur chaque push
— **tous sur doublures**. Un vert CI qui se ferait passer pour une
preuve de production est le défaut « green-by-absence », déjà payé.
Ce fichier fixe la frontière pour qu'elle ne glisse pas.

## Le vert `tests.yml` n'atteste JAMAIS :

- **l'accès aux marchés en live** — Binance, Hyperliquid, Deribit
  géo-bloquent les runners GitHub ; aucun appel réseau ne part de la CI ;
- **la forme réelle des données live** — les fixtures figent des formes
  d'hier ; le tape d'aujourd'hui en a d'autres (le smoke a été créé
  pour exactement ça : prix bucketé des deux côtés du carnet, zone de
  liquidation à +427 %…) ;
- **la latence ni la compatibilité temps réel des API** ;
- **que les crons du VPS tirent** — un crontab effacé laisse la CI
  verte ;
- **que le daemon de flux écrit des octets** — c'est
  `deploy/hlflow_effect.py` ;
- **que Telegram livre** — l'envoi est une doublure dans les tests ;
- **que les décisions armées dans le repo sont armées sur le VPS** —
  c'est `deploy/health_check.py`, exécuté sur la machine de production.

## Qui répond de quoi

| preuve | instrument | où |
|---|---|---|
| le code fait ce que les tests décrivent | `tests.yml` (CI) | runner GitHub, chaque push |
| les invariants tiennent sur les données live du jour | `deploy/smoke.py` | VPS, 05:30 UTC |
| le câblage déclaré est le câblage réel | `deploy/health_check.py` | VPS, via `report.yml` quotidien |
| le diff mérite de merger | gate QA (`analysis/qa.py`) | VPS, chaque livraison |

Un raisonnement qui invoque « la CI est verte » pour l'une des lignes
2-4 est une erreur de catégorie — le vert cité ne mesure pas la chose
affirmée.

## Les workflows à marqueur ignorent les push forcés — pourquoi ce
## n'est pas une porte dérobée

Chaque canal à marqueur (`deploy/.qa`, `.probe`, `.report`, `.trigger`…)
porte `!github.event.forced` : le force-push du rebase post-merge ne
re-tire jamais un workflow (décision du 2026-08-01 — un merge ne doit
pas double-tirer les canaux). Conséquence assumée : après un force-push,
le gate QA ne tourne PAS tant que le marqueur n'est pas retouché par un
push normal.

Ce que ce saut ne peut PAS produire : du code mergé sans review. Trois
raisons, chacune vérifiable :

1. **Rien ne merge par push.** Un force-push réécrit la BRANCHE de
   travail ; `main` n'avance que par pull request, et l'opérateur ne
   merge qu'après avoir LU un PASS du gate sur le SHA de tête (clause
   « rien ne merge sans passage QA », 2026-08-13).
2. **Le gate refuse de juger un SHA sans check `tests` vert** — la
   ceinture ; la protection de branche exigeant `tests` est la
   bretelle (le geste manuel de Vincent, Settings → Branches).
3. **Le fichier marqueur n'atteste rien.** `deploy/.qa` est le
   DÉCLENCHEUR d'un run de review, jamais la preuve qu'une review est
   passée : le verdict vit dans le run `qa.yml` (exit 0/1), pas dans le
   contenu du fichier. Avancer son horodatage à la main ne « valide »
   rien — cela demande un run, dont l'exit code décide.

Le risque résiduel réel est opérationnel, pas mécanique : un opérateur
qui mergerait SANS avoir lu de PASS. C'est une discipline de processus,
du même ordre que « la protection de branche est le geste de Vincent »
— documentée ici pour que la limite soit citable, jamais présentée
comme un vert automatique.
