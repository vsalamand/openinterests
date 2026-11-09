# Experiment #1 · Verdict C2 · 2026-08-31

**KILL — K1.** Aucune hypothèse ne franchit l'écran de continuation N1
(`R_an > 0` et `SR > 0,3` en ponctuel, modèle pessimiste × pire des deux
modèles de stop). Protocole : ROADMAP-V5.2 gelée (sha256 `4632e956…`),
regards journalisés dans `docs/v5/LOOKS.jsonl`, lecture complète dans
`docs/v5/C2-research-readout.json`.

## Les chiffres qui décident (fenêtre research 2024-05-20 → 2025-08-31)

| | modèle qui décide (pessimistic × pire stop) | optimistic (borne haute) | statut N1 |
|---|---|---|---|
| **H1 tendance** | R_an **−29,2** · SR −0,34 · hi90 +0,59 | R_an −13,2 à −4,7 | **Éliminée** (non réfutée) |
| **H2 reversal** | R_an **−63,8** · SR −1,26 · hi90 **−0,19/−0,29 < +0,3** | R_an −41,0 à −26,1 | **RÉFUTÉE** |
| **C0 témoin** (bêta de régime) | R_an **+100,2** · SR +1,13 | R_an +129,1 | — (témoin) |

## Les trois faits que le dispositif a achetés, pour 4 346 $ de rien

1. **Ce n'est pas la friction.** H1 est négative sous le modèle *optimiste*
   (zéro slippage, fill à la clôture du signal) : le signal brut lui-même
   perd sur cette fenêtre. Aucune sonde maker, aucun raffinement d'exécution
   ne l'aurait sauvé.
2. **H2 est réfutée au sens fort** : borne haute 90 % du SR sous +0,3 sous les
   deux modèles de stop. Le fade de sur-réaction 4h contre le régime, tel que
   figé, ne porte rien.
3. **Le témoin bête a écrasé les deux hypothèses.** Être long le panier quand
   `close_1d > SMA50` a rendu ~+0,28-0,34R par position sur la fenêtre. Toute
   la valeur de 2024-2025 était le bêta de régime — exactement ce que C0
   existait pour révéler (sans lui, un H1 « positif » aurait été du bêta
   déguisé et nous l'aurions appelé un edge).

## Lecture honnête, dans les deux sens

- Les caractéristiques opératoires pré-enregistrées de C2 (§5.2) disent
  qu'une bonne hypothèse échoue ~25-30 % du temps par manque de puissance.
  **Un K1 ne prouve pas l'absence d'edge.** Mais ici les estimations
  ponctuelles sont négatives sous les trois modèles de fill — ce n'est pas un
  échec de puissance sur la continuation, dont la barre était très basse.
- La clause de clôture §5.5 : aucune indéterminée à estimation ponctuelle
  au-dessus de la barre → **arrêt d'Experiment #1**. « H1/H2 figées ne portent
  pas d'edge au-dessus du témoin de régime sur ce substrat » **est le
  résultat.** D et E ne tournent pas (elles valident un C2 positif).

## Anomalies déclarées

- **Budget de regards : 4 exécutions journalisées pour 3.** Regard 1 = C2
  initial (L=4 par erreur — le prereg fixait L=14 dérivé de C1) ; regard 2 =
  la correction ; regards 3-4 = l'instrumentation a compté la publication
  obligatoire des modèles realistic/optimistic de la MÊME évaluation comme
  des exécutions séparées. Sans conséquence : la correction α/(k×m) ne borne
  que les ACCEPTATIONS, et il n'y en a aucune. Leçon d'outillage pour
  Experiment #2 : une évaluation = un regard, quel que soit le nombre de
  modèles publiés.
- **Funding partiellement backfillé au moment du run** : les coins manquants
  ont contribué 0. Sens du biais : OPTIMISTE (un coût manquant) — le verdict
  K1 y est robuste ; le +100R du témoin pourrait en être réduit.
- Suite legacy : 95 échecs pré-existants sur ce Mac (Python 3.9 vs syntaxe
  3.10+) — environnemental, vérifié sur arbre propre, aucun lien.
- C0 : après expiration (60 bougies), la ré-entrée attend un nouveau
  basculement de régime — l'exposition du témoin est donc PARTIELLE, son
  +100R est une borne basse. Renforce le fait 3.

## Ce que ce verdict ne décide pas

Le choix d'Experiment #2. Les données achetées par #1 — 2,27 M de bougies
archivées et croissantes, le moteur golden-pinned, l'univers point-in-time,
et le fait mesuré « le bêta de régime domine ce substrat » — sont l'actif de
départ de cette décision, qui appartient à Vincent (retour à l'objectif
supérieur, architecture champion/challenger).
