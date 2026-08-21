# Réponses — 2026-08-21-intraday-lock-race.md

Lentille : comex multi-IA, **4 voix sur 4**. Marqueur du contexte :
intraday-lock-race-v1. Notes : gemini 4/5, grok 3/5, claude et chatgpt
sans note chiffrée.

**Provenance** : run GitHub Actions `32518329106` (probe, tir du
2026-08-21T19:24Z) ; la sortie brute datée est conservée sur le VPS
dans `data/consult/2026-08-21-intraday-lock-race-20260821T19*.out`
(non suivi par git, survit aux hard-reset). Le run est sorti en
`exit 1` alors que les quatre voix avaient répondu : le contrôle de
substance de `consult_probe.sh` découpe les voix sur `^## `, et la
voix ChatGPT structurait sa réponse en sous-sections `## CEO`,
`## CPO`… — chaque sous-section a été comptée comme une « voix » de
moins de 300 caractères. Faux négatif du canal, pas un siège muet ;
défaut de canal à corriger séparément (le découpage doit reconnaître
les seules têtes de voix émises par `consult.py`).

## Convergence des quatre voix

Unanime, sans dissension sur le fond :

1. **(a) + (b) combinés** — décaler les crons runners HORS de la
   grille `*/5` du scan (intraday **13:03**, daily **06:33**,
   eventcheck **00:12**) ET monter `flock -w` de 120 à **300 s**.
   Le CTO (voix claude) : « (a) seul laisse un trou si une passe de
   scan gonfle et déborde la minute décalée ; (b) seul conserve la
   collision déterministe et reporte juste l'échec possible. »
2. **Expositions sœurs dans le MÊME ship** (daily, eventcheck) —
   « même classe de panne, mêmes patterns, sinon vous gardez une bombe
   avec la même signature +120 s » — et la regex de `health_check.py`
   mise à jour dans le même commit pour ne pas fabriquer de faux
   rouge.
3. **Décaler le cron GitHub aussi** (13:05-13:07 selon les voix) pour
   qu'il redevienne un vrai fallback derrière `--skip-if-published`
   et non un concurrent à la même minute quand la dérive du scheduler
   cessera. Ne pas compter sur `--skip-if-published` comme mutex.
4. **Lecture alternative écartée par le CTO** : un saut NTP ou une
   rotation de /tmp — « la signature "exactement +120 s" et `fuser`
   montrant un scan vivant rendent ça très improbable. C'est bien un
   timeout d'attente sur verrou. »
5. **Observabilité** (claude, grok) : journaliser la durée d'attente
   réelle du verrou, seule mesure qui recalibrera le budget de 300 s.
6. La recommandation du panel quotidien (« purger le fichier
   verrou ») est confirmée à écarter (Risk, grok) : « le verrou est
   tenu légitimement, pas orphelin ; supprimer le fichier masquerait
   le vrai problème. »

Propositions écartées à ce stade : un verrou de publication
« singleflight » séparé (voix claude) — sans objet tant que le shadow
mute les envois et que `--skip-if-published` couvre le cas nominal ;
un budget à 420 s (même voix, si des passes > 4 min existaient) — la
durée d'attente désormais journalisée dira si 300 s se recalibre.

## Câblage (même jour, PR de l'incident)

Décalages : `run-intraday.sh` CRON_LINE → `3 13`, `run-daily.sh` et
`vps-setup.sh` → `33 6`, `intraday.yml` → `7 13`, `eventcheck.yml` →
`12 0`. Budget : `flock -w 300` dans les trois runners, durée
d'attente > 2 s journalisée dans `data/daily_skips.log`
(`*-lock: waited Ns`). Invariants suivis dans le même commit :
`health_check.py` (regex `^33 6`, motif `flock -w 300 9`),
`tests/test_hlflow_effect.py`, `tests/test_runner_reexec.py`.
