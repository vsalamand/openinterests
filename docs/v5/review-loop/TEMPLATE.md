# Template de dossier de revue (durci — objection 4, 2026-08-31)

Un dossier = un cycle. Contenu obligatoire :
- `BRIEF.md` — rôle, périmètre, format de réponse exigé, INTERDITS ; le
  wrapper y APPEND le sha du commit examiné et les plafonds (preuve d'audit :
  `BRIEF-AS-REVIEWED.md`).
- `REVIEW-CODEX.md` — la revue brute, un tour.
- `INSTRUCTION.md` — l'instruction du builder (VALID/INVALID/UNCERTAIN) ;
  pour toute objection MATÉRIELLE, la correction est VÉRIFIABLE (diff commité
  cité), pas seulement déclarée.
Règles : invocation via `scripts/review_loop.sh` uniquement (dossier isolé —
le reviewer ne voit jamais data/ ni les bougies de la période Holdout-2) ·
1 tour par défaut · erreur ou désaccord persistant → ARRÊT et escalade à
Vincent, jamais d'itération jusqu'au GO.
