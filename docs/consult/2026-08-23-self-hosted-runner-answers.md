# Réponses du siège CTO — `self-hosted-runner-v1` (2026-08-23)

Round tiré le 2026-08-23 à 21:29 UTC sur `main` à `0d5674b`.
**4/4 voix ont répondu.** Contexte soumis : 119 lignes, sha256
`25fcfd45de64d648`. Trace brute :
`data/consult/2026-08-23-self-hosted-runner-20260823T212934Z.out`,
sha256 `7b3209c6de9c0a84`.

**Notes : Claude 4/5 · ChatGPT 4/5 · Gemini 4/5 · Grok 3/5.**

## VERDICT : GO unanime — sous UNE condition, identique chez les quatre

Aucune voix ne dit non. Aucune ne demande d'attendre. Toutes
conditionnent le feu vert à la même chose : **le garde-fou part dans le
MÊME commit que l'installation.**

- ChatGPT (CPO) : *« condition **non négociable** : garde-fou livré dans
  le même PR que l'installation, sinon on réintroduit exactement le
  défaut « pas de verdict ». »*
- Claude (CPO) : *« 43,6 % du quota récupérés, installation possible
  aujourd'hui, zéro attente ; **livrer ce soir, garde-fou inclus**. »*
- Grok (Risk) : *« nécessaire dans le même lot ; sans lui la mesure
  devient silencieusement invalide. »*
- Gemini (CEO) : *« Arbitrage excellent : récupère 43,6 % du quota
  mensuel immédiatement sans réduire le périmètre de contrôle ni la
  qualité. »*

Et ChatGPT (CEO) requalifie ce qu'on échange : *« elle convertit un coût
récurrent (minutes) en **risque opérationnel local** ; le « gate qui ne
répond jamais » doit être traité comme un **incident P0**. »*

## Q1 — Mon garde-fou est INSUFFISANT, et le siège dit pourquoi

C'est la correction la plus utile du round. Claude (Risk) :

> *« Un check **quotidien** pour un défaut qui bloque **par job** est mal
> calibré : la fenêtre aveugle est de 24 h alors que l'agent fusionne en
> minutes ; la détection doit vivre au niveau du job, sinon c'est « vert
> par absence » avec un thermomètre hebdomadaire. »*

ChatGPT complète : il faut *« (i) timeout côté workflow (job-level
`timeout-minutes`) pour forcer du rouge ; (ii) check « queue age » +
« last_completed_job_at » ; (iii) alerte push (Telegram) sur
offline/timeout. »*

### Modes silencieux ajoutés, qu'aucun de nous n'avait nommés

1. **Runner `online` mais jamais assigné** — job `pending` sur un label
   manquant (Claude). Le statut API dit vert, rien ne tourne.
2. **Runner `online` mais bloqué** — processus vivant, sondage OK, jobs
   jamais lancés (ChatGPT).
3. **Auto-update du runner qui casse la compatibilité** (Claude et
   ChatGPT). Claude seul en tire la prescription : **épingler la version**.
4. **Horloge du VPS qui dérive** et fausse les timeouts (Claude).
5. Disque plein bloquant le checkout, saturation d'inodes, permissions
   cassées, `_work` corrompu, jeton révoqué (le runner apparaît alors
   `offline`/`unauthorized`), SSL cassé (ChatGPT).
6. **`journald` à 107 Mo** : poser `SystemMaxUse=` AVANT d'ajouter un
   service (Claude, CTO).

## Q2 — La sémantique systemd : 3 contre 1

**Le raisonnement anti-`Restart=always` TIENT.**

- Claude (CTO) : *« le raisonnement anti-`Restart=always` **tient** —
  `Restart=on-failure` + `StartLimitBurst` + unité `OnFailure=` qui
  notifie Telegram : **la mort doit crier, jamais boucler**. »*
- ChatGPT (CTO), qui énonce la tension le plus précisément : *« s'applique
  **PARTIELLEMENT**. Ici, *la mort doit faire du bruit*, mais *un
  redémarrage peut restaurer la capacité*. Reco : `Restart=on-failure`
  (pas always), `StartLimitBurst` faible + `StartLimitIntervalSec` pour
  éviter la boucle ; et surtout `WatchdogSec=` + healthcheck externe. Si
  le service flappe, on veut FAIL (et alerter), pas « se réparer en
  silence ». »*
