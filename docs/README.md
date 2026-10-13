# Carte de `docs/`

**Ce répertoire mélange quatre époques du projet.** Cette page dit, pour
chaque fichier : est-il vivant, est-il gelé, est-il mort — et s'il est
mort, pourquoi il est encore là.

Trois états, et un seul compte pour décider :

| | État | Ce que ça veut dire |
|---|---|---|
| 🟢 | **Actif** | Vivant. Peut fonder une décision. |
| 🔒 | **Gelé** | Son sha256 est épinglé dans `v5/FREEZE.json` **à ce chemin exact**. Le déplacer ou l'éditer casse l'invariant 10/19. |
| ⚫ | **Mort** | Époque révolue (roadmaps v1 → v4, produit éditorial). **Jamais un argument.** Certains sont encore lus par le code legacy — voir la colonne « pourquoi il reste ». |

> **La règle en une ligne :** seuls `ROADMAP-V5.2.md`, `PREREGISTRATIONS.jsonl`,
> `EXPERIMENT-2-PROPOSAL.md` et `v5/` sont décisionnels. Un fichier ⚫ ne peut
> **jamais** servir à implémenter, interpréter ou contester la spec active.

---

## 🟢 Ce qui est vivant

| Fichier | Rôle | Par où commencer |
|---|---|---|
| **`ROADMAP-V5.2.md`** 🔒 | **La spécification.** 68 ko, gelée le 2026-08-31. | Ne le lisez pas en entier — [`GUIDE.md`](GUIDE.md) vous dit quoi lire selon votre question |
| **`PREREGISTRATIONS.jsonl`** | Le registre append-only des pré-enregistrements. Une hypothèse non enregistrée ici n'existe pas | Une ligne par gel ; la dernière est la plus récente |
| **`EXPERIMENT-2-PROPOSAL.md`** 🔒 | Le protocole d'Experiment #2. Gelé, pré-enregistré, **clos** (KILL E2-K1) | Son verdict est dans `v5/EXPERIMENT-2-VERDICT.md` |
| **`EXPERIMENT-3-M1-PROTOCOL.md`** 🔒 | **Le protocole en cours — Experiment #3 (M1, pression de positionnement).** Gelé et pré-enregistré (`3f2b510`) ; l'étage C (confirmation en forward) est actif depuis le 2026-09-01 | Deux étages : exploration sur fenêtres brûlées, puis confirmation gelée en forward uniquement |
| `EXPERIMENT-3-CANDIDATE.md` | Le candidat M1-C1, gelé à T0 : ses règles exactes | À lire avec le protocole d'Experiment #3 |
| **`MACHINE-V2.md`** | **L'architecture Machine V2** : l'usine à challengers, le micro-live, l'approbation humaine. **Document de conception vivant** depuis le 2026-09-21, journal des révisions en tête ; seul le contrat de capital reste gelé, dans `CONTRAT-CAPITAL.md` | [`PILOTAGE.md`](PILOTAGE.md) dit ce qui est livré |
| **`machine/`** | Les dossiers de la Machine V2 : tour de contrôle, registres, propriétés d'exécution, contrats et plans du premier contact, artefact de la campagne de mutations | `CONTROL-TOWER.md`, puis le dossier que `PILOTAGE.md` désigne |
| `strategies/` | Les six fiches comparables des candidates swing (lot 2 du mandat produit swing) : même plan, règle d'abstention, règle quand la thèse vieillit, ce qui est composable et ce qui manque. Candidates, jamais une présélection | `strategies/README.md` |
| `tranches/` | Les briefs de cadrage des livraisons du 2026-09-08 au 2026-09-21 — histoire, plus exigés depuis la réforme | `LIVRAISON.md` dit ce qu'une PR déclare désormais |
| `VPS-INVENTAIRE.md` | Constat daté du VPS (2026-09-01) : crons, services, collectes. **Pas un plan d'arrêt** | Avec `BRIQUES.md` sous les yeux |
| **`v5/`** | Les sorties de la machine : verdicts, regards, recensements, gel | Voir ci-dessous |
| **`LIVRAISON.md`** | **Le contrat de livraison** (réforme du 2026-09-21) : trois niveaux de risque et leur preuve, le chemin ordinaire, ce qui reste gelé, les règles de merge, le standard DORA | À lire une fois ; `CLAUDE.md` §6 en porte le résumé |
| **`CONTRAT-CAPITAL.md`** 🔒 | **Le contrat de capital** (ex-§2bis de Machine V2) : clé d'agent jamais maîtresse, consentement mainnet explicite, `B_acc ≤ 50 $`. Gelé par hash | Toute modification = révision hashée décidée par Vincent |
| **`PILOTAGE.md`** | **Le point unique** « où / pourquoi / ensuite / qui », rafraîchi à chaque changement de phase. **Seul document de l'état courant** | Ouvre chaque conversation et chaque décision importante |
| `CI-LIMITS.md` | Ce que la CI ne prouve jamais. Explicitement **gardé** par V5.2 partie 13 | 3 ko, à lire une fois |
| `CHATGPT-HANDOFF.md` | État compact du repo pour le reviewer adversarial externe. Outil de travail, **pas** une spec | Régénéré à chaque checkpoint |
| **`DEVBOX.md`** | **La machine de développement éphémère** (Scaleway) : suite complète et campagnes hors du Mac, créée puis supprimée à chaque session | La procédure en huit commandes depuis le terminal |
| **`BRIQUES.md`** | **Le registre du patrimoine technique.** Fait foi sur ce qui se conserve : 11 briques réutilisables, leurs limites connues, leurs tests | À consulter **avant** toute reconstruction, tout achat, toute suppression |

