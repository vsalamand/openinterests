# Réponses — le siège CTO sur le branchement des garde-fous (CI)

**Question** : `docs/consult/2026-08-15-ci-enforcement.md`.
**Tir** : probe run 31910738670, 2026-08-15T21:55Z, 4/4 voix.
**Contexte soumis, vérifiable** : le probe a lu le document depuis
`origin/main` (`git show origin/main:docs/consult/2026-08-15-ci-enforcement.md`),
c'est-à-dire la version mergée par la PR #328 (merge `e62c3b2`) — le
texte soumis se réaffiche à l'identique avec cette commande, sans
dépendre de la disponibilité du log de job.
**Notes** : Claude **3/5** · ChatGPT **4/5** · Gemini **4/5** · Grok
**1/5** (la note de Grok sanctionne l'état actuel, pas le plan — son
texte converge avec les autres sur le remède).

## Convergence (4/4 voix, section CTO de chacune)

1. **Un workflow `tests.yml` exécute pytest sur chaque push et PR**,
   avec l'installation de chromium, et **un skip des tests de rendu
   devient un échec** (skip silencieux interdit en CI).
2. **Protection de branche** : le check `tests.yml` est REQUIS pour
   merger sur `main` — sans elle, l'agent merge via l'API malgré un
   rouge.
3. **Double verrou** (Claude, ChatGPT, Grok) : le gate QA **refuse de
   juger un SHA sans check CI vert** — le filet si la protection de
   branche est mal configurée.
4. **`report.yml` planifié en cron quotidien**, chaîne SSH en
   `set -euo pipefail` + `&&`, codes de sortie de `health_check` et
   `smoke` remontés — le faux-vert structurel disparaît.
5. **Anti-bruit** (ChatGPT, Gemini) : séparer l'échec **infra** (VPS
   injoignable, disque, horloge) de l'échec **produit** (invariants de
   données) — sinon le rouge quotidien apprend à être ignoré ; retry
   court avant de rendre rouge (micro-coupures réseau).
6. **Manifeste anti-décoratif** (Claude, ChatGPT, Gemini/Risk) : un
   fichier versionné listant ce que la CI sur doublures **ne prouve
   jamais** (accès marché live, géo, latence, compat API temps réel) —
   seul le smoke VPS en répond ; référencé par le gate QA.

## Divergences et points ouverts

- **La conséquence mécanique d'un rouge.** Claude-CTO : « un mail
  GitHub n'est pas un lecteur — deux rouges consécutifs bloquent la
  publication ». Grok : notification poussée (son canal proposé,
  Slack, n'existe pas ici — l'équivalent serait le bot AGENT
  Telegram). C'est un seuil qui refuse quelque chose → **arbitrage de
  Vincent**, pas une décision d'agent.
- Claude-CEO note une dérive procédurale (« la réponse technique est
  évidente, décide ») — enregistrée ; la clause du 2026-08-02 maintient
  l'arbitrage go/no-go chez Vincent.

## Verdicts complets

Copie de référence : le log du job probe 31910738670 (sortie
`consult.py --lens comex`, 4 voix, sections CEO/CPO/Risk/CTO/CRO/CDO/
CFO par voix). L'essentiel par voix :

- **Claude (3/5)** : « diagnostic excellent, exécution absente » ;
  double verrou (workflow + refus du gate) ; skip chromium → rouge ;
  compteur de rouges consécutifs à conséquence mécanique ; manifeste
  anti-décoratif.
- **ChatGPT (4/5)** : le branchement minimum robuste en 5 points
  (tests.yml, protection de branche, gate dépendant du statut CI,
  report planifié avec codes remontés, statut machine-lisible du smoke
  + heartbeat indépendant du log) ; séparation `smoke_infra` /
  `smoke_product` ; « CI n'atteste jamais : live, géo, latence,
  temps réel ».
- **Gemini (4/5)** : verrouillage dur du merge + `set -e` ;
  interdiction du skip chromium (échec explicite) ; retry anti-bruit
  avant rouge (2 tentatives, 60 s).
- **Grok (1/5)** : « la supervision est redevenue dépendante de l'agent
  qu'elle est censée contrôler » ; protection de branche + pytest
  obligatoire avant toute revue agent ; `set -e` + notification sur
  échec ; nightly indépendant planifié.

## Proposition (écrite APRÈS les réponses, comme la clause l'exige)

Construire le noyau convergé — `tests.yml` (pytest + chromium, skips
render = échec), protection de branche (check requis), refus du gate QA
sans check vert, `report.yml` en cron avec `set -euo pipefail` et
séparation infra/produit, manifeste anti-décoratif versionné — et
soumettre à Vincent le seul point restant : **la conséquence mécanique
d'un rouge répété** (bloquer quoi, à combien de rouges, notifié où).
