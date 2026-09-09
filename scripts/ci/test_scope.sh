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

# LE CHEMIN EST RELATIF, ET C'EST CE QUI REND LA COMPARAISON POSSIBLE.
# `git diff --name-status` rend des chemins relatifs à la racine du dépôt ;
# une constante absolue ne matcherait jamais, et le garde qui refuse les
# livraisons touchant la carte ne se déclencherait jamais — en silence.
# Gardé par `test_a_delivery_touching_only_the_manifest_pays_the_full_suite`.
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

# L'INVERSION TIENT EN UN RETRAIT, ET C'EST LA MESURE QUI LE DIT.
#
# La règle était : « tout chemin du diff doit figurer dans une liste
# blanche de quatre entrées ». Tout le reste — une doc, un script de CI, un
# test sans rapport — payait onze minutes de validation historique.
#
# La règle devient : « aucun chemin du diff ne doit toucher ce que la
# validation historique observe ». Et cette condition-là était DÉJÀ tenue,
# au-dessus, par la vérification du manifeste : modifier un fichier de la
# clôture, d'une ancre ou de `files` fait diverger son empreinte ; ajouter
# ou retirer un fichier dans un répertoire énuméré fait diverger sa
# composition. Dans les deux cas, la carte ne décrit plus l'arbre et le
# décideur rend `full`.
#
# Écrire ici une seconde vérification de l'ensemble observé aurait produit
# du code qui RESSEMBLE à un garde sans en être un : mesuré par mutation,
# le retirer ne faisait tomber aucune scène. Il ne reste donc que ce qui
# décide vraiment — et chaque ligne ci-dessous fait tomber un test quand on
# la retire.
#
# `pyproject.toml` devient une ancre (`tests/conftest.py`) : pytest le lit
# AVANT que le hook d'observation démarre, donc il ne peut jamais entrer
# dans la carte par observation, et sans épinglage un changement de la
# configuration même de la suite rendrait `normal`.
while IFS=$'\t' read -r status path _rest; do
    [ -n "$status" ] || continue
    # SEULS UNE MODIFICATION ET UN AJOUT SONT ÉCONOMISABLES. Une
    # suppression retire un fichier que la carte croit encore là, un
    # renommage crée un nom que personne n'a jugé, un changement de type
    # n'est pas une édition : aucun n'est décidable sans supposer.
    case "$status" in
        M|A) ;;
        *) full "statut $status sur $path — seuls M et A sont économisables" ;;
    esac
    # LE MANIFESTE NE SE JUGE PAS LUI-MÊME. Régénéré dans la même
    # livraison, il redevient cohérent avec un arbre qui a changé : la
    # vérification d'empreintes passerait, et un fichier observé aurait
    # bougé sans que rien ne le dise.
    # `$MANIFEST` est RELATIF (voir sa définition en tête), comme les
    # chemins que `git diff --name-status` produit : la comparaison de
    # chaînes est donc exacte. Deux scènes le tiennent —
    # `test_a_delivery_touching_only_the_manifest_pays_the_full_suite` et
    # `test_a_regenerated_manifest_pays_the_full_suite`.
    if [ "$path" = "$MANIFEST" ]; then
        full "le manifeste lui-même est touché — la carte ne se juge pas"
    fi
done <<< "$DIFF"

printf 'scope=normal\n'
