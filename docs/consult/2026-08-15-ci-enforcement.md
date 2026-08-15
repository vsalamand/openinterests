# Question au siège CTO — brancher les garde-fous qui tournent sans l'agent

**Statut** : question posée le 2026-08-15, verdicts à persister dans
`docs/consult/2026-08-15-ci-enforcement-answers.md`.
**Mandat sollicité** : CTO — ce qui casse en silence, dette
opérationnelle, sémantique d'échec. Décision d'architecture au sens de
la clause du 2026-08-13 (sémantique de supervision et d'échec).
**Arbitrage final** : Vincent, après les verdicts.

## Les faits, mesurés

1. **Aucun des 13 workflows n'exécute pytest.** La suite compte 1 420
   tests (24 500 lignes). La seule invocation est une ligne de prose
   dans `.claude/skills/ship/SKILL.md` — elle s'exécute si l'agent
   pense à l'exécuter. Un merge où l'étape saute atterrit sans trace.
2. **La suite tourne hors VPS.** Vérifié aujourd'hui même dans le
   conteneur de dev : 1 420 verts en 154 s, zéro réseau (tout est sur
   doublures). Les 37 tests de rendu exigent un chromium
   (`playwright install chromium`, ~1 min sur un runner GitHub) ; sans
   lui ils passent par skip silencieux.
3. **`report.yml` jette les codes de sortie.** La commande SSH enchaîne
   tout par `;` :

   ```
   ...; echo "=== health check ==="; ./.venv/bin/python deploy/health_check.py 2>&1; echo "=== real-data smoke ==="; ...
   ```

   Le statut SSH est celui de la dernière boucle `for`. Or
   `health_check.py` promet « exit 0 = all green ; exit 1 = at least
   one FAIL » (137 checks) — rien ne lit cette promesse. `smoke.py`
   est avalé pareil.
4. **`report.yml` n'est pas planifié** : `workflow_dispatch` + push sur
   `deploy/.report`. Il ne tourne que si l'agent touche le marqueur.
5. **`smoke.py` a besoin du VPS** (données de marché live,
   géo-bloquées ailleurs). Il a son cron à 05:30 UTC — mais son code de
   sortie meurt dans `cron.log`.
6. La revue du 2026-08-15 (§6) classe les erreurs de l'agent et leur
   trouve cette cause commune : l'agent est vérifié par des artefacts
   que l'agent écrit, et rien d'indépendant ne les exécute.

## La question

**Quel branchement rend ces trois vérificateurs (pytest, health_check,
smoke) exécutés et LUS sans dépendre de la discipline de l'agent — et
qu'est-ce que chaque option casse en silence ?**

Sous-questions que le siège est mieux placé que moi pour trancher :

- **Où pytest doit-il tourner** : un workflow dédié sur chaque push de
  branche ? à l'intérieur de `qa.yml` avant le verdict du gate ? les
  deux ? Le merge est fait par l'agent via l'API — sans protection de
  branche, un check rouge n'empêche PAS le merge : faut-il la
  protection de branche (check requis), ou le gate QA doit-il refuser
  de juger un commit dont les tests ne sont pas verts ?
- **Qui lit un rouge ?** Un workflow qui échoue envoie un mail GitHub à
  Vincent — est-ce un lecteur, ou le silence à un niveau de plus ? Le
  précédent du projet : cinq défauts hurlaient dans des logs que rien
  ne lisait.
- **La planification de `report.yml`** (health_check + smoke quotidiens
  avec codes de sortie honorés, `set -e` dans la chaîne SSH) : quel
  mode de défaillance nouveau est introduit — un VPS injoignable rend
  un rouge quotidien, est-ce un signal ou du bruit qui apprend à
  ignorer le rouge ?
- **Le risque de dérive inverse** : une CI verte sur doublures peut
  redevenir la preuve décorative (le défaut « green-by-absence », déjà
  payé). Quels invariants la CI ne doit-elle JAMAIS prétendre couvrir,
  pour que le smoke VPS reste le seul à en répondre ?

## Contraintes connues

- Les API de marché géo-bloquent les runners GitHub : la CI ne peut
  exécuter que la suite sur doublures. Le smoke reste VPS.
- Coût : ~3 min de runner par push (suite + install chromium) — gratuit
  sur le repo. Aucun coût de modèle.
- Le gate QA existe et échoue fermé ; la question est ce qui tourne
  AVANT lui et sans lui.

## Verdicts

Rendus le 2026-08-15T21:55Z (probe run 31910738670, 4/4 voix) —
détail et synthèse : `2026-08-15-ci-enforcement-answers.md`.

- [x] Claude — 3/5 ; double verrou (workflow + refus du gate), skip
      chromium = rouge, conséquence mécanique du rouge répété.
- [x] Grok — 1/5 (sanctionne l'état, pas le plan) ; protection de
      branche + pytest obligatoire, `set -e`, nightly indépendant.
- [x] Gemini — 4/5 ; verrouillage dur du merge, interdiction du skip,
      retry anti-bruit avant rouge.
- [x] ChatGPT — 4/5 ; branchement minimum robuste en 5 points,
      séparation smoke_infra/smoke_product, manifeste « la CI
      n'atteste jamais ».