- Grok (CTO) : *« `Restart=always` est **contre-indiqué**. »*
- **Gemini seul dit l'inverse** — *« appliquer `Restart=always` dans
  systemd »* — sans le justifier, et en contradiction avec sa propre
  ligne Risk qui qualifie la file d'attente infinie de critique.

**Tranché : `Restart=on-failure`.** 3 contre 1, et c'est la position
déjà inscrite au projet (2026-08-13, l'implémentation de référence est
construite CONTRE `Restart=always`). Une voix isolée et non argumentée
ne renverse pas une doctrine.

## Q3 — Isolation : unanime

Garder `/tmp/oi-tree.lock` (le scan des */5 et les runners quotidiens
écrivent le même arbre), et mettre `_work/` **hors** de
`~/openinterests`. ChatGPT : *« garder `/tmp/oi-tree.lock`
**OBLIGATOIRE**. Runner en user dédié, workspace dans
`/var/lib/actions-runner/_work`. »* Grok ajoute : *« tester la collision
avant merge »*.

## Q4 — Périmètre : unanime, `qa` + `probe` seulement

*« découpage correct, **ne rien déplacer d'autre** »* (Claude).
*« Ne pas déplacer Chromium »* (ChatGPT). *« tests lourds isolés chez
GitHub (**anti-OOM**) »* (Gemini).

## Q5 — Identifiants

Claude pose la ligne la plus nette : *« utilisateur dédié `runner`
**sans sudo**, **sans droit de lecture sur le `.env` prod**, jeton
d'enregistrement éphémère, `_work/` avec quota disque, vacuum journald.
**Un runner qui lit les clés vendeurs est un incident en attente.** »*

ChatGPT est la seule voix à traiter la ROTATION : *« séparer `.env` prod
et `.env` ci avec des jetons à portée réduite. Rotation : jeton runner
ré-enregistrable ; renouveler les clés CI, et journaliser chaque accès
secret. »*

## Les divergences restantes

- **Cadence de détection** : Claude rétrograde le check quotidien en
  défense en profondeur et veut une règle côté fusion (*« pas de verdict
  sous N min = FAIL explicite »*) ; ChatGPT veut **les deux** (quotidien
  ET à chaque merge) ; Gemini et Grok gardent le quotidien.
- **Valeur du timeout** : 20 min (ChatGPT) · 15 min (Gemini) · « N min »
  (Claude, Grok).
- **Déploiement par étapes** : Gemini seul veut basculer `probe` 24 h
  avant `qa` ; les trois autres migrent ensemble avec le garde-fou.
- **Hygiène disque/logs** : nommée par Claude et ChatGPT
  (`SystemMaxUse=`, purge de `_work`, `git gc`), passée sous silence par
  Gemini et Grok.
- **Affichage** : ChatGPT et Grok veulent le statut du runner sur le
  dashboard ; Claude et Gemini disent que le changement doit rester
  invisible — Claude : *« c'est exactement ce qu'on veut d'une décision
  d'infra »*.

Grok justifie son 3/5 par un risque que les autres pricent moins :
*« le mode file d'attente sans alerte expose la livraison à un risque de
**fusion aveugle déjà payé trois fois ce jour**. »*

## Limite connue des tests de ce lot (demandée par le gate QA, [Q1])

`tests/test_setup_runner.py` **n'exécute jamais** `setup-runner.sh` : le
script veut sudo, systemd et une machine de production. Toutes ses
assertions substantielles sont donc des correspondances sur le TEXTE
source, pas des effets observés — elles épinglent une **forme**, pas un
**comportement**. Un refactor qui conserverait les bons littéraux sans
préserver la logique passerait.

C'est une limite assumée, écrite ici comme le gate l'a demandé, pour
qu'elle ne soit jamais lue comme une preuve d'effet. Ce qui la compense
en partie : `bash -n` valide la syntaxe, et le test du refus sur `.env`
irrésolu a été **vérifié en échec** avec la branche retirée — un test
qui n'a jamais échoué n'a jamais rien prouvé.

La vraie preuve d'effet viendra du premier tir réel, et elle est déjà
instrumentée : `health_check.runner_service()` et
`runner_armed_coherently()` observent l'état de la machine, pas le texte
du script. C'est la discipline du 2026-08-03 — un job vert doit assérer
son EFFET.
