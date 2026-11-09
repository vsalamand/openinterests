---
resultat_executable: L'inventaire VPS rend volumes, comptes et fraîcheur par collecte sans publier aucune sortie arbitraire.
source_autoritative: docs/BRIQUES.md
lignes_production_estimees: 0
branches_non_nominales: 3
budget_semantique: 2
---

# Tranche — inventaire VPS à sorties bornées

## Incertitude décisionnelle réduite

Quelles tâches tournent réellement sur le VPS, et ce que chaque collecte
occupe et date. Le registre `docs/BRIQUES.md` déclare trois collectes
« irremplaçables » sans qu'aucune mesure ne les chiffre. Tant que ce
chiffre n'existe pas, tout arbitrage sur leur arrêt se prend à l'aveugle.
L'inventaire actuel ne peut pas y répondre : son listing filtre sur trois
préfixes legacy et ignore les collectes du produit actuel.

## Métrique primaire

Aucune métrique produit. Cette unité protège la règle de conservation des
briques : elle fournit la mesure sans laquelle une mise en réserve
réversible ne peut pas être distinguée d'une perte irréversible.

## Chemin nominal

`workflow_dispatch` manuel. SSH sous `VPS_USER`, lectures uniquement.
Trois sections distinctes en sortie : tâches installées (cadence + script),
état des services (unité + état), fraîcheur des données (par collecte :
nombre de fichiers, volume, date de dernière écriture). Aucune commande
n'écrit, n'arrête, n'installe ni ne synchronise.

## Chemin d'erreur

Secret `VPS_SSH_KEY` absent : `exit 1` immédiat, rien n'est interrogé —
comportement existant, conservé. Action de l'opérateur : renseigner le
secret.

## Interruption

`timeout-minutes: 10` borne le job. Une coupure SSH en cours de session
laisse la sortie partielle : chaque section est précédée de son titre, donc
une section absente se lit comme absente et non comme vide. Le VPS n'est
pas modifié, il n'y a rien à défaire.

## Reprise

Relancer le `workflow_dispatch`. L'opération est idempotente par
construction : lecture seule, aucun état conservé entre deux runs.

## Surfaces jumelles

Le même fait « ce que le VPS exécute » est tenu à deux endroits : les
installateurs du dépôt (`deploy/*.sh`, `setup-exp3.sh`) qui DÉCLARENT, et
la crontab de la machine qui DÉCIDE. Cette unité ne réconcilie pas les
deux — elle rend la seconde lisible pour que l'écart devienne visible.
Aucun second inventaire n'est créé ; le workflow existant est ajusté.

## Doubles nécessaires

Aucun. L'unité ne contient pas de logique testable hors machine : elle
n'exécute que des commandes de lecture sur un hôte distant réel. Un double
du VPS mentirait sur la seule chose mesurée.

## Bloqueur MVP contre dette

Ni l'un ni l'autre du chemin produit. C'est le préalable mesuré à un
arbitrage de Vincent sur les collectes. Dette déclarée et assumée :
l'inventaire reste partiel sur le coût réel (aucun coût par processus
n'est mesurable par ces commandes) et muet sur les consommateurs externes.
Fermeture : l'arbitrage lui-même, hors de cette unité.

## Tests d'effet attendus

Aucun test unitaire : un workflow SSH ne s'exécute pas en suite locale.
La propriété qui compte est vérifiable par relecture du diff et tombe si
elle disparaît : aucune commande distante n'émet de sortie non filtrée.
Concrètement — `tail` sur un journal, `systemctl status` (qui imprime
`ExecStart` et l'environnement) et `crontab -l` brut sont absents du
fichier. Leur réapparition est visible dans un diff de six lignes.

## Règle d'arrêt

Si borner les sorties exige de parser la crontab au point de rendre la
cadence ou le script illisibles, l'unité s'arrête : un inventaire dont on
ne peut pas lire ce qui tourne ne réduit aucune incertitude, et il vaut
mieux ne rien lancer que lancer une mesure qu'on devra refaire.
