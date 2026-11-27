# Ce que la CI ne prouve jamais

Adopté le 2026-08-15 (arbitré par Vincent), réécrit le 2026-09-21 avec la
réforme du modèle opérationnel. Le workflow `tests.yml` tourne sur chaque
PR — **tout sur doublures**. Un vert CI qui se ferait passer pour une
preuve de production est le défaut « green-by-absence », déjà payé. Ce
fichier fixe la frontière pour qu'elle ne glisse pas. Les règles de
livraison sont dans `CLAUDE.md` et le skill `livraison` ; ce fichier dit ce que la CI fait
et ne fait pas. Son histoire (marqueur `deploy/.qa`, contrôle de cadrage,
carte des dépendances historiques, décision de rendu) se lit par
`git log -p docs/CI-LIMITS.md`.

## Le vert `tests.yml` n'atteste JAMAIS :

- **l'accès aux marchés en live** — Hyperliquid géo-bloque les runners
  GitHub ; aucun appel réseau ne part de la CI, et la suite scelle
  `urllib.request.urlopen` pour toute la population de tests ;
- **la forme réelle des données live** — les fixtures figent des formes
  d'hier ;
- **la latence ni la compatibilité temps réel des API** ;
- **que le VPS exécute quoi que ce soit** — un service arrêté laisse la CI
  verte ;
- **que Telegram livre** — l'envoi est une doublure dans les tests ;
- **que le code jugé est celui qui tourne sur le VPS** — c'est
  `deploy/update.sh`, à la main, qui l'y met.

## Comment la CI se déclenche, et ce que chaque voie paie

`tests.yml` se déclenche quand une PR passe prête (`ready_for_review`), et à
la main (`workflow_dispatch`). Une poussée ne déclenche rien : la tête nouvelle
n'a pas de check `tests` tant que la CI n'est pas demandée
(`scripts/ci_ask.sh <n>`, une exécution par tête ; `merge_when_green.sh`
demande sur la tête finale). Une PR paie les tests que son changement concerne
(`scripts/ci_select.py`) ; la preuve complète d'un commit est
`browser-nightly.yml` (`scripts/full_suite_green.py`), exigée avant Mainnet.

Deux voies, décidées sur les chemins du diff, sans manifeste :

| voie | quand | ce qui tourne |
|---|---|---|
| documents | chaque chemin est sous `docs/`, `memory/` ou un `.md` à la racine | rien ; le check est vert |
| rapide | tout le reste | `pytest tests -m "not sdk_contract and not render"`, puis le contrat de forme du SDK |

Mesuré le 2026-09-21 : voie rapide 2 min 38 sur le dépôt sans legacy
(3 min 16 avec), contrat SDK une seconde. La validation historique (14 à 16
minutes, l'archive rejouée par le moteur de recherche) est partie avec ce
moteur le 2026-11-09 (décision Vincent) ; le plafond du job, 35 minutes,
reste une marge.

**Le contrat de forme du SDK** : seize tests nommés, jamais découverts par
marqueur, qui construisent le vrai `hyperliquid.exchange.Exchange` hors
réseau dans l'environnement de `deploy/probe-requirements.txt`. Ils disent
d'où vient l'adresse de l'agent et comment un ordre, une sortie reduce-only,
une annulation et un retrait sont traduits. Un import absent les fait
échouer ; un skip est un échec.

**Les tests de rendu** (`render`) sont toujours désélectionnés par la voie
rapide : le produit éditorial qui les motivait est mort. Lancés à la main,
un skip reste un échec.

## Le contrôle qualité par modèle — un outil à la demande

`qa.yml` se lance à la main sur une branche et un SHA exact. Il tourne sur
le runner auto-hébergé du VPS (la clé du modèle n'existe que là), en
lecture seule, dans un worktree jetable sous `/tmp` (`deploy/run-qa.sh`).
Il rend `0` PASS, `1` BLOCK, `2` INCOMPLET dans le journal du run ; un
BLOCK est un avis à lire, pas une barrière de merge, et il n'attend aucun
autre check. Ce runner exécute le workflow de la branche lancée ; il ne
checkout pas et n'exécute pas les sources Python candidates. Risque
résiduel accepté : dépôt privé, écrivains de confiance.

## Qui répond de quoi

| fait | qui l'atteste |
|---|---|
| le code passe ses tests sur doublures | `tests.yml` |
| le SDK réel a la forme que le code suppose | l'étape SDK de `tests.yml` |
| Hyperliquid répond comme documenté | une campagne testnet, sous GO et checkpoint |
| le code tourne sur le VPS | `deploy/update.sh`, à la main, et le journal du run |
| les mutations sont tuées sur un SHA | `docs/machine/MUTATION-EXECUTION.json`, produit à un gate de capital |

## Les workflows legacy

Les workflows du produit éditorial mort vivent au tag `legacy-v4-2026-09-21`
(`git show 2efad1c5:docs/LIVRAISON.md`, « Le legacy », historique). Restent : `tests`, `qa`, `runner`,
`backup`, `envsync`.
