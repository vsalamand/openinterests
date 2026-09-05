#!/usr/bin/env bash
# QUELLE SUITE CE COMMIT DOIT-IL PAYER ?
#
# Le job de tests met une vingtaine de minutes, dont l'essentiel dans UNE
# validation historique qui rejoue l'archive réelle et le moteur. Une
# livraison qui ne touche qu'un document paie aujourd'hui exactement le même
# prix qu'une livraison qui touche ce moteur.
#
# LA DÉCISION EST FAIL-CLOSED, ET LE SENS COMPTE. La seule réponse qui
# ÉCONOMISE est `normal`, et elle exige que TOUT soit connu : chaque chemin
# du diff dans la liste blanche, chaque statut une simple modification,
# chaque empreinte du manifeste conforme. Le moindre doute rend `full`. Se
# tromper vers `full` coûte des minutes ; se tromper vers `normal` laisse
# passer du code que personne n'a validé.
#
# IL N'EXISTE AUCUN INTERRUPTEUR QUI FORCE `normal`. `TEST_SCOPE_FORCE=full`
# ne peut demander QUE plus. Un interrupteur qui économise est un
# interrupteur qui, un jour, économisera la mauvaise fois.
set -euo pipefail

MANIFEST='tests/HISTORICAL-MANIFEST.json'

full() {
    [ -n "${1:-}" ] && printf 'test_scope: %s\n' "$1" >&2
    printf 'scope=full\n'
    exit 0
}

if [ "${TEST_SCOPE_FORCE:-}" = "full" ]; then
    full "demandée explicitement"
fi

git rev-parse --git-dir >/dev/null 2>&1 || full "pas de dépôt git lisible"
[ -f "$MANIFEST" ] || full "manifeste absent"

# LE MANIFESTE EST-IL ENCORE LA CARTE DE CET ARBRE ?
#
# Une carte périmée qui se croit à jour est pire que pas de carte. Quatre
# ensembles portent une empreinte, et chacun ferme un angle mort :
#   - `historical` : les modules de la validation ;
#   - `closure`    : les modules de production RÉELLEMENT CHARGÉS pendant
#                    la session historique — observés, pas déduits d'un AST
#                    qui ne voit pas les imports dynamiques ;
#   - `data`       : les FICHIERS d'archive réellement touchés, avec leur
#                    empreinte. Le manifeste ne portait qu'un préfixe,
#                    `data/hl/`, présenté comme une preuve : un préfixe ne
#                    bouge pas quand le contenu change ;
#   - `anchors`    : le hook d'audit et ce générateur eux-mêmes, sans quoi
#                    on pourrait affaiblir l'observation sans qu'aucune
#                    empreinte ne bouge.
python3 - "$MANIFEST" <<'PY' || full "manifeste illisible ou périmé"
import hashlib, json, os, sys
manifest = json.load(open(sys.argv[1], encoding="utf-8"))
for section in ("historical", "anchors", "closure", "files"):
    for relative, digest in manifest[section].items():
        if not os.path.isfile(relative):
            raise SystemExit(1)
        with open(relative, "rb") as handle:
            if hashlib.sha256(handle.read()).hexdigest() != digest:
                raise SystemExit(1)
# LES RÉPERTOIRES ÉNUMÉRÉS, par leur COMPOSITION. Un fichier ajouté dans
# `docs/machine/e2/` change ce que la validation historique observe sans
# qu'aucun contenu n'ait bougé : une empreinte de contenu ne le verrait pas.
for relative, digest in manifest["dirs"].items():
    if not os.path.isdir(relative):
        raise SystemExit(1)
    bruit = set(manifest["dir_noise"])
    noms = "\n".join(sorted(n for n in os.listdir(relative)
                            if n not in bruit))
    if hashlib.sha256(noms.encode("utf-8")).hexdigest() != digest:
        raise SystemExit(1)
for relative in manifest["whitelist"]:
    if not os.path.isfile(relative) or relative.endswith("/"):
        raise SystemExit(1)
PY

BASE=$(git merge-base refs/remotes/origin/main HEAD 2>/dev/null) \
    || full "aucune base de comparaison avec origin/main"

# `--no-renames` : un renommage doit ressortir comme une suppression PLUS
# une addition, deux statuts qui rendent `full`. Le laisser se replier en
# `R100` ferait passer pour un déplacement anodin un fichier qui n'a jamais
# été jugé sous son nouveau nom.
DIFF=$(git diff --no-renames --name-status "$BASE" HEAD 2>/dev/null) \
    || full "diff impossible"
[ -n "$DIFF" ] || full "diff vide — rien à juger, donc rien de connu"

BLANCHE=$(python3 -c 'import json,sys;print("\n".join(json.load(open(sys.argv[1],encoding="utf-8"))["whitelist"]))' "$MANIFEST")

while IFS=$'\t' read -r status path _rest; do
    [ -n "$status" ] || continue
    # SEULE UNE MODIFICATION PEUT ÊTRE ÉCONOMISÉE. Une addition porte un
    # contenu que personne n'a lu, une suppression retire un fichier que la
    # liste croit encore là, un changement de type n'est pas une édition.
    case "$status" in
        M) ;;
        *) full "statut $status sur $path — seule une modification peut être économisée" ;;
    esac
    printf '%s\n' "$BLANCHE" | grep -Fxq -- "$path" \
        || full "$path n'est pas dans la liste blanche"
done <<< "$DIFF"

printf 'scope=normal\n'
