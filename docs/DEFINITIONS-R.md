# Définitions canoniques · 1R et R réalisé (phase 1g)

Version 1.0, 2026-08-30. Source : docs/PRODUIT-ROADMAP.md (partie 2),
reprise mot pour mot. **Une seule définition dans tout le projet. Ce
fichier ne change plus sans nouvelle version du protocole** (invariant
10) : son sha256 est épinglé par `tests/test_definitions_r.py` — toute
modification casse le test, et la seule sortie légitime est une version
1.1 hachée, pré-enregistrée, qui invalide les résultats obtenus sous la
1.0.

## 1R

**1R** = la perte maximale théorique d'une position individuelle au
stop, dans la politique de gestion, avant corrélation et avant
exécution.

## R du portefeuille

**R du portefeuille** = somme des R des positions ouvertes, ajustée par
la matrice de corrélation.

## R réalisé

**R réalisé** = PnL net effectivement réalisé, divisé par le risque R
initial. Le PnL net inclut : frais maker ou taker, **funding**, fills
partiels, écart entre mark price et prix d'exécution, fermeture forcée
éventuelle, et coûts de transfert ou conversion s'il y en a.

**Note funding, vérifiée dans la documentation Hyperliquid.** Le funding
y est payé **toutes les heures**, à un huitième du taux 8h calculé, avec
une composante d'intérêt fixée à 0,01% par 8h soit 0,00125% par heure.
Le paiement se calcule sur le prix oracle spot, pas sur le mark price.
Le cap est de 4% par heure.

Conséquence pour un système intraday : une position qui ne franchit
aucune frontière horaire ne paie pas de funding, et une position tenue
une à deux heures en franchit une ou deux. En régime normal le montant
est négligeable devant 1R. En régime de funding extrême il ne l'est
plus, et ces régimes sont précisément ceux de positionnement encombré
que les setups de liquidation ciblent. Le funding entre donc dans le
calcul du R réalisé, sans exception.

## Ce que le code mesure aujourd'hui, et l'écart assumé

Le pipeline actuel journalise `r_gross` (replay.walk) et soustrait
`FRICTION_R = 0.20` par fill à l'analyse — un MODÈLE de friction, pas
une mesure. Le R journalisé aujourd'hui n'est donc PAS le « R réalisé »
défini ci-dessus : il lui manque le funding, les fills partiels et
l'écart mark/exécution, qu'aucun ordre réel n'a encore permis de
mesurer. C'est l'observation centrale de la roadmap (« le R papier est
un estimateur non calibré ») : la sonde de friction (phase 2) borne
l'écart, le micro-live (phase 9) le mesure. Jusqu'à la phase 9, tout R
publié est un R papier net du modèle de friction, et se nomme comme tel.
