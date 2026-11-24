# Machine de développement éphémère (Scaleway)

> **Quand une campagne de mutations se lance (réforme du 2026-09-21,
> décision Vincent).** Jamais pour une PR ordinaire : la suite rapide de la
> CI suffit hors capital, et un changement testnet exige seulement les
> mutations ciblées du défaut (`scripts/mutate_execution.py --check` et les
> tests nommés). La campagne complète se lance à trois moments — avant le
> premier capital réel, avant une hausse matérielle de capital, après une
> modification des protections de capital et avant leur usage réel — sur le
> SHA candidat, et son rapport `docs/machine/MUTATION-EXECUTION.json` nomme
> ce SHA. Règles : `docs/LIVRAISON.md`.

*Décision Vincent 2026-09-16 : les tests lourds et les campagnes de mutations
ne tournent plus sur le Mac. Scaleway est retenu. Aucune machine permanente :
une machine se crée au début du travail et se supprime à la fin.*

**Ce que c'est.** Une instance Scaleway PRO2-S (8 vCPU, 32 Go, disque 40 Go,
Paris 1) dans le projet `openinterests-dev`, isolé de la production. Elle
porte Python 3.12, un Chromium réel, Claude Code, et le dépôt au SHA exact que
GitHub sert. Elle ne voit **aucun** secret de production, de trading ou de
Telegram, ne touche jamais le VPS, et ne peut joindre aucun exchange : les
noms d'hôte Hyperliquid y pointent vers une adresse morte.

**Ce qu'elle coûte.** 0,234 €/h hors TVA (instance 0,223 + IPv4 0,005 +
disque 0,005), facturé à l'heure entamée. Une session de 2 h ≈ 0,56 € TTC.
Cible 0–5 €/mois, soit environ 7 à 8 sessions ; plafond 10 €/mois.

**La campagne complète se lance sur 24 vCPU** : `OI_DEV_TYPE=COMPUTE3-X24C-48G`
(24 vCPU dédiés, 48 Go ; 0,702 €/h HT l'instance, 0,854 €/h TTC avec IP et
disque), le moins cher par heure-travailleur à 24 le 2026-11-24, et
`--workers 24`. Mesuré ce jour-là sur `ad5f2dfc` : aucune mutation plus lente
qu'à six travailleurs, 22 Go de mémoire au plus, campagne projetée à ≈ 3,8 h
contre 13,9 h à six — le même prix, presque quatre fois plus tôt. Avec les
tests de rendu désormais exécutés (+15 % sur la suite du chemin d'ordre,
mesuré sous `oi` le même jour) : ≈ 4,3 h, cinq heures facturées. Le type
choisi se repasse à `cost`, qui le lit dans `OI_DEV_TYPE`.

## La session, depuis le terminal du Mac

```
S=scripts/devbox/oi-dev.sh
$S up              # crée la machine ; bail par défaut 55 min (max 240)
$S provision       # met main de GitHub dessus (SHA vérifié) et installe tout
                  # (attente bornée ; une machine jamais joignable est à
                  #  fermer par 'close' — elle reste facturée sinon)
$S ssh             # un shell ; puis `claude` (première fois : /login)
$S ssh 'cd openinterests && …'      # ou une commande
$S fetch ma-branche                 # rapatrie une branche committée là-bas
git push origin ma-branche          # GitHub reste la source
$S campagne <nom> -- <commande>   # UNE campagne dans la session en cours
$S close           # fin de session : supprime tout, puis clôt le registre
$S down            # supprime instance, IP, volume — et prouve le projet vide
$S cost            # durée réelle et coût de la session
```

`provision autre-branche` installe une branche **déjà poussée** : une machine
repart toujours de GitHub (`docs/LIVRAISON.md`, « Où vit le travail »).

## Une session, plusieurs campagnes

*Décision Vincent 2026-09-17 : Scaleway facture à l'heure entamée, et une
instance par campagne coûtait une unité par campagne — quatre instances en
une soirée pour deux heures de calcul. L'unité économique est la
**session**.*

`up` l'ouvre et écrit son registre dans
`~/.cache/openinterests/devbox/session.json` — identifiant, ressources,
début réel de facturation, expiration, état, campagnes, compteur, verrou ;
`close` la ferme. Bail par défaut, marge de nettoyage, borne d'orphelin et
plafond de prolongation sont écrits **une seule fois**, dans
`scripts/devbox/session.py` ; ce document ne les recopie pas.

