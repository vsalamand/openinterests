# Direction suivante · v3 après seconde revue · DRAFT pour décision

2026-08-31. v3 : instruit la seconde revue (3,5/5, GO WITH CONDITIONS
diligence). **Les 4 objections : VALID** — (1) mécanismes AVANT audit large →
le livrable devient `MECANISMES-ET-AUDIT.md`, couplé ; (2) l'antériorité à
Exp1 n'établit PAS la propreté (vérifié : le legacy a exploité des fenêtres
Binance ≥2023 via `backtest_structure --years 3`, V1→V5) → taxonomie
exploration / évaluation externe réservée / évaluation HL, la confirmation HL
étant le forward ; (3) « tick = vitesse de recherche acquise » RETIRÉ — la
latence dérive de l'horizon de chaque mécanisme, mesures OI sans supposer
l'observation du sens des positions ni des dealers ; (4) garanties de la
boucle rendues exécutables (sha épinglé, plafonds écrits, dossier ISOLÉ qui
ferme le trou « read-only peut lire les bougies de la période Holdout-2 »,
arrêt sur désaccord persistant plutôt qu'itération jusqu'au GO). Toujours une
note de direction, pas un protocole.

## Instruction des objections de la revue

1. **Disponibilité des historiques — VALID, et la vérification l'a établi.**
   La prémisse « le temps est le seul générateur de données » confondait les
   limites de `candleSnapshot` avec l'offre réelle. Vérifié par requêtes et
   échantillon (zéro achat, Holdout-2 intouché) : OI/funding/mark HL à
   ~1,1 s documenté depuis 2024-10-29 (Tardis, échantillon réel BTC
   2025-03-01) ; buckets S3 HL existants (403 vs contrôle 404) ; options
   Deribit depuis 2019 ; métriques Binance depuis 2020-09, gratuites.
   **Le choix exclusif « attendre 6 mois ou arrêter » est retiré.**
2. **Exploration vs confirmation — VALID.** « Brûlé » signifie : interdit
   pour la CONFIRMATION, pour toujours, quelle que soit la feature ou le
   fournisseur (une colonne nouvelle ne réinitialise pas la connaissance des
   résultats du marché). L'usage EXPLORATOIRE tracé (mécanismes,
   développement de candidats, registre des essais) redevient légitime — la
   confirmation exige des fenêtres jamais évaluées ou du forward. Chaque
   candidat devra porter son mécanisme documenté ET son historique de
   sélection.
3. **Calendrier présenté comme verdict — VALID.** Les dates (+3/+6 mois) et
   le « aucun chemin sous six mois » étaient prématurés : les échéances se
   justifient APRÈS le choix des candidats et de leur évaluabilité ; un banc
   scellé peut finir indéterminé ; la télémétrie opérationnelle (le système
   tourne-t-il) est séparée des performances scellées ; le coût de
   maintenance est une estimation, pas un zéro garanti.

## Précision de mandat intégrée

La machine devra réagir vite au price action et aux signaux options/spot/
perps. Conséquences tenues : la **latence de production dérive de la
demi-vie des mécanismes retenus** — elle sera spécifiée au protocole, pas
promise ici ; la vitesse de
recherche et la latence de production s'évaluent PAR MÉCANISME (horizon →
fraîcheur des flux requise → coût de traitement), jamais déduites de la
granularité des données ; les flux externes peuvent informer des ordres
directionnels HL sans mandat d'exécution ailleurs ; LLM hors du chemin des
ordres, inchangé.

## La direction recommandée · qualifier, puis choisir

**Phase 1 — audit de données à coût ~nul (1-2 semaines calendaires, ~1-2 j
de travail).** *(a)* Audit ponctuel gratuit Tardis : les 19 « premiers du
mois » 2024-11 → 2026-05, par instrument et par champ — couverture réelle,
délistés, unités (Holdout-2 : jamais échantillonné). *(b)* Échantillon
gratuit `options_chain` Deribit : champs réels (OI, IV, grecs ?).
*(c)* Demande d'accès AWS précise pour S3 HL (`asset_ctxs` d'abord — un
CSV/jour, coût de transfert faible) et devis Tardis complet. *(d)* La
collecte forward minimale continue sous les autorisations existantes.

**Phase 2 — mémo de direction v3, orienté décision.** Les classes de
mécanismes réellement soutenues par les données qualifiées (positionnement
OI/mark, microstructure L2, conditionnement options), chacune avec : coût
d'acquisition chiffré, fenêtres de confirmation disponibles (jamais
évaluées : externes pré-2024-05-19, ou forward), demi-vie attendue du signal
donc exigence de latence, complexité. **C'est là que Vincent choisit la
direction et le budget** — puis seulement vient un protocole, avec revue.

**La boucle reviewer a fait un cycle réel** (DOSSIER-001) ; ses garanties
sont désormais EXÉCUTABLES et non déclaratives : `scripts/review_loop.sh`
(sha de commit épinglé dans le brief, dossier isolé ne contenant que les
artefacts autorisés, `--sandbox read-only`, timeout et budget de tours
écrits, stdin fermé, arrêt sur erreur/désaccord). Un accord entre modèles
reste non-empirique.

## Prochain résultat décidable

Le mémo v3 de fin de phase 1 : soit au moins une classe de mécanismes tient
avec des données qualifiées et un chemin de confirmation propre → protocole ;
soit aucune ne tient à coût acceptable → la clause de clôture revient sur la
table, cette fois établie et non prématurée.

## Arbitrages Vincent — les seuls

1. **Budget données** : autoriser *(a)* la création/l'usage d'un compte AWS
   requester-pays pour `asset_ctxs` (transfert estimé : quelques dollars ;
   L2 : à deviser AVANT tout téléchargement) et *(b)* la demande de devis
   Tardis accès complet. **Aucun achat sans votre chiffre.**
2. **Accès VPS** pour le cron d'archivage (inchangé, toujours pendant).
3. **Valider la boucle reviewer** comme mécanisme permanent (bornée :
   lecture seule, budget de tours, dossiers versionnés).

Aucun capital de trading demandé. Holdout-2 scellé. Exp1/Exp2 closes.
