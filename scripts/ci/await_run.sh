#!/usr/bin/env bash
# Attendre un run GitHub Actions, et REFUSER de conclure sur autre chose.
#
# POURQUOI CE FICHIER EXISTE. Le 2026-09-07, six attentes de suite ont
# tourné une heure chacune SANS RIEN DIRE, alors que les runs étaient
# terminés depuis longtemps. La boucle faisait `set -- $R` puis testait
# `$2` — or zsh NE DÉCOUPE PAS en mots une expansion non quotée, contrai-
# rement à bash : `$2` était toujours vide, la condition toujours fausse.
# Le guetteur avait l'apparence complète d'un guetteur qui tourne. Un
# contrôle qui n'a pas tourné n'est pas un contrôle.
#
# La règle qui en sort : on n'écrit plus de boucle d'attente à la main.
# `gh run watch --exit-status` sait attendre et sait rendre un code ; le
# reste de ce script borne cette attente, relit ce qu'il a attendu, et
# refuse si ce n'est pas ce qu'on croyait attendre.
set -euo pipefail

SHA=""
WORKFLOW="tests.yml"
TIMEOUT=2400

usage() {
  echo "usage: await_run.sh --sha <sha40> [--workflow tests.yml]" >&2
  echo "                    [--timeout-seconds 2400] [--repo owner/name]" >&2
  exit 64
}

while [ $# -gt 0 ]; do
  case "$1" in
    --sha)              SHA="${2:-}"; shift 2 ;;
    --workflow)         WORKFLOW="${2:-}"; shift 2 ;;
    --timeout-seconds)  TIMEOUT="${2:-}"; shift 2 ;;
    # `--repo` PASSE PAR L'ENVIRONNEMENT, PAS PAR UN TABLEAU. Sous
    # `set -u`, l'expansion d'un tableau VIDE est une variable non liée
    # en bash 3.2 — celui de macOS. Le script échouait donc là où il n'y
    # avait rien à faire. `gh` lit `GH_REPO` : une variable, aucune
    # expansion, aucun découpage possible.
    --repo)             export GH_REPO="${2:-}"; shift 2 ;;
    *)                  usage ;;
  esac
done
[ -n "$SHA" ] || usage

WATCHER=""
WORK="$(mktemp -d)"

# LE NETTOYAGE EST GARANTI, succès, échec ou interruption. Un guetteur
# survivant est exactement ce qui a coûté une heure : il continue de
# tourner, personne ne le regarde, et il donne l'illusion qu'on attend.
cleanup() {
  if [ -n "$WATCHER" ] && kill -0 "$WATCHER" 2>/dev/null; then
    kill "$WATCHER" 2>/dev/null || true
    wait "$WATCHER" 2>/dev/null || true
  fi
  rm -rf "$WORK"
}
trap cleanup EXIT INT TERM

# 1 · LE RUN EST RÉSOLU PAR SON SHA EXACT, jamais « le dernier terminé ».
#     `--jq` rend UNE valeur : rien à découper, donc rien à découper de
#     travers.
RUN_ID="$(gh run list --workflow "$WORKFLOW" --limit 40 \
  --json databaseId,headSha \
  --jq "[.[] | select(.headSha == \"$SHA\")] | first | .databaseId // empty")"
if [ -z "$RUN_ID" ]; then
  echo "AWAIT: run pas encore créé pour $SHA" >&2
  exit 2
fi

# 2 · L'ATTENTE EST CELLE DE `gh`, ET ELLE EST BORNÉE. Le guetteur tourne
#     en arrière-plan pour que l'échéance puisse le tuer : sans ça, un
#     `gh run watch` bloqué bloquerait aussi son propre délai maximal.
gh run watch "$RUN_ID" --exit-status >"$WORK/watch.log" 2>&1 &
WATCHER=$!
DEADLINE=$(( $(date +%s) + TIMEOUT ))
while kill -0 "$WATCHER" 2>/dev/null; do
  if [ "$(date +%s)" -ge "$DEADLINE" ]; then
    kill "$WATCHER" 2>/dev/null || true
    wait "$WATCHER" 2>/dev/null || true
    WATCHER=""
    echo "AWAIT: délai de ${TIMEOUT}s dépassé sur le run $RUN_ID — guetteur arrêté" >&2
    exit 3
  fi
  sleep 5
done
WATCH_RC=0
wait "$WATCHER" || WATCH_RC=$?
WATCHER=""

# 3 · ON RELIT CE QU'ON A ATTENDU. Le code de `gh run watch` dit ce qui
#     s'est passé ; il ne dit pas SUR QUOI. Un run relancé, une branche
#     repoussée entre-temps, et le vert porterait sur un autre commit.
gh run view "$RUN_ID" \
  --json headSha,status,conclusion >"$WORK/run.json"
READ_SHA="$(jq -r '.headSha' <"$WORK/run.json")"
STATUS="$(jq -r '.status' <"$WORK/run.json")"
CONCLUSION="$(jq -r '.conclusion // "-"' <"$WORK/run.json")"

if [ "$READ_SHA" != "$SHA" ]; then
  echo "AWAIT: REFUS — le run $RUN_ID porte $READ_SHA, pas $SHA" >&2
  exit 4
fi

# 4 · ET L'ÉTAT DE LA PR EST LU DIRECTEMENT, pas déduit du run. Un run
#     vert dont la PR porte un check rouge ailleurs n'autorise rien.
PR="$(gh pr list --state open --limit 40 \
  --json number,headRefOid \
  --jq "[.[] | select(.headRefOid == \"$SHA\")] | first | .number // empty")"
CHECKS="aucune PR ouverte sur ce SHA"
if [ -n "$PR" ]; then
  CHECKS="$(gh pr view "$PR" --json statusCheckRollup \
    --jq '[.statusCheckRollup[] | "\(.name)=\(.conclusion // .status)"] | join(" ")')"
fi

# `pgrep` REND 1 QUAND IL NE TROUVE RIEN, et « rien » est le cas nominal.
# Avec `pipefail`, ce 1 remontait le tuyau et `set -e` tuait le script à la
# ligne précédant son rapport : tout s'était bien passé, et rien n'était
# dit. Le compteur de guetteurs faisait taire le rapport qu'il devait
# accompagner — la faute même que ce fichier existe pour empêcher.
LEFT="$( { pgrep -f "gh run watch" || true; } 2>/dev/null | wc -l | tr -d ' ')"

echo "AWAIT run=$RUN_ID sha=$READ_SHA status=$STATUS conclusion=$CONCLUSION"
echo "AWAIT pr=${PR:--} checks=[$CHECKS]"
echo "AWAIT guetteurs_restants=$LEFT"

[ "$WATCH_RC" -eq 0 ] || exit "$WATCH_RC"
[ "$CONCLUSION" = "success" ] || exit 1
exit 0
