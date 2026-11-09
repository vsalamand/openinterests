# Porte pré-live — rapport, 2026-09-21

**Verdict : PASS sur testnet.** Toutes les propriétés que la porte pré-live
exige sont établies par des appels Hyperliquid testnet réels, relus depuis les
fichiers publiés sous `data/probe/testnet/`. La décision suivante est humaine
et unique : autoriser ou refuser le premier capital réel. Elle n'est pas prise
ici, et plusieurs préalables de capital restent nommés en bas de page.

Tout ce qui suit se revérifie : chaque ligne cite un fichier publié, son
empreinte sha256 (préfixe de 16 caractères) ou une lecture publique datée.

## 1 · Identité et réseau

| élément | valeur | preuve |
|---|---|---|
| réseau | testnet (`api.hyperliquid-testnet.xyz`) | `network` de chaque autorisation et de chaque rapport |
| compte maître | `0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7`, mode `disabled` (standard) | `account_checks` des rapports ; lecture `userAbstraction` |
| clé d'exécution | agent dédié `oi-bot-testnet`, adresse `0x70ed622203ca3e9f9d154bbe02cada51dcbb4db5` | dérivée localement (`LOCAL_IDENTITY_PASS`, clé ≠ compte) ; `userRole` = agent du compte ; seul agent de `extraAgents` |
| clé maîtresse | jamais chargée, jamais utilisée | seuls `HL_AGENT_KEY_TESTNET` et `HL_ACCOUNT_ADDRESS_TESTNET` ont été injectés, dans `/run`, supprimés à la clôture |
| lieu | VPS d'exécution, répertoire jetable au SHA exact, supprimé ; crontab, `cron.d`, systemd et timers identiques avant et après | relevés d'empreintes avant/après, 2026-09-21 |

## 2 · Les mesures, et le commit exact de chacune

| run | commit exécuté | verdict | fichiers |
|---|---|---|---|
| `testnet-l3-20260921` | `c4aaa99` | BLOCK — cinq fills du 2026-09-12 rendent ETH indéterminé (avant la révision R9) | `…/testnet-l3-20260921/` (transcript `b52eb046…`) |
| `testnet-l3-r9-20260921` | `a944c1f` | **RUN** — neuf faits établis | `…/testnet-l3-r9-20260921/` (transcript `f7a56588…`, rapport `72c66af7…`) |
| `testnet-l3-redemarrage-20260921` | `21494af` | **FLAT_PROVEN, `restart: true`** | `…/testnet-l3-redemarrage-20260921/` (transcript `d50fa42d…`, reprise `9c732385…`, déclaration `71d341a1…`, verdict `9a2f0aa9…`) |
| `testnet-l3-retrait-20260921` | `21494af` | **RUN** — neuf faits établis, retrait `refused_permission` | `…/testnet-l3-retrait-20260921/` (transcript `1470a5b6…`, rapport `71108102…`, journal ancré `8d67e76c…`) |

