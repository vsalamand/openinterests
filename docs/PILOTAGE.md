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

## 2 · Position actuelle (2026-09-03)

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
Hyperliquid ([dossier §9](machine/EXECUTION-PROPRIETES.md)). **Sonde d'essai et porte de sécurité avant le direct (L3) — première
moitié MERGÉE sur `main` le 2026-09-04** (PR #415, merge `4b5e73f`), après
trois revues indépendantes et quatre passages du contrôle qualité, le
dernier PASS 9/9 sur le commit jugé `6a81a27`. L'autorité normative est
ancrée séparément (PR #418, merge `42010b9`) : contrat de preuve
`56615c4f…` plus son addendum `1eb77bc6…`, qui remplace les passages que
les corrections ont rendus faux. Il s'agit de la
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

**Seconde moitié (L3-2) — OUVERTE EN LOCAL, aucun envoi.** Branche neuve
tirée du `main` d'après merge : enregistreur de tentative, rapport de sonde
qui LIT un répertoire au lieu d'accepter un dictionnaire, et règle de
retrait 6.2. Douze fichiers, plafond atteint — `docs/PILOTAGE.md` y entre
comme douzième (arbitrage Vincent 2026-09-04, prévu par le §9.2 du
contrat) ; **un treizième fichier n'est pas un arbitrage local mais une
remontée à Vincent**, et aucun fichier n'est retiré pour faire de la place.

**BLOQUANT AVANT TOUT ENVOI : la capacité d'intégration continue.** Un
round coûte 47 à 54 minutes de runner facturées — dont 15 à 20 pendant
lesquelles le contrôle qualité ATTEND la suite de tests sur un second
runner sans rien produire. **Solde mesuré à 292 minutes le 2026-09-04**
(diagnostic de capacité transmis par Vincent) : c'est un SOLDE, pas une
constante — il décroît à chaque run et se réinitialise au cycle de
facturation, donc il se remesure avant d'être invoqué. À cette date, et
après réserve pour le test de `main` et les sauvegardes quotidiennes, le
budget sûr était d'environ quatre rounds. Aucun envoi, aucun marqueur, aucun workflow sur la
seconde moitié tant que le mandat de conception n'est pas rendu. La
tentative précédente (PR #417) reste **REJETÉE et conservée telle quelle** :
elle exécutait le script candidat sur le serveur avant le vert. Le correctif
devra conserver : suite complète inchangée, même commit pour les deux
contrôles, aucun code candidat sur le serveur avant une suite verte,
marqueur de déclenchement obligatoire, aucun verdict réutilisé d'un commit
antérieur, et aucune baisse des contrôles de secrets, du verrou d'arbre ni
du comportement fail-closed.

**Rien n'est en ligne : aucun réseau d'essai, aucun serveur, aucune clé,
aucun capital réel.** La seconde moitié est entièrement hors ligne jusqu'à
son propre verdict.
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

## 3 · Pourquoi cette étape

Le shadow forward est **l'unique génération de preuve admissible** restante
(tout l'historique propre a été consommé par Exp1/Exp2). Périmètre du
candidat : OI/funding/prix, 20 symboles, hold 3 j. Périmètre durable de la
machine : tout le registre `docs/BRIQUES.md` — l'un ne borne pas l'autre.
M1-C1 est le **premier challenger** de la future boucle ; s'il passe ses
regards, il devient le premier champion (micro-live borné).

## 4 · Prochaine décision, et le livrable qui la permet

**Le rétablissement de la facturation GitHub Actions**, qui débloque
la publication du profil mesuré (PR #426) et, après elle, le premier envoi
de la seconde moitié de la sonde. Vient ensuite l'**autorisation de
Vincent** sur le plan d'exécution externe : c'est elle qui débloque les
mesures qui exigent l'exchange, et rien d'autre.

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

**Ce qui n'était donc PAS acquis** : la vitesse de la suite normale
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
le mauvais SHA. La revue de L2 est close — GO indépendant,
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
mise à plat complète, aucune relance sans décision explicite. Aucun
arbitrage en attente. Ensuite : le GO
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
(gelés, `docs/v5/FREEZE.json`) · état daté `docs/ETAT.md` (2026-08-31, non
rafraîchi — dette déclarée) · patrimoine `docs/BRIQUES.md` · registre
`docs/PREREGISTRATIONS.jsonl`.*
