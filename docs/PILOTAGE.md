# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier répond
en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite, qui agit.
Il POINTE vers les sources, il ne les duplique pas, et il ne raconte rien.
Mis à jour à chaque changement de phase ou décision importante.*

*Il avait grossi à 397 lignes — détail des rounds de revue L1 → L3, mesures et
profils du chantier de capacité, incident de facturation Actions. Cet
historique procédural est RETIRÉ, pas recopié ailleurs : un second fichier
serait un journal concurrent, et git le conserve intact. Pour le lire :
`git show f51436c:docs/PILOTAGE.md`.*

## 1 · Cap (stable)

Machine de trading directionnel Hyperliquid maximisant la probabilité
raisonnable de R net réel et durable ET la vitesse d'amélioration de ce R —
sous contraintes de drawdown, capital, capacité, temps, complexité,
overfitting. La machine s'améliore par **champion/challenger** : production
protégée, recherche séparée, validation sur données admissibles, promotion
pré-enregistrée. Jamais de réoptimisation automatique du champion sur ses
propres données ; jamais de recherche « jusqu'au premier résultat positif ».

## 2 · Position actuelle (2026-09-08)

**Phase : Experiment #3 (Stratégie Positionnement, M1) — étage C ACTIF**
depuis `T_shadow = 2026-09-01 06:56 UTC`, candidat gelé à
`T0 = 2026-08-31 22:57 +02` (`docs/v5/FREEZE.json`).

**Spec en vigueur** : `ROADMAP-V5.2` + `EXPERIMENT-3-M1-PROTOCOL` +
`MACHINE-V2`, gelés. Révisions **R3** (North Star et cinq métriques
primaires ; migration legacy), **R4** (contrat de capital du micro-live,
contrat d'identité des ordres), **R5** (expositions d'acceptation : canary
MVP 0 puis driver MVP 1, `B_acc ≤ 50 $`, jamais une preuve, toujours
comptabilisé).

**Mandat de code MVP 0, séquence L1 → L4** — L1 identité, L2 mise à plat et
coupe-circuit, L3-1 porte pré-live et sonde : **mergés** (autorité normative
ancrée à part, PR #418). **L3-2 · unité B1 (port) : mergée** (PR #437).
**L3-2 · unité B2 (pilote de campagne) : BLOQUÉE** — PR #438, contrôle
qualité rouge après son dernier correctif ; aucune ligne reprise. **L4
(runner canary) ne commence pas avant le verdict de L3.**

**Clos, jamais rouverts** : Exp1 (K1), Exp2 (E2-K1), mandats harnais E1 et
E2. **E3 n'existe pas — il exige un nouveau mandat.**

**Ce que E2 n'établit PAS** : trois contrôles ont un `R_an` de base négatif,
deux kills sur cinq se déclenchent trivialement, K-S2d est structurellement
inerte. La batterie est prouvée correctement branchée, **son pouvoir de
discrimination ne l'est pas**.

**Holdout-2 : NON BRÛLÉE**, valeur probante intégrale ; ouverture unique
soumise à décision + pré-enregistrement. Un contact technique non influent
avec sa barre d'ouverture est déclaré et préexistait à E2 — ne plus écrire
« jamais lu » (`docs/machine/DATA-EPOCHS.md`).

**Contrainte active** : throttle §5 dépassé, **4/2** machine-wide → **aucun
nouveau gel de candidat** jusqu'à la sortie de la fenêtre (~2026-09-30).
N'empêche pas le shadow.

**Convention de nommage (Vincent 2026-09-01)** : dans la documentation
humaine, noms descriptifs d'abord — « Stratégie Positionnement »,
« Crash-test historique », « Validation technique », « Micro-live » — codes
techniques entre parenthèses, pour l'audit seulement.

**Incertitude principale** : le candidat vient d'une exploration sur fenêtres
brûlées dont la sous-période récente était plate — **le forward tranche, et
lui seul**.

## 3 · Pourquoi cette étape

Le shadow forward est **l'unique génération de preuve admissible** restante
(tout l'historique propre a été consommé par Exp1/Exp2). Périmètre du
candidat : OI/funding/prix, 20 symboles, hold 3 j. Périmètre durable de la
machine : tout le registre `docs/BRIQUES.md` — l'un ne borne pas l'autre.
M1-C1 est le **premier challenger** de la future boucle ; s'il passe ses
regards, il devient le premier champion (micro-live borné).

## 4 · Prochaine décision, et le livrable qui la permet

**En cours — refonte du système de livraison** (mandat Vincent 2026-09-08).
Contrat : [`docs/LIVRAISON.md`](LIVRAISON.md). Trois Skills (`tranche`,
`preflight`, `checkpoint`), le Skill `ship` supprimé, un contrôle de cadrage
qui tourne sans l'agent, et un gate borné à six morceaux de revue qui ne lit
plus aucun artefact généré. Objet : réduire les cycles CI, les appels
Anthropic et les défauts découverts après push, **sans toucher** aux
protections sur capital, secrets, ordres inconnus, mise à plat et
récupération.

**En attente de Vincent — l'autorisation du plan d'exécution externe.** C'est
elle, et rien d'autre, qui débloque les mesures de classe C exigeant
l'exchange. Ensuite : **GO canary** (dépôt ≤ 50 $, après porte pré-live
verte, `CANARY-PLAN.json` hashé et pré-enregistré), puis **GO driver live**
(MVP 1). Le GO micro-live du candidat (`B0 ≤ 250 $`) seulement si son gate le
propose, sur un compte distinct. **Aucun dépôt, aucune clé, aucun ordre avant
un GO explicite.**

**Premier regard forward, inchangé** : dès `N ≥ 40 trades ET T ≥ 8 sem`
(≈ fin octobre 2026), readout aux gates gelés. D'ici là **aucune décision,
aucune retouche, aucun regard** ; seul un incident matériel avance la date.

## 5 · Qui agit

**Claude** construit, exécute, surveille — sans solliciter Vincent.
**ChatGPT** : prochain checkpoint = incident matériel OU premier regard,
rien d'autre (sa propre directive). **Vincent** : les deux arbitrages
de la PR #411 sont **tranchés le 2026-09-03** — (1) plafond normatif
`B_acc ≤ 50 $`, dérivation au-dessus = INEXÉCUTABLE sous plafond ; (2)
bornes terminales de MVP 1 : 4 semaines live, ≤ 20 ordres non reduce-only,
capital déposé une seule fois ; PASS / NON TERMINÉ / FAIL arrête le run,
mise à plat complète, aucune relance sans décision explicite. Aucun
arbitrage en attente. Ensuite : le GO
canary (dépôt ≤ 50 $, après porte pré-live verte), puis le GO driver live
(MVP 1) ; le GO micro-live M1-C1 (`B0 ≤ 250 $`) seulement si son gate le
propose, sur un compte distinct.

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
*Sources : spec `ROADMAP-V5.2` + `EXPERIMENT-3-M1-PROTOCOL` + `MACHINE-V2`
(gelés, `docs/v5/FREEZE.json`) · livraison `docs/LIVRAISON.md` · état daté
`docs/ETAT.md` (2026-08-31, non rafraîchi — dette déclarée) · patrimoine
`docs/BRIQUES.md` · registre `docs/PREREGISTRATIONS.jsonl` · historique
procédural `git show f51436c:docs/PILOTAGE.md`.*
