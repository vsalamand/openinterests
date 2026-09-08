---
name: ship
disable-model-invocation: true
description: SUPPRIME - remplace par docs/LIVRAISON.md et les Skills tranche, preflight, checkpoint. Ne pas utiliser.
---

> **CE SKILL N'EST PLUS UNE AUTORITÉ (2026-09-08).** Son contenu vivant est
> passé dans [`docs/LIVRAISON.md`](../../../docs/LIVRAISON.md) et dans les
> Skills `tranche`, `preflight` et `checkpoint`. L'invocation automatique
> est coupée. **Le fichier lui-même est supprimé par la tranche 2** : le
> laisser ici une livraison de plus évite d'envoyer 272 lignes de pur
> retrait au modèle du gate, qui n'a rien à en apprendre. Tout ce qui suit
> est de l'histoire — ne pas s'en servir pour décider.

# Ship loop (époque révolue, conservé une livraison)

One commit per THEME. Never push to main directly; never reuse a merged PR.

## Before you start (defect review, 2026-08-07)

23 merges in 30 hours produced a defect cluster the reader paid for. The
dominant class was never a logic error: it was the SAME FACT changed on
one surface and left stale on its twin (the grade removed from the
decision box but kept on the chart; an exclusion added to health_check
and forgotten in the runner; a caption advertising a ratio the brief
called untradable). Four measures, in order of impact:

- **BATCH.** One ship loop per theme, not per idea. Four chart PRs where
  two fixed the previous one is the failure mode. Bigger diff, one
  verification pass, fewer cycles for the reader to pay for.
- **RUN `/code-review` ON THE DIFF BEFORE MERGING.** It exists in this
  environment and went unused through all 23 merges. It catches the
  coherence class specifically.
- **WRITE COHERENCE TESTS, NOT CONTENT TESTS.** "The caption says the
  same thing as the decision box for this read" beats "the caption
  contains X". Three of the day's defects would have died at authoring.
- **SWEEP THE SURFACE REGISTRY** (docs/SURFACES.md) whenever a displayed
  fact changes: the same value is rendered in the .md, the Telegram
  body, the chart, the chart caption, the agent book and the check-in.

Also: verify anything schedule-shaped with `date -u` before stating it —
"the next Day Trade is Monday" on a Thursday was a plain attention slip.

## NOTHING MERGES WITHOUT THE QA GATE (2026-08-13)

Vincent, after a day in which seven defects were found in PRODUCTION:
*"Le passage QA n'est pas un comex. C'est un leader dans l'équipe du
cto, qui est piloté avec sonnet, pas fable. Et il doit faire un gate
complet. Rien ne merge sans passage qa."*

    # depuis le container : écrire l'heure UTC dans deploy/.qa,
    # commit, push -> tests.yml lance la suite, puis APPELLE qa.yml,
    # qui SSH le VPS (seul porteur de la clé).
    # En local avec une clé : python3 analysis/qa.py --base origin/main

**OÙ SE LIT LE VERDICT (2026-09-04).** Le contrôle qualité n'a plus de run
à lui : il est APPELÉ par `tests.yml` après le vert de la suite, sur le
même commit. Le verdict se lit donc dans le job **`qa / qa` du run
`tests.yml`**, plus dans un run `qa` séparé — chercher « le dernier run
qa » ne trouvera rien, et ferait conclure à tort qu'il n'a pas tourné.

    gh run view <run-id-de-tests> --log | grep "^QA:"

**ET LA SUITE NE TOURNE PLUS QUE SUR UNE LIVRAISON SOUMISE (2026-09-04).**
Le déclencheur est `paths: ["deploy/.qa"]`, hors `main` : un push de
travail ne fait tourner aucun runner, et il n'y a plus de run après un
merge. Corollaire à ne pas oublier : **un push sans marqueur n'est pas
testé du tout** — pousser pour « voir si ça passe » ne montre plus rien.
Le contrôle qualité, lui, tourne sur le runner auto-hébergé du serveur :
zéro minute GitHub.

