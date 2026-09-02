"""LE PRÉ-ENREGISTREMENT — la date d'inscription EST la coupure train/test.

PHASE 2 du plan (docs/PLAN-FINIR.md), demandée par le siège Risk dans les
quatre voix du comex du 2026-08-15, et par le CPO pour son point (iii).

CE QUE RISK A DIT, ET POURQUOI ÇA OBLIGE À UN MÉCANISME
--------------------------------------------------------
> *« Dériver à la lecture est légitime SI le seuil testé est
> pré-enregistré. Reparamétrage interdit = choisir le seuil APRÈS avoir
> vu les R par seuil, puis le présenter comme test. Distinction
> formelle : horodatage + registry immuable (seuil, population,
> exclusions, métriques). »* — ChatGPT

Et, sur la sonde du 2026-08-15 : *« la sonde grille effectivement
l'échantillon — tout seuil candidat issu d'elle doit être pré-enregistré
et jugé uniquement sur cartes FUTURES, hors échantillon. »* — Claude

Une règle écrite dans un document ne tient pas : elle demande à
quelqu'un de se souvenir, six semaines plus tard, de quelles données
étaient déjà vues. Ce module la rend STRUCTURELLE.

LE MÉCANISME, EN UNE PHRASE
---------------------------
**L'horodatage d'inscription est la coupure temporelle.** Une hypothèse
inscrite aujourd'hui n'est évaluable que sur les cartes créées APRÈS
aujourd'hui — `evaluate` filtre lui-même, et il n'y a donc aucun moment
où quelqu'un peut « oublier » d'exclure l'échantillon déjà vu. Le point
(iii) du CPO (séparation train/test temporelle) tombe du même
mécanisme, sans qu'on ait à le gérer à part.

CE QUE L'IMMUABILITÉ SIGNIFIE ICI
---------------------------------
Le fichier est en APPEND SEUL et chaque entrée porte l'empreinte de son
contenu. Modifier une hypothèse après coup — déplacer un seuil, élargir
une population, retirer une exclusion — casse l'empreinte, et
`load` le signale au lieu de le taire. Ce n'est pas de la cryptographie
sérieuse : c'est un garde contre l'édition distraite, qui est le mode de
défaillance réel.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

#: Les champs qu'une hypothèse porte OBLIGATOIREMENT. Chacun répond à une
#: question que Risk pose : quoi (`hypothesis`), sur quel seuil
#: (`threshold`), sur qui (`population`), moins qui (`exclusions`),
#: mesuré comment (`metric`), et à partir de quand (`ts`).
REQUIRED = ("name", "hypothesis", "threshold", "population", "exclusions",
            "metric", "ts")

#: Le n minimal avant qu'une évaluation ait le droit de s'appeler une
#: lecture. Le même plancher que la chaîne : en dessous, on rend le
#: chiffre ET on dit que ce n'en est pas une.
MIN_N = 8


def _digest(entry: dict) -> str:
    payload = json.dumps({k: entry[k] for k in sorted(entry)
                          if k != "sha"}, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


#: Le `kind` d'une RÈGLE CANDIDATE — une hypothèse qui, si elle tient,
#: motiverait un changement de la règle de sélection VIVE. Distincte
#: d'une simple lecture : c'est sur elle seule que porte le verrou « un
#: seul candidat actif à la fois » du comex du 2026-08-16 (4/4).
CANDIDATE = "candidate_rule"

#: LA FILIATION DE §5bis, champ par champ. MACHINE-V2 R3 §5bis.8 exige que
#: « ligne prereg et ligne registre portent le nom et le `sha_bundle` du
#: legacy, le hash de règle commun, et le commit épinglé du code de règle ».
#: Trois sur quatre ne sont pas une filiation auditable : c'est une
#: filiation qu'il faut croire, et le mot du protocole est « auditable ».
DERIVED_FROM_FIELDS = ("candidate", "sha_bundle_legacy", "sha_rule", "commit")


def filiation_shape_problems(derived_from, owner: "str | None" = None) -> list:
    """Ce qui cloche dans la FORME d'une filiation (vide = propre).

    LA MÊME FONCTION POUR LES DEUX AUDITEURS. §5bis.8 fait porter la même
    filiation à la ligne prereg ET à la ligne registre
    (`machine/registry.py`), et deux vérifications écrites séparément
    finissent par diverger — une filiation passerait l'un et échouerait
    l'autre, ce qui est la manière la plus discrète de rendre une source
    invalide après l'avoir écrite. La forme se juge ici, une fois ; chaque
    auditeur ajoute ensuite ce que son fichier seul peut vérifier.
    """
    if not isinstance(derived_from, dict):
        return [f"derived_from doit être un objet portant "
                f"{', '.join(DERIVED_FROM_FIELDS)}, pas {derived_from!r} — "
                "une filiation en prose se lit, elle ne s'audite pas"]
    problems = []
    missing = [k for k in DERIVED_FROM_FIELDS
               if derived_from.get(k) in (None, "")]
    if missing:
        problems.append(
            f"filiation §5bis.8 incomplète — manque : {', '.join(missing)} ; "
            "le protocole exige le nom et le `sha_bundle` du legacy, le "
            "hash de règle commun et le commit épinglé du code de règle : "
            "trois sur quatre est une filiation qu'il faut croire")
    extra = [k for k in derived_from if k not in DERIVED_FROM_FIELDS]
    if extra:
        problems.append(
            f"champs inconnus dans derived_from : {extra} — la filiation "
            "est une liste fermée (§5bis.8)")
    if owner is not None and derived_from.get("candidate") == owner:
        problems.append(
            f"filiation circulaire : {owner!r} se déclare dérivé de "
            "lui-même — un candidat sans ancêtre réel, avec l'apparence "
            "qui achèterait l'exemption §5bis")
    return problems


def open_candidates(entries: list) -> list:
    """Toutes les règles candidates OUVERTES, dans l'ordre du fichier.

    Une candidate est ouverte tant qu'aucune entrée POSTÉRIEURE ne la
    ferme (`closes: <nom>`). La fermeture est une ligne de plus dans un
    journal en append seul, jamais une édition : le registre garde la
    trace de ce qui a été tenté ET de ce qui a été conclu, ce qui est
    précisément ce qu'un registre effaçable ne prouve plus.

    PLURIEL DEPUIS MACHINE-V2 R3. Le verrou du comex (2026-08-16) n'a
    jamais admis qu'une seule ouverte, et pendant un an c'était vrai.
    §5bis.11 rend l'état à deux LÉGITIME et même obligatoire : « le legacy
    continue intact » pendant que le migré vit. Une fonction qui rend « la »
    candidate active devait donc en choisir une, et choisissait la première
    — c'est-à-dire le legacy, y compris quand l'appelant parlait du migré.
    """
    closed = {e.get("closes") for e in entries if e.get("closes")}
    return [e for e in entries
            if e.get("kind") == CANDIDATE and e.get("name") not in closed]


def active_candidate(entries: list) -> "dict | None":
    """La PREMIÈRE règle candidate ouverte, ou None.

    LE VERROU DU COMEX (2026-08-16, invariant P3) : un seul candidat
    actif à la fois. Deux candidats en vol sur la même population et
    l'attribution est perdue — on saurait que quelque chose a bougé,
    jamais lequel des deux l'a fait.

    Conservée telle quelle pour les appelants qui veulent une candidate à
    nommer dans un message. Toute DÉCISION passe par `open_candidates` :
    depuis §5bis l'ensemble peut avoir deux éléments, et décider sur le
    premier serait décider sur le legacy en croyant parler du migré.
    """
    opened = open_candidates(entries)
    return opened[0] if opened else None


def migrations_of(entries: list, legacy: str) -> list:
    """Les ré-instanciations déjà inscrites pour ce candidat legacy.

    Compte les LIGNES, jamais les vivantes : §5bis dit « UNE SEULE FOIS »
    et §5bis.10 « aucune troisième ré-instanciation ». Si un migré tué
    libérait l'occasion, un KILL en S2 deviendrait un droit de rejouer —
    exactement ce que §S2.10 refuse déjà au niveau du programme.
    """
    return [e for e in entries
            if isinstance(e.get("derived_from"), dict)
            and e["derived_from"].get("candidate") == legacy]


def _check_filiation(entries: list, derived_from, owner: str) -> dict:
    """La clause §5bis, rendue structurelle. Refuse, ou rend le legacy.

    §5bis corrige une ERREUR DE CLASSIFICATION du throttle : ré-instancier
    à l'identique une règle déjà gelée n'ajoute aucune hypothèse, donc ne
    consomme pas le quota mensuel. Une exemption de frein
    anti-multiple-testing est exactement ce qu'une hypothèse neuve a
    intérêt à porter comme déguisement — ce qui suit vérifie donc chaque
    condition testable ICI, dans le fichier lui-même, plutôt que de faire
    confiance à la ligne qu'on est en train d'écrire.

    Ce qui N'EST PAS vérifiable ici, et qui est donc dit plutôt que tu :
    l'identité stricte des règles, paramètres, features et sizing
    (§5bis.1-3) vit dans le code de la règle et son hash ; l'absence de
    regard forward (§5bis.5) vit dans `docs/v5/LOOKS.jsonl` ; l'interdit
    de fenêtre (§5bis.7) vit dans `DATA-EPOCHS.md` et dans l'allowlist du
    driver S2. Chacune a son gardien ; aucune n'est présumée par celui-ci.
    """
    shape = filiation_shape_problems(derived_from, owner)
    if shape:
        raise ValueError(" ; ".join(shape))

    legacy_name = derived_from["candidate"]
    legacy = next((e for e in entries if e.get("name") == legacy_name), None)
    if legacy is None or legacy.get("kind") != CANDIDATE:
        raise ValueError(
            f"« {legacy_name} » n'est pas une règle candidate inscrite dans "
            "ce registre — une filiation qui ne pointe sur rien n'est pas "
            "auditable, elle affirme un ancêtre")
    if legacy.get("derived_from"):
        # §5bis.10 : « tout candidat dérivé d'un candidat migré est un
        # candidat V2 ORDINAIRE : throttle plein ». Une chaîne de
        # filiations ferait du throttle une formalité.
        raise ValueError(
            f"« {legacy_name} » est lui-même une ré-instanciation §5bis — "
            "un candidat dérivé d'un migré est un candidat V2 ORDINAIRE, "
            "throttle plein (§5bis.10). Aucune chaîne de filiations")
    if legacy_name not in {e.get("name") for e in open_candidates(entries)}:
        # §5bis exige un legacy VIVANT. Une fermeture EST un verdict rendu.
        raise ValueError(
            f"« {legacy_name} » est CLOS — §5bis ne migre qu'un candidat "
            "vivant sous son protocole propre (aucun verdict KILL / "
            "INDÉTERMINÉ). Migrer après un verdict ressusciterait une "
            "preuve close")
    already = migrations_of(entries, legacy_name)
    if already:
        raise ValueError(
            f"« {legacy_name} » a déjà été ré-instancié par "
            f"« {already[0].get('name')} » — §5bis n'en autorise QU'UNE, "
            "vivante ou tuée (§5bis.10 : aucune troisième "
            "ré-instanciation)")
    return legacy


def close_candidate(path, *, name: str, verdict: str, ts: str) -> dict:
    """Ferme une règle candidate — et libère le verrou pour la suivante."""
    path = Path(path)
    entries = load(path)
    opened = [e.get("name") for e in open_candidates(entries)]
    if name not in opened:
        raise ValueError(
            f"« {name} » n'est pas une candidate ouverte — "
            f"ouvertes : {', '.join(opened) if opened else 'aucune'}")
    entry = {"closes": name, "verdict": verdict, "ts": ts}
    entry["sha"] = _digest(entry)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def register(path, *, name: str, hypothesis: str, threshold, population: str,
             exclusions: str, metric: str, ts: str,
             exploratory: bool = False, fixed_by: "str | None" = None,
             kind: "str | None" = None, axes: "dict | None" = None,
             derived_from: "dict | None" = None) -> dict:
    """Inscrit une hypothèse et la rend. Refuse d'écraser un nom existant.

    `exploratory=True` inscrit une lecture qui NE DÉCIDE RIEN — la sonde
    du 2026-08-15 en est une. L'inscrire quand même a un but précis :
    dire quelles données sont désormais BRÛLÉES pour un usage
    confirmatoire, ce que personne ne retrouverait autrement.

    `kind=CANDIDATE` inscrit une RÈGLE CANDIDATE, et déclenche alors le
    verrou du comex : l'inscription est REFUSÉE tant qu'une autre
    candidate est ouverte. `axes` devient obligatoire — le signe ATTENDU
    par axe, figé maintenant, sans quoi « la règle a marché » se
    raconterait après coup dans le sens qui arrange (l'invariant P3
    demande explicitement axes, signe attendu par axe, forme et date de
    coupure ; `ts` est la coupure, la forme vit dans `hypothesis`).

    L'enforcement arrive AVEC la première candidate et pas avant, comme
    le comex l'a demandé : un verrou construit spéculativement se serait
    révélé faux au premier usage réel.

    `derived_from` inscrit une RÉ-INSTANCIATION LEGACY au sens de
    MACHINE-V2 R3 §5bis, et c'est la SEULE chose qui fasse céder le verrou
    — une fois par candidat legacy, jamais en chaîne. Voir
    `_check_filiation` : la clause est une correction de classification du
    throttle, pas une porte ; le vérifier ailleurs que dans le code qui
    écrit la ligne reviendrait à redemander à quelqu'un de s'en souvenir,
    ce que ce module tout entier existe pour éviter.
    """
    path = Path(path)
    entries = load(path)
    if derived_from is not None and kind != CANDIDATE:
        # Une filiation portée par une lecture ordinaire n'est vérifiée
        # par rien et ne dispense de rien : elle ne pourrait que tromper
        # un lecteur du registre.
        raise ValueError(
            "`derived_from` n'a de sens que sur une règle candidate "
            f"(kind={CANDIDATE!r}) : c'est la clause §5bis de MACHINE-V2, "
            "pas une annotation libre")
    if kind == CANDIDATE:
        opened = open_candidates(entries)
        if derived_from is not None:
            _check_filiation(entries, derived_from, name)
        elif opened:
            raise ValueError(
                f"« {opened[0].get('name')} » est déjà la règle candidate "
                "active — un seul candidat à la fois (verrou du comex "
                "2026-08-16). La fermer d'abord (close_candidate), ou "
                "inscrire une ré-instanciation legacy §5bis conforme "
                "(`derived_from`).")
        if not axes:
            raise ValueError(
                "une règle candidate doit déclarer `axes` : le signe "
                "ATTENDU par axe, figé avant de regarder")
    if any(e.get("name") == name for e in entries):
        raise ValueError(
            f"« {name} » est déjà inscrit : une hypothèse pré-enregistrée "
            "ne se modifie pas, elle se remplace par une NOUVELLE entrée "
            "sous un autre nom — sinon l'horodatage ne veut plus rien dire")
    # `ts` EST LE MOMENT OÙ LA RÈGLE A ÉTÉ FIGÉE, pas celui où on écrit
    # la ligne. La différence est tout : une règle figée dans le code
    # avant qu'aucune donnée n'existe EST pré-enregistrée, et attendre
    # de nouvelles cartes pour la juger jetterait des données valides
    # sans rien protéger.
    #
    # `fixed_by` est ce qui rend la date VÉRIFIABLE plutôt que déclarée :
    # le sha du commit qui a figé le seuil. Une date qu'on s'attribue
    # soi-même ne vaut rien ; une date ancrée dans l'historique git se
    # contrôle en une commande.
    entry = {"name": name, "hypothesis": hypothesis, "threshold": threshold,
             "population": population, "exclusions": exclusions,
             "metric": metric, "ts": ts, "exploratory": bool(exploratory)}
    if fixed_by:
        entry["fixed_by"] = fixed_by
    if kind:
        entry["kind"] = kind
    if axes:
        entry["axes"] = axes
    if derived_from:
        entry["derived_from"] = dict(derived_from)
    missing = [k for k in REQUIRED if entry.get(k) in (None, "")]
    if missing:
        raise ValueError(f"champs manquants : {', '.join(missing)}")
    entry["sha"] = _digest(entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def load(path) -> list:
    """Les entrées, chacune avec `tampered: True` si son empreinte ne
    correspond plus. Une entrée éditée après coup n'est pas supprimée en
    silence — elle est rendue avec son drapeau, parce qu'un registre qui
    cache ses propres altérations est pire qu'aucun registre."""
    path = Path(path)
    if not path.exists():
        return []
    out = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        e["tampered"] = e.get("sha") != _digest(e)
        out.append(e)
    return out


