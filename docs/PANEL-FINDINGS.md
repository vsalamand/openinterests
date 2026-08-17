# Panel findings — the register

Created 2026-08-07, after Fable's verdict on the brief: *« trois panels,
corrections identiques, zéro appliquée : le produit ne s'améliore plus, il
se réimprime »*. The bottleneck was never "what to fix" — the findings are
precise and cost nothing. It is that **nothing forced a finding to a
verdict**. They lived in a build session, and a session ends.

## The rule

Every panel finding gets a row here within the round that raised it, and a
row leaves `open` only by one of three verdicts:

- **fixed** — with the PR that did it AND the test that keeps it fixed;
- **refused** — with the reason (a finding can be wrong, or right and not
  worth it);
- **deferred** — with what unblocks it (usually the round-1 verdict, for
  anything touching plan geometry or emission).

A finding that reappears while its row says `fixed` is a **regression**,
not a new finding. The open list is fed back into the panel prompt so the
reviewers can say so themselves.

**The register maintains itself.** Every reviewer ends with a machine-
readable `REGISTRE:` block citing the IDs it saw again and declaring what
is genuinely new; `analysis/findings.py` merges the day's panel files into
this file right after the panel runs. Nobody has to remember — which is
the only reason it will still be true in a month.

**"Maintains itself" needed a second leg, and it was missing** (found
2026-08-09, weekly review): the VPS can only JOURNAL — its tree resets
every run — so the fold-in into THIS file (`--apply --from-backup`,
reading `findings.jsonl` off the nightly `vps-data-backup` branch) is a
DEV-SESSION step, and nobody had run it since 2026-08-07/08. `report.yml`'s
own findings-journal dump was silently printing empty the whole time too
(a grep matching the wrong round-id shape, fixed the same day, PR #209) —
so the gap was invisible on the one surface built to catch it. Result: ~800
un-triaged rows landed in one `--apply` call, spanning three days of preview
and scheduled rounds. Applied as-is rather than held back further (an
un-triaged backlog beats a silently discarded one), with the cheap,
mechanical cleanup done in the same pass — exact-text duplicates collapsed,
one row (B-16) closed against a fix that landed the same day. The rest are
real, freshly-open rows now, not a mess to apologize for. The ship skill
already NAMES `--apply --from-backup` as a standing step (it has since
2026-08-07) — the gap was never the instruction, it was that nothing made
its absence visible between ship loops. That half is now covered: the
report.yml fix means an empty findings-journal section in the weekly dump
is a real signal again, not a permanently-broken query pretending to be
one.

The `Raised` column is written by the machine: `first → last (n×)`. A
finding on its sixth round is not an opinion, it is a number — and `n`
counts ROUNDS, not citations: three vendors naming one defect in one round
is one round. It counted per vendor until 2026-08-08, which inflated the
very number the deferral decisions quote, so rows raised before that date
read a little high. Matching two findings by their WORDS across rounds was
built the same day and reverted the same day: *"le ratio est absent"* and
*"le ratio est faux"* overlap 0.67 and name opposite bugs, while two honest
paraphrases of one defect overlap 0.57. Within a round the vendors' three
phrasings still merge; across rounds a duplicate row is the cost we accept,
because the alternative is a defect swallowed with no row and no ID.

**A closed row that is later REVERSED or SUPERSEDED says so, in the row
itself.** Since 2026-08-07 the closed rows travel to the reviewers verbatim,
under "if you see this again, cite its ID as a regression" — so a row
describing behaviour the code no longer has does not merely age badly, it
instructs the panel to file the CURRENT product as a regression. Four rows
needed this within a day of the feed shipping (V-09 on its plan side,
K-15/K-17/K-21 on the dated close).

**No closed row without a guard, and the suite enforces it**
(`test_no_closed_row_is_closed_on_nothing`, 2026-08-08). Forty-four rows
said `fixed` and named nothing — all the oldest, written before this rule
existed, closed on my word. That is precisely what produced the two
check-in regressions the same morning: a fix nobody could re-check. Three
verdicts are legitimate and there is no fourth: a NAMED test, `judgement`
(taste or prose — it WILL come back, which is information), or
`SUPERSEDED` (the behaviour is gone, said out loud because closed rows
travel to the reviewers verbatim).

**No row without a "test that closes it."** That column is the point of
the register: a fix with no test is a fix with a re-offence date. When no
test can exist (taste, prose, a judgement call), write `judgement` — and
accept that this one WILL come back, which is information too.

**Grooming 2026-08-17 — most of the open list is DORMANT, not stale.**
The reader product went into shadow (2026-08-15) then shadow-zero cost
(2026-08-16): brief generation, the judge and daily panels all stopped.
~650 of the ~830 open rows — the whole `Open — brief` and `Open —
check-in` sections, most of `Open — chart`, and about a third of `Open —
dashboard` — describe something that only a generated brief or a running
panel could ever recur or re-verify. None of that is `fixed` (nobody
checked) or `refused` (nobody decided against it), so none of it was
closed; each affected section now says so explicitly, with the unblock
condition (`docs/PLAN-FINIR.md`'s shadow exit). `Open — trading agent`
and most of `Open — dashboard` are unaffected — that product keeps
running through the shadow.

---

## Open — brief

**DORMANT since 2026-08-15/16** (grooming pass 2026-08-17, not a verdict on
any individual row): the reader product entered shadow (brief bot stops
publishing) then shadow-zero cost (generation, judge and daily panels ALL
stopped). Every row below describes prose/state in a GENERATED brief;
with nothing generating, none can recur, regress, or be re-verified —
they are neither fixed nor refused, just unreachable until the shadow
exits (`docs/PLAN-FINIR.md`). Left open rather than closed on nothing,
per this file's own rule.

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| B-34 | Mur ask 64 900 non confronté au LVN/wall 64 600 dans le plan long | 2026-08-09-swing (1×) | (à définir) |
| B-33 | Notation A/B/C (“Setup B/C”, “best setup… B, moderate”) viole la contrainte “pas de grades/probas subjectives”. | 2026-08-09-swing (1×) | (à définir) |
| B-32 | track record des setups (W/L, R moyen) absent de cette édition alors qu'il figurait avant | 2026-08-09-swing (1×) | (à définir) |
| B-31 | IV front citée comme signal alors que l'expiry meurt 16h avant le close qui décide le trigger | 2026-08-09-swing (1×) | (à définir) |
| B-30 | légende ◆ orpheline : le symbole n'apparaît dans aucune ligne de niveaux | 2026-08-09-swing (1×) | (à définir) |
| B-29 | bias check fondé sur « whales net long 58.1 M$ » avec seulement 3 positions échantillonnées | 2026-08-09-swing (1×) | (à définir) |
| B-28 | lecture fausse : z-score 1.23 étiqueté « outside normal variation » alors que <2 est normal | 2026-08-09-swing (1×) | (à définir) |
| B-27 | le plan ignore le mur ask 64 900 (125 BTC persistant) posé 100 pts sous le trigger long 65 000 | 2026-08-09-swing (1×) | (à définir) |
| B-26 | ΔOI sur bougie de trigger manquant pour valider continuation vs stop-run | 2026-08-07 (1×) | (à définir) |
| B-25 | seuil de passage Setup B → A jamais chiffré | 2026-08-07 (1×) | (à définir) |
| B-24 | timeline events demain absente du plan d’exécution | 2026-08-07 (1×) | (à définir) |
| B-23 | Artefact d'affichage '+1' colle aux labels de niveaux cles (prior day high +1, vwap +1) | 2026-08-07 (1×) | (à définir) |
| B-22 | Asymétrie des plans : bear sans Confirmation, invalidation sur EMA mobile | 2026-08-07 (1×) | (à définir) |
| B-21 | ΔOI sur la bougie de trigger toujours absent malgré demande panel précédent | 2026-08-07 (1×) | (à définir) |
| B-20 | Aucune règle de gestion de position à travers l'expiry 08:00 UTC | 2026-08-07 (1×) | (à définir) |
| B-19 | Labels artefacts « +1 » et POC collés aux bords de value area (weekly et session) — pipeline profil suspect | 2026-08-07 (1×) | (à définir) |
| B-18 | Contradiction non réconciliée : GEX pinning + max pain 65,000 vs plan bull breakout avant expiry | 2026-08-07 (1×) | (à définir) |
| B-17 | Stop bull à 0.15% incompatible avec évaluation en clôture 4h — risque affiché sous-estimé, R:R 4.2 fictif | 2026-08-07 (1×) | (à définir) |

*(empty — every finding raised through 2026-08-07 has a verdict. New ones
arrive here automatically, from the reviewers' own REGISTRE blocks.)*

## Open — trading agent

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| A-185 | La ligne des prix spot sous EXPOSURE est redondante avec la carte en position et charge l'en-tête. | 2026-08-08-preview (1×) | (à définir) |
| A-184 | En-tête "Trading agent" redondant avec l'expéditeur Telegram | 2026-08-08-preview (1×) | (à définir) |
| A-183 | Carte ETH LONG à payoff +0,4R pour 1R risqué, sans flag | 2026-08-08-preview (1×) | (à définir) |
| A-182 | Unités d'expiry mixtes (⏳3d vs ⏳45h) sans convention | 2026-08-08-preview (1×) | (à définir) |
| A-181 | IN POSITION sans distances % vers TP/SL : le SL BTC (-1,5%) est plus proche que le "next" affiché (-1,7%) | 2026-08-08-preview (1×) | (à définir) |
| A-180 | Absence de bloc « changé aujourd’hui » titré | 2026-08-08 (1×) | (à définir) |
| A-179 | Statut « no fill » ambigu dans le bloc TODAY (expiré vs annulé) | 2026-08-08 (1×) | (à définir) |
| A-178 | Ordre au R:R irréaliste (15.8R) transmis sans filtrage hors borne 2-8 | 2026-08-08 (1×) | (à définir) |
| A-177 | Conflit non tagué sur BTC SHORT 63,300 sous le stop du LONG actif | 2026-08-08 (1×) | (à définir) |
| A-176 | Espérance négative (6W/16L, -0.55R) affichée sans alerte ni recommandation de pause | 2026-08-08 (1×) | (à définir) |
| A-175 | BTC SHORTs sous le SL du LONG actif non tagués comme reversals | 2026-08-08 (1×) | (à définir) |
| A-174 | « expired +0.18R » ambigu : expiration d'ordre vs time-stop de position non distingués | 2026-08-08 (1×) | (à définir) |
| A-173 | R:R 15,8 hors bande 2–8 toujours transmis sans filtrage | 2026-08-08 (1×) | (à définir) |
| A-172 | Espérance négative aggravée (6W/16L, -0,55R) toujours sans alerte | 2026-08-08 (1×) | (à définir) |
| A-171 | Régression : ordre R:R 0,37 (ETH LONG 1 955) retransmis malgré filtre <1,0 précédemment appliqué | 2026-08-08 (1×) | (à définir) |
| A-170 | +2 more sans distance ni R, total WAITING non vérifiable | 2026-08-07-preview (1×) | (à définir) |
| A-169 | « ← next » et ⚠ dispersés, pas de tri par proximité de déclenchement | 2026-08-07-preview (1×) | (à définir) |
| A-38 | **RÉGRESSION** (corrigé en 08-07 (r11)) — "+28.4R agrégé WAITING incohérent avec la somme des →R individuels (12.5R)" — EXPOSURE counts every waiting card (a truncated risk figure is worse than none) while the queue shows five, so the total was unverifiable | 2026-08-07-preview (1× depuis la correction) | `test_the_waiting_queue_says_what_it_left_out` — the queue names what it dropped (`+2 more, further from spot`). No silent caps: either the aggregate lies or the list says what it left out |
| A-168 | La flèche → dans EXPOSURE (payoff agrégé si tous TP) n'est pas légendée | 2026-08-07-preview (1×) | (à définir) |
| A-167 | Le tri WAITING par proximité n'affiche pas la distance absolue, rendant l'ordre (et le ← next) non vérifiable d'un coup d'œil | 2026-08-07-preview (1×) | (à définir) |
| A-166 | Registre vide : aucun ID existant, suivi post-mortem non initialisé | 2026-08-07-preview (1×) | (à définir) |
| A-165 | Délais ⏳ en trop : proximité exprimée par distance % uniquement | 2026-08-07-preview (1×) | (à définir) |
| A-164 | Hiérarchie absente : engagé et attente non classés par déclenchement prix | 2026-08-07-preview (1×) | (à définir) |
| A-163 | flèche « risk 2R → +3.5R » sans libellé, sens à deviner | 2026-08-07-preview (1×) | (à définir) |
| A-162 | absence d'horodatage du snapshot de prix | 2026-08-07-preview (1×) | (à définir) |
| A-161 | ⏳ non défini et utilisé dans deux contextes (position vs ordre en attente) | 2026-08-07-preview (1×) | (à définir) |
| A-160 | « invalidated -1.00R » ambigu : fill+stop ou annulation d'ordre non rempli ? | 2026-08-07-preview (1×) | (à définir) |
| A-159 | +28.4R agrégé WAITING incohérent avec la somme des →R individuels (12.5R) | 2026-08-07-preview (1×) | (à définir) |
| A-158 | Section TODAY et record global en trop, diluent focus live | 2026-08-07-preview (1×) | (à définir) |
| A-157 | Délai jusqu'au prochain trigger absent, décision impossible en 5s | 2026-08-07-preview (1×) | (à définir) |
| A-156 | Hiérarchie cassée par shorts WAITING en conflit avec longs ouverts | 2026-08-07-preview (1×) | (à définir) |
| A-155 | « risk 7R » pour les ordres en attente conflate risque potentiel et risque engagé | 2026-08-07-preview (1×) | (à définir) |
| A-154 | Durées « 21h/4d » non étiquetées (âge de la position ou expiration de l'ordre ?) | 2026-08-07-preview (1×) | (à définir) |
| A-153 | « 1.2R » sur chaque carte ambigu entre risque et gain visé, devrait s'écrire « → +1.2R » | 2026-08-07-preview (1×) | (à définir) |
| A-152 | Conflits ⚠ vs LONG sans règle de résolution (hedge ou fermeture ?) — info manquante pour décider | 2026-08-07-preview (1×) | (à définir) |
| A-151 | Signe/précision des % de distance en WAITING ambigus, « +0.0% » masque l'écart réel au trigger | 2026-08-07-preview (1×) | (à définir) |
| A-150 | Absence d’indicateur de déclenchement prioritaire pour les attentes | 2026-08-07-preview (1×) | (à définir) |
| A-149 | Section TODAY et record perturbent la lecture du livre de positions | 2026-08-07-preview (1×) | (à définir) |
| A-148 | Conflits directionnels non hiérarchisés entre positions ouvertes et en attente | 2026-08-07-preview (1×) | (à définir) |
| A-147 | Record cumulé sans période de référence | 2026-08-07-preview (1×) | (à définir) |
| A-146 | Convention des % de distance en WAITING (signe) non explicite | 2026-08-07-preview (1×) | (à définir) |
| A-145 | Aucun flag quand le prix approche le stop d'une position ouverte | 2026-08-07-preview (1×) | (à définir) |
| A-144 | Valeur « xR » par ligne ambiguë (risque vs reward vs ratio) | 2026-08-07-preview (1×) | (à définir) |
| A-143 | Header EXPOSURE incohérent avec les listes (7 waiting vs 5 lignes, +28.4R invérifiable) | 2026-08-07-preview (1×) | (à définir) |
| A-142 | Mention « nothing filtered » inutile et répétitive | 2026-08-07-preview (1×) | (à définir) |
| A-141 | Densité de ligne excessive, lisibilité mobile dégradée | 2026-08-07-preview (1×) | (à définir) |
| A-140 | Hiérarchie des triggers et add-on non priorisée pour lecture 5 s | 2026-08-07-preview (1×) | (à définir) |
| A-139 | 5 cartes ⚠ R:R hors norme ou opposées à positions ouvertes | 2026-08-07-preview (1×) | (à définir) |
| A-138 | Conflits LONG/SHORT simultanés sur BTC et ETH non résolus | 2026-08-07-preview (1×) | (à définir) |
| A-137 | Signe des % de distance à l'entrée non explicite (au-dessus/en-dessous) | 2026-08-07-preview (1×) | (à définir) |
| A-136 | Légende footer trop longue et jargonneuse pour mobile | 2026-08-07-preview (1×) | (à définir) |
| A-135 | Symbole ⚠ ambigu : couvre à la fois R:R hors bornes et conflit directionnel | 2026-08-07-preview (1×) | (à définir) |
| A-134 | Warnings non expliqués ni priorisés | 2026-08-07-preview (1×) | (à définir) |
| A-133 | Position nette absente pour décision rapide | 2026-08-07-preview (1×) | (à définir) |
| A-132 | Hiérarchie absente : waiting conflictuels avant résolution ouverts | 2026-08-07-preview (1×) | (à définir) |
| A-131 | Footer : légende ⚠ en une phrase dense de jargon, record de perfs noyé dedans | 2026-08-07-preview (1×) | (à définir) |
| A-130 | Conflit carte opposée (BTC SHORT next vs LONG ouvert) signalé mais conséquence au fill non explicitée | 2026-08-07-preview (1×) | (à définir) |
| A-129 | Conflits direction (LONG ouvert vs SHORT waiting) non mis en avant visuellement | 2026-08-07-preview (1×) | (à définir) |
| A-128 | Explication ⚠ et record en bas = information superflue | 2026-08-07-preview (1×) | (à définir) |
| A-127 | Risque cumulé net absent, seulement par carte | 2026-08-07-preview (1×) | (à définir) |
| A-126 | Hiérarchie TODAY avant IN POSITION nuit à la lecture rapide | 2026-08-07-preview (1×) | (à définir) |
| A-125 | Record 5W/16L noyé en fin de ligne de légende | 2026-08-07-preview (1×) | (à définir) |
| A-124 | Sens des % de distance au trigger ambigu en WAITING | 2026-08-07-preview (1×) | (à définir) |
| A-123 | Durées (21h/4d) sans étiquette — expiration non explicite | 2026-08-07-preview (1×) | (à définir) |
| A-122 | Légende ⚠ : une ligne dense et jargonneuse, illisible sur mobile | 2026-08-07-preview (1×) | (à définir) |
| A-121 | Header annonce 7 waiting/+28.4R mais 5 cartes listées (somme 12.5R) | 2026-08-07-preview (1×) | (à définir) |
| A-120 | Temps restant incohérent entre positions (certains absents) | 2026-08-07-preview (1×) | (à définir) |
| A-119 | R:R hors 2-8 pour 4 trades sans filtre ni alerte prioritaire | 2026-08-07-preview (1×) | (à définir) |
| A-118 | Conflits non résolus sur 2 trades waiting (BTC/ETH shorts) | 2026-08-07-preview (1×) | (à définir) |
| A-117 | Bruit mineur : -0.0R, double marquage ⚠ inline + footer | 2026-08-07-preview (1×) | (à définir) |
| A-116 | Prix spot courant absent, distances invérifiables | 2026-08-07-preview (1×) | (à définir) |
| A-115 | Ordres WAITING avec R:R hors bande 2–8 restent armés sans statut (rejet prévu ?) | 2026-08-07-preview (1×) | (à définir) |
| A-114 | Flag "conflict" sans indication de l'action au déclenchement (hedge/annulation/blocage) | 2026-08-07-preview (1×) | (à définir) |
| A-113 | Record historique superflu en mode calibration | 2026-08-07-preview (1×) | (à définir) |
| A-112 | Durées manquantes sur plusieurs ordres en attente | 2026-08-07-preview (1×) | (à définir) |
| A-111 | Lisibilité mobile faible : lignes denses et symboles | 2026-08-07-preview (1×) | (à définir) |
| A-110 | Hiérarchie absente : ouvertes pas prioritaires | 2026-08-07-preview (1×) | (à définir) |
| A-109 | Précision décimale excessive (1,903.55, -0.0R) nuit au scan mobile | 2026-08-07-preview (1×) | (à définir) |
| A-108 | Expiration "18h left" affichée sur certains waiting seulement | 2026-08-07-preview (1×) | (à définir) |
| A-107 | WAITING sans tri/distance explicite : impossible de savoir quel trigger vient en premier | 2026-08-07-preview (1×) | (à définir) |
| A-106 | TODAY (historique) placé avant IN POSITION (engagé) | 2026-08-07-preview (1×) | (à définir) |
| A-105 | Flags "conflict" sans indiquer la conséquence au fill (hedge/annulation/sortie) | 2026-08-07-preview (1×) | (à définir) |
| A-104 | R:R hors 2-8 répété sans regroupement | 2026-08-07-preview (1×) | (à définir) |
| A-103 | Conflits marqués sans explication ni impact | 2026-08-07-preview (1×) | (à définir) |
| A-102 | Aucun score cumulé visible en tête du message | 2026-08-07-preview (1×) | (à définir) |
| A-101 | Ordre add-on avec R:R 0.4 affiché au lieu d'être bloqué par la règle 2–8 | 2026-08-07-preview (1×) | (à définir) |
| A-100 | Record donne avg -0.59R mais pas le P&L cumulé total en R | 2026-08-07-preview (1×) | (à définir) |
| A-99 | Pourcentages en WAITING ambigus (distance au trigger non explicitée) et tri par proximité non annoncé | 2026-08-07-preview (1×) | (à définir) |
| A-98 | Aucun risque agrégé (R total exposé si tous les ordres se remplissent) | 2026-08-07-preview (1×) | (à définir) |
| A-97 | Add-on non rattaché visuellement aux positions | 2026-08-07-preview (1×) | (à définir) |
| A-96 | R:R hors norme non justifié ni masqué | 2026-08-07-preview (1×) | (à définir) |
| A-95 | Conflits ⚠ sans explication, bloque la décision | 2026-08-07-preview (1×) | (à définir) |
| A-94 | Prix courant du marché jamais affiché explicitement, seulement déductible | 2026-08-07-preview (1×) | (à définir) |
| A-93 | Résolutions du jour (no fill, invalidated) sans titre de section — bloc "changé aujourd'hui" à formaliser | 2026-08-07-preview (1×) | (à définir) |
| A-92 | WAITING non trié par distance au trigger, pas de marqueur "prochain déclenchement" | 2026-08-07-preview (1×) | (à définir) |
| A-91 | Ordres en attente avec R:R hors politique (0.4, 1.2) listés comme actifs au lieu d'être rejetés | 2026-08-07-preview (1×) | (à définir) |
| A-90 | Flags "⚠ conflict" sans expliquer le conflit ni l'action attendue | 2026-08-07-preview (1×) | (à définir) |
| A-89 | Ordre de déclenchement temporel manquant | 2026-08-07-preview (1×) | (à définir) |
| A-88 | Pas de synthèse P&L/exposition totale | 2026-08-07-preview (1×) | (à définir) |
| A-87 | Score cumulé très négatif (5W/16L) relégué en pied de message | 2026-08-07-preview (1×) | (à définir) |
| A-86 | Aucune taille de position ni risque en capital affiché | 2026-08-07-preview (1×) | (à définir) |
| A-85 | Dénouements du jour affichés en tête sans en-tête, avant les positions engagées | 2026-08-07-preview (1×) | (à définir) |
| A-84 | Lignes trop denses, aération insuffisante mobile | 2026-08-07-preview (1×) | (à définir) |
| A-83 | R:R hors 2-8 sans filtre visible | 2026-08-07-preview (1×) | (à définir) |
| A-82 | Conflits ⚠ non expliqués | 2026-08-07-preview (1×) | (à définir) |
| A-81 | Temps restant absent sur 4 ordres waiting | 2026-08-07-preview (1×) | (à définir) |
| A-80 | "no fill" redondant avec l'ordre toujours listé en WAITING | 2026-08-07-preview (1×) | (à définir) |
| A-79 | Événements du jour sans titre de bloc et incomplets (fills absents) | 2026-08-07-preview (1×) | (à définir) |
| A-78 | Ordres armés avec R:R hors politique 2–8 sans justification | 2026-08-07-preview (1×) | (à définir) |
| A-77 | WAITING non trié par proximité du déclenchement | 2026-08-07-preview (1×) | (à définir) |
| A-76 | "⚠ conflict" n'identifie pas la position en conflit | 2026-08-07-preview (1×) | (à définir) |
| A-75 | Pas de risque agrégé du livre (R total au stop, exposition nette) | 2026-08-07-preview (1×) | (à définir) |
| A-74 | R:R hors norme et conflits signalés mais non priorisés | 2026-08-07-preview (1×) | (à définir) |
| A-73 | Pas d’indication claire du premier déclenchement | 2026-08-07-preview (1×) | (à définir) |
| A-72 | Lignes trop longues et peu aérées sur mobile | 2026-08-07-preview (1×) | (à définir) |
| A-71 | Hiérarchie positions engagées avant attentes non respectée | 2026-08-07-preview (1×) | (à définir) |
| A-70 | Lisibilité mobile dégradée par l'accumulation d'alertes et d'indentations sur chaque position | 2026-08-07-preview (1×) | (à définir) |
| A-69 | Ordres en attente non triés par proximité de déclenchement (% de distance) | 2026-08-07-preview (1×) | (à définir) |
| A-68 | Hiérarchie inversée: les positions dénouées précèdent les positions actives et en attente | 2026-08-07-preview (1×) | (à définir) |
| A-67 | Expirations affichées sur certains ordres seulement, incohérent | 2026-08-07-preview (1×) | (à définir) |
| A-66 | Ordres avec R:R hors bornes (0.4, 1.6) flagués mais laissés actifs sans justification | 2026-08-07-preview (1×) | (à définir) |
| A-65 | Pas d'exposition nette agrégée (R engagé + R max si tous les fills) | 2026-08-07-preview (1×) | (à définir) |
| A-64 | Flag « conflict » sans référence à la position en conflit ni règle de résolution au fill | 2026-08-07-preview (1×) | (à définir) |
| A-63 | Ordres WAITING non triés par distance au prix, prochain déclencheur non identifié | 2026-08-07-preview (1×) | (à définir) |
| A-62 | Événements dénoués placés avant IN POSITION — hiérarchie inversée, l'engagé doit ouvrir le message | 2026-08-07-preview (1×) | (à définir) |
| A-61 | R:R 15,8 hors norme transmis sans filtrage amont | 2026-08-07 (1×) | (à définir) |
| A-60 | Durée de validité (12h left) absente sur certains ordres WAITING | 2026-08-07 (1×) | (à définir) |
| A-59 | Bloc d'ordres dénoués en tête sans titre clair | 2026-08-07 (1×) | (à définir) |
| A-58 | Conflit non tagué sur SHORT 63 300 invalidant le LONG actif | 2026-08-07 (1×) | (à définir) |
| A-57 | Taille de position absente sur toutes les lignes (risque en $ non évaluable) | 2026-08-07 (1×) | (à définir) |
| A-56 | LONG 65 300 non tagué add-on alors qu'il renforce la position ouverte | 2026-08-07 (1×) | (à définir) |
| A-55 | Header haut ambigu sans titre clair | 2026-08-07 (1×) | (à définir) |
| A-54 | ⚠ incohérent et seuil non normalisé | 2026-08-07 (1×) | (à définir) |
| A-53 | R:R 0,1 non filtré malgré consensus | 2026-08-07 (1×) | (à définir) |
| A-52 | ETH LONG 1955 non tagué add-on sur TP | 2026-08-07 (1×) | (à définir) |
| A-51 | Time-stop « 15h left » présent sur 2 lignes seulement, non uniformisé | 2026-08-07 (1×) | (à définir) |
| A-50 | Bloc dénoué en tête sans titre et « no fill » ambigu (expiré vs annulé) | 2026-08-07 (1×) | (à définir) |
| A-49 | Ordre R:R 0,1 toujours transmis au lieu d'être filtré en amont (< 1,0) | 2026-08-07 (1×) | (à définir) |
| A-48 | Conflit flagué sur ETH SHORT mais pas sur BTC SHORT 63 300 (reversal sous stop du LONG actif) | 2026-08-07 (1×) | (à définir) |
| A-47 | Espérance négative (5W/16L, -0,59R) affichée sans aucune alerte ni recommandation | 2026-08-07 (1×) | (à définir) |

## Open — check-in

**DORMANT since 2026-08-15/16**, same reason as `Open — brief` above: the
check-in's entire content points back into the swing brief's live plan
(trigger levels, "this morning's brief"). With brief generation stopped,
there is no live plan left to reference, so a new check-in cannot be
produced and none of these can recur or be re-verified. Unblocks with the
shadow exit (`docs/PLAN-FINIR.md`).

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| K-204 | « (observation only) » superflu dans alerte minimale | 2026-08-09-swing (1×) | (à définir) |
| K-203 | Verbiage “(observation only)” + mise en forme lourde (---) font dériver vers un mini-brief au lieu d’une alerte minimale | 2026-08-09-swing (1×) | (à définir) |
| K-202 | Double datation réintroduite via « Aug 09 » + « Monday Aug 10 » (à retirer, garder “tonight’s 00:00 UTC close”) | 2026-08-09-swing (1×) | (à définir) |
| K-201 | « (observation only) » ambigu — peut se lire comme un short non tradable au lieu du rôle du check-in | 2026-08-09-swing (1×) | (à définir) |
| K-200 | « Flat until » place la posture en tête de message | 2026-08-09-swing (1×) | (à définir) |
| K-199 | Message rédigé en anglais au lieu du français | 2026-08-07 → 2026-08-09-swing (3×, was K-44/K-163) | (à définir) |
| K-198 | Pointeur « this morning's brief » inexact un jour sans brief | 2026-08-09-swing (1×) | (à définir) |
| K-197 | Double datation (date dans le header + “tonight’s 00:00 UTC close”) réapparaît et alourdit l’alerte | 2026-08-09-swing (1×) | (à définir) |
| K-196 | « (observation only) » répète la constante calibration que le format a choisi de ne pas porter | 2026-08-09-swing (1×) | (à définir) |
| K-195 | Message toujours en anglais malgré contexte francophone (re-signalé, sans ID) | 2026-08-08 → 2026-08-09-swing (2×, was K-162) | (à définir) |
| K-194 | Brief de référence non daté (« this morning's brief ») alors que le check-in part les jours sans nouveau brief | 2026-08-09-swing (1×) | (à définir) |
| K-193 | aucun nouveau défaut constaté dans ce check-in minimal | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| K-192 | « tonight's 00:00 UTC close » ambigu : la clôture n'est pas datée (Aug 09). | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| K-191 | phrase « Watch tonight’s close » peut être lue comme consigne d’action au lieu de simple renvoi au brief | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| K-190 | « tonight's 00:00 UTC close » non daté : 00:00 UTC tombe le 09 août, ambigu lu au matin du 08 | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| K-189 | mention « Flat » en tête du check-in répète une constante de calibration | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| K-188 | Mention « turns the plan bullish » ajoute une lecture de biais absente du format minimal arbitré | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| K-187 | renvoi au brief du 06 août non cliquable sur mobile | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| K-186 | 1,882.5 imprimé deux fois (range puis Nearest) — une info, deux impressions | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| K-185 | Renvoi « Aug 06 brief » sans lien — non actionnable en un tap sur mobile | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| K-184 | Check-in du 08 respecte la forme minimale sans régression visible | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| K-183 | à 0,07% du niveau, la formule reste « Watch » au lieu de « tonight decides » exigé quand le déclencheur est à moins d'un jour | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| K-182 | pointeur « Aug 06 brief » sans lien ni identifiant précis sur mobile | 2026-08-08-preview-1632 (1×) | (à définir) |
| K-181 | Brief de référence nommé (« Aug 06 brief ») mais non cliquable sur mobile — l'unique action demandée coûte une recherche manuelle | 2026-08-08-preview-1632 (1×) | (à définir) |
| K-180 | Niveau et « tonight's close » imprimés deux fois — deux phrases pour une seule information | 2026-08-08-preview-1558 (1×) | (à définir) |
| K-179 | check-in minimal conforme, distance et close nommées, renvoi brief correct | 2026-08-08-preview-1558 (1×) | (à définir) |
| K-178 | Adverbe narratif « already » inutile dans la phrase de distance au spot du check-in | 2026-08-08-preview-1558 (1×) | (à définir) |
| K-177 | « already 0.07% above » : l'adverbe inverse le sens de l'alerte — « only » dirait la proximité au lieu de suggérer une échappée | 2026-08-08-preview-1558 (1×) | (à définir) |
| K-25 | **RÉGRESSION** (corrigé en 08-07→08-08 (r13→r16)) — « If it triggers » — antécédent implicite : ni le niveau ni ce que « triggers » veut dire, **quatre rounds** | 2026-08-08-preview-1420 (1× depuis la correction) | Fermé DANS LE CORPS, pas dans la queue : chaque branche nomme le niveau, la direction et la clôture. La première version le disait aussi dans la queue et imprimait deux fois les mêmes deux faits — « deux phrases pour une seule information » (r17), le correctif débordant sur le défaut d'à côté. La queue est un POINTEUR, sauf sans spot où elle garde « If it triggers » parce que le corps n'a alors aucun qualificatif. `test_the_checkin_is_an_alert_not_a_small_brief`, `test_every_checkin_branch_names_the_close_and_the_distance` |
| K-25 | **RÉGRESSION** (corrigé en 08-07→08-08 (r13→r20)) — « If it triggers » → le niveau, puis la clôture, puis la DIRECTION de la clôture : le finding s'est déplacé à chaque round depuis le r13, jusqu'à ce que les deux voix se contredisent sur la même phrase au r20 | 2026-08-08-preview-1420 → 2026-08-08-preview-1757-032bb1e (5×) | **ARBITRAGE VINCENT, 08-08** : le check-in A LE DROIT de dire ce qu'une clôture déclenche. C'est mécanique — ça se lit sur le plan en cours — là où C-07 interdit une LECTURE de marché. Les trois branches nomment donc le niveau, sa distance au spot, la clôture qui décide, et ce que cette clôture fait ; et sur la branche calme le niveau gagne sa seconde impression, puisque la phrase porte ce que le range ne porte pas. La distinction est dans le brief des reviewers, donc la clause cesse de coûter un créneau par round. `test_the_checkin_is_an_alert_not_a_small_brief`, `test_checkin_intraday_breach_switches_to_watching_wording`, `test_every_checkin_branch_names_the_close_and_the_distance` |
| K-176 | « If it triggers » : antécédent implicite, nommer 1,882.5 lèverait l'ambiguïté | 2026-08-08-preview (1×) | (à définir) |
| K-175 | Affichage de deux déclencheurs au lieu du seul déclencheur le plus proche. | 2026-08-08-preview (1×) | (à définir) |
| K-174 | La distance au niveau déclencheur n'est pas exprimée en pourcentage par rapport au spot. | 2026-08-08-preview (1×) | (à définir) |
| K-173 | seuil implicite : 64,900 se lit comme spot ou comme niveau de clôture selon le lecteur | 2026-08-08-preview (1×) | (à définir) |
| K-172 | clause de biais « sellers no longer in control intraday » réintroduite malgré son retrait arbitré | 2026-08-08-preview (1×) | (à définir) |
| K-171 | Distance au spot manquante et présence du second déclencheur sur l'alerte check-in minimal | 2026-08-08-preview (1×) | (à définir) |
| K-170 | distance au déclencheur le plus proche absente : « Nothing to do today » invérifiable et la branche K-19 potentiellement due | 2026-08-08-preview (1×) | (à définir) |
| K-169 | phrase de biais intraday non requise dans l'alerte minimale | 2026-08-08-preview (1×) | (à définir) |
| K-168 | Présence d'un commentaire d'analyse intraday superflu ("sellers no longer in control intraday") | 2026-08-08-preview (1×) | (à définir) |
| K-167 | « sellers no longer in control » : biais/flux sans métrique réintroduit dans un check-in qui l'exclut par design | 2026-08-08-preview (1×) | (à définir) |
| K-166 | condition implicite : « watch the close » ne dit pas quel côté du niveau déclenche | 2026-08-08-preview (1×) | (à définir) |
| K-165 | distance au déclencheur absente : ni spot exact ni % sur la branche spot>niveau (écho K-20/A-37) | 2026-08-08-preview (1×) | (à définir) |
| K-164 | Envoi effectif 12:29 UTC au lieu de 06:30 — retard aggravé, valeur alerte détruite | 2026-08-08 (1×) | (à définir) |
| C-02 | **RÉGRESSION** (corrigé en #128) — "Flow since brief": raw uninterpreted deltas in a continuity message | 2026-08-08 (1× depuis la correction) | `test_friday_expiry_checkin_flow_delta_weekend_and_cards` asserts absence |
| K-161 | Claim de flux non sourcé (« sellers no longer in control ») — travail du brief | 2026-08-08 (1×) | (à définir) |
| K-20 | **RÉGRESSION** (corrigé en 08-07 (r10)) — "(0.8% above) sans référence explicite" (BTC) and "double « below » ambigu" (ETH) — the percentage read as measured from the LEVEL, not from the price. Both voices, both assets | 2026-08-08 → 2026-08-08-preview (3×) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts `% below spot`. Two words, and they answer the standing "spot is missing" finding too: a distance FROM SPOT is the proximity, which is all an alert owes **REGRESSED at round 13 on BOTH assets**, three voices — same cause. The nearest trigger and its distance are now computed ONCE, above the branch split, and every branch names what its distance is measured FROM. A partial sweep is the class A-37 named the day before; it recurred inside twenty-four hours. |
| K-160 | "Flat until then" donne posture dans l’alerte au lieu de renvoyer uniquement au brief | 2026-08-07-preview (1×) | (à définir) |
| C-06 | **RÉGRESSION** (corrigé en #129) — Everything in one weight — nothing stands out | 2026-08-07-preview (1× depuis la correction) | `test_checkin_day_with_valid_swing_bias_sends_one_liner_no_llm` counts bold sentences (exactly one). **REGRESSED at round 14** (claude, ETH: « le gras couvre deux phrases ; le déclencheur ne ressort plus seul ») — the quiet branch gained a second sentence the same morning, and the guard counted bold SPANS, which stayed at one. The rule is one SENTENCE: the posture is bold, what qualifies it is plain, on the same line. `test_no_bold_span_carries_more_than_one_sentence` drives all three branches |
| K-19 | **RÉGRESSION** (corrigé en 08-07 (r5→r9)) — **"Nothing today" is slightly false — there IS something today: check the 00:00 UTC close.** Filed by BOTH voices, and the fifth round on this one sentence | 2026-08-07-preview → 2026-08-08-preview (3×) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts the word "Nothing" is absent from that line. Four rounds pushed it between "nothing to do" (true of the hands, false of the day) and "tonight decides" (true of the day, silent on the hands); this branch fires BECAUSE a trigger is inside half a daily range, so the honest form says both: `One thing today: tonight's close (00:00 UTC, Aug 08) — below 1,882.5 (1.1% below spot) the plan turns bearish. Flat until then.` (the hour and the reference were settled a round later, by K-21 and K-20) **REGRESSED at round 13, unanimous on ETH** (« Nothing to do today » réapparaît) — the round-10 fix touched ONE of `_swing_checkin`'s THREE branches. Closed again by `test_every_checkin_branch_names_the_close_and_the_distance`, which drives all three. |
| K-24 | **RÉGRESSION** (corrigé en 08-07 (r7→r11)) — **"Double datation « tonight » + « Aug 08 »" — FOUR filings in one round**, two reviewers, both assets. Rounds 7 and 8 had ADDED the date, because "tonight's 00:00 UTC close" carries tomorrow's date and a tired reader could be a day out (K-15/K-17) | 2026-08-07-preview (1× depuis la correction) | The date is gone: `tonight's 00:00 UTC close`, on both branches of `_swing_checkin`. The count decides it — the ambiguity was never the missing date, it was two time references in one clause, and "tonight" needs no help. K-15 is hereby REVERSED, which is information about K-15, not about this round — `test_every_checkin_branch_names_the_close_and_the_distance` |
| C-06 | **RÉGRESSION** (corrigé en 08-07 (r12, first ID ever cited back)) — **Cited as a REGRESSION on both assets** — "aucune phrase en gras, le déclencheur ne ressort pas" — against a check-in that has exactly one bold sentence and a test counting it | 2026-08-07-preview (1× depuis la correction) | NOT a product regression: `_as_read` STRIPPED `<b>` from the review artefact, so the reviewer could not see emphasis that is there. The mirror of the `&gt;` defect SURFACES already records — a reviewer handed a format the reader never sees reports the format. Bold is now translated to markdown, which is what this artefact is. `test_review_artefacts_are_persisted_as_the_reader_sees_them` |
| K-159 | Phrase « One thing today » crée confusion avec brief | 2026-08-07-preview (1×) | (à définir) |
| K-158 | Mention explicite de posture « Flat » à supprimer | 2026-08-07-preview (1×) | (à définir) |
| K-157 | Mention de la date du lendemain pour la clôture du jour introduisant un doute de lecture | 2026-08-07-preview (1×) | (à définir) |
| K-156 | Mélange anglais/français incohérent avec le lectorat visé | 2026-08-07-preview (1×) | (à définir) |
| K-155 | « tonight's close » couplé à la date du lendemain (Aug 08) crée une ambiguïté de jour | 2026-08-07-preview (1×) | (à définir) |
| K-154 | Distance au déclencheur (« 1.1% below spot ») sans horodatage inline, périmée avant l'échéance | 2026-08-07-preview (1×) | (à définir) |
| K-153 | Aucune indication de comment le lecteur saura que le déclencheur de 00:00 UTC a tiré avant le check-in de 06:30 | 2026-08-07-preview (1×) | (à définir) |
| K-152 | Check-in minimal et parfaitement calibré pour coût zéro, aucun risque de confusion avec brief complet. | 2026-08-07-preview (1×) | (à définir) |
| K-151 | Seuil d'activation non mis en gras pour la lecture rapide sur mobile | 2026-08-07-preview (1×) | (à définir) |
| K-150 | Ambiguïté de date sur la clôture (00:00 UTC Aug 08 dans un check-in du Aug 07) | 2026-08-07-preview (1×) | (à définir) |
| K-149 | Suite d'une clôture sans déclenchement non explicitée (prochain contact implicite) | 2026-08-07-preview (1×) | (à définir) |
| K-148 | Double datation « tonight » + « Aug 08 » crée une hésitation temporelle sur mobile | 2026-08-07-preview (1×) | (à définir) |
| K-147 | Check-in minimal mais parfaitement lisible sans contexte supplémentaire. | 2026-08-07-preview (1×) | (à définir) |
| K-146 | Action au déclenchement non verbalisée : « turns bearish » sans verbe d'exécution ni moment de vérification post-close | 2026-08-07-preview (1×) | (à définir) |
| K-145 | Double « below » ambigu : la distance 1,1% peut être lue comme relative au niveau 1,882.5 plutôt qu'au prix | 2026-08-07-preview (1×) | (à définir) |
| K-144 | Seuil 64900 rappelé mais sans contexte prix actuel pour action immédiate | 2026-08-07-preview (1×) | (à définir) |
| K-143 | Prix spot absent, impossible de juger distance au trigger sans source externe | 2026-08-07-preview (1×) | (à définir) |
| K-142 | « tonight's close (Aug 08) » reçu le 07 : micro-friction de datation, préférer « ce soir 00:00 UTC » | 2026-08-07-preview (1×) | (à définir) |
| K-141 | Posture « Flat » placée après le déclencheur au lieu d'ouvrir le message | 2026-08-07-preview (1×) | (à définir) |
| K-140 | « (0.8% above) » sans référence explicite : lisible comme 0,8% au-dessus de 64 900 au lieu de distance spot→déclencheur | 2026-08-07-preview (1×) | (à définir) |
| K-139 | « Nothing today » en contradiction avec trigger ce soir | 2026-08-07-preview (1×) | (à définir) |
| K-138 | Référence brief Aug 06 sans seuil rappelé, risque confusion | 2026-08-07-preview (1×) | (à définir) |
| K-137 | « turns bearish » réintroduit un fragment de biais que le format dit exclure | 2026-08-07-preview (1×) | (à définir) |
| K-136 | Trou de continuité : trigger possible le 08, prochain brief le 10, sans check-in de confirmation annoncé | 2026-08-07-preview (1×) | (à définir) |
| K-135 | « Nothing today » inexact : la clôture de ce soir exige une vérification à 00:00 UTC | 2026-08-07-preview (1×) | (à définir) |
| K-134 | Absence du prix spot actuel empêche d’évaluer distance réelle au trigger 64 900 | 2026-08-07-preview (1×) | (à définir) |
| K-133 | Check-in signale clairement « rien à faire aujourd’hui » sans risque de confusion avec brief complet | 2026-08-07-preview (1×) | (à définir) |
| K-132 | Pas d'indication que le check-in du lendemain confirmera le déclenchement éventuel | 2026-08-07-preview (1×) | (à définir) |
| K-131 | Formulation « above 64,900 (0.8% above) » redondante, force une relecture | 2026-08-07-preview (1×) | (à définir) |
| K-130 | « Nothing today » contredit l'échéance de ce soir (clôture décisive à 00:00 UTC le jour même) | 2026-08-07-preview (1×) | (à définir) |
| K-129 | Seuil 1882.5 sans indication de proximité intraday | 2026-08-07-preview (1×) | (à définir) |
| K-128 | Distance "1.1% away" sans direction (au-dessus/en dessous du seuil) | 2026-08-07-preview (1×) | (à définir) |
| K-127 | "Nothing before the Aug 08 close" masque que ce close est ce soir même — action de vérification à expliciter | 2026-08-07-preview (1×) | (à définir) |
| K-126 | Prix spot et distance exacte au seuil 64 900 absents, impossible de juger l’action du jour | 2026-08-07-preview (1×) | (à définir) |
| K-125 | Référence "Aug 06 brief" non cliquable/localisée, friction sur mobile | 2026-08-07-preview (1×) | (à définir) |
| K-124 | Distance au déclencheur (0.8%) sans horodatage de mesure — risque de lecture périmée | 2026-08-07-preview (1×) | (à définir) |
| K-123 | Risque de confusion avec brief complet (référence plan + trigger) | 2026-08-07-preview (1×) | (à définir) |
| K-122 | Distance actuelle au niveau 1882.5 absente → décision impossible en 5 s | 2026-08-07-preview (1×) | (à définir) |
| K-121 | Distance « 1.1% » figée sans mention « as of send » (mineur) | 2026-08-07-preview (1×) | (à définir) |
| K-120 | Aucun pointeur d'action si déclenché — ajouter « if triggered → per brief » | 2026-08-07-preview (1×) | (à définir) |
| K-119 | « Tonight's 00:00 UTC close » ambigu — dater explicitement Aug 08 00:00 UTC | 2026-08-07-preview (1×) | (à définir) |
| K-118 | Check-in minimal, risque confusion avec brief complet pour lecteur rapide | 2026-08-07-preview (1×) | (à définir) |
| K-117 | « tonight's » ambigu selon le fuseau du lecteur malgré l'heure UTC | 2026-08-07-preview (1×) | (à définir) |
| K-116 | « turns the plan bullish » sans renvoi explicite au scénario actionnable du brief | 2026-08-07-preview (1×) | (à définir) |
| K-115 | Le check-in ne dit pas qui surveille la clôture 00:00 UTC ni si une alerte suit en cas de franchissement | 2026-08-07-preview (1×) | (à définir) |
| K-114 | Check-in ne précise pas action immédiate requise aujourd'hui (conditionnel close seulement) | 2026-08-07-preview (1×) | (à définir) |
| K-113 | "Nothing before tonight's close" peut induire un relâchement alors qu'un déclencheur tombe ce soir | 2026-08-07-preview (1×) | (à définir) |
| K-112 | Conséquence du déclenchement non actionnable ("turns bearish" sans action en un mot) | 2026-08-07-preview (1×) | (à définir) |
| K-111 | "Tonight's close" ambigu : timeframe et heure de la clôture déclencheuse non précisés | 2026-08-07-preview (1×) | (à définir) |
| K-110 | Mention « next full brief » risque confusion avec alerte pure | 2026-08-07-preview (1×) | (à définir) |
| K-109 | Référence au brief Aug 06 sans extrait minimal | 2026-08-07-preview (1×) | (à définir) |
| K-108 | Posture du jour absente (neutre implicite seulement) | 2026-08-07-preview (1×) | (à définir) |
| K-107 | risque qu'un lecteur agisse sur le seul déclencheur sans relire le brief — ajouter renvoi explicite « voir brief avant d'agir » | 2026-08-07-preview (1×) | (à définir) |
| K-106 | Manque précision sur action requise après le close de ce soir | 2026-08-07-preview (1×) | (à définir) |
| K-105 | Direction du déclencheur non explicite ("1.1% away" sans below/above) | 2026-08-07-preview (1×) | (à définir) |
| K-104 | Heure de close non précisée (UTC 00:00 attendu) | 2026-08-07-preview (1×) | (à définir) |
| K-103 | Direction de la distance au trigger implicite : « 0.8% away » devrait être « 0.8% below » | 2026-08-07-preview (1×) | (à définir) |
| K-102 | « Tonight's close » sans horizon précisé (daily UTC ?) crée une ambiguïté de fuseau/timeframe | 2026-08-07-preview (1×) | (à définir) |
| K-101 | Registres vides sans finding « rien à signaler » explicite | 2026-08-07-preview (1×) | (à définir) |
| K-100 | Check-in trop vague sur validité du plan Aug 06 pour décision 5s | 2026-08-07-preview (1×) | (à définir) |
| K-99 | « Tonight's close » sans heure/référentiel (00:00 UTC ? NY ?) | 2026-08-07-preview (1×) | (à définir) |
| K-98 | Condition du déclencheur ambiguë : clôture sous ou sur 1 882,5 non explicitée | 2026-08-07-preview (1×) | (à définir) |
| K-97 | Phrase « close decides » crée ambiguïté avec brief complet | 2026-08-07-preview (1×) | (à définir) |
| K-96 | Prix spot manquant pour lecture instantanée à 5 s | 2026-08-07-preview (1×) | (à définir) |
| K-95 | « Next full brief: Monday » ne dit pas si un brief anticipé arrive en cas de déclenchement ce soir | 2026-08-07-preview (1×) | (à définir) |
| K-94 | « Nothing to do yet » contredit « tonight's close decides » : l'action du jour (vérifier la clôture) n'est pas explicitée | 2026-08-07-preview (1×) | (à définir) |
| K-93 | Événement macro détaillé superflu pour message de continuité | 2026-08-07-preview (1×) | (à définir) |
| K-92 | Section Triggers complète rend le check-in confondable avec un brief | 2026-08-07-preview (1×) | (à définir) |
| K-91 | "Inside one day's range" sans référence chiffrée (ATR/range moyen absent) | 2026-08-07-preview (1×) | (à définir) |
| K-90 | Action à exécuter si trigger touché non rappelée (seul l'état "bias flips" est donné) | 2026-08-07-preview (1×) | (à définir) |
| K-89 | Mention event 12:30 UTC superflu pour message de continuité | 2026-08-07-preview (1×) | (à définir) |
| K-88 | Mention "(inside the triggers)" redondante avec les distances affichées | 2026-08-07-preview (1×) | (à définir) |
| K-87 | Liste complète des triggers rend le check-in trop proche d’un brief | 2026-08-07-preview (1×) | (à définir) |
| K-86 | Heure exacte de la clôture quotidienne (« tonight's close ») non spécifiée | 2026-08-07-preview (1×) | (à définir) |
| K-85 | Action concrète en cas de déclenchement non précisée (seulement le changement de biais) | 2026-08-07-preview (1×) | (à définir) |
| K-84 | Exposition/position actuelle non rappelée, empêche de juger si le déclencheur exige une action | 2026-08-07-preview (1×) | (à définir) |
| K-83 | Référence au brief précédent et date du prochain brief superflues | 2026-08-07-preview (1×) | (à définir) |
| K-82 | Événement macro et phrase « only the close counts » inutiles pour continuité | 2026-08-07-preview (1×) | (à définir) |
| K-81 | Triggers et distances explicités, message trop proche d’un brief | 2026-08-07-preview (1×) | (à définir) |
| K-80 | "(inside the triggers)" formulation floue pour position du spot | 2026-08-07-preview (1×) | (à définir) |
| K-79 | "Tonight's close" sans heure UTC explicite — le moment décisif n'est pas horodaté | 2026-08-07-preview (1×) | (à définir) |
| K-78 | « tonight’s close » ambigu sur timing pour marché crypto 24/7 | 2026-08-07-preview (1×) | (à définir) |
| K-77 | Mention d’événement économique non strictement nécessaire pour message de continuité | 2026-08-07-preview (1×) | (à définir) |
| K-76 | Event risk 12:30 signalé sans préciser qu'aucune action intrajournalière n'est requise | 2026-08-07-preview (1×) | (à définir) |
| K-75 | Pas de delta spot vs veille : impossible de voir si le prix dérive vers le déclencheur | 2026-08-07-preview (1×) | (à définir) |
| K-74 | Le titre mentionne "a trigger" sans préciser sa direction (baissier), obligeant à lire le détail | 2026-08-07-preview (1×) | (à définir) |
| K-73 | Section triggers complète risque confusion avec brief complet | 2026-08-07-preview (1×) | (à définir) |
| K-72 | Ligne événement 12:30 excède le format continuité zéro-coût | 2026-08-07-preview (1×) | (à définir) |
| K-71 | « Bias intact » ne précise pas la direction du biais | 2026-08-07-preview (1×) | (à définir) |
| K-70 | Risque événement AHE mentionné sans consigne (intraday vs clôture) | 2026-08-07-preview (1×) | (à définir) |
| K-69 | Aucune indication de l'action à exécuter si un déclencheur s'active avant le brief de lundi | 2026-08-07-preview (1×) | (à définir) |
| K-68 | Spot et Status redondants, alourdissent le check-in | 2026-08-07-preview (1×) | (à définir) |
| K-67 | Absence de référence à la date du brief d'origine | 2026-08-07-preview (1×) | (à définir) |
| K-66 | "Nothing to do" sans alerte alors que le trigger bas est à -1,1 % | 2026-08-07-preview (1×) | (à définir) |
| K-65 | « Status: Bias intact » et spot price inutiles pour un message de continuité zéro coût | 2026-08-07-preview (1×) | (à définir) |
| K-64 | Horodatage 14:26 au lieu de 06:30, non conforme au timing du check-in | 2026-08-07-preview (1×) | (à définir) |
| K-63 | « Next full brief: Monday » sans date absolue, ambigu en lecture asynchrone | 2026-08-07-preview (1×) | (à définir) |
| K-62 | « Bias intact » sans nommer le biais ni référencer le brief d'origine | 2026-08-07-preview (1×) | (à définir) |
| K-61 | Horodatage 14:26 UTC incohérent avec le check-in quotidien annoncé à 06:30 UTC | 2026-08-07-preview (1×) | (à définir) |
| K-60 | Mention de planning weekend inutile pour message de continuité | 2026-08-07-preview (1×) | (à définir) |
| K-59 | Le check-in inclut un risque macro non demandé (événement 12:30) | 2026-08-07-preview (1×) | (à définir) |
| K-58 | Ligne « Bias » redondante pour un message de continuité | 2026-08-07-preview (1×) | (à définir) |
| K-57 | Texte corrompu « value-area high.5 » dans la ligne de biais | 2026-08-07-preview (1×) | (à définir) |
| K-56 | Hiérarchie inversée : essentiel noyé dans détails | 2026-08-07-preview (1×) | (à définir) |
| K-55 | Risque confusion avec brief complet par excès d’info | 2026-08-07-preview (1×) | (à définir) |
| K-54 | Message trop détaillé (triggers + event) pour check-in continuité | 2026-08-07-preview (1×) | (à définir) |
| K-53 | Redondance d'information sur la position du spot par rapport aux déclencheurs | 2026-08-07-preview (1×) | (à définir) |
| K-52 | Explication du biais superflue créant un risque de confusion avec un brief complet | 2026-08-07-preview (1×) | (à définir) |
| K-51 | Incohérence d'horodatage (14:11 UTC) rendant l'événement macro de 12:30 UTC incohérent pour un check-in de 06:30 UTC | 2026-08-07-preview (1×) | (à définir) |
| K-50 | Asymétrie des distances aux triggers (+0,8 % vs −1,7 %) non signalée | 2026-08-07-preview (1×) | (à définir) |
| K-49 | Aucune référence datée au brief d'origine dont le plan « tient encore » | 2026-08-07-preview (1×) | (à définir) |
| K-48 | Horodatage 14:11 incohérent avec l'envoi 06:30 ; l'event risk 12:30 annoncé est déjà passé | 2026-08-07-preview (1×) | (à définir) |
| K-47 | Redondance triple 63 300/64 900 (ligne 1, Bias, Triggers) | 2026-08-07 (1×) | (à définir) |
| K-46 | Publication macro AHE annoncée un jeudi au lieu du vendredi | 2026-08-07 (1×) | (à définir) |
| K-45 | Répétition triple des niveaux 63 300 / 64 900 | 2026-08-07 (1×) | (à définir) |
| K-43 | Horodatage à 12:29 UTC décalant le rituel de 06:30 et rendant l'event risk caduc | 2026-08-07 (1×) | (à définir) |
| K-42 | Envoi à 12:29 UTC au lieu de 06:30 ; l'alerte event risk 12:30 devient caduque | 2026-08-07 (1×) | (à définir) |
| K-41 | Incohérence 1,882 vs 1,882.5 sur trigger d’invalidation | 2026-08-07 (1×) | (à définir) |
| K-40 | Trigger baissier plus proche (-1,1%) affiché sous le trigger haussier (+2,7%) | 2026-08-07 (1×) | (à définir) |
| K-39 | Incohérence décimale entre 1 882 et 1 882,5 | 2026-08-07 (1×) | (à définir) |
| K-38 | Surcharge narrative de brief (détails VAH et calendrier macro) dans un check-in | 2026-08-07 (1×) | (à définir) |
| K-37 | Horodatage 12:29 UTC hors contrat (6h de retard, reçu 1 min avant l'event risk) | 2026-08-07 (1×) | (à définir) |
| K-36 | Trigger le plus proche (↓ −1.1%) listé après le trigger éloigné (↑ +2.7%) | 2026-08-07 (1×) | (à définir) |
| K-35 | Ligne Bias contient la justification (value areas) — contenu de brief dans un check-in de continuité | 2026-08-07 (1×) | (à définir) |
| K-34 | Incohérence 1,882.5 / 1,882 sur le niveau d'invalidation, non corrigée malgré signalements répétés | 2026-08-07 (1×) | (à définir) |
| K-33 | Envoyé 12:29 UTC au lieu de 06:30, retard aggravé 3 jours de suite, event risk 12:30 annoncé à T−1 min | 2026-08-07 (1×) | (à définir) |
| K-32 | Redondance triple 63300/64900 (regression) | 2026-08-07 (1×) | (à définir) |
| K-31 | Horodatage 12:29 au lieu de 06:30 (aggravé) | 2026-08-07 (1×) | (à définir) |
| K-30 | Message en anglais malgré le contexte francophone | 2026-08-07 (1×) | (à définir) |
| K-29 | Queue méta en deux lignes (Weekend + Next full brief) à condenser en une | 2026-08-07 (1×) | (à définir) |
| K-28 | Event risk AHE annoncé un jeudi alors qu'il sort avec le NFP le vendredi — calendrier non vérifié | 2026-08-07 (1×) | (à définir) |
| K-27 | Niveaux 63,300/64,900 répétés trois fois (ligne 1, Bias, Triggers) | 2026-08-07 (1×) | (à définir) |
| K-26 | Horodatage 12:29 UTC au lieu de 06:30, dérive croissante rendant l'alerte event risk de 12:30 inutile | 2026-08-07 (1×) | (à définir) |

## Open — dashboard

**Partially DORMANT since 2026-08-15/16** — this section mixes ops/wiring
rows that are still live with rows fed entirely by the stopped
generation/judge/panel pipeline. DORMANT (unblocks with the shadow exit,
`docs/PLAN-FINIR.md`): the swing/day-trade verdict-progress counters
(D-07, D-08, D-09, D-14 through D-18, D-21, D-24, D-25, D-27, D-31 through
D-33, D-37, D-38, D-43, D-47 through D-49, D-54), the judge-score display
(D-11, D-13, D-23, D-29, D-35), and the shadow-control-card warnings
(D-34, D-41, D-45, D-52, D-53, D-55) — none can move without a panel run.
Everything else in this table is a still-live dashboard/ops finding.

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| D-55 | Warning shadow control card émis sur full brief sans investigation | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| D-54 | Rythme du verdict Day Trade (2/40 filled) sans ETA — ~20 semaines au rythme courant, invisible pour décider | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| D-53 | WARN ops conditionnel : le dashboard demande au lecteur de vérifier shadow_cards.jsonl au lieu d'affirmer si la carte a été émise | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| D-52 | Warning OPS : full brief émet carte shadow control non attendue | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| D-51 | « Top card +15.8R of +22.7R » mélange waiting et open sans le dire | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| D-50 | WARN ops formulé en instruction conditionnelle, ne conclut pas PASS/FAIL | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| D-49 | Swing sans cible N de verdict alors que Day Trade affiche 2/40 | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| D-48 | taux de fill Day Trade à 5 % seulement, verdict impossible à court terme | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| D-47 | Swing sans N cible (« deferred ») alors que Day Trade affiche 2/40 — progrès vers verdict non mesurable | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| D-46 | WARN ops conditionnel (« if it did not: check… ») : le dashboard délègue une vérification au lieu d'affirmer l'état | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| D-45 | brief sans émission carte shadow control (warning OPS) | 2026-08-08-preview-1632 (1×) | (à définir) |
| D-44 | WARN ops énonce la règle sans dire si elle est violée aujourd'hui | 2026-08-08-preview-1632 (1×) | (à définir) |
| D-43 | Swing sans cible x/N vers le verdict, contrairement à Day Trade | 2026-08-08-preview-1632 (1×) | (à définir) |
| D-42 | succession ETH SHORT→ETH LONG (SL 1,882.5 = entrée) sans marqueur relationnel | 2026-08-08-preview-1632 (1×) | (à définir) |
| D-41 | Warning OPS : full brief doit émettre shadow control card | 2026-08-08-preview-1558 (1×) | (à définir) |
| D-40 | Coût du juge non chiffré alors que ses notes sont affichées (« déjà comptée » sans montant) | 2026-08-08-preview-1558 (1×) | (à définir) |
| D-39 | WARN ops conditionnel renvoyant le lecteur au debug au lieu de dire si la carte shadow a été émise | 2026-08-08-preview-1558 (1×) | (à définir) |
| D-38 | Progression vers verdict illisible : Swing « deferred » sans raison ni cible, Day Trade 2/40 sans rythme ni ETA | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-89 | **RÉGRESSION** (corrigé en 08-08 (r14→r16)) — Boîtes des cartes en attente trop serrées quand deux cartes sont proches en prix — les deux voix, les deux livres | 2026-08-08-preview-1420 (2×) | Quand deux cartes partagent leurs rangées, vingt pixels entre elles se lisent comme un objet avec une couture. La séparation ne peut pas être verticale — une boîte occupe les prix qu'elle occupe — donc c'est le seul axe qui reste, et il vaut plus que la largeur qu'il coûte. `test_two_cards_close_in_price_keep_their_boxes_apart` |
| V-88 | **RÉGRESSION** (corrigé en 08-08 (r12→r16)) — Boîte tronquée hors cadre : la géométrie ne reflète plus le R affiché — quatre rounds | 2026-08-08-preview-1420 (2×) | Deux moitiés. La flèche `↓ 57,759` nomme la cible hors cadre (round 15), et le bord est maintenant **coupé explicitement** — une arête déchirée dessinée AU PANE, l'idiome de l'axe rompu, parce que « pas de bordure » est une chose qu'il faut REMARQUER. L'étiquette s'écarte de la déchirure au lieu de l'imprimer dessus. Ce qui reste — une carte à 15,8R — est un problème d'ÉMISSION, gelé jusqu'au bord de round. `test_a_clipped_box_does_not_pretend_its_edge_is_the_target` |
| D-37 | Swing sans N cible : progression vers verdict injugeable | 2026-08-08-preview-1420 (1×) | (à définir) |
| D-36 | WARN ops cryptique, sans action indiquée | 2026-08-08-preview-1420 (1×) | (à définir) |
| D-35 | scores judge affichés mais « aucun panel mesuré » : coût mensuel invérifiable | 2026-08-08-preview-1420 (1×) | (à définir) |
| D-08 | **RÉGRESSION** (corrigé en 08-08 (r14)) — "9/11 runs Swing published nothing" — the loudest number on the dashboard, with no reason (round 14) | 2026-08-08-preview-1420 (1× depuis la correction) | The two causes need different actions: a gate failure is the read's problem, a starved run is the data's. `3 run(s) published nothing (2 gate, 1 data)` — `test_a_run_that_published_nothing_says_why` |
| D-34 | Warning OPS : full brief → shadow journal | 2026-08-08-preview-1107 (1×) | (à définir) |
| D-33 | Verdict N différé, protocole swing bloqué | 2026-08-08-preview-1107 (1×) | (à définir) |
| D-32 | 9+2 runs publiés sans sortie (Swing/Day) | 2026-08-08-preview-1107 (1×) | (à définir) |
| D-31 | « 9 runs published nothing » vs 11 briefs : relation runs/briefs ambiguë | 2026-08-08-preview-1107 (1×) | (à définir) |
| D-30 | Total +20,5R agrégé masque qu'une carte pèse 15,8R | 2026-08-08-preview-1107 (1×) | (à définir) |
| D-29 | Triplet judge 4.2/3.4/3.6 sans libellés de dimensions | 2026-08-08-preview-1107 (1×) | (à définir) |
| D-28 | Conflit BTC LONG ouvert vs 2 SHORT en attente non signalé dans EXPOSURE | 2026-08-08-preview-1107 (1×) | (à définir) |
| D-27 | Swing sans N cible ni critère de verdict alors que Day Trade affiche 2/40 | 2026-08-08-preview-1107 (1×) | (à définir) |
| B-14 | **RÉGRESSION** (corrigé en 08-08 (r12→r15)) — **Régression sur la 3e surface** : distances WAITING sans référentiel nommé sur le dashboard. J'avais fermé le finding sur la PAGE HTML au round 14 ; l'artefact relu est `{date}-dashboard.md`, c'est-à-dire le rapport hebdo avec `_agent_book` dedans | 2026-08-08-preview-1107 (1× depuis la correction) | Nommé UNE FOIS dans l'en-tête du bloc (`WAITING · % from spot`, `IN POSITION · % from fill`), jamais par ligne : 44 colonnes ne paient pas onze caractères par rangée, et un bloc ne contient qu'un seul type de rangée par construction. Le fallback sans bot agent suit la même forme. `test_every_percentage_in_the_book_names_what_it_is_measured_from` |
| D-26 | 1 warning OPS non documenté, cause et impact inconnus | 2026-08-08-preview (1×) | (à définir) |
| D-25 | 9/11 runs Swing mutiques sans motif explicité dans les métriques PRODUITS | 2026-08-08-preview (1×) | (à définir) |
| D-24 | Espérance négative persistante sur l'agent Swing (-0.53R avg sur 17 résolutions) | 2026-08-08-preview (1×) | (à définir) |
| D-23 | Coûts panels non instrumentés sous un cap mensuel | 2026-08-08-preview (1×) | (à définir) |
| D-22 | « 1 warning » ops non nommé, indécidable | 2026-08-08-preview (1×) | (à définir) |
| D-21 | Swing sans cible « /N » ni seuil de verdict, contrairement à Day Trade (2/40) | 2026-08-08-preview (1×) | (à définir) |
| B-14 | **RÉGRESSION** (corrigé en #132) — Two percentage referentials coexist unlabelled (Risk −3.7% from the trigger, −0.7% from spot) | 2026-08-08-preview → 2026-08-08-preview-1718-cb78b14 (2×) | `test_every_distance_states_its_reference` (brief). **REGRESSED at round 14 on the DASHBOARD** (claude: « distances WAITING sans référentiel nommé, spot implicite ») — a new surface reopened a fact the register had closed on one surface only, which is the sweep defect this file exists to catch. The page's column carries a P&L too, and that one is measured from the FILL: `test_every_distance_on_the_page_names_its_reference` |
| D-20 | 4 waiting positions sans ordre de priorité ni limite cumulée | 2026-08-08-preview (1×) | (à définir) |
| D-19 | 1 warning ops sans détail ni fix | 2026-08-08-preview (1×) | (à définir) |
| D-18 | 9 failed runs Swing non analysés | 2026-08-08-preview (1×) | (à définir) |
| D-17 | Progression de l'agent Day Trade trop lente vers son verdict (2/40 fills) | 2026-08-08-preview (1×) | (à définir) |
| D-16 | 9 failed runs en Swing non signalés comme failures dans le Health Check Ops | 2026-08-08-preview (1×) | (à définir) |
| D-15 | Incohérence entre le détail des fills Agent (5W/14L) et la ligne Record (6W/16L) | 2026-08-08-preview (1×) | (à définir) |
| D-14 | Day Trade 2/40 fills sans date projetée de verdict | 2026-08-08-preview (1×) | (à définir) |
| D-13 | Coûts panels non instrumentés : le respect du cap ~50$/mois est invérifiable | 2026-08-08-preview (1×) | (à définir) |
| D-12 | Control shadow sans W/L ni avg R — comparaison agent/contrôle impossible | 2026-08-08-preview (1×) | (à définir) |
| D-11 | Scores judge 4.2/3.4/3.6 sans légende d'axes ni seuil de décision | 2026-08-08-preview (1×) | (à définir) |
| D-10 | 11 failed runs côté PRODUITS vs "0 failure" côté OPS, warning non nommé | 2026-08-08-preview (1×) | (à définir) |
| D-09 | Arithmétique incohérente : 18 fills ≠ 5W+12L, record 6W/16L ≠ somme des produits, "5 live" ≠ "1 open + 4 waiting" | 2026-08-08-preview (1×) | (à définir) |
| D-07 | Espérance négative persistante sur la cohorte Swing (−0.53R de moyenne sur 17 résolutions) affichée sans commentaire — le reviewer la lit comme un défaut de produit | 08-08 → 2026-08-09-swing (8×) | (à définir) |

## Open — chart

**Overwhelmingly DORMANT since 2026-08-15/16** — this table mixes the
brief's plan chart (the vast majority) with a small, explicitly-tagged
minority about the trading agent's own book chart, which is NOT affected
by the brief's shadow status and stays genuinely open: **V-430, V-380,
V-365, V-353, V-488**. Every other `V-xxx` row here is DORMANT (unblocks
with the shadow exit, `docs/PLAN-FINIR.md`): chart vision review stopped
under shadow-zero along with generation and the judge, so a brief-chart
finding cannot recur or be re-verified until it resumes. Also mis-filed
under this section rather than their own (grooming note, not moved to
avoid a transcription error in a 400+ row table): C-06, C-07, C-11 are
check-in text findings, and A-46 is a trading-agent Telegram-send finding.

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| V-519 | Aucune anomalie de lisibilité ou d’UX constatée sur ce rendu BRIEF. | 2026-08-09-swing (1×) | (à définir) |
| V-518 | Les prix "1,982" et "1,825" (cibles) sont en vert clair sur fond sombre, bon contraste ; les prix "1,917.5" et "1,882.5" en médaillon blanc sont bien lisibles — hiérarchie couleur cohérente, rien à corriger. | 2026-08-09-swing (1×) | (à définir) |
| V-517 | Léger encombrement de texte entre "AVWAP 1,919.7" et "VAH 1,907.5" à gauche (deux lignes très proches, quasi confondues visuellement) — fix : espacer verticalement de quelques px ou réduire légèrement la police d'un des deux labels. | 2026-08-09-swing (1×) | (à définir) |
| V-516 | Le pointillé blanc du prix courant (1916.5) traverse la zone neutre entre les deux boîtes sans collision ni ambiguïté — conforme au standard, rien à corriger. | 2026-08-09-swing (1×) | (à définir) |
| V-515 | Boîte verte (0.3R) au-dessus de LONG et boîte rouge (1.5R) sous SHORT posent l'asymétrie R:R en évidence — bon calibrage visuel, rien à signaler mais mérite d'être noté comme lisible correctement. | 2026-08-09-swing (1×) | (à définir) |
| V-514 | Contraste du pointillé du spot traversant la boîte verte LONG un peu faible sur mobile, sans conséquence fonctionnelle | 2026-08-09-swing (1×) | (à définir) |
| V-513 | Aucun défaut constaté sur ce rendu BRIEF. | 2026-08-09-swing (1×) | (à définir) |
| V-512 | pastille WAITING noire sur ligne pointillée, texte vert peu contrasté en thème sombre (fix : fond semi-transparent ou bordure) | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-511 | pastille WAITING placée sur zone rouge au lieu de l’arête d’entrée (contraste faible) | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-510 | Trois positions d'ancrage différentes pour les trois labels de niveau (stop, cible, pastille) | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-509 | +1.6R flotte dans la boîte verte sans ancrage au label cible 1,825 | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-508 | Label stop 1,917.5 frôle la graduation 1920.0 de l'axe, quasi-empilement en haut à droite | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-507 | pastille WAITING en brun foncé au lieu de pastille standardisée (cohérence visuelle pastille/état) | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-506 | « → +15.8R » un demi-cran trop petit pour mobile au centre de la boîte verte | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-505 | Cible 57,759 hors cadre : bord ondulé discret, le « ↓ prix » n'est pas soudé au bord écrêté — risque de lire ~60,600 comme la sortie | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| C-11 | **RÉGRESSION** (corrigé en 08-08 (r21)) — Pastille WAITING illisible : « brun foncé », « noire sur ligne pointillée, texte peu contrasté », « chevauche l'arête au lieu d'y être ancrée » — quatre occurrences au round 21, pendant que la pastille IN était confirmée « parfaitement alignée, conforme au rendu voulu » | 2026-08-08-preview-1837-2fe29e9 (1× depuis la correction) | Même géométrie, fond différent : à .96 sur un fill de .13 la pastille se lisait comme une puce sur du noir ; sur les fills relevés au round 19 elle se lit comme une tache brune. Fond **opaque** et filet dans la couleur de la carte, donc elle se lit comme un objet POSÉ sur l'arête et non comme un trou dans la boîte. `test_a_two_card_book_keeps_the_full_entry_pill` |
| V-504 | +2.7R en corps plus petit que les prix alors que c'est le résumé de la carte | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-503 | Label 63,700 posé sur le pointillé de la boîte, légèrement rogné — le décaler au-dessus comme 62,229 | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-502 | Fill de la boîte rouge trop sombre sur fond noir, chemin vers le stop quasi invisible sur mobile | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-501 | pastille IN parfaitement alignée sur l’arête commune des deux boîtes, conforme au rendu voulu | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-500 | +0.1R (pastille) et +2.2R (boîte) en typographie identique, risque de confusion P&L courant vs potentiel | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-499 | Boîte verte collée à l'axe de prix, marge droite nulle sous le badge natif — padding 2-3px | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-498 | Chart BRIEF conforme, aucune collision ni écart au rendu 2026-08-07 | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-497 | Contraste faible du texte orange « 0.3R · below 2R » sur fond vert sombre de la boîte cible LONG, en mobile sombre | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-496 | Prix 1,882.5 imprimé deux fois (sous boîte LONG et sur ligne SHORT) à quelques pixels — une seule impression suffit sur l'arête partagée | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-495 | label entrée collé à l’arête de la boîte verte, lisibilité réduite en 2s | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-494 | « 2.6R » trop proche du bord bas de la boîte verte du short, à recentrer | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-493 | Pastille SHORT 63,300 légèrement rognée/serrée contre le bord droit de son cadre | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-492 | Étiquettes AVWAP/VAH et pointillé spot quasi superposés vers 64,7–65,0k à gauche — trois traits horizontaux confondus sur mobile | 2026-08-08-preview-1837-2fe29e9 (1×) | (à définir) |
| V-491 | Entrée 1,955 lisible uniquement dans la pastille à gauche ; cible et stop sont près de l'axe droit — répéter le prix d'entrée à l'extrémité droite de l'arête partagée | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-490 | pastille WAITING chevauche légèrement le texte 1,917,5 et réduit la lisibilité immédiate de l’état | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-489 | Stop 1,917.5 et pointillé spot 1,915.5 quasi superposés (~3 px) : risque de lecture « stop touché » sur mobile ; épaissir légèrement le bord de stop | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-488 | Bord inférieur de la boîte verte coupé par le filigrane du volume (même si absent sur agent, le rendu mobile le laisse visible) | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-487 | Badge WAITING posé sur l’arête mais la mention « 62,500 » chevauche légèrement le texte +15,8R en mobile | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-486 | header « spot 64,948 » vs badge d'axe « 64947 » : divergence d'arrondi d'une unité entre deux affichages du même prix | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-485 | Badge WAITING texte noir sur rouge foncé → contraste faible mobile | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-484 | Spot affiché deux fois avec deux valeurs : header 64,948 vs badge natif 64947 — arrondi/source non unifiés | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-483 | Header « as of Aug 6, 03:31 UTC » alors que les bougies dépassent la graduation du 7 août — horodatage incohérent avec les données | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-482 | pastille IN posée sur l’arête partagée mais ratio +0.1R peu contrasté sur fond sombre mobile | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-481 | Spot et entrée quasi superposés (47 pts) : pointillé natif et ligne d'entrée fusionnent sur mobile, seule la pastille désambiguïse — vérifier son z-order en cas de chevauchement | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-480 | 1,882.5 imprimé deux fois (stop LONG + entrée SHORT) sans indice que c'est le même niveau | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-479 | Étiquette 1,917.5 (stop SHORT) quasi collée au pointillé du spot 1,915.5 — confusion de niveau possible sur mobile | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-478 | aucune anomalie d’affichage ou de standard relevée sur ce rendu BRIEF | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-477 | Étiquettes VAH 65,000 et AVWAP 64,715 empilées trop serrées à gauche, risque de chevauchement sur petit écran | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-476 | Étiquette AVWAP en gris trop sombre, quasi illisible sur mobile en thème sombre | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-475 | Header daté « Aug 6 » alors que l'axe des bougies dépasse le 7 — date du plan incohérente avec les données | 2026-08-08-preview-1757-032bb1e (1×) | (à définir) |
| V-474 | pastille WAITING collée au bord supérieur de la boîte rouge (risque collision) | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-473 | badge +1,6R chevauche graduation 1825, lisibilité réduite | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-472 | Étiquette stop 1 917,5 quasi confondue avec le pointillé spot 1 915,5 en haut de la boîte rouge — contraste de l'étiquette à renforcer | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-471 | Boîte rouge (stop) absente sur carte WAITING alors que le standard l’exige | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-470 | header « spot 64,948 » vs badge d'axe « 64947 » — deux arrondis pour le même prix sur la même image | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-469 | « → +2.7R » en corps plus petit que les prix de bord alors qu'il résume la carte | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-468 | fill de la boîte rouge (63,700→63,300) quasi invisible sur thème sombre mobile, seule la bordure dashed porte l'aire | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-467 | Étiquette du stop 64,000 flottante sous la boîte, ancrage incohérent avec la cible 66,924 collée au bord supérieur | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-466 | Remplissage de la boîte rouge trop sombre sur mobile thème sombre : le chemin vers le stop est quasi invisible face à la boîte verte | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-465 | Aucun défaut visuel ou UX sur ce rendu BRIEF (boîtes, ratios, structure et espacement conformes) | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-464 | Étiquette 1,917.5 (stop SHORT) quasi collée au badge natif 1915.5 : nombres proches confondables sur mobile — décaler à gauche | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-463 | Niveau partagé 1,882.5 imprimé deux fois à la même hauteur (bas boîte rouge LONG + entrée SHORT) — fusionner en une étiquette d'arête | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-462 | Texte des R-ratio trop serré dans les boîtes cibles | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-461 | Marge insuffisante entre volume profile et bougies sur mobile | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-460 | Collision ligne prix courant avec boîte LONG (masque l’étiquette d’entrée) | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-459 | Prix 63,700 collé au bord de sa boîte, manque de padding | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-458 | Pointillé AVWAP et marqueur de prix natif visuellement confondables dans la même zone | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-457 | AVWAP 64,715 en gris trop faible, quasi illisible sur mobile en thème sombre | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-456 | Étiquette SHORT 63,300 en collision avec la ligne d'entrée blanche, contraste dégradé | 2026-08-08-preview-1718-cb78b14 (1×) | (à définir) |
| V-455 | boîte rouge pour zone d’attente contredit légende « red = stop » | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-454 | « → +0.4R » trop petit et faible contraste par rapport aux pastilles de prix | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-453 | Label cible 1,982 chevauche le bord dashed supérieur et frôle le 1980.0 de l'axe | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-452 | Étiquette d'axe 1920.0 écrasée par le marqueur natif du spot 1915.5, graduation illisible | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-451 | +1.6R illisible, taille et position à corriger | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-450 | label 1917.5 et prix courant se superposent sur axe droit | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-449 | Le « +1.6R » est trop discret par rapport à la pastille WAITING — le payoff mérite le même corps de texte | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-448 | Pastille WAITING masque un segment du pointillé d'entrée au bord de la boîte rouge | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-447 | Cible 57,759 hors échelle : boîte verte écrêtée (zigzag), proportion visuelle ~4:1 contredit le +15.8R affiché | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-446 | pastille WAITING intégrée dans la boîte au lieu d’être flottante (réduit contraste mobile) | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-445 | Marqueur natif 64947 chevauche la graduation 64800 de l'axe | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-444 | Annotation +2.7R en faible contraste sur le fond vert sombre, dure à lire sur mobile | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-443 | Label 63,700 frôle l'arête dashed et n'est pas aligné comme 62,229 — ambigu à quel bord il appartient | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-442 | ratio net (+0.1R) affiché dans pastille mais sans contexte fill vs spot, ambigu pour livre | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-441 | pastille IN chevauche légèrement le marqueur prix natif, lisibilité 2s altérée sur mobile | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-94 | **RÉGRESSION** (corrigé en 08-08 (trouvé par `/code-review`)) — Le chart du livre devenait illisible au-delà de trois cartes : les pastilles débordaient sur la cellule voisine, opaques, par-dessus ses boîtes | 2026-08-08-preview-1632 (2×) | Mesuré, pas deviné : l'espace du plan tient TROIS boîtes à la largeur d'un téléphone. Le chart dessine les trois plus proches — ce qui est PORTÉ n'est jamais coupé — et le pied de page compte le reste (`+N further out, not drawn`), la règle que la file du livre suit déjà. `test_the_book_chart_draws_what_it_can_read_and_counts_the_rest`, `test_the_book_chart_never_drops_what_is_carried` |
| V-440 | Le ratio +2.2R est en corps plus petit que les prix d'arête alors que c'est l'info décisionnelle | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-439 | Étiquette d'axe du spot (64947) colle à la pastille IN 64,900, les deux lignes horizontales se confondent à cette échelle | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-438 | Prix du stop (64,000) flotte sous la boîte rouge au lieu d'être ancré sur son arête, risque de collision avec bougies/gridline sur livre dense | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-437 | texte R-ratio trop petit, illisible mobile | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-436 | Empilement serré côté axe : badge spot 1,915.5 masque la graduation 1,920.0 et frôle le label 1,917.5 du stop short (~30 px, mobile) | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-435 | ligne prix courant traverse la boîte LONG sans gêner la lecture des R | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-434 | Prix 64,000 (stop long) flottant entre sa boîte et le label 63,700, appartenance ambiguë | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-433 | Étiquettes VAH/AVWAP quasi accolées à gauche, congestion 64,7–65,0k sur mobile | 2026-08-08-preview-1632 (1×) | (à définir) |
| V-432 | Cible sous entrée sans état pastille sur carte courte | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-431 | Étiquette « 1,917.5 » frôle la ligne pointillée du prix courant (1 915,5), lisibilité limite sur mobile | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-95 | **RÉGRESSION** (corrigé en 08-08 (r17)) — **Régression au round 17** : deux cartes partageaient à nouveau un cadre — alors que la division avait été livrée deux heures plus tôt | 2026-08-08-preview-1558 (1× depuis la correction) | `deploy/preview.py` portait sa PROPRE copie de « ce que montre le chart du livre », sous un commentaire affirmant qu'elle correspondait au runner. Elle a cessé de correspondre le jour de la division, et le panel a donc jugé un artefact que la production ne produit plus. La règle a une seule maison (`_book_chart_cards`) et les deux appelants la demandent — une file unique, à travers les actifs, ce qui est aussi pourquoi elle tourne APRÈS la boucle par actif. `test_the_preview_draws_the_book_the_way_the_runner_draws_it`, `test_the_preview_asks_for_one_queue_across_assets`, `test_every_book_chart_name_is_visible_to_the_panels_glob` |
| V-430 | Pastille IN chevauche ligne prix + bord boîte rouge (AGENT) | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-429 | Texte +15,8R en vert sombre à faible contraste en bas de la boîte cible de la carte 3 | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-428 | Pastille WAITING 63,300 collée sous l'arête stop 63,700 (carte 2), les deux prix se compressent sur mobile | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-427 | Label 1,917.5 (stop SHORT) quasi aligné avec le marqueur natif 1915.5 sur l'axe — deux nombres proches confusables sur mobile | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-426 | box LONG masque légèrement le marqueur spot natif sur l’axe droit | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-425 | Étiquettes AVWAP 64,715 et VAH 65,000 empilées trop serré à gauche, le pointillé AVWAP frôle le texte VAH | 2026-08-08-preview-1558 (1×) | (à définir) |
| V-424 | Marqueur prix natif traverse boîtes sans halo (lisibilité 2s) | 2026-08-08-preview-1420 (1×) | (à définir) |
| V-92 | **RÉGRESSION** (corrigé en 08-08 (r15→r16)) — « Tiret gris orphelin après la pastille », **revenu sous une autre forme** au round 16 : il n'y a plus de ligne en attente, mais l'entrée est toujours dessinée — c'est l'arête que les deux boîtes partagent — et une pastille opaque qui en couvre tout sauf les derniers pixels laisse une marque qui se lit comme un résidu | 2026-08-08-preview-1420 (1× depuis la correction) | Sous une période de tiret, le fond de la pastille absorbe ce qui reste. `test_no_stub_survives_beside_an_entry_pill` |
| V-423 | Pastille IN chevauche ligne prix sans offset nuisible | 2026-08-08-preview-1420 (1×) | (à définir) |
| V-422 | Remplissage des boîtes rouges (stop 64,000, 63,700→63,300) trop sombre : le risque est quasi invisible sur thème sombre | 2026-08-08-preview-1420 (1×) | (à définir) |
| V-421 | boîtes trop serrées, pas de respiration pour lecture rapide en 2 s | 2026-08-08-preview-1420 (1×) | (à définir) |
| V-420 | les lignes d'entrée en fondu s'étendent jusqu'au bord gauche par-dessus les bougies, alors que le plan doit vivre à droite | 2026-08-08-preview-1420 (1×) | (à définir) |
| V-85 | **RÉGRESSION** (corrigé en 08-08 (r14→r17)) — Même prix, deux graphies : l'entrée d'une branche et le stop de l'autre à la même hauteur, lus comme deux niveaux — **quatre rounds**, et structurel : les deux branches partagent les bords de la zone de non-trade | 2026-08-08-preview-1420 → 2026-08-08-preview-1632 (4×) | **Arbitrage Vincent** sur un vrai conflit entre deux lignes fermées. « Chaque boîte nomme sa propre arête » ne peut pas céder — supprimer un nombre avait donné « stop du LONG sans prix affiché », filé deux fois dont une GRAVE. « Un prix imprimé une seule fois » ne peut pas céder non plus. Les deux nombres restent ; ce qui part, c'est la CONTRADICTION entre eux : un prix porté par deux rôles ne porte la couleur d'aucun des deux, exactement comme une étiquette de contexte fusionnée depuis le round 4. L'œil lit un niveau avec deux boîtes qui le touchent, ce qui est la vérité. `test_a_price_carried_by_two_roles_wears_one_colour` |
| V-419 | aucune nouvelle friction UX visible sur ce rendu BRIEF | 2026-08-08-preview-1420 (1×) | (à définir) |
| V-91 | **RÉGRESSION** (corrigé en 08-08 (r14→r17)) — **Étiquette collée au bord de sa boîte, et chevauchant les pointillés** — onze occurrences au round 17, le finding dominant du round | 2026-08-08-preview-1420 → 2026-08-08-preview-1558 (3×) | Deux causes, deux correctifs. Le ratio prenait son retrait depuis l'ÉTIQUETTE de cible, qui est posée JUSTE À L'EXTÉRIEUR de la boîte : il atterrissait donc à trois pixels de la bordure. Mesuré depuis l'arête de la boîte, le retrait est le même partout — sauf quand l'étiquette de cible a elle-même été poussée au cadre, où l'ancien placement reprend. Et toute étiquette de plan porte désormais un fond discret, comme les étiquettes de contexte : traversée par le pointillé natif ou par les tirets d'une boîte en attente, elle se lisait un chiffre à la fois. `test_a_target_near_the_frame_does_not_stack_its_ratio_on_its_price`, `test_no_two_chart_labels_overlap` |
| V-418 | Bande 64,700–65,000 : quatre horizontales empilées, étiquettes VAH/AVWAP presque en collision à gauche | 2026-08-08-preview-1420 (1×) | (à définir) |
| V-86 | **RÉGRESSION** (corrigé en 08-08 (r14→r16)) — **Ratios R trop petits et trop fins sur mobile sombre** — six occurrences en un seul round, les deux voix, les quatre charts. Le finding le plus répété du round 16 | 2026-08-08-preview-1420 (2×) | Il était trois tailles sous le prix qu'il qualifie et d'une graisse en dessous, alors que c'est le nombre qui price le trade. Une taille en dessous, même graisse : la hiérarchie survit à un cran. `test_the_ratio_is_not_the_smallest_text_on_the_chart`. **Rouvert au round 18 avec un MEILLEUR argument** (cinq occurrences) : plus « illisible » mais « en corps plus petit que les prix d'arête alors que c'est l'info décisionnelle ». Un prix dit où ; le ratio dit si ça vaut le coup. Même corps que les prix, plus un cran en dessous |
| V-84 | **RÉGRESSION** (corrigé en 08-08 (r14→r16)) — Le marqueur de prix natif masque une graduation de l'axe (65 000, 1,920.0) — filé à chaque round depuis le 08-05 | 2026-08-08-preview-1420 → 2026-08-08-preview-1757-032bb1e (3×) | **REFUSÉ.** C'est le comportement standard de la librairie : sur TradingView aussi le badge de dernier prix couvre la graduation qu'il chevauche. Le corriger, c'est combattre le standard qu'on a adopté précisément pour ne pas réinventer la roue (V-93). Le prix est lisible sur le badge, qui est plus grand que la graduation qu'il cache. `SUPERSEDED` si un jour on quitte le marqueur natif |
| V-417 | prix d’entrée short ancré en haut de boîte au lieu de la ligne d’entrée | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-416 | Tiret gris orphelin après chaque pastille d'entrée, bruit visuel sans fonction | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-415 | Remplissage des boîtes rouges quasi invisible sur fond sombre mobile, seul le contour dashed les délimite | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-414 | Pastilles agent portent le côté (WAITING LONG/SHORT) au lieu de l'état seul, écart au standard | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-413 | Collision visuelle et chevauchement des boîtes pointillées des positions en attente (WAITING 62,500 et 63,300) | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-412 | Glow de la ligne de fill trop brillant, masque partiellement les bougies récentes | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-411 | Points parasites « . » isolés après les deux pastilles WAITING | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-410 | Cible 57,759 hors cadre : boîte verte tronquée sans marquage, hauteur non proportionnelle au R affiché | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-409 | Bordure rouge SHORT manque de contraste sur fond noir | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-408 | Texte ratios trop petit dans boîtes (brief mobile) | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-407 | Remplissage des boîtes trop transparent en thème sombre, distinction portée par les seules bordures | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-406 | Label stop short 1,917.5 quasi collé au marqueur natif 1,915.5 sur l'axe, risque de confusion | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-405 | Double label 1,882.5 (bas du stop long + entrée SHORT) empilés sur la même ligne, lisible comme deux niveaux | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-404 | Aucun écart constaté sur ce brief (structure + branches nettes) | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-403 | Volume Profile incomplet sur le contexte gauche (niveau VAH manquant) | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-402 | Collision visuelle entre le marqueur spot natif de l'axe et le label d'entrée LONG 64,900 | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-401 | Header daté Aug 6 alors que l'axe montre des bougies après le 7 — datation à vérifier | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-400 | Étiquette SHORT 63,300 chevauche la boîte rouge du stop ; empilement serré avec 63,700 | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-399 | Ligne d'entrée LONG 64,900 et pointillé du prix (64,948) quasi superposés, ambiguïté au premier regard | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-398 | VAH non étiqueté alors que le standard brief annonce POC+VAH+VAL ; bord haut de la value area muet | 2026-08-08-preview-1107 (1×) | (à définir) |
| V-397 | Respect total du format livre (pastilles WAITING + boîtes risque) | 2026-08-08-preview (1×) | (à définir) |
| V-396 | Label stop 1,917.5 frôle le marqueur natif du prix 1,915.5 — serré sur mobile | 2026-08-08-preview (1×) | (à définir) |
| V-395 | Stop long 1,882.5 et pastille short 1,882.5 quasi empilés, deux textes rouges confondables sur mobile | 2026-08-08-preview (1×) | (à définir) |
| V-394 | Superposition horizontale/visuelle des boîtes de risque des ordres WAITING | 2026-08-08-preview (1×) | (à définir) |
| V-393 | Ligne du prix courant en collision visuelle directe avec le badge de position active | 2026-08-08-preview (1×) | (à définir) |
| V-392 | étiquettes des deux cartes WAITING très proches (62,229/+2.7R vs WAITING 62,500) : risque d'empilement si une carte s'ajoute | 2026-08-08-preview (1×) | (à définir) |
| V-391 | pastille IN LONG 64,900 collée au marqueur spot 64,947 : deux repères quasi confondus sur mobile | 2026-08-08-preview (1×) | (à définir) |
| V-390 | cible 57,759 hors cadre : boîte +15.8R tronquée, la géométrie ne reflète plus le R | 2026-08-08-preview (1×) | (à définir) |
| V-389 | Date plan 2026-08-06 inutilement future, risque de confusion lecteur | 2026-08-08-preview (1×) | (à définir) |
| V-388 | Texte des ratios (0.3R / 1.5R) un peu petit, lisibilité marginale sur mobile sombre | 2026-08-08-preview (1×) | (à définir) |
| V-387 | Étiquette rouge 1,882.5 sous la boîte long flottante, appartenance ambiguë (stop long vs entrée short) | 2026-08-08-preview (1×) | (à définir) |
| V-386 | Étiquette stop short 1,917.5 collée au marqueur spot 1,915.5, risque de confusion sur mobile | 2026-08-08-preview (1×) | (à définir) |
| V-385 | Aucune anomalie UX ou écart standard détectée sur ce brief | 2026-08-08-preview (1×) | (à définir) |
| V-384 | VAH manquante sur le profil de volume du chart de brief (seuls POC et VAL sont affiches) | 2026-08-08-preview (1×) | (à définir) |
| V-383 | Boîte rouge du LONG peu contrastée sur le fond bleuté de la value area | 2026-08-08-preview (1×) | (à définir) |
| V-382 | Empilement label LONG 64,900 / pointillé spot / tag d'axe 64947 dans la même zone verticale sur mobile | 2026-08-08-preview (1×) | (à définir) |
| V-381 | VAH non étiqueté alors que le standard brief impose POC+VAH+VAL ; le haut de la bande (~64,900) est muet | 2026-08-08-preview (1×) | (à définir) |
| V-380 | deux setups opposés sur un chart agent (livre) | 2026-08-08-preview (1×) | (à définir) |
| C-06 | **RÉGRESSION** (corrigé en 08-08 (r12→r16)) — **Régression au round 16** : le gras englobait le qualificatif de distance sur deux des trois branches | 2026-08-08-preview → 2026-08-08-preview-1420 (3×) | Le gras porte LA POSTURE, dans les trois branches. Deux d'entre elles mettaient la phrase de déclenchement en gras et la posture en maigre — la règle inversée exactement là où il se passe quelque chose. `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day`, `test_checkin_intraday_breach_switches_to_watching_wording` |
| V-379 | remplissages des boîtes quasi noirs, le vert/rouge ne tient qu'aux bords dashed | 2026-08-08-preview (1×) | (à définir) |
| V-378 | label cible short 1,917.5 frôle le pointillé spot 1915.5, lecture fusionnée possible | 2026-08-08-preview (1×) | (à définir) |
| V-377 | empilement à 1,882.5 : stop long, entrée short et pastille au même niveau, trois libellés redondants proches | 2026-08-08-preview (1×) | (à définir) |
| V-376 | boîte +15.8R descend très bas mais reste lisible sans troncature apparente | 2026-08-08-preview (1×) | (à définir) |
| A-46 | **RÉGRESSION** (corrigé en 08-07 (found by `/code-review`)) — Two more halves of the same fix: the state collection was moved outside the send `try` on the FRESH path only (the cached-read path still lost the day's event to a Telegram hiccup), and `_send_agent_note` still returned early without an agent bot — silently costing the weekly, which goes out on the DEFAULT bot, its exposure block, its book and its chart | 2026-08-08-preview (1× depuis la correction) | Both paths collect outside the try; only the SEND depends on the agent bot — `judgement` — neither the Telegram-hiccup path nor the no-agent-bot path is driven |
| V-375 | Pastille de position active contenant le côté "IN LONG" au lieu de l'état seul "IN" | 2026-08-08-preview (1×) | (à définir) |
| V-374 | point parasite rendu à droite de chaque pastille WAITING | 2026-08-08-preview (1×) | (à définir) |
| V-373 | labels « 62,800 » et « WAITING 63,300 » à la limite de la collision entre les deux cartes en attente | 2026-08-08-preview (1×) | (à définir) |
| V-372 | pastilles WAITING posées SUR leur boîte de stop : l'aire de risque des deux ordres en attente est masquée | 2026-08-08-preview (1×) | (à définir) |
| V-371 | Chevauchement de l'étiquette VAH avec les mèches de bougies à gauche | 2026-08-08-preview (1×) | (à définir) |
| V-370 | Chevauchement de la boîte de risque Long sur l'historique des bougies récentes | 2026-08-08-preview (1×) | (à définir) |
| V-369 | Collision visuelle entre la ligne de spot native (1 915,5) et le texte du stop Short (1 917,5) | 2026-08-08-preview (1×) | (à définir) |
| V-368 | Empilement serré « 1.5R · below 2R » / « 1,825 » au bas de la boîte short | 2026-08-08-preview (1×) | (à définir) |
| V-367 | Header no-trade + plan visibles (non standard agent) | 2026-08-08-preview (1×) | (à définir) |
| V-366 | Deux setups long/short simultanés au lieu du livre seul | 2026-08-08-preview (1×) | (à définir) |
| V-365 | Pastille d’état absente sur chart agent | 2026-08-08-preview (1×) | (à définir) |
| V-364 | Étiquette SHORT 63,300 chevauche le bord bas de la boîte stop 63,700 | 2026-08-08-preview (1×) | (à définir) |
| V-363 | Étiquette LONG 64,900, pointillé du prix et tag d'axe 64947 quasi superposés : lecture au-dessus/au-dessous du trigger ambiguë | 2026-08-08-preview (1×) | (à définir) |
| V-362 | VAH non étiqueté alors que POC et VAL le sont ; la confluence entrée long = bord haut de la value area est invisible | 2026-08-08-preview (1×) | (à définir) |
| V-361 | Texte cible +0,4R / −1,6R peu lisible sur fond sombre (taille) | 2026-08-08-preview (1×) | (à définir) |
| V-360 | Boîte short : étiquette 1 917,5 flottante hors alignement axe droit | 2026-08-08-preview (1×) | (à définir) |
| V-359 | Textes de prix et d'ordres chevauchant les lignes pointillées des boîtes de risque | 2026-08-08-preview (1×) | (à définir) |
| V-358 | Fill de la boîte rouge du short quasi invisible en thème sombre, seules les bordures portent l'info | 2026-08-08-preview (1×) | (à définir) |
| V-357 | Niveau 1,882.5 affiché deux fois côte à côte (stop long + pastille short) en styles différents | 2026-08-08-preview (1×) | (à définir) |
| V-356 | Pastilles WAITING incluent LONG/SHORT, redondant avec couleur et aire, contraire au standard état-seul | 2026-08-08-preview (1×) | (à définir) |
| V-355 | ratios R en police trop fine pour mobile 2s | 2026-08-08-preview (1×) | (à définir) |
| V-354 | boîtes WAITING trop serrées verticalement | 2026-08-08-preview (1×) | (à définir) |
| V-353 | pastille IN chevauche boîte rouge sur agent | 2026-08-08-preview (1×) | (à définir) |
| V-352 | Cible 57 759 affichée visuellement au-dessus du niveau 60 000 sur l'axe Y pour l'ordre WAITING 62 500 | 2026-08-08-preview (1×) | (à définir) |
| V-351 | points « . » parasites flottant à droite des pastilles WAITING 62,500 et 63,300 | 2026-08-08-preview (1×) | (à définir) |
| V-350 | pastille « IN LONG » porte le côté contrairement au standard (état seul) et aux pastilles WAITING | 2026-08-08-preview (1×) | (à définir) |
| V-349 | trait blanc épais non étiqueté ~64 650 traversant la pastille IN, pris pour un niveau du plan | 2026-08-08-preview (1×) | (à définir) |
| V-348 | Label entrée LONG manque padding interne vs bord boîte | 2026-08-08-preview (1×) | (à définir) |
| V-347 | Texte ratios R trop petit et faible contraste dans boîtes sur mobile | 2026-08-08-preview (1×) | (à définir) |
| V-346 | annotation « 1.5R · below 2R » frôle le bord bas de la boîte verte short, padding inégal | 2026-08-08-preview (1×) | (à définir) |
| V-345 | badge spot natif masque la graduation d'axe 1920.0 | 2026-08-08-preview (1×) | (à définir) |
| V-344 | label stop 1,917.5 quasi collé au badge spot 1915.5, confusion possible sur mobile | 2026-08-08-preview (1×) | (à définir) |
| V-343 | double label 1,882.5 (stop long + entrée short) au même niveau, lit comme deux niveaux distincts | 2026-08-08-preview (1×) | (à définir) |
| C-07 | **RÉGRESSION** (corrigé en 08-08 (r13)) — The breach branch had crept back a BIAS clause ("sellers no longer in control intraday") the arbitration removed | 2026-08-08-preview (2×) | Gone. Readings are the brief's job; same test — `test_every_checkin_branch_names_the_close_and_the_distance` |
| V-342 | VAH absente du profil de volume (seuls POC et VAL sont affichés à gauche) | 2026-08-08-preview (1×) | (à définir) |
| V-341 | Spot header 64,948 vs marqueur axe 64947 : arrondi/source incohérents | 2026-08-08-preview (1×) | (à définir) |
| V-340 | Étiquette LONG 64,900 quasi superposée au marqueur natif 64947 au bord droit | 2026-08-08-preview (1×) | (à définir) |
| V-339 | VAH absent : standard = POC+VAH+VAL, seul le bord haut de la value area n'est pas étiqueté | 2026-08-08-preview (1×) | (à définir) |
| V-338 | « plan of Aug 6 » antérieur à la dernière bougie visible (Aug 7+) — le plan se lit comme périmé | 2026-08-08 (1×) | (à définir) |
| V-337 | « 1,882.5 » dupliqué au même niveau (stop long rouge + entrée SHORT blanche), attribution ambiguë | 2026-08-08 (1×) | (à définir) |
| V-336 | VAH non étiqueté alors que le standard affiche POC + VAH + VAL | 2026-08-08 (1×) | (à définir) |
| V-335 | Boîte rouge du SHORT trop mince : label stop 63,700 quasi en collision avec la pill SHORT 63,300 | 2026-08-08 (1×) | (à définir) |
| V-334 | Cartes sans pastille d'état WAITING/IN alors que le trade est dessiné dans l'espace plan | 2026-08-08 (1×) | (à définir) |
| V-333 | label stop 1,917.5 quasi confondu verticalement avec le marqueur natif 1915.5 de l'axe | 2026-08-08 (1×) | (à définir) |
| V-332 | pastilles WAITING portent LONG/SHORT alors que le standard veut l'état seul (couleur + géométrie disent déjà le côté) | 2026-08-08 (1×) | (à définir) |
| V-331 | Pastille WAITING 63,300 frôle le bord droit de sa boîte pointillée, risque de collision sur écran étroit | 2026-08-08 (1×) | (à définir) |
| V-330 | +2.2R flotte haut dans la boîte verte, loin de la pastille d'entrée — aller-retour visuel | 2026-08-08 (1×) | (à définir) |
| V-76 | **RÉGRESSION** (corrigé en 08-07 (r12)) — "Boîte +15.8R tronquée : cible 57,759 hors cadre, le bas de boîte se lit comme la cible" | 2026-08-08 (1× depuis la correction) | `test_a_clipped_box_does_not_pretend_its_edge_is_the_target` — the border on the CLIPPED side is dropped: an open edge is what "it continues past here" looks like, and a closed one was a lie about where the target is |
| V-329 | Prix de stop rouge sombre trop faibles en contraste sur fond sombre mobile | 2026-08-07-preview (1×) | (à définir) |
| V-328 | Les lignes dashed d'ordre s'étendent sur toute la largeur du panneau et traversent les cartes voisines | 2026-08-07-preview (1×) | (à définir) |
| V-327 | Le +0.1R de la carte 1,787.5 flotte sous la boîte, détaché visuellement de sa carte | 2026-08-07-preview (1×) | (à définir) |
| V-326 | Labels de bord de boîte en collision entre cartes adjacentes (WAITING 1,882.5 vs prix 1,882.5, cartes droites empilées) | 2026-08-07-preview (1×) | (à définir) |
| V-325 | Sens (SHORT) absent des pills WAITING, inféré de la géométrie seulement | 2026-08-07-preview (1×) | (à définir) |
| V-324 | Label « +2.7R » traversé par la ligne pointillée de l'entrée 62,500 | 2026-08-07-preview (1×) | (à définir) |
| V-323 | Boîte +15.8R tronquée : cible 57,759 hors cadre, le bas de boîte se lit comme la cible | 2026-08-07-preview (1×) | (à définir) |
| V-322 | Bornes de la no-trade zone absentes du header alors que la décision les y place | 2026-08-07-preview (1×) | (à définir) |
| V-321 | Ligne d'entrée SHORT 1,882.5 prolongée sur les bougies se confond avec VAH 1,880 (2,5 $ d'écart) sur petit écran | 2026-08-07-preview (1×) | (à définir) |
| V-320 | Label rouge « 1,882.5 » (stop long) quasi empilé avec « SHORT 1,882.5 » à la même hauteur — risque de lecture en doublon sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-319 | Placement du ratio R incohérent entre les deux boîtes cibles (haut pour le long, bas pour le short) | 2026-08-07-preview (1×) | (à définir) |
| V-318 | Marqueur natif 1903.5 masque partiellement la graduation 1900 de l'axe | 2026-08-07-preview (1×) | (à définir) |
| V-317 | Label rouge « 0.3R · below 2R » placé dans la boîte verte du long, couleur contradictoire | 2026-08-07-preview (1×) | (à définir) |
| V-316 | Bas de la boîte rouge du LONG frôle la ligne SHORT 1,882.5, niveau ambigu | 2026-08-07-preview (1×) | (à définir) |
| V-315 | « spot 64,369 » du header redondant avec le marqueur natif de l'axe | 2026-08-07-preview (1×) | (à définir) |
| V-314 | Footer en une ligne longue et petit corps, peu lisible sur mobile sans zoom | 2026-08-07-preview (1×) | (à définir) |
| V-313 | Étiquette « SHORT 63,300 » en collision avec la boîte rouge du short et proche de « 63,700 » | 2026-08-07-preview (1×) | (à définir) |
| V-312 | Marqueur axe 1903,5 quasi superposé au niveau d'entrée 1905 sur l'axe droit | 2026-08-07-preview (1×) | (à définir) |
| V-311 | Légende mentionne « dashed = order waiting » sans ordre en attente sur le chart | 2026-08-07-preview (1×) | (à définir) |
| V-310 | Prix du stop 64,000 détaché du bord inférieur de la boîte rouge | 2026-08-07-preview (1×) | (à définir) |
| V-309 | L'étiquette IN LONG empiète sur les dernières bougies côté gauche de la ligne d'entrée | 2026-08-07-preview (1×) | (à définir) |
| V-308 | Le tag natif du prix courant chevauche le bord droit des boîtes sur l'axe | 2026-08-07-preview (1×) | (à définir) |
| V-307 | Ligne pointillée du spot traverse la boîte rouge du short (bruit mineur) | 2026-08-07-preview (1×) | (à définir) |
| V-306 | Annotations de ratio (0.3R/1.5R) trop petites et peu contrastées sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-305 | Ligne d'entrée SHORT 1,882.5 quasi confondue avec VAH 1,880 | 2026-08-07-preview (1×) | (à définir) |
| V-304 | Tick horaire « 12:00 » isolé, granularité incohérente de l'axe temps | 2026-08-07-preview (1×) | (à définir) |
| V-303 | Libellé « 2.6R » détaché de sa boîte, près du bord bas de l'écran | 2026-08-07-preview (1×) | (à définir) |
| V-302 | No-trade zone uniquement textuelle dans le header, aucun bandeau visuel sur le chart | 2026-08-07-preview (1×) | (à définir) |
| V-301 | Marqueur spot 1903.5 chevauche le marqueur d'entrée 1,905 sur l'axe des prix | 2026-08-07-preview (1×) | (à définir) |
| V-300 | Étiquette « 64,000 » détachée du bord de la boîte rouge, ancrage flottant | 2026-08-07-preview (1×) | (à définir) |
| V-299 | Ligne d'entrée blanche trop fine pour un repère principal sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-298 | Étiquette de position « IN LONG 64,900 · -0.6R » chevauche les mèches des dernières bougies | 2026-08-07-preview (1×) | (à définir) |
| V-297 | Libellés de ratio placés incohéremment (haut de boîte vs bas de boîte) | 2026-08-07-preview (1×) | (à définir) |
| V-296 | Prix | 2026-08-07-preview (1×) | (à définir) |
| V-295 | Lignes d'entrée étendues à gauche traversent les bougies récentes | 2026-08-07-preview (1×) | (à définir) |
| V-294 | Zone no-trade citée dans le titre mais non dessinée sur le chart | 2026-08-07-preview (1×) | (à définir) |
| V-293 | Label SHORT 63,300 chevauche bord de boîte rouge et ligne d'entrée | 2026-08-07-preview (1×) | (à définir) |
| V-292 | Prix d'entrée 1,905 absent de l'axe, seul le spot y est marqué | 2026-08-07-preview (1×) | (à définir) |
| V-291 | Label « IN LONG 1,905 0.0R » collé à la jonction des boîtes verte/rouge | 2026-08-07-preview (1×) | (à définir) |
| V-290 | Marqueur de prix courant 1903.5 chevauche un second libellé sur l'axe (empilement illisible) | 2026-08-07-preview (1×) | (à définir) |
| V-289 | Ligne d'entrée pointillée alors que la position est active, contraire à la sémantique du standard (pointillé = ordre en attente) | 2026-08-07-preview (1×) | (à définir) |
| V-288 | Prix spot dupliqué entre header et marqueur d'axe | 2026-08-07-preview (1×) | (à définir) |
| V-287 | Label « -0.6R » touche l'arête gauche des boîtes cible/stop | 2026-08-07-preview (1×) | (à définir) |
| V-286 | P&L courant négatif (-0.6R) affiché en vert, contredit l'état perdant de la position | 2026-08-07-preview (1×) | (à définir) |
| V-285 | Libellé NO TRADE placé sur les bougies hors de sa zone | 2026-08-07-preview (1×) | (à définir) |
| V-284 | Badges R redondants et trop petits pour mobile | 2026-08-07-preview (1×) | (à définir) |
| V-283 | Empilement de labels à 1 882,5 (SHORT, étiquette dupliquée, VAH) | 2026-08-07-preview (1×) | (à définir) |
| V-282 | Boîtes stop du long et du short se chevauchent horizontalement | 2026-08-07-preview (1×) | (à définir) |
| V-281 | Zone no-trade et boîte stop du long visuellement identiques (même hachurage, mêmes bornes) | 2026-08-07-preview (1×) | (à définir) |
| V-280 | Prix de stops 64,000 et 63,700 proches, attribution ambiguë entre les deux setups | 2026-08-07-preview (1×) | (à définir) |
| V-279 | Footer de règles trop dense pour lecture mobile | 2026-08-07-preview (1×) | (à définir) |
| V-278 | Hachure no-trade empilée sous la boîte stop du long, bord rouge peu lisible | 2026-08-07-preview (1×) | (à définir) |
| V-277 | Timeframe 4h absent du titre, présent seulement dans la légende en bas | 2026-08-07-preview (1×) | (à définir) |
| V-276 | Ligne d'entrée pleine largeur traversant tout l'historique, bruit visuel à gauche du plan | 2026-08-07-preview (1×) | (à définir) |
| V-275 | Label d'entrée « IN LONG 1,905 0.0R » quasi en collision avec le marqueur de prix 1903.5 sur l'axe | 2026-08-07-preview (1×) | (à définir) |
| V-274 | Ligne d'entrée blanche traverse tout l'historique au lieu d'être confinée à droite | 2026-08-07-preview (1×) | (à définir) |
| V-273 | PnL courant -0.6R non teinté en rouge malgré position perdante | 2026-08-07-preview (1×) | (à définir) |
| V-272 | Label VAH 1,880 redondant avec graduation d'axe 1880.0 | 2026-08-07-preview (1×) | (à définir) |
| V-271 | Zone no-trade non ombrée, seulement texte flottant | 2026-08-07-preview (1×) | (à définir) |
| V-270 | Ratio 0.3R du long illisible face à une boîte de stop disproportionnée | 2026-08-07-preview (1×) | (à définir) |
| V-269 | Textes de ratio/trigger tronqués sur les deux boîtes (« under the 2… ») | 2026-08-07-preview (1×) | (à définir) |
| V-268 | « NO TRADE » faible contraste et ch | 2026-08-07-preview (1×) | (à définir) |
| V-267 | Lignes d'entrée blanches pleine largeur confondables avec des S/R historiques | 2026-08-07-preview (1×) | (à définir) |
| V-266 | Ligne d'entrée blanche traversant tout l'historique, alourdit la lecture | 2026-08-07-preview (1×) | (à définir) |
| V-265 | Timestamp header (Aug 6) incohérent avec l'axe temporel (bougies au 7) | 2026-08-07-preview (1×) | (à définir) |
| V-264 | Affichage « -0.0R » ambigu sur la ligne d'entrée | 2026-08-07-preview (1×) | (à définir) |
| V-263 | Boîte rouge (stop) quasi invisible sur fond sombre, opacité insuffisante | 2026-08-07-preview (1×) | (à définir) |
| V-262 | P&L négat | 2026-08-07-preview (1×) | (à définir) |
| V-261 | Étiquette IN LONG chevauche bordures de boîtes et frôle l'axe des prix | 2026-08-07-preview (1×) | (à définir) |
| V-260 | En-tête « plan of » incohérent avec une position ouverte « IN LONG » | 2026-08-07-preview (1×) | (à définir) |
| V-259 | Boîte verte du short chevauche la value area, contraste affa | 2026-08-07-preview (1×) | (à définir) |
| V-258 | Boîtes rouges des deux trades quasi jointives, lues comme un seul bloc | 2026-08-07-preview (1×) | (à définir) |
| V-257 | Empilement d'étiquettes SHORT/stop/axe autour de 1 882,5 illisible sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-256 | Boîte short et prix 62,229 trop proches de l'axe des prix | 2026-08-07-preview (1×) | (à définir) |
| V-255 | Watermark NO TRADE partiellement masqué par les bougies | 2026-08-07-preview (1×) | (à définir) |
| V-254 | Pointillé du prix courant traverse la boîte stop du long | 2026-08-07-preview (1×) | (à définir) |
| V-253 | Étiquette SHORT 63,300 chevauche ligne/boîte et stop 63,700 duplique le POC | 2026-08-07-preview (1×) | (à définir) |
| V-252 | Fill des boîtes stop rouges quasi invisible en thème sombre | 2026-08-07-preview (1×) | (à définir) |
| V-251 | Légende footer « Trigger » inadaptée à un chart | 2026-08-07-preview (1×) | (à définir) |
| V-250 | Horodatage titre (Aug 6) incohérent avec dernières bougies proches du tick 7 | 2026-08-07-preview (1×) | (à définir) |
| V-249 | Footer « trigger = daily close » contredit le statut position ouverte (IN LONG) | 2026-08-07-preview (1×) | (à définir) |
| V-248 | Volume profile POC/VAH/VAL exigé par le standard totalement absent | 2026-08-07-preview (1×) | (à définir) |
| V-247 | No-trade zone annoncée en header mais non matérialisée sur le chart | 2026-08-07-preview (1×) | (à définir) |
| V-246 | Label « SHORT 63,300 » à cheval sur la frontière boîte rouge/verte, rôle ambigu | 2026-08-07-preview (1×) | (à définir) |
| V-245 | Boîte rouge du LONG chevauche le marqueur de prix courant et sa ligne pointillée | 2026-08-07-preview (1×) | (à définir) |
| V-244 | Ligne d'entrée SHORT rouge, même code couleur que le stop, entrée/stop confondables | 2026-08-07-preview (1×) | (à définir) |
| V-243 | Hachures de la no-trade zone trop bruyantes sur grande surface | 2026-08-07-preview (1×) | (à définir) |
| V-242 | Trigger LONG vert confondu avec la couleur des bougies haussières | 2026-08-07-preview (1×) | (à définir) |
| V-241 | TP short et SL short partagent même rouge pointillé, icônes ◎/✕ trop petites pour différencier | 2026-08-07-preview (1×) | (à définir) |
| V-240 | Empilement de 4 étiquettes entre 1,880 et 1,920 à droite, collision probable sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-239 | Texte d'étiquettes traversé par les lignes (TP long, SHORT), lisibilité réduite | 2026-08-07-preview (1×) | (à définir) |
| V-238 | Statut « IN » (position remplie) peu saillant, explication reléguée au footer | 2026-08-07-preview (1×) | (à définir) |
| V-237 | TP short et SL visuellement quasi identiques (rouge pointillé, icônes trop petits) | 2026-08-07-preview (1×) | (à définir) |
| V-236 | Absence d'indicateurs de sens (flèches) et de R:R | 2026-08-07-preview (1×) | (à définir) |
| V-235 | Chevauchement labels/tag prix/candles sur le bord droit | 2026-08-07-preview (1×) | (à définir) |
| V-234 | SL et TP short visuellement quasi identiques (pointillés rouges) | 2026-08-07-preview (1×) | (à définir) |
| V-233 | Label fusionné "SL long · SHORT" ambigu et surchargé | 2026-08-07-preview (1×) | (à définir) |
| V-232 | Absence du ratio R:R sur le chart | 2026-08-07-preview (1×) | (à définir) |
| V-231 | Cinq étiquettes de droite empilées sur une zone étroite, risque de collision mobile | 2026-08-07-preview (1×) | (à définir) |
| V-230 | Mention "grade C" sans légende explicative | 2026-08-07-preview (1×) | (à définir) |
| V-229 | Zone no-trade hachurée trop peu contrastée, bornes non annotées sur le chart | 2026-08-07-preview (1×) | (à définir) |
| V-228 | Empilement de labels vers 1903–1918 (SL short, IN long, spot) | 2026-08-07-preview (1×) | (à définir) |
| V-227 | Espace vertical vide excessif, bougies compressées par TP long éloigné | 2026-08-07-preview (1×) | (à définir) |
| V-226 | Étiquettes SL long et SL short empilées, quasi illisibles sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-225 | TP short même couleur/style que les SL, confusion TP/SL | 2026-08-07-preview (1×) | (à définir) |
| V-224 | Bougies tronquées au bord gauche du chart | 2026-08-07-preview (1×) | (à définir) |
| V-223 | Ligne SL short rouge se confond avec les bougies rouges qu'elle traverse | 2026-08-07-preview (1×) | (à définir) |
| V-222 | Hachures no-trade zone à faible contraste, pas d'indicateur "wait" alors que le spot est dans la zone | 2026-08-07-preview (1×) | (à définir) |
| V-221 | Absence de R:R / taille de position sur le chart | 2026-08-07-preview (1×) | (à définir) |
| V-220 | Hachures de la zone no-trade dégradent la lisibilité des bougies internes | 2026-08-07-preview (1×) | (à définir) |
| V-219 | Règle de trigger (daily close) en petit texte gris en bas de chart | 2026-08-07-preview (1×) | (à définir) |
| V-218 | Traits pointillés trop fins pour lecture mobile | 2026-08-07-preview (1×) | (à définir) |
| V-217 | Empilement serré des étiquettes autour de 1,880–1,920, risque de chevauchement en portrait | 2026-08-07-preview (1×) | (à définir) |
| V-216 | Étiquette IN long sans prix et en collision avec le tag spot 1,903.5 | 2026-08-07-preview (1×) | (à définir) |
| V-215 | Absence de R:R affiché par trade | 2026-08-07-preview (1×) | (à définir) |
| V-214 | Collision mineure TP short 62,229 avec label axe 62000 | 2026-08-07-preview (1×) | (à définir) |
| V-213 | Légende bas de chart trop longue/petite pour mobile | 2026-08-07-preview (1×) | (à définir) |
| V-212 | Statut IN (position ouverte) pas assez saillant | 2026-08-07-preview (1×) | (à définir) |
| V-211 | Notation « B 64,900 » ambiguë entre grade et Buy | 2026-08-07-preview (1×) | (à définir) |
| V-210 | Règle de déclenchement (daily close) en footer trop petit sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-209 | Hachures no-trade zone peu contrastées sur fond sombre | 2026-08-07-preview (1×) | (à définir) |
| V-208 | Trigger LONG et TP long même vert, hiérarchie trigger/TP floue | 2026-08-07-preview (1×) | (à définir) |
| V-207 | Label AVWAP chevauche le ticker de prix et les bougies à droite | 2026-08-07-preview (1×) | (à définir) |
| V-206 | SL short et TP short même style rouge pointillé, indistinguables | 2026-08-07-preview (1×) | (à définir) |
| V-205 | Absence de R:R et d'indication de direction sur les triggers | 2026-08-07-preview (1×) | (à définir) |
| V-204 | Ligne AVWAP peu contrastée, se confond avec le hachurage | 2026-08-07-preview (1×) | (à définir) |
| V-203 | Zone no-trade hachurée non étiquetée directement sur le chart | 2026-08-07-preview (1×) | (à définir) |
| V-202 | TP short en rouge pointillé identique aux SL, confusion possible entre TP et stops | 2026-08-07-preview (1×) | (à définir) |
| V-201 | "IN long" sans ancre visuelle indiquant l'entrée effective | 2026-08-07-preview (1×) | (à définir) |
| V-200 | Ligne trigger LONG 1,955 superposée à la bordure de zone, styles en collision | 2026-08-07-preview (1×) | (à définir) |
| V-199 | SL long et trigger SHORT confondus sur la même ligne 1,882.5 sans label combiné | 2026-08-07-preview (1×) | (à définir) |
| V-198 | Étiquette spot 1,903.55 placée loin de sa ligne réelle | 2026-08-07-preview (1×) | (à définir) |
| V-197 | Statut IN peu visible, noyé dans le texte du label | 2026-08-07-preview (1×) | (à définir) |
| V-196 | SL long en vert pointillé, même style que les TP | 2026-08-07-preview (1×) | (à définir) |
| V-195 | Étiquette SL short 63,700 placée sur la ligne 63,300, mauvaise association niveau/label | 2026-08-07-preview (1×) | (à définir) |
| V-194 | Ligne spot redondante avec le prix du titre | 2026-08-07-preview (1×) | (à définir) |
| V-193 | Ligne AVWAP non identifiable parmi les pointillés blancs | 2026-08-07-preview (1×) | (à définir) |
| V-192 | Styles de lignes trop similaires entre triggers/TP/SL/AVWAP | 2026-08-07-preview (1×) | (à définir) |
| V-191 | Styles de lignes pointillées quasi identiques (AVWAP, value area, spot, SL) | 2026-08-07-preview (1×) | (à définir) |
| V-190 | Étiquettes gauche (no-trade zone, spot) chevauchent les bougies | 2026-08-07-preview (1×) | (à définir) |
| V-189 | Ligne spot doublée (tirets bleus + pointillés blancs) au même niveau | 2026-08-07-preview (1×) | (à définir) |
| V-188 | Triggers LONG/SHORT superposés aux bornes orange de la no-trade zone, indistinguables | 2026-08-07-preview (1×) | (à définir) |
| V-187 | Étiquettes gauche chevauchant les bougies et footer trop petit pour mobile | 2026-08-07-preview (1×) | (à définir) |
| V-186 | Statut IN (position remplie) signalé seulement par texte, sans marqueur d'entrée | 2026-08-07-preview (1×) | (à définir) |
| V-185 | Styles TP/SL tous pointillés, couleurs proches des bougies, pas de légende | 2026-08-07-preview (1×) | (à définir) |
| V-184 | Remplissage de la zone no-trade trop faible en thème sombre mobile | 2026-08-07-preview (1×) | (à définir) |
| V-183 | Empilement d'étiquettes SL long/SL short/SHORT·B à droite près du prix | 2026-08-07-preview (1×) | (à définir) |
| V-182 | Lignes trigger LONG/SHORT superposées aux bordures de la zone no-trade, indistinguables | 2026-08-07-preview (1×) | (à définir) |
| V-181 | Ligne TP short 1 825 trop pâle par rapport à son étiquette | 2026-08-07-preview (1×) | (à définir) |
| V-180 | AVWAP et weekly value area en gris trop faible, quasi invisibles | 2026-08-07-preview (1×) | (à définir) |
| V-179 | Étiquettes réparties gauche/droite sans cohérence, lecture en zigzag | 2026-08-07-preview (1×) | (à définir) |
| V-178 | Ligne LONG confondue avec la bordure haute de la zone no-trade, prix d'entrée absent | 2026-08-07-preview (1×) | (à définir) |
| V-177 | Trigger SHORT et SL long quasi superposés à 1 882,5, ambiguïté d'exécution | 2026-08-07-preview (1×) | (à définir) |
| V-176 | Empilement dense des étiquettes gauche sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-175 | Triggers LONG/SHORT sans prix numérique affiché | 2026-08-07-preview (1×) | (à définir) |
| V-174 | Remplissages no-trade zone et value area superposés, limites ambiguës | 2026-08-07-preview (1×) | (à définir) |
| V-173 | Lignes SL en pointillés confondues avec celles de la weekly value area | 2026-08-07-preview (1×) | (à définir) |
| V-172 | Texte de pied de page trop petit pour lecture mobile | 2026-08-07-preview (1×) | (à définir) |
| V-171 | Ligne TP short 1 825 peu visible sur fond sombre | 2026-08-07-preview (1×) | (à définir) |
| V-170 | Ligne SL short 1 917,5 trop fine, style proche des lignes de zone | 2026-08-07-preview (1×) | (à définir) |
| V-169 | Trigger « LONG · C » superposé à la borne 1 955 de la no-trade zone | 2026-08-07-preview (1×) | (à définir) |
| V-168 | Badge « IN long » masque la graduation 1 900 et se confond avec la ligne spot | 2026-08-07-preview (1×) | (à définir) |
| V-167 | Étiquette fusionnée « SHORT · C · SL long » ambiguë à 1 882,5 | 2026-08-07-preview (1×) | (à définir) |
| V-166 | Absence de R/R et de mise en avant du statut IN/sens actif | 2026-08-07-preview (1×) | (à définir) |
| V-165 | Label spot à gauche, déconnecté du prix courant à droite | 2026-08-07-preview (1×) | (à définir) |
| V-164 | SL long/short en pointillés blancs identiques à la ligne spot, empilés à droite | 2026-08-07-preview (1×) | (à définir) |
| V-163 | Étiquette SHORT·B superposée au label d'axe 63300 | 2026-08-07-preview (1×) | (à définir) |
| V-162 | Étiquette LONG·B·IN chevauche les labels d'axe 64900/65000, texte barré illisible | 2026-08-07-preview (1×) | (à définir) |
| V-161 | Lignes TP trop fines pour lecture mobile | 2026-08-07-preview (1×) | (à définir) |
| V-160 | Fond de la no-trade zone trop peu contrasté | 2026-08-07-preview (1×) | (à définir) |
| V-159 | SL short pointillé gris confondable avec l'AVWAP | 2026-08-07-preview (1×) | (à définir) |
| V-158 | Empilement d'étiquettes gauche (no-trade, AVWAP, spot, value area) à faible contraste | 2026-08-07-preview (1×) | (à définir) |
| V-157 | Lignes à double rôle (trigger + zone / SL) sans distinction visuelle de style | 2026-08-07-preview (1×) | (à définir) |
| V-156 | Étiquettes SHORT/SL long et badge 1882.5 en collision, texte illisible à droite | 2026-08-07-preview (1×) | (à définir) |
| V-155 | Footnote règle de trigger trop petite sur mobile | 2026-08-07-preview (1×) | (à définir) |
| V-154 | Pas de marqueur de prix courant sur l'axe | 2026-08-07-preview (1×) | (à définir) |
| V-153 | Remplissage zone no-trade quasi invisible | 2026-08-07-preview (1×) | (à définir) |
| V-152 | Lignes pointillées (AVWAP/VA/spot/no-trade) indistinguables, étiquettes éloignées | 2026-08-07-preview (1×) | (à définir) |
| V-151 | TP short rose confondu avec les couleurs SL | 2026-08-07-preview (1×) | (à définir) |
| V-150 | Étiquettes SL/LONG à droite masquent les dernières bougies | 2026-08-07-preview (1×) | (à définir) |
| V-149 | Date du titre (Aug 6) incohérente avec les dernières bougies (Aug 7) | 2026-08-07 (1×) | (à définir) |
| V-148 | Prix spot annoncé mais sans marqueur ni ligne sur le graphique | 2026-08-07 (1×) | (à définir) |
| V-147 | Étiquettes LONG et SHORT·SL long traversées/barrées par la ligne pointillée orange | 2026-08-07 (1×) | (à définir) |
| V-146 | Absence de R:R et de résumé directionnel du plan | 2026-08-07 (1×) | (à définir) |
| V-145 | Labels de contexte empilés à gauche, déconnectés de leurs lignes | 2026-08-07 (1×) | (à définir) |
| V-144 | Styles de lignes pointillées indifférenciés (AVWAP/value area/spot/SL) | 2026-08-07 (1×) | (à définir) |
| V-143 | Badge LONG 64900 masque la graduation de l'axe des prix | 2026-08-07 (1×) | (à définir) |
| V-142 | Absence d'info R/R ou sizing par setup | 2026-08-07 (1×) | (à définir) |
| V-141 | Texte du footer trop petit pour mobile | 2026-08-07 (1×) | (à définir) |
| V-140 | Étiquettes gauche superposées aux bougies | 2026-08-07 (1×) | (à définir) |
| V-139 | Lignes pointillées traversent le texte des étiquettes LONG/SHORT | 2026-08-07 (1×) | (à définir) |
| V-138 | Étiquette combinée "SHORT · C · SL long" mélange trigger et stop opposés | 2026-08-07 (1×) | (à définir) |
| V-137 | Badge "IN long" chevauche bougies et masque ligne/étiquette spot proche de 1905 | 2026-08-07 (1×) | (à définir) |
| V-136 | Ligne et étiquette spot peu visibles et éloignées du prix | 2026-08-07 (1×) | (à définir) |
| V-135 | Statut « IN » (position remplie) peu visible dans l'étiquette occluse | 2026-08-07 (1×) | (à définir) |
| V-134 | Triggers et bornes de la zone no-trade superposés/même couleur, ambigus | 2026-08-07 (1×) | (à définir) |
| V-133 | Texte de pied de page petit pour lecture mobile | 2026-08-07 (1×) | (à définir) |
| V-132 | Étiquette SHORT · B recouvre les dernières bougies près de l'axe | 2026-08-07 (1×) | (à définir) |
| V-131 | Ligne TP long en contraste trop faible sur fond sombre | 2026-08-07 (1×) | (à définir) |
| V-130 | Lignes trigger/SL/TP en pointillés pâles peu différenciées entre elles et de la grille | 2026-08-07 (1×) | (à définir) |
| V-129 | « Weekly value area » : label sans zone graphique visible | 2026-08-07 (1×) | (à définir) |
| V-128 | AVWAP et SL short superposés, pointillés confondus | 2026-08-07 (1×) | (à définir) |
| V-127 | Trigger LONG et SL long trop proches, styles de ligne indistincts | 2026-08-07 (1×) | (à définir) |
| V-126 | TP short 63,500 hors du cadre, niveau invisible | 2026-08-07 (1×) | (à définir) |
| V-125 | Empilement LONG/spot/SL long/prix d'axe en haut à droite, illisible | 2026-08-07 (1×) | (à définir) |
| V-124 | Fond brun de la zone no-trade réduit le contraste des bougies rouges | 2026-08-07 (1×) | (à définir) |
| V-123 | Ligne spot 1 903,55 peu visible sur le chart | 2026-08-07 (1×) | (à définir) |
| V-122 | Empilement d'étiquettes à gauche (no-trade/AVWAP/spot/weekly VA), AVWAP sans valeur | 2026-08-07 (1×) | (à définir) |
| V-121 | Entrées et TP partagent la même couleur/style, distinction impossible en un coup d'œil | 2026-08-07 (1×) | (à définir) |
| V-120 | Étiquette SL short 1,917.5 en collision avec le prix d'axe 1920.0 | 2026-08-07 (1×) | (à définir) |
| V-119 | Badge SHORT chevauche étiquette SL long et prix d'axe à 1882,5, entrée/stop indiscernables | 2026-08-07 (1×) | (à définir) |
| V-118 | Absence de marqueur du prix spot sur l'axe des prix | 2026-08-07 (1×) | (à définir) |
| V-117 | Tailles de texte trop petites pour lecture mobile | 2026-08-07 (1×) | (à définir) |
| V-116 | Zone no-trade peu contrastée, bordures confondues avec le trigger LONG | 2026-08-07 (1×) | (à définir) |
| V-115 | Étiquettes gauche empilées masquant les bougies et détachées de leurs lignes | 2026-08-07 (1×) | (à définir) |
| V-114 | Styles de lignes pointillées identiques : SL/TP indistincts des niveaux contextuels | 2026-08-07 (1×) | (à définir) |
| V-113 | Collision étiquettes SL/LONG/SHORT avec les valeurs d'axe à droite | 2026-08-07 (1×) | (à définir) |
| V-112 | Absence de marqueur d'entrée sur la bougie du fill IN long | 2026-08-07 (1×) | (à définir) |
| V-111 | SL/TP/triggers tous en pointillés fins, hiérarchie visuelle faible | 2026-08-07 (1×) | (à définir) |
| V-110 | Zone no-trade au remplissage trop peu contrasté sur fond sombre | 2026-08-07 (1×) | (à définir) |
| V-109 | Lignes spot et IN long quasi superposées avec styles trop proches | 2026-08-07 (1×) | (à définir) |
| V-108 | Étiquettes de droite masquent l'échelle de prix et les dernières bougies | 2026-08-07 (1×) | (à définir) |
| V-107 | Trigger SHORT·C et SL long superposés à 1 882,5, étiquettes empilées illisibles | 2026-08-07 (1×) | (à définir) |
| V-106 | R:R et taille de position absents du chart | 2026-08-07 (1×) | (à définir) |
| V-105 | Note de bas de page trop longue et petite pour mobile | 2026-08-07 (1×) | (à définir) |
| V-104 | Zone no-trade : remplissage assombrit les bougies, label mal placé | 2026-08-07 (1×) | (à définir) |
| V-103 | Styles de lignes TP/SL/triggers trop similaires (pointillés fins) | 2026-08-07 (1×) | (à définir) |
| V-102 | SL long et SL short empilés, petits et peu contrastés | 2026-08-07 (1×) | (à définir) |
| V-101 | Labels TP long et SL long masquent les graduations 67000/64000 | 2026-08-07 (1×) | (à définir) |
| V-100 | Badges LONG/SHORT chevauchent l'axe des prix et masquent les graduations | 2026-08-07 (1×) | (à définir) |

## Deferred — plan geometry, until the round-1 verdict

Frozen by the 2026-08-05 geometry freeze: these change what a plan IS, and
a mid-round change contaminates the cohort. They are pre-registered for
round 2 in `docs/BACKLOG.md`.

| ID | Finding | Raised |
|---|---|---|
| B-03 | The 64,600 ask wall (104 BTC) + weekly LVN sit in front of the 64,900 long trigger and are never named. **6 recurrences** — the single most repeated finding in the project | 08-02→07 |
| B-07 | Event → level → action matrix instead of a passive catalyst paragraph (all three vendors' "lever no. 1") | 08-07 |
| B-13 | "Until the structure improves" carries no numeric upgrade condition | 08-06→07 |

## Fixed

| ID | Finding | Fixed | Test that keeps it fixed |
|---|---|---|---|
| B-16 | **Chiffre orphelin récurrent** : ask wall 65,500 cité, absent de la table (pattern du 63,900 d'hier) — raised 08-07, resurfaced via the VPS backup catch-up (weekly review, 08-09) | 08-09 (#209) | La cause à la source : `_walls_for_side` gardait les 4 meilleurs murs par côté alors que l'appendice n'en affiche que 3 (`renderers/audit.py`), et rien dans le gate ne vérifiait qu'un pointeur cité est bien dans une ligne rendue — le 4e mur restait citable en prose sans jamais apparaître dans la table. Confirmé en direct par le smoke du 08-09 (mur BTC réel non affiché). `test_top_three_ordering_by_btc_descending` |
| V-83 | **Les étiquettes du plan collisionnent avec le marqueur de prix natif** de la librairie (tag d'axe + ligne pointillée) : `LONG 64,900` contre le tag `64947`, `stop 1,917.5` contre le badge `1,915.5`, la pastille `IN` contre le marqueur. **5 occurrences en un round, la forme la plus répétée**, et filée à chaque round depuis le 08-05 | 08-08 (r14→r15) | SÉPARATION HORIZONTALE (arbitrage Vincent, 08-08) : une étiquette ne quitte jamais sa ligne — c'est la règle qui garde un stop au stop — donc l'axe libre est l'horizontal. Tout ce qui partage la rangée du marqueur garde une gouttière avant l'échelle. `test_no_plan_label_crowds_the_price_badge_on_its_own_row`, qui vérifie aussi que le cas se produit vraiment |
| V-87 | VAH non étiqueté alors que le standard brief est POC+VAH+VAL — trois rounds, deux voix indépendantes au dernier | 08-08 (r13→r15) | La cause était une règle écrite quand les étiquettes étaient alignées à DROITE, contre l'échelle où le badge de la librairie se trouve : une étiquette de contexte partageant sa rangée cédait et emportait sa ligne. Elles vivent à left:6 depuis le 08-07 — la collision n'existe plus, mais la règle continuait d'effacer le bord de la value area au seul moment où il décide quelque chose. `test_the_value_area_edge_is_named_when_price_sits_on_it` |
| V-90 | Remplissage des boîtes quasi invisible en thème sombre mobile, seules les bordures portent la distinction vert/rouge — 3 voix, les deux produits, en un round | 08-08 (r14→r15) | L'AIRE est la sémantique de ce standard : un fill que personne ne voit, c'est l'objet entier qui échoue. Les boîtes WAITING prennent la hausse (+50%), les ouvertes +15%, et le rouge plein s'arrête juste sous 0.195 — le plafond que V-31 a établi. `test_a_box_fill_carries_its_colour_and_not_only_its_border` borne les deux côtés **Relevé au round 19** : 0,26 sur le rouge plein, au-dessus de l'ancien plafond, avec la mesure en pixels qui remplace la constante. |
| V-92 | « Tiret gris orphelin après chaque pastille » / « points parasites « . » isolés après les deux pastilles WAITING » — deux voix, un round, les deux charts | 08-08 (r15) | La ligne pointillée d'un ordre en attente partait du même x que sa pastille, opaque et ~100px de large : ce qui survivait à droite était un ou deux tirets d'un motif de 9px. UN ORDRE EN ATTENTE N'A PLUS DE LIGNE — son entrée est l'arête que ses deux boîtes partagent, tracée sur toute la cellule et nommée par la pastille posée dessus. La ligne était un troisième dessin du même niveau et coûtait un finding à chaque round (V-58, V-75, et celui-ci). `test_a_waiting_order_draws_a_line_or_draws_nothing` |
| D-08 | Conflit LONG ouvert vs SHORT en attente non signalé dans EXPOSURE, et total agrégé (+20,5R) masquant qu'une seule carte en pèse 15,8 | 08-08 (r15) | Le marqueur `⚠ vs LONG` est sur la RANGÉE ; le bloc qui répond « qu'est-ce que je porte » ne disait rien, et un reviewer a compté des paris indépendants qui ne le sont pas. Deux lignes, uniquement quand elles sont vraies, avec leurs nombres. `test_exposure_says_what_the_aggregate_hides` |
| V-93 | **La couche de dessin réinventait la roue** (Vincent, 08-08 : *« pourquoi tu n'utilises pas les éléments natifs de TradingView ? on perd du temps à réinventer la roue »*). 227 lignes de `<div>` positionnés sur le canvas, avec leur propre arithmétique de coordonnées et leur propre clipping | 08-08 | Le plan est une **primitive de série** (`attachPrimitive`, l'API que la librairie expose depuis la v4 et qu'on utilisait zéro fois). Le LAYOUT reste à nous — chaque règle de placement est un finding fermé — le PEINTURE est le canvas de la librairie, qui clippe nativement. La librairie ne fournit ni indicateur ni outil de dessin (ils vivent dans la Charting Library sous licence, qui recalculerait ses propres nombres depuis un datafeed : l'image doit montrer ceux que le brief énonce et que les cards hachent). Le layout est publié sur `window.__plan`, donc les tests de rendu mesurent l'objet dont le renderer peint — `test_no_plan_label_is_printed_away_from_the_price_it_names` |
| D-08 | **Conflit LONG ouvert vs SHORT en attente non signalé** — filé en régression au round 16, quatrième round pour cette famille | 08-08 (r15→r16) | Le code marchait, la DÉFINITION était trop étroite — et les reviewers ont raison que le livre ne disait rien, tort que c'est un conflit : un SHORT sous le stop du LONG ne se remplit qu'APRÈS ce stop, les deux ne sont jamais portés ensemble. Trois relations maintenant : `⚠ vs LONG` (l'ordre se remplit pendant que la position vit — n'importe où dans son intervalle stop→cible), `↷ after SL` (succession), `↳ add-on`. La plus forte gagne, sur TOUTES les cartes ouvertes. `test_an_order_beyond_an_open_stop_says_it_comes_after` |
| V-95 | **Un chart par trade** (Vincent, 08-08 : *« si trop compliqué d'avoir plusieurs trades sur un seul, alors peut-être envisager 1 chart par trade ? »*) | 08-08 | L'empilement était la source : les cellules, la pastille qui rétrécit, l'écrêtage à trois, la troncature, V-89, et la moitié de V-85 — deux cartes ne peuvent imprimer le même prix deux fois que si elles partagent un cadre. Rien n'est perdu : la vue PORTEFEUILLE n'a jamais été dans l'image (EXPOSURE, les conflits, les totaux en R sont dans le texte). Une file, à travers les actifs, exactement comme le livre écrit. `test_the_book_and_its_chart_ride_the_weekly_dashboard`, `test_the_page_draws_its_own_chart` |
| V-99 | **Un round pouvait juger une version déjà remplacée** — Vincent, 08-08 : *« pourquoi les rounds démarrent avant les dernières versions shippées ? Ce n'est pas normal »* | 08-08 (r18) | Deux causes. La règle : la preview se remet sur origin/main quand elle DÉMARRE, donc tout ce qui est mergé pendant ses onze minutes est absent des artefacts jugés — et j'ai mergé V-85 pendant le round 18. La boucle est ship → preview → **attendre** → lire → itérer, et c'est moi qui l'ai cassée. L'instrument : rien n'enregistrait QUELLE version un round avait jugée, donc personne ne pouvait le voir. Le sha est dans l'identifiant de round (`{date}-preview-{HHMM}-{sha}`), donc chaque finding journalisé est ancré à une version. `test_a_round_says_which_commit_it_judged` |
| C-14 | Boîte collée à l'échelle de prix, marge droite nulle sous le badge natif | 08-08 (r21) | La marge est prise sur la DERNIÈRE cellule seulement — la retirer de l'espace du plan rétrécirait chaque cellule, et la pastille à six chiffres n'a plus rien à céder (mesuré : elle tombe à la taille minimum de police et se fait tronquer). `test_an_entry_pill_fits_its_cell_at_six_figures` |
| K-24 | Datation de la clôture : « tonight's 00:00 UTC close » filé comme ambigu au round 21 (00:00 UTC tombe le lendemain) | 08-08 (r12→r21) | **REFUSÉ, et le refus est dans le brief.** C'est ainsi qu'un trader nomme la clôture quotidienne, et y ajouter la date est exactement la double datation retirée au round 12. Même traitement pour « Watch », filé comme consigne d'exécution : c'est une posture, et le lecteur n'exécute pas pendant la calibration. `judgement` — un refus de forme revient tant qu'une voix le repose, et c'est de l'information : le brief le dit maintenant, donc une récurrence signifie que la clause ne porte pas |
| A-03 | Live price and unrealised R missing on open positions | #126 | `test_agent_book_shows_live_price_and_unrealised_r` |
| A-04 | Waiting queue sorted per asset, hiding the nearest trigger | #126 | `test_agent_book_queues_by_proximity_across_assets` |
| A-05 | No "what changed today" — the reader had to diff two messages | #126 | `test_agent_book_leads_with_exposure_then_a_titled_today_block` |
| A-06 | Cumulative record illegible in the body | #126 | `test_no_legend_because_the_marker_says_what_it_means` |
| A-07 | Absurd ratios unflagged (0.1 and 15.8) | #126, #130 | `test_no_legend_because_the_marker_says_what_it_means` |
| A-08 | The ⚠ threshold was never stated, so it read as inconsistent | #130 | same test asserts the footer names it — **SUPERSEDED by A-21**: the out-of-band ratio flag left the book entirely. `test_no_legend_because_the_marker_says_what_it_means` |
| A-09 | Chart caption "Open cards on the plan of record" means nothing | #129 | `test_chart_wiring_sends_photo_with_caption` |
| C-01 | The check-in's action was the last line | #128 | `test_the_checkin_is_an_alert_not_a_small_brief` — the action is now the only sentence in the body |
| C-03 | Weekend note two lines of noise | #128 | `test_friday_expiry_checkin_flow_delta_weekend_and_cards` |
| V-01 | Labels collide: three placement systems, each blind to the others | #129 | `test_no_two_chart_labels_overlap` (headless Chromium, pixel boxes) |
| B-01 | Front IV cited to price an event that lands AFTER that expiry ("IV 23.3% → payrolls not priced", expiry 28h earlier). **4 recurrences.** | #132 | `test_iv_claim_about_an_event_after_the_front_expiry_is_blocked` + the two negative cases |
| B-02 | The nearest catalyst is not the one named: header says tomorrow's NFP while Claims land in 9h. **3 recurrences.** | #132 | `test_the_decision_box_names_the_nearest_catalyst_from_state` |
| B-05 | Whale liquidation zones at −70% / +427% of spot rendered as if they mattered | #132 | `test_zones_far_from_spot_are_dropped` |
| B-08 | ETH order book: bid wall and ask wall both at 1,900, the bid flagged `crossed` and never purged | #132 | `test_a_price_that_appears_on_both_sides_keeps_only_the_heavier_wall` + `test_a_moving_book_never_loses_a_real_wall` |
| B-09 | Session value area presented while immature (VAL = POC = VAH, 3h of session) | #132 | `test_a_young_session_serves_no_value_area` + `test_a_session_collapsed_onto_one_bucket_is_suppressed` |
| B-12 | Triple confluence at 1,882.5 (VAH + LVN + AVWAP swing high) never named | #132 | `test_confluence_is_named_on_the_ladder_row` |
| A-01 | Conflicting orders unflagged: a waiting SHORT at 63,300 fills near the open LONG's stop at 64,000 | #133 | `test_a_waiting_order_that_conflicts_with_an_open_one_is_flagged` |
| A-02 | Relations between orders unnamed: waiting ETH LONG 1,955 IS the open LONG's target | #133 | `test_a_waiting_order_at_an_open_target_reads_as_an_add_on` + `test_an_unrelated_order_carries_no_relation_marker` |
| V-02 | No current-price marker on the axis — spot is only in the title | #134 | `test_html_carries_the_full_plan_geometry` |
| V-03 | Colour hierarchy ambiguous: structure lines read like plan lines; four red lines at once | #134 | `test_the_brief_chart_carries_market_structure_and_the_plan` |
| V-04 | The no-trade band is too low-contrast against the dark theme | #134 | `test_no_two_chart_labels_overlap` guards the layout; contrast raised to a band the eye reads (alpha 0.14→0.20, 2px dashed border) — measured by the vision review, not by a unit test |
| V-06 | Footer text too small on a phone while it carries the candle rule | #134 | `test_the_footer_is_not_the_smallest_text_on_the_chart` |
| V-07 | **The chart carries up to ten lines.** Every collision fix so far has been engineering around an overloaded picture. Vincent's ruling 2026-08-07: *"le nb de ligne importe peu, ce qui compte c'est l'UX lecteur et répondre à l'objectif"* — so the test is not a cap, it is subordination: the plan must be visually dominant and the structure must read as context | #134 | `test_the_brief_chart_carries_market_structure_and_the_plan` — Vincent's ruling: not a cap, subordination |
| B-04 | Three `-1.00R` in a row shown with no sentence of context — the number lands as a wound, not as evidence | #135 | prompt rule (LOSSES ARE EVIDENCE) + `test_the_prose_rules_the_panel_keeps_raising_are_in_the_instructions`; the panel scores whether it landed |
| B-06 | Copywriting: "Position-weighted longs 1.5 against 1.21 by account" needs two readings | #135 | judge bar (ONE-READING TEST) + the same pin test — `judgement` — copywriting; the judge scores it and it will come back |
| B-10 | "Structure breakdown" reading describes the present state instead of the break it names | #135 | prompt rule (READING A LEVEL YOU NAME AS BROKEN) + the same pin test — `test_the_prose_rules_the_panel_keeps_raising_are_in_the_instructions` |
| B-11 | "Spot buying carries the tape" while 4h CVD is in distribution and taker is 0.85 sell | #135 | prompt rule (a flow claim NAMES its metric and window) + the same pin test — the lint form fired on correct prose and was deleted — `test_the_prose_rules_the_panel_keeps_raising_are_in_the_instructions` |
| V-08 | Right-hand labels run over the price scale, masking the graduations | 08-07 | `test_no_label_runs_over_the_price_scale` — a regression I introduced the same day the placement was rewritten (`right:6px` positions against the WIDGET, which includes the scale) |
| V-09 | Two plan levels at one price print twice: an axis chip and an in-chart label, stacked and unreadable (the long's stop IS the short's trigger) | 08-05→07 | `test_no_two_chart_labels_overlap` — the chip absorbs the other title; the de-collision pass cannot separate them, one is drawn by the library. Plan-side twin: `test_every_box_names_its_own_risk_edge` — where a stop IS another position's ENTRY, that position's pill already names it on the same row, so the second copy goes. Two positions sharing a STOP keep both labels: each box has its own risk edge, in its own cell, which is how the standard draws it **SUPERSEDED by V-65 on the plan side**: the plan-side twin (dropping a stop label that is another position's entry) was REVERTED — the two live in different cells, so the second copy was not a duplicate, it was the only number on that box's risk edge. This row now covers the axis-chip case ONLY. |
| V-10 | The no-trade band darkens the red candles inside it — the V-04 fix over-corrected | 08-07 | the borders carry the band now (fill 0.20 → 0.09); measured by the vision review — **SUPERSEDED**: the band is not drawn at all (V-55). `test_the_no_trade_zone_lives_in_the_header_only` |
| B-15 | A real order-book wall reads as an invented number: only the LARGEST wall per side rendered in the table, while the prose may cite any wall in the book ("ask wall 65,500 absent from the table", twice in two days) | 08-06→07 | `test_every_order_book_wall_is_verifiable_not_only_the_largest` |
| K-01 | The trigger levels are printed three times: the action line, the bias clause, the Triggers block | 08-07 | closed by SUBTRACTION (K-11): neither the bias clause nor the Triggers block exists any more, and `test_the_checkin_is_an_alert_not_a_small_brief` pins the whole message. Its original tests went with the code they tested |
| K-02 | The NEAREST trigger is listed second (−1.1% under +2.7%) | 08-07 | closed by K-11: the alert names the nearest trigger and only that one — `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` |
| K-03 | Two meta lines in the tail (weekend + next brief) | 08-07 | `test_friday_expiry_checkin_flow_delta_weekend_and_cards` asserts the single condensed line |
| K-04 | The check-in was scored down three times for a 12:29 send — my $0 re-runs restamped the reviewed artefact | 08-07 | `test_a_resend_never_overwrites_the_days_reviewed_artefact` (#136) |
| K-05 | "Nothing to do today" is too categorical when a trigger sits 1.1% away — the decision is the same, the posture is not | 08-07 (preview r2) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` — the yardstick is the typical daily range, not a fixed percentage; the twin case (out of reach ⇒ categorical) is asserted in `test_checkin_day_...` **SUPERSEDED**: the categorical quiet branch it describes no longer exists — no branch says the day is empty (K-19, round 13). |
| K-06 | The check-in speaks for a standing plan it never identifies — the reader has to remember which brief is live | 08-07 (preview r2) | `test_the_checkin_is_an_alert_not_a_small_brief` asserts the tail "Plan from the Jul 20 brief · Next full brief: Thursday." — the one piece of furniture the arbitration KEPT |
| K-07 | 14:26 UTC stamped on a 06:30 product, two rounds running | 08-07 (preview r1→r2) | an artefact of the REVIEW, not of the product: `deploy/preview.py` stamps the scheduled hour — `test_preview_stamps_the_scheduled_hour_not_the_run_hour` |
| V-11 | Prices absent from the trigger labels (LONG·C / SHORT·C) — a regression from removing the axis chips, which carried the number | 08-07 (preview r2) | `test_html_carries_the_full_plan_geometry` asserts the price rides the title; the line is solid width-3 so a trigger never reads as the band's dotted border |
| V-12 | Labels split left/right with no visible rule — the eye reads in zigzag | 08-07 (preview r2) | `test_context_reads_down_one_column_on_the_left` (headless Chromium, measured x) — colour already carries the structure/plan taxonomy, position carries the reading column |
| V-13 | The spot line doubles a line already at that price (blue dashes + white dots on one pixel row) | 08-07 (preview r2) | closed by V-15: there is no hand-drawn spot line any more — **SUPERSEDED**: no hand-drawn spot line exists. `test_the_risk_box_reads_without_swallowing_the_live_price` |
| V-14 | **A label printed against the wrong line** — "SL short 63,700" against the 63,300 line, "spot 1,903.55" against 1,882.5. Not cosmetic: a reader who trusts the picture puts the stop at the wrong price. Cause: collisions were resolved by pushing a label down 22px at a time | 08-07 (preview r3) | `test_no_context_label_is_printed_away_from_its_own_line` — collisions MERGE now ("SHORT 1,882.5 · SL long"), nothing moves |
| V-15 | The current price: asked for on the axis on one chart, called redundant with the header on another | 08-07 (preview r3) | `test_html_carries_the_full_plan_geometry` — the library's own last-value line + scale tag, the TradingView standard; it was off only because its chip collided with trigger chips, and there are none left |
| V-16 | Trigger confused with the no-trade band's orange border — **on all four charts**. The band's edges ARE the triggers, so each border painted a second line on top of one | 08-07 (preview r3) | `test_the_no_trade_zone_lives_in_the_header_only` — the coloured trigger lines are the edges; the fill is hatched, which also answers the "trop pâle" finding without the flat tint that darkened the candles |
| V-17 | Six to seven labels stacked at the left edge, over the candles — my own single-column fix, applied to the wrong edge | 08-07 (preview r2→r3) | `test_context_reads_down_one_column_on_the_left` now asserts the RIGHT edge: where the scale is, where the last candle is, where TradingView puts its own labels |
| V-18 | "SL long en vert pointillé, même style que TP long"; AVWAP, value area, spot and SL all thin dotted and indistinguishable | 08-07 (preview r3) | `test_the_brief_chart_carries_market_structure_and_the_plan` + `STOP_COLOR` — three roles, three styles: trigger solid thick, target thin dashed, stop dotted in one danger red |
| K-08 | "a trigger is 1.1% away" without its direction — a bias flip is not a continuation, and the reader had to scroll to find out which | 08-07 (preview r3) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts "the bearish trigger 63,700" — direction AND level, since the alert no longer carries a Triggers block to scroll to |
| K-09 | "Bias intact" certifies the plan without saying what holds | 08-07 (preview r3) | closed by SUBTRACTION (K-11): there is no Status line left to certify anything — **SUPERSEDED**: there is no Status line. `test_the_checkin_is_an_alert_not_a_small_brief` |
| V-19 | A short's target and a short's stop are both thin, broken and red — "TP short 62,229 peut se lire comme un stop", on two charts | 08-07 (preview r4) | `test_html_carries_the_full_plan_geometry` asserts the ROLE GLYPH (`◎ TP` / `✕ SL`): three roles, two sides and two hues cannot be separated by line style alone, so the label carries it — what the reviewers proposed themselves, twice |
| V-20 | "LONG · B 64,900" reads as "Buy 64,900" | 08-07 (preview r4) | same test — the grade is spelled `grade B` — `judgement` — the grade's spelling is prose on a picture and no assertion covers it |
| V-21 | My own merge, over-applied: "SL long 1,882.5 · SHORT · weekly value area" put three registers on one line and made the SHORT trigger ambiguous | 08-07 (preview r4) | `test_structure_appears_named_or_not_at_all` — two roles is a merge, three is a sentence; context yields to the plan and never merges into it |
| V-22 | A context label glued to the library's price tag ("AVWAP collé au ticker") | 08-07 (preview r4) | same test parks the AVWAP on the last close and asserts the label yields **and its line goes with it** — an unnamed dotted line is not context, it is clutter — `test_no_context_label_is_printed_away_from_its_own_line` |
| V-23 | No-trade hatch too faint on a dark phone — 4 voices over 2 rounds, after "trop pâle" 3 times before | 08-07 (preview r4) | a tint the eye reads as a surface PLUS the hatch, both keyed to the header's orange; measured by the vision review — **SUPERSEDED** by the same removal. `test_the_no_trade_zone_lives_in_the_header_only` |
| V-24 | Dotted lines 1px, too thin for Telegram on mobile; footer too long and small while it carries the trigger rule | 08-07 (preview r4) | widths to 2; the footer leads with the rule ("Trigger = daily candle close, a wick doesn't count") and the glyph legend is gone — the labels explain themselves — `test_the_footer_is_not_the_smallest_text_on_the_chart` + `test_the_footer_stays_one_line` |
| V-25 | "IN long" without its entry price | 08-07 (preview r4) | the title carries `IN long 1,955` — `test_the_agent_chart_carries_the_book_and_no_market_structure` asserts the entry price rides the state pill |
| K-11 | THE FORK, four rounds running: one reviewer scored the full check-in 4,5/5 ("rien de superflu") and asked for MORE, the other 2/5 and asked for a single sentence | 08-07 (r1→r4) | **Vincent arbitrated 2026-08-07: alert, not a small brief.** `test_the_checkin_is_an_alert_not_a_small_brief` pins the whole message — posture, distance to the nearest trigger, next brief — and names everything the ruling removed (Status, Spot, Triggers block, event risk, bias) so a regression is loud |
| A-10 | Position size and total risk absent — three findings, two reviewers, two rounds | 08-07 (r3→r4) | **Vincent arbitrated: exposure in R.** There is no capital during calibration, so euros would be a fiction, but a card IS one unit of risk — it is defined by its stop and every outcome is journalled in R. `test_agent_book_leads_with_exposure_then_a_titled_today_block` |
| A-11 | The day's resolutions float above the positions with no title | 08-07 (r3→r4) | same test — a named `TODAY` block — `test_agent_book_leads_with_exposure_then_a_titled_today_block` |
| V-27 | **The standards decision.** Vincent 2026-08-07: *"je veux que tu utilises les standards d'affichage des traders. Ex: un trade est affiché avec l'outil long ou short de TradingView. Le volume profile affiche le POC et VAH et VAL."* Five rounds of reviewers could not tell a short's target from a short's stop, and I kept answering with colours, dash patterns and glyphs — because I was asking line styling to carry a distinction the STANDARD carries with an area | 08-05→07 | `test_the_plan_is_drawn_as_tradingview_positions` + `test_every_position_shows_profit_above_and_risk_below_its_entry` (headless Chromium: a long's green box is above its entry, a short's below) + `test_the_volume_profile_is_rendered_the_standard_way` |
| V-28 | The charts were one template for four products | 08-07 | `test_the_brief_chart_carries_market_structure_and_the_plan` + `test_the_agent_chart_carries_the_book_and_no_market_structure` |
| V-26 | R:R absent from the chart (refused once on the two-layers rule) | 08-07 (r4) | **Reversed:** the ratio is part of the position tool, and the brief already prints it net in the Decision Box and the caption. `test_the_chart_ratio_is_net_and_agrees_with_the_caption` keeps the three surfaces on ONE number |
| V-29 | A short's ENTRY line drawn in red — the same code as "stop"; in two seconds 63,700 read as a stop | 08-07 (r5) | `test_an_entry_line_never_wears_the_stop_colour` — green and red belong to the BOXES, the entry is the reference they are measured from, and the pill names the side. The tool's own convention |
| V-30 | The entry label centred in the box read as a box EDGE ("entrée ? cible ?") | 08-07 (r5) | it straddles its line on a pill now — a pill says "this names the line" — **SUPERSEDED** by the pill rewrite. `test_a_positions_own_labels_never_crowd_its_entry` |
| V-31 | The long's risk box swallowed the live-price marker | 08-07 (r5) | fill 0.20 → 0.13, so the library's dashed price line reads through it — `test_the_risk_box_reads_without_swallowing_the_live_price` **SUPERSEDED au round 19** : le plafond de 0,195 a sauté délibérément. Il tenait sur un finding filé UNE fois ; contre lui, « le remplissage est quasi invisible, seule la bordure porte l'aire » a été filé aux rounds 15, 16, 18 et 19 par toutes les voix, sur les deux produits. L'arbitrage est MESURÉ maintenant, pas affirmé : `test_the_risk_box_reads_without_swallowing_the_live_price` aplatit les calques comme le fait la capture et vérifie que la ligne de prix reste distinguable à travers le fill — vérifié qu'il ÉCHOUE à fill opaque. |
| V-32 | **The agent chart's footer said "Trigger = daily candle close"** while the position is already open — a conditional-entry rule contradicting the picture, on both agent charts | 08-07 (r5) | `test_the_footer_describes_the_product_it_sits_on` |
| V-33 | The no-trade zone named in the header but not materialised on the chart — asked for across five rounds | 08-02→08-07 | the WORDS, where the zone is. Every previous answer painted a surface, which then fought the volume profile for the one channel a shaded region has — **SUPERSEDED** by the same removal. `test_the_no_trade_zone_lives_in_the_header_only` |
| A-12 | The book chart shows what is held but not how it is going | 08-07 (r5) | `test_a_filled_position_shows_what_it_is_doing` — no size exists during calibration, but a filled card's unrealised R is exact and is the book's own unit |
| A-14 | `⚠ conflict` with no counterparty and no consequence — **3 rounds** | 08-06→07 | `test_a_waiting_order_that_conflicts_with_an_open_one_is_flagged` asserts `⚠ vs LONG 64,900`; the footer states the consequence once, and it is the honest one — a card is a falsifiability instrument, not a position, so both resolve independently and nothing is netted |
| A-15 | Out-of-band ratios armed with no status ("rejeter ou isoler") — 2 rounds | 08-07 (r4→r5) | the footer says WHY they stay: emission is a pre-registered comparison arm, frozen until the round-1 verdict. `test_no_legend_because_the_marker_says_what_it_means` |
| A-16 | The live price absent — every distance in the book is measured against it | 08-07 (r5) | `test_agent_book_leads_with_exposure_then_a_titled_today_block` asserts the spot row |
| A-17 | The countdown on some rows only, read as an inconsistency | 08-07 (r5) | `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` — on every row or none, compact (`5d` / `18h`), and the same test measures the worst-case row against the phone column |
| A-18 | `-0.0R` and the nearest waiting order unmarked | 08-07 (r4→r5) | `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` (the marker) + `test_a_flat_position_shows_zero_without_a_sign` (the artefact — and its over-correction, `+0.0R` on a position that is down) |
| K-12 | "Nothing to do yet … tonight's close decides" — a reader in a hurry files it under "nothing to do" and misses the day's one appointment | 08-07 (r5) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` — the evening leads: "Nothing before tonight's close — a close under 63,700 (0.7% away) turns the plan bearish" **SUPERSEDED** by the same change: the wording it settled is gone. |
| K-13 | Direction implicit ("1.1% away", above or below?) and "Monday" with no date | 08-07 (r5) | same test + `Next full brief: Thursday Jul 23` — `test_every_checkin_branch_names_the_close_and_the_distance` asserts the direction word on every branch |
| V-35 | A position's stop label landing on its own entry pill when the risk is tight | 08-07 (r5, ETH) | `test_a_positions_own_labels_never_crowd_its_entry` — pushed just clear, never past the 22px the anchor test allows |
| V-36 | Header "Aug 6" against candles running to the 7th | 08-07 (r5, both agent charts) | `test_the_header_says_what_its_timestamp_is_the_time_of` — it is the PLAN's stamp, and unlabelled it read as a contradiction |
| V-37 | The trigger rule too small in the footer, twice | 08-06→07 | footer 17px → 19px, above the axis size; `test_the_footer_is_not_the_smallest_text_on_the_chart` |
| V-38 | "plan of Aug 6" over a chart showing IN LONG — the contradiction I replaced the last one with | 08-07 (r6) | `test_the_header_says_what_its_timestamp_is_the_time_of` — a book is "as of" a moment, a plan is "of" a date |
| V-39 | The entry pill glued to the price scale on both agent charts | 08-07 (r6) | left of its own cell, not centred: with one position the cell IS the plan space — **SUPERSEDED** by the pill rewrite (it lives inside the plan space now). `test_a_waiting_order_alone_in_the_book_sits_on_its_own_level` |
| V-40 | `-0.6R` printed inside a GREEN label — a contradiction the eye resolves the wrong way | 08-07 (r6) | the P&L is coloured by SIGN, the label by side — `test_a_losing_position_is_not_coloured_like_a_winning_one` (the computed colour, not a measurement I did by hand) |
| V-41 | The red box nearly invisible on a dark phone while the green reads fine | 08-07 (r6) | per-hue alpha: red is a darker hue and needs 1.5× the green's — `test_the_risk_box_reads_without_swallowing_the_live_price` pins both bounds |
| V-42 | The two risk boxes almost flush, read as ONE block — two opposite trades looked like one | 08-07 (r6) | a 20px gutter between cells — `test_no_two_chart_labels_overlap` drives the agent variant with two entries five dollars apart |
| V-43 | The value area composited under the plan boxes and dulled the target | 08-07 (r6) | market structure is clipped to the CANDLE area: it describes the past, the plan space is the future — `test_the_brief_chart_carries_market_structure_and_the_plan` |
| V-44 | The entry line at full strength across the whole frame — "bruit visuel", both charts | 08-07 (r6) | it fades into the history (gradient to 55%) instead of slicing through it; the level still reads against the price action that produced it — `test_an_entry_line_never_wears_the_stop_colour` |
| V-45 | `1,903.55` in the header against `1903.5` on the axis — one price, two roundings | 08-07 (r6) | the header formats at the AXIS precision — `test_the_header_carries_the_timeframe_and_the_axis_precision` |
| V-46 | "observation" unexplained; the NO TRADE watermark too pale | 08-07 (r6) | the footer names the threshold when a branch is under it; the watermark reads — **SUPERSEDED** in part (the watermark is gone with the band); the threshold clause is asserted by `test_a_branch_under_the_minimum_is_flagged_on_the_picture_too` |
| K-14 | "tonight's close" — the daily one or a 4h candle? For a level 1% away the hour changes everything | 08-07 (r6) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts "tonight's 00:00 UTC close" |
| A-19 | TODAY before IN POSITION: what closed is history, what is carried decides | 08-07 (r6) | `test_agent_book_leads_with_exposure_then_a_titled_today_block` — the first reviewer allowed either placement, the second asked for this one |
| V-47 | **GRAVE — the ratio text truncated** ("0.3R · under the 2…") on both boxes: my own wording from an hour earlier, clipped by its own cell | 08-07 (r7) | `test_no_label_is_truncated_by_its_own_box` — `overflow:hidden` keeps a label inside its box and hides the fact that it no longer says anything. A label that does not fit is a label that lies |
| V-48 | The ratio missing from a branch whose profit box is too short — the branch whose ratio matters most | 08-07 (r7→r9) | `test_every_ratio_is_printed_once_and_on_its_target` — the first fix MOVED it (in the box when tall, on the entry pill when not), so one product printed it in two places; it now rides the TARGET, on its own row, always |
| V-49 | The entry line crossing the whole history — **3 rounds, every chart** | 08-06→07 | it fades IN over the recent candles (0 → 62%); `test_an_entry_line_never_wears_the_stop_colour` measures it |
| V-50 | The red fill still invisible after the border fix — 2 voices, 2 rounds | 08-07 (r7) | 1.25× the green's alpha: above the 0.13 called invisible, below the 0.195 that swallowed the price line. `test_the_risk_box_reads_without_swallowing_the_live_price` pins both bounds |
| V-51 | The entry pill on the box border and against the price scale | 08-07 (r6→r7) | outside the box when the book holds ONE trade (the cell is the whole plan space there); inside only when a neighbour could be hit — **SUPERSEDED** by the same rewrite. `test_no_label_runs_over_the_price_scale` drives both variants |
| V-52 | The no-trade zone materialised only as floating text | 08-02→08-07 | shaded again — in the PLAN SPACE only. It was dropped because a full-width band fought the value area for the one channel a shaded region has, and the value area is clipped to the candles now — **SUPERSEDED** by the same removal. `test_the_no_trade_zone_lives_in_the_header_only` |
| V-53 | The timeframe only in the footer legend | 08-07 (r7) | `BTC · 4h · Swing plan · spot 64,500` — `test_the_header_carries_the_timeframe_and_the_axis_precision` |
| K-15 | "tonight's 00:00 UTC close" is in fact TOMORROW's date — a tired reader can be a day out | 08-07 (r7) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts "the Jul 23 00:00 UTC close" **REVERSED by K-24**: the date this added was filed four times in one round as the ambiguity itself. `tonight's 00:00 UTC close` carries no date at all. |
| K-16 | No pointer to what happens if it triggers — 3 rounds | 08-07 (r5→r7) | "If it triggers, the plan is in the Jul 20 brief" — a REFERENCE, not an execution instruction, which matters because the reader does not execute during calibration — `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` |
| K-17 | "Nothing before the Aug 08 00:00 UTC close" hides that Aug 08 00:00 **is tonight** — dating it made it read as a future day | 08-07 (r8) | today first, the appointment second: "Nothing today — tonight's close (Aug 08, 00:00 UTC) decides: below 1,882.5 (1.1% below) the plan turns bearish". The distance carries its direction too **SUPERSEDED by K-24**: the dated form is gone. `test_every_checkin_branch_names_the_close_and_the_distance` |
| V-54 | The P&L printed "in green" on a losing position — filed twice | 08-07 (r7→r8) | measured pink already (`rgb(240,163,160)`); at 13–16px beside a green label it did not READ as a loss. Brighter red and a separator — `test_a_losing_position_is_not_coloured_like_a_winning_one` |
| A-21 | **The legend itself.** Vincent, 2026-08-07: *"a-t-on vraiment besoin de cette légende à chaque fois ?"* — and Grok had asked for it gone three rounds running | 08-05→07 | `test_no_legend_because_the_marker_says_what_it_means`. A legend is the symptom of a symbol that does not say what it means: `⚠` carried TWO meanings, which is why the two legends once defined it two different ways in one line. One is actionable and now spells itself (`⚠ vs LONG`, with the open card listed right above); the other — an out-of-band ratio — is not, since nothing is filtered, and it left the daily book. Judging emission quality is a weekly-dashboard question |
| V-58 | A waiting order alone in the book had a label and no line: the pending line starts at the plan space, but with one card the pill sits to the LEFT of it, so the label floated over the candles naming nothing (found by `/code-review` on the round-9 diff, before it shipped) | 08-07 (r9) | `test_a_waiting_order_alone_in_the_book_sits_on_its_own_level` — **SUPERSEDED 2026-08-08**: a waiting order has no line at all now, so the pill is measured against the level itself (the edge the two boxes share). The defect this row describes — a label floating away from what it names — is what the test still asserts |
| D-01 | **The dashboard's arithmetic did not close**, filed by all three voices in its first round: "18 fills ≠ 5W+12L", "record 6W/16L ≠ somme des produits", "«5 live» ≠ «1 open + 4 waiting»", and "11 failed runs côté PRODUITS vs 0 failure côté OPS" | 08-08 (r13) | Every count was correct and the LINE invited the reader to add them. `test_the_agent_arithmetic_closes` pins `filled = resolved + still open`; `open` no longer names two different things (`carried` / `waiting`), and a run that published nothing is no longer called a "failure" beside a health-check that counts assertions |
| D-02 | Swing cohort shows a bare fill count while Day Trade shows `2/40` — the reader cannot see how far the verdict is (claude + gemini, round 14) | 08-08 (r14) | The absence was correct — swing's VALIDATION is deferred until the end of calibration, so no N is registered — but an absence that does not explain itself reads as a missing number. `· no verdict N yet (swing protocol deferred)`, asserted by `test_dashboard_agent_section_swing_and_shadow` |
| D-03 | Shadow control shows a card count and no W/L, no average R (claude + gemini, round 14) | 08-08 (r14) | **REFUSED as a number, FIXED as a silence that speaks.** The shadow rules are pre-registered (`docs/SHADOW-CARDS.md`): the control cohort is read at ROUND BOUNDARIES, beside the product cohort's verdict — it is the comparison arm of H-C, and a running score watched weekly is a score you start steering toward. The line now says `score sealed until the round verdict (pre-registered)` instead of leaving a gap. `test_dashboard_agent_section_swing_and_shadow` also asserts no W/L and no R appear on it |
| D-04 | OPS says "1 warning(s)" and never which — a warning nobody can act on (round 14) | 08-08 (r14) | `health_check.summary()` names them: `— WARN: <label>; <label>`, one line, because the runner takes the LAST line as the OPS line. `test_the_ops_line_names_what_is_wrong` + `test_a_green_run_stays_one_short_line` |
| D-06 | Judge scores printed as `4.2/3.4/3.6` with no axis names — three numbers in a row and nothing saying which is which, when the weakest of the three is what the next fix should aim at (round 14) | 08-08 (r14) | `judge acc/recipe/voice 4.2/3.4/3.6` — `test_dashboard_products_costs_and_calls` |
| D-05 | COÛTS excluded the panels ("non instrumentés") — the unmeasured half of a 50$/month cap, filed every round | 08-08 (r14) | Metered: every vendor call (text and vision) appends to `panel.USAGE`, the round writes one `product: "panel"` row into the metrics journal, and the budget line reads it. First in TOKENS, not dollars — the rate card covered the two Claude models the pipeline generates with and none of the review vendors, and a made-up figure on the cap line is worse than an honest volume. **Closed in dollars 2026-08-13** (Vincent: *« calcule le coût de tous les appels »*): the card now carries every vendor the panel calls with each rate dated and sourced, the panels are priced into the total, and any row still unpriceable is NAMED on the cost line instead of dropped — a total that silently omits what it cannot price is a floor presented as a total. Two defects surfaced doing it: `claude-fable-5` had been billed at Opus rates by a silent fallback (half its real price), and that fallback was indistinguishable from a hit. `test_the_panel_meters_its_own_tokens_and_journals_them`, `test_the_panels_are_measured_and_priced`, `test_a_week_without_a_panel_says_so`, `test_fable_is_not_priced_as_opus`, `test_an_unknown_model_is_unpriced_not_defaulted`, `test_the_summary_reports_the_hole_beside_the_total` |
| V-82 | **Grok judged the BRIEF charts against the AGENT standard** — "pastille d'état absente", "header no-trade + plan visibles (non standard agent)" — and scored them 2/5. Both of its low scores were entirely that | 08-08 (r13, first round it ever saw a chart) | `CHART_PROMPT` described both products and left the reviewer to infer which image it held; two of three inferred right. The image now says what it is. `test_the_agent_charts_reach_the_vision_review` asserts the `kind` reaches the vision call |
| A-44 | The event dedupe used built-in `hash()` — salted per process, so the marker could never match on a later run and A-41 was not fixed at all. It also keyed on the rendered TEXT, which differs when the 13:00 pass prices BTC alone | 08-07 (found by `/code-review`) | Keyed on the CARD id, once and never again, and written AFTER the send — written first, a failed delivery would suppress the event permanently and never persist the artefact either. `test_a_conflict_is_announced_once_and_never_again` |
| A-45 | The dashboard's ingest classified its findings as `brief`: `ingest()` inferred the product from a three-name tuple, so `SECTIONS["dashboard"]` and `## Open — dashboard` were unreachable and dashboard rows would have landed as `B-nn` | 08-07 (found by `/code-review`) | The tuple knows the product now. Same class as A-40: a new product wired everywhere except the one place that files its findings — `test_a_dashboard_panel_file_is_filed_under_the_dashboard` — the first citation named a test that exercises `merge()`, not `ingest()` |
| A-39 | **The trading agent carried two products in one message.** One reviewer scored it as a notification and found it bloated (TODAY and the record "en trop"), the other as a dashboard and found it under-instrumented (no cumulative net R) — round after round, on the same message. Book 2/5 and 4/5 in the same round, four rounds running | 08-06→07 (Vincent arbitrated) | Split: the agent bot carries EVENTS (a card resolved, a conflict appeared), the STATE moved to the Friday dashboard, which already existed for it. `test_a_quiet_book_sends_no_agent_message`, `test_the_book_and_its_chart_ride_the_weekly_dashboard`. What is carried has no deadline while no capital moves; a quiet day is silent |
| A-40 | Splitting created a product with **no instrument**: the dashboard now carries the agent's whole state half and no panel reviewed it (the lens and the register section could only fire under `preview.py`) | 08-07 (found by `/code-review`) | `{date}-dashboard.md` is persisted like every other product, `run-daily.sh` panels it, `DASHBOARD_PROMPT` is its lens, and `health_check` asserts both the runner and the routing. The book's chart moved with it — left on the `agent` product its glob would be empty six days a week, reviewed by nobody and green — `test_the_agent_charts_reach_the_vision_review` (the dashboard product routes the book's chart) + `health_check` asserts the runner and the routing |
| A-41 | The same conflict event re-sent by every run of the day (06:30, 13:00, any manual re-run share a UTC date). A notification that repeats itself is the thing a reader learns to ignore | 08-07 (found by `/code-review`) | A marker keyed on the day and the event text, like the weekly's. `judgement` for the cadence itself — the resolver only runs with the crons, so an "event" fires at 06:30 or 13:00, never at the second it happens |
| A-42 | Two halves of one artefact in two chats: the book's TEXT went out inside the weekly (default bot) while its CHART went to the agent bot | 08-07 (found by `/code-review`) | The chart follows its text. `test_the_book_and_its_chart_ride_the_weekly_dashboard` asserts the chat |
| A-43 | Collecting the asset's state for the book sat INSIDE the brief's send `try`, so a Telegram hiccup silently suppressed that asset's conflict event permanently — events fire on the card's creation date only — and, on a Friday, its whole book | 08-07 (found by `/code-review`) | Moved outside: a delivery failure on one product must not delete another product's input — `judgement` — the fix is a `try` boundary and no test drives a failing send |
| V-81 | **Grok never reviewed a chart.** Every TEXT product gets every available voice; `chart_review` was a FALLBACK chain, so the first vendor that answered ended the pass — and Fable always answers. Vincent, 2026-08-07: *"c'est souvent lui qui donne les feedbacks traders et lecteurs les plus pertinents"* | 08-07 (Vincent) | `test_every_vision_vendor_reviews_the_chart_not_just_the_first`. Inside Anthropic the model list stays a fallback: two models of one provider are not two voices. Cost: one extra vision call per chart per vendor |
| V-79 | **The confirmation filter swallowed real defects.** Inferring "this row confirms a fix" from PROSE dropped 7 of 8 realistic French defect rows — "la date n'est toujours pas corrigée" contains "corrigée" — and a `regression` row with it | 08-07 (found by `/code-review`) | The protocol carries it instead: `tient` is now a verdict, and `parse()` drops rows by VERDICT, never by wording. `test_a_defect_is_never_dropped_for_the_words_it_uses`. Silent under-reporting is the one failure this register exists to prevent, and strictly worse than a confirmation showing up as a row someone can delete |
| V-80 | Three fixes were closed by tests that could not see them: the hidden-queue tail (54 columns, unmeasured because the width fixture has no hidden cards), the per-cell pending line (`i == 0` makes the new expression identical to the old on a one-card fixture), and a reconciliation tolerance that passed only because every fixture ratio was 2.0 | 08-07 (found by `/code-review`) | The tail fits and is measured; the three-card test asserts each pending line stays inside its own cell (verified to FAIL when reverted); the tolerance matches the real rounding drift — `test_the_waiting_queue_says_what_it_left_out`, `test_a_three_card_book_still_says_which_are_open` |
| A-38 | **Re-filed by BOTH voices, one citing the ID**: "agrégat +28.4R WAITING toujours incohérent vs 12.5R listés", "+2 more sans distance ni R, total non vérifiable" | 08-07 (r11→r12) | Naming the omission was not enough. The hidden rows now carry what the aggregate counts them for (`+2 more, further from spot · risk 2R if filled → +15.9R`), so listed + hidden = the EXPOSURE total. `test_the_waiting_queue_says_what_it_left_out` asserts the arithmetic CLOSES, not just that the line exists |
| V-74 | **A confirmation was journalled as an open finding.** `persiste` means "the defect is still there"; a reviewer used it for "the FIX persists" (a `persiste` row reading « date résolue »), and both rows entered the register as work | 08-07 (r12) | The REGISTRE instruction now spells the polarity out and says a holding fix gets NO row, and `parse()` drops rows whose own words confirm a fix. `test_a_row_that_confirms_a_fix_is_not_journalled`. A register that files a confirmation as open lies about how much is left |
| V-75 | "Les lignes dashed d'ordre s'étendent sur toute la largeur du panneau et traversent les cartes voisines" (ETH agent chart) | 08-07 (r12) | A pending line stays in its own cell — an order that has not filled has no history to be read against anyway. **SUPERSEDED 2026-08-08**: there is no pending line to keep in its cell; the boxes draw the level. `test_a_waiting_order_alone_in_the_book_sits_on_its_own_level` |
| V-72 | **The register feed cut exactly the rows it exists to carry.** "Newest first" reversed the table on the assumption it was chronological; rows are inserted wherever their section sits, so the 9000-char cap dropped V-65 — the regression the whole change was built to make citable — along with every other round-11 row | 08-07 (found by `/code-review`) | Ordered by ID (`V-71` is newer than `V-09`) and round-robin across families, so the newest chart, agent, check-in and brief rows all survive the budget instead of one family spending it. `test_open_findings_are_fed_back_so_a_repeat_is_a_regression` |
| V-73 | A closed row cited as a regression was CORRUPTED by the ingest: `merge()` stamped the round count over column 3, which is `Fixed` (a PR number) in that table, and left the row filed as fixed — so a genuine regression never returned to an Open section and no test could see it | 08-07 (found by `/code-review`) | `test_a_closed_row_cited_again_reopens_as_a_regression` — the row moves back to its product's Open section, the fix reference moves into the finding ("closed by #156 and came back" is the whole content of a regression) |
| V-70 | The register feed fixed the TEXT channel only — `chart_review` still built its prompt with no register at all, and the vision reviewers are exactly who filed V-65 twice as NEW. Same for the truncation cap: raised on the Anthropic branch, left at 2000 on the branch that runs when Anthropic is out of credit | 08-07 (found by `/code-review`) | `test_the_register_reaches_the_vision_reviewers_too` and `test_a_vision_review_truncated_by_another_vendor_says_so_too` |
| V-71 | **The register now instructs the panel against the shipped product.** Feeding the closed rows verbatim means a row describing reverted behaviour tells reviewers to file the CURRENT product as a regression — four rows within a day of the feed shipping | 08-07 (found by `/code-review`) | Each amended in place (`SUPERSEDED by …` / `REVERSED by …`), and the register's rule section now requires it. `judgement` for the general case — no test can know that a row has gone stale |
| V-65 | **REGRESSION I CAUSED.** "Stop du LONG sans prix affiché sur le bord bas de la boîte rouge" — filed in rounds 10 AND 11, once as GRAVE, and both times as NEW because the reviewers had no closed row to cite it against | 08-07 (r10→r11) | The V-09 merge rule was right about a pile-up at ONE anchor and wrong here: the long's stop IS the short's trigger, but the two live in different CELLS, 170px apart, so dropping the second copy removed the only number on that box's risk edge. Reverted. `test_every_box_names_its_own_risk_edge` asserts both labels and that they are in different columns |
| V-66 | **The register could not name a regression.** Only the `## Open` rows travelled to the reviewers, and that list is EMPTY once everything has a verdict — so V-65 came back twice labelled `NEW`, and Grok filed "registre vide, suivi post-mortem non initialisé" | 08-07 (r11) | `open_findings` now feeds the CLOSED rows too, newest first, under a header that says to cite them with the status `regression`. `test_open_findings_are_fed_back_so_a_repeat_is_a_regression` asserts the order and the instruction |
| V-67 | **Two chart reviews were truncated mid-sentence** at the 2000-token cap — no score, no REGISTRE block, no error. The findings below the cut were lost and the register never heard about them | 08-07 (r11) | Cap raised to 6000, and a review that still hits it says so: `test_a_truncated_chart_review_says_so`. A truncated review reads exactly like a complete one that found fewer things |
| V-68 | With three or more cards the pill dropped `IN`/`WAITING` by CARD COUNT, so a filled long read `LONG 64,900` and a reviewer inferred from the price alone that it was a waiting order — filing the solid entry line as a standard violation | 08-07 (r11) | `test_a_three_card_book_still_says_which_are_open` — the case that was actually filed, and which the first fix left broken (measurement alone still could not fit `WAITING SHORT 63,000` in an 84px cell). What the short form KEEPS is the state, not the side: the side is carried by the AREA, which is the whole point of the standard, while nothing else says whether the card is carried. Plus `test_a_two_card_book_keeps_the_full_entry_pill` for the width case |
| V-69 | "Label rouge « 0.3R · below 2R » placé dans la boîte verte du long, couleur contradictoire" — caused by moving the ratio INSIDE the profit box (V-61) | 08-07 (r11) | `test_a_sub_minimum_ratio_is_not_red_inside_a_green_box` measures the computed colour: amber, the caution channel this chart already uses, and provably not the loss red |
| A-37 | Two fixes stopped one surface short of the sweep: A-25's "never rounds to zero" skipped the BRIEF (`+0.0% from spot` in the Decision Box while the book said `+0.03%` for the same level), and K-21's hour-first ordering skipped the check-in's OTHER branch ("Watch the Aug 08 close" on the 07th) | 08-07 (found by `/code-review`) | `long_form._dist_pct` on the brief's two distance sites, and both branches of `_swing_checkin` now name the same appointment the same way. The registry row for each fact lists every surface it reaches — which is how a partial sweep gets recorded as closed — `test_every_checkin_branch_names_the_close_and_the_distance` (all three branches) + `test_every_ratio_is_printed_once_and_on_its_target` |
| A-36 | The entry-pill overflow guard measured against the PLOT, so the leftmost pill of a two-card book kept its long form and spilled 31px into its neighbour's cell. Third correction of the same guard in one batch: cell (dropped words nobody needed to lose) → plot (spilled) → cell, but SHRINK first | 08-07 (found by `/code-review`) | `test_no_two_chart_labels_overlap` now drives the AGENT variant with two entries five dollars apart — the geometry the brief fixture cannot produce. The pill scales down to 11px before it drops `IN`/`WAITING` and the unrealised R: those two facts ARE the book, and losing words is the last resort |
| A-34 | **The registry drifted from the code inside one batch** — SURFACES said `⌛` where the code emits `⏳`, "never moves with the box geometry" where the placement now chooses a side, and "flagged `⚠` under 2" for a flag A-21 removed (`_RR_IMPLAUSIBLE` was dead code) | 08-07 (found by `/code-review`) | Every row corrected against the code, and the dead constant deleted. The registry only prevents the stale-twin defect if it is swept AFTER the last change of a batch, not after the first — `judgement` — no test can know a registry row has gone stale; the RULE is enforced by review, not by code |
| A-35 | An expired-but-unresolved card printed ` expiring` on surface 5b (45 columns) while surface 5 suppressed the countdown — the two twins disagreeing on the same branch, plus `if rr` against `if rr is not None` | 08-07 (found by `/code-review`) | `_rel_time` returns empty past the horizon, like its twin: a card past its horizon belongs to the resolver, and the next run moves it to TODAY. `test_live_card_status_lines_ride_the_telegram_note` measures the columns |
| A-32 | **The short-form entry pill fired on every two-card book**, dropping `IN`/`WAITING` and the unrealised R — the two things the book is opened for — because the fallback measured the pill against its CELL, not against the space left before the price scale. Introduced by the A-30 clamp itself | 08-07 (found by `/code-review`) | `test_a_two_card_book_keeps_the_full_entry_pill`. It also wrote through `textContent`, which deleted the P&L span; it now edits the text node alone |
| A-33 | **`⌛` meant two opposite things in one message**: `_EVENT_ICON["expired"]` in the TODAY block, and "time left" on every position row two lines below. A-23 was filed about exactly that ambiguity, so the first fix moved it rather than closing it | 08-07 (found by `/code-review`) | `⏳` for the countdown, sand still falling; `⌛` keeps "time up". Asserted by the countdown regex in `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` and its 5b twin |
| A-29 | **`<0.01%` shipped as a raw `<` into hand-built HTML.** Telegram 400s on it, `send_message` falls back to stripping the markup, and the whole agent book (or check-in) would ship with every header flattened — introduced by the A-25 fix itself | 08-07 (found by `/code-review`) | `&lt;0.01`, the same escape the check-in's comparators already use; `_as_read` unescapes it for the review artefact, so the reviewers still read `<0.01%` — `test_a_distance_that_rounds_to_zero_ships_escaped_not_raw` — the first citation named a test whose nearest order is 0.156% away, which never reaches this path |
| A-30 | **The trading-layer rows no longer fit a phone at six-figure BTC.** ` target 107,000 · stop 103,000 · → +2.8R ⌛4d` measures 45 display columns against a 44-column budget, with ORDINARY values — the price scale changed under a row that had grown to four facts | 08-07 (found by `/code-review`) | `TP`/`SL` on surfaces 5 and 5b (the trading layer, whose user is the agent and whose native vocabulary this is); the brief and its caption keep "target/stop". Asserted at six-figure prices by the new width case in `test_live_card_status_lines_ride_the_telegram_note` |
| A-31 | Surface 5b — the no-agent-bot fallback — was four forms behind its twin (`+0.1% to entry`, `4d left`, no ratio) and had NO width test at all | 08-07 (found by `/code-review`) | One implementation for each fact (`_pct`, `_pct_mag`, `_card_rr`, `_rel_time`), and `test_live_card_status_lines_ride_the_telegram_note` now measures its columns. SURFACES.md lists 5b on all three rows |
| V-64 | **A register row can be green-by-SKIP.** `--with playwright` was not in the documented test command, so 19 render tests — including the only guards for V-58, V-60 and V-61 — silently skipped in the ship loop, and there is no CI to catch it | 08-07 (found by `/code-review`, not by a reviewer) | The command in `CLAUDE.md` and in the ship skill now carries `--with playwright`, and both say why. V-57 made a row point at a test that exists; this makes the test actually run — `health_check` + the ship skill; `judgement` for the habit itself |
| V-57 | **Every test the register names now has to exist.** Twice in one afternoon a row cited a test renamed or deleted with the code it tested, and twice a row was filed with prose instead of a name | 08-07 | `test_every_test_the_register_names_actually_exists` — it found TEN dead references the moment it was written, including one test my own edit had swallowed. A register pointing at tests that do not exist is worse than no register: it says a finding is guarded when nothing guards it |
| V-59 | The footer explained "dashed = order waiting" on a book that held no waiting order, so a reviewer went looking for the dash and filed the solid entry line as a contradiction (**GRAVE**, agent ETH) | 08-07 (r10) | `test_the_footer_explains_a_dash_only_when_one_is_drawn` — A-21 in its purest form: a legend for a symbol that is not on the picture. The clause appears only when a dash does |
| V-60 | The `IN LONG` pill printed over the last candles and hid the wicks it covered — both agent charts | 08-07 (r10) | Same cause as V-58 and the same fix: the pill was pushed LEFT of the plan space to keep it off the price scale. The plan space is empty by construction, so it lives at its left edge — `test_a_waiting_order_alone_in_the_book_sits_on_its_own_level` asserts it is inside the plan space and on its line, and `test_no_label_runs_over_the_price_scale` now drives the AGENT variant too, where a wide pill in the rightmost cell still ran over the scale |
| V-61 | "Libellé 2.6R détaché de sa boîte, près du bord bas de l'écran" | 08-07 (r10) | `test_a_roomy_ratio_sits_inside_its_profit_box` — the first fix was a frame clamp that `/code-review` proved was DEAD CODE (the library's scale margins cap any label 70px above the trigger point), so it was recorded as fixed while the real cause stood: placed on the far side of the target, the ratio sat OUTSIDE the box, and a wide plan's target is clipped to the bottom. It now sits INSIDE the profit box whenever the box has room, which is where the standard puts it |
| K-21 | "« tonight's close (Aug 08) » reçu le 07 : micro-friction de datation" — pulling directly against K-15, which added the date because a tired reader was a day out | 08-07 (r10) | Same test. The HOUR leads, the date qualifies it: `tonight's close (00:00 UTC, Aug 08)`. Both findings are satisfied by ordering, not by dropping either **SUPERSEDED by K-24**: the ordering this settled no longer applies — there is no date to order. — `test_every_checkin_branch_names_the_close_and_the_distance` |
| A-22 | "« 1.2R » sur chaque carte ambigu entre risque et gain visé" | 08-07 (r10) | `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` asserts `· → +N.NR ` — the arrow says what the card is going FOR. Same convention on the EXPOSURE rows AND on the agent chart, which travels in the same message: fixing the text alone left the picture labelling the same card `2.2R` (caught by `/code-review`, and exactly what SURFACES.md exists to catch) |
| A-23 | "Durées « 21h/4d » non étiquetées (âge de la position ou expiration de l'ordre ?)" | 08-07 (r10) | Same test asserts `⏳Nh`/`⏳Nd` (A-33 moved it off `⌛`, which already meant "expired"). " left" costs five characters the 44-column row does not have; a glyph everyone reads needs no legend to earn its place — and the detail row dropped to a one-space indent to pay for the rest — `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` |
| A-24 | "« risk 7R » pour les ordres en attente conflate risque potentiel et risque engagé" | 08-07 (r10) | `test_agent_book_leads_with_exposure_then_a_titled_today_block` asserts `risk NR if filled` on the waiting row. The one number a risk line must not overstate |
| A-25 | "Signe/précision des % de distance en WAITING ambigus, « +0.0% » masque l'écart réel" | 08-07 (r10) | `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` asserts `+0.05%` on an order 0.048% from spot. The same round-to-zero defect was live in the CHECK-IN, on the branch that exists *because* the level is close, and is fixed there too (`% below spot` keeps hundredths under 0.1) |

## Refused

| ID | Finding | Why |
|---|---|---|
| V-77 | "Sens (SHORT) absent des pills WAITING, inféré de la géométrie seulement" (round 12) — pulling directly against V-68, filed one round earlier, which is why the side left the short form | The cell is ~84px with three cards and the state has NO other carrier, while the side has two: the pill's colour and the AREA the whole standard is built on. One of the two has to go and it is not the state. Stated in `CHART_PROMPT` | **RENVERSÉ par Vincent le 2026-08-08** : le côté quitte la pastille (4e récurrence, deux voix de plus au round 14). Le côté a deux porteurs — la couleur et l'AIRE de la boîte — l'état n'en a qu'un, ce mot. `test_the_agent_chart_carries_the_book_and_no_market_structure` + `test_a_two_card_book_keeps_the_full_entry_pill` asserted que ni LONG ni SHORT n'y figure. **RE-RENVERSÉ le 2026-08-08 soir, images en main** : le côté REVIENT dans la pastille (« WAITING SHORT 63,300 »). La règle du matin payait une contrainte morte — un chart par carte a donné à chaque pastille tout l'espace du plan. La forme courte (état seul) ne survit qu'en repli du layout groupé. `test_the_agent_chart_carries_the_book_and_no_market_structure`, `test_a_two_card_book_keeps_the_full_entry_pill`
| V-78 | "Bornes de la no-trade zone absentes du header" — on the AGENT chart | The agent chart is a BOOK, not a plan: it answers "what am I carrying", and a no-trade zone is a decision the brief makes. Per-product decision, 2026-08-07. Stated in `CHART_PROMPT` |
| V-62 | The no-trade zone missing from the chart — filed again on BOTH brief charts ("uniquement textuelle dans le header", "annoncée en header mais non matérialisée") | Vincent's decision, 2026-08-07: *"pour le chart à mon avis pas besoin de la zone de non trade."* Three renderings were tried and each collided (V-55). Now stated in `CHART_PROMPT`, so a fourth filing is the prompt's fault, not the product's |
| V-63 | "Pointillé du prix spot traverse la boîte stop du long, confusion possible avec un niveau du plan" — both brief charts | That dotted line IS the library's own last-value marker, i.e. the TradingView standard the charts were rewritten to follow. Crossing a box is what a price line does. Stated in `CHART_PROMPT` |
| A-26 | "Conflits ⚠ vs LONG sans règle de résolution (hedge ou fermeture ?)" — fourth round | There is no resolution rule because nothing is executed during calibration: two opposite cards resolve independently, there being no capital to net. A clause saying so is a legend for the one marker Vincent ruled must speak for itself (A-21). Stated in `AGENT_PROMPT` |
| A-27 | "Délai jusqu'au prochain trigger absent, décision impossible en 5s" | A time-to-trigger is not computable: it depends on price, not on the clock. The queue is sorted by proximity, the nearest carries `← next`, and each row carries its distance. Stated in `AGENT_PROMPT` |
| A-28 | "Section TODAY et record global en trop, diluent focus live" | Both are product decisions: TODAY is the post-mortem loop (resolutions of the last 24h, max 2 lines, after the positions), the footer record is the track record that makes the book credible over time. The other reviewer scored the same message 3,5/5 without asking for either. Stated in `AGENT_PROMPT` |
| K-22 | "Posture « Flat » placée après le déclencheur au lieu d'ouvrir le message" | K-18 already: the reader holds nothing during calibration, so a posture line at the head restates a constant. The alert leads with the one thing there IS to do today (K-19) |
| K-23 | "Action au déclenchement non verbalisée : « turns bearish » sans verbe d'exécution" | K-16 answers it with a REFERENCE, not an instruction — the reader does not execute during calibration, and a check-in that told them to would be the product this one was arbitrated not to be. **RENVERSÉ par Vincent le 2026-08-08** : la clause porte l'ACTION — « a close below it triggers the short » — dans les trois branches. Nommer le setup qui s'active est mécanique ; ordonner une entrée ne le serait pas, et la phrase fait le premier. `test_every_checkin_branch_names_the_close_and_the_distance` |
| K-10 | The event line names a risk with no consequence (one voice) / is superfluous in a continuity message (another) | Answered by SUBTRACTION, not by wording: the check-in carries no event line at all since Vincent's arbitration (2026-08-07). The five-word consequence I had just shipped went with it, and its test went with the code it tested — a test for a line that cannot exist is worse than no test. **RENVERSÉ par Vincent le 2026-08-08** : UNE mention d'événement, uniquement quand il tombe AVANT la clôture que le message pointe — ce timing est sa conséquence. Déterministe (`macro.next_event`, le choix du renderer, jamais de la prose). `test_the_event_line_returns_only_when_it_lands_before_the_close` |


| ID | Finding | Why |
|---|---|---|
| C-04 | `&gt;` renders literally on mobile | It does not. Telegram parses the entity; the reviewers were reading the WIRE format. The artefact we hand them is now written through `_as_read` (#128) |
| C-05 | Check-in header says 10:12 UTC for a 06:30 product | The reviewed copy came from a manual re-run. The scheduled run stamps its own time correctly |
| V-34 | Volume profile "absent" from the AGENT chart, filed twice as a standard violation | It is absent BY DESIGN: market structure is the reader's furniture, not the portfolio's (per-product decision, 2026-08-07). The chart lens now states it, so a third filing would be the prompt's fault, not the product's |
| A-20 | The ⚠ legend and the cumulative record "superflus en live" | The legend was demanded three rounds running by the other voice, and the record is the falsifiability layer's own scorecard — the whole point of the product. Both stay in the footer, read once |
| V-55 | The no-trade zone on the chart, in any form | **Third attempt, third collision — and this one cost the brief chart a full point.** Full width it fought the volume profile for the one channel a shaded region has; in the plan space it covered almost the same prices as the long's RISK box, so two amber hatched regions with the same bounds made the reader ask whether that area was a stop or a prohibition. **Vincent, 2026-08-07: "pour le chart à mon avis pas besoin de la zone de non trade."** It is off the chart entirely — there was never anything to draw: the zone IS the gap between two entry lines already on the picture, and the header states its bounds. `test_the_no_trade_zone_lives_in_the_header_only` |
| V-56 | The entry line dashed on an active position (ETH) | Measured solid: `linear-gradient`, not `repeating-linear-gradient`. The chart under review carried a waiting card alongside the filled one |
| K-18 | "Posture : flat" at the head of the check-in | The reader holds nothing during calibration — that is the product decision, not an omission. The BOOK is the agent bot's message; putting a posture line on the check-in would restate a constant |
| A-13 | Position size and capital on the book chart | Same reason as A-10: no capital is engaged during calibration, so euros would be a fiction. The unrealised R is there instead (A-12) |

---

## What is NOT covered by any test today

The honest map, so the gap is a decision and not a surprise
(2026-08-07). Ordered by what has actually bitten the reader.

1. ~~**End-to-end on real data.**~~ **CLOSED 2026-08-07** —
   `deploy/smoke.py`, cron 05:30 UTC and the report workflow: live state,
   the full publication gate on the day's cached read, the renderers and a
   real chart screenshot. No LLM, no Telegram, no cards. What it still
   cannot see: a defect that only appears in a GENERATED read, since the
   generation is the one step it skips.
2. **The image, beyond label overlap.** Contrast, colour semantics,
   whether a line is visible at all. Partly testable (contrast ratios,
   disjoint palettes, element counts), partly judgement. Three render
   tests exist now — overlap, the price-scale boundary, and the single
   reading column — all measuring geometry. Colour and contrast are still
   the vision review's job.
3. **Telegram's own rendering.** We assert the source we send, never what
   the client paints. A screenshot test against a real client is out of
   reach; `_as_read` at least stops us from reviewing the wrong artefact.
4. **Prose quality.** By design: the judge scores it, the panel scores it.
   No unit test will ever say a sentence is worth reading.
5. **That a finding was addressed.** This file, plus the regression
   feedback into the panel prompt, is the instrument. Before it, nothing.

<!-- rounds applied: 2026-08-07, 2026-08-07-preview, 2026-08-08, 2026-08-08-preview, 2026-08-08-preview-1107, 2026-08-08-preview-1420, 2026-08-08-preview-1558, 2026-08-08-preview-1632, 2026-08-08-preview-1718-cb78b14, 2026-08-08-preview-1757-032bb1e, 2026-08-08-preview-1837-2fe29e9, 2026-08-09-swing -->
