#!/usr/bin/env bash
# LA DÉCISION « CE COMMIT DEMANDE-T-IL LE CONTRÔLE QUALITÉ ? » — CALCULÉE.
#
# Elle était lue dans la charge utile de l'événement :
#   contains(github.event.head_commit.modified, 'deploy/.qa')
# Or le payload `push` exposé à GitHub Actions NE PORTE PAS `added`,
# `removed` ni `modified`. La condition était donc toujours fausse, et le
# contrôle n'a jamais démarré sur un commit qui modifiait bien le marqueur.
#
# La leçon dépasse le champ manquant : un filtre `paths:` de déclencheur est
# calculé par GitHub, côté serveur, sur tout le push ; une lecture du
# `head_commit` ne l'est pas. Les échanger n'était pas une équivalence.
# Ici, la décision se calcule sur les OBJETS git réels, après le checkout.
#
# LA RÈGLE QUI GOUVERNE TOUT LE RESTE : aucun cas indécidable ne devient
# `false`. Un `false` est une décision — « ce commit ne demande pas de
# contrôle ». Le rendre quand on ne SAIT pas — parent absent, objet
# illisible, arbre superficiel — ferait passer une ignorance pour une
# réponse, et une livraison passerait sans verdict sans que rien ne le dise.
# L'ignorance sort en erreur, stdout vide.
set -euo pipefail

# LE CHEMIN EST ÉCRIT ICI, et nulle part ailleurs. Ni variable
# d'environnement, ni paramètre : un chemin injectable ferait juger le
# contrôle sur un fichier que personne n'a déclaré.
MARKER='deploy/.qa'

refuse() {
    printf 'qa_marker: %s\n' "$*" >&2
    exit 2
}

git rev-parse --git-dir >/dev/null 2>&1 \
    || refuse "pas de dépôt git lisible ici — aucune décision possible"

head=$(git rev-parse --verify --quiet 'HEAD^{commit}') \
    || refuse "aucun commit de tête exploitable — « je n'ai pas pu regarder » n'est pas « rien n'a changé »"

# `rev-list --parents` rend « <tête> <parent1> [<parent2>…] ». Une seule
# valeur = pas de parent : commit racine, OU parent absent d'un arbre
# superficiel — git présente les deux de la même façon, et c'est
# exactement pourquoi il faut les distinguer avant de conclure.
parents=$(git rev-list --parents -n 1 "$head" | cut -d' ' -f2-) \
    || refuse "impossible de lire les parents de $head"

if [ "$parents" = "$head" ]; then
    if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
        refuse "arbre superficiel : le parent de $head n'est pas là, et un commit greffé est indiscernable d'un commit racine — comparer à l'arbre vide ferait paraître AJOUTÉ tout ce qui est présent"
    fi
    # Commit racine véritable : l'arbre vide est la seule comparaison
    # honnête, et le marqueur y est nécessairement une addition.
    base=$(git hash-object -t tree /dev/null)
else
    # Merge compris : le PREMIER parent est la branche sur laquelle on
    # livre. Comparer au second ferait paraître « ajouté » tout ce que la
    # branche fusionnée n'avait pas.
    base=${parents%% *}
    git cat-file -e "${base}^{commit}" 2>/dev/null \
        || refuse "le premier parent $base est annoncé mais absent des objets — décision impossible"
fi

status=$(git diff --no-renames --name-status "$base" "$head" -- "$MARKER") \
    || refuse "comparaison impossible entre $base et $head"

case "${status%%[[:space:]]*}" in
    A|M|T) printf 'qa_requested=true\n' ;;
    # Vide : le marqueur n'a pas bougé. `D` : il a été SUPPRIMÉ — une
    # suppression ne soumet rien à juger, et la traiter comme une
    # modification ferait tourner le contrôle sur le commit qui retire le
    # seul signal qui l'autorise.
    ''|D) printf 'qa_requested=false\n' ;;
    *) refuse "statut de comparaison inattendu pour $MARKER : ${status}" ;;
esac
