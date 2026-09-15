#!/usr/bin/env bash
# QUELLE SUITE CE COMMIT DOIT-IL PAYER ?
#
# Le job de tests met une vingtaine de minutes, dont l'essentiel dans UNE
# validation historique qui rejoue l'archive réelle et le moteur. Une
# livraison qui ne touche pas ce dont elle dépend ne doit pas la payer.
#
# LA DÉCISION EST FAIL-CLOSED, ET LE SENS COMPTE. La seule réponse qui
# ÉCONOMISE est `normal`, et elle exige que TOUT soit connu. Se tromper vers
# `full` coûte des minutes ; se tromper vers `normal` laisse passer du code
# que personne n'a validé.
#
# CE QUI S'ÉCONOMISE EST LE COMPLÉMENT DE LA CARTE (mandat Vincent
# 2026-09-13). Une liste blanche de quatre fichiers faisait payer la suite
# complète à chaque brief ajouté sous `docs/tranches/` — donc à chaque
# livraison. `normal` exige désormais : une carte conforme, des additions
# et des modifications seulement, aucun des onze chemins toujours complets,
# et aucune addition qui change la composition d'une racine de découverte.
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
# Une carte périmée qui se croit à jour est pire que pas de carte. C'est ce
# contrôle qui TIENT le complément : un fichier observé qui bouge périme son
# empreinte, une addition dans un répertoire énuméré périme sa composition.
# Quatre ensembles portent une empreinte de contenu :
#   - `historical` : les modules de la validation ;
#   - `closure`    : les modules de production RÉELLEMENT CHARGÉS pendant
#                    la session historique — observés, pas déduits d'un AST
#                    qui ne voit pas les imports dynamiques ;
#   - `files`      : les fichiers du dépôt réellement ouverts. Le manifeste
#                    ne portait qu'un préfixe, `data/hl/`, présenté comme
#                    une preuve : un préfixe ne bouge pas quand le contenu
#                    change ;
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
# LES DÉCLARATIONS, par leur FORME. Des chemins exacts, jamais un
# répertoire ni un motif — mais PAS forcément présents : `uv.lock` n'existe
# pas sur `main`, et c'est son ajout qui compte. Une déclaration vide ne
# tiendrait rien : illisible.
# LES RÉPERTOIRES ÉNUMÉRÉS PAR LA MÉCANIQUE : des NOMS, sans empreinte.
# Absents, mal formés ou aussi empreints dans `dirs` : illisible.
mecaniques = manifest["mechanical_dirs"]
if not isinstance(mecaniques, list):
    raise SystemExit(1)
for entry in mecaniques:
    if not isinstance(entry, str) or not entry or "\n" in entry \
            or entry.endswith("/") or "*" in entry or entry in manifest["dirs"]:
        raise SystemExit(1)
for key in ("always_full", "discovery_roots"):
    entries = manifest[key]
    if not isinstance(entries, list) or not entries:
        raise SystemExit(1)
    for entry in entries:
        if not isinstance(entry, str) or not entry or "\n" in entry \
                or entry.endswith("/") or "*" in entry:
            raise SystemExit(1)
PY

BASE=$(git merge-base refs/remotes/origin/main HEAD 2>/dev/null) \
    || full "aucune base de comparaison avec origin/main"

# `--no-renames` : un renommage doit ressortir comme une suppression PLUS
# une addition. Le laisser se replier en `R100` ferait passer pour un
# déplacement anodin un fichier qui a disparu sous son ancien nom.
DIFF=$(git diff --no-renames --name-status "$BASE" HEAD 2>/dev/null) \
    || full "diff impossible"
[ -n "$DIFF" ] || full "diff vide — rien à juger, donc rien de connu"

TOUJOURS=$(python3 -c 'import json,sys;print("\n".join(json.load(open(sys.argv[1],encoding="utf-8"))["always_full"]))' "$MANIFEST") \
    || full "chemins toujours complets illisibles"
RACINES=$(python3 -c 'import json,sys;print("\n".join(json.load(open(sys.argv[1],encoding="utf-8"))["discovery_roots"]))' "$MANIFEST") \
    || full "racines de découverte illisibles"
