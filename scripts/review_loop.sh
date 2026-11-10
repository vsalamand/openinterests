#!/bin/bash
# Boucle builder->reviewer durcie (objection 4 de la revue v2, 2026-08-31).
# Usage: scripts/review_loop.sh DOSSIER_DIR "artefact1 artefact2 ..." [timeout_s]
# Garanties EXECUTABLES :
#   - sha du commit epingle dans le dossier (BRIEF must reference it)
#   - dossier ISOLE: le reviewer ne voit QUE les artefacts copies (jamais
#     data/, jamais les bougies de la periode Holdout-2)
#   - --sandbox read-only, stdin ferme, timeout dur, 1 tour = 1 invocation
#   - erreur d'execution => ARRET (pas de retry jusqu'au GO)
set -euo pipefail
DOSSIER="$1"; ARTEFACTS="$2"; TIMEOUT="${3:-300}"
# THE CODEX CLI ON THE PATH (npm @openai/codex, 2026-11-10); the ChatGPT app no longer ships it
CODEX="${CODEX:-$(command -v codex || true)}"
[ -n "$CODEX" ] || { echo "codex not found: npm install -g @openai/codex"; exit 1; }
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SHA=$(git -C "$REPO" rev-parse HEAD)
ISO=$(mktemp -d /tmp/review-iso.XXXXXX)
mkdir -p "$ISO/artefacts"
for f in $ARTEFACTS; do cp "$REPO/$f" "$ISO/artefacts/"; done
cp "$REPO/$DOSSIER/BRIEF.md" "$ISO/"
echo "commit_reviewed: $SHA" >> "$ISO/BRIEF.md"
echo "turn_budget: 1 · timeout_s: $TIMEOUT · sandbox: read-only · scope: ce dossier isole uniquement" >> "$ISO/BRIEF.md"
( "$CODEX" exec --sandbox read-only --skip-git-repo-check -C "$ISO" \
  "Tu es reviewer adversarial en LECTURE SEULE, borne a UN tour. Lis BRIEF.md puis les fichiers de artefacts/ et rends ta revue au format exige. N'ecris aucun fichier." \
  < /dev/null > "$REPO/$DOSSIER/REVIEW-CODEX.md" 2> "$REPO/$DOSSIER/review_stderr.log" ) &
CPID=$!
elapsed=0
while kill -0 $CPID 2>/dev/null && [ $elapsed -lt "$TIMEOUT" ]; do sleep 5; elapsed=$((elapsed+5)); done
if kill -0 $CPID 2>/dev/null; then kill $CPID; echo "TIMEOUT -> ARRET (pas de retry)"; exit 2; fi
wait $CPID || { echo "ERREUR reviewer -> ARRET"; exit 3; }
cp "$ISO/BRIEF.md" "$REPO/$DOSSIER/BRIEF-AS-REVIEWED.md"
rm -rf "$ISO"
echo "OK: revue dans $DOSSIER/REVIEW-CODEX.md (commit $SHA, dossier isole, $elapsed s)"
