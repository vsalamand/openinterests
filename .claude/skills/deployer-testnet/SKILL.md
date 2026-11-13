---
name: deployer-testnet
description: Déployer un commit exact de main sur le VPS Testnet (paquet git, avance rapide seule, relance des services longs, contrôles). Couvert par l'autorisation permanente de Vincent du 2026-11-09 — jamais compte, Mainnet, capital ni secret.
---

# Déployer sur Testnet

Le VPS ne peut pas lire GitHub (son jeton est refusé) : les commits partent en paquet git. Tout est dans
`scripts/deploy_testnet.sh`.

```
OI_VPS=<user@host> scripts/deploy_testnet.sh <sha-de-main>
```

`OI_VPS` vit dans `.claude/settings.local.json` (`env`), jamais dans le dépôt.

## Avant

- Le SHA est mergé sur `main` (le script le vérifie et refuse sinon).
- Une PR qui touche `deploy/` reste à ratifier avant merge (`docs/LIVRAISON.md`, « Merger ») ; ce skill ne déploie que
  `main`.

## Ce que fait le script, et quand il s'arrête

1. Refus si le SHA n'est pas sur `origin/main`, ou si le commit servi n'en est pas un ancêtre (pas d'avance rapide).
2. Paquet des commits manquants, copié, vérifié, récupéré ; refus si le commit récupéré n'est pas le SHA.
3. Avance rapide, dernière ligne du journal du négociant affichée, relance des services longs.
4. Contrôles : services actifs, registre d'incidents (`incidents.py check`), pages servies à 200.

## Après

Relire ensuite, en lecture seule, les parcours que la livraison change sur le produit servi : il doit être le résultat
validé (`docs/LIVRAISON.md`, « Les contrôles de parcours, systématiques ») ; aucun ordre, aucune opération réelle de
plus. Rapporter à Vincent le SHA servi et les contrôles ; si un contrôle échoue, revenir au commit précédent par le même
script (il refuse un retour en arrière : faire alors `git -C /root/openinterests reset --hard <précédent>` sur le VPS,
couvert par « retour à la version précédente en cas d'échec », puis relancer les services) et le dire.
