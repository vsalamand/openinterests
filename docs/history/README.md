# Histoire : la recherche d'edge et Machine

Rien ici ne décrit l'app actuelle ni ne fonde une décision. Ce qui fait foi :
[`../README.md`](../README.md) §1.

Ce dossier range les documents de la recherche d'edge (2026-08 → 2026-09-24,
expériences 1 à 3 closes) et de **Machine**, son exécuteur, l'ancien produit.
Ils ont quitté la racine de `docs/` et ne sont plus gelés le 2026-11-09
(décision Vincent) : aucune empreinte, aucune exclusion de merge ; Git garde
chaque version.

| Chemin | Contenu |
|---|---|
| `ROADMAP-V5.2.md`, `ROADMAP-V5.md`, `ROADMAP-V5.1.md`, `GUIDE.md` | La spécification de recherche, ses deux premiers jets, son guide de lecture |
| `EXPERIMENT-2-PROPOSAL.md`, `EXPERIMENT-3-M1-PROTOCOL.md`, `EXPERIMENT-3-CANDIDATE.md` | Les protocoles d'expérience et le candidat M1-C1 |
| `PREREGISTRATIONS.jsonl` | Le registre des pré-enregistrements |
| `v5/` | Verdicts, budget de regards, recensements, revues adverses ; `v5/FREEZE.json` garde les empreintes telles qu'elles étaient |
| `MACHINE-V2.md` | La conception de Machine, journal des révisions en tête |

Le code de recherche (`research/exp1/`, `research/prereg.py`) et la voie
historique de la CI lisent ces fichiers à ce chemin. Les documents cités ici
sous leur ancien chemin `docs/<nom>` sont les mêmes fichiers.
