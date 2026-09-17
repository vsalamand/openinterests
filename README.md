# OpenInterests

**Une machine de trading directionnel sur Hyperliquid, construite par
expériences pré-enregistrées sous protocole gelé.**

Pas un produit éditorial, pas un assistant, pas un dashboard : un bot qui
prend des positions directionnelles, et une méthode qui refuse de se mentir
sur la question de savoir s'il gagne de l'argent.

---

## L'idée en une image

```mermaid
flowchart LR
    HL["Hyperliquid<br/>API publique"] -->|"archive_hl.py<br/>quotidien"| ARCH[("data/hl/<br/>2,27 M bougies<br/>délistés inclus")]
    ARCH --> ENG["Moteur de recherche<br/>univers point-in-time<br/>résolution unique<br/>fill + stop pessimistes"]
    ENG --> EXP["Expérience<br/>pré-enregistrée<br/>et gelée"]
    EXP --> V{"Verdict"}
    V -->|GO| LIVE["Micro-live gelé<br/>puis portes de capital"]
    V -->|KILL| STOP["Arrêt.<br/>Un résultat négatif<br/>EST un résultat"]

    style ARCH fill:#1f2937,stroke:#4b5563,color:#f9fafb
    style V fill:#78350f,stroke:#b45309,color:#fef3c7
    style LIVE fill:#064e3b,stroke:#059669,color:#d1fae5
    style STOP fill:#7f1d1d,stroke:#dc2626,color:#fee2e2
```

**Le point non négociable :** l'archive tourne tous les jours parce que
Hyperliquid ne garde qu'une fenêtre glissante. **~1 060 bougies 4h meurent
définitivement par jour d'archivage manqué.** C'est la seule chose du projet
qui soit irréversible.

---

## Comment une expérience se déroule

Chaque expérience suit la même chaîne. Ce qui la rend honnête : **le nombre
de fois où l'on a le droit de regarder le résultat est fixé d'avance.**

```mermaid
flowchart TD
    P["Pré-enregistrement<br/>hypothèse + seuils + budget<br/>hashés AVANT de calculer"] --> C1

    C1["C1 · Recensement<br/>combien de signaux ?<br/>quel capital minimal ?<br/><b>ne touche jamais R</b>"] -->|"0 regard — gratuit"| C2
    C1 -.->|"trop peu de signaux"| PIV["PIVOT unique<br/>puis indéterminée"]

    C2["C2 · Écran d'élimination<br/>R_an > 0 et SR > 0,3 ?"] -->|"regard 1"| D
    C2 -.-> K1["<b>KILL K1</b><br/>aucune hypothèse<br/>ne passe l'écran"]

    D["D · Validité<br/>permutation<br/>invariance de préfixe"] -->|"hors budget"| E
    D -.-> FUITE["Fuite détectée<br/>retour au moteur"]

    E["E · Portefeuille<br/>gel, puis fenêtres<br/>jamais lues<br/>+ gate économique"] -->|"regard 2"| FGH
    E -.-> K2["<b>KILL K2</b><br/>dégradation<br/>ou économie non viable"]

    FGH["F/G/H · Exécuteur<br/>7 j testnet → 14 j shadow<br/>→ micro-live 90 j"] --> N3["N3 · Conviction<br/>uniquement sur<br/>holdout + forward"]

    style P fill:#1e3a5f,stroke:#3b82f6,color:#dbeafe
    style K1 fill:#7f1d1d,stroke:#dc2626,color:#fee2e2
    style K2 fill:#7f1d1d,stroke:#dc2626,color:#fee2e2
    style FUITE fill:#7f1d1d,stroke:#dc2626,color:#fee2e2
    style N3 fill:#064e3b,stroke:#059669,color:#d1fae5
```

**Pourquoi cette forme.** On ne dispose que d'environ un an de données propres.
À ce volume, aucun test ne peut *prouver* un edge — il peut seulement en
*éliminer*. Le protocole assume ça au lieu de le contourner : C2 est un écran
qui tue, jamais une preuve ; la preuve n'arrive qu'après le live, sur des
données que personne n'avait encore regardées.

---

## Où on en est

| | |
|---|---|
| **Experiment #1** | ❌ **KILL K1** (2026-08-31). H1 tendance et H2 reversal perdent toutes deux de l'argent — y compris sous un modèle de fill sans friction. Le témoin bête (« long le panier quand `close_1d > SMA50` ») a fait **+100 R/an, SR 1,13** et a écrasé les deux. |
| **Experiment #2** | ❌ **KILL E2-K1** (2026-08-31, le même jour). L'hypothèse était ce témoin lui-même, discipliné. Sur données propres (2025-09 → 2026-05), il fait **`R_an` −176,9, SR −1,29** : réfuté. Le buy-and-hold du même panier fait −407,7 — le filtre divise la douleur par 2,5, mais **ne crée pas de rendement là où le sous-jacent n'en a pas**. |
| **Capital engagé** | **0 $.** Aucun ordre réel n'a jamais été passé. |
| **La question ouverte** | Deux expériences, deux kills. V5.2 §5.5 prévoit ce cas : « il n'y a pas d'edge directionnel simple accessible à cette échelle sur HL » **est un résultat**. Experiment #3 ou clôture — décision de Vincent. |

→ État courant, prochaines décisions et qui agit : **[`docs/PILOTAGE.md`](docs/PILOTAGE.md)** · détail daté, dette et décisions d'alors : [`docs/ETAT.md`](docs/ETAT.md), photographie historique du 31 août 2026

---

## La discipline

Cinq règles qui expliquent la forme de tout le reste :

1. **Affirmation → observable → preuve → horodatage.** Rien n'est vrai parce qu'on le dit.
2. **Le défaut est de ne pas faire.** Une analyse de plus, c'est un faux positif de plus. La charge de la preuve pèse sur l'ajout.
3. **Un mauvais résultat économique est un résultat** — jamais une raison de modifier le protocole.
4. **Le protocole gelé ne bouge pas pour faire passer un critère.** Toute révision est une nouvelle version hashée qui invalide les résultats antérieurs.
5. **Tout bug corrigé devient un test avant d'être corrigé.**

---

## Le repo en 30 secondes

```
docs/          la spec, les verdicts, l'histoire   → docs/README.md pour la carte
src/…/research/exp1/   le moteur de recherche (autonome, zéro import legacy)
scripts/archive_hl.py  l'archive quotidienne — la seule chose irréversible
data/hl/               l'archive elle-même (committée : assurance anti-purge)
tests/test_exp1_golden.py   le jeu doré, écrit AVANT le moteur
deploy/                surveillance VPS + pipeline v4 en quarantaine
```

⚠️ **La majeure partie de `src/`, `analysis/` et `deploy/` est du pipeline v4
en quarantaine** — encore exécuté par les crons du VPS, jamais à utiliser pour
V5.2+. Les règles exactes sont dans [`CLAUDE.md`](CLAUDE.md).

---

## Pour lire plus loin

| Votre question | Le fichier |
|---|---|
| Comment lire la spec de 68 ko sans la lire ? | [`docs/GUIDE.md`](docs/GUIDE.md) |
| Quel fichier de `docs/` est vivant ou mort ? | [`docs/README.md`](docs/README.md) |
| Où on en est exactement ? | [`docs/PILOTAGE.md`](docs/PILOTAGE.md) |
| La spécification elle-même | [`docs/ROADMAP-V5.2.md`](docs/ROADMAP-V5.2.md) 🔒 gelée |
| Les règles de travail dans ce repo | [`CLAUDE.md`](CLAUDE.md) |
