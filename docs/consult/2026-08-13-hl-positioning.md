# Décision d'architecture — archiver le positioning Hyperliquid

**Statut : soumis au siège CTO du comex. Rien n'est construit.**

Vincent, 2026-08-13 : *« Toute décision d'architecture doit dorénavant
être validé par le cto systématiquement. »* Ceci en est une, sur deux
des cinq critères déclarés : **une nouvelle source de données** et
**une nouvelle persistance** (format, atomicité, rétention).

---

## 1. Le problème, mesuré

Six instruments sur treize sont sur Hyperliquid : `HYPE` et les cinq
books HIP-3 (`xyz:SP500`, `xyz:XYZ100`, `xyz:GOLD`, `xyz:SILVER`,
`xyz:BRENTOIL`). Trois familles de détection sur huit lisent le
positioning :

| Famille | Lit | État sur Hyperliquid |
|---|---|---|
| `t6_cvd_oi` | taker split + OI | **éteinte** |
| `t7_crowded` | funding + OI | **éteinte** |
| `t8_liq_compression` | clusters de liquidation + OI | **éteinte** |

Le commentaire de `FLOW_FAMILIES` affirme depuis le 2026-08-13 que
*« t7 et t8 n'ont pas besoin du split — ils lisent le positioning, que
Hyperliquid sert sur chaque book »*. **La phrase est vraie, la plomberie
n'a jamais été écrite.** `refresh_oi` et `refresh_funding` interrogent
Binance, qui ne cote aucun de ces six books ; l'`HttpError` faisait
crasher le scan de l'instrument entier avant toute détection (corrigé le
même jour, le saut est maintenant compté par `axis_gate`).

Enjeu chiffré : 6 instruments × 3 familles = **18 couples éteints sur
104** (13 × 8), sur un lab mesuré à 0.50 setup sélectionné par jour.

## 2. Ce que sert la venue, vérifié

`POST https://api.hyperliquid.xyz/info` avec
`{"type": "metaAndAssetCtxs", "dex": "xyz"}` rend `[meta, ctxs]` :
`ctxs[i]` porte `openInterest`, `funding`, `markPx`, `oraclePx`,
`dayNtlVlm` pour `meta.universe[i]`.

**C'est un INSTANTANÉ, pas un historique.** Hyperliquid ne sert aucune
série temporelle d'OI ni de funding — exactement comme pour les trades,
qui ont motivé le daemon. Or `t6/t7/t8` lisent une **variation** d'OI.
Donc : ou on archive nous-mêmes, ou ces familles restent éteintes pour
toujours sur un tiers de l'univers.

**La collecte n'est pas rattrapable.** Un jour non archivé est perdu.

## 3. Les trois formes possibles

### A — Étendre l'agrégateur existant (recommandée)
Le cron `hlflow_ws.py --once` tourne déjà toutes les 5 minutes et
appelle déjà `candleSnapshot` sur ces six books. Ajouter un appel
`metaAndAssetCtxs` par dex (2 appels : `""` pour HYPE, `"xyz"` pour les
cinq) et écrire une ligne par book dans `data/hlpos_{book}.jsonl`.

- **+** aucun nouveau processus, aucune nouvelle unité systemd, aucune
  nouvelle sémantique de supervision ; la cadence de 5 min est déjà la
  granularité de `oi_series` ; le même `FlowStore` (validation avant le
  disque, écriture atomique, `prune`) s'applique.
- **−** l'agrégateur, dont le seul rôle était de replier le WAL, gagne
  une seconde responsabilité et une seconde façon d'échouer.

### B — Un second daemon
- **−** deuxième unité systemd, deuxième politique de redémarrage,
  deuxième mode de mort silencieuse, sur une box de 961 Mo. Un
  instantané toutes les 5 min n'a besoin d'aucun socket permanent.

### C — Dans le daemon WebSocket
- **−** mélange un flux poussé et un sondage tiré dans un processus dont
  la doctrine est *« son unique métier est de ne perdre aucun trade, et
  tout ce qu'il fait au-delà est une façon de mourir »*.

## 4. Ce qui casse EN SILENCE — la question du siège

Les modes de défaillance que je vois, à challenger :

1. **Le dex muet.** Si `metaAndAssetCtxs` échoue pour `xyz`, les cinq
   books RWA n'ont plus de lignes. Sans compteur, `oi_series` vide se
   lit comme « pas de crowding » — l'inversion faux-négatif R-05, celle
   que `axis_gate` vient de fermer côté scan. **Proposition : la même
   règle, un compteur nommé, jamais un silence.**
2. **L'instantané manqué.** Un `--once` qui échoue une fois laisse un
   trou de 5 min dans une série que `t6` lit comme une variation. Un
   trou non marqué devient une variation FABRIQUÉE entre deux points
   distants de 10 min. **Proposition : la ligne porte son `t` réel et le
   lecteur refuse tout écart > 2 pas, plutôt que d'interpoler.**
3. **La dérive d'univers.** `meta.universe` est un tableau ordonné et
   l'index vaut appariement. Un book ajouté ou retiré par le dex décale
   tout : on écrirait l'OI de l'or sous le nom du pétrole, en silence et
   sans erreur. **Proposition : apparier par NOM, jamais par index, et
   refuser la ligne si le nom n'est pas dans la table déclarée.**
4. **Le disque.** Six books × 288 lignes/jour ≈ 1 730 lignes/jour, ~200
   Ko/mois. Borné, mais borné explicitement : même `prune` que les
   buckets.
5. **Le cron partagé.** L'ajout tourne sous le même `flock` que
   l'agrégation : un appel lent au dex retarde le repli du WAL.
   **Proposition : timeout court et échec non bloquant — le positioning
   est un axe conditionnel, le WAL est la donnée qu'on ne peut pas
   reprendre.**

## 5. Ce que je NE propose pas

Aucun changement de détecteur, aucun seuil, aucune famille nouvelle.
Cette décision ne porte que sur **d'où vient la donnée et comment elle
est persistée**. Les familles existent déjà et sont testées ; elles
attendent leur axe.

---

## Questions au comex — CTO d'abord

1. **A, B ou C** — et si A, la seconde responsabilité de l'agrégateur
   est-elle acceptable, ou faut-il un troisième script appelé par le
   même cron ?
2. Les cinq modes de défaillance ci-dessus sont-ils les bons ?
   **Lequel manque ?** (le siège existe parce que la première ronde
   collecteur, sans ingénieur, avait recommandé `Restart=always` contre
   lequel l'implémentation de référence est bâtie).
3. L'appariement par nom + refus sur nom inconnu suffit-il contre la
   dérive d'univers, ou faut-il figer la table et alerter sur écart ?
4. Un trou de série : refuser la lecture, ou porter un drapeau que le
   détecteur consulte ? Quel est le moins susceptible d'être ignoré ?
5. Note /5 sur cette décision, et ce qui manque pour 5.