MECANIQUES=$(python3 -c 'import json,sys;print("\n".join(json.load(open(sys.argv[1],encoding="utf-8"))["mechanical_dirs"]))' "$MANIFEST") \
    || full "répertoires énumérés mécaniquement illisibles"

while IFS=$'\t' read -r status path _rest; do
    [ -n "$status" ] || continue
    # UN CHEMIN CITÉ NE SE COMPARE PAS À CE QU'IL NOMME. git met entre
    # guillemets, avec des échappements, tout nom qui porte un caractère non
    # ASCII, une tabulation ou un guillemet. La liste blanche échouait fermée
    # sur ce cas ; le complément échouerait OUVERT — un nom cité ne tomberait
    # jamais sur une racine ni sur un chemin toujours complet.
    case "$path" in
        \"*) full "chemin cité par git : $path — il ne se compare pas à ce qu'il nomme" ;;
    esac
    # UNE MODIFICATION OU UNE ADDITION. Une suppression retire ce que la
    # validation lisait peut-être par son absence même, un changement de
    # type n'est pas une édition, et tout autre statut est inconnu.
    case "$status" in
        M|A) ;;
        *) full "statut $status sur $path — seules une modification ou une addition peuvent être économisées" ;;
    esac
    if printf '%s\n' "$TOUJOURS" | grep -Fxq -- "$path"; then
        full "$path est toujours complet"
    fi
    # UNE ADDITION QUI CHANGE LA COMPOSITION D'UNE RACINE DE DÉCOUVERTE.
    # L'entrée directement sous la racine doit déjà exister à la base : un
    # `conftest.py` neuf à la racine, un paquet `numpy/` neuf, un
    # `src/yaml/` neuf changent ce que la session découvre ; un brief sous
    # `docs/`, qui existe, non.
    if [ "$status" = "A" ]; then
        while IFS= read -r racine; do
            if [ "$racine" = "." ]; then
                entree=${path%%/*}
            else
                case "$path" in
                    "$racine"/*) reste=${path#"$racine"/}
                                 entree="$racine/${reste%%/*}" ;;
                    *) continue ;;
                esac
            fi
            git cat-file -e "$BASE:$entree" 2>/dev/null \
                || full "$path change la composition de la racine de découverte « $racine »"
        done <<< "$RACINES"
        # LES RÉPERTOIRES ÉNUMÉRÉS PAR L'IMPORT OU LA COLLECTE (arbitrage A,
        # 2026-09-15) : la carte les NOMME sans empreindre leur composition,
        # donc c'est ICI que leurs additions se jugent. Seul un module `.py`
        # qui n'est pas un `conftest.py` s'y ajoute sans payer : une
        # configuration de pytest, un conftest ou tout autre fichier changent
        # ce que la session découvre sans qu'aucune empreinte ne bouge.
        # ET L'ENTRÉE NEUVE DOIT ÊTRE LE FICHIER LUI-MÊME (constat QA du
        # 2026-09-15) : un sous-répertoire neuf peut porter un paquet qui
        # MASQUE un module du même nom — le chargeur préfère le paquet —, et
        # `exp1/data/__init__.py` remplacerait `exp1/data.py` de la clôture
        # sans qu'aucune empreinte ne bouge.
        while IFS= read -r mecanique; do
            [ -n "$mecanique" ] || continue
            case "$path" in
                "$mecanique"/*) reste=${path#"$mecanique"/}
                                entree="$mecanique/${reste%%/*}" ;;
                *) continue ;;
            esac
            git cat-file -e "$BASE:$entree" 2>/dev/null && continue
            if [ "$entree" != "$path" ]; then
                full "$path ouvre un sous-répertoire neuf « $entree » là où la session énumère « $mecanique » — un paquet neuf peut masquer un module"
            fi
            case "${path##*/}" in
                conftest.py) full "$path ajoute un conftest.py là où la session énumère « $mecanique »" ;;
                *.py) ;;
                *) full "$path n'est pas un module .py et change la composition de « $mecanique », énumérée par la session" ;;
            esac
        done <<< "$MECANIQUES"
    fi
done <<< "$DIFF"

printf 'scope=normal\n'
