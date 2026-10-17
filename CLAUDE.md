# OpenInterests — mémoire projet

Des **spécialistes de trading sur Hyperliquid** qui surveillent, proposent
et expliquent ; l'utilisateur décide (cap : [`docs/PILOTAGE.md`](docs/PILOTAGE.md)).
Un lecteur : Vincent.
**Répondre en français ; code, commits et docs techniques en anglais.**
Le VPS UE exécute la production ; ce repo est tout le système.

**Pilotage — lire d'abord [`docs/PILOTAGE.md`](docs/PILOTAGE.md)** (règle
Vincent 2026-09-01) : le point unique « où/pourquoi/ensuite/qui », à
rafraîchir à chaque changement de phase, et dont le format en 5 points ouvre
chaque nouvelle conversation et chaque décision importante. Vincent ne
transporte plus le contexte : les passages Claude ↔ ChatGPT passent par les
artefacts et la boucle de revue, bornés à une décision par échange.

**Pour se situer :** [`README.md`](README.md) · état courant →
[`docs/PILOTAGE.md`](docs/PILOTAGE.md), seul à le porter
([`docs/ETAT.md`](docs/ETAT.md) est la photographie historique du
31 août 2026) · carte de `docs/` →
[`docs/README.md`](docs/README.md) · lecture de la spec →
[`docs/GUIDE.md`](docs/GUIDE.md)

---

## 1. La source de vérité — ne pas se tromper de spécification

> **`docs/ROADMAP-V5.2.md`** (gelée, sha256 dans `docs/v5/FREEZE.json`) **et le
> registre `docs/PREREGISTRATIONS.jsonl` sont les SEULES sources décisionnelles
> actives.** Rien d'autre.

| Chemin | Statut | Règle |
|---|---|---|
| `docs/ROADMAP-V5.2.md` | 🟢 spec active, gelée | Fait foi. Ne se modifie pas |
| `docs/PREREGISTRATIONS.jsonl` | 🟢 registre append-only | Une hypothèse non enregistrée n'existe pas |
| `docs/EXPERIMENT-2-PROPOSAL.md` | 🟢 protocole en cours, gelé | |
| `docs/CONTRAT-CAPITAL.md` | 🟢 contrat de capital, gelé | Ex-§2bis de Machine V2 : clé d'agent jamais maîtresse, consentement mainnet explicite, `B_acc ≤ 50 $`. Toute modification = révision hashée décidée par Vincent |
| `docs/MACHINE-V2.md` | 🟢 conception vivante (depuis 2026-09-21) | Se modifie par PR ordinaire, datée dans son journal des révisions ; n'est plus gelée par hash |
| `docs/ROADMAP-V5.md`, `V5.1.md` | 🔒 immobiles | Restent dans `docs/` **uniquement** parce que `FREEZE.json` épingle leurs hashes à ces chemins — trace d'audit des deux revues destructives, **pas des specs** |
| `docs/archive/` | ⚫ histoire | **Jamais décisionnelle, jamais un argument** |

**Époque révolue.** Tout document parlant de briefs, cartes, panel, comex,
harvest X, confluence, veto, Binance spot = roadmaps v1 → v4. **Le produit
éditorial est mort ; la machine de recherche d'edge aussi (2026-09-24) :
l'objectif est de déléguer la veille, jamais la décision.**

**Invariant 10/19.** Un protocole gelé ne se modifie **jamais** pour faire
passer un critère. Toute révision est une nouvelle version hashée qui
**invalide les résultats antérieurs**. Il protège des résultats contre la
réoptimisation ; il ne s'applique plus aux sections d'ingénierie de Machine
V2, qui n'ont pas de résultat à protéger (décision Vincent 2026-09-21).

---

## 2. Ce qui est sur `main`, et où vit le legacy

