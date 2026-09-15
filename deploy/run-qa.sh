#!/usr/bin/env bash
# LE GATE QA, sur le VPS — la clé ANTHROPIC n'existe que là.
#
# IL NE TOUCHE PLUS L'ARBRE DE PRODUCTION. La version précédente posait
# les fichiers de la branche SUR l'arbre partagé, les rendait à main en
# sortant, et annonçait « arbre rendu a main ». Le gate a trouvé trois
# défauts dans cette forme, sur sa propre livraison :
#
#   [Q1] la boucle de restauration ne couvrait pas `run-qa.sh` lui-même,
#        checkouté par le workflow — le message affirmait un arbre propre
#        que le script laissait sale.
#   [Q2] `analysis/panel.py` de la BRANCHE restait posé sur l'arbre
#        pendant toute la revue — plusieurs minutes par conception. Un
#        gate qui chevauche 06:30 fait générer le brief PAYANT avec du
#        code non revu et non mergé.
#   [Q4] le workflow écrivait `run-qa.sh` dans l'arbre AVANT que le
#        verrou soit pris ; bash lit un script par morceaux, un script
#        réécrit en cours d'exécution exécute n'importe quoi.
#
# Un worktree git dédié ferme les trois d'un coup : la branche est
# vérifiée dans /tmp, l'arbre de production n'est jamais écrit, et il
# n'y a plus rien à « rendre » — donc plus rien à affirmer sans preuve.
set -uo pipefail

# TROIS SORTIES, ET AUCUNE N'EST RÉÉCRITE (2026-09-13). 0 : chaque morceau a
# rendu un PASS valide. 1 : un BLOCK valide — corriger le code. 2 : le
# jugement est incomplet — rien n'a été jugé ici, ou un morceau ne l'a pas
# été. Tout ABORT avant le gate sort donc 2 : il n'a rien jugé, et un 1 se
# lirait comme un BLOCK sur le code.

# PAS `dirname $0` : ce script s'exécute depuis /tmp (le workflow l'en
# extrait par `git show`, justement pour ne pas écrire dans l'arbre).
cd "${OI_HOME:-$HOME/openinterests}" || exit 2

# LA REF EST UN ARGUMENT : le marqueur tire sur le push qui le touche,
# et ce push atterrit sur la BRANCHE. Un script qui code `main` en dur
# jugerait une version ne contenant pas encore ce qu'on lui soumet.
REF="${1:-main}"
TAG="${2:-manual}"
# LE COMMIT EXACT, quand l'appelant le connaît. Le workflow fetchait
# pour extraire ce script, puis ce script refetchait pour son worktree :
# une branche qui avance entre les deux — la revue dure des minutes —
# faisait exécuter un script figé sur le premier fetch tout en jugeant
# un commit plus récent, que personne n'avait soumis (constat [Q4]).
# `github.sha` est LE commit qui a déclenché le run.
WANT_SHA="${3:-}"
WT="/tmp/oi-qa-wt-$TAG"

cleanup() {
  # La suppression écrit dans .git : elle REPREND le verrou, et
  # n'écrit RIEN si elle ne l'obtient pas. La version précédente
  # ignorait l'échec du flock et supprimait quand même — donc écrivait
  # dans .git hors verrou, exactement la collision que ce script dit
  # fermer (`cannot lock ref`, le run mort du premier passage).
  exec 9>/tmp/oi-tree.lock
  if ! flock -w 300 9 2>/dev/null; then
    echo "!! verrou indisponible : worktree $WT LAISSÉ EN PLACE."
    echo "!! health_check compte les /tmp/oi-qa-wt-* et le dira."
    exec 9>&-
    return
  fi
  git worktree remove --force "$WT" 2>/dev/null \
    || echo "!! worktree $WT non supprimé — health_check le comptera"
  git worktree prune 2>/dev/null
  exec 9>&-
}
trap cleanup EXIT

# UN SEUL ARBRE, DONC UN SEUL ÉCRIVAIN DANS .git À LA FOIS.
#
# Le 1er run de ce canal est mort là-dessus :
#   error: cannot lock ref 'refs/remotes/origin/<branche>':
#          is at 033c5f2 but expected 3625acc
# La sonde tournait encore et tenait la ref pendant que ce job la
# refetchait. Tous les canaux de marqueur partagent UN seul
# ~/openinterests, et rien ne les sérialisait.
#
# `-w`, pas `-n` : une revue qui attend son tour est correcte, une
# revue sautée en silence rendrait 0 sans avoir rien jugé — un feu vert
# imaginaire, exactement ce que le gate existe pour empêcher.
#
# LE VERROU NE COUVRE QUE LES ÉCRITURES DANS .git. Les appels modèle
# durent des minutes par conception ; les tenir sous le verrou
# bloquerait les autres canaux sans rien protéger.
exec 8>/tmp/oi-tree.lock
flock -w "${TREE_LOCK_WAIT_S:-900}" 8 \
  || { echo "ABORT: l'arbre est occupé depuis plus de 15 min"; exit 2; }

