# Réponses des sièges — week-end intraday (weekend-intraday-v1)

**Round du 2026-08-23, 11:20-11:22 UTC, lens comex, 4/4 voix.**
Trace brute sur le VPS : `data/consult/2026-08-23-weekend-intraday-20260823T112015Z.out`,
sha256 `256e3a2625e81680`. Contexte soumis : 139 lignes, sha256
`f9aa4c31c918896c`, head effectif `44a7f3f`.

## Synthèse — ce qui converge (4/4)

1. **Le bug `in_window` (fenêtre funding fermée le week-end) est
   SÉPARABLE et se corrige tout de suite** — une restauration
   d'intention, pas une décision produit. En PR isolée, indépendante de
   la décision week-end (Grok), avec bump de ruleset + changelog daté
   (Claude, ChatGPT).
2. **Toute ouverture week-end de T6/T7/T8 se fait en BRAS TÉMOIN
   séparé** — option (b) de Q3, unanime : journalisé, tagué
   explicitement (`regime=weekend`), JAMAIS poolé avec la semaine,
   stratification obligatoire, N≥16 PAR bras avant toute lecture.
3. **Le risque de dénominateur (Q5) est réel et se neutralise
   mécaniquement par le bras séparé** : aucune carte week-end dans un
   dénominateur de semaine, dashboards séparés.
4. **Coût monétaire nul** (CFO, 4/4) : l'archive HL tourne déjà 24/7,
   le labo est sans LLM.

## Divergence à arbitrer

- **Grok (2/5)** : valeur nette négative tant que la persistance n'est
  pas démontrée — mesurer 4 semaines en témoin seul avant tout live.
- **Claude (4/5), ChatGPT, Gemini (3/5)** : ouvrir le témoin
  maintenant ; le goulot est N, chaque week-end perdu est
  irrécupérable, et un témoin ne « live » rien par construction.
- Les deux positions convergent en pratique : le témoin EST la mesure.
  La divergence porte sur le ton, pas sur l'acte.

## Ce que le cadrage n'avait pas vu (les corrections des sièges)

1. **[Claude/CTO] Le point 6 du doc était imprécis** : `now+1200`
   laisse DÉJÀ le dimanche 23:40-23:59 ouvert. La perte réelle est
   samedi 23:40-00:40 et dimanche 00:00-00:40 — pas « deux jours
   pleins de fenêtre funding ».
2. **[Claude/CTO] `context.py:22` saute les non-jours-de-semaine pour
   TOUTE la construction du contexte** : vérifier statiquement que
   T6/T7/T8 ne lisent aucun champ de contexte avant d'émettre un
   samedi, sinon émission sur contexte None/dégradé sans erreur — une
   panne silencieuse, la classe du jour.
3. **[Claude] T8 dépend des clusters HL OBSERVÉS** : compter leur
   densité week-end dans l'archive existante AVANT de promettre 28 %
   de fenêtre — si les liquidations sont rares le week-end, le gain
   réel est moindre. Audit à 0 $.
4. **[Claude] Le funding du samedi 00:00 UTC suit la clôture CME** —
   potentiellement un sous-régime distinct même du « week-end ».
5. **[ChatGPT] Risque de dérive adaptative** : ouvrir le week-end peut
   pousser à retoucher des seuils pour récupérer du taux. Verrou :
   aucune retouche de seuil avant N minimal par bras.
6. **[ChatGPT] Risque d'horloge** : tagger aussi `hour_bucket` pour ne
   pas confondre « week-end » avec « nuit ».
7. **[ChatGPT] Critères d'arrêt proposés** (niveaux à arbitrer par
   Vincent) : taux de cartes éligibles week-end < 25 % du taux semaine
   sur 4 semaines → coût d'attention > gain de N ; queues négatives
   week-end nettement plus grasses → régime toxique, on isole.
8. **[Gemini/CTO] La garde devrait être portée PAR LA FAMILLE**
   (`requires_ny_session` par famille), pas codée en dur dans le
   scanner global — le couplage fort est la cause racine du bug.
9. **[Gemini] Friction week-end** : multiplicateur de spread/slippage
   (~2,3×, le facteur mesuré) sur les cartes week-end, sinon des R
   théoriques inatteignables dans un carnet mince.

## Verbatim des quatre voix

### claude (claude-fable-5) — NOTE 4/5

- CEO : périmètre exemplaire (T1-T5 exclues par impossibilité, brief
  lecteur hors jeu, seuils réservés à Vincent).
