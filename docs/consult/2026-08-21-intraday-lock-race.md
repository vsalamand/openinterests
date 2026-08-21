# Question au siège CTO — le runner intraday perd son verrou tous les
# jours à 13:02:01, à la seconde près. Quel est le bon correctif ?

**Statut : QUESTION posée avant toute proposition (clause du
2026-08-15). Marqueur de version : intraday-lock-race-v1.**

Vincent, 2026-08-21 : *« On ne laisse pas un produit sans fix pendant
des jours. Trouve une solution. »* Le correctif part aujourd'hui ; ce
round choisit LEQUEL.

## 1. Les faits — tous mesurés sur le VPS (sondes des 19 et 20 août)

1. `data/daily_skips.log` porte trois sauts intraday consécutifs :
   **17, 18 et 19 août, chacun à 13:02:01Z exactement** — soit le cron
   de 13:00:01 plus les 120 secondes de `flock -w 120`. Un échec à la
   seconde près trois jours de suite est un mécanisme déterministe,
   pas une course aléatoire.
2. Le run intraday COMPLET a quand même eu lieu chaque jour, à
   13:42Z / 13:47Z / 13:47Z — via le déclencheur GitHub Actions
   (`intraday.yml`, cron `0 13 * * 1-5`), qui arrive actuellement avec
   ~40 minutes de retard (dérive du scheduler GitHub, visible aussi
   sur `report.yml` : 08:16→08:20 au lieu de 07:45, chaque jour depuis
   le 17). **Aucune perte de données** : `market_history.jsonl` porte
   ses lignes, le scan/cartes/résolutions tournent normalement.
3. Avant le 17 août, les runs intraday partaient à 13:00Z pile
   (11, 12, 14 août) et aucun saut n'était journalisé.
4. Le teneur du verrou est identifié, pas supposé : seuls
   `run-scan.sh` et `run-intraday.sh` touchent `/tmp/oi-intraday.lock`
   (grep exhaustif), et le `fuser` du 19 août montrait
   `run-scan.sh` + `intraday_scan.py` en train de le tenir.
   `run-scan.sh` (cron `*/5`) prend les DEUX verrous runners en
   `flock -n` puis les garde pendant TOUTE la passe python — c'est
   voulu (2026-08-09) : il protège la danse cp/reset/mv des runners.
5. Le cron intraday (`0 13`) est SUR la grille `*/5` du scan : les
   deux partent à la même seconde chaque jour. Si une passe de scan
   dépasse 120 s, le runner meurt systématiquement. L'hypothèse de
   calibrage du 2026-08-16 (« 120 s couvrent n'importe quelle passe de
   scan ») date d'avant SOL/HYPE/ZEC (08-12), les RWA et les familles
   T6/T7/T8 (08-13) — la passe a grossi depuis.
6. Expositions sœurs, même classe : le daily (`30 6` — sur la grille
   `*/5` aussi, un saut journalisé le 16 août à 06:30:01Z) et
   l'eventcheck (`10 0` — sur la grille aussi). Mêmes 120 s.
7. La fragilité qui rend le correctif urgent : aujourd'hui le produit
   ne sort que parce que le déclencheur GitHub dérive de ~40 min et
   retombe ENTRE deux passes de scan. Le jour où GitHub repart à
   l'heure (la dérive n'est pas contractuelle), les deux déclencheurs
   meurent à 13:02 et il n'y a AUCUN run intraday ce jour-là. Le filet
   de sécurité tient par accident.
8. Le panel quotidien a recommandé « purger le fichier verrou » — à
   écarter : le verrou n'est pas orphelin, il est TENU par un scan
   vivant ; le supprimer ne change rien au mécanisme.

## 2. Les directions possibles (aucune n'est un plan)

- **(a) Décaler les crons runners hors de la grille `*/5`**
  (ex. 13:03, 06:33, 00:12) : plus jamais de départ simultané avec une
  passe de scan ; un runner arrivant en milieu de passe n'attend que
  le reliquat. Les lignes s'auto-installent (`CRON_LINE` dans les
  runners), mais `health_check.py` épingle les minutes par regex — à
  mettre à jour dans le même ship, sinon on fabrique un faux rouge.
- **(b) Monter `flock -w 120` à un budget couvrant une passe
  entière** (ex. 300 s) : couvre le pire cas quel que soit
  l'alignement, au prix d'un démarrage retardé d'autant les jours de
  collision, et la course déterministe reste en place.
- **(c) Faire céder le scan** : sauter la passe de scan aux minutes
  des runners, ou ne plus tenir les verrous pendant toute la passe.
  Touche la protection cp/reset/mv que le scan existe à respecter.
- **(d) Ne rien changer aux mécanismes, ajuster l'alarme** : traiter
  le pattern comme bénin puisque le fallback livre. Écarté par le
  fait 7, mais listé pour être réfuté explicitement.

## 3. Les questions

1. **CTO** — Quelle direction (ou combinaison) corrige le mécanisme
   avec la plus petite surface de casse silencieuse nouvelle ? (a)
   seule laisse-t-elle un trou (passe > 3 min ?), faut-il (a)+(b) ?
2. **CTO** — Les expositions sœurs (daily 06:30, eventcheck 00:10)
   se corrigent-elles dans le MÊME ship, ou séparément ?
3. **CTO** — Le déclencheur GitHub (`0 13`, fallback voulu derrière
   `--skip-if-published`) doit-il être décalé aussi (ex. 13:05) pour
   rester un vrai fallback plutôt qu'un second concurrent à la même
   minute quand la dérive du scheduler cessera ?
4. **Tous** — Qu'est-ce que je n'ai pas vu ? Le diagnostic « passe de
   scan > 120 s » est déduit de la signature +120 s exacte ; y a-t-il
   une autre lecture des mêmes faits ?
