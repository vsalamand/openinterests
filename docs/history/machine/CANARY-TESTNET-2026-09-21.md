# Premier canary testnet approuvé par Telegram — rapport, 2026-09-21

**Verdict : PASS** (`data/canary/testnet/2026-09-21/tg1/CANARY-REPORT.json`,
sha256 `cd20f5a7…`) — les quatorze critères C1–C14 établis, aucun inconnu
résiduel. L'exchange confirme l'absence finale de position et d'ordre
ouvert. Testnet seul : aucun mainnet, aucun capital réel, aucune clé
maîtresse. Le prochain acte est le gate de capital.

## Ce qui a tourné

| run | rôle | plan (empreinte) | verdict |
|---|---|---|---|
| `hd1` | GO à empreinte divergente | `6e74a15d…` | refus nommé « empreinte du GO ≠ empreinte du plan — aucun envoi (C2) », code 2, aucun ordre, journal réarmé |
| `sc1` | scènes déterministes : refus, clic tardif, expiration | `f7cfa5b6…` | **NON OUVERT**, conforme au plan : fiche 1 refusée, fiche 2 cliquée hors fenêtre (aucune ligne), fiches 2 et 3 expirées ; aucune ouverture ; critères requis sans exécution établis |
| `tg1` | **run nominal**, approuvé par Vincent dans Telegram | `02150554…` | **PASS**, C1–C14 établis |

Plans et politiques : `docs/machine/canary/2026-09-21/`, pré-enregistrés
(`canary-testnet-2026-09-21`, #557). Code exécuté : `d4fee06` sur le VPS
d'exécution, clone jetable vérifié contre l'API GitHub. GO : une fenêtre de
deux heures (16:51Z → 18:51Z), run de suite sur le compte déjà approvisionné
(`deposit_amount` 0, solde attendu 99,941808 USDC), fichiers publiés à côté
des runs.

## Le parcours de `tg1`, relié par ses identités durables

| étape | observé |
|---|---|
| porte de retrait (C1) | `refused_permission` sur un appel réel, politique qualifiée (#548) |
| dépôt (C3) | 99,941808 USDC lu = attendu |
| intention | `canary-tg1-1`, BTC LONG 0,00012, limite 86 977, message Telegram 77 |
| décision | Approve puis Confirm de Vincent → `approuvée` `a9268bff…`, `publiée` `92503780…` ; accord consommable à 17:16:54Z |
| ouverture | cloid `0x30599132…`, oid `60678275232`, exécuté à l'envoi, fill 0,00012 à 86 525 |
| protection (C6) | stop reduce-only cloid `0x3d22bd5a…`, oid `60678276870`, déclenchement 84 795 = prix exécuté − 2 %, sur la position relue, accepté au premier essai |
| sortie (C7) | reduce-only cloid `0x43efd587…`, oid `60678280438`, fill 0,00012 à 86 524 |
| mise à plat (C8) | `flat`, aucun ordre en vol ; les trois identités réconciliées |
| lectures finales (C9) | deux lectures à 5 s : position 0, ordres ouverts 0, fills inconnus 0, cinq fills historiques |
| comptes (C10) | P&L net −0,009464 USDC (deux frais taker de 0,004672, clôture −0,00012), écart de rapprochement 6·10⁻¹⁵ |
| coupe-circuit (C11) | armé en tête du segment, un désarmement d'opérateur au nom de `tg1`, réarmé en fin |
| hors plan (C12) | deux ordres, instrument et taille du plan, une ouverture sur deux |

Exposition 3,7 s ; perte maximale 0,009464 USDC testnet. État relu sur
Hyperliquid à 17:17:40Z : aucune position, aucun ordre ouvert, valeur du
compte 99,932344 USDC.

## Deux défauts corrigés avant tout ordre réel

- **La commande ne construisait pas l'émetteur Telegram** (#555) : elle le
  construit désormais depuis l'environnement du récepteur, avec refus nommés
  (répertoire du run ≠ celui du récepteur, approbateur ≠ identité admise,
  politique scriptée à côté de Telegram).
- **Les fills récents des sondes du même compte bloquaient un canary à
  journal neuf** (#556) : reproduit hors ligne, un coin devenait
  indéterminé et la mise à plat gardait les stops — le stop réel serait
  resté ouvert. Le journal du canary prolonge désormais celui de la
  campagne précédente du compte ; ses critères et ses comptes se jugent sur
  son propre segment. Journaux : `hd1` neuf ; `sc1` prolonge la sonde
  `testnet-l3-retrait-20260921` ; `tg1` prolonge `sc1`.

## Le service Telegram

Service `openinterests-approval` existant, repointé pour le seul run `tg1`
sur un répertoire neuf (pour ne pas mêler ses registres à ceux de la
répétition du jour), puis rendu à son répertoire d'origine :
`/etc/openinterests/approval.env` est revenu octet pour octet à son état
initial, le service est actif. Aucune autre modification du VPS ; crontab,
`cron.d`, timers et unité identiques avant et après ; répertoires
temporaires et secrets supprimés ; aucun secret (clé d'agent, jeton du bot)
dans les 18 fichiers publiés.

## Limites résiduelles

1. **Testnet n'est pas mainnet** : prix, frais, latences et réponses ne
   valent que pour testnet.
2. **Un seul aller-retour nominal**, BTC LONG, notionnel minimal : ni le
   stop déclenché, ni une sortie par le stop, ni un kill ne sont exercés.
3. **Le stop n'a pas eu à être annulé** : à la sortie reduce-only, l'exchange
   ne l'a plus rendu ouvert (`stops_annules` vide, `openOrders` vide aux
   deux lectures) ; le chemin d'annulation explicite d'un stop vivant reste
   prouvé hors ligne seulement.
4. **La porte de retrait est qualifiée pour cette clé d'agent testnet** ;
   elle se requalifie sur l'agent du compte de capital.
5. **Mutations ciblées seulement** ; la campagne exhaustive et la revue
   indépendante se font sur le release candidate du gate de capital.

## Décision suivante

Le **gate de capital** : revue indépendante, campagne exhaustive de
mutations sur le release candidate, requalification de la porte sur le
compte de capital, puis la décision de Vincent d'autoriser ou non le
premier capital réel.
