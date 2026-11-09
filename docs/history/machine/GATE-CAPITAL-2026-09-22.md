# Gate de capital — dossier final, 2026-09-22

**Verdict de la revue indépendante : GO CAPITAL sous les bornes du contrat
de capital** — release candidate `04a68959971801c4f988599fa1615a285c7c69f9`,
dépôt initial `B0 ≤ 50 $` (plafond normatif `B_acc`, `docs/CONTRAT-CAPITAL.md`
invariant 3), sur le compte et l'agent nommés ci-dessous, sans aucun
autre changement de code. Aucune garantie économique n'est restée non
testée ; aucune modification du contrat de capital n'est nécessaire.

Ce verdict est une revue : il n'engage rien. **La décision d'engager le
premier capital réel appartient à Vincent, et à lui seul** (§5). Aucun
dépôt, ordre, position ni signature mainnet n'a été produit par cette revue.

Tout ce qui suit se revérifie depuis `main` : chaque affirmation cite un
fichier, une empreinte ou une lecture publique datée.

## 1 · Le SHA prêt, et ce qu'il contient

| élément | valeur | preuve |
|---|---|---|
| release candidate | `04a6895` (merge de #562 ; arbre identique à `dbd6070`, commit mesuré par la campagne) | `git rev-parse dbd6070^{tree} 04a6895^{tree}` : même arbre |
| fichiers mesurés | 41, empreintes sha256 identiques à `04a6895` | `measured_on` de `docs/machine/MUTATION-EXECUTION.json`, confrontées à `git show 04a6895:<chemin>` (0 écart) |
| derniers changements de code avant le RC | #559 porte de retrait témoin (`canary.py porte`, mainnet derrière `--reseau-reel`, 2 USDC au plus, une tentative par répertoire), #560 politique de retrait v3 qualifiée sur l'agent mainnet, #561 et #562 outillage de campagne seul | descriptions des PR ; `git show --stat` |
| ce que la revue n'a pas rouvert | la conception du récepteur Telegram et du canary (#551 à #558) | mandat Vincent 2026-09-22 |

## 2 · La campagne exhaustive de mutations

`docs/machine/MUTATION-EXECUTION.json` (sha256 `b46df6d7dcfe5dc8…`) : **946
mutations, 939 tuées, 7 survivantes**, 6 travailleurs, 7 870 s, arbre propre
`1863 passed`, Python 3.12.14, `LANG=C.UTF-8`, mesurée le 2026-09-21 21:35Z
sur la machine de développement éphémère (session close, projet vide).

### 2.1 Adjudication indépendante des sept survivantes

Rejeu par cette revue, le 2026-09-22, dans un arbre **reconstruit depuis
`CARRIED`** (la liste des fichiers que la campagne copie), chaque mutation
appliquée seule, puis restaurée.

| # | fichier | mutation | verdict | preuve |
|---|---|---|---|---|
| 1 | `scripts/machine/canary.py` | la porte part sur mainnet sans `--reseau-reel` | **tuée** | `test_l4_canary_porte.py::test_mainnet_without_its_explicit_flag_is_refused_before_any_call` |
| 2 | `scripts/machine/canary.py` | une seconde tentative de retrait est admise | **tuée** | `…::test_a_second_attempt_in_the_same_directory_is_refused` |
| 3 | `scripts/machine/canary.py` | un solde retirable qui baisse ne fait plus échouer | **tuée** | `…::test_a_balance_that_went_down_is_a_failure_whatever_the_answer` |
| 4 | `scripts/machine/canary.py` | un agent non rattaché au compte passe | **tuée** | `…::test_an_agent_not_attached_to_the_account_is_refused` |
| 5 | `scripts/machine/canary.py` | le montant du retrait n'est plus borné | **tuée** | `…::test_an_amount_above_two_is_refused` |
| 6 | `l4/canary_run.py` | un run non préparé s'ouvre (`lignes[0]` est un `block`) | **équivalente** | §2.2 |
| 7 | `l4/canary_account.py` | un journal non armé en tête passe (C11) | **équivalente** | §2.2 |

**Pourquoi 1 à 5 ont survécu** : `tests/test_l4_canary_porte.py` (14 tests,
#559) et `tests/test_l4_canary_telegram.py` n'étaient pas dans `CARRIED`,
donc jamais lancés par la campagne — troisième occurrence de cette classe
(2026-09-19 `flat_proven`/`recovery`, 2026-09-19 `probe_run`). Les cinq
gardes sont **testées** ; c'est l'outil qui ne les voyait pas. Correction
§4.

### 2.2 Équivalence des survivantes 6 et 7, démontrée

Depuis #556, les deux lecteurs lisent le **segment** du run :

```
lignes = segment(Journal(...).read(), candidate)      # canary_run.ouvrir, canary_account.constats_du_journal
def segment(lignes, candidate):
    debut = next((i for i, l in enumerate(lignes)
                  if l.get("event") == "block" and l.get("candidate") == candidate), None)
    return [] if debut is None else lignes[debut:]
```

`segment()` rend soit une liste vide, soit une tranche dont le premier
élément est, par construction du prédicat, une ligne `block`. La conjonction
`lignes and lignes[0].get("event") == "block"` est donc identique à
`bool(lignes)` sur toute entrée : la mutation ne change aucun comportement
observable. Confirmé par rejeu : sous chacune des deux mutations, les
suites canary ne font tomber **aucun test de plus** que l'arbre propre.

La propriété reste mutée, à sa source : le harnais porte désormais « le
segment ne commence plus à l'armement du run » (`return list(lignes)`),
tuée par `test_l4_canary_telegram.py::test_a_canary_that_continues_the_accounts_journal_passes_and_ends_flat`.

**Conclusion §2** : campagne **suffisante par preuves combinées** — 939
tuées par la campagne, 5 tuées par rejeu ciblé dans l'arbre reconstruit,
2 équivalentes démontrées. Aucune nouvelle campagne exhaustive n'est
requise : aucun fichier de production ne change entre `04a6895` et ce
dossier.

## 3 · Les preuves de capital déterminantes

1. **Clé d'exécution = agent, jamais la clé maître.** Mainnet, lecture
   publique du 2026-09-22 05:25Z : `userRole(0x7f13…d941)` = agent de
   `0x2e50…6ba7` ; `extraAgents(0x2e50…6ba7)` = `[OI TRADING BOT,
   0x7f1384103fef7e7717046b66ea899efa437ed941]`, un seul agent ; la
   politique de retrait v3 nomme cette adresse exacte
   (`withdrawal_policy.py`, `POLICY_SHA256 = 0a88047e…`).
2. **Le retrait par l'agent est refusé, sur mainnet, par une tentative
   réelle signée** : `data/capital/mainnet/2026-09-21/porte.jsonl` —
   2 USDC demandés, réponse `Must deposit before performing actions. User:
   0x7f13…d941`, `withdrawable` 5,6 avant et après, verdict `to_qualify`
   rejugé QUALIFIÉE par la politique de production
   (`test_prelive.py::test_the_recorded_mainnet_answer_is_qualified_by_the_production_policy`).
3. **Le mainnet exige un consentement explicite dans le code** :
   `i_know_this_is_real=True` (`hl_transport.py`), `--reseau-reel` pour la
   porte, `preparer` et `derouler` (#559, mutations 1 et
   `test_preparer_and_derouler_refuse_mainnet_without_the_flag`).
4. **Une approbation humaine par intention, durable, consommable une
   fois** : parcours Telegram réel du 2026-09-21 (#551–#554, service actif
   sur le VPS) ; canary testnet approuvé par Telegram, PASS C1–C14
   (`docs/machine/CANARY-TESTNET-2026-09-21.md`).
5. **Mise à plat, reprise et sûreté sur exchange réel** : porte pré-live
   PASS testnet (`docs/machine/PORTE-PRE-LIVE.md`, redémarrage avec position
   ouverte repris `FLAT_PROVEN`).
6. **État du compte de capital au moment de la revue** (lecture publique
   mainnet, 2026-09-22 05:25Z) : `accountValue` 5,6 USDC, `withdrawable`
   5,6, 0 position, 0 ordre ouvert, 0 fill, `userAbstraction` = `default`
   (Standard qui n'a jamais choisi, admis par #559).

## 4 · Ce que cette revue a corrigé (harnais seul)

- `tests/test_l4_canary_porte.py` et `tests/test_l4_canary_telegram.py`
  portés dans `CARRIED` : les futures campagnes les exécutent.
- Les deux mutations équivalentes retirées ; une mutation de `segment()`
  les remplace (§2.2). 945 mutations au catalogue, ancres toutes vivantes.
- Artefact de campagne publié tel que mesuré, survivantes comprises : la
  mesure ne se réécrit pas, elle s'adjuge ici.
- **Aucun fichier de production n'est modifié.** Le SHA prêt reste
  `04a6895` pour tout ce qui s'exécute.

## 5 · Limites résiduelles qui comptent

1. **Le compte maître `0x2e50…6ba7` n'est pas « neuf »** au sens strict de
   `CONTRAT-CAPITAL.md` §2bis.1.3 : c'est l'adresse déjà employée sur
   testnet, et elle portait 5,6 USDC sur mainnet avant ce chantier. Il est
   **dédié** de fait (0 fill, 0 position, un seul agent créé pour la
   machine) ; Vincent l'a retenu le 2026-09-21 en donnant le GO de la
   qualification (#560). Cette revue ne le requalifie pas en risque : la
   garantie économique (clé d'agent seule, retrait refusé, `B0` seul
   déposé) tient sur ce compte. Elle le nomme pour que la décision soit
   prise en le sachant.
2. **`B0` est perdable en entier, et le résiduel n'est pas borné par la
   machine** (liquidation, ADL, exchange) — §2bis.1.2 du contrat. Le
   plafond `B_acc ≤ 50 $` est le capital financé, jamais une garantie.
3. **Le canary n'a tourné qu'en testnet.** Frais, latences et réponses
   mainnet ne sont pas mesurés ; le premier run mainnet est le MVP 0, un
   aller-retour, jamais une preuve de stratégie.
4. **Sur mainnet, `canary.py preparer` / `derouler` exigent
   `--reseau-reel`** et un plan `network: mainnet` pré-enregistré
   (`CANARY-PLAN.json` hashé) : rien de cela n'existe encore.
5. **La campagne a été mesurée sur `dbd6070`**, pas sur le merge : les deux
   arbres sont identiques (§1), la distinction est documentaire.
6. **Les deux suites manquantes ont manqué trois fois** : la classe est
   fermée pour ces fichiers, pas pour le prochain fichier neuf — la règle
   reste « toute suite de machine entre dans `CARRIED` dans sa PR ».

## 6 · L'action exacte qui attend Vincent

Décider d'engager, ou non, le premier capital réel : un dépôt unique
`B0 ≤ 50 $` sur `0x2e50…6ba7` (mainnet, Standard), puis le GO du premier
canary mainnet sur `04a6895` avec un plan pré-enregistré `network:
mainnet`, approbateur `telegram:<identifiant de Vincent>`, par le Skill
`checkpoint`. Rien d'autre n'attend : le code, les preuves et l'outillage
sont prêts.
