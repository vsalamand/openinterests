# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier répond
en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite, qui agit.
Il POINTE vers les sources, il ne les duplique pas. Mis à jour à chaque
changement de phase ou décision importante.*

## 1 · Cap (stable)

Machine de trading directionnel Hyperliquid maximisant la probabilité
raisonnable de R net réel et durable ET la vitesse d'amélioration de ce R —
sous contraintes de drawdown, capital, capacité, temps, complexité,
overfitting. La machine s'améliore par **champion/challenger** : production
protégée, recherche séparée, validation sur données admissibles, promotion
pré-enregistrée. Jamais de réoptimisation automatique du champion sur ses
propres données ; jamais de recherche « jusqu'au premier résultat positif ».

## 2 · Position actuelle (2026-09-01)

**Phase : Experiment #3 (M1, pression de positionnement) — étage C ACTIF**
depuis `T_shadow = 2026-09-01 06:56 UTC` (candidat M1-C1 gelé à
`T0 = 2026-08-31 22:57 +02`, sha `docs/v5/FREEZE.json`).
**Acquis** : archive substrat (2,27 M bougies HL + funding 233/233 + OI
Binance 15 pleins), moteur golden-pinné, candidat sorti de l'exploration en
3 essais/20 (Calmar_robuste 0,831 vs témoins ≤ −0,008), shadow + archivage
cronés sur le VPS, backup couvrant les collectes.
**Clos** : Exp1 (K1), Exp2 (E2-K1) — jamais rouverts. Holdout-2 scellé.
**Adopté (2026-09-01)** : **Machine V2** — l'architecture d'usine à
challengers (`docs/MACHINE-V2.md`, gelée après revue ChatGPT GO FREEZE ;
tour de contrôle `docs/machine/CONTROL-TOWER.md`). S'applique aux
challengers futurs ; M1-C1 grandfathered sous son protocole propre.
**R3 gelée (2026-09-01, dernière modification, mandat Vincent)** : §1.0bis
*North Star & Operating Metrics* — le cap économique et ses cinq métriques
primaires vivent dans la spec, plus dans la mémoire des conversations.
**Toute nouvelle tâche nomme l'incertitude décisionnelle qu'elle réduit et
la métrique primaire qu'elle protège** ; sophistication de research qui
retarde le capital réel sans réduction matérielle du risque = ne pas faire.
Et **§5bis Migration legacy** (décision Vincent après revue ChatGPT) :
règle générale, non nominative — la ré-instanciation V2, une seule fois, à
règle strictement identique, d'un candidat gelé avant V2, vivant et sans
regard, ne consomme pas le quota mensuel de gels (elle compte partout
ailleurs). Ensemble éligible fermé : {Stratégie Positionnement, candidat
historique (M1-C1)}. Le candidat historique continue **intact** sous son
protocole ; il est **hors chemin critique V2**. R3 remplace R2 sans rien
invalider (aucun candidat V2).
**Prochain mandat (Opus, thread neuf, depuis la spec gelée)** : la
migration de la Stratégie Positionnement (programme, bundle avec filiation,
crash-test historique (S2), validation technique (S3)) **et** l'exécuteur
HL (micro-live, S4) en parallèle ; chaque mandat passe par §1.0bis ; le
harnais à aligner d'abord (§7.7 : verrou prereg, compteur throttle).
**Convention de nommage (Vincent 2026-09-01)** : dans la documentation
humaine, noms descriptifs d'abord — « Stratégie Positionnement »,
« Crash-test historique », « Validation technique », « Micro-live » — codes
techniques entre parenthèses, pour l'audit seulement.
**Mandat E1 (harnais) CLOS et mergé** le 2026-09-01 après quatre tours de
revue : batterie S2, registre, sources append-only, Control Tower
entièrement régénérable. **Mandat E2 CLOS et mergé** le 2026-09-01
(`24cdf74`, PR #396) après trois tours de revue : adaptateur exp1
fail-closed à bornage structurel, publication vérifiée, trois diagnostics
publiés (`docs/machine/e2/`). **E3 n'existe pas — il exige un nouveau
mandat.**
**Ce que E2 n'établit PAS, et qu'il faut porter** : les trois contrôles
ayant un `R_an` de base négatif, deux kills sur cinq se déclenchent
trivialement et K-S2d est structurellement inerte. La batterie est prouvée
correctement branchée, **son pouvoir de discrimination ne l'est pas** — le
régime d'un candidat à `R_an` positif reste non exercé.
**Contrainte active — throttle §5 dépassé (arbitrage Vincent 2026-09-01)** :
interprétation rétrospective et machine-wide, H1+H2+H-R1+M1-C1 comptent →
**4/2**. **Aucun nouveau gel de candidat** jusqu'à la sortie effective de
la fenêtre (~2026-09-30). N'empêche pas le shadow M1-C1.
**Holdout-2 (arbitrage Vincent 2026-09-01)** : **NON BRÛLÉE**, valeur
probante intégrale, ouverture unique toujours soumise à décision + prereg.
Un contact technique non influent avec sa barre d'ouverture est déclaré —
il **préexistait à E2** (`E2-C2-readout.json` le faisait). Ne plus écrire
« jamais lu » : borner toute affirmation à ce qu'elle prouve
(`docs/machine/DATA-EPOCHS.md`).
**Incertitude principale** : le candidat vient d'une exploration sur fenêtres
brûlées dont la sous-période récente était plate — le forward tranche, et lui
seul.

## 3 · Pourquoi cette étape

Le shadow forward est **l'unique génération de preuve admissible** restante
(tout l'historique propre a été consommé par Exp1/Exp2). Périmètre du
candidat : OI/funding/prix, 20 symboles, hold 3 j. Périmètre durable de la
machine : tout le registre `docs/BRIQUES.md` — l'un ne borne pas l'autre.
M1-C1 est le **premier challenger** de la future boucle ; s'il passe ses
regards, il devient le premier champion (micro-live borné).

## 4 · Prochaine décision, et le livrable qui la permet

**Premier regard forward obligatoire** : dès `N ≥ 40 trades ET T ≥ 8 sem`
(≈ fin octobre 2026) — livrable = readout du journal shadow aux gates gelés
(réfutation hi90(SR) < 0 ; GO micro-live SR ≥ 0,5 & LB90 > −0,5 & témoins
battus & validité verte). D'ici là : **aucune décision, aucune retouche,
aucun regard**. Seul événement qui avance la date : un incident matériel
(parité/data/exécution).

## 5 · Qui agit

**Claude** construit, exécute, surveille — sans solliciter Vincent.
**ChatGPT** : prochain checkpoint = incident matériel OU premier regard,
rien d'autre (sa propre directive). **Vincent** : aucun arbitrage en attente
— le prochain sera le GO micro-live (~250 $ de perte max), si et seulement si
le gate le propose.

**Choix du modèle — bascule Fable (règle Vincent, 2026-09-01).** Claude ne
peut pas changer son propre modèle : `/model` est une commande de Vincent.
Défaut = **Opus 5** (exécution, code, chaîne de preuve). **Fable 5** ne se
justifie que sur la **conception adverse** : figer un protocole d'expérience,
chercher ce qui invaliderait un résultat, arbitrer une décision structurante.
Claude **signale** ces moments en une ligne avant de répondre ; Vincent
bascule ou passe. La bascule se fait **entre deux tâches** (elle vide le cache
de contexte) et **avant** la question de fond — jamais après une réponse
décevante, Fable ne rejoue pas la conversation. Fable **n'est pas
délégable** : un sous-agent frais n'hérite pas du contexte, et un `fork` qui
en hérite tourne sur le modèle du parent.

**Revue indépendante — format (convention Vincent, 2026-09-01).** ChatGPT est
strictement **READ-ONLY** : aucun fichier, patch, commit, branche, registre,
PR ni artefact modifié. Une revue = **un message consolidé** transmis par
Vincent, que les annotations localisées complètent sans jamais le remplacer ;
toute annotation porte chemin relatif, ligne ou plage minimale, **et le SHA du
commit revu** — sans lui elle périme au premier commit. **L'orientation suit
l'artefact, jamais le modèle actif** : spec ou protocole → objection, risque,
arbitrage adverse ; code → comportement observé et critère d'acceptation
testable. Le reviewer **ne propose jamais de correctif** : un reviewer qui
écrit le patch devient auteur, et la revue cesse d'être indépendante. Claude
répond à **chaque** objection — VALID → correction + preuve ; INVALID →
contradiction argumentée + preuve ; UNCERTAIN → escalade à Vincent :
satisfaire une objection fausse pour la clore dégrade le code. Chaque revue
porte une ligne « Dans le périmètre / Hors périmètre », des sévérités
**BLOCKER** (bloque le merge ou le stage suivant) / **IMPORTANT** (avant usage
décisionnel) / **MINOR** (ne bloque pas le chemin décisionnel), des « à
vérifier » formulés en **conditions testables**, et se termine par un
**verdict** et la **prochaine action autorisée**. Vincent porte l'équivalent
aux instructions du projet ChatGPT, pour les conversations qui ne chargent pas
le repo.

---
*Sources : spec `ROADMAP-V5.2` + `EXPERIMENT-3-M1-PROTOCOL` (gelés,
`docs/v5/FREEZE.json`) · état daté `docs/ETAT.md` · patrimoine
`docs/BRIQUES.md` · registre `docs/PREREGISTRATIONS.jsonl`.*
