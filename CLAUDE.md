# OpenInterests — mémoire projet

Machine de trading **directionnel Hyperliquid**. Un lecteur : Vincent.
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
| `docs/ROADMAP-V5.md`, `V5.1.md` | 🔒 immobiles | Restent dans `docs/` **uniquement** parce que `FREEZE.json` épingle leurs hashes à ces chemins — trace d'audit des deux revues destructives, **pas des specs** |
| `docs/archive/` | ⚫ histoire | **Jamais décisionnelle, jamais un argument** |

**Époque révolue.** Tout document parlant de briefs, cartes, panel, comex,
harvest X, confluence, veto, Binance spot = roadmaps v1 → v4. **Le produit
éditorial est mort ; l'objectif est un bot directionnel HL.**

**Invariant 10/19.** Le protocole gelé ne se modifie **jamais** pour faire
passer un critère. Toute révision est une nouvelle version hashée qui
**invalide les résultats antérieurs**.

---

## 2. Actif contre quarantaine

```
✅ ACTIF — utilisable pour V5.2+
   src/openinterests/research/exp1/   moteur de recherche, autonome, zéro import legacy
   research/prereg.py                 registre append-only
   scripts/archive_hl.py              archive HL (étape A)
   data/hl/                           l'archive (committée)
   tests/test_exp1_golden.py          le jeu doré
   deploy/watchdog.py, health_check, smoke    surveillance VPS

⛔ QUARANTAINE — pipeline v4, encore exécuté par les crons du VPS
   tout le reste de src/ · analysis/ · la plupart de deploy/
   et leurs docs (RULESET, INTRADAY-*, LEXICON, SHADOW-CARDS, consult/, exemplars/…)
```

**Patrimoine technique — [`docs/BRIQUES.md`](docs/BRIQUES.md) fait foi**
(règle de conservation, Vincent 2026-08-31) : l'abandon d'un produit ou d'une
stratégie ne rend JAMAIS ses composants supprimables. Consulter le registre
AVANT toute reconstruction ou achat ; protection effective par
`tests/test_briques_registry.py` ; mises en réserve réversibles gérées sans
solliciter Vincent, escalade seulement pour perte irréversible, arrêt d'une
collecte irremplaçable, ou dépense hors autorisation. Les connecteurs
Binance/Deribit, CVD, volume profile, métriques options, assemblage et
collecteurs HL sont des CAPACITÉS du projet — leur usage dans une stratégie
se justifie, leur existence ne se rediscute pas.

**Les trois règles de la quarantaine :**

1. **Ne pas l'utiliser** pour V5.2+.
2. **Ne pas le supprimer** tant que les crons VPS pointent dessus — le VPS fait `git reset --hard origin/main` à chaque run.
3. **Son sort est une décision de Vincent, en attente** (consignée dans la photographie historique `docs/ETAT.md`).

Les schedules Actions legacy (intraday / eventcheck / report) sont retirés
depuis le 2026-08-31 ; les workflows restent déclenchables à la main.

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
| **Tests lourds et campagnes** | Jamais sur le Mac : machine de développement éphémère, créée puis supprimée à chaque session → [`docs/DEVBOX.md`](docs/DEVBOX.md) |
| **GitHub Actions** | Un job qui échoue en quelques secondes sans étape ni journal : lire l'annotation du job (plafond de dépense), pas le diff |
| **Frais HL** (vérifiés 2026-08-31) | taker **0,045 %** · maker **0,015 %** · funding horaire |
| **Bougies HL** | `v` = unités de base (vérifié : `v × close ≡ dayNtlVlm`) |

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
- **Aucun code sans son nom**, dans tout le projet et dans chaque session de
  travail — y compris les étiquettes inventées en cours de route (« A »,
  « B ») : règle et portée dans [`docs/LIVRAISON.md`](docs/LIVRAISON.md),
  principe 5.
- **Où vit le travail** : GitHub pour tout ce qui dure, un seul clone visible
  (`~/Claude/openinterests`), worktrees cachés et retirés après merge —
  règle dans [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Où vit le travail ».

---

## 6. Livrer — l'autorité, et quand déclencher les Skills

> **[`docs/LIVRAISON.md`](docs/LIVRAISON.md) est la source autoritative du
> système de livraison** : les cinq principes de cadrage, les plafonds de
> découpage, la mécanique CI, ce qui bloque. Le Skill `ship` est supprimé
> (2026-09-13), ses règles encore applicables absorbées là-bas — **une
> seule autorité, pas deux.**

**Deux bornes ajoutées le 2026-09-18, dans ce même contrat** :
l'**effort de preuve d'une unité est borné par ce qu'elle protège** — le
brief publie **deux grandeurs distinctes**, le capital financé et l'impact
maximal plausible, ce dernier pouvant être non borné, indéterminé ou non
monétaire ; **`B_acc ≤ 50 $` est un capital financé, jamais une mesure
d'impact**, et la proportionnalité ne réduit aucune preuve quand l'impact
peut le dépasser ; aucun seuil neuf, et la spec gelée n'en est pas touchée.
Et un **moratoire sur la machine de livraison** (CI, gate, seuils,
manifeste, harnais, cadrage) jusqu'au premier aller-retour réel, deux
exceptions seulement : débloquer ce premier aller-retour, ou un défaut
démontré qui bloque les livraisons ou rend non fiable une garantie de
sûreté ou de validation déjà obligatoire.

**Avant toute livraison non triviale — tout ce qui n'est pas une correction
d'une ligne — lire ce contrat et cadrer AVANT d'écrire du code.** Le chemin
ne se raccourcit pas :

```
cadrage de tranche → implémentation → préflight → UN push → QA bornée → merge ou arrêt franc
```

| Skill | Se déclenche | Invocation |
|---|---|---|
| `tranche` | avant la première ligne d'une unité neuve | automatique autorisée |
| `preflight` | avant de préparer un push | automatique autorisée |
| `checkpoint` | une mesure externe **déjà autorisée** par Vincent | **manuelle seulement**, après GO explicite |

Les Skills portent les étapes, `docs/LIVRAISON.md` porte les règles. Un Skill
peut être oublié : aucune garantie ne repose sur son invocation — le contrôle
de cadrage `scripts/ci/tranche_brief.py` juge le contenu **scellé** et fait
échouer le job, dans la CI avant toute installation et sur le VPS avant tout
appel au modèle. Ordre obligatoire : [`docs/LIVRAISON.md`](docs/LIVRAISON.md),
« Sceller, contrôler, puis seulement payer ».

**Merge** : une livraison hors ligne sûre se merge seule, aux conditions
fermées de [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Merger seul » ;
hors de ces conditions, livrer, rapporter, attendre l'arbitrage. **Aucun
testnet, aucune clé, aucun capital sans un GO explicite de Vincent.**
