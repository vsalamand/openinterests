---
resultat_executable: Les deux tests du contrat de forme du SDK de `tests/test_probe_pilot.py` construisent l'`Exchange` réel avec des métadonnées locales et n'effectuent plus aucun appel vers Hyperliquid, une doublure réseau stricte faisant échouer toute tentative future.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 0
branches_non_nominales: 1
budget_semantique: 2
---

# Tranche — Les tests du contrat SDK « hors réseau » ne contactent plus le testnet

*GO Vincent 2026-09-17, issue #501. Livraison distincte, tests seulement :
aucun code de production, aucun protocole de trading, aucun comportement
réel ne change. `tests/test_probe_pilot.py` n'est possédé par aucun chantier
actif (vérifié : aucune PR ouverte ni branche récente ne le touche ; la
session produit a confirmé). Base réelle : `a06bbd7`. Aucun appel au testnet
n'est utilisé pour valider la correction.*

## Incertitude décisionnelle réduite

**Les tests qui se disent hors réseau le sont-ils ?** Non : sur la machine de
développement, où les hôtes Hyperliquid pointent vers une adresse morte,
`test_the_agent_address_comes_from_the_real_sdk_wallet` et
`test_the_account_address_is_never_taken_for_the_agent` tombent. Leur
fabrique `_exchange_reel` construit `Exchange` sans `meta` ni `spot_meta`,
et le constructeur du SDK 0.24.0 appelle alors `Info.spot_meta()`, soit
`POST https://api.hyperliquid-testnet.xyz/info {'type': 'spotMeta'}`. En CI,
chaque exécution de l'étape contacte donc le testnet.

## Métrique primaire

Aucune métrique de la machine : l'honnêteté d'une preuve CI (« aucun octet
vers Hyperliquid ») et son indépendance vis-à-vis de la disponibilité du
testnet.

## Chemin nominal

`_exchange_reel` passe `meta={"universe": []}` et
`spot_meta={"tokens": [], "universe": []}` : avec `perp_dexs` absent et
`skip_ws` forcé par `Exchange`, le constructeur ne demande plus rien. Ces
deux tests ne lisent aucune correspondance d'actif ; leurs assertions sur
l'adresse du wallet et le compte maître sont inchangées, comme leurs noms,
que `tests.yml` appelle un par un.

## Chemin d'erreur

Une branche : **un transport réseau tenté** — par `API.post` du SDK ou par
une socket — lève `_ReseauInterdit` en nommant la cible, et la fixture
`sans_reseau` vérifie au démontage qu'aucune tentative n'a eu lieu, même une
que le SDK aurait avalée. Geste : fournir localement ce que le SDK
demandait.

## Interruption

Sans objet : aucun état, aucun fichier, aucune ressource.

## Reprise

Sans objet.

## Surfaces jumelles

`tests/test_wiring_sdk_contract.py` construit le même objet avec ses propres
`META` et `SPOT_META` non vides, car ses tests signent des ordres. Les deux
fixtures restent séparées : l'une a besoin d'un actif, l'autre d'aucun.

## Doubles nécessaires

Une doublure réseau **stricte** : `API.post`, `socket.create_connection` et
`socket.socket.connect` refusent et notent chaque tentative. Aucun faux
serveur, aucune réponse plausible.

## Bloqueur MVP contre dette

**Maintenant** : les deux tests hors réseau, prouvés.

**Dette nommée** : la doublure n'est posée que sur ces deux tests ; les
douze de `tests/test_wiring_sdk_contract.py` restent hors réseau par leur
construction (métadonnées fournies, `post` remplacé), sans doublure socket.
À étendre si un de ces tests change sa construction.

## Tests d'effet attendus

- **Avant correction**, avec la doublure seule : les deux tests tombent sur
  `_ReseauInterdit: POST tenté : https://api.hyperliquid-testnet.xyz/info
  {'type': 'spotMeta'}`, et le démontage constate la tentative — aucune
  requête n'est partie (mesuré le 2026-09-17 avec le SDK épinglé, installé
  par `--no-deps` depuis `deploy/probe-requirements.txt`).
- **Après correction** : les deux tests passent, et `sans_reseau` confirme
  zéro tentative ; les douze tests de `tests/test_wiring_sdk_contract.py`
  passent inchangés.
- Retirer `meta` ou `spot_meta` de `_exchange_reel` → les deux tests
  retombent sur `_ReseauInterdit`.
- `test_a_future_network_attempt_fails_the_offline_test_explicitly` (suite
  ordinaire, sans SDK) : une connexion vers
  `api.hyperliquid-testnet.xyz:443` lève `_ReseauInterdit` au lieu de
  partir ; retirer la doublure le ferait échouer.

## Règle d'arrêt

Si le contrat vérifié (adresse de l'agent = adresse du wallet ; compte
maître jamais pris pour l'agent) ne pouvait plus être observé sans réseau,
l'unité s'arrête et remonte à Vincent — aucune assertion ne s'affaiblit pour
passer.

## Estimation et marges

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 0 | 300 sous la cible | un seul fichier de tests change |
| `branches_non_nominales` | 1 | 7 sur 8 | la tentative réseau |
| `budget_semantique` | 2 | 4 sur 6 | un fichier de tests de taille moyenne dans le diff |
| fichiers | 3 | 9 sur 12 | brief, `tests/test_probe_pilot.py`, marqueur ; le manifeste historique n'empreinte pas ce fichier |

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