### `v5/` — les sorties

| Fichier | Contenu |
|---|---|
| `FREEZE.json` | **Le manifeste de gel.** Les sha256 épinglés (7 chemins), les commits de freeze par expérience, l'invariant 10/19 |
| `EXPERIMENT-1-VERDICT.md` | Verdict d'Experiment #1 : **KILL K1**. Les chiffres, les 3 faits achetés, les anomalies déclarées |
| `LOOKS.jsonl` | **Le budget de regards.** Chaque évaluation d'issue y est journalisée AVANT de toucher un `R` |
| `C2-research-readout.json` | La lecture complète de C2 (Exp1). **Contaminé** — aucun seuil d'Exp2 ne peut en dériver |
| `E2-C1-census.json` | Recensement E2-C1 : cadence, `L`, courbe de survie par capital |
| `EXPERIMENT-2-VERDICT.md` | Verdict d'Experiment #2 : **KILL E2-K1**, close au regard 1/2 dès le jour 2. Validé par revue adversariale |
| `E2-C2-readout.json` | La lecture de l'écran E2-C2, trois modèles de fill |
| `M1-FAISABILITE.md` | Contrôle de faisabilité d'Experiment #3 contre les seuils pré-déclarés. **PASS, coût d'acquisition 0 $** |
| `NEXT-DIRECTION-PROPOSAL.md` | La direction suivante, v3 après seconde revue. DRAFT pour décision |
| `MECANISMES-ET-AUDIT.md` | Présélection de mécanismes économiques + audit des sources qui les discriminent. **Pas un protocole** |
| `DILIGENCE-SOURCES.md` | Diligence des sources de données — *vérifié par requête réelle, pas lu* |
| `review-loop/` | Les dossiers de revue adversariale (un dossier = un cycle), pilotés par `scripts/review_loop.sh` |
| `ARBITRAGES.md` | Les arbitrages rendus par Vincent |
| `hl-census-2026-08-31.json` 🔒 | Le recensement du substrat Hyperliquid au jour du gel |

---

## 🔒 Gelés par hash — immobiles, non décisionnels

`FREEZE.json` épingle leur sha256 **à leur chemin**. Ils restent dans `docs/`
pour cette seule raison : ce sont la trace d'audit des deux revues
destructives qui ont produit la V5.2.

| Fichier | Pourquoi il est immobile |
|---|---|
| `ROADMAP-V5.md` | Premier jet. **Remplacé par V5.2** |
| `ROADMAP-V5.1.md` | Deuxième jet. **Remplacé par V5.2** |

Les protocoles d'expérience et le contrat de capital sont eux aussi épinglés, mais ils restent **vivants** et sont listés plus haut : `ROADMAP-V5.2.md`, `EXPERIMENT-2-PROPOSAL.md`, `EXPERIMENT-3-M1-PROTOCOL.md`, `CONTRAT-CAPITAL.md`, `v5/hl-census-2026-08-31.json`. Huit chemins au total sont épinglés dans `v5/FREEZE.json` ; `MACHINE-V2.md` n'en fait plus partie depuis le 2026-09-21.

---

## ⚫ L'histoire — époques v1 → v4, produit éditorial mort

Le produit éditorial (briefs, cartes, panel, comex, harvest X, confluence)
**est mort**. V5.2 partie 13 le supprime explicitement.

