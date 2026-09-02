# Preuve de parité historique — et ce qu'elle ne couvre pas

**2026-09-02.** Correction Vincent, même jour : « ne présente pas *44 verts,
2 ignorés* comme une validation complète de la parité historique ».

C'est juste, et je l'avais présenté ainsi. Un run où les deux tests de
parité sont **sautés** ne dit rien de la parité — il dit seulement que le
reste de la suite tient sans archive. Les deux choses se publient donc
**séparément**, et la seconde est identifiable par contenu pour ne pas
dépendre d'une seule machine.

---

## 1 · Empreinte de l'archive

| | |
|---|---|
| **sha256 de contenu** | `f7794754aa6904432f42bf9ca82192b9755a570687d9701548af703a3a936942` |
| Fichiers | **11 271** |
| Octets | **135 858 040** (≈ 130 Mio) |
| Racine | `data/binance/` |
| Manifeste par fichier | [`EXPLORATION-ARCHIVE-MANIFEST.json`](EXPLORATION-ARCHIVE-MANIFEST.json) — committé |

**Méthode** : sha256 du manifeste JSON canonique `{path, sha256, bytes}`
trié par chemin. Reproductible **sans archivage ni compression**, et
indépendant de l'ordre du système de fichiers — un `tar` aurait donné une
empreinte différente selon l'outil, la version et l'ordre de parcours.

Le manifeste liste les 11 271 fichiers avec leur empreinte individuelle :
l'archive est donc **récupérable par contenu**, fichier par fichier, sans
avoir à faire confiance à qui l'a produite.

## 2 · Provenance et bornes temporelles

| | |
|---|---|
| Source | **Binance** — archives publiques `data.binance.vision` |
| `klines_1h` | **382 fichiers**, 20 symboles — prix, volume, taker buy (→ CVD) |
| `metrics` | **10 889 fichiers**, 20 symboles — open interest 5 minutes |
| Funding | **PAS dans cette archive** — il vient de `data/hl/funding.jsonl.gz`, source Hyperliquid, committé |
| Bornes des noms de fichiers | `2024-10` → `2026-05`, **20 mois distincts** |
| Bornes réelles des barres 4 h | **2024-10-01T00:00:00Z → 2026-05-31T20:00:00Z** |
| Borne dure | 2026-05-31, **imposée par le fetcher** (`m1data.py` : « HARD BOUND: nothing beyond 2026-05-31 exists locally, fetcher-enforced ») |

La séparation des deux sources est le fait central de tout ce dossier : les
**bougies** viennent de Binance, le **funding** d'Hyperliquid, et c'est
l'écart entre leurs dates de cotation qui a produit les zéros fabriqués.

## 3 · Commit exact testé

`2737cb1a31bfea41fea73845a4edcf71961ba20a`, **arbre propre** — zéro fichier
modifié au moment du run.

## 4 · Résultat complet, archive PRÉSENTE

```
tests/test_m1_adapter.py            27 passed
tests/test_data_quality_fixtures.py 19 passed
tests/test_m1c1_v2_freeze.py        20 passed
tests/test_m1c1_v2_stress_report.py 14 passed
                                    ─────────
                                    80 passed in 33.59s
```

Les deux tests de parité, nommément, **PASSED** :

```
test_the_reexpression_reproduces_the_frozen_exploration_numbers   PASSED
test_the_resolvers_never_index_past_the_burnt_windows             PASSED
```

Avec, dans l'ensemble plus large mesuré plus tôt sur cette même archive :
**92 verts** (les 80 ci-dessus plus `test_shadow_validation.py`).

## 5 · Les deux tests sautés sans archive — nommés, et pourquoi

| Test | Fichier:ligne | Raison |
|---|---|---|
| `test_the_reexpression_reproduces_the_frozen_exploration_numbers` | `tests/test_m1_adapter.py:325` | archive absente |
| `test_the_resolvers_never_index_past_the_burnt_windows` | `tests/test_m1_adapter.py:344` | archive absente |

Message de saut, identique pour les deux :

> archive d'exploration absente (`data/binance/`, hors dépôt) — la parité
> contre le run historique ne peut se mesurer que là où ce run est
> rejouable ; les règles de qualité de donnée sont prouvées sans archive
> dans `tests/test_data_quality_fixtures.py`

**Ils échouaient auparavant au lieu de sauter**, et c'était le vrai défaut :
l'archive absente rendait zéro trade, et la parité comparait du vide à des
nombres publiés avant de rapporter « échec ». Un contrôle qui répond
« faux » là où il ne peut rien mesurer apprend à ignorer sa propre couleur.

## 6 · Statut, en clair

> **Contrats autonomes validés** — 19 fixtures synthétiques couvrant
> funding absent / positif / négatif / exactement nul, période antérieure à
> la cotation Hyperliquid, frontière des 180 barres, alignement des
> horodatages, réponse d'API tronquée, et mutation réintroduisant une
> valeur par défaut. Sans réseau, sans archive : elles tournent partout,
> y compris en intégration continue.
>
> **Parité historique validée séparément** sur l'archive hashée
> `f7794754aa690443…`, commit `2737cb1`, arbre propre : les deux tests
> PASSENT.

Les deux affirmations sont **indépendantes**, et aucune ne remplace
l'autre. En intégration continue, seule la première est établie ; la
seconde exige l'archive et se rejoue par son empreinte.

---

## Ce que cette preuve n'établit PAS

- **Elle ne réhabilite rien.** La parité reproduit fidèlement le run
  historique — lequel a tourné sur un funding dont 18,1 % des fenêtres
  évaluées étaient contaminées. Reproduire fidèlement un run faux reste
  reproduire un run faux ;
- **elle ne valide aucun résultat économique.** Aucun résultat corrigé n'a
  été calculé ni ouvert ;
- **elle ne survivra pas à la correction des données** : les cibles
  `0,831 / −0,023 / −0,008` viennent du run contaminé et ne seront pas
  reproductibles ensuite. C'est pourquoi la validation d'un futur driver
  passe par la parité de **code** et par ces fixtures, jamais par un
  recalibrage de ces nombres (proposition R4 §5ter bis).