```
✅ SUR MAIN — le produit
   src/openinterests/research/machine/   noyau d'exécution, sonde, canary, approbation (Machine V2)
   src/openinterests/research/exp1/      moteur de recherche, autonome, zéro import legacy
   research/prereg.py                    registre append-only
   src/openinterests/notify/telegram.py  envoi Telegram
   scripts/archive_hl.py                 archive HL (cron arrêté le 2026-09-18, décision Vincent)
   data/hl/                              l'archive (committée)
   analysis/qa.py, deploy/run-qa.sh      contrôle qualité par modèle, à la demande
   deploy/update.sh                      mise à jour du VPS (runner auto-hébergé retiré le 2026-10-15)
   scripts/mutate_execution.py, devbox/  campagne de mutations (gates de capital), machine éphémère

🏷 AU TAG legacy-v4-2026-09-21 — le produit éditorial v4 et ses collecteurs
   cards, intraday, renderers, data/adapters, analysis/*, runners et crons VPS,
   surveillance v4 (watchdog, health_check, smoke), leurs tests et workflows.
   Retirés de main et de la CI le 2026-09-21 (décision Vincent) ; lisibles par
   `git show legacy-v4-2026-09-21:<chemin>`, restaurables par `git checkout`.
```

**Patrimoine technique — [`docs/BRIQUES.md`](docs/BRIQUES.md) fait foi**
(règle de conservation, Vincent 2026-08-31) : l'abandon d'un produit ou d'une
stratégie ne décide pas du sort de ses composants — ils sont conservés par
git, au tag, pas par leur présence sur `main`. Consulter le registre AVANT
toute reconstruction ou achat ; protection effective par
`tests/test_briques_registry.py` (un chemin enregistré doit être sur `main`
ou servi au tag). Les connecteurs Binance/Deribit, CVD, volume profile,
métriques options, assemblage et collecteurs HL restent des CAPACITÉS du
projet, récupérables en une commande.

Les docs de l'époque v4 (RULESET, INTRADAY-*, LEXICON, SHADOW-CARDS,
consult/, exemplars/…) restent dans `docs/` : jamais décisionnelles.

---

## 3. Le code actif, en détail

| Composant | Ce qu'il fait | Ce qu'il faut savoir |
|---|---|---|
| `src/…/research/exp1/` | Le moteur | Univers point-in-time hebdo (top-25, profondeur **1d, jamais 4h**) · signaux figés · **résolution unique** (`engine.resolve_trade`) · 3 modèles de fill × 2 modèles de stop, **le pire décide** · bootstrap stationnaire · recensement C1 sans `R` · `run.evaluate()` écrit le registre de regards **AVANT** de toucher une issue |
| `scripts/archive_hl.py` | L'archive (étape A) | Append-only gz des fenêtres glissantes HL. 4h ≈ 5 000 bougies = 833 j · 5m = 17 j (inutilisable en recherche) · funding backfillé depuis 2023-05 · snapshot forward. **~1 060 bougies 4h meurent par jour sans ce cron** — cron VPS quotidien à déployer (dette) |
| `data/hl/` | L'archive elle-même | **Committée** : c'est l'assurance contre une purge amont. Les délistés servent encore leur historique (vérifié 10/10) |
| `tests/test_exp1_golden.py` | Le jeu doré | Écrit **avant** le moteur, dérivé à la main. Un désaccord résolu : la MAIN avait tort (mécanisme R-07) |

---

## 4. Environnement

| | |
|---|---|
| **Python de ce Mac** | 3.9 → des échecs legacy pré-existants (syntaxe `X \| None` au runtime ; la suite est écrite pour le Python du VPS). Les tests exp1 passent en 3.9. **Ne pas « corriger » ces échecs ici** |
| **Campagnes de mutations** | Jamais sur le Mac : machine de développement éphémère → [`docs/DEVBOX.md`](docs/DEVBOX.md). Lancées aux gates de capital seulement ; la suite rapide, elle, tourne partout |
| **GitHub Actions** | `tests.yml` se déclenche sur la PR, trois voies (documents, rapide, historique) ; un job qui échoue en quelques secondes sans étape ni journal : lire l'annotation du job (plafond de dépense), pas le diff |
| **Frais HL** (vérifiés 2026-08-31) | taker **0,045 %** · maker **0,015 %** · funding horaire |
| **Bougies HL** | `v` = unités de base ; `v × close` n'est qu'une estimation du volume en dollars (écart mesuré −3,5 % à +6,7 % sur un jour, 2026-09-29) : bornes exactes par bougies intrajournalières → mandat Momentum Breakout Swing §3bis |