Dans la session :

- **une seule campagne à la fois** : le verrou est le registre, pas une
  intention ;
- **le travail temporaire va en mémoire** : le `TMPDIR` d'une campagne est
  `/tmp/oi-campagne-<nom>`, sur le tmpfs, jamais sur le disque du serveur —
  qui est un volume réseau où une campagne attend ses écritures (mesuré
  neuf fois plus lent le 2026-09-18, campagne inutilisable) ;
- **la commande distante tourne en `set -eo pipefail`** : sans `pipefail`,
  un `| tee | tail` chez l'appelant ne rend que le statut du dernier
  maillon, et une campagne morte était enregistrée `succes` ;
- **un arbre de travail neuf** par campagne (`/root/campagnes/<nom>`), un
  `TMPDIR` propre — exporté, donc valable pour toute une commande composée —,
  les `__pycache__` retirés : réutiliser la machine ne vaut **jamais**
  réutiliser une preuve (familles d'empreintes plus bas) ;
- **`campagne <nom> --oi`** lance la commande sous l'utilisateur non-root
  `oi`, dans un clone autonome `/home/oi/campagnes/<nom>` : c'est ainsi que
  tournent la suite et la campagne de mutations. En root, tout dossier est
  inscriptible et `orders/mainnet_go.py` refuse la version installée : le
  socle du chemin d'ordre était rouge sur 26 tests (`ad5f2dfc`, 2026-11-24) ;
- **une campagne n'est admise que si elle tient** : la fenêtre restante
  couvre sa durée bornée ET la marge de nettoyage. On ne tue jamais une
  campagne pour tenir l'heure : on refuse de la démarrer trop tard ;
- **`OI_DEV_NO_REUSE=1`** rétablit une instance par campagne, créée puis
  détruite : le mode de sécurité, et le retour arrière. Il n'est jamais
  bloqué par le registre : sur un projet prouvé vide, il clôt lui-même une
  session restée ouverte — sinon il ne débloquerait rien le jour où la
  réutilisation coince.

**L'expiration ne se prolonge jamais en silence.** `$S prolonger <min>
<motif>` est bornée (60 min par appel), exige un motif, l'enregistre, et
déplace ensemble le registre, l'étiquette `expires=` du balayeur et la garde
locale — hors campagne seulement. `session.py prolonger` seul ne déplace que
le registre : la garde supprimait alors la machine à l'ancienne échéance. `close` reste le geste normal
dès qu'aucune campagne n'est attendue ou qu'une panne a compromis
l'isolation : une heure payée n'autorise pas une machine inutile.

**Le balayeur distingue une session vivante d'une orpheline.** `campagne`
pose sur le serveur les étiquettes `campagne=` et `heartbeat=`, parce que
le balayeur ne lit que Scaleway. Il ne supprime jamais une campagne au
battement valide avant l'expiration ; il supprime une session au battement
figé — propriétaire disparu — sans attendre son bail ; l'expiration
absolue l'emporte toujours. Il supprime aussi les images, qu'une machine
réutilisée peut produire.

**Aucune panne n'est avalée.** Verrou non posé : rien ne démarre
(`verrou-non-pose`) ; battement en échec, étiquette ou registre : boucle
arrêtée, panne écrite dans `$STATE/battement`, campagne `battement-perdu` ;
levée refusée : `verrou-non-leve` ; les causes s'ajoutent, la première en
tête. `Ctrl-C`, `TERM` ou `HUP` relâchent le registre (`interrompue`) et
tuent le battement. `up` refuse d'écraser une session non `inactive` ;
`close` solde un verrou dont le détenteur est mort (`abandonnee`) sans
effacer l'histoire, et ne supprime rien sans avoir lu quoi nettoyer.

**Ce que le mécanisme ne garantit pas** (dettes nommées le 2026-09-18) :
`ssh` sans pseudo-terminal : une interruption locale ne tue pas la commande
distante (le prochain `campagne` du même nom repart d'un arbre neuf) ; une
requête `scw` du battement déjà émise peut re-poser `campagne=` après la
levée du verrou (lue orpheline au bout de la borne, jamais au-delà du
bail) ; un `kill -9` pendant une écriture du registre laisse un `tmp*`
inerte à côté de `session.json`.

**Comptabilité.** `cost` rend le coût de la SESSION (heures entamées, IP,
volume au prorata), jamais un coût par campagne. Le rapport détaillé est
la livraison suivante (Vincent, 2026-09-17).

## Lancer les validations

Depuis le Mac, par `campagne <nom> --oi` — sous l'utilisateur non-root `oi`,
jamais en root (plus haut) :

La suite n'est définie qu'à un endroit exécutable : l'étape « Run the
suite » de `.github/workflows/tests.yml`. La commande ci-dessous en reprend
la sélection ; l'interprète de campagne porte les paquets de la voie
navigateur de la CI (`tests/test_devbox_campagne.py` le vérifie), Playwright
à la version des navigateurs que `provision.sh` installe.

```
# la suite, comme la CI
# (par `uv run`, qui installe aussi les dépendances de pyproject.toml — la
# suite en importe, l'interprète de campagne non : revue Codex de 5df65afe)
$S campagne suite --oi -- 'UV_PYTHON_INSTALL_DIR=/opt/uv-python uv run --python 3.12 --with pytest --with pyyaml --with playwright==1.62.0 --with pillow python -m pytest tests -q -rs -m "not sdk_contract"'
# la campagne de mutations — Python 3.12 sans le SDK, avec Playwright,
# PYTHONPATH relatif ; l'interpréteur a un chemin fixe, donc la même
# commande REPREND une campagne interrompue. Rapatrier ensuite
# /home/oi/MUTATION-EXECUTION.json vers docs/machine/. `up` borne le bail à
# 240 min et l'admission veut la durée plus 5 min de nettoyage : prolonger
# d'abord, de quoi couvrir la campagne et sa marge.
OI_DEV_TYPE=COMPUTE3-X24C-48G $S up 240 && $S provision <branche>
$S prolonger 60 "campagne complète de qualification de <sha>"
caffeinate -i env OI_DEV_CAMPAGNE_MIN=270 $S campagne qualif --oi -- \
  'PYTHONPATH=src /home/oi/venv-campagne/bin/python scripts/mutate_execution.py --workers 24 --timeout-seconds 900 --out /home/oi/MUTATION-EXECUTION.json > /home/oi/qualif.log 2>&1'
```

Un test de rendu ignoré n'est pas neutre : une mutation que seul un rendu
tue survit alors. Le 2026-11-24, sans Playwright dans l'interprète, la
mutation du JavaScript du graphique (`market/chart.py`) a survécu à
l'essai.

`/tmp` y est en mémoire : sur le disque réseau, la campagne attendait ses
écritures et tournait douze fois plus lentement.

**Valider l'outil et chiffrer la campagne avant de la payer** (Vincent,
2026-11-22) : un essai court, réparti sur les fichiers mutés des deux portées,
rend le classement (tuées, erreurs, survivantes) et la durée projetée de la
campagne complète (`projection` du rapport) ; il ne publie jamais l'officiel.

```
$S campagne essai --oi -- 'PYTHONPATH=src /home/oi/venv-campagne/bin/python scripts/mutate_execution.py --workers 24 --per-scope 24 --timeout-seconds 900 --out /home/oi/ESSAI.json'
```

Trois issues par mutation : **tuée** (un test échoue), **erreur** (rien
n'échoue, des tests ne s'installent pas — une mutation qui casse un import,
ou l'outil), **survivante**. Cinq erreurs de suite dans des fichiers
différents arrêtent la campagne, indéterminée (une panne d'outil) ; une
erreur n'est jamais reprise d'un journal. Les socles de tous les arbres tournent
côte à côte. La commande `campagne` pose `ulimit -n 65536` (le 2026-11-22,
la limite de 1 024 du système a fait tomber la suite de référence).

**La clé SSH** de la machine (`~/.ssh/openinterests_dev`) a une phrase
secrète : après un redémarrage du Mac, l'agent est vide et `provision`
échoue en « jamais joignable » alors que le serveur accepte la clé. Vincent
la recharge (`ssh-add --apple-use-keychain ~/.ssh/openinterests_dev`), ou,
avec son accord, une clé éphémère sans phrase est posée par l'étiquette
Scaleway `AUTHORIZED_KEY=` et effacée avec la machine.

## Charge simulée

*Usage nouveau de la même machine, dans la même enveloppe (amendement 3.3
du mandat bêta, point 6 ; plan A8 de la charge simulée) : aucun achat.*

Les services du VPS tels que `deploy/` les décrit sont rejoués sur une copie
du code et des données de marché du VPS, devant un faux Hyperliquid
(`scripts/load/`). Ce qui tourne et où :

- **les unités**, lues dans `deploy/` et écrites réécrites dans
  `/run/systemd/system` (rien ne survit au `down`), sous leurs noms de
  production ; la seconde copie (la copie Testnet) sous
  `openinterests-b-…`, ses ports décalés de 1 000. Le négociant, son flux,
  sa surveillance, les alertes, le battement et l'admin sont exclus, chacun
  avec sa raison (`scripts/load/units.py`) ;
- **la racine** `/srv/oi-bench`, sur le disque de la machine (hors du
  tmpfs, qui fausserait la mémoire) : `venv`, `guard`, `fixtures`,
  `a/` et `b/` (code par `git archive`, données, faux fichiers
  d'environnement), `registry/` ;
- **l'espace réseau** `oi-bench`, interface locale seule, partagé par les
  unités et le faux Hyperliquid ; chaque processus Python charge le garde
  (`sitecustomize`) qui refuse et inscrit toute connexion hors de
  l'interface locale ; les quatre préfixes de production sont
  inaccessibles, rien n'est inscriptible hors de la racine ;
- **la tranche** `oibench.slice` : un cœur (`AllowedCPUs=0`), sans swap,
  sa mémoire = 961 Mo moins ce que le VPS porte et que le banc ne rejoue
  pas, lu sur le VPS en lecture seule (`bench.py vps-footprint`) ;
- **l'instantané** : pris depuis le Mac par liste fermée
  (`scripts/load/snapshot.py`) — captures, bougies, faits de Markets,
  livre d'idées, documents des stratégies ; jamais un compte,
  `following.json`, `reads/`, une préparation ou un état du négociant.
  Il disparaît avec la machine.

```
python3 scripts/load/snapshot.py root@<vps> snapshot.tar     # Mac, lecture seule
python3 scripts/load/bench.py vps-footprint root@<vps>        # Mac, lecture seule
scp snapshot.tar sur la machine, puis sur elle :
python3 scripts/load/bench.py prepare --snapshot snapshot.tar --envs a,b --accounts 0 --slice-bytes <octets>
python3 scripts/load/bench.py run --minutes 65 --out /root/n0.json   # couvre :02 et :20, sinon invalide
python3 scripts/load/bench.py clean
```

**La charge à 30 comptes** (`scripts/load/charge.py`, mandat §11.3.4) tourne
avec `/root/venv-charge` (SDK épinglé et test runner, créé par `provision`),
dans une tranche d'un cœur à la mémoire du VPS moins ce que la charge ne
rejoue pas (`bench.py vps-footprint`, lecture seule) :

```
systemctl set-property --runtime oiload.slice AllowedCPUs=0 MemoryMax=<octets> MemorySwapMax=0
PYTHONPATH=src /root/venv-charge/bin/python scripts/load/charge.py --out /root/CHARGE --accounts 30 \
  --crypto real --sidecars --disk-mb 256 --cap-after open \
  --wrap "systemd-run --quiet --scope --slice=oiload.slice"
```

`--cap-after open` mesure les sorties sur des positions ouvertes ; le défaut
(`onboard`) applique le plafond dès la connexion et n'ouvre aucune position
(2026-11-22 : un 95e centile « vert » mesuré sur des refus). Rapatrier tout
le dossier de sortie **avant** de supprimer la machine, `service.log` compris
(il est sur l'image disque de `--disk-mb`).

`prepare --offset-b <minutes>` décale les passes horaires de la seconde copie
(la passe des faits, le moteur) sur le banc seulement, pour mesurer les
lectures de deux environnements décalés ; `deploy/` n'en est pas touché.
Une passe est comptée par invocation de son unité (`INVOCATION_ID` du
journal), jamais par la ligne « Consumed … CPU time », que systemd n'écrit
qu'au-delà d'une seconde de CPU.

Le coût est celui de la session (`$S cost`), dit avec chaque mesure ; le
temps de disque n'est pas transposable au VPS (volume réseau), seuls les
octets le sont.

## Reprendre une campagne interrompue

La même commande, relancée vers la même destination, reprend les mutants
déjà terminés — ou refuse toute reprise et repart de zéro, en nommant ce qui
a changé. La clé de reprise tient en six familles : `arbre`, `catalogue`,
`commande`, `harnais`, `configuration`, `environnement`. Autrement dit : les
fichiers de l'arbre copié, les mutations au programme, l'interpréteur et ses
arguments, les octets du harnais, le délai, l'échantillon et le nombre de
travailleurs, puis l'environnement, la version de Python et la plateforme.
Un interpréteur dont le chemin change à chaque lancement (`uv run --with`)
change la commande : d'où le venv au chemin fixe.

L'arbre de campagne est un dépôt git jetable, créé **sans maintenance
automatique** (`maintenance.auto`, `gc.auto`, `gc.autoDetach` à zéro) :
depuis git 2.50, un `commit` peut laisser un processus détaché écrire dans
`.git/objects` après coup, et le nettoyage du répertoire temporaire court
alors contre lui.

**Limite observée** : le journal de reprise est lié à la destination
(`--out`) et vit dans `/home/oi/.cache/openinterests/campagne-reprise/` **sur la
machine**. Il disparaît avec elle à `down`. **Aucune reprise entre deux
sessions de machine n'est promise** : une campagne interrompue se reprend
dans la même session, ou se relance entière.

**Deux pièges d'usage, constatés le 2026-09-18.** La sortie du harnais
passée dans un `tee` est tamponnée : pour suivre l'avancement, lire
`/home/oi/.cache/openinterests/campagne-reprise/*.jsonl` sur la machine. Et un
`pkill -f "scripts/mutate_execution.py …"` lancé par `$S ssh` tue le shell
distant lui-même : écrire le motif `[s]cripts/…`.

## Trois arrêts, tous par suppression

Scaleway n'a que des alertes, pas de plafond, et une instance éteinte reste
facturée. Chaque arrêt **supprime** :

1. **La garde locale**, posée par `up` : un `caffeinate` qui lance `down` à
   l'échéance, même terminal fermé.
2. **Le balayeur** (`scripts/devbox/sweeper.py`), une tâche Scaleway lancée
   toutes les 10 minutes dans le projet, indépendante du Mac : il supprime
   toute instance dont l'étiquette `expires=` est passée — ou sans étiquette
   après 90 minutes — et toute IP, tout volume détachés, tout snapshot.
   Installé par `$S sweeper-deploy`, qui le lance aussitôt et échoue si ce
   passage ne réussit pas ; relancé après un changement de `sweeper.py`, il
   met à jour la tâche existante, sans jamais en créer une seconde. **C'est un prérequis vérifié** :
   `up` refuse de créer une machine si le balayeur manque ou si son dernier
   passage n'a pas réussi — sa panne se voit avant la session, pas pendant.
3. **`down`**, en fin de session, suivi d'un inventaire qui doit être vide.
   Si l'instance ne disparaît pas en cinq minutes, `down` s'arrête en le
   disant : il ne reste jamais suspendu.

**Une ressource déjà absente est une suppression réussie**, pour `down`,
pour `close` et pour le balayeur : l'objectif est « plus rien n'est
facturé », pas « l'appel a rendu 200 ». Comptée comme un échec, la course
la plus banale — le balayeur supprime la machine avant le `down` — laissait
le registre ouvert et interdisait la session suivante. L'absence se **prouve
par une lecture réussie** — le catalogue lu, la ressource introuvable
dedans —, jamais par l'échec d'une commande : une panne réseau échoue
exactement comme une machine disparue. Catalogue illisible : aucune
conclusion.

Aucune alerte Scaleway n'est configurée sur l'échec du balayeur : c'est le
refus de `up` qui rend sa panne visible.

## Accès — une fois pour toutes

- **Scaleway** : application IAM `oi-dev-ephemere`, politique limitée au seul
  projet `openinterests-dev` (instances, stockage bloc, tâches serverless,
  lecture IPAM) ; sa clé dans le profil `oi-dev` de
  `~/.config/scw/config.yaml`. Elle ne peut même pas lister les projets de
  l'organisation. La même clé est posée dans la tâche du balayeur, visible
  des seuls membres de l'organisation.
- **SSH** : clé `~/.ssh/openinterests_dev`, enregistrée dans le projet ;
  `ssh-add --apple-use-keychain ~/.ssh/openinterests_dev` une fois par
  session du Mac. Seule cette clé est proposée à la machine, l'agent n'y est
  jamais transféré.
- **GitHub** : aucun jeton sur la machine. Le dépôt y arrive du Mac, au SHA
  que GitHub sert ; les branches reviennent par `fetch`, puis le Mac pousse.
- **Claude Code** : connexion interactive à la première ouverture.