# LE FETCH REJOUE, PARCE QUE `cannot lock ref` EST TRANSITOIRE.
#
#   error: cannot lock ref 'refs/remotes/origin/<branche>':
#          is at f644372 but expected e3ef21b
#
# A tué un passage le 2026-08-14 alors que TOUS les fetch de ce dépôt
# tiennent déjà le verrou d'arbre — je n'ai donc PAS épinglé la cause,
# et je ne prétends pas l'avoir fait. Ce que je sais : la revue n'avait
# rien jugé, l'échec coûtait dix minutes, et un rejeu borné le rattrape
# sans masquer un vrai problème (trois essais, puis on sort en erreur).
_fetch() {
  local what="$1" n=0
  until git fetch --quiet origin "$what"; do
    n=$((n + 1))
    [ "$n" -ge 3 ] && return 1
    echo "fetch $what a échoué ($n/3) — nouvel essai dans ${n}0s"
    sleep "${n}0"
  done
  return 0
}
_fetch main || { echo "fetch main failed"; exit 2; }
_fetch "$REF" \
  || { echo "ABORT: la branche $REF n'existe plus (mergée ?)"; exit 2; }
HEAD_SHA="${WANT_SHA:-$(git rev-parse FETCH_HEAD)}"
[ -n "$HEAD_SHA" ] || exit 2
git cat-file -e "$HEAD_SHA^{commit}" 2>/dev/null \
  || { echo "ABORT: commit $HEAD_SHA absent après le fetch de $REF"; exit 2; }

git worktree remove --force "$WT" 2>/dev/null   # reliquat d'un run tué
git worktree add --quiet --detach "$WT" "$HEAD_SHA" \
  || { echo "ABORT: worktree impossible"; exit 2; }

exec 8>&-        # verrou relâché : plus une écriture dans .git ici

# LE GATE JUGE-T-IL BIEN CETTE VERSION ? Un `grep` sur un marqueur du
# fichier, et `exit 1` s'il manque : une revue qui juge le mauvais
# artefact est pire qu'une revue qui échoue, parce que sa sortie
# ressemble à une réponse.
grep -q "DIRECTEUR QA" "$WT/analysis/qa.py" \
  || { echo "ABORT: analysis/qa.py absent de $REF"; exit 2; }

# LE CADRAGE AVANT LE MODÈLE — le MÊME contrôle que le job `tests` et le
# préflight local (`scripts/ci/tranche_brief.py`, sans paramètre), sur la
# tête jugée. Treize fichiers pour douze n'ont été refusés qu'ici, après
# une suite complète (#478, 2026-09-15) : un lot hors bornes ne paie plus
# aucun appel. Lancé DANS le worktree détaché, donc sur un arbre scellé par
# construction, contre l'`origin/main` qui vient d'être fetché. Son code
# de sortie est propagé tel quel ; `.env` n'est pas encore chargé.
( cd "$WT" && python3 scripts/ci/tranche_brief.py )
CADRAGE=$?
if [ "$CADRAGE" -ne 0 ]; then
  echo "ABORT: cadrage non conforme (code $CADRAGE) — aucun appel au modèle"
  exit "$CADRAGE"
fi

echo "=== base $(git rev-parse --short origin/main) / head $(git rev-parse --short "$HEAD_SHA") (worktree) ==="
set -a; . ./.env; set +a
# REPO est dérivé de __file__ : lancer la copie du worktree suffit à
# faire porter le diff sur elle.
PYTHONPATH="$WT/src" ./.venv/bin/python "$WT/analysis/qa.py" \
    --base origin/main --head "$HEAD_SHA"
RC=$?
# LE CODE EST PROPAGÉ TEL QUEL, ET SON SENS EST DIT. Un code inconnu n'est
# pas ramené à 1 ou à 2 : il reste lui-même, non vert, et nommé.
case "$RC" in
  0) SENS="PASS — chaque morceau a rendu un PASS valide, merge autorisé" ;;
  1) SENS="BLOCK — au moins un morceau jugé bloquant" ;;
  2) SENS="INCOMPLET — un morceau au moins n'a pas été jugé, rien ne passe" ;;
  *) SENS="sortie inattendue — rien ne passe" ;;
esac
echo "=== exit code du gate : $RC ($SENS) ==="
exit "$RC"
