---
resultat_executable: Le contrat de preuve de la sonde (addendum 1.9), le plan d'exécution externe et le pilotage disent la fenêtre des fills de la révision R9 telle que le code l'applique, la nouvelle épingle des fichiers gelés, et la décision qui suit.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 3
base_integree: A_REMPLIR
fichiers_declares: 5
---

# Tranche — Le contrat de preuve suit la révision R9

*Dernière des livraisons de la révision R9 de la spécification Machine V2
(« Un fill ancien ne bloque pas le coin », #541, inscription
`machine-v2-r9-freeze`). Aucun code : les deux livraisons de code (« Le
noyau date les fills », « Le lecteur final et le canary suivent la même
fenêtre ») sont mergées ; les documents les décrivent maintenant.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — un contrat qui décrirait une autre fenêtre que le code ferait
relire une campagne avec une règle qui n'a pas tourné.

## Incertitude décisionnelle réduite

**Que dit le contrat de la fenêtre des fills, et de l'épingle des fichiers
gelés, après R9 ?** L'addendum 1.8 déclarait les quatre fichiers gelés
« intacts » et §5.6 définissait sa fenêtre depuis la genèse ; le plan
externe exigeait « aucun fill pendant les vingt-quatre heures précédentes »,
qui était tenu le 2026-09-21 et n'a rien empêché. Après : `T0` est la
première ligne du journal du run, une seule définition, une date illisible
n'est jamais historique, la nouvelle épingle est publiée.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : l'opérateur et
le relecteur lisent la règle que le code applique.

## Chemin nominal

1. `docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.9-ADDENDUM.md` :
   §5.6 aligné (fenêtre, table, précondition de run), ce qui reste strict,
   nouvelle épingle des fichiers gelés, ce qui ne change pas.
2. `docs/machine/PLAN-EXECUTION-EXTERNE.md` : la précondition « aucun fill
   dans la fenêtre du run », comptée depuis la première ligne du journal,
   et la phrase de §3.7 qui la redit.
3. `docs/PILOTAGE.md` : §2 (la sonde testnet n'est pas passée), §4 A
   (première campagne, R9, prochaine décision, dettes), métrique.

## Chemin d'erreur

Aucune branche : des documents.

## Interruption

Sans objet.

## Reprise

Sans objet.

## Surfaces jumelles

- **Documents actifs modifiés** : `docs/PILOTAGE.md` et
  `docs/machine/PLAN-EXECUTION-EXTERNE.md`, nommés ici.
- **La nouvelle épingle** est tenue par `tests/test_probe.py` (`FROZEN`) et
  recopiée dans l'addendum 1.9 §4 ; la commande de garantie ci-dessous les
  compare.
- **La fenêtre** vit dans `execution.py` ; l'addendum la nomme sans en
  recopier la valeur autrement que `Δ = 24 h`, que la spécification gelée
  porte aussi.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : la revue indépendante qui précède toute campagne lit le
contrat ; il doit dire ce que le code fait.

**Dette nommée** : l'installation éditable du plan §4.1, le clone du dépôt
privé depuis le VPS, et les secrets GitHub génériques — consignées au
pilotage, hors de ce mandat.

## Tests d'effet attendus

Les deux commandes ci-dessous : l'épingle de l'addendum égale celle du
test, et la précondition du plan ne dit plus « précédentes » sans fenêtre.

## Règle d'arrêt

L'unité s'abandonne si le texte exigeait de toucher un fichier de code,
la spécification gelée ou un addendum antérieur.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 0 | 300 sur 300 | aucun code |
| `branches_non_nominales` | 0 | 8 sur 8 | — |
| `budget_semantique` | 3 | 3 sur 6 | un addendum neuf |
| fichiers | 5 | 7 sur 12 | addendum, plan, pilotage, brief, marqueur |

## Garanties et preuves

### L'addendum publie l'épingle que le test tient
- artefact: `docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.9-ADDENDUM.md`
- commande: `grep -c -e d5b04c0b229faf31cc805a90fb84f8c14e26d021256d9f6f4b33d22f2554b3ed -e d83ab63f86d16af97f9e26d65266a0deb6f853c4af29bcef0b975a316e7981d7 tests/test_probe.py docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.9-ADDENDUM.md`
- attendu: `2` pour chacun des deux fichiers
- exécution: machine de développement
- fichiers: `docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.9-ADDENDUM.md`, `tests/test_probe.py`
- autorité: autonome

### Le plan compte la précondition depuis la première ligne du journal
- scénario: précondition du plan externe
- commande: `grep -c 'Précondition — aucun fill dans la fenêtre du run' docs/machine/PLAN-EXECUTION-EXTERNE.md`
- attendu: `1`
- exécution: machine de développement
- fichiers: `docs/machine/PLAN-EXECUTION-EXTERNE.md`
- autorité: autonome

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
