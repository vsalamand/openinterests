# Livraison — le process en une page

*Remise à plat du 2026-11-26 (Vincent : « Je veux qu'on remette à plat les process pour passer ce cap »). Ce fichier
est l'autorité du process ; il tient en une page. Une règle qui compte devient **un mécanisme qui refuse** (script, CI,
hook) ou **une étape d'un skill de phase** (`cadrage`, `livraison`, `qualite`, sous `.claude/skills/`), chargé au
moment où la phase commence. Une règle qui n'est ni l'un ni l'autre n'est pas ajoutée ici. Le texte de 607 lignes qu'il
remplace se lit par `git log -p docs/LIVRAISON.md`.*

**Le principe.** La preuve est proportionnée au risque du changement. Une protection coûte moins que le sinistre
qu'elle évite. Aucun mécanisme n'est conservé parce qu'il existe déjà, aucun n'est ajouté sans dire l'incident qu'il
évite.

## Trois niveaux de risque

| niveau | exemples | preuve avant merge | avant usage réel |
|---|---|---|---|
| **sans capital** | outillage, documents, pages sans ordre, tests | un test qui échoue sans le changement ; la CI verte ; la PR en trois points | rien de plus |
| **testnet** | ce que Testnet exécute | idem, plus les mutations ciblées du défaut tuées — `scripts/mutate_execution.py --check` vérifie seulement leurs ancres ; ce sont les verdicts d'une exécution (chaque mutation « tuée » dans son rapport) qui l'attestent | GO de Vincent (skill `checkpoint`) |
| **capital réel** | ordres, protections, clé, signature, Mainnet, isolation des comptes | idem, plus la revue adverse Codex obtenue | GO explicite de Vincent nommant le commit ; la campagne complète de mutations seulement quand il la demande (Vincent, 2026-11-25 : « Non pas la campagne complète ça sert à rien ») |

**Ce qui ne s'accélère jamais** : une protection de clé, de capital, de Mainnet ou de position ne se relâche pas pour
gagner du temps. Mainnet exige son consentement explicite dans le code ; la clé d'agent n'est jamais la clé maître.
Retirer une de ces protections d'un test est un arrêt.

## Ce que vaut une preuve

