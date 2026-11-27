---
name: capture-ecrans
description: Capturer les écrans d'OpenInterests de façon reproductible — le produit servi (tunnel 8787), les pages de référence épinglées, et leur comparaison au pixel. Utiliser pour toute validation d'écrans, toute revue UX, et pour prouver qu'un changement CSS n'a aucun effet visible.
---

# Capturer les écrans

Un seul outil : `scripts/capture_screens.py`. Il demande Chromium (Playwright) et Pillow : le venv de rendu local
(`~/.cache/openinterests/venv312/bin/python`) les a ; `OI_CHROMIUM` désigne un autre Chromium si besoin.

## Le produit servi

Le tunnel vers le VPS doit tourner (`127.0.0.1:8787`). Puis :

```
~/.cache/openinterests/venv312/bin/python scripts/capture_screens.py live <dossier> [--widths 400,1440]
```

Markets, l'actif BTC (et son menu Stop), Search, Portfolio (et son menu), le journal, Risk, Set my risk, Playbook,
Settings, Notifications. Regarder soi-même chaque image avant d'en parler (skill `revue-produit-ux`, §0).

## Prouver qu'un changement n'a aucun effet visible

1. Avant le changement : `capture_screens.py refs <avant>` puis une seconde fois `refs <avant2>` (quelques pages ont un
   élément vivant qui varie d'une passe à l'autre ; l'horloge est figée, les animations coupées). Chaque page est prise
   remplie — ses `/api/*` servis par la doublure de sa scène (`<page>.part.json`, plan A3), la capture attend que
   `<html data-oi-part="wait">` tombe, sortie 1 sinon —, puis une fois par menu ouvert (puce, filtres, une colonne).
2. Après le changement et la régénération des références (`OI_UX_GOLDENS=write`) : `capture_screens.py refs <après>`.
   Après une validation de Vincent, réépinglage et nommage (`scripts/name_validation.py`) font un seul commit et un seul
   push (skill `livraison`, §4).
3. `capture_screens.py diff <avant> <après> <avant2>` : chaque image doit être identique au pixel à l'une des deux
   passes « avant ». Le code de sortie 1 signale toute différence.

## Ranger

Les captures destinées à Vincent vont dans le dépôt `openinterests-reviews` (dossier du chantier), jamais dans ce dépôt.
