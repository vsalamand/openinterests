# Direction suivante · proposition du builder · DRAFT pour revue

2026-08-31, après clôture d'Exp1 (K1) et Exp2 (E2-K1). **Note de direction,
pas un protocole** — le protocole du banc viendrait après, en revue séparée.
Rien n'est lancé, aucun capital demandé, Holdout-2 reste scellé.

## 1. Ce qui limite aujourd'hui, factuellement

- **Les données propres sont quasi épuisées.** Research-1 : brûlée (4 regards
  Exp1). Research-2 : brûlée (1 regard Exp2, réfutation). Il reste Holdout-2
  (0,25 an, scellé — SE(SR) = 2,0 : incapable de screener quoi que ce soit
  seul) et le forward. **Le seul générateur de données propres restant est le
  temps.**
- **Deux kills ont déplacé le prior.** Les signaux prix simples (tendance,
  reversal, timing de régime) n'ont pas passé des écrans pourtant faibles, et
  la friction n'était pas le tueur — les signaux l'étaient. Le seul fait
  encore debout est descriptif : le filtre de régime divise les pertes par
  2,3× (façonnage du risque, pas alpha).
- **Les flux non-backfillables ont 0 jour d'historique.** OI, mark, funding
  cross-venue : collecte ouverte le 2026-08-31. À +6-12 mois, des hypothèses
  de POSITIONNEMENT deviennent testables pour la première fois — la classe
  que le calendrier de données interdisait jusqu'ici.
- **La multiplicité est au prix fort.** Dépenser une hypothèse maintenant,
  c'est la dépenser au coût maximal (elle durcit tous les seuils futurs) pour
  la puissance minimale (pas de fenêtre propre pour la juger).
- **Infra** : le cron d'archivage VPS n'est pas déployé — le forward ne
  s'accumule aujourd'hui que si le builder le lance à la main.

## 2. La direction recommandée : l'observatoire + le banc d'ombre

**Le constat qui décide : il n'existe plus de chemin rapide qui ne soit pas de
l'auto-tromperie.** Toute hypothèse jugée sur les fenêtres brûlées est
contaminée ; Holdout-2 seul est impuissant ; aucun candidat survivant
n'autorise un pari borné. Les choix réels sont **patient** ou **stop**.

Le patient, en deux pièces minimales :

1. **L'observatoire** — automatiser la collecte forward sur le VPS (cron
   quotidien : bougies 4h/1d/1h, funding ; horaire : OI, mark,
   `predictedFundings`) avec intégrité dans `health_check`/watchdog. Un cron,
   un journal, un contrôle — pas une plateforme.
2. **Le banc d'ombre** — un petit nombre FIXE de candidats pré-enregistrés
   **avant que leurs données de jugement existent**, signaux journalisés en
   avant par le VPS sans jamais être lus, jugés à des dates fixées d'avance
   (calendrier de regards pré-enregistré : +3 mois = réfutation/qualité,
   +6 mois = décision). C'est le design anti-contamination le plus fort qui
   existe : **les données de jugement n'existent pas encore au moment du
   gel.** Et c'est la graine minimale du champion/challenger — sans exécuteur,
   sans capital, sans plateforme.

**Pourquoi ça mérite son coût** : ~2 jours de travail une fois, ~0 $ et ~0
intervention ensuite ; chaque mois écoulé fait baisser SE(SR) (2,0 → 1,41 à
+6 mois → 1,0 à +12) ET fait exister l'historique de positionnement.
L'alternative « stop » ne coûte rien mais abandonne l'actif composé au moment
exact où il commence à composer. Le choix des candidats du banc est une étape
séparée (revue adversariale, puis gel) — il n'est pas décidé ici.

## 3. Minimum de travail

| | Effort | Rien d'autre |
|---|---|---|
| Cron VPS + intégrité observatoire | 0,5-1 j | préalable à tout, y compris à un stop-avec-option |
| Journalisation du banc (signaux gelés, jamais lus) | 0,5-1 j | déterministe, zéro LLM |
| Prereg du banc (candidats + calendrier + gates), après revue | 0,5 j | |
| **Total, puis la machine tourne seule** | **~2 j** | |

## 4. Le prochain résultat décidable

- **Gate opérationnel, ~2026-10-01** : l'observatoire a tourné 30 jours sans
  intervention, zéro jour manquant. Échec → réparer ou stop infra.
- **Premier regard pré-calé, 2026-12-01** : réfutation/continuation par
  candidat, sur des données **nées après le gel**. C'est là que se décide
  continuer / réorienter / arrêter — pas avant, pas après.

## 5. Les seuls arbitrages de Vincent

1. **Patient vs clôture** — la décision stratégique. Si l'exigence est un
   time-to-live < 6 mois, la réponse honnête est : ce chemin n'existe pas —
   c'est la clause de clôture.
2. **Accès VPS** (ou autorisation de déployer via le runner au retour du
   quota Actions) pour le cron.

Aucun capital demandé. Aucun changement de mandat. Holdout-2 reste scellé.
