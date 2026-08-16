# Priori — MVP « données seulement » (collecte HIP-3 + export brut)

> **REMPLACÉ le 2026-08-16 par `docs/ACCORD-PRIORI-v1.2.md`**, qui est
> désormais le document de référence : périmètre, garanties, accès et
> livrable. Deux choses ont changé depuis ce document et ne sont PAS à
> jour ci-dessous : (1) **Priori a abandonné la feature 2** — l'export
> des données archivées de `market_history.jsonl` n'est plus demandé,
> donc tout le §4 ci-dessous est hors périmètre ; (2) les modalités
> d'accès, d'intégrité et de sauvegarde ont été précisées et négociées.
>
> Ce fichier est conservé **comme trace du raisonnement** — l'inventaire
> mesuré, le verdict du comex, la correction disque/RAM — que l'accord
> ne reprend pas. Il ne décrit plus ce qui sera construit.

**Statut historique : DRAFT, validé sur le principe par Priori et
Vincent (2026-08-16).** Synthèse des deux demandes de Priori, réduites
au principe issu de la consultation comex du même jour (4 voix,
`docs/consult/2026-08-16-priori-hip3-collection-answers.md`) :
**OpenInterests collecte et EXPOSE des données, il ne calcule jamais de
signal de décision pour un tiers.**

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
sa propre décision.

**Go confirmé par Priori (2026-08-16)**, avec deux arguments
supplémentaires qui renforcent le découplage plutôt que de le
contredire : (1) leur crainte initiale de double-implémentation ne
tient pas — l'inventaire a montré que la volatilité, le momentum et
une fonction de z-score générique n'existent nulle part côté
OpenInterests, donc il n'y a rien à dupliquer, seulement quelque chose
à construire une seule fois, chez eux ; (2) les coefficients `β` (et
tout paramètre que Priori doit pouvoir recalibrer sous sa propre
discipline de pré-enregistrement) resteraient piégés dans la
gouvernance d'OpenInterests — consultation comex, PR, tests, sièges —
s'ils vivaient ici. Ils restent chez Priori.

## 3. Feature 1 — collecte horaire OI/funding HIP-3

- **Un job séparé**, jamais une extension de `hlpos_cron.py` — sa
  rétention est bornée à 14 jours (faite pour des détecteurs temps
  réel), incompatible avec l'historique permanent demandé. Fichier
  isolé qui ne touche jamais `instruments.py` (la liste déclarée à la
  main) ni le reste du pipeline de trading.
- **Périmètre** : appel `perpDexs` à chaque cycle pour la liste
  courante des dex (jamais codée en dur), puis `metaAndAssetCtxs` par
  dex, natif inclus. Tout marché renvoyé est collecté, aucun filtrage.
- **Champs collectés** : `openInterest` (brut, unités de base),
  `markPx`, `midPx`, `oraclePx`, `prevDayPx`, `premium`, `funding`,
  `dayNtlVlm`, `dayBaseVlm`, `impactPxs`, `maxLeverage`, `szDecimals`.