Le contre-cas exact, pas un test voisin ; un test qui échoue sans la correction ; le résultat relu (carnet de
l'exchange, état enregistré, écran), jamais l'appel lancé ; chaque garantie annoncée (« jamais », « toujours »)
confrontée aux échecs, aux opérations partielles et aux changements d'état pendant l'action (skill
`verification-contradictoire`) ; les conclusions ne disent pas plus que les preuves.

## Les trois phases

| phase | quand | skill | ce qu'il garantit |
|---|---|---|---|
| **Cadrage** | avant de proposer un plan, un mandat, une règle, une architecture, ou de demander une décision | `cadrage` | besoin dans les mots de l'utilisateur, existant lu, recherche sourcée, approche retenue, revue Codex du cadrage, une seule présentation |
| **Livraison** | de la branche au produit servi, et à la clôture d'un chantier | `livraison` | un lot = une intégration, PR en trois points, ratification puis fusion le jour même, déploiement, produit servi relu, DORA |
| **Qualité** | pendant la construction, avant de présenter | `qualite` | les contrôles que le changement appelle : tests, Codex, adverse, sécurité, écrans, revue marketing d'une page publique |

Un hook sur chaque message de Vincent (`scripts/phase_hint.py`) nomme la phase et son skill — **un essai** : mesuré au
chargement en session neuve (5 sur 5, dont trois répétitions d'un même cas, 2026-11-26), pas encore en cours de
session ; le hook de démarrage
(`scripts/session_rules.py`) donne l'état du jour. Les skills existants (`revue-produit-ux`, `verification-contradictoire`,
`capture-ecrans`, `deployer-testnet`, `dora`, `checkpoint`) sont des étapes de ces trois-là.

## La chaîne de qualité

Codex tient la revue indépendante, lancé par `scripts/codex_review.py` (`framing`, `code`, `adversarial`) — les
commandes du plugin sont réservées à l'humain ; **seule une sortie obtenue (code 0) compte**, un échec se dit et se
remplace par un agent à contexte neuf nommé comme tel. Codex relit, Claude reproduit chaque constat et corrige. Une
passe de revue de plus seulement si elle peut changer ce que l'utilisateur obtient ou risque ; deux passes sans
changement pour lui : s'arrêter et mesurer. La note juge la solution pour l'utilisateur, jamais le document. Le détail,
étape par étape : skill `qualite`.

## Merger

Une PR se merge seule, par `scripts/merge_when_green.sh <n>` (chemin absolu), quand : la CI est verte sur sa tête
finale ; elle n'est ni brouillon, ni sous `stop` ou `checkpoint` (le script le lit lui-même, au départ et juste avant
de fusionner, quelle que soit la CI) ; sa description dit ce qui a été vérifié (`scripts/pr_says.py`, jugé par le
script sur la tête fusionnée) ; la dernière preuve complète de la tête de `main` (planifiée, ou lancée sans SHA ; la preuve d'un commit plus ancien, pour Mainnet, ne compte pas) est verte et a moins de 36 heures (sinon : la PR qui la répare,
`--repairs-night "<raison>"`, ou une preuve de remplacement, `gh workflow run browser-nightly.yml --ref main`) ; son
merge n'exécute aucune action externe ; elle ne touche aucune exclusion ci-dessous. Plusieurs PR prêtes ensemble : une PR d'intégration, une CI, un merge (le script
refuse une PR seule tant qu'une autre est prête). Sinon : livrer, donner la tête exacte, attendre la ratification de
Vincent (« Je ratifie #<n> à <tête> »), **puis fusionner le jour même** — une PR ratifiée encore ouverte est dite à
chaque démarrage de session.

**L'agent intègre jusqu'au résultat livré** : il ne propose jamais à Vincent de merger ; une permission refusée ne
transfère pas le geste à Vincent ; aucune permission de trading, de Mainnet ou de déploiement Mainnet n'en découle.

**Ce qu'un merge autonome ne touche jamais** : `docs/CONTRAT-CAPITAL.md` ; `.github/workflows/` ; `deploy/` (sauf
`deploy/run-qa.sh`) ; `.claude/skills/checkpoint/` ; `.claude/settings.json` ; ce fichier ; `CLAUDE.md` ; tout chemin
qui nomme un secret (`.env`, `secret`, `credential`, `.pem`, `.key`) ; les références validées par Vincent
(`tests/fixtures/momentum/ux/`, `tests/fixtures/momentum/web/`, `tests/fixtures/strategies/`, `tests/fixtures/ux/`) et
`tests/test_ux_coverage.py`.

**Déployer** : Testnet, tout commit de `main`, en autonomie (skill `deployer-testnet`) ; Mainnet, seulement sur un GO
de Vincent qui nomme le commit, et après la preuve complète de ce commit : `python3 scripts/full_suite_green.py <sha>`
sort 0, sinon la lancer (`gh workflow run browser-nightly.yml --ref main -f sha=<sha>`) ; sa fiche (`--record`) déposée
sur la machine, que `deploy/mainnet-env.sh` exige (`tests.yml` lancé à la main ne prouve pas un commit).

## Ce qui reste protégé par empreinte

Le **contrat de capital**, `docs/CONTRAT-CAPITAL.md` (révision R7, ratifiée par Vincent : pour chaque utilisateur, la
clé d'agent née et gardée dans son navigateur, le consentement Mainnet, chaque ordre décidé, confirmé et signé par
l'utilisateur, aucun automatisme ; le dépôt et le retrait ses gestes ; les paramètres économiques à son Profil, sans
aucun montant). Son empreinte en vigueur :

```
sha256 ef59386ec686309170047b62df0fd9d681ab81ccf6efa5a647914836cd7ae3ad
```

Toute modification est une révision hashée décidée par Vincent.

## Décider et avancer

- **Comparer avant un travail important** : résultat utile, temps jusqu'à la livraison, coût, complexité ajoutée,
  garanties conservées ; réutiliser, et prendre la correction la plus simple qui résout réellement le problème.
- **Vérifier vite l'hypothèse** qui pourrait invalider un gros chantier, avant de le construire.
- **Choisir soi-même, annoncer, avancer** : une ligne « Approche retenue : …, parce que … », puis l'exécution. Jamais un
  menu d'options.
- **Solliciter Vincent seulement** pour le périmètre, le risque, le contrat, le budget ou un geste humain réservé ; une
  correction ordinaire n'attend jamais son accord.
- **Un test réel se prépare** : chaque geste demandé à un humain a d'abord été joué par l'agent ; un cas technique se
  provoque par un test, jamais par une manipulation demandée à Vincent.
- **Une seule présentation consolidée** à la livraison.

## Avant de présenter à Vincent — la liste

Toute demande de décision, de validation ou de ratification — page publiée, chat, PR — dit ces neuf points. Une page
publiée les porte dans un encadré « Ce que j'ai vérifié » (`id="oi-checklist"`, une ligne `data-check="<clé>"` par
point) ; le hook de publication (`scripts/presentation_check.py`) refuse une page qui demande une décision sans lui.

<!-- checklist -->
- `besoin` — le besoin de l'utilisateur dans ses mots et ce que l'écran lui demande, l'écart en une ligne (skill `revue-produit-ux`, §0 bis).
- `sources` — pour chaque option soumise : les produits de référence et sources primaires consultés, avec leurs liens, ce qu'ils établissent et ce qui reste une inférence ; sinon pourquoi aucune recherche n'était nécessaire (« Rechercher avant de proposer », skill `cadrage`, §3).
- `recommandation` — une recommandation par décision, jamais des options nues ; ce qui n'est pas réservé à Vincent est tranché, pas demandé.
- `ecrans` — les écrans regardés à 400 et 1 280 px, menus ouverts, contre leur référence validée ; avant toute question de validation, `python3 scripts/local_tests.py --references` a joué toutes les références épinglées et chaque page qu'il liste comme différente figure dans la demande.
- `servi` — le produit servi relu en lecture seule après déploiement, ou ce qui reste à relire et quand.
- `preuves` — les tests qui échouent sans le changement, les mesures avec leur nombre, ce qui n'a pas été observé (« Ce que vaut une preuve »).
- `revue` — la revue indépendante de la page elle-même et du code : outil, tête, issue, sort des constats ; pour une page publique, la revue produit et la revue marketing, avec leurs notes (skill `qualite`).
- `mots` — seuls ses mots nomment une validation ; le retour d'un relecteur, même transmis par lui, n'est pas sa décision.
- `limites` — les limites dites ; une échéance d'affichage distinguée des contrôles serveur qui valident l'exécution.
<!-- /checklist -->

