# Ce que la CI ne prouve jamais

Adopté le 2026-08-15 (arbitré par Vincent), réécrit le 2026-09-21 avec la
réforme du modèle opérationnel. Les validations ordinaires sont locales et reposent sur des doublures. Un vert CI qui se ferait passer pour une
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

## Quand GitHub Actions intervient

Une PR ordinaire a une preuve locale ciblée et une revue indépendante liées aux SHA de tête et de base.
`tests.yml` reste un diagnostic manuel. `browser-nightly.yml` s’exécute à la demande sur le SHA fusionné d’une
livraison Mainnet de la voie capital, et chaque jour à 03:00 UTC sur la tête de `main` pour les livraisons de la voie
rapide ; il produit la fiche vérifiée par `scripts/full_suite_green.py`. La sauvegarde tourne à sa
cadence quotidienne. Voir le [mode opératoire](ci-pilote.md).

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
| le code passe ses tests sur doublures | preuve locale et, pour Mainnet, preuve complète |
| le SDK réel a la forme que le code suppose | l'étape SDK de `tests.yml` |
| Hyperliquid répond comme documenté | une campagne testnet, sous GO et checkpoint |
| le code tourne sur le VPS | `deploy/update.sh`, à la main, et le journal du run |
| les mutations sont tuées sur un SHA | `docs/machine/MUTATION-EXECUTION.json`, produit à un gate de capital |

## Les workflows legacy

Les workflows du produit éditorial mort vivent au tag `legacy-v4-2026-09-21`
(`git show 2efad1c5:docs/LIVRAISON.md`, « Le legacy », historique). Restent : `tests`, `qa`, `runner`,
`backup`, `envsync`.
