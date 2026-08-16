# Réponses — cadence hebdomadaire du verdict et calibration phase 3

**Question** : `docs/consult/2026-08-16-weekly-cadence-phase3.md`.
**Tir** : probe run 31934765080, 2026-08-16T07:47Z, 4/4 voix.
**Contexte soumis, vérifiable** : head effectif `6bd1db2` (PR #332),
122 lignes, sha256 `5d10c551326881c3` — le texte soumis se réaffiche
avec `git show 6bd1db2:docs/consult/2026-08-16-weekly-cadence-phase3.md`.
**Notes** : Claude **3/5** · ChatGPT **4/5** · Gemini **3/5** · Grok
**2/5**. Aucune voix ne conteste la direction (arbitrée par Vincent) ;
toutes conditionnent le lancement aux mêmes verrous.

## Convergence — les trois trous, nommés par les quatre voix

1. **L'invariant P3 doit être VÉRIFIABLE, pas déclaré** (4/4, la
   condition de lançabilité chez Claude et ChatGPT). La forme
   convergée : *aucun bump de la règle vive sans une règle candidate
   pré-inscrite dans `PREREGISTRATIONS.jsonl`* — avec (i) les axes
   utilisés, (ii) le signe attendu par axe, (iii) la forme/le seuil,
   (iv) la date de coupure — *jugée sur cartes postérieures uniquement,
   fail-closed* : une règle appliquée sans entrée au registre est un
   échec, pas un oubli. Tout le reste est instrument de lecture sans
   droit d'action. ChatGPT ajoute le garde séquentiel le moins cher :
   **un seul candidat actif à la fois** (file d'attente), au lieu d'une
   fonction de dépense d'alpha complexe.
2. **Calibration sur n mince = contrôles de signe par axe, jamais de
   poids ajustés** (Claude : interdiction explicite sous N<40 par axe ;
   IC bootstrap ; la multiplicité 6-axes se facture au dénominateur
   comme 6 regards). Grok veut en plus un seuil chiffré sous lequel la
   calibration reste interne et ne propose rien.
3. **Trois casses muettes à instrumenter dans l'étape 7** (listes
   quasi identiques chez les quatre) :
   - (a) **étanchéité train/test assertée** : `max(ts_calibration) <
     min(ts_jugement)`, scellée par hash — un test bloquant, pas une
     discipline ;
   - (b) **compteur de persistance journalisé immuablement** (dérivé
     des logs — hash du terme, N, signe, dominance — jamais d'un état
     en mémoire) ;
   - (c) **alerte quand un plancher N ne progresse pas** (le silence
     n'est pas une absence de problème) — Grok : visible au dashboard,
     alerte si non atteint après 6 semaines.

## La divergence à arbitrer — la barre de persistance

C'est un seuil qui refuse, donc l'arbitrage de Vincent :

| option | voix | coût chiffré |
|---|---|---|
| **2 lectures lisibles consécutives** (le design soumis) | Claude, ChatGPT (avec taille d'effet minimale ε en plus) | jusqu'à +2 semaines de latence sur un vrai signal (CPO de Claude) ; protection plus faible qu'elle n'en a l'air (lectures corrélées sur données cumulées) |
| **3 lectures OU N ≥ 16 par côté** | Gemini | +1 semaine de latence de plus au pire ; divise le risque de faux positif sur le N le plus mince |
| **Seuil d'effet chiffré** (ex. uplift minimum par axe) | Grok (ses chiffres — 0,3R, IC 1,5 — sont invoqués, pas dérivés) | fixe une barre avant d'avoir vu la distribution ; la régularité connue de Grok est de proposer de voir moins |

## Ce que les voix n'exigent PAS

Pas de retour au calendrier, pas de gel, pas d'alpha-spending formel
(ChatGPT le juge explicitement plus coûteux que le garde « un candidat
à la fois »). Gemini seul le demande (amélioration 3) ; il est
minoritaire et le coût qu'il ignore — la complexité d'un mécanisme que
personne ne saura auditer — est nommé par ChatGPT.

## Verdicts complets

Copie de référence : log du job probe 31934765080. Par voix :

- **Claude (3/5)** : « le design est honnête dans l'intention… trois
  trous non chiffrés » ; lançable après l'invariant P3 vérifiable —
  « sans lui, la frontière recalibrer/reparamétrer n'existe que sur
  parole ». Trois assertions automatiques dans l'étape 7.
- **ChatGPT (4/5)** : invariant P3 formel (règle candidate unique +
  cut + métrique primaire + ε minimal) ; « séquentiel léger » — un
  candidat actif à la fois + cooldown optionnel ; garde-fous CTO
  (asserts de cut partout, fail-closed, artefact hebdo JSON+MD traçant
  N/dominance/signe/persistance/décision).
- **Gemini (3/5)** : persistance à 3 lectures OU N≥16 ; verrou
  d'étanchéité train/test scellé par hash ; dépense d'alpha au
  dénominateur.
- **Grok (2/5)** : journal immuable des lectures avec hash de coupure ;
  seuil chiffré sous lequel la calibration ne propose rien ; planchers
  N visibles au dashboard avec alerte.

## Proposition (écrite APRÈS les réponses)

Câbler le noyau convergé — invariant P3 exécutable (bump ⇒ entrée
registre, fail-closed), un candidat actif à la fois, calibration en
contrôles de signe par axe (pas de poids sous N<40/axe, multiplicité
facturée), les trois assertions dans l'étape 7, remplacement des
critères calendaires par les critères événementiels N-gatés — et
soumettre à Vincent LE point restant : la barre de persistance
(2 lectures / 3 lectures ou N≥16 / seuil d'effet chiffré).