def eligible(entry: dict, rows: list) -> list:
    """Les lignes qu'une hypothèse a le DROIT de voir : celles créées
    après son inscription.

    C'est ici que la garantie vit. Elle n'est pas dans un document, elle
    n'est pas dans la mémoire de quelqu'un : le filtre est appliqué par
    la fonction qui évalue, donc il ne peut pas être oublié.
    """
    cut = entry.get("ts") or ""
    return [r for r in rows if str(r.get("created_at") or "") > cut]


def evaluate(entry: dict, rows: list, *, split) -> dict:
    """{n, n_hi, n_lo, mean_hi, mean_lo, lift, is_reading, why}.

    `split(row, threshold) -> bool` décide de quel côté du seuil une
    ligne tombe. Injecté plutôt que codé ici : le registre ne connaît
    pas la sémantique des hypothèses qu'il garde, et prétendre le
    contraire le rendrait faux dès la deuxième.
    """
    seen = eligible(entry, rows)
    hi = [r["r"] for r in seen if r.get("r") is not None
          and split(r, entry["threshold"])]
    lo = [r["r"] for r in seen if r.get("r") is not None
          and not split(r, entry["threshold"])]
    out = {"n": len(hi) + len(lo), "n_hi": len(hi), "n_lo": len(lo),
           "mean_hi": (sum(hi) / len(hi)) if hi else None,
           "mean_lo": (sum(lo) / len(lo)) if lo else None,
           "excluded_before_registration": len(rows) - len(seen)}
    out["lift"] = (None if out["mean_hi"] is None or out["mean_lo"] is None
                   else out["mean_hi"] - out["mean_lo"])
    enough = len(hi) >= MIN_N and len(lo) >= MIN_N
    out["is_reading"] = bool(enough and not entry.get("exploratory"))
    if entry.get("exploratory"):
        out["why"] = ("inscrite EXPLORATOIRE : ce chiffre ne décide rien, "
                      "il dit quelles données sont brûlées")
    elif not enough:
        out["why"] = (f"sous le plancher ({len(hi)}/{len(lo)} contre "
                      f"{MIN_N} par côté) — un chiffre, pas une lecture")
    else:
        out["why"] = f"lecture valide sur {out['n']} cartes hors échantillon"
    return out
