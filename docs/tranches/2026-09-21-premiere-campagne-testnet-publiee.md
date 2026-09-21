---
resultat_executable: Les artefacts de la première campagne de sonde testnet (run `testnet-l3-20260921`, tentative-1, verdict BLOCK) sont committés sous `data/probe/`, octet pour octet identiques à ceux que le VPS d'exécution a écrits, et le pilotage dit ce résultat et la décision qui en découle.
source_autoritative: docs/machine/PLAN-EXECUTION-EXTERNE.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 3
base_integree: c4aaa9964d0be5513669d2d0f9f08608477341e2
fichiers_declares: 8
---

# Tranche — La première campagne testnet est publiée

*Publication de données et mise à jour minimale du pilotage, après le
checkpoint de Vincent du 2026-09-21. Aucun code. Huit fichiers, marge de
quatre ; zéro ligne de production.*

**Capital directement financé : aucun** (testnet). **Impact maximal
plausible : non monétaire** — une mesure d'exchange perdue ou altérée, donc
une décision prise sur un résultat que personne ne peut relire.

## Incertitude décisionnelle réduite

**Qu'a répondu Hyperliquid testnet à la première campagne, et pourquoi
s'est-elle arrêtée ?** C1-repos est établi (un `Alo` observé ouvert, annulé,
relu `canceled`, zéro fill) ; puis BLOCK : la lecture de rapprochement rend
tout l'historique des fills du compte, dont cinq fills ETH du 2026-09-12
qu'aucune intention ne porte, et ETH devient indéterminé. La décision
suivante — compte d'essai sans historique, ou rouvrir la conception du
rapprochement — appartient à Vincent et se prend sur ces fichiers.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : la première
réponse réelle de l'exchange est conservée à l'identique et relisible,
plutôt que de vivre dans un terminal.

## Chemin nominal

1. `data/probe/testnet/testnet-l3-20260921/tentative-1/` : les cinq fichiers
   écrits par le runner (`transcript.jsonl`, `journal.jsonl`, `report.json`,
   `verdict.json`, `durability-probe`), copiés du VPS, empreintes vérifiées
   avant le nettoyage du VPS (plan §4.2, §4.7).
2. `docs/PILOTAGE.md` : §2 (aucun ordre mainnet, la sonde testnet n'est pas
   passée), §4 A (résultat de la première campagne, prochaine décision,
   dettes du chemin d'exécution), métrique (décision testée le 2026-09-21).

## Chemin d'erreur

Aucune branche : des données et un document, pas un programme.

## Interruption

Sans objet : rien ne s'exécute.

## Reprise

Sans objet.

## Surfaces jumelles

- **Documents actifs modifiés** : `docs/PILOTAGE.md` §2 et §4, nommé ici.
- `report.json` et `verdict.json` disent le même verdict ; ils sont écrits
  par le runner, jamais retouchés.
- **Non touché** : tout le code, le plan externe (ses dettes §4.1 sont
  nommées au pilotage, corrigées plus tard), les fichiers gelés.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : sans ces fichiers dans le dépôt, la décision qui suit le
BLOCK se prendrait sur une copie locale éphémère.

**Dette nommée** (au pilotage, §4 A) : le plan §4.1 installe le projet en
non éditable, ce qui empêche `identity` de trouver les épingles ; le VPS ne
clone pas le dépôt privé ; les secrets GitHub génériques `HL_AGENT_KEY` /
`HL_ACCOUNT_ADDRESS` ne nomment pas leur réseau. Checkpoint de fermeture :
avant la campagne suivante.

## Tests d'effet attendus

Les empreintes ci-dessous tombent si un octet des artefacts change.

## Règle d'arrêt

L'unité s'abandonne si publier exigeait de toucher le code, le plan
externe, un fichier gelé, ou de retoucher un artefact écrit par le runner.

## Garanties et preuves

### Les artefacts sont ceux que le VPS a écrits
- artefact: `data/probe/testnet/testnet-l3-20260921/tentative-1/transcript.jsonl`
- commande: `shasum -a 256 data/probe/testnet/testnet-l3-20260921/tentative-1/transcript.jsonl data/probe/testnet/testnet-l3-20260921/tentative-1/journal.jsonl data/probe/testnet/testnet-l3-20260921/tentative-1/report.json data/probe/testnet/testnet-l3-20260921/tentative-1/verdict.json data/probe/testnet/testnet-l3-20260921/tentative-1/durability-probe`
- attendu: `transcript.jsonl` b52eb0461714dc5b35003e2d5e3b0b27d3c2ef0d8b26c493ccf333da4904ed00 · `journal.jsonl` fd9336f05d220c67160c85f74bc4e314573a97f5f1f7a18eeef6725a38f31bd4 · `report.json` 335fe4f78222a7ec5809003cbf68a3759780b7891285865f6b53b60b1fed63e3 · `verdict.json` 1b255a0da33624e48264cf8083cbd49148af90969ef92d598874a1829bb584ab · `durability-probe` 342db4f46a1f457ce336ba64789f81a54c95e44bbc8e6f54275f3568da0d84a7
- exécution: machine de développement
- fichiers: `data/probe/testnet/testnet-l3-20260921/tentative-1/transcript.jsonl`, `data/probe/testnet/testnet-l3-20260921/tentative-1/report.json`
- autorité: Vincent

### Le verdict publié est BLOCK, un fait établi sur neuf
- artefact: `data/probe/testnet/testnet-l3-20260921/tentative-1/report.json`
- commande: `python3 -c "import json;r=json.load(open('data/probe/testnet/testnet-l3-20260921/tentative-1/report.json'));print(r['verdict'],sorted(r['facts'].values()).count('established'))"`
- attendu: `BLOCK 1`
- exécution: machine de développement
- fichiers: `data/probe/testnet/testnet-l3-20260921/tentative-1/report.json`
- autorité: Vincent

### Le pilotage porte le résultat et la décision suivante
- scénario: §4 A
- commande: `grep -c 'Première campagne, 2026-09-21 — BLOCK' docs/PILOTAGE.md`
- attendu: `1`
- exécution: machine de développement
- fichiers: `docs/PILOTAGE.md`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
