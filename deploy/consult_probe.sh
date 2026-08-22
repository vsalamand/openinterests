#!/bin/bash
# Le canal de consultation, v3 — un avis rendu laisse une PREUVE.
#
# usage : consult_probe.sh <doc.md> <marqueur-de-version> [lens]
#
# Trois constats du gate QA (2026-08-16, BLOCK) ont produit cette
# version, et chacun a sa réponse ici :
#
# [Q1] La v2 effaçait la sortie brute (`rm -f $OUT`) : rien ne reliait
#      durablement le fichier -answers.md persisté à une exécution
#      réelle. La v3 CONSERVE la sortie dans data/consult/, datée, et
#      imprime son sha256 — le fichier -answers.md cite ce hash.
#      data/ est non suivi par git : il SURVIT aux hard-reset des
#      runners et des canaux de marqueur.
# [Q5] Le contrôle de substance était un motif de texte (compter les
#      "## ", chercher une phrase littérale) — une sortie fabriquée de
#      deux titres vides passait. La v3 exige un CONTENU minimal par
#      voix (300 caractères), vérifié en python, testé par exécution
#      (tests/test_consult_probe.py, cas plein ET cas creux).
# [Q4] Le reset destructeur tournait sans que la jetabilité du clone
#      soit écrite nulle part. Elle l'est ici : le clone de déploiement
#      n'a AUCUN état local significatif hors data/ (non suivi, donc
#      hors de portée du reset) — le reset n'écrase que des fichiers
#      suivis, que le prochain run aurait resynchronisés de toute
#      façon. Les tests le contournent avec OI_CONSULT_NOSYNC=1.
#
# Défaut trouvé en production (2026-08-16, premier tir réel du canal) :
# ce script, seul parmi tous les runners (run-daily.sh, run-qa.sh,
# panel.yml, preview.yml…), ne chargeait jamais .env. `probe.yml` SSHe
# une commande unique, sans shell de login — ANTHROPIC_API_KEY et les
# autres clés vendeur n'existaient donc jamais dans l'environnement de
# `analysis/consult.py`. `reviewers()` (analysis/panel.py) rendait une
# liste vide, `consult.py` répondait "0/0 voices answered" en une
# fraction de seconde (aucun appel réseau tenté), et le contrôle de
# substance [Q5] bloquait — pour la bonne raison de fond (aucun avis
# rendu) mais le mauvais diagnostic (clés absentes, pas un siège muet).
set -u
D="${1:?usage: consult_probe.sh <doc.md> <marqueur> [lens]}"
MARKER="${2:?marqueur de version requis}"
LENS="${3:-comex}"

if [ -f .env ]; then set -a; . ./.env; set +a; fi

if [ "${OI_CONSULT_NOSYNC:-}" != "1" ]; then
  flock -w 900 /tmp/oi-tree.lock sh -c \
    "git fetch --quiet origin main && git reset --hard --quiet origin/main" \
    || { echo "ABORT: arbre non synchronise"; exit 1; }
  echo "=== head effectif: $(git rev-parse --short HEAD) ==="
fi
[ -f "$D" ] || { echo "EN ATTENTE: $D absent"; exit 1; }
grep -q "$MARKER" "$D" \
  || { echo "ABORT: mauvaise version du document (marqueur absent)"; exit 1; }
echo "=== contexte soumis: $(wc -l < "$D") lignes, sha256 $(sha256sum "$D" | cut -c1-16) ==="

mkdir -p data/consult
OUT="data/consult/$(basename "$D" .md)-$(date -u +%Y%m%dT%H%M%SZ).out"
CMD="${CONSULT_CMD:-env PYTHONPATH=src ./.venv/bin/python analysis/consult.py}"
set -o pipefail
timeout "${OI_CONSULT_TIMEOUT:-540}" $CMD --context "$D" --lens "$LENS" \
  2>&1 | tee "$OUT"
RC=$?
set +o pipefail
if [ "$RC" -ne 0 ]; then
  echo "!! LE SIEGE N'A PAS REPONDU (exit $RC) — aucun avis rendu."
  exit "$RC"
fi

if ! python3 - "$OUT" <<'PY'
import re
import sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
if "voices answered" not in text:
    print("!! SORTIE SANS SUBSTANCE : pas de bilan 'voices answered'")
    sys.exit(1)
# UNE TETE DE VOIX EST `## <vendeur>` — un jeton minuscule SEUL sur sa
# ligne, la forme exacte que consult.py emet (`out(f"\n## {label}\n")`).
# Decouper sur n'importe quel `^## ` a fait sortir en erreur un round
# COMPLET (2026-08-21, 4/4 voix) : ChatGPT avait structure sa reponse
# en sous-sections `## CEO`, `## CPO`... malgre la consigne de forme,
# et chaque sous-section comptait comme une « voix » de moins de 300
# caracteres. La consigne du prompt reste (defense declarative) ; le
# decoupage n'en depend plus (defense structurelle).
parts = re.split(r"^## (?=[a-z][a-z0-9_-]*[ \t]*$)", text, flags=re.M)[1:]
if len(parts) < 2:
    print(f"!! SORTIE SANS SUBSTANCE : {len(parts)} section(s) de voix")
    sys.exit(1)
thin = [(p.splitlines() or ["?"])[0][:24] for p in parts
        if len(p.strip()) < 300]
if thin:
    print(f"!! VOIX SANS SUBSTANCE (<300 caracteres) : {thin}")
    sys.exit(1)
print(f"substance: {len(parts)} voix, {len(text)} caracteres")
PY
then
  exit 1
fi
echo "=== avis rendu, exit 0 ; trace conservee: $OUT" \
     "sha256 $(sha256sum "$OUT" | cut -c1-16) ==="