## Ce qui se déclenche seul

| quand | mécanisme | ce qu'il empêche |
|---|---|---|
| chaque session, après chaque résumé | `scripts/session_rules.py` (hook de démarrage) | des règles périmées ; ignorer le dernier parcours du produit servi, la dépense GitHub Actions, une PR ratifiée restée ouverte |
| chaque message de Vincent | `scripts/phase_hint.py` (hook de message) | une phase menée sans son skill |
| chaque merge | `scripts/merge_when_green.sh` → `scripts/pr_says.py` (sans job facturé) | une PR sans **Result.**, **Risk.**, **Proof.** ; **Review.** pour du code ; **Journeys.** pour ce qu'un utilisateur voit ; **Marketing review.** pour une page publique |
| chaque demande de CI | `tests.yml` (seul déclencheur : la PR passée prête), `scripts/ci_ask.sh <n>` | une suite à chaque poussée, payée par un brouillon ou deux fois pour une tête ; un check sauté pris pour vert |
| chaque PR, chaque nuit, chaque mois | `scripts/ci_select.py`, `tests/test_ci_budget.py`, `scripts/actions_minutes.py budget` | **une PR paie les tests que son changement concerne** (une règle sur un graphe de dépendances, plus le noyau du capital ; un chemin que rien ne place paie tout), s'arrête au premier échec, ses parcours seulement après des tests verts ; **la preuve complète chaque nuit sur `main`** (`browser-nightly.yml`) ; un retour de la CI à l'ancienne forme fait échouer la CI ; le compteur observe et explique (3 000 minutes réparties jour par jour, « INDETERMINATE » sur une lecture incomplète, « COST DRIFT » au-delà de 20 minutes pour une PR) ; le budget GitHub alerte à 75 et 90 %, sans arrêt (Vincent, 2026-11-26) |
| chaque merge | `scripts/merge_when_green.sh` | un merge hors CI verte ; une PR brouillon, sous `stop` ou `checkpoint` ; `main` sans preuve verte fraîche ; une PR seule quand un lot est prêt, une branche en retard |
| chaque installation Mainnet | `deploy/mainnet-env.sh` (`proof_holds`), `scripts/full_suite_green.py` | un commit installé sans la fiche de sa preuve complète ; une mise à jour qui arrête la version servie avant d'avoir tout lu |
| chaque commande de test sur le Mac | `scripts/local_tests_guard.py` | une suite entière ou plusieurs processus ici (la suite entière et les parcours tournent en CI) |
| chaque déploiement Testnet | `scripts/deploy_testnet.sh` → `scripts/journey_check.py` | un produit servi non parcouru à 400 et 1 280 px |
| chaque page publiée | `scripts/presentation_check.py` | une demande de décision sans « Ce que j'ai vérifié » |
| chaque PR qui touche une page validée | références épinglées (`tests/fixtures/`), `scripts/name_validation.py` | un changement visible sans les mots de Vincent |

## DORA

Le standard permanent de performance technique (Vincent, 2026-09-21) : **Change Lead Time** (KPI principal, du premier
commit au merge, puis au déploiement), **Deployment Frequency**, **Change Fail Rate**, **Failed Deployment Recovery
Time**, **Deployment Rework Rate**. Cibles sans capital : médiane sous une heure, 90e percentile sous quatre heures ;
capital réel : livraison en moins d'une journée ouvrée après les autorisations, rétablissement en moins d'une heure.
Cinq lignes par semaine et à chaque clôture de chantier dans `docs/PILOTAGE.md`, par le skill `dora`
(`scripts/dora_week.py`) ; une métrique incalculable s'écrit « inconnue ». Une dégradation fait corriger le process,
jamais affaiblir une protection ; chaque changement de process dit le chiffre qui le jugera.

## Où vit le travail, et rapporter

GitHub porte tout travail durable ; un seul clone visible (`~/Claude/openinterests`), worktrees cachés, retirés après
merge relu. Ce qui quitte `main` se garde par un tag vérifié et `docs/BRIQUES.md`. La CI tourne sur doublures
(`docs/CI-LIMITS.md`) : aucun testnet, aucune clé, aucun capital sans le GO de Vincent. Le rapport commence par le
résultat, en français ; une date se vérifie avec `date -u` avant d'être écrite.