> ### ⚠️ « Mort » qualifie un document, jamais un composant
>
> **Règle de conservation `REGLE-CONSERVATION-BRIQUES`** (Vincent, 2026-08-31) —
> [`BRIQUES.md`](BRIQUES.md) fait foi : **l'abandon d'un produit ou d'une
> stratégie ne rend JAMAIS ses composants supprimables. Inactif ≠ supprimable.**
>
> Trois couches, à ne pas confondre :
>
> | Couche | Sort |
> |---|---|
> | **Produit** éditorial | décommissionné |
> | **Stratégies** (H1, H2, H-R1…) | closes par verdict |
> | **Briques** techniques (connecteurs Binance/Deribit, CVD, volume profile, métriques options, assemblage, collecteurs HL) | **conservées** — ce sont des *capacités* du projet. Leur usage dans une stratégie se justifie ; leur existence ne se rediscute pas |
>
> Protection effective, pas intention documentaire :
> `tests/test_briques_registry.py` **fait échouer le build** si une brique
> enregistrée est supprimée ou déplacée sans mise à jour du registre.

**Deux raisons distinctes de ne rien supprimer ici**, et il faut les deux :

1. **Les crons du VPS lisent encore ces fichiers** au runtime, et le VPS fait `git reset --hard origin/main` à chaque run.
2. **Certains composants sont des briques protégées** — notamment les collecteurs `deploy/hlflow_*` (**collecte irremplaçable : son arrêt est une escalade Vincent**) et `deploy/hlpos_cron.py`.

Le décommissionnement du *produit* est un chantier séparé, en attente de Vincent — consigné dans la photographie historique [`ETAT.md`](ETAT.md).

### Encore lus par le code legacy au runtime — suppression = casse de prod

| Fichier | Lu par |
|---|---|
| `RULESET.md` (56 ko) | `scripts/daily_brief.py`, `analysis/optimise.py` |
| `PANEL-FINDINGS.md` (207 ko) | `deploy/health_check.py`, `analysis/findings.py`, `analysis/panel.py` |
| `RESEARCH-FINDINGS.md` | `deploy/health_check.py`, `analysis/research_state.py` |
| `COVERAGE-MAP.md` | `deploy/health_check.py` |
| `GALAXY-ROADMAP.md` | `scripts/daily_brief.py` |
| `LEXICON.md` | `src/openinterests/copywriter.py`, `scripts/brief_lint.py` |
| `voice-rubric.md` | `src/openinterests/copywriter.py` |
| `consult/` (31 fichiers) | `deploy/health_check.py` |

### Pure histoire — aucun code ne les lit

| Fichier | Époque |
|---|---|
| `PRODUIT-ROADMAP.md` (38 ko) | roadmap v4 · produit éditorial |
| `IDEA-ENGINE.md` (39 ko), `IDEA-POOL.md` | moteur d'idées v4 |
| `INTRADAY-V2-SPEC.md`, `INTRADAY-CYCLE.md`, `INTRADAY-2.1-*`, `INTRADAY-2.2-*` (6 fichiers) | cycle intraday v2 |
| `RESEARCH-INTEGRITY.md` (31 ko) | doctrine research v4 → **remplacée par V5.2 partie 5** |
| `CAPITAL-RULES.md` | règles de capital v4 (DRAFT) → **remplacées par V5.2 partie 12** |
| `SURFACES.md`, `SHADOW-CARDS.md`, `SWING-V2-RULES-REVIEW.md` | cartes et surfaces v4 |
| `BACKLOG.md`, `PLAN-FINIR.md`, `WEEKLY-REVIEW.md`, `ROUND-1-HYPOTHESES.md` | pilotage v4 |
| `ETAT.md` | photographie historique de l'état au 2026-08-31, non tenue à jour — l'état courant est dans `PILOTAGE.md` |
| `archive/` (19 fichiers) | PRD, accords Priori, revues de semaine — déjà balisé par son propre README |

---

## Où aller maintenant

| Votre question | Le fichier |
|---|---|
| C'est quoi ce projet ? | [`../README.md`](../README.md) |
| Où on en est, qu'est-ce qui attend une décision ? | [`PILOTAGE.md`](PILOTAGE.md) |
| Comment lire la spec sans lire 68 ko ? | [`GUIDE.md`](GUIDE.md) |
| Quelles sont les règles de travail ? | [`../CLAUDE.md`](../CLAUDE.md) |
| Puis-je supprimer / dois-je reconstruire ce composant ? | [`BRIQUES.md`](BRIQUES.md) — **à lire avant, toujours** |
