#!/usr/bin/env bash
# CETTE LIVRAISON A-T-ELLE BESOIN DU NAVIGATEUR ? (CI-D2)
#
# Les tests de rendu exigent un navigateur réellement lancé. Une livraison
# qui ne touche que le moteur n'en a pas l'usage : lui faire résoudre et
# lancer Chromium la fait dépendre d'une capacité qu'elle n'utilise pas.
#
# LA DÉCISION EST FAIL-CLOSED, ET LE SENS COMPTE. La seule réponse qui
# RETIRE le navigateur est `not_required`, et elle exige que chaque chemin
# du diff soit un chemin moteur reconnu. Se tromper vers `required` coûte
# un navigateur ; se tromper vers `not_required` laisse le rendu non jugé.
#
# CETTE DÉCISION NE DIT RIEN DE LA VALIDATION HISTORIQUE : c'est l'affaire
# de `test_scope.sh`. Les deux sont indépendantes.
#
# IL N'EXISTE AUCUN INTERRUPTEUR QUI FORCE `not_required`.
# `RENDER_FORCE=required` réarme le navigateur sans revert, et c'est tout.
#
# LES CHEMINS MOTEUR, ET POURQUOI ILS LE SONT. Aucun n'appartient à ce que
# les tests de rendu chargent ou lisent — clôture observée le 2026-09-13
# contre un vrai navigateur, et recontrôlée à chaque run par
# `tests/test_ci_topology.py`, qui fait juger ici chaque fichier de la
# clôture et exige `required`. Cette liste n'est recopiée nulle part.
set -euo pipefail

required() {
    [ -n "${1:-}" ] && printf 'render_scope: %s\n' "$1" >&2
    printf 'render=required\n'
    exit 0
}

if [ "${RENDER_FORCE:-}" = "required" ]; then
    required "demandé explicitement"
fi

git rev-parse --git-dir >/dev/null 2>&1 || required "pas de dépôt git lisible"

BASE=$(git merge-base refs/remotes/origin/main HEAD 2>/dev/null) \
    || required "aucune base de comparaison avec origin/main"

# `--no-renames` : un renommage ressort comme une suppression PLUS une
# addition, et une suppression est un impact inconnu.
DIFF=$(git diff --no-renames --name-status "$BASE" HEAD 2>/dev/null) \
    || required "diff impossible"
[ -n "$DIFF" ] || required "diff vide — rien à juger, donc rien de connu"

# UN CHEMIN MOTEUR RECONNU, lu tel qu'il est à HEAD.
moteur() {
    case "$1" in
        src/openinterests/research/*|docs/*) return 0 ;;
        deploy/.qa|scripts/mutate_execution.py|tests/HISTORICAL-MANIFEST.json)
            return 0 ;;
        # Le collecteur les charge pour TOUTE la session, rendu compris.
        tests/conftest.py|tests/__init__.py) return 1 ;;
        # Les sous-répertoires portent les données des tests de rendu.
        tests/*/*) return 1 ;;
        tests/*.py)
            # UN MODULE DE TEST QUI CITE LE RENDU N'EST PAS UN MODULE MOTEUR.
            # Son contenu est capturé AVANT le filtre : un `git show` qui
            # échouerait dans un tube donnerait un texte vide, donc
            # « ne cite rien » — le filtre échouerait ouvert.
            #
            # ET LE FILTRE LIT UNE CHAÎNE, PAS UN TUBE. `printf | grep -q` sous
            # `pipefail` rend 141 dès que le module dépasse un tampon de tube :
            # grep sort au premier motif, printf reçoit SIGPIPE, et le `if`
            # concluait « ne cite rien » — sur `tests/test_plan_chart.py`
            # lui-même (trouvé par le test de clôture, 2026-09-13).
            local contenu
            contenu=$(git show "HEAD:$1" 2>/dev/null) || return 1
            if grep -Eiq 'renderers|playwright|chromium' <<< "$contenu"; then
                return 1
            fi
            return 0 ;;
    esac
    return 1
}

while IFS=$'\t' read -r status path _rest; do
    [ -n "$status" ] || continue
    # git met entre guillemets tout nom qui porte un caractère non ASCII :
    # un nom cité ne se compare pas à ce qu'il nomme.
    case "$path" in
        \"*) required "chemin cité par git : $path — il ne se compare pas à ce qu'il nomme" ;;
    esac
    case "$status" in
        M|A) ;;
        *) required "statut $status sur $path — seules une modification ou une addition peuvent être reconnues" ;;
    esac
    moteur "$path" || required "$path n'est pas un chemin moteur reconnu"
done <<< "$DIFF"

printf 'render=not_required\n'
