# Machine de développement éphémère (Scaleway)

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

## La session, depuis le terminal du Mac

```
S=scripts/devbox/oi-dev.sh
$S up              # crée la machine ; bail par défaut 55 min (max 240)
$S provision       # met main de GitHub dessus (SHA vérifié) et installe tout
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
- **un arbre de travail neuf** par campagne (`/root/campagnes/<nom>`), un
  `TMPDIR` propre, les `__pycache__` retirés. Réutiliser la machine ne vaut
  **jamais** réutiliser une preuve : la clé de reprise et ses familles
  d'empreintes (plus bas) sont inchangées ;
- **une campagne n'est admise que si elle tient** : la fenêtre restante
  couvre sa durée bornée ET la marge de nettoyage. On ne tue jamais une
  campagne pour tenir l'heure : on refuse de la démarrer trop tard ;
- **`OI_DEV_NO_REUSE=1`** rétablit une instance par campagne, créée puis
  détruite : le mode de sécurité, et le retour arrière.

**L'expiration ne se prolonge jamais en silence.** `session.py prolonger`
est bornée, exige un motif et l'enregistre. Une heure payée n'autorise pas
à garder une machine inutile : `close` reste le geste normal dès qu'aucune
campagne n'est attendue ou qu'une panne a compromis l'isolation.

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
`ssh` tourne sans pseudo-terminal, donc une interruption locale ne tue pas
la commande distante (le prochain `campagne` du même nom repart d'un arbre
neuf) ; une requête `scw` du battement déjà émise peut re-poser
`campagne=` après la levée du verrou (le balayeur la lit comme orpheline
au bout de la borne, jamais au-delà du bail) ; un `kill -9` pendant une
écriture du registre laisse un `tmp*` inerte à côté de `session.json`.

**Comptabilité.** `cost` rend le coût de la SESSION (heures entamées, IP,
volume au prorata) : plus de coût par campagne quand elles partagent une
session. Le rapport complet — campagnes détaillées, répartition, seconde
heure nommée — est la livraison suivante (Vincent, 2026-09-17).

## Lancer les validations

Sur la machine, dans `/root/openinterests`, sous `tmux` pour survivre à une
coupure :

La suite n'est définie qu'à un endroit exécutable : l'étape « Run the
suite » de `.github/workflows/tests.yml`. La commande ci-dessous en reprend
la sélection et la version de Playwright ; un test de cohérence les tient
égales.

```
# la suite, comme la CI
uv run --python 3.12 --with pytest --with playwright==1.62.0 --with pyyaml \
  python -m pytest tests -q -rs -m "not historical and not sdk_contract"
# la campagne de mutations — Python 3.12 sans le SDK, PYTHONPATH relatif ;
# l'interpréteur a un chemin fixe, donc la même commande REPREND une
# campagne interrompue
PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py \
  --workers 6 --out /root/MUTATION-EXECUTION.json
```

`/tmp` y est en mémoire : sur le disque réseau, la campagne attendait ses
écritures et tournait douze fois plus lentement.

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

**Limite observée** : le journal de reprise est lié à la destination
(`--out`) et vit dans `~/.cache/openinterests/campagne-reprise/` **sur la
machine**. Il disparaît avec elle à `down`. **Aucune reprise entre deux
sessions de machine n'est promise** : une campagne interrompue se reprend
dans la même session, ou se relance entière.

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