- CPO : Q1 oui pour T6/T7/T8 en bras témoin ; coût d'attente chiffré —
  N est le goulot, barre à N≥16/bras, attendre 8 semaines = ~16
  événements de funding dominicaux jetés, irrécupérables, à coût nul.
  Q2 : le bug in_window est séparable — restauration d'intention,
  corriger maintenant.
- Risk : Q3 (b) bras témoin, jamais poolé avant N lisible ; le bump de
  version (a) s'applique EN PLUS pour le fix funding. Q4 régime
  distinct, jamais de moyenne commune ; mesurer le slippage à part.
  Q5 risque réel, neutralisé mécaniquement par (b).
- CTO : vérifier les dépendances de contexte de T6/T7/T8 (context.py
  saute les week-ends) ; point 6 imprécis (dimanche 23:40-23:59 déjà
  ouvert).
- CRO : zéro impact en shadow ; un edge funding 7j/7 documenté serait
  un différenciateur rare.
- CDO : marquage visuel « weekend » dès le bras témoin.
- CFO : coût marginal 0 $, meilleur ratio du projet.
- 3 améliorations : (1) fix in_window immédiat + bump ruleset ;
  (2) bras témoin weekend T6/T7/T8 stratifié, friction mesurée à part,
  revue à N≥16 ; (3) audit préalable gratuit (dépendances de contexte
  + densité clusters HL week-end).

### chatgpt

- CPO Q1 : oui, ouvrir, uniquement T6/T7/T8, forme « expérimentale
  stratifiée » ; le risque produit principal est la confusion de
  lecture, pas le bruit. Critères d'arrêt non-discutables proposés
  (taux < 25 % du taux semaine sur 4 semaines ; queues négatives ;
  charge mentale +28 % si un humain doit regarder).
- CPO Q2 : séparable, corriger tout de suite — incohérence
  d'implémentation, 28 % d'opportunités perdues sur le seul setup
  survivant OOS.
- Risk Q3 : (b) puis merge conditionnel ; bump + changelog
  obligatoires ; compteurs séparés jusqu'à N lisible par bras.
- Risk Q4 : régime distinct, interdiction de moyenne commune au début.
- Risk Q5 : risque élevé si mélange ; dashboards séparés + seuils de
  décision par régime (N≥16 par bras).
- Non vu : dérive adaptative (verrou : pas de retouche de seuil avant
  N minimal) ; risque d'horloge (tagger hour_bucket).

### gemini — NOTE 3/5

- CEO : excellent cadrage empirique, découpage session/flux correct.
- CPO : ne pas corriger l'effet de bord coûte 28 % d'échantillonnage
  sur le seul setup validé, ~2 semaines de retard par mois.
- Risk : stratification obligatoire + bras témoin séparé (WE_ARM) pour
  ne pas corrompre le dénominateur.
- CTO : défaillance silencieuse issue d'un couplage fort ; la garde
  doit être portée par la famille (requires_ny_session), pas codée en
  dur dans le scanner.
- CRO : +28 % de cadence d'acquisition N raccourcit la validation.
- CDO : mention explicite « week-end / low depth » si publication un
  jour.
- CFO : 0 $, maximisation d'une charge fixe.
- 3 améliorations : hotfix in_window immédiat ; isolement strict en
  bras témoin tagué ; multiplicateur de friction ×2,3 sur les cartes
  week-end.

### grok — NOTE 2/5

- CEO : ouvrir sans plan chiffré = dérive certaine ; l'attente coûte
  28 % de données sur T6-T8, retard 4-6 semaines sur N=16.
- CPO : +28 % réel mais tape 2,3× plus mince → taux de setups viables
  en baisse ; valeur nette négative tant que la persistance n'est pas
  démontrée sur bras témoin.
- Risk : bras séparé obligatoire, régime distinct à stratifier dès le
  départ.
- CTO : fix funding en 2 lignes ; le vrai risque est la dette
  silencieuse si les logs weekday/weekend se mélangent sans flag.
- CRO : le +28 % n'accélère pas la barre de persistance sans signal
  mesurable.
- CDO : gagnant si la rareté est compensée par la clarté.
- CFO : coût quasi nul, mais le temps d'analyse est le vrai coût.
- 3 améliorations : flag weekend + bras témoin avant tout live ;
  mesurer taux de setups et Sharpe 4 semaines en shadow sur T6-T8
  seulement ; fix funding en PR isolée, indépendante de la décision.
