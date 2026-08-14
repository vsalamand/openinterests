#!/usr/bin/env bash
# LE GATE QA, sur le VPS — la clé ANTHROPIC n'existe que là.
#
# LECTURE SEULE : checkout ciblé, aucun `git reset`, rien écrit dans
# data/, et l'arbre rendu à main en sortant. Un fichier de branche
# oublié ici serait la dérive silencieuse que ce canal doit éviter.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

# LA REF EST UN ARGUMENT : le marqueur tire sur le push qui le touche,
# et ce push atterrit sur la BRANCHE. Un script qui code `main` en dur
# jugerait une version ne contenant pas encore ce qu'on lui soumet.
REF="${1:-main}"

# UN SEUL ARBRE, DONC UN SEUL ÉCRIVAIN À LA FOIS.
#
# Le 1er run de ce canal est mort là-dessus :
#   error: cannot lock ref 'refs/remotes/origin/<branche>':
#          is at 033c5f2 but expected 3625acc
# La sonde précédente tournait encore et tenait la ref pendant que ce
# job la refetchait. Tous les canaux de marqueur partagent UN seul
# ~/openinterests, et rien ne les sérialisait : chacun a été écrit
# comme s'il était seul.
#
# `-w`, pas `-n` : une revue qui attend son tour est correcte, une
# revue sautée en silence ne l'est pas — et un `-n` ici rendrait 0
# sans avoir rien jugé, ce qui est un feu vert imaginaire.
exec 8>/tmp/oi-tree.lock
flock -w "${TREE_LOCK_WAIT_S:-900}" 8 \
  || { echo "ABORT: l'arbre est occupé depuis plus de 15 min"; exit 1; }

git fetch --quiet origin main || { echo "fetch main failed"; exit 1; }
git fetch --quiet origin "$REF" \
  || { echo "ABORT: la branche $REF n'existe plus (mergée ?)"; exit 1; }

# TOUS les fichiers dont le gate dépend. Un changement qui porte sur
# deux fichiers checkouté à moitié est un changement qui n'existe pas :
# le 3e passage est mort sur `_anthropic_call() got an unexpected
# keyword argument` parce que seul qa.py avait été récupéré.
git checkout --quiet FETCH_HEAD -- analysis/qa.py analysis/panel.py \
  || { echo "checkout failed"; exit 1; }
grep -q "DIRECTEUR QA" analysis/qa.py \
  || { echo "ABORT: analysis/qa.py n'est pas dans cet arbre"; exit 1; }

echo "=== base $(git rev-parse --short origin/main) / head $(git rev-parse --short FETCH_HEAD) ==="
set -a; . ./.env; set +a
PYTHONPATH=src ./.venv/bin/python analysis/qa.py \
    --base origin/main --head FETCH_HEAD
RC=$?
echo "=== exit code du gate : $RC (0 = merge autorise, 1 = bloque) ==="

# NE PAS AFFIRMER CE QU'ON N'A PAS VÉRIFIÉ (constat [Q1] du gate). Le
# checkout de retour échouait en silence — stderr jeté, code ignoré —
# et le script annonçait quand même un arbre propre, sur un arbre
# PARTAGÉ par tous les canaux. Vert affirmé, effet non prouvé : la
# classe exacte que ce gate existe pour attraper.
# UN FICHIER QUI N'EXISTE PAS SUR `main` NE PEUT PAS EN ÊTRE RESTAURÉ.
# C'est le cas de `analysis/qa.py` tant que le gate n'est pas mergé :
#   error: pathspec 'analysis/qa.py' did not match any file(s)
# Le checkout échouait donc À CHAQUE PASSAGE et laissait la version de
# branche sur la box — y compris `panel.py`, que le run quotidien
# utilise. Le garde ajouté au round précédent l'a vu immédiatement ;
# voici la réparation, pas seulement l'alarme.
RESTORED=1
for f in analysis/qa.py analysis/panel.py; do
  if git cat-file -e "origin/main:$f" 2>/dev/null; then
    git checkout --quiet origin/main -- "$f" || RESTORED=0
  else
    # absent de main : il n'a rien à faire ici.
    git rm --quiet --cached "$f" 2>/dev/null
    rm -f "$f" || RESTORED=0
  fi
done
if [ "$RESTORED" = "1" ]; then
  echo "=== arbre rendu a main ==="
else
  echo "!! l'arbre est RESTÉ sur $REF — le prochain canal lira cette"
  echo "!! version au lieu de main. Réparer avant tout autre marqueur."
  exit 1
fi
exit "$RC"