- **Cadence de collecte** : horaire (le funding HL est horaire, plus
  fin n'apporte rien).
- **Format d'export, validé avec Priori** : **un fichier par jour
  contenant les 24 relevés horaires** — pas un instantané quotidien.
  La granularité horaire ne coûte presque rien à conserver et ouvre
  des signaux plus fins sans recollecte future.
- **Champs statiques séparés** : `maxLeverage` et `szDecimals` ne
  changent pas d'un relevé à l'autre — ils vivent dans un fichier de
  métadonnées par marché, mis à jour seulement quand la valeur change,
  plutôt que répétés 8 400 fois par jour dans le journal principal.
- **Compression** : rotation quotidienne puis gzip du fichier de la
  veille. Un JSONL répétitif se comprime à 85-90 % — le journal ne
  grossit quasiment plus après le premier jour de chaque fichier.
- **Garde-fou obligatoire (Risk, comex)** : ce journal ne nourrit
  jamais un détecteur ou une carte OpenInterests sans repasser par le
  pré-enregistrement du projet.
- **Aucun calcul** : pas de z-score, pas de %ΔOI, pas d'agrégation.

### Contrainte d'écriture — trouvée en sondant le VPS, à respecter

Le journal existant le plus proche, `hlpos.append()`
(`src/openinterests/intraday/hlpos.py:137,152`), relit le fichier
**entier deux fois à chaque écriture** (une fois pour dédupliquer sur
les dernières lignes, une fois pour vérifier le retour à la ligne
final). Sans conséquence sur les fichiers actuels (38 Ko, purgés à 14
jours), ce pattern tuerait le processus par manque de mémoire une fois
appliqué à un journal **permanent** qui grossit sans fin — la RAM de
cette machine est la vraie contrainte (voir §5), pas le disque. **Le
nouveau collecteur doit écrire en append pur, sans jamais relire le
fichier existant.**

## 4. Feature 2 — exposer ce qui existe déjà, mesuré sur le VPS

L'inventaire confirme : la plupart des données que les six signaux de
Priori consomment sont **déjà collectées et archivées** par
OpenInterests, dans `data/market_history.jsonl` (quotidien,
permanent). Mesuré en production le 2026-08-16 :

| Champ | Statut mesuré |
|---|---|
| Première ligne | `2026-07-30` |
| Dernière ligne | `2026-08-16` (18 jours couverts) |
| Actifs couverts | **BTC et ETH uniquement** — aucun marché `xyz:` |
| `oi_btc` (OI) | 18/18 lignes BTC, 15/15 lignes ETH — complet |
| `iv_30d_pct` / `skew_7d_pts` (options) | **BTC seulement** ; 0 ligne sur ETH |
| `coinbase_premium_pct` | partiel : 13/18 (BTC), 12/15 (ETH) |
| `oi_btc_hl`, `oi_btc_total`, `premium` (Hyperliquid) | **absents** — 0/33 lignes |

**Trois pièges pour qui consomme ce fichier** :
1. `oi_btc` est l'**OI Binance**, pas Hyperliquid, et le nom du champ
   est trompeur — sur une ligne `asset=ETH`, `oi_btc` contient l'OI
   d'**ETH**, pas de BTC. Nom hérité de l'époque mono-actif, jamais
   renommé.
2. Cette série Binance ne se raccorde PAS à l'historique HIP-3 que la
   feature 1 va produire — changement de venue, pas continuation. `s_flow`
   reste bloqué sur les 90 jours d'historique OI HIP-3, pas raccourci
   par ce fichier.
3. La couverture d'options et de Coinbase premium n'est ni universelle
   ni garantie sans trou — un export doit porter le flag `null` plutôt
   que deviner une valeur manquante (même discipline que le schéma de
   sortie demandé par Priori).

**Ce que le MVP livre** : un export quotidien, par actif, des champs
déjà archivés (prix, options, Coinbase premium) plus l'OI/funding/
premium horaires dès que la feature 1 tourne — pas de z-score, pas de
`E[r]`, pas de β. Chaque export porte un **hash sur le contenu du
fichier** (pas sur une ligne de métadonnées à part — c'est ce qui
permet à Priori de prouver qu'il a lu exactement ce qui a été produit)
et une **version** de son format.

## 5. Disque et RAM — mesurés, la contrainte n'est pas celle qu'on croyait

```
Disque  : /dev/vda1  20G total, 5.5G utilisés, 14G disponibles (30%)
RAM     : 961 Mo total, 315 Mo libres, 649 Mo disponibles, swap 31/511 Mo utilisé
data/   : 71 Mo aujourd'hui ; market_history.jsonl : 27 Ko
```

Le disque n'est **pas** un blocage — l'estimation initiale de ~920
Mo/an pour la collecte HIP-3 comparait ce chiffre aux 961 Mo de RAM de
la machine, pas à son disque (20 Go, 14 Go libres). Le journal
tiendrait environ 15 ans sur l'espace disponible tel quel. La
compression et la séparation des champs statiques (§3) restent de
bonnes pratiques — elles rendent juste le journal plus propre, elles
ne sont plus indispensables pour « tenir ».

La vraie contrainte est la **RAM**, déjà serrée (961 Mo, swap déjà
entamé — la machine a déjà connu un incident de OOM killer). C'est
elle qui impose la règle d'écriture du §3 : jamais de relecture
intégrale d'un fichier qui grossit sans fin.

## 6. Mode d'exposition — validé

**Fichiers signés, pas d'API.** Confirmé des deux côtés : une API pour
un seul consommateur ajoute de l'authentification, du rate limiting et
du monitoring récurrent pour rien.

**Accès : pull par Priori en SSH, avec une clé en lecture seule.**
OpenInterests ne pousse rien, n'ouvre aucun port, ne maintient aucun
service supplémentaire. Un cron côté Priori tire les fichiers de la
veille, vérifie le hash contre le manifeste, et s'arrête si la
vérification échoue plutôt que de continuer sur une donnée douteuse.
Le hash porte sur le **contenu du fichier**, jamais sur une
métadonnée à part.

## 7. Explicitement HORS scope de ce MVP

- Le calcul de `s_mom`, `s_flow`, `s_fund`, `s_cbp`, `s_risk`, ou de
  `E[r]` côté OpenInterests — et de tout paramètre associé (β,
  fenêtres, bornes), qui reste chez Priori pour sa propre discipline
  de pré-enregistrement.
- Toute API ou base de données accessible en direct.
- Tout accès qui n'a pas été validé explicitement par Vincent.
- Toute contamination des cartes, détecteurs ou journaux de trading
  existants par cette donnée.

## 8. Coût

Aucun coût API ou LLM récurrent pour les deux features — la collecte
est un appel HTTP gratuit (Hyperliquid), l'export est déterministe.
Le disque n'est plus une contrainte (§5). Le coût réel est en attention
d'ingénierie (respecter la contrainte RAM/écriture du §3) et en temps
de construction, pas en facture mensuelle.

## 9. Ce qu'il reste à valider avant de construire quoi que ce soit

1. ~~Go/no-go sur le principe~~ — **validé** par Priori et Vincent
   (2026-08-16).
2. ~~Mode d'accès~~ — **validé** : pull SSH, clé en lecture seule, hash
   sur le contenu du fichier (§6).
3. **Accord écrit d'une page** avec Priori : ce qu'OpenInterests
   garantit (best-effort, pas de SLA) et ne garantit pas — Priori le
   rédige et l'envoie pour relecture.
4. ~~Vérification de l'espace disque~~ — **fait** (§5), pas de
   blocage.
5. **Qui construit et sous quel délai** : feature 1 en priorité —
   l'historique OI HIP-3 ne se rattrape pas — avec la contrainte
   d'écriture du §3 respectée dès la première ligne de code. Feature 2
   ensuite, sans urgence (rien n'est périssable côté export).
