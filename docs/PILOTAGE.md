# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier répond
en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite, qui agit.
Il POINTE vers les sources, il ne les duplique pas. Mis à jour à chaque
changement de phase ou décision importante.*

## 1 · Cap (stable)

Machine de trading directionnel Hyperliquid maximisant la probabilité
raisonnable de R net réel et durable ET la vitesse d'amélioration de ce R —
sous contraintes de drawdown, capital, capacité, temps, complexité,
overfitting. La machine s'améliore par **champion/challenger** : production
protégée, recherche séparée, validation sur données admissibles, promotion
pré-enregistrée. Jamais de réoptimisation automatique du champion sur ses
propres données ; jamais de recherche « jusqu'au premier résultat positif ».

## 2 · Position actuelle (2026-09-17)

**Phase : Experiment #3 (M1, pression de positionnement) — étage C ACTIF**
depuis `T_shadow = 2026-09-01 06:56 UTC` (candidat M1-C1 gelé à
`T0 = 2026-08-31 22:57 +02`, sha `docs/v5/FREEZE.json`).
**Acquis** : archive substrat (2,27 M bougies HL + funding 233/233 + OI
Binance 15 pleins), moteur golden-pinné, candidat sorti de l'exploration en
3 essais/20 (Calmar_robuste 0,831 vs témoins ≤ −0,008), shadow + archivage
cronés sur le VPS, backup couvrant les collectes.
**Clos** : Exp1 (K1), Exp2 (E2-K1) — jamais rouverts. Holdout-2 scellé.
**Adopté (2026-09-01)** : **Machine V2** — l'architecture d'usine à
challengers (`docs/MACHINE-V2.md`, gelée après revue ChatGPT GO FREEZE ;
tour de contrôle `docs/machine/CONTROL-TOWER.md`). S'applique aux
challengers futurs ; M1-C1 grandfathered sous son protocole propre.
**R3 gelée (2026-09-01, dernière modification, mandat Vincent)** : §1.0bis
*North Star & Operating Metrics* — le cap économique et ses cinq métriques
primaires vivent dans la spec, plus dans la mémoire des conversations.
**Toute nouvelle tâche nomme l'incertitude décisionnelle qu'elle réduit et
la métrique primaire qu'elle protège** ; sophistication de research qui
retarde le capital réel sans réduction matérielle du risque = ne pas faire.
Et **§5bis Migration legacy** (décision Vincent après revue ChatGPT) :
règle générale, non nominative — la ré-instanciation V2, une seule fois, à
règle strictement identique, d'un candidat gelé avant V2, vivant et sans
regard, ne consomme pas le quota mensuel de gels (elle compte partout
ailleurs). Ensemble éligible fermé : {Stratégie Positionnement, candidat
historique (M1-C1)}. Le candidat historique continue **intact** sous son
protocole ; il est **hors chemin critique V2**. R3 remplace R2 sans rien
invalider (aucun candidat V2).
**R4 gelée (2026-09-03, PR #410)** : §2bis contrat de capital du
micro-live (`B0 ≤ 250 $` financé, `C_micro` `UNKNOWN` jusqu'à dérivation,
INEXÉCUTABLE par `block`) et §2ter contrat d'identité des ordres
(`cloid ↔ oid`, accusé perdu, `unknownOid` INDÉTERMINÉ, mise à plat
bloquer-neutraliser-réconcilier-relire, quatre classes de preuve). Noyau
d'exécution #407 mergé (`9614940`, P1–P8) ; coupe-circuit et porte
pré-live #409 **rejetée** (trois constats, tests rouges du prochain mandat).
**R5 (2026-09-03, décision produit Vincent — roadmap MVP 0 → 3, en
revue)** : §2quater *Expositions d'acceptation*. L'exécuteur cesse
d'attendre un candidat admissible pour son premier vrai fill : **canary**
(MVP 0, un aller-retour réel minimal, sans stratégie) puis **driver**
(MVP 1, `driver-ema-v1`, stratégie de référence, driver d'acceptation)
sur un compte d'acceptation distinct, **`B_acc ≤ 50 $` plafond normatif**
(arbitrage Vincent tranché le 2026-09-03), **jamais une preuve** (pas de
candidat, pas de regard, pas de throttle, pas de `M`) mais **toujours
comptabilisé** (métriques 6 et 7 : premier fill réel de la machine, coût
réel d'acceptation). MVP 1 fermé par construction : 4 semaines live, 20
ordres, PASS / NON TERMINÉ / FAIL. Adjudication unique du 2026-09-03 : sept
objections, six VALID corrigées, **deux arbitrages Vincent tranchés le
même jour** — le plafond de 50 $ et les bornes quatre semaines / vingt
ordres. Catalogue (MVP 2) et recherche/sélection (MVP 3 = §2–§6, tels
quels) différés. La Stratégie Positionnement sort du chemin critique du
premier fill ; elle continue intacte sous son protocole.
**R6 gelée (2026-09-10, décision produit Vincent — approbation humaine
des intentions augmentant le risque).** Un ajout normatif, **§2quinquies** :
avant chaque action qui augmente le risque, Vincent examine une **fiche
d'intention** hashée et l'approuve ou la refuse, depuis son iPhone par un
bot Telegram dédié ; décision binaire, consommable une fois, liée à une
courte fenêtre ; silence, erreur ou expiration = aucun ordre ; aucune
approbation pour une action qui réduit le risque ; tout est conservé dans
deux registres à un écrivain chacun, la décision n'étant consommable
qu'une fois **publiée après `fsync`**. Le canary entre désormais par un
ordre limite IOC au prix absolu de la fiche, rendu représentable avant
hash, jamais par le `market_open` du transport gelé ; un port propre au
runner pose `expiresAfter` côté exchange. Quatre verdicts pour un run
d'acceptation, **NON OUVERT** ajouté ; chaque critère classé selon le
chemin exercé, verdict à deux champs ; un run financé sans ordre garde
son capital et ses coûts de transfert dans la métrique 7. Sept passes de
revue indépendante sur des objets hashés, toutes les objections VALID et
fermées sur le mécanisme, verdict final GO pour ratification ; **Vincent
a tranché A1 à A6 et ratifié N1 à N9 le même jour** (`docs/v5/review-loop/DOSSIER-004/`).
Les trois limites de confiance A6 — affichage sous jeton compromis,
téléphone déverrouillé, VPS compromis — sont acceptées pour le MVP sous
compte dédié et `B_acc ≤ 50 $`, ce plafond restant le capital financé,
jamais une garantie de perte totale, sans augmentation future de capital.
§2 à §6, §2bis, §2ter, §5bis, V5.2, G.2, la Stratégie Positionnement, L1,
L2 et L3 sont inchangés ; les mesures T de classe C prises sous R5
restent valides. **Gel** : sha256 dans `docs/v5/FREEZE.json`, ligne
`machine-v2-r6-freeze` dans `PREREGISTRATIONS.jsonl`, ancres du manifeste
régénérées. Le mandat de code correspondant — L4a-1 registre et fiche,
L4a-2 récepteur Telegram, L4a-3 port et câblage, puis L4b runner canary —
**est ouvert** : ses premières livraisons datent du 2026-09-12, et son état
est tenu au bloc « Approbation humaine » ci-dessous.

**Mandat de code MVP 0 (`MACHINE-V2.md` §2quater.6), séquence L1 → L4.**
**L1 · identité : MERGÉ sur `main` le 2026-09-03** (PR #412, merge
`38f5b04`) après trois tours de revue indépendante (six constats, tous
valides, tous fermés) puis **deux tours du gate QA** (deux constats de plus,
de la même famille et tous deux justes : la même vérité tenue sur une
surface et pas sur sa jumelle — une quantité nulle acceptée à la lecture et
refusée à l'accusé, puis deux chemins de conversion pour la même question,
dont le trou réel était qu'un booléen valait une taille de 1). Le rapprochement des ordres ouverts et des exécutions passe
du `cloid` à l'`oid`, `orderStatus(cloid)` existe, l'association
`cloid ↔ oid` est journalisée, la taxonomie des statuts est fermée
(`UNKNOWN` par défaut), et **l'inférence « absent des ordres ouverts donc
jamais abouti » de #407 est retirée** — seul un rejet positif établit la
non-exécution. Tests rouges d'abord (183 nouveaux), P1–P8 vertes, 58
mutations 0 survivante, 11 fichiers, aucun appel réel à Hyperliquid
([dossier §8](machine/EXECUTION-PROPRIETES.md)). **L2 · mise à plat et
coupe-circuit : MERGÉ sur `main` le 2026-09-04** (PR #414, merge
`1cd4c7e`) après trois tours de revue indépendante —
protocole §2ter.2.6 *(a)–(g)* (bloquer, inventorier, neutraliser,
réconcilier, relire), coupe-circuit armé par défaut (absent / illisible /
tronqué = armé), surveillance minimale (battement, position sans
protection établie → flat + BLOCK au-delà d'une cadence), les trois
constats de #409 en tests, les six frontières F1–F6 rejouées en campagne
de pannes. Tests rouges d'abord (57 nouveaux), P1–P8 et L1 inchangées, 338
tests verts, 77 mutations 0 survivante sur les trois fichiers mesurés,
11 fichiers, aucun appel réel à
Hyperliquid ([dossier §9](machine/EXECUTION-PROPRIETES.md)). **Sonde d'essai et porte de sécurité avant le direct — première moitié
MERGÉE sur `main` le 2026-09-04** (PR #415, merge `4b5e73f`), après trois
revues indépendantes et quatre passages du contrôle qualité, le dernier
PASS 9/9. L'autorité normative est ancrée séparément (PR #418, merge
`42010b9`) : contrat de preuve `56615c4f…` plus l'addendum `1eb77bc6…`, qui
remplace les passages que les corrections ont rendus faux. **Addendum 1.5
(`a7849983…`, 2026-09-09)** : il définit l'« identité engagée de la
tentative rompue » — une intention à la fois inscrite dans une ligne `plan`
et partie par une ligne `call place`, toutes deux lisibles et antérieures à
la rupture — et borne à ces identités-là la condition de statut terminal du
§6.4. Sans cette définition, une tentative interrompue avant la fin de son
plan ne pouvait jamais redevenir sûre, et le rejeu du §6.5 restait
inatteignable. Adjudication de Fable, ratifiée par Vincent ; l'inventaire
L2 et la couverture globale du §6.4 sont inchangés, et aucun résultat §6.4
n'existait encore. Il s'agit de —
tranche
**L3-1** du contrat de preuve L3 v1.2 : porte pré-live (retrait tenté, cinq
issues, une seule vaut PASS), **politique de retrait vide, gelée et NON
injectable**, runner de sonde qui **n'accepte plus aucune mesure** — la
moitié « preuve » est retirée, pas remplacée —, et gel rendu vérifiable
octet pour octet sur **quatre** empreintes. La porte ne peut pas passer
aujourd'hui : c'est voulu. La première revue a rendu BLOCK sur **quatre**
objections, **les quatre justes** et toutes fermées en une passe : la
politique se relit désormais des octets vérifiés (un dictionnaire modifié
en mémoire n'atteint plus la porte), l'étiquette `basis` ne tient plus
lieu de preuve, le `cloid` de C3 est celui de C1d et les scénarios
d'entrée portent leur clôture reduce-only, et le commit publié est LU sur
l'arbre au lieu d'être annoncé (§10.8 du dossier). La seconde revue a rendu
BLOCK sur **trois** points, **les trois justes** : le verdict pouvait
publier une autre politique que celle qui avait qualifié (un seul
**instantané autoritaire** ferme la fenêtre), le SHA publié n'identifiait
pas le code exécuté dans un arbre modifié (tout écart à HEAD est un refus,
hors chemins d'écriture déclarés), et **le contrat normatif n'est pas
versionné** — il est ancré par une PR documentaire séparée, à relire et
merger AVANT L3-1, parce que l'ajouter ici ferait un treizième fichier
(§10.9 du dossier). Le gate QA a bloqué trois fois, et à chaque fois
sur la même famille : une garantie écrite comme une liste de noms plutôt que
comme une propriété. Interfaces de la porte, du câblage **et de la sonde**
tenues par des **listes blanches exactes** ; le filtre par module d'origine
retiré du dernier test de porte dérobée ; le montant retenu par le câblage
est celui qui a été vérifié ; et trois incohérences de documentation
fermées — trois empreintes contre quatre, quatre issues contre cinq, et une
constante déclarée jamais lue. 476 tests verts,
134
mutations 0 survivante, 12 fichiers, aucun appel réel
([plan](machine/L3-PLAN.md), [dossier §10](machine/EXECUTION-PROPRIETES.md)).
**La reprise d'une tentative rompue — unité C, premier morceau (C1),
2026-09-09.** Le pilote de campagne (B2) laissait un trou nommé : une
tentative de sonde tuée en vol ne laissait rien à relire, donc ne pouvait
jamais rien conclure. L'unité C le ferme, et elle est **découpée en trois**
après GO WITH CONDITIONS de la revue adverse — le périmètre initial pesait
430 lignes pour un plafond de 300, et le cadrage a été refait avant
d'écrire davantage. **C1, livré** : les trois mesures du transcript brisé,
l'ancrage du journal lu avant tout appel, le transcript de récupération et
ses six champs, l'inventaire par la fonction gelée, la mise à plat par L2,
les cinq lectures de clôture. 293 lignes, sept branches non nominales, dix
mutations sans survivante. **C1b** (le lecteur qui établit la position
nulle prouvée) et **C2** (le rejeu) restent à livrer : jusque-là une
tentative rompue reste **armée**, ce qui est l'état sûr — la reprise ne
conclut jamais elle-même, et un test le tient. Trois dettes déclarées, non
bloquantes pour le testnet, chacune avec son point de fermeture.

**Le lecteur de position nulle prouvée — unité C, deuxième morceau (C1b),
2026-09-09.** C1 écrivait la trace de reprise sans jamais conclure ; ce
lecteur la relit et rend le verdict du §6.4. Il est **pur** — aucun appel,
aucune écriture, aucune mémoire entre deux appels : deux lectures des mêmes
octets s'accordent, donc un tiers peut refaire le verdict sans rejouer la
campagne. Douze conditions, `ARMED` par défaut, `BLOCK_TERMINAL` à la borne
épuisée, et chaque refus nomme ce qui manque. 297 lignes, sept branches non
nominales, **quatorze mutations sans survivante**. Deux gardes n'étaient
tenus par aucun test avant qu'elles ne le révèlent : la postériorité des
lectures à la dernière neutralisation, et l'empreinte du corps (§3.4), sans
laquelle un transcript réécrit après coup aurait pu faire prouver la
campagne. La fixture de C1 est déclarée **non-oracle** pour ce lecteur — elle
ne produit aucune ligne `plan` — et les tentatives rompues viennent du vrai
`Pilot.run` interrompu. **C2, le rejeu (§6.5), reste à livrer.**

**Le rejeu déterministe — unité C, dernier morceau (C2), 2026-09-09 :
L'UNITÉ C EST TERMINÉE.** La boucle « rupture → reprise → verdict → rejeu »
est fermée. Une tentative rompue et prouvée plate ouvre une tentative
successeur entièrement neuve : identifiant strictement incrémenté dans le
même run, incarnation tirée, **identités d'ordres neuves** — `client_id`
étant déterministe, rejouer le même plan rendrait les mêmes `cloid`, que L1
refuse ; la tentative est donc portée par l'étiquette dont ils dérivent.
Rien de la tentative rompue n'entre dans le successeur : elle est publiée
avec le statut `rompue`, conservée telle quelle, et comptée au registre du
run. Le verdict est **relu par le lecteur de C1b**, jamais fourni par
l'appelant — la signature ne l'admet pas. Le rejeu **ouvre** la tentative
et ne l'exécute pas : une autorisation qu'un programme s'accorde lui-même
n'en est plus une (dette D5, fermée à L4). 185 lignes, sept branches, neuf
mutations sans survivante. **Prochaine étape : revue pré-testnet de l'unité
C entière.** Aucun appel externe avant elle.

**Le runner de premier contact — mergé le 2026-09-10 (`0ca3a8d`).** Le plan
externe nommait l'étape 4 depuis des semaines en disant lui-même qu'elle
n'existait pas : toute la chaîne était prouvée, et rien ne savait la
lancer. Quatre verbes désormais, et ils ne se confondent pas — **identité**
locale (aucun appel), **essai à blanc** (tous les contrôles, aucun
transport construit), **campagne**, et **reprise** en voie d'incident
seulement. Le runner compose ; il ne calcule pas. Codes de sortie fermés :
`0` sur le seul succès du verbe, `1` sinon, tout refus sur stderr. Une
campagne terminée publie transcript, rapport, verdict et une copie du
journal tronquée au préfixe que le transcript a ancré.

La **fermeture transitive** des dépendances est résolue et épinglée en
entier (30 paquets, Python 3.12), et `MODULES` porte la fermeture
décisionnelle complète — **quatorze modules**, le runner compris : une
autorisation qui ne nomme pas le code exécuté n'autorise rien. Un correctif
bloquant de la reprise l'accompagne : la mise à plat n'était exécutée que
sur inventaire non vide, or l'inventaire liste les ordres potentiellement
vivants et non les positions — un ordre exécuté en sort tout en laissant
une position ouverte. Elle est désormais inconditionnelle.

**Ce qui n'est PAS établi.** Tout ce qui précède est prouvé contre une
doublure stricte : cela établit l'orchestration, **jamais** ce
qu'Hyperliquid répondrait. Aucun résultat hors ligne n'est une preuve
d'exchange. **Aucune clé n'a été lue, aucun testnet contacté, aucun capital
engagé** — et rien de tout cela ne peut l'être avant le GO externe de
Vincent, qui fixera aussi le montant de retrait, absent du dépôt à dessein.

**Les mesures de classe C exigent l'exchange : le plan d'exécution externe
est soumis SÉPARÉMENT, et rien n'est lancé sans l'autorisation explicite de
Vincent.** **L4** (runner canary) ne commence pas avant le verdict de L3. Plan de
déploiement VPS soumis à part ; ≤ 12 fichiers par PR, chaque PR passe par
§1.0bis. Aucun dépôt, aucune clé, aucun ordre avant le GO de Vincent. La migration de la Stratégie Positionnement (S2/S3) et
l'alignement du harnais (§7.7) relèvent de MVP 3, plus tard.
**Convention de nommage (Vincent 2026-09-01)** : dans la documentation
humaine, noms descriptifs d'abord — « Stratégie Positionnement »,
« Crash-test historique », « Validation technique », « Micro-live » — codes
techniques entre parenthèses, pour l'audit seulement.
**Mandat E1 (harnais) CLOS et mergé** le 2026-09-01 après quatre tours de
revue : batterie S2, registre, sources append-only, Control Tower
entièrement régénérable. **Mandat E2 CLOS et mergé** le 2026-09-01
(`24cdf74`, PR #396) après trois tours de revue : adaptateur exp1
fail-closed à bornage structurel, publication vérifiée, trois diagnostics
publiés (`docs/machine/e2/`). **E3 n'existe pas — il exige un nouveau
mandat.**
**Ce que E2 n'établit PAS, et qu'il faut porter** : les trois contrôles
ayant un `R_an` de base négatif, deux kills sur cinq se déclenchent
trivialement et K-S2d est structurellement inerte. La batterie est prouvée
correctement branchée, **son pouvoir de discrimination ne l'est pas** — le
régime d'un candidat à `R_an` positif reste non exercé.
**Contrainte active — throttle §5 dépassé (arbitrage Vincent 2026-09-01)** :
interprétation rétrospective et machine-wide, H1+H2+H-R1+M1-C1 comptent →
**4/2**. **Aucun nouveau gel de candidat** jusqu'à la sortie effective de
la fenêtre (~2026-09-30). N'empêche pas le shadow M1-C1.
**Holdout-2 (arbitrage Vincent 2026-09-01)** : **NON BRÛLÉE**, valeur
probante intégrale, ouverture unique toujours soumise à décision + prereg.
Un contact technique non influent avec sa barre d'ouverture est déclaré —
il **préexistait à E2** (`E2-C2-readout.json` le faisait). Ne plus écrire
« jamais lu » : borner toute affirmation à ce qu'elle prouve
(`docs/machine/DATA-EPOCHS.md`).
**Incertitude principale** : le candidat vient d'une exploration sur fenêtres
brûlées dont la sous-période récente était plate — le forward tranche, et lui
seul.

**Approbation humaine — état du mandat L4a (2026-09-16).** **Registre
d'intentions et fiche (L4a-1) : CLOS** (#487). **Récepteur Telegram
(L4a-2) : LIVRÉ HORS LIGNE**, en cinq livraisons — juger un appui selon les
six conditions (#488), enregistrer et publier durablement la décision
(#490), rendre exactement une fiche scellée (#492), proposer le message
dans un ordre sûr (#494), répondre aux clics et afficher la décision
publiée (`docs/tranches/2026-09-16-repondre-aux-clics.md`). Un appui ne
peut devenir qu'une décision durable, et aucun écran ne devance le disque.
L'interface est entièrement en anglais.
**Ce qui n'est PAS établi** : tout est prouvé contre une doublure Telegram
stricte. **Aucun jeton lu, aucun bot réel, aucun contact Telegram, aucun
service systemd** — et rien de cela ne peut l'être sans STOP explicite de
Vincent. Le statut réel de l'ordre et la clôture avec P&L net n'ont pas de
source durable aujourd'hui (§2quinquies.8 point 4).
**Port du runner et câblage de l'ordre approuvé (L4a-3) : LIVRÉ HORS
LIGNE** (2026-09-17, `docs/tranches/2026-09-17-cabler-l-ordre-approuve.md`).
Un accord publié et consommable est consommé une fois, puis l'exécuteur
reçoit exactement l'ordre limite IOC de la fiche — prix, quantité, sens,
marché, identité — avec `expiresAfter = not_after` posé avant l'appel
signé et retiré dans un `finally`, sorties et annulations comprises ;
l'issue d'exchange ou locale est écrite, sans double envoi. Prouvé contre
un signataire strict derrière la vraie enveloppe du câblage, et sur le vrai
objet du SDK dans l'étape de contrat de la CI, **sans aucun appel
Hyperliquid ni Telegram**. Reste
avant le premier ordre réel : le runner canary (L4b — plan hashé, GO par
hash, rapport C1–C14, répétition sur testnet), puis le GO de financement.
**Runner canary (L4b) : OUVERT** le 2026-09-17 par Vincent, pour la
construction et les preuves **hors ligne seulement** — aucun Telegram réel,
aucun appel Hyperliquid, aucune clé, aucun ordre, aucun capital ; la
répétition générale sur testnet attend un GO distinct. Six livraisons :
geler le plan et lier le GO à son empreinte (#508), juger un run
(C1–C14), préparer et ouvrir un run
(`docs/tranches/2026-09-17-preparer-et-ouvrir-un-run.md`), proposer et
protéger l'entrée, sortir et rendre compte, répéter hors ligne. La porte de
retrait ne sera verte sur un compte réel qu'après révision de la politique
gelée, aujourd'hui vide.
**Livraisons** : le plafond de lignes a deux niveaux depuis le 2026-09-16 —
cible 300, refus dur 450, justification de cohésion entre les deux (#491,
`docs/LIVRAISON.md`) ; le plafond de douze fichiers, gelé, ne bouge pas.
**Workflow de livraison — ce qui est en service (2026-09-17).** Les règles
vivent dans `docs/LIVRAISON.md` ; ce bloc dit seulement ce qui tourne.
**Merge autonome** : une livraison hors ligne sûre se merge sans attendre
Vincent, aux six conditions fermées de « Merger seul » (#496), jugées par
`scripts/cloture_livraison.py` puis appliquées à la tête jugée ; les
fichiers du workflow lui-même (`CLAUDE.md`, `.claude/`, `scripts/ci/`,
`.github/`, le contrat) en restent exclus et attendent Vincent.
**Clôture mécanique** : le commentaire de clôture de chaque PR porte le bloc
`cloture/1` rendu par ce même programme, seul autoritatif — SHA jugé,
contrôles, minutes hébergées, appels au modèle du gate, deux délais ;
chaque exécution réelle y compte une fois (#498), chaque appel à GitHub est
borné (#499). **Machine de développement éphémère** (Scaleway) : tests
lourds et campagnes hors du Mac, machine créée puis supprimée à chaque
session, trois arrêts par suppression (#500, `docs/DEVBOX.md`). **Reprise
exacte d'une campagne de mutations** (#497) : `scripts/mutate_execution.py`
reprend les mutants terminés quand les six familles de sa clé sont
identiques, sinon repart de zéro en les nommant ; le journal vit sur la
machine et disparaît avec elle — aucune reprise entre deux sessions de
machine n'est promise. Les deux tests du contrat du SDK ne contactent plus
Hyperliquid (#502). Relevé passif des cinq prochaines livraisons naturelles
du produit : 1/5 (#500).

## 3 · Pourquoi cette étape

Le shadow forward est **l'unique génération de preuve admissible** restante
(tout l'historique propre a été consommé par Exp1/Exp2). Périmètre du
candidat : OI/funding/prix, 20 symboles, hold 3 j. Périmètre durable de la
machine : tout le registre `docs/BRIQUES.md` — l'un ne borne pas l'autre.
M1-C1 est le **premier challenger** de la future boucle ; s'il passe ses
regards, il devient le premier champion (micro-live borné).

## 4 · Prochaine décision, et le livrable qui la permet

**Deux décisions de Vincent, indépendantes l'une de l'autre** : l'**autorisation
du plan d'exécution externe** L3, qui débloque les mesures exigeant
l'exchange ; et le **STOP avant tout contact Telegram réel** — jeton, bot
dédié, service systemd en long polling — qui ferait passer le récepteur
L4a-2 de la doublure au réel. Le port et le câblage (L4a-3) sont livrés
hors ligne le 2026-09-17 sur mandat explicite ; le runner canary (L4b)
exige, lui, une répétition générale sur testnet. Ni l'une ni l'autre
décision n'est prise par ce document.

**Le chantier de capacité, mergé les 2026-09-04 et 05.** Le contrôle
qualité tourne sur le runner auto-hébergé — **zéro minute GitHub** — et
n'attend plus le vert : son attente est passée de quinze à vingt minutes à
**une seconde**. La suite ne tourne plus que sur un push qui SOUMET quelque
chose, et jamais après un merge. Une carte de dépendances **observée**
(`tests/HISTORICAL-MANIFEST.json`) sépare la validation historique du
reste : `scope=normal` paie la suite normale seule, `scope=full` paie les
deux, exactement une fois chacune. Toute ambiguïté — chemin inconnu,
renommage, suppression, changement de type, manifeste périmé, erreur git —
donne `full`, et aucune valeur ne force `normal`.

**Le chemin rapide est DÉMONTRÉ** (run `34020836590`, SHA `e301f95`, une
livraison ne touchant que des fichiers autorisés) : `scope=normal` affiché,
décision instantanée, **une seule invocation** de pytest, la validation
historique non payée. 2 462 tests passés, 6 sautés, 70 désélectionnés ;
contrôle qualité **PASS** en 1 min 01 s sur le runner auto-hébergé, zéro
minute GitHub.

| mesure | valeur | cible |
|---|---|---|
| durée murale | **6 min 48 s** | ≤ 12 min — **atteinte** |
| pytest, suite normale | **5 min 08 s** | ≤ 4 min 30 s — **non atteinte** |

**Ce qui n'était donc PAS acquis, et l'est depuis le 2026-09-06** : la vitesse de la suite normale
elle-même. Le câblage avait donné ce qu'il pouvait — il sépare la
validation historique du reste, et le mural passe d'une trentaine de
minutes à moins de sept. Restaient les 2 462 tests eux-mêmes.

### Le profil a trouvé du réseau, pas du calcul

Le profil local mesure **276 s de mur pour 93 s de processeur** : deux
tiers du temps passés à ATTENDRE. La suite sortait sur Internet.
`archive_instrument` (chantier D) importe `binance.fetch_candles` et
`hyperliquid.fetch_candles` **à l'intérieur de son corps** ; le
scellement de `tests/test_intraday_scan.py`, écrit par noms
d'adaptateurs, ne pouvait pas les couvrir. Chaque appel téléchargeait
45 jours de bougies 5 m pour les deux instruments archivés — **12 960
lignes écrites par test**, 47 fois. `tests/test_freshness.py`, qui
reconstruit le même scan sans même ces trois noms, payait pareil.

Ces tests étaient verts ici parce que le réseau répond, et verts en CI
parce que Binance y est géo-bloqué : **la même vérité tenue pour deux
raisons différentes sur deux surfaces** — la classe de défaut de ce
projet, dans le harnais de test cette fois.

Le sceau est posé **en un seul point**, `tests/conftest.py`, sur
`urllib.request.urlopen` — la sortie unique du dépôt, que
`data/http.py` résout à l'appel. Fermer la sortie ferme la CLASSE :
une porte ouverte demain est scellée sans qu'on y pense, et un sceau
par fichier reproduirait exactement le défaut qu'il corrige. Fail-closed,
sans échappatoire : un test qui veut des données injecte un seam.

Deux gardes le tiennent, et toutes deux sont rouges sceau retiré, **ici
comme en CI** (l'oracle porte sur le message, pas sur le fait qu'une
exception sorte : le géo-blocage lève lui aussi une `OSError`).

| mesure locale | avant | après |
|---|---|---|
| mur, suite normale | 276,3 s | **93,1 s** |
| processeur | 92,7 s | 87,3 s |
| population | 2 415 passés, 10 échecs d'environnement, 43 sautés | 2 417 passés (+2 gardes), **mêmes** 10 échecs, **mêmes** 43 sautés |

Le temps repris est de l'attente, pas du travail : le processeur ne
bouge pas. Et la suite **publie désormais son propre profil**
(`--durations=25` dans les deux invocations) — le premier diagnostic
s'est fait sur la mauvaise machine, ce qui est la même erreur que juger
le mauvais SHA.

### Mesuré en CI, pas déduit

Run `34023773302`, SHA `9ad5e0e`, chemin `full` :

| mesure CI | avant (run `34020836590`) | après | cible |
|---|---|---|---|
| pytest, suite normale | 307,66 s (5 min 08 s) | **242,67 s (4 min 02 s)** | ≤ 5 min — **atteinte** |
| passés / sautés / désélectionnés | 2 462 / 6 / 70 | **2 464** / 6 / 70 | population inchangée, +2 gardes |

Le gain est plus faible qu'en local (−65 s contre −183 s), et c'est
attendu : le runner GitHub est aux États-Unis, donc Binance y répondait
déjà par un refus immédiat. Seul Hyperliquid y servait vraiment des
données. C'est exactement pourquoi le profil devait être publié par la
machine qui exécute.

**Le profil CI ne contient plus une seule sortie réseau.** Les
dix premiers postes sont désormais du travail : deux attentes de verrou
volontaires (`test_runner_reexec`, 12,0 s et 9,0 s), un adaptateur
(`test_m1_adapter`, 11,8 s), les rendus Playwright (`test_plan_chart`,
7,2 + 6,5 + 6,1 s), un tableau de bord (8,5 s), puis la vingtaine de
scènes de `test_test_scope` à ~2,4 s chacune, qui montent chacune un
dépôt git réel — le prix, assumé, d'un décideur de périmètre jugé sur
son comportement et non sur sa source.

La validation historique, elle, n'a jamais touché le réseau et ne gagne
rien : 846,98 s, dominées par deux preuves adverses de 230 s et 221 s
dans `tests/test_e2_adapter.py`. Elle reste hors du chemin normal.

### Le chemin normal est VALIDÉ — mesuré, pas déduit

Run `34024838588`, SHA `d1a7aba`, tentative n° 5, **chemin `normal`** :

| mesure | valeur | cible |
|---|---|---|
| périmètre affiché | `scope=normal` | — |
| population | 2 464 passés · 6 sautés · 70 désélectionnés | inchangée |
| pytest, suite normale | **274,35 s (4 min 34 s)** | ≤ 5 min — **atteinte** |
| job `tests` | 5 min 15 s | — |
| contrôle qualité | 55 s | — |
| durée murale | **6 min 17 s** | ≤ 12 min — **atteinte** |
| verdicts | `tests` vert, `qa / qa` vert, même SHA | — |

**Deux mesures du même code après optimisation : 4 min 02 s et 4 min 34 s.**
Les deux tiennent la cible ferme de cinq minutes. L'écart de 32 s est de la
variance entre machines GitHub, pas une régression — même population, même
suite, même chemin.

Le seuil intermédiaire de 4 min 30 s était une **marge d'ingénierie**, pas
une cible : il n'a jamais eu de règle statistique face à cette variance.
Arbitrage Vincent, 2026-09-06 : **ne pas relancer jusqu'à obtenir un chiffre
favorable, et ne pas réoptimiser pour quatre secondes.** Une cible qu'on
rejoue jusqu'à ce qu'elle passe n'est pas une cible.

### L'incident de facturation, et ce qu'il a appris

Du 2026-09-06 09:30 UTC au 16:15 UTC, **aucun job n'a démarré** : trois
secondes, zéro étape, aucun journal, et le contrôle qualité marqué `skipped`
— la signature exacte d'une panne de workflow, qui n'en était pas une. Le
diff entre le dernier SHA vert et le rouge ne contenait **aucun octet** de
câblage CI.

La cause était lisible en une commande, et nulle part ailleurs :

```
gh api repos/<dépôt>/check-runs/<job_id>/annotations
```

> *« The job was not started because recent account payments have failed or
> your spending limit needs to be increased. »*

Et le déblocage n'a pas été celui qu'on croyait. Un budget de **10 $ posé
sur le dépôt** n'a rien changé : un budget de **compte** à **0 $**, donc à
100 % dès sa création, avec « Stop usage : Yes », coupe l'exécution quel que
soit le montant accordé plus bas. C'est le budget de compte qu'il fallait
corriger.

**La règle qui en sort** : devant un job qui échoue sans étape, comparer
d'abord le workflow au dernier SHA vert ; s'il est identique, lire
l'annotation du job. Chercher la cause dans le diff coûte des heures pour
une panne qui n'est pas dans le code. La revue de L2 est close — GO indépendant,
gate QA 7/7, merge le 2026-09-04. La revue de L1 est close — PASS indépendant, puis gate QA 7/7,
merge le 2026-09-03.
La revue unique de R5 est faite (2026-09-03 : sept objections, six
corrigées, deux arbitrages tranchés) — la spec R5 adjugée est en vigueur
depuis le merge de la PR #411. Puis, à
l'issue du mandat MVP 0 : **GO de financement du canary** — livrable =
porte pré-live verte, mesures de classe C publiées, `CANARY-PLAN.json`
hashé et pré-enregistré, montant proposé ≤ 50 $ (§2quater.2.5). Le GO
canary est le premier arbitrage ; le GO driver live (MVP 1) le second.
**Premier regard forward M1-C1, inchangé** : dès `N ≥ 40 trades ET T ≥ 8
sem` (≈ fin octobre 2026) — readout aux gates gelés (réfutation hi90(SR)
< 0 ; GO micro-live SR ≥ 0,5 & LB90 > −0,5 & témoins battus & validité
verte). D'ici là : **aucune décision, aucune retouche, aucun regard**. Seul
événement qui avance la date : un incident matériel (parité/data/exécution).

## 5 · Qui agit

**Claude** construit, exécute, surveille — sans solliciter Vincent.
**ChatGPT** : prochain checkpoint = incident matériel OU premier regard,
rien d'autre (sa propre directive). **Vincent** : les deux arbitrages
de la PR #411 sont **tranchés le 2026-09-03** — (1) plafond normatif
`B_acc ≤ 50 $`, dérivation au-dessus = INEXÉCUTABLE sous plafond ; (2)
bornes terminales de MVP 1 : 4 semaines live, ≤ 20 ordres non reduce-only,
capital déposé une seule fois ; PASS / NON TERMINÉ / FAIL arrête le run,
mise à plat complète, aucune relance sans décision explicite. **R6,
2026-09-10** : A1 à A6 tranchés, N1 à N9 ratifiés, aucun arbitrage en
attente ; prochains actes de Vincent = autorisation du plan externe L3 et
ouverture du mandat L4a. Ensuite : le GO
canary (dépôt ≤ 50 $, après porte pré-live verte), puis le GO driver live
(MVP 1) ; le GO micro-live M1-C1 (`B0 ≤ 250 $`) seulement si son gate le
propose, sur un compte distinct.

**Choix du modèle — bascule Fable (règle Vincent, 2026-09-01).** Claude ne
peut pas changer son propre modèle : `/model` est une commande de Vincent.
Défaut = **Opus 5** (exécution, code, chaîne de preuve). **Fable 5** ne se
justifie que sur la **conception adverse** : figer un protocole d'expérience,
chercher ce qui invaliderait un résultat, arbitrer une décision structurante.
Claude **signale** ces moments en une ligne avant de répondre ; Vincent
bascule ou passe. La bascule se fait **entre deux tâches** (elle vide le cache
de contexte) et **avant** la question de fond — jamais après une réponse
décevante, Fable ne rejoue pas la conversation. Fable **n'est pas
délégable** : un sous-agent frais n'hérite pas du contexte, et un `fork` qui
en hérite tourne sur le modèle du parent.

**Revue indépendante — format (convention Vincent, 2026-09-01).** ChatGPT est
strictement **READ-ONLY** : aucun fichier, patch, commit, branche, registre,
PR ni artefact modifié. Une revue = **un message consolidé** transmis par
Vincent, que les annotations localisées complètent sans jamais le remplacer ;
toute annotation porte chemin relatif, ligne ou plage minimale, **et le SHA du
commit revu** — sans lui elle périme au premier commit. **L'orientation suit
l'artefact, jamais le modèle actif** : spec ou protocole → objection, risque,
arbitrage adverse ; code → comportement observé et critère d'acceptation
testable. Le reviewer **ne propose jamais de correctif** : un reviewer qui
écrit le patch devient auteur, et la revue cesse d'être indépendante. Claude
répond à **chaque** objection — VALID → correction + preuve ; INVALID →
contradiction argumentée + preuve ; UNCERTAIN → escalade à Vincent :
satisfaire une objection fausse pour la clore dégrade le code. Chaque revue
porte une ligne « Dans le périmètre / Hors périmètre », des sévérités
**BLOCKER** (bloque le merge ou le stage suivant) / **IMPORTANT** (avant usage
décisionnel) / **MINOR** (ne bloque pas le chemin décisionnel), des « à
vérifier » formulés en **conditions testables**, et se termine par un
**verdict** et la **prochaine action autorisée**. Vincent porte l'équivalent
aux instructions du projet ChatGPT, pour les conversations qui ne chargent pas
le repo.

---
*Sources : spec `ROADMAP-V5.2` + `EXPERIMENT-3-M1-PROTOCOL` + `MACHINE-V2`
(gelés, `docs/v5/FREEZE.json`) · photographie historique `docs/ETAT.md`
(2026-08-31, non tenue à jour — ce fichier-ci porte seul l'état courant) · patrimoine `docs/BRIQUES.md` · registre
`docs/PREREGISTRATIONS.jsonl`.*
