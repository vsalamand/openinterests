# Histoire

Rien ici ne décrit l'app actuelle ni ne fonde une décision. Ce qui fait foi :
[`../README.md`](../README.md) §1.

Ce dossier range tout ce que le produit actuel n'utilise plus (décision
Vincent, 2026-11-09) : la recherche d'edge (2026-08 → 2026-09-24, expériences
1 à 3 closes), **Machine**, son exécuteur et l'ancien produit, et les chantiers
abandonnés depuis. Rien n'y est gelé ni exclu du merge ; Git garde chaque
version.

| Chemin | Contenu |
|---|---|
| `ROADMAP-V5.2.md`, `ROADMAP-V5.md`, `ROADMAP-V5.1.md`, `GUIDE.md` | La spécification de recherche, ses deux premiers jets, son guide de lecture |
| `EXPERIMENT-2-PROPOSAL.md`, `EXPERIMENT-3-M1-PROTOCOL.md`, `EXPERIMENT-3-CANDIDATE.md` | Les protocoles d'expérience et le candidat M1-C1 |
| `PREREGISTRATIONS.jsonl` | Le registre des pré-enregistrements |
| `v5/` | Verdicts, budget de regards, recensements, revues adverses ; `v5/FREEZE.json` garde les empreintes telles qu'elles étaient |
| `MACHINE-V2.md` | La conception de Machine, journal des révisions en tête |
| `machine/` | Les preuves de Machine (canary, gate de capital, premier contact Testnet), sa tour de contrôle et ses registres, les diagnostics E2, la création conversationnelle abandonnée, le mandat Range Reclaim, les préparations de campagnes Testnet abandonnées |
| `tranches/` | Les briefs de livraison de Machine (2026-09-08 → 2026-09-21) |
| `reviews/` | Le bilan de la campagne Testnet du 2026-10-18 |

Le code qui lisait ces fichiers a quitté `main` le 2026-11-09 (tag
`code-before-cleanup-2026-11-09`) ; seuls le canary et l'outillage de
mutations relisent encore le protocole du canary Testnet. Un document cité ailleurs
sous son ancien chemin `docs/<nom>` est le même fichier, ici.