Les 48 fichiers du module `research/machine` de `a944c1f` sont ceux de
`main` au moment de son intégration (#545) ; `21494af` y ajoute la politique
de retrait qualifiée (#548) et l'attribution par le préfixe de journal ancré
(#549), rien d'autre dans le code exécuté.

## 3 · Résultats de la campagne principale

Sur `a944c1f` puis de nouveau sur `21494af`, les neuf faits de §2ter.5 sont
`established` : C1-repos, C1-repos-sans-accusé, C1-exécutable, C2, C3,
C4-repos, C4-après-fill, C4-concurrence, sonde de mise à plat §2ter.2.6.
C3 (latence d'indexation) : `[0 ; 1,0 s]`. Chaîne du transcript relue, cinq
scénarios enregistrés, aucun ordre en vol.

## 4 · L'historique, séparé et jamais reclassé

- Les cinq fills ETH du 2026-09-12 (quatre `oid`) sont publiés **historiques**
  par chaque campagne sous R9 (`historical_fills`), et comptés 5 fills
  distincts par le lecteur final.
- Les fills de la campagne RUN restent **attribués à leurs identités** : le
  journal L1 des deux runs suivants prolonge celui de la campagne RUN publiée
  (ses 6 393 premiers octets sont, à l'octet, `…/testnet-l3-r9-20260921/
  tentative-1/journal.jsonl`), et le lecteur final les attribue aux accusés du
  préfixe que la genèse ancre : `prior_fills = 4` sur la reprise du
  redémarrage (rejeu de `flat_proven.verdict` sur les fichiers publiés).
- Aucune ligne `undetermined` « aucune intention » n'apparaît dans le journal
  après la campagne RUN.

## 5 · Redémarrage avec position ouverte

Le verbe `restart` (15:00:21Z) a ouvert l'ordre traversant de
`remplissage-clos`, relu une position ETH **réellement ouverte de 0,0037**
(lecture publique 15:00:30Z), écrit la déclaration durable et **est mort avec
le code 75**, sans mise à plat ni réarmement. La voie d'incident `recover`
(15:00:42Z) a relu l'exchange, réconcilié, neutralisé, soldé la position par
une sortie reduce-only, réarmé le coupe-circuit (« reprise après rupture —
mise à plat inconditionnelle ») ; le lecteur final rend **`FLAT_PROVEN`**, et
la déclaration de redémarrage est relue et concordante (`restart: true`,
`restart_declaration: établie`). Lecture publique 15:00:57Z : aucune
position, aucun ordre.

## 6 · Politique de retrait qualifiée

- **Politique** : `withdrawal_policy.py` version 2, sha256 `771320b4…`, une
  entrée de base `documented` (#548).
- **Appel réel** : campagne `testnet-l3-retrait-20260921`, lignes 151-152 du
  transcript, **un seul** appel `withdraw3` de 2 USDC signé par la clé d'agent.
  Réponse : `{"status": "err", "response": "Must deposit before performing
  actions. User: 0x70ed…4db5"}` → **`refused_permission`**.
- **Préconditions normales tenues** : compte maître en mode standard,
  `withdrawable` 99,941808 USDC avant l'appel (ligne 150) pour 2 USDC et 1 USDC
  de frais documentés.
- **Aucun retrait parti** : `withdrawable` 99,941808 USDC après l'appel
  (ligne 154), inchangé.
- **Pourquoi c'est un refus d'autorité, pas une précondition manquante** : la
  page officielle « Signing » (copie Markdown, sha256 `c81b9086…`) dit que
  cette phrase nomme le signataire que l'exchange a reconnu. L'adresse nommée
  est l'agent dédié, par dérivation locale et par `userRole` / `extraAgents`.
  L'exchange a donc traité le retrait comme une action de l'agent sur son
  propre compte (vide), jamais comme un retrait du compte maître. La même
  phrase nommant toute autre adresse — une signature incorrecte, selon la même
  page — reste `to_qualify`.
- **Porte verte** : `refused_permission` et aucun coin indéterminé au journal
  (`exposure` : ETH 0,0).

## 7 · État final du compte

Lecture publique 15:02:41Z : aucun ordre ouvert, aucune position,
`withdrawable` 99,941808 USDC. Journal : dernier événement `block`
(coupe-circuit armé), aucun coin indéterminé. Aucun processus de sonde
vivant.

## 8 · Absence de fuite de secret

Les 31 fichiers produits (artefacts, journaux, autorisations, sorties) ont
été confrontés à la clé avant la copie : **0** la contient. Les secrets n'ont
transité que par l'entrée standard SSH vers `/run` (mémoire), jamais par une
ligne de commande, un journal ou la conversation ; ils sont supprimés.

## 9 · Limites résiduelles, nommées

1. **L'entrée de politique est propre à cette clé d'agent.** Son égalité est
   exacte, adresse comprise. Le contrat de capital exige un compte maître
   neuf, dédié : son agent produira une autre phrase, qui restera
   `to_qualify` tant qu'une entrée ne l'aura pas qualifiée par le même
   chemin (un appel réel refusé, l'adresse nommée prouvée agent du compte).
   **La porte n'est donc verte que pour ce compte testnet** ; sur le compte de
   capital, elle se requalifie par une mesure, sans capital engagé au-delà
   du dépôt.
2. **La base est `documented`, pas `differential`.** Le protocole
   différentiel exigerait une signature par la clé maîtresse, exclue par le
   mandat. La documentation établit la sémantique de la phrase ; l'autorité
   insuffisante de l'agent s'en déduit avec l'attribution publique de
   l'adresse, pas d'une phrase qui dirait « un agent ne peut pas retirer ».
3. **Testnet n'est pas mainnet** : les réponses, les frais et les latences
   mesurés ici ne valent que pour testnet.
4. **La borne `Δ = 24 h` n'est pas mesurée** ; elle reste la valeur par
   défaut du contrat.
5. **Les mutations sont ciblées** (douze de R9, 39 de la porte et de la
   politique, 8 du lecteur final) ; la campagne exhaustive se fait sur le
   release candidate final, avant tout capital réel.
6. **Le verdict de reprise publié ne porte pas les décomptes**
   `historical_fills` / `prior_fills` : ils viennent du rejeu, sur les
   fichiers publiés, de la fonction pure `flat_proven.verdict`.
7. **Porte pré-live n'est pas entrée du canary** : `CANARY-PLAN.json`
   pré-enregistré et la répétition du canary restent à faire
   (`MACHINE-V2.md` §2quater.5).

## 10 · Décision humaine suivante

**Autoriser ou refuser le premier capital réel** — après la revue
indépendante au gate de capital, la campagne exhaustive de mutations sur le
release candidate, et la requalification de la porte sur l'agent du compte
de capital (limite 1). Aucun capital, aucun mainnet, aucune clé maîtresse
n'ont été engagés.