---

## 5. Discipline

**La chaîne de preuve — sans exception :**

```
affirmation  →  observable  →  preuve  →  horodatage
```

- **Tout bug corrigé devient un test AVANT d'être corrigé.**
- **Un mauvais résultat économique est un résultat** — jamais une raison de modifier le protocole.
- Une position par `(coin, hypothèse)`.
- **`UNKNOWN` n'est jamais `FLAT`.**
- La clé d'exécution n'est jamais la clé maître.
- **Aucun code sans son nom** dans un texte qu'un humain lit : chaque
  étiquette (« R9 », « L4a-1 », une lettre inventée en séance) donne le nom
  compréhensible de ce qu'elle désigne à sa première occurrence.
- **Écrans** : toute livraison de maquettes ou d'écrans réels destinés à
  validation porte sa revue de product designer, nommée auto-revue quand on
  les a construits (décision Vincent 2026-10-17) — règle dans
  [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Revue de product designer ».
- **Où vit le travail** : GitHub pour tout ce qui dure, un seul clone visible
  (`~/Claude/openinterests`), worktrees cachés et retirés après merge —
  règle dans [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Où vit le travail ».
- **DORA est le standard permanent de performance technique** (décision
  Vincent 2026-09-21) : Change Lead Time (KPI principal), Deployment
  Frequency, Change Fail Rate, Failed Deployment Recovery Time, Deployment
  Rework Rate — définitions, cibles et sources dans
  [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « DORA ». Aucun chantier ne
  crée de régime de livraison séparé sans décision explicite de Vincent.

---

## 6. Livrer — l'autorité

> **[`docs/LIVRAISON.md`](docs/LIVRAISON.md) est la source autoritative du
> système de livraison** (réforme du modèle opérationnel, décision Vincent
> 2026-09-21) : trois niveaux de risque et leur preuve, le chemin ordinaire,
> ce qui reste gelé, les règles de merge, le standard DORA. **Une seule
> autorité, pas deux.**

**Le principe** : la preuve est proportionnée au risque économique. Une
protection coûte moins que le sinistre qu'elle évite. La certification
exhaustive (campagne complète de mutations, revue indépendante) se place aux
**gates de capital**, jamais à chaque PR. Aucun mécanisme n'est conservé
parce qu'il existe déjà, et aucun nouveau gate, registre, manifeste ou
processus ne s'ajoute.

```
branche → commits → PR (résultat · risque · preuve) → CI verte (< 5 min visées) → merge
```

- **Sans capital** : les tests qui tombent sans le changement, la voie CI
  qui s'applique, une description de PR en trois points. Ni brief, ni
  marqueur, ni clôture mécanique, ni artefact de mutations frais.
- **Testnet** : idem, plus les mutations ciblées du défaut tuées et le SHA
  exact poussé. Aucune campagne exhaustive, aucune revue indépendante ;
  le GO de Vincent et le Skill `checkpoint` restent la seule porte.
- **Capital réel** : une campagne complète de mutations sur le SHA
  candidat, la revue indépendante, le GO explicite de Vincent.

**Merge** : une PR se merge seule quand sa CI est verte, qu'aucune
étiquette `stop` n'est posée, que son merge n'exécute aucune action externe
et qu'elle ne touche aucune exclusion de `docs/LIVRAISON.md`, « Merger » ;
sinon, livrer, rapporter la tête exacte, attendre la ratification unique de
Vincent, puis merger mécaniquement. **Aucun testnet, aucune clé, aucun
capital sans un GO explicite de Vincent** — le Skill `checkpoint` est le
seul Skill de livraison, et il ne se charge jamais seul.
