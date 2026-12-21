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
- Ce skill ne déploie que `main`.

## Ce que fait le script, et quand il s'arrête

1. Refus si le SHA n'est pas sur `origin/main`, ou si le commit servi n'en est pas un ancêtre (pas d'avance rapide).
2. Paquet des commits manquants, copié, vérifié, récupéré ; refus si le commit récupéré n'est pas le SHA.
3. Avance rapide, dernière ligne du journal du négociant affichée, relance des services longs.
4. Contrôles : services actifs, registre d'incidents (`incidents.py check`), pages servies à 200.

Produit Testnet arrêté (`deploy/testnet-stop.sh`, son état sur le VPS) : l'étape 2, puis la veille de Mainnet jouée
une fois sur le nouveau code (`--dry-run`), retour au commit servi si elle échoue (code 1) ; aucune unité démarrée ni
relancée. État illisible (ssh en échec) : refus avant tout changement. Pour un essai d'ordres : `testnet-stop.sh restore` sur le VPS, puis `stop` après.

## Après

Relire ensuite, en lecture seule, les parcours que la livraison change sur le produit servi : il doit être le résultat
validé (skill `qualite`, §5) ; aucun ordre, aucune opération réelle de
plus. Rapporter à Vincent le SHA servi et les contrôles ; si un contrôle échoue, revenir au commit précédent par le même
script (il refuse un retour en arrière : faire alors `git -C /root/openinterests reset --hard <précédent>` sur le VPS,
couvert par « retour à la version précédente en cas d'échec », puis relancer les services) et le dire.

**Le harnais de la relecture bloque les écritures vers le produit, jamais les lectures de Hyperliquid** (Vincent,
2026-11-14). Il refuse toute requête non-GET vers `127.0.0.1`, c'est-à-dire tout envoi au produit servi. Il laisse
passer les lectures publiques de Hyperliquid, qui sont des POST sur `/info` (bougies, prix). Sans elles, le graphique
retombe sur d'anciennes bougies conservées et la relecture conclut à un faux défaut ; c'est arrivé sur 71dc8b25.
Dans Playwright : `page.route("**/*", lambda r: r.abort() if r.request.method != "GET" and "127.0.0.1" in r.request.url
else r.continue_())`.
