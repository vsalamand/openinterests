# L'autorisation de campagne — l'objet, et les deux commandes

Unité B2. Ce document décrit **ce qu'un opérateur écrit** pour autoriser une
campagne de sonde, et **les deux commandes** qui l'encadrent. Il ne décrit
aucune procédure testnet : celle-ci reste soumise à l'autorisation séparée
de Vincent, et rien de ce qui suit ne touche un réseau.

## Les quatre questions

**Où en est-on ?** Le pilote de campagne et son runner existent et tournent
hors ligne, sur une doublure. **Ils n'ont jamais parlé à un exchange.** Tout
ce qui est prouvé à ce jour l'est contre une doublure stricte : cela établit
l'orchestration — les lignes écrites, les appels émis, les transitions —
et **jamais** ce qu'Hyperliquid répondrait. Aucun résultat hors ligne n'est
une preuve d'exchange.

**Pourquoi cet objet ?** Parce qu'une campagne qui décide elle-même qu'elle
a le droit de tourner n'a pas d'autorisation, elle a une variable. Et parce
qu'une autorisation qui ne nomme pas ce qu'elle autorise autorise tout.

**Et ensuite ?** L'unité C — récupération §6.3 et rejeu §6.5 — est livrée
(`recovery.py`, `flat_proven.py`, `replay.py`). Depuis le 2026-09-18,
l'objet nomme aussi le **commit** (addendum 1.7 du contrat de preuve, §7) :
neuf noms, dont la table ci-dessous fait foi ; le code qui le vérifie est la
livraison qui suit celle-ci.

**Qui décide ?** Vincent, et lui seul, pour l'usage d'une clé et le premier
contact testnet.

---

## 1 · L'objet d'autorisation

Un fichier JSON, **exactement neuf noms**. Un champ de trop est une autorité
que personne n'a relue ; un champ de moins est une contrainte qu'on croyait
posée. Le pilote confronte chacun à ce qu'il va réellement faire, et toute
divergence vaut `NOT_RUN` — pas `BLOCK` : une campagne non autorisée n'a pas
eu lieu, elle ne s'est pas mal passée.

```json
{
  "run": "testnet-1757000000",
  "network": "testnet",
  "account": "0x00000000000000000000000000000000000000c2",
  "commit": "<SHA de quarante caractères de l'arbre où la sonde tourne>",
  "plan_sha256": "<empreinte du plan produit par la sonde>",
  "policy_sha256": "<empreinte de la politique de retrait gelée>",
  "modules_sha256": {
    "execution.py": "<sha256>",
    "flat_proven.py": "<sha256>",
    "hl_transport.py": "<sha256>",
    "identity_check.py": "<sha256>",
    "prelive.py": "<sha256>",
    "probe.py": "<sha256>",
    "probe_pilot.py": "<sha256>",
    "probe_port.py": "<sha256>",
    "probe_run.py": "<sha256>",
    "recovery.py": "<sha256>",
    "safety.py": "<sha256>",
    "transcript.py": "<sha256>",
    "wiring.py": "<sha256>",
    "withdrawal_policy.py": "<sha256>"
  },
  "window": {
    "not_before": "2026-09-08T18:00:00Z",
    "not_after":  "2026-09-08T22:00:00Z"
  },
  "attempt": "tentative-1"
}
```

| Nom | Ce qu'il borne | Ce qu'il empêche |
|---|---|---|
| `run` | la campagne, et une seule | qu'une autorisation serve à la suivante |
| `network` | `testnet` | le mainnet, refusé **avant** toute dérivation, tout signataire et tout transport |
| `account` | le compte interrogé | qu'un rapport parle d'un autre compte |
| `commit` | l'arbre exact — celui que la sonde **lit**, et refuse s'il s'écarte de HEAD hors `data/probe/` | qu'une autorisation signée sur un commit tourne sur un autre : les empreintes de modules bornent ce qui décide, le commit borne tout ce qui a tourné (épingles, tests, documents) |
| `plan_sha256` | le plan exact | que l'autorisation et l'exécution parlent de deux plans |
| `policy_sha256` | la politique de retrait gelée | qu'un octet de politique bouge sans que la porte se ferme |
| `modules_sha256` | tout ce qui décide | qu'une autorisation signée sur un code s'exécute sur un autre |
| `window` | deux instants UTC, `Z` obligatoire | qu'une autorisation devienne un droit acquis |
| `attempt` | un répertoire qui n'existe pas encore | qu'une tentative en écrase une autre |

Les empreintes se lisent avec les fonctions du dépôt — jamais recopiées à la
main :

```python
from openinterests.research.machine import prelive, probe, probe_pilot
sonde = probe.Probe(candidate="M1-C1-V2", network="testnet", account="0x…")
sonde.plan_sha256          # plan_sha256
prelive.policy_digest()    # policy_sha256
probe_pilot.modules_digest()  # modules_sha256
```

## 2 · Le désarmement — l'acte d'opérateur

Il vit **hors du pilote**, dans `scripts/machine/probe_unblock.py`, que le
pilote n'importe pas et ne peut pas appeler. C'est tout ce qui sépare un
coupe-circuit d'une variable : un pilote capable de lever le sien n'en a
pas.

```
python scripts/machine/probe_unblock.py \
    --journal    data/probe/journal.jsonl \
    --candidate  probe:testnet:M1-C1-V2 \
    --run        testnet-1757000000 \
    --why        "campagne L3 autorisée par Vincent, fenêtre du 2026-09-08"
```

Elle **nomme la campagne**. Un désarmement anonyme traînant dans un journal
autoriserait la suivante, et celle d'après. Le pilote exige que le
**dernier** événement du journal soit ce désarmement-là : un désarmement
suivi d'un réarmement est un coupe-circuit **armé**, et c'est exactement
l'état dans lequel une campagne précédente laisse le journal.

## 3 · Ce que le pilote fait de tout ça

1. Il lit l'autorisation et la confronte — **avant** de construire quoi que
   ce soit. Divergence, expiration, tentative existante, désarmement absent
   ou d'une autre campagne → `NOT_RUN`, **zéro transport**.
2. Il ouvre la tentative : un `genesis` portant l'empreinte du plan que
   l'autorisation nomme et que le rapport publiera. **La même partout.**
3. Il exerce les dix procédures — une par scénario, table fermée, aucune
   facultative — en pilotant `Executor` et `Safety` par le port de B1.
4. Il appelle la porte de retrait **exactement une fois**.
5. Il met à plat par `safety.py`, et **réarme**. Toute sortie — campagne
   entière, blocage, exception, interruption — passe par le même chemin :
   aucun état terminal ne garde l'autorisation active.
6. Il relit le répertoire et publie. `RUN` exige, par scénario prévu, une
   **issue durable et relue** — des appels, chacun relié par son identité à
   une réponse ou à une absence de réponse explicite. Il ne veut jamais dire
   « l'API est validée », et jamais `PASS`.

Un scénario dont le prédicat est **faux** est un **résultat** : classé,
réconcilié, revenu plat, il laisse la campagne continuer. Ce qui l'arrête
est l'**inconnu** — réponse illisible, ordre peut-être vivant, mise à plat
non établie.

## 4 · Ce que cette unité ne fait pas

Aucune clé, aucun `.env`, aucun appel Hyperliquid, aucun testnet, aucun VPS,
aucun capital. Aucun retrait réel. La récupération après redémarrage (§6.3)
et le rejeu (§6.5) forment l'**unité C**, obligatoire avant testnet.