Ce qui a motivé le changement est une dépense : les deux workflows
démarraient ensemble et le contrôle passait 15 à 20 minutes à ATTENDRE le
vert de la suite, sur un second runner facturé. Ce qui n'a pas changé :
rien ne merge sans PASS, et le marqueur voyage toujours dans le commit de
code — sans `deploy/.qa` ajouté ou modifié dans le commit de tête, le job
appelé ne démarre pas du tout.

**LE MARQUEUR `.qa` VOYAGE DANS LE COMMIT DE CODE, JAMAIS SEUL**
(2026-08-23, Vincent, à 90 % du quota Actions pour la deuxième fois du
mois — « option C », réduire la consommation). `deploy/.qa` ne peut pas
être dans le `paths-ignore` de `tests.yml` : le gate attendrait un vert
qui ne peut pas exister. Donc un commit marqueur-seul paie une suite
complète (~4,5 min) dont le vert n'atteste RIEN de neuf — le code avait
déjà été testé au commit précédent — puis le gate attend cette suite sur
un runner facturé. Deux suites au lieu d'une, à chaque boucle.

    git add <code> deploy/.qa && git commit && git push   # UN commit

La règle : `git add` le code ET le marqueur ensemble, un seul commit, un
seul push. La suite tourne une fois, le gate juge le même SHA. Et un
commit marqueur-seul ne se pousse jamais « pour relancer le gate » : s'il
n'y a pas de code nouveau, il n'y a rien à juger.

**UN `--amend` SUIVI D'UN PUSH FORCÉ SAUTE LE GATE, EN SILENCE**
(2026-08-23, vécu sur cette même livraison). `qa.yml` porte
`if: ${{ !github.event.forced }}` — porté depuis le 2026-09-04 par le job
APPELANT de `tests.yml` en plus du workflow appelé — est un garde correct,
sans lequel le force-push de rebase re-déclencherait tous les canaux de
marqueur. Mais
il ne distingue pas un rebase d'un `--amend` qui corrige le commit :
dans les deux cas le job est `skipped`, **et un run `skipped` ressemble
à un run terminé** dans la liste des workflows. La livraison se retrouve
non jugée sans que rien ne le dise.

Donc : après tout `--amend` ou tout `push --force-with-lease` sur une
livraison en cours, **vérifier la conclusion du gate**, et ne jamais
lire `skipped` comme un feu vert. Pour le rejuger, il faut un push NON
forcé — un nouveau commit, pas un amend. Corollaire pratique : corriger
un message de commit ne vaut pas la peine de perdre un gate ; laisser le
message imparfait et livrer est le bon arbitrage.

**ET ÇA VAUT AUSSI POUR UN DÉCOUPAGE DE LOT** (2026-08-23, le même soir,
en retombant dedans deux heures après l'avoir écrit — ce qui prouve que
la règle ci-dessus était incomplète). Découper une livraison que le gate
a bloquée sur son plafond de 12 fichiers passe par
`git checkout -B <branche> origin/main` puis un nouveau commit : la
branche est RÉÉCRITE, donc le push est forcé, donc le gate est sauté —
sur une livraison qui n'a JAMAIS été jugée, pas sur un simple message
retouché.

La règle complète : **toute réécriture d'historique coûte un gate.** En
prévoir un commit de plus, PORTEUR (un vrai correctif, une règle, jamais
un commit vide ni un marqueur seul), qui sert de push non forcé. Ou
mieux : découper AVANT de pousser, tant qu'on peut encore.

**Between the tests and the merge, every time.** Exit 0 = merge; exit 1
= fix and re-run. It fails CLOSED: an unreadable verdict, an empty
answer or a dead API all BLOCK, because a gate that passes when it
cannot judge is decorative.

- **It is not `/code-review` twice.** `/code-review` reads the code;
  the QA gate asks one question — *is the evidence that this works real
  or merely asserted?* On 2026-08-13 code review alone would have caught
  one defect of seven. The other six were GREEN: 1192 tests passing,
  health_check at zero, `active (running)`, cron firing every five
  minutes. Nothing was wrong; everything was mute.
