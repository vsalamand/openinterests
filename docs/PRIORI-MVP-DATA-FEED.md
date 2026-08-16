# Priori — MVP « données seulement » (collecte HIP-3 + export brut)

**Statut : DRAFT, pour validation Vincent (2026-08-16).** Synthèse des
deux demandes de Priori, réduites au principe issu de la consultation
comex du même jour (4 voix, `docs/consult/2026-08-16-priori-hip3-
collection-answers.md`) : **OpenInterests collecte et EXPOSE des
données, il ne calcule jamais de signal de décision pour un tiers.**
Rien n'est construit tant que ce document n'est pas validé.

---

## 1. Le besoin de Priori, en une phrase

Priori est un vault on-chain qui alloue du capital entre spot et
lending, sur la base d'un rendement attendu par actif `E[r]`, lui-même
la somme pondérée de six signaux en z-score. Priori a demandé à
OpenInterests de **produire** ces six signaux. Le comex recommande de
ne produire que les **données brutes** qui les nourrissent, et de
laisser Priori faire le calcul.

## 2. Pourquoi découpler — la raison qui tranche

Calculer `E[r]` revient à piloter une allocation de capital réelle
chez un tiers. C'est une responsabilité différente d'un brief mesuré :
un bug de calcul ou une divergence de version engage l'argent de
quelqu'un d'autre. Les quatre voix du comex convergent sur le même
découpage : OpenInterests reste dans son rôle (collecter, mesurer,
publier avec preuve), Priori garde le calcul et la responsabilité de
sa propre décision. C'est aussi la version qui coûte le moins cher à
construire — voir §6.

## 3. Feature 1 — collecte horaire OI/funding HIP-3 (telle que demandée)

C'était déjà un MVP « données seulement » dans la demande d'origine ;
rien ne change ici.

- **Un job séparé**, jamais une extension de `hlpos_cron.py` — sa
  rétention est bornée à 14 jours (faite pour des détecteurs temps
  réel), incompatible avec l'historique permanent demandé. Fichier
  isolé qui ne touche jamais `instruments.py` (la liste déclarée à la
  main) ni le reste du pipeline de trading.
- **Périmètre** : appel `perpDexs` à chaque cycle pour la liste
  courante des dex (jamais codée en dur), puis `metaAndAssetCtxs` par
  dex, natif inclus. Tout marché renvoyé est collecté, aucun filtrage.
- **Champs** : `openInterest` (brut, unités de base), `markPx`,
  `midPx`, `oraclePx`, `prevDayPx`, `premium`, `funding`, `dayNtlVlm`,
  `dayBaseVlm`, `impactPxs`, `maxLeverage`, `szDecimals`.
- **Cadence** : horaire suffit (le funding HL est horaire).
- **Garde-fou obligatoire (Risk, comex)** : ce journal ne nourrit
  jamais un détecteur ou une carte OpenInterests sans repasser par le
  pré-enregistrement du projet.
- **Aucun calcul** : pas de z-score, pas de %ΔOI, pas d'agrégation.

## 4. Feature 2, réduite au MVP — exposer ce qui existe déjà

Bonne nouvelle mesurée pendant l'inventaire : la plupart des données
que les six signaux de Priori consomment sont **déjà collectées et
archivées en continu** par OpenInterests. Le MVP consiste à les
exporter proprement, pas à les calculer.

| Donnée | Statut | D'où |
|---|---|---|
| Prix quotidien par actif | Existe | `data/market_history.jsonl` (champ `spot`) |
| IV + skew 25-delta (front/30j) | Existe | `data/compute/options.py`, archivé quotidien |
| Coinbase premium | Existe | `coinbase_premium_pct`, archivé quotidien |
| OI horaire, tous marchés HIP-3 | Existe dès la feature 1 | nouveau journal §3 |
| Funding horaire | Existe dès la feature 1 | nouveau journal §3 |
| `premium` Hyperliquid (funding net de base) | **N'existe pas encore** | à ajouter — gratuit, dans le même appel que la feature 1 |

**Ce que le MVP livre** : un export quotidien, par actif, de ces
champs bruts — pas de z-score, pas de fenêtre de 90 jours, pas de
`E[r]`, pas de β. Chaque export porte un **hash** et une **version**
de son format, pour que Priori puisse vérifier qu'il lit ce
qu'OpenInterests a réellement produit — la même exigence de
reproductibilité que Priori avait demandée pour `E[r]`, appliquée à la
donnée brute plutôt qu'au résultat calculé.

**Ce que ça retire à Priori** : rien qu'il n'ait déjà — leur document
prévoyait de toute façon un calcul de z-score en interne (`s_ij` étant
leur propre normalisation). Le MVP ne fait que déplacer CETTE partie
entièrement chez eux, plutôt que d'en construire une copie ici (le
risque de double-implémentation que leur propre document citait).

**Ce qui n'existe pas côté OpenInterests et resterait à construire
même pour ce MVP réduit** : une fonction de z-score générique n'existe
nulle part dans le code (chaque métrique actuelle — percentile
funding, percentile OI — a sa propre implémentation bespoke) ; mais le
MVP n'en a pas besoin, puisque le calcul du z-score reste chez Priori.

## 5. Mode d'exposition — proposition du comex, à trancher

Convergence forte : **des fichiers signés, pas une API ou une base de
données live.** Un export quotidien par fichier (JSONL, un par jour ou
par actif) avec un manifeste (`ruleset_version` du format, hash du
contenu). Une API introduirait de l'authentification, du rate
limiting, du monitoring récurrent — de la dette opérationnelle qu'aucune
voix ne juge justifiée à ce stade.

**Ce qui reste ouvert, et c'est ta décision, pas la mienne** :
comment Priori RÉCUPÈRE le fichier — accès push (OpenInterests pousse
vers un stockage que Priori lit), pull authentifié (Priori vient
chercher, avec quelles clés), ou un mécanisme plus simple encore.
Aucune option n'est choisie ici.

## 6. Explicitement HORS scope de ce MVP

- Le calcul de `s_mom`, `s_flow`, `s_fund`, `s_cbp`, `s_risk`, ou de
  `E[r]` côté OpenInterests.
- Toute API ou base de données accessible en direct.
- Tout accès qui n'a pas été validé explicitement par toi.
- Toute contamination des cartes, détecteurs ou journaux de trading
  existants par cette donnée.

## 7. Coût

Aucun coût API ou LLM récurrent pour les deux features — la collecte
est un appel HTTP gratuit (Hyperliquid), l'export est déterministe.
Le coût réel est en disque (quelques centaines de Mo/an sur un VPS de
961 Mo — à vérifier avant de lancer) et en temps de construction, pas
en facture mensuelle. Détail complet dans le message de synthèse
précédent.

## 8. Ce qu'il reste à valider avant de construire quoi que ce soit

1. Go/no-go sur le principe de ce document (données seulement, jamais
   de calcul de `E[r]` ici).
2. Le mode d'accès exact au fichier exporté (§5).
3. Un accord écrit d'une page avec Priori : ce qu'OpenInterests
   garantit (best-effort, pas de SLA) et ne garantit pas.
4. Vérification de l'espace disque disponible sur le VPS.
5. Qui construit et sous quel délai — l'urgence de la feature 1 est
   réelle (l'historique OI ne se rattrape pas) ; rien dans la feature 2
   réduite n'est périssable.