- **It is the CTO's team, not a comex seat.** The CTO answers *before*
  ("what breaks quietly, by design"); QA answers *after* ("is the proof
  real"). Sonnet, not Fable — defect volume against a written grid.
- **A finding it raises is fixed in the same loop**, not deferred. The
  gate exists because deferral is how the six survived.

## ON N'ÉCRIT PLUS DE BOUCLE D'ATTENTE À LA MAIN (2026-09-07)

Six attentes de suite ont tourné **une heure chacune sans rien dire**,
alors que les runs étaient terminés depuis longtemps. La boucle faisait
`set -- $R` puis testait `$2` — et **zsh ne découpe pas en mots une
expansion non quotée**, contrairement à bash : `$2` était toujours vide,
la condition toujours fausse, la boucle allait au bout de ses itérations.
Le guetteur avait l'apparence complète d'un guetteur qui tourne, et les
verdicts ont été découverts en sondant à la main, avec quarante minutes
de retard à chaque fois.

**La procédure est un script, pas une consigne** :

    bash scripts/ci/await_run.sh --sha <sha40> [--workflow tests.yml] \
                                 [--timeout-seconds 2400] [--repo owner/nom]

Ce qu'il tient, et que six versions écrites à la main n'ont pas tenu :

- le run est **résolu par son SHA exact** — jamais « le dernier terminé » ;
  s'il n'existe pas encore, il le DIT et sort en 2 ;
- l'attente est celle de **`gh run watch --exit-status`**, pas un sondage
  artisanal ; aucun découpage de chaîne, aucune boucle non bornée ;
- le **délai maximal est explicite** et son expiration **tue le guetteur**
  avant de sortir en 3 ;
- ce qui a été attendu est **relu** — `headSha`, `status`, `conclusion` —
  et un SHA différent de celui attendu est un **refus** (sortie 4), parce
  qu'un run relancé rendrait un vert qui n'atteste pas la livraison ;
- l'état de la **PR est lu directement**, pas déduit du run ;
- le **nettoyage est armé sur EXIT, INT et TERM** : aucun guetteur ne
  survit à un succès, à un échec ni à une interruption ;
- le rapport final nomme le run, le SHA, les conclusions et **le nombre de
  guetteurs encore actifs**.

Codes de sortie : `0` vert · `1` run rouge · `2` run pas encore créé ·
`3` délai dépassé · `4` SHA relu différent.

Six scènes le prouvent dans `tests/test_await_run.py`, sur un `gh`
FACTICE posé en tête de PATH — aucun appel réel, aucun jeton : run vert,
run rouge, mauvais SHA, run absent, délai dépassé, et l'interdiction dans
le fichier lui-même de `set -- $` et de `while true`. Après chaque scène,
**zéro guetteur restant** est vérifié.

**Ne jamais conclure d'un guetteur qui n'a rien dit.** Son silence peut
être un run en cours ou une boucle cassée, et les deux se ressemblent
exactement — c'est précisément ce qui est arrivé.

## Architecture decisions go through the CTO seat (2026-08-13)

Vincent, standing: *"Toute décision d'architecture doit dorénavant être
validé par le cto systématiquement."* The comex seat exists in
`analysis/consult.py` (`--lens comex`, seven seats, the CTO's mandate is
"ce qui casse EN SILENCE"). This is a PRE-MERGE step, not a
post-mortem — an architecture decision reaches production only after the
seat has looked at it.

- **What counts**: a long-running process or service; how data is
  persisted (format, atomicity, retention); a transport or a data
  source; a new production dependency; failure/restart/supervision
  semantics.
- **What does not**: detector parameters, a renderer, the LEVEL of a
  threshold, a doc, a test, a bug fix inside an existing shape.
- **How**: write the decision and the real code excerpts into
  `docs/consult/{date}-{subject}.md`, run the comex lens, record the
  seats' verdicts in the file, and ship what they converged on — the
  panel VALIDATES, Vincent ARBITRATES.
- **Why it is a workflow step and not a memory**: the first collector
  round, with no engineer on it, recommended `Restart=always`; the
  reference implementation is built AGAINST exactly that. A committee
  with no engineer cannot arbitrate an engineering decision.

## Panel findings are not optional (2026-08-07)

The reader's verdict, and Fable's before it: *the product no longer
improves, it reprints itself.* The same wall finding reached its SIXTH
round unanswered while I shipped adjacent things and reported them as
progress.

- Every panel round: file each finding in `docs/PANEL-FINDINGS.md`. A row
  leaves `open` only as **fixed** (with PR and test), **refused** (with a
  reason) or **deferred** (with what unblocks it).
- **No fix without the test that keeps it fixed**, named in the row. When
  no test can exist, write `judgement` — and expect it back.
- Never report a finding as handled without pointing at the row.
- **Fold the journal in at ship time**, one command, no probe:
  `python3 analysis/findings.py --apply --from-backup`. The VPS can only
  journal (its tree is reset every run); the nightly backup carries
  `findings.jsonl` to the `vps-data-backup` branch, and `--from-backup`
  reads it from there. Exactly-once — the register records the rounds it
  has absorbed.
- The open rows ride back into the next review, so a repeat comes back
  labelled REGRESSION by the reviewers instead of re-filed by me as new.
- **After shipping a reader-facing change, have it JUDGED before saying it
  is better.** Touch `deploy/.preview` and push: preview.yml rebuilds
  today's artefacts from HEAD into a scratch copy and panels those. The
  record of the day is the MORNING's artefact — without this the reviewers
  keep scoring the version from before the fix, which is what made three
  rounds look like a product that does not improve. Then iterate on what
  comes back, and only report once the scores moved.

1. **Tests**: `uv run --with pytest --with playwright python -m pytest tests -q`
   — all green or stop. `--with playwright` is REQUIRED: without it every
   render test skips, and a finding whose only guard is a render test then
   ships unverified.
2. **CLAUDE.md**: if this change alters a product decision, a convention, or
   the live state (cards, lexicon, cadence), update CLAUDE.md in the same
   commit — project memory is maintained as part of shipping, not on request.
3. **Commit** on `claude/conversation-continuation-2b575u` with a descriptive
   message ending in the Claude trailers (Co-Authored-By + Claude-Session).
3. **Push**: `git push --force-with-lease -u origin <branch>`.
4. **PR to main** (mcp github create_pull_request), body = what/why/tests.
5. **Self-merge** (merge_pull_request, method merge) — the user authorized
   this loop; do not wait for review.
   **EXCEPTION EN COURS (2026-09-04) : aucun auto-merge.** Les livraisons
   de la machine v2 passent par une revue indépendante et un arbitrage de
   Vincent avant merge ; la livraison qui change la topologie de la CI
   ne se merge pas elle-même non plus. Livrer, rapporter, attendre.
6. **Rebase**: `git fetch origin main && git checkout -B <branch> origin/main
   && git push --force-with-lease -u origin <branch>`.
7. **Validate on the VPS when the change affects the daily run** — write the
   UTC timestamp into a marker file, commit, push:
   - `deploy/.trigger` → full run. Add `[fresh]` to the commit message ONLY
     when a new generation is required (~$0.45); otherwise the cached read
     resends for $0.
   - `deploy/.report` → read-only data dump (metrics, cards, resolver check,
     cohort report, today's brief) into the workflow job logs.
   Wait with a background sleep (~100s), then read the run-now/report job
   logs. actions_list output overflows context: let the harness save it,
   then `python3 scripts/dev/gh_run_status.py <saved-file>`.
8. **Review the diff** with `/code-review` before the merge when it
   touches renderers, the pipeline or the panel. Findings get fixed in the
   same loop, not in a follow-up PR.
9. **Report to Vincent in French**: outcome first (what shipped, what the
   live run showed), then detail. Quote the exact Telegram text when a
   message format changed.

Never print secrets (VPS_*, tokens, .env values). Market APIs are
geo-blocked from the dev container — all real-data validation goes through
the VPS workflows.
