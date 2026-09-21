# OpenInterests Machine V2 — architecture opérationnelle · GELÉE (R9)

2026-09-01. Mandat Vincent 2026-09-01. Chaîne de revue ChatGPT, entièrement
pré-outcome : **R0 → GO WITH CONDITIONS** (3 conditions : correction
séquentielle fondée sur le plan ; philosophie de sélection machine-wide
explicite ; terminal S4 désambiguïsé) — intégrées en R1 ; **R1 → GO FREEZE
WITH ONE AMENDMENT** (champion = comparateur obligatoire, jamais hard gate
d'accès au pari borné) — intégré ici, avec les contrôles diagnostiques S2 et
la clause de finalité (§1.0). **Gelé** : sha256 dans `docs/v5/FREEZE.json`,
ligne `machine-v2-freeze` dans `PREREGISTRATIONS.jsonl`. Invariant 10/19 :
toute modification est une nouvelle version hashée qui invalide l'antérieur.
**L'exécution (harnais, tests, pipelines) est un mandat séparé, confié à
partir de cette spec — rien de tel n'est construit ici.**

**Hors scope, réaffirmé :** M1-C1 continue sous son protocole gelé
(`EXPERIMENT-3-M1-PROTOCOL.md`, amendé A1) — aucun code, gate, protocole
modifié, aucun outcome lu hors regards prévus. Exp1/Exp2 restent clos.
Holdout-2 reste scellé. Ce document ne propose aucun signal, ne lance aucun
backtest, ne construit aucun code.

**R3 (2026-09-01, mandat Vincent « dernière modification avant freeze »).**
Deux ajouts normatifs. **§1.0bis North Star & Operating Metrics** :
cap économique, cinq métriques primaires définies sur les sources
append-only, règle de gouvernance des tâches, M1-C1 hors chemin critique.
§1.0 et §4.2 renvoient désormais à §1.0bis. **§5bis Migration legacy** :
règle générale (décision Vincent après revue ChatGPT, même jour) corrigeant
une erreur de classification du throttle §5 — la ré-instanciation V2, une
seule fois, à règle strictement identique, d'un candidat gelé avant V2 et
encore vivant ne consomme pas le quota mensuel de nouveaux gels, qui
continue de s'appliquer intégralement aux nouvelles hypothèses ; ensemble
éligible fermé au gel : {M1-C1}. **Rien d'autre ne change** :
stages, gates, kills, seuils, budgets (§2–§6) et l'amendement champion R1
(déjà intégré en R2 — §1.1, §S5) sont repris à l'identique. R3 remplace R2
(sha256 `49e884e2…`, commit `1fe00b3`) ; **aucun résultat n'est invalidé** —
aucun candidat n'a traversé le pipeline V2. Le harnais E1/E2 a été construit
contre R2 : ses tests n'épinglent pas le hash de la spec et R3 ne change
aucun comportement qu'ils prouvent ; sa docstring et la ligne KPI de la
Control Tower citent encore R2 (§7.7, différé).

**R4 (2026-09-03, mandat documentaire unique de Vincent, après revue
ChatGPT « GO WITH CONDITIONS » sur la direction *hybride minimal* —
verdict transmis par Vincent, non versionné ici ; aucun code autorisé).**
Deux ajouts normatifs, rien d'autre. **§2bis Contrat de capital du
micro-live** : ferme les contradictions de capital de R3 — « `C_micro`
re-dérivé au GO (~1 000 $ indicatif) » contre « perte max = 25 % ≈ 250 $ »,
un capital jamais dérivé présenté comme base, et un seuil de kill confondu
avec une perte maximale. Désormais : `B0 ≤ 250 $` est le capital financé,
engagé et entièrement perdable ; `C_micro` vaut `UNKNOWN` jusqu'à sa
re-dérivation mécanique par la règle gelée des 90 % (V5.2 annexe G.2) ;
DD > 25 % de `C_micro` reste le kill opérationnel anticipé ; si la
dérivation ou les contraintes minimales d'ordre ne tiennent pas sous `B0`,
le candidat est INEXÉCUTABLE et `B0` n'augmente pas. **§2ter Contrat
d'identité des ordres** : ce que le futur exécuteur doit rendre vrai et
testable contre l'API Hyperliquid réelle (`cloid ↔ oid`, accusé perdu,
`unknownOid`, taxonomie officielle des statuts, plafonds et latences),
chaque fait d'API rangé dans une des quatre classes de preuve de §2ter.5
(documenté suffisant / documenté insuffisant / N2 à mesurer / traité
adversement). Gouvernance §1.0bis :
incertitude décisionnelle réduite = *peut-on construire un chemin
d'exécution fail-closed, compatible avec l'API Hyperliquid réelle, sous un
budget financé maximal de 250 $ ?* ; métriques primaires protégées =
**time-to-first-real-risk** (2) et **capital maximal perdable par
verdict** (5). **Rien d'autre ne change** : stages, gates, kills, seuils,
budgets (§2–§6), §1.0bis, §5bis et l'amendement champion R1 sont repris à
l'identique ; §S4.6, §S4.8 et §5 sont alignés sur §2bis par renvoi. **Aucun
nouveau statut, événement ni kind de registre** : l'inexécutabilité s'écrit
avec le `block` existant (§2bis.3). R4
remplace R3 (sha256 `803924b7…`, commit `857e4cb`) ; **aucun résultat
n'est invalidé** — aucun candidat n'a traversé le pipeline V2 sous R3.
**V5.2 (historique), son annexe G.2, la Stratégie Positionnement
(candidat historique M1-C1), ses règles, son sizing, son absence de stop
et son hash restent strictement inchangés.** Statut de #407 : §2ter.6.
Chemins critiques parallèles : §2ter.7. **Une règle V2 nouvelle est
déclarée comme telle** : §2bis.2 (`C_micro`, arrondi au dollar supérieur —
distincte de `C_min` de G.2, dont l'arrondi aux 500 $ reste intact pour
V5.2). **Adjudication adverse du 2026-09-03, avant gel** (cinq objections
Vincent, toutes VALID, corrigées dans la même passe : registre fermé,
relation `C_micro`/`B0`, borne par le solde, arrondi, niveaux de preuve
API), puis **seconde passe** (trois objections résiduelles, toutes VALID :
neutralisation des ordres potentiellement vivants avant toute mise à plat
— §2ter.2.6 ; condition d'exécutabilité rendue mécanique, coût de clôture
et levier fixés par des sources gelées, mode cross explicite — §2bis.3.1 ;
séparation des cinq objets du contrat de capital, aucune garantie
absolue — §2bis.1, §2bis.4.3). Le texte ci-dessous est la version
adjugée ; les versions soumises antérieurement (sha256 `e556d93a…`, commit
`3b73898` ; sha256 `619fd049…`, commit `9dd1db4`) n'ont jamais été en
vigueur.

**R5 (2026-09-03, décision produit de Vincent — roadmap incrémentale
MVP 0 → MVP 3 ; mandat de conception et de gouvernance, aucun code).**
Un ajout normatif, **§2quater Expositions d'acceptation**, et rien
d'autre : la construction de l'exécuteur cesse de dépendre de la
gouvernance complète des stratégies. R4 écrivait « aucun vrai fill sans
candidat V2 admissible » (§2ter.7) : cette clause ne vaut plus que pour
les fills **de candidat**. Deux expositions réelles hors pipeline sont
définies, fermées et bornées — le **canary** (MVP 0 : un aller-retour réel
minimal, sans stratégie) et le **driver** (MVP 1 : une stratégie de
référence unique, `driver-ema-v1`, driver d'acceptation du système) — sur
un **compte d'acceptation** distinct de tout compte S4, sous un plafond
normatif `B_acc ≤ 50 $`, strictement inférieur à `B0`. **Clause de
non-preuve** (§2quater.1.2) : ni le canary ni le driver ne sont des
candidats, ne produisent de regard, de readout, de preuve d'alpha ni
d'argument de promotion ; ils ne comptent ni dans le throttle, ni dans `M`,
ni dans le dénominateur de sélection ; le driver n'est ni une
ré-instanciation §5bis ni une résurrection de H1. La gouvernance complète
(§2–§6 : génération, sélection, stress, champion/challenger) devient
**MVP 3, différée — pas modifiée**. Gouvernance §1.0bis : incertitude
décisionnelle réduite = *l'exécuteur peut-il réaliser sur Hyperliquid un
aller-retour réel sûr, récupérable et comptabilisé, indépendamment de tout
candidat ?* ; métriques protégées = **time-to-first-real-fill de la
machine** (6, nouvelle — le chemin d'exécution n'attend plus le chemin
candidat, et le premier fill du canary arrête cette horloge) et **coût réel
d'acceptation** (7, nouvelle — capital déposé, frais, P&L net en dollars,
consolidés dans le bilan réel de la machine). La métrique 2 reste celle du
**candidat**, intacte. **Rien d'autre ne change** : stages, gates, kills,
seuils, budgets (§2–§6), §2bis, §2ter.1–2ter.6, §5bis et l'amendement
champion R1 sont repris à l'identique ; §1.0bis reçoit les métriques 6 et
7 sans modifier les cinq premières ; §2ter.6.4, §2ter.7 et §5 renvoient à
§2quater. **Adjudication unique du 2026-09-03, avant gel** (revue
indépendante, sept objections) : six VALID corrigées en une passe —
comptabilité exhaustive et horloge machine (§1.0bis 6–7), MVP 1 fermé
par construction (§2quater.3.6–3.7), frontières d'exposition et fenêtre
non protégée reconnues (§2quater.2.8), « flat + BLOCK » = §2ter.2.6
partout (§2quater.0), niveaux de preuve H / T / M séparés
(§2quater.2.1, 2.7), mandat de code séquencé avec règles d'arrêt
(§2quater.6) — et **deux arbitrages Vincent, tranchés le 2026-09-03** :
le plafond `B_acc ≤ 50 $` devient **normatif** (§2quater.4) et les bornes
terminales de MVP 1 sont fixées à **quatre semaines live et vingt ordres
non reduce-only**, capital déposé une seule fois (§2quater.3.6) — les
valeurs recommandées, ratifiées. La première
soumission R5 (sha256 `270d0ced…`, commit `27a64b3`) n'a jamais été en
vigueur. R5 remplace R4
(sha256 `58a9eb11…`, commit `67bda1b`) ; **aucun résultat n'est
invalidé** — aucun candidat n'a traversé le pipeline V2 sous R4. **V5.2,
son annexe G.2, la Stratégie Positionnement (M1-C1), ses règles, son
sizing, son absence de stop, son hash, son protocole et son shadow restent
strictement inchangés.** Aucun fichier de #407 n'est touché ; le mandat de
code MVP 0 (§2quater.6) est celui que §2ter.6.4 annonçait.

**R6 (2026-09-10, gelée le même jour ; décision
produit de Vincent : validation humaine des intentions avant toute
augmentation du risque ; mandat de conception, aucun code).** Un ajout
normatif, **§2quinquies Approbation humaine des intentions augmentant le
risque**, et les alignements qu'il impose dans §2quater, nommés un à un.
Doctrine : avant chaque action qui augmente le risque, Vincent examine
une fiche d'intention et l'approuve ou la refuse, décision binaire ;
toute modification est une intention nouvelle ; silence, erreur ou
expiration = aucun ordre ; autorisation consommable une seule fois, liée
exactement à l'intention et à une courte fenêtre ; aucune approbation
pour une action qui réduit le risque ; tout est conservé. Ce que R6
change dans §2quater, et rien d'autre : §2quater.2.2 (entrée du canary en
ordre limite IOC au prix absolu de la fiche, règle du stop déclarée par
le plan, plafond de propositions, comptage des intentions consommées) ;
§2quater.2.4 (le GO reste l'acte de financement ; l'entrée reçoit son
approbation propre ; champs du GO suivant) ; §2quater.2.5 et §2quater.4
(capital conservé entre deux runs d'acceptation) ; §2quater.2.7 (quatrième
verdict **NON OUVERT**, classification de chaque critère en quatre
classes, priorité des verdicts, preuve du rejet sans `oid`) ;
§2quater.3.2 (approbation obligatoire, aucun commutateur) ; §2quater.3.5
(intervention définie, approbateur scripté hors live) ; §2quater.3.7 D6 ;
§2quater.5 et §2quater.6 (lots L4a, mesures de classe C ajoutées à la
répétition générale L4) ; §1.0bis métrique 7 (coûts de transfert, capital
conservé compté une fois) ; §2ter.7 par renvoi. **Ajouts normatifs
numérotés, tous ratifiés par Vincent le 2026-09-10 dans leur formulation présente** : N1 statut NON
OUVERT ; N2 conservation du capital ; N3 GO suivant à dépôt nul ; N4
métrique 7 ; N5 comptage des consommations ; N6 seconde intention après
non-envoi prouvé (option a, ratifiée : admise uniquement après un non-envoi positivement prouvé, avec nouvelle approbation, jamais après un état indéterminé, sans dépasser les budgets) ; N7 preuve absente → NON
TERMINÉ ; N8 correspondance kills → verdicts ; N9 verdict à deux champs
et priorité. **Arbitrages tranchés par Vincent le 2026-09-10, tous dans le
sens recommandé** : A1 bot Telegram dédié ; A2 GO de financement et
approbation de l'entrée comme deux actes séparés ; A3 stop du canary à
2 % du prix exécuté, dimensionné sur la position relue ; A4 validité dix
minutes et trois propositions maximum par run ; A5 double appui
Approuver puis Confirmer ; A6-1, A6-2, A6-3 — affichage trompeur sous
jeton compromis, téléphone déverrouillé volé, VPS compromis — **acceptés
pour le MVP sous compte dédié et plafond `B_acc ≤ 50 $`**, ce plafond
restant le capital financé et jamais une garantie de perte totale, sans
autoriser une augmentation future de capital. Chaque valeur ou option
porte la mention de sa ratification dans le texte. **Corrections de cohérence apportées à la revue du projet du 2026-09-10, sans arbitrage** : prix représentable et portée du notionnel selon le sens (§2quinquies.2–3) ; doctrine, tests et règle d'arrêt de la publication alignés sur la garantie choisie (§2quinquies.1, 5.2, §2quater.6 L4a-1, L4a-2) ; NON OUVERT ne réécrit aucune classe de critère (§2quater.2.7) ; secours humain de sûreté distingué des actions automatiques, jamais retardé, toujours compté (§2quinquies.7, §2quater.3.5, D6). **Corrections de cohérence du second tour de revue du projet, 2026-09-10, sans arbitrage** : fins locales d'intention toutes conservées, avec leur écrivain, leur représentation et leur preuve (§2quinquies.4, 5.1) ; issue d'exchange et issue locale jamais confondues ; classification de C5 à C8 selon le chemin exercé et verdict sans renvoi pour un run sans exécution à preuve requise manquante (§2quater.2.7) ; quantité demandée, quantité exécutée et notionnel réalisé distingués, plancher d'une vente rapporté à la quantité exécutée seulement (§2quinquies.2–3). **Précision rédactionnelle du troisième tour, sans changement de garantie** : dans la table des fins locales, la raison `restart` est distinguée de la raison `fenêtre` — la reprise expire toute intention non consommée sans affirmer que sa fenêtre est close, la preuve étant la ligne `block` de reprise du journal L1 (§2quinquies.4). **Rien d'autre ne change** : §2 à §6,
§2bis, §2ter.1–2ter.6, §5bis, l'amendement champion R1, V5.2, G.2, la
Stratégie Positionnement, son protocole et son shadow sont repris à
l'identique ; aucun fichier de L1, L2 ou L3 n'est touché, et les mesures
T de classe C prises sous R5 restent valides parce que §2ter.5 et
§2quater.2.3 n'ont pas bougé d'un octet. R6 remplace R5 (sha256 `87fea039…`, commit `29c86b6`) ; **aucun
résultat n'est invalidé** — aucun candidat n'a traversé le pipeline V2
sous R5. **Gelée** : sha256 dans `docs/v5/FREEZE.json`, ligne
`machine-v2-r6-freeze` dans `PREREGISTRATIONS.jsonl`. **Chaîne de revue
indépendante**, transmise par Vincent, sept passes sur des objets
hashés, aucun n'ayant été en vigueur : dossier initial (sha256
`0401f7f9…`) GO WITH CONDITIONS sur l'orientation, BLOCK sur le gel ;
addendum 1 (`04f64067…`) ; addendum 2 (`f32249a7…`) ; projet 1
(`9c9dfa23…`) GO WITH CONDITIONS pour la rédaction consolidée ; projet 2
(`148acf18…`) ; projet 3 (`e8db79d0…`) GO WITH CONDITIONS pour la
ratification, note de conception documentaire 4/5 sans revendication de
preuve d'implémentation ; projet 4 (`96e48984…`) GO pour ratification,
suivi des décisions de Vincent ci-dessus. Les preuves de code L4 restent
dues après ce gel, sous un mandat distinct.

**R7 (2026-09-10, gelée le même jour ; mandat documentaire étroit de
Vincent, aucun code).** Un seul objet : **rendre atteignables, par le seul
fait de l'exécuteur, les conditions de PASS de la classe C de §2ter.5**.
Trois d'entre elles attendaient un fait extérieur que personne ne peut
provoquer — un ordre posté à l'écart du carnet et *laissé se remplir
entièrement*, un *fill partiel naturel*, et les fills lus sur ces deux-là.
Un ordre `Alo` posté à l'écart ne peut pas s'exécuter à l'envoi, et ne
s'exécutera ensuite que **si le marché vient à lui** — ce que l'exécuteur
ne peut ni provoquer ni garantir dans la fenêtre d'un run : le prédicat ne
pouvait pas être rendu vrai, et la lecture de fills qui s'y adossait
tombait avec lui. **Cette impossibilité a été établie sur le texte et la
posture de prix seuls, avant toute campagne et avant toute donnée
externe** ; elle ne rapporte aucun résultat d'essai.

**Ce que R7 remplace, et rien d'autre.** La classe C de §2ter.5 énonce
désormais **deux primitives**, toutes deux exécutables à volonté :
*(1)* **l'ordre qui repose** — posté `Alo` à l'écart du carnet,
**observé ouvert**, puis **annulé et relu terminal** (même `oid`, statut
de la classe *Annulé*, zéro fill) ; *(2)* **l'ordre distinct
volontairement exécutable** — limite IOC traversant le carnet, dont le
fill est **causé et non attendu**, **fill relu**, **tentative
d'annulation après le fill** (réponse d'erreur documentée, puis relecture
terminale), **fills retrouvés par `oid`** dans `userFills` et
`userFillsByTime`, **clôture reduce-only** et **position relue nulle**.
**Le chemin de l'accusé perdu sur l'ordre qui repose est conservé
intégralement** : accusé jeté côté client après envoi, `orderStatus(cloid)`
finissant par rendre un `oid` et un statut — jamais un `unknownOid`
définitif —, puis neutralisation par `cancelByCloid`. **Le fill partiel
naturel et le passage repos → exécuté deviennent des observations
facultatives** : enregistrées et publiées si elles surviennent, jamais une
condition de PASS, jamais un motif de non-terminaison.

**Ce que R7 ne relâche pas, et le redit.** L'arrêt sur inconnu,
l'interdiction de conclure tant qu'un ordre est **potentiellement vivant**,
et le refus de tout PASS sur une **mise à plat non établie**. Une
observation facultative ne crée aucune tolérance ailleurs ; l'épuisement
d'un budget de sondages reste un arrêt sur inconnu, jamais un PASS. Un
ordre **rejeté à l'entrée** ne mesure rien : le scénario est **non mesuré**,
ce qui **bloque la porte** sans ordonner de retour en conception — cette
clause ne vise qu'une propriété mesurée et contredite.

**Les règles d'approbation humaine de R6 sont conservées intégralement** :
§2quinquies en entier, les alignements qu'il impose dans §2quater, la
métrique 7 de §1.0bis, N1–N9 et A1–A6 — **aucune règle, aucun seuil, aucun
budget, aucun verdict, aucune machine d'état ne bouge**. La seule écriture
à l'intérieur de §2quinquies est un **renvoi de trois lignes** en
§2quinquies.10, rappelant que cette sous-section énonce ce que **R6** ne
changeait pas ; il ne modifie aucune garantie et n'en ajoute aucune. R7
n'ouvre aucune intention, aucun mandat de code, aucun lot L4.

**Alignements imposés, nommés un à un** : §2ter.5 (cellule de classe C et
paragraphes de clôture) ; §2quater.2 point *(b)* et §2quater.6 point 4,
qui énuméraient les scénarios par leurs anciennes étiquettes ; le critère
C5 de §2quater.2.7, qui nommait le chemin d'accusé perdu ; §2quinquies.10,
qui reçoit le renvoi disant qu'il énonce ce que **R6** ne changeait pas ;
et, hors de ce fichier, `docs/machine/PLAN-EXECUTION-EXTERNE.md` §1 et
§4.6.

**Étiquettes retirées, dette déclarée.** Les anciens noms `C1a`–`C1d` et
`C4a`–`C4c` sont **retirés** plutôt que redéfinis : un nom réutilisé pour
un scénario différent se relit faux en silence. Les documents de contrat
de code les portent encore — `docs/machine/L3-PLAN.md`,
`L3-PILOT-CONTRACT.md`, son addendum 1, `EXECUTION-PROPRIETES.md`,
`MUTATION-EXECUTION.json`, `docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-*` :
ils décrivent le protocole **antérieur à R7** et **ne valent plus
énumération de l'ensemble à mesurer**, qui est celui de §2ter.5 seul. Leur
réalignement, et celui du code de sonde qu'ils contractent, est une
**dette d'un mandat distinct** ; **aucune mesure de classe C ne se publie
sous R7 avant qu'il soit tenu**. Rien de cela n'est fait ici : R7 ne
touche aucun fichier de L1, L2 ou L3, aucun test, aucune ligne de code.

**Aucun résultat n'est invalidé, et aucune mesure ne l'est non plus,
parce que l'ensemble des mesures de classe C publiées est vide** :
`data/probe/` n'existe pas dans l'arbre, aucun rapport de campagne n'y
figure, aucun réseau d'essai n'a été contacté. La phrase de R6 sur la
validité des mesures T prises sous R5 portait déjà sur cet ensemble vide.
C'est la raison d'être du calendrier : la révision intervient **avant
toute campagne et avant toute donnée externe**, donc l'invariant 10/19
s'applique **sans perte**. **Rien d'autre ne change** : §2 à §6, §2bis,
§2ter.1–2ter.4, §2ter.6, §2ter.7, §5bis, §2quater hors les trois renvois
nommés, §2quinquies, V5.2, G.2, la Stratégie Positionnement, son protocole
et son shadow sont repris à l'identique. R7 remplace R6 (sha256
`abdb33b4…`, commit `56181a7`) ; **aucun candidat n'a traversé le pipeline
V2 sous R6**. **Gelée** : sha256 dans `docs/v5/FREEZE.json`, ligne
`machine-v2-r7-freeze` dans `PREREGISTRATIONS.jsonl`.

**Une seule inscription au registre, portée ici.** La ligne
`machine-v2-r7-freeze` est **l'unique pré-enregistrement de cette révision
du protocole de sonde testnet**. Elle nomme les deux primitives, les
critères de chacune, et le caractère **facultatif** des observations de
fill partiel naturel et de passage repos → exécuté. La PR d'implémentation
qui réalignera les documents de contrat de code et le code de sonde
**n'ouvre pas une seconde inscription pour la même décision** : elle
s'exécute sous celle-ci. Le registre ne porte, à ce stade, **aucune
empreinte de code** — aucune n'existe, et une inscription n'anticipe jamais
un objet que personne n'a lu. **Aucun dossier de
revue n'est versé** : le mandat l'exclut ; la revue adverse de cette
révision est rendue à Vincent avec la PR.

**R8 — « Le récepteur Telegram réutilise les seules primitives d'écriture
durable » (2026-09-15, gelée le même jour ; précision normative étroite
décidée par Vincent, aucun code).** Un seul objet : **lever une contradiction
de lecture** entre deux phrases gelées. D'un côté, la frontière d'import du
récepteur Telegram — « Il n'importe ni L1, ni L2, ni le runner, ni le SDK, ni
`wiring` » (§2quinquies.8, frontière de confiance : le récepteur Telegram,
point 2) et « aucun import de L1, L2, du runner ni du SDK » (§2quater.6, ligne
du lot récepteur Telegram, L4a-2). De l'autre, la règle de durabilité des
registres — « Toute écriture passe par `write_durably` de L1 » (§2quinquies.5,
registres, durabilité, publication, modèle de panne). Lue sur la clôture
transitive des imports, la première interdisait ce que la seconde exige, et
que les registres livrés font déjà : `registry` et `publication` importent
`write_durably`, `sync_directory` et `ExecutionRefusal` du module d'exécution
de la couche d'identité (L1). La contradiction a été relevée **avant toute
ligne du récepteur**.

**Décision de Vincent, 2026-09-15 — lecture « primitives durables seules »** :
le récepteur peut réutiliser, directement ou par les registres déjà livrés,
les primitives communes d'écriture durable exigées par la spécification ; il
n'importe **aucun** module d'ordre, de transport Hyperliquid, de runner, de
SDK, de sûreté d'exécution ou de câblage ; **aucune copie** de
`write_durably`, de la synchronisation du répertoire ni d'aucune autre
primitive de durabilité n'est autorisée.

**Ce que cette révision écrit, et rien d'autre** : une phrase de précision au
point 2 de §2quinquies.8, et un renvoi à cette phrase dans la ligne du lot
récepteur Telegram de §2quater.6. La règle d'arrêt « tout import interdit →
pas de L4a-3 » (pas de port et câblage de l'ordre approuvé) se lit sur cette
définition, **inchangée** dans son texte. **Aucune règle, aucun seuil, aucun
budget, aucun verdict, aucune machine d'état ne bouge** ; toutes les autres
phrases sont reprises à l'identique. **La dette déclarée par la révision R7
(« chaque condition de réussite de la sonde testnet atteignable par
l'exécuteur seul ») est reprise telle quelle** : les documents de contrat de
code de la sonde testnet et de la porte (L3) et le code de sonde portent
encore le protocole antérieur, aucune mesure de la sonde testnet (classe C)
ne se publie et aucune campagne ne se lance avant leur réalignement.

**Aucun résultat n'est invalidé** : aucun récepteur n'existe, aucune mesure
du registre d'intentions n'a été prise, aucun réseau d'essai ni aucun bot n'a
été contacté ; le code livré du registre d'intentions et de la fiche
(L4a-1) est déjà conforme à la précision, et l'artefact de mutations épingle
des empreintes de code, pas celle de ce texte. Cette révision remplace la
révision R7 (sha256 `5a12f5b4…`, commit `3317d9e8`). **Gelée** : sha256 dans
`docs/v5/FREEZE.json`, ligne `machine-v2-r8-freeze` dans
`PREREGISTRATIONS.jsonl`, **unique inscription** de cette précision. **Aucun
dossier de revue n'est versé** : le mandat l'exclut.

**R9 — « Un fill ancien ne bloque pas le coin » (2026-09-21, gelée le
même jour ; révision normative étroite décidée par Vincent après la revue
adverse du 2026-09-21 sur le commit `c4aaa99`).** Un seul objet : **lever
une contradiction entre deux textes** sur l'effet d'un fill d'`oid` inconnu
du journal et daté avant le run. §2ter.3.3 le rendait bloquant sans
condition de date : le coin devenait INDÉTERMINÉ et aucun ordre ne pouvait
plus s'y ouvrir. Le contrat de preuve de la sonde (L3, §5.6) le tient pour
« historique, compté dans le rapport, jamais assimilé, jamais bloquant »
hors de la fenêtre `[T0 − Δ, T1 + Δ]`. Le noyau suivait la première règle,
le lecteur final la seconde. Sur un compte qui a un historique, la première
campagne testnet (run `testnet-l3-20260921`) s'est arrêtée à sa première
réconciliation sur cinq fills ETH du 2026-09-12.

**Décision de Vincent, 2026-09-21** : le même compte doit pouvoir servir
malgré son historique. Seul un fill d'`oid` inconnu **daté dans la fenêtre
active** rend le coin INDÉTERMINÉ. Un fill antérieur à la fenêtre reste
visible, compté et publié comme **historique**, mais ne bloque pas à lui
seul. Règles fixées par cette décision :

1. la fenêtre est celle du contrat, `[T0 − Δ, T1 + Δ]`, avec `Δ = 24 h`
   tant qu'aucune autre borne n'est mesurée ; les bornes sont
   **inclusives** ;
2. une date absente, mal typée, négative ou incohérente n'est **jamais**
   historique par défaut : elle bloque, ou rend la lecture inutilisable ;
3. un ordre ouvert d'`oid` inconnu reste INDÉTERMINÉ, **sans fenêtre** ;
4. une position actuelle non expliquée reste détectée par la lecture des
   positions et la dérive, **sans fenêtre** ;
5. un fill attribué à une identité du journal se rapproche normalement ;
6. une tentative rompue du même run reste couverte par les identités
   durables du run ; si l'un de ses fills reste inconnu et tombe dans la
   fenêtre, il bloque ;
7. la même sémantique vaut pour la sonde testnet, le canary et les runs
   d'acceptation suivants : **une seule définition** de la fenêtre, jamais
   deux ;
8. aucun compte neuf n'est créé pour contourner le défaut.

**Ce que cette révision écrit, et rien d'autre** : le point 3 de §2ter.3
(la fenêtre, pour les seuls fills), et la condition *(b)* de fin propre du
canary en §2quater.2.7, qui renvoie à ce point. **Rien d'autre ne bouge** :
les ordres ouverts, la dérive, la ligne sans `oid` ou sans coin (§2ter.3.4),
le plafond d'historique, les seuils, les budgets, les verdicts et les
machines d'état sont repris à l'identique.

**Ce qui en découle pour le code, sous cette seule inscription** : le
transport porte l'horodatage de l'exchange de chaque fill ; le noyau
applique la fenêtre aux seuls fills d'`oid` inconnu ; le lecteur final et
le canary lisent la même définition. Les fichiers de code gelés par
empreinte le sont de nouveau, sur leurs nouvelles empreintes.

**Aucun résultat n'est invalidé** : aucune mesure de classe C n'est
établie par la campagne du 2026-09-21, qui s'est arrêtée sur BLOCK avant sa
porte de retrait, et aucun canary n'a tourné. Cette révision remplace la
révision R8 (sha256 `306d1990…`, commit `1ff96828`). **Gelée** : sha256
dans `docs/v5/FREEZE.json`, ligne `machine-v2-r9-freeze` dans
`PREREGISTRATIONS.jsonl`, **unique inscription** de cette décision.

---

## 1 · Architecture cible

### 1.0 Finalité — le KPI de la machine (revue R1, clause de garde)

**Le KPI économique de la machine n'est PAS son taux de kill.** S0-S3 sont
des filtres dont l'unique raison d'être est de minimiser le temps et le
capital gaspillés **avant le vrai trading**. Le centre de la machine est
S4/S5, et ses indicateurs — publiés dans la Control Tower, revus à chaque
readout machine — sont **les cinq métriques primaires du §1.0bis** (R3 ;
la liste R2 de cette clause est remplacée, pas complétée).

Une machine excellente pour tuer des candidats mais lente à engager du
capital réel est un **échec** au regard du cap OpenInterests. Quand un
arbitrage de conception oppose une protection marginale à du
time-to-micro-live, la charge de la preuve est sur la protection (les
protections non négociables restent §1.2 et les invariants — tout le reste
se justifie contre cette clause).

### 1.0bis North Star & Operating Metrics (R3 — normatif)

*Objet : que le cap économique ne dépende ni de la mémoire d'une
conversation ni du modèle actif. Cette section est canonique — §1.0 et
§4.2 y renvoient. Elle ne modifie aucun stage, gate, kill, seuil ni budget
des §2–§6.*

**North Star.** Maximiser le R net réel et durable du portefeuille et la
vitesse d'amélioration de ce R, sous contraintes de drawdown, capital,
capacité, temps et complexité opérationnelle. Le research, les stress
tests, le shadow et les kills sont des **moyens de réduire le coût de
l'information**. Ils ne sont jamais des objectifs de la machine.

**Métriques primaires.** Mesurées sur les sources append-only (registre,
pré-enregistrements, journal de fills réels) — jamais déclarées.
`UNKNOWN` tant qu'elles ne sont pas mesurables, jamais 0.
`programme_open` = `ts` de la ligne `program_open` du programme dans
`PREREGISTRATIONS.jsonl`.

| # | Métrique | Définition opérationnelle | Source |
|---|---|---|---|
| 1 | **R net réel du portefeuille** | `R_an` sur fills réels, net des frais, du funding et du slippage réalisés | journal de fills réels S4/S5 |
| 2 | **Time-to-first-real-risk (candidat)** | `programme_open` → premier fill réel en S4 du programme. L'entrée en S4 au registre n'arrête pas l'horloge : c'est le fill. Un fill d'acceptation (§2quater) n'appartient à aucun programme : il n'arrête pas cette horloge — il arrête la 6 | prereg → journal de fills |
| 3 | **Time-to-economic-verdict** | `programme_open` → première transition registre d'un candidat du programme vers KILL, INDÉTERMINÉ ou production (S5). Un programme dont S1 ne produit aucun candidat est clos par KILL | prereg → `REGISTRY.jsonl` |
| 4 | **R improvement velocity** | variation de (1) entre deux readouts machine consécutifs, rapportée au temps écoulé ; `UNKNOWN` avant deux readouts | readouts machine |
| 5 | **Capital maximal perdable par verdict** | somme des `capital_max_loss_usd` déclarés à l'entrée de chaque palier S4/S5 du candidat, à la date de son verdict | `REGISTRY.jsonl` |
| 6 | **Time-to-first-real-fill (machine)** *(R5)* | adoption de Machine V2 (commit `1fe00b3`, 2026-09-01) → **premier fill réel de la machine, toute exposition confondue** — le fill d'entrée du canary l'arrête. C'est l'horloge que R5 raccourcit | journal d'acceptation, journal de fills réels |
| 7 | **Coût réel d'acceptation, et bilan réel de la machine** *(R5)* | par run d'acceptation (canary, driver) et cumulé : capital déposé, frais et funding payés, P&L net réalisé en dollars, perte maximale subie, durée d'exposition, **coûts de transfert** de dépôt et de retrait constatés sur les soldes datés, jamais présumés nuls *(R6, N1–N4)* ; un capital **conservé** d'un run au suivant sur le même compte d'acceptation (§2quater.4) est compté une fois, attribué au run qui l'a déposé, sa durée d'exposition courant du dépôt au retrait *(R6, N4, ratifié 2026-09-10)*. Consolidé dans le **bilan réel de la machine** = Σ sur tous les comptes réels (acceptation, S4, S5) du capital déposé, des frais et du P&L net en dollars. **Aucune perte, aucun frais, aucun capital réellement exposé n'en disparaît** — la non-preuve stratégique (§2quater.1.2) n'est pas une non-comptabilité | journal d'acceptation + soldes datés (`accountValue` avant / après chaque run) ; `REGISTRY.jsonl` pour `B0` |

**Séparation, dérivée de la North Star.** La métrique 1 est en unités de
`R` sur les fills de **candidats** : le canary et le driver n'ont pas de
`R` (pas de sizing par risque, pas d'hypothèse), ils n'y entrent pas — les
y mettre corromprait la mesure sans rien comptabiliser de plus. La
contrainte de **capital** de la North Star est tenue par la 7, exhaustive
en dollars ; la contrainte de **temps** par la 6, que le canary arrête.
Les fills d'acceptation vivent dans un journal d'acceptation distinct du
journal de fills réels S4/S5, attribués par `strategy_id` ; leur capital
n'entre pas dans la 5 (aucun verdict de candidat) mais compte dans
l'enveloppe §5 tant qu'il est déposé, et dans la 7 toujours.

**Diagnostiques uniquement** : taux de kill, nombres de backtests, de
candidats, d'essais et de signaux. Ils se publient (§4.2, santé machine),
ils ne se pilotent pas. Le *time-to-scale* de R2 devient secondaire,
subsumé par 3 et 4.

**Règle de gouvernance.** Toute nouvelle tâche (mandat, PR, ligne de
pré-enregistrement) identifie explicitement :

- l'**incertitude décisionnelle** qu'elle réduit ;
- la **métrique primaire** qu'elle améliore ou protège.

Une tâche qui améliore uniquement la sophistication du research et retarde
le capital réel sans réduction matérielle du risque : **défaut = ne pas
faire**. Cette règle arbitre entre tâches ; elle ne lève jamais §1.2, les
invariants, le registre de pré-enregistrement, ni un kill déclenché.

**M1-C1** reste grandfathered (protocole propre, `EXPERIMENT-3-M1-PROTOCOL`
A1) et **ne constitue pas le chemin critique de Machine V2** : le chemin
critique est le premier candidat V2 — ré-instanciation legacy (§5bis) ou
programme ouvert en S0 sous cette spec — jusqu'à son premier fill réel
(métrique 2).

### 1.1 Les objets

| Objet | Définition | Identité |
|---|---|---|
| **Programme** | Une famille de mécanisme (ex. M1 = pression de positionnement, M2 = options, M3 = carnet) | nom + memo de mécanisme hashé |
| **Candidat** | Une règle exécutable issue d'un programme | sha256 du bundle (règles + paramètres + témoins + signe attendu). **Toute modification = nouveau candidat, nouveau T0, preuve antérieure annulée** |
| **Champion** | Candidat ayant atteint S5-SCALE ; production protégée | même identité, immuable. Se fait concurrencer, jamais retoucher : comparateur publié pour tout challenger, décisionnel à l'allocation marginale seulement (S5.5) |
| **Harnais** | Plomberie partagée, construite une fois : moteur exp1 (univers PIT, 3 fills, bootstrap, résolution unique), témoins standard, batterie de stress, shadow runner, registres | versionné, golden-pinné — jamais spécifique à une expérience |

### 1.2 Le principe de non-contamination, généralisé

1. **L'historique ne confirme jamais.** Toute donnée antérieure au T0 d'un
   candidat sert à deux choses seulement : explorer (S1) et casser (S2).
   La confirmation vit strictement post-T0 (forward), comme M1.
2. **Une fenêtre regardée avec outcomes par quiconque est brûlée pour tout le
   monde** (le chercheur est unique : Claude — la contamination passe par sa
   mémoire, pas seulement par le code). Tenue dans `DATA-EPOCHS.md`.
3. **Holdout-2 reste scellé** : réserve machine unique, ouvrable une seule
   fois, sur décision Vincent, pour un usage qui sera pré-enregistré avant
   ouverture. Aucun stage du pipeline n'y a droit par défaut.
4. **La recherche ne touche jamais un gelé** : candidats gelés, champions et
   leurs journaux vivent sous des chemins que S1 n'importe jamais ; toute
   correction d'infra sur un gelé qui change la sémantique du signal = nouveau
   candidat (retour S2).

### 1.3 Ce qui change par rapport à M1 (doctrine, pas rétroactif)

| M1-C1 (conservé tel quel) | Machine V2 (challengers futurs) |
|---|---|
| Shadow = 8 semaines minimum, porteur de la preuve paper | Shadow = validation **technique** (parité data/code), durée minimale ; la preuve paper longue est remplacée par le **stress historique S2** |
| Regards calendaire + N | Regards du micro-live pilotés par **N d'abord** (time-to-information) |
| Protocole écrit par expérience | Stages, gates et artefacts **standardisés** ; un protocole par candidat = une instanciation de paramètres, pas une réécriture |
| Micro-live après confirmation paper | Micro-live dès que les incertitudes restantes sont **live-only** et la perte max bornée — c'est une expérience d'information, pas une récompense |

---

## 2 · State machine des stages

```mermaid
flowchart LR
    S0["S0<br/>MÉCANISME"] -->|PASS| S1["S1<br/>EXPLORATION<br/>RAPIDE"]
    S1 -->|"candidat gelé (T0)"| S2["S2<br/>STRESS<br/>HISTORIQUE"]
    S2 -->|PASS| S3["S3<br/>SHADOW<br/>TECHNIQUE"]
    S3 -->|"PASS + GO Vincent"| S4["S4<br/>MICRO-LIVE<br/>BORNÉ"]
    S4 -->|"preuve réelle"| S5["S5<br/>SCALE<br/>(champion)"]
    S0 & S1 & S2 & S3 & S4 & S5 -.->|KILL| K["☠ KILLED<br/>(verdict publié)"]
    S2 -.->|"KILL, budget S1 restant"| S1
    S4 -.->|indéterminé terminal| I["INDÉTERMINÉ<br/>DÉFINITIF"]
```

Statuts d'un candidat dans le registre : `EXPLORING → FROZEN → STRESSED →
SHADOW → MICRO_LIVE → CHAMPION | KILLED | INDETERMINATE`. Aucune autre
transition. Un retour en arrière n'existe pas : un candidat modifié est un
candidat neuf.

### S0 · MÉCANISME

1. **Objectif** : établir qu'un edge *devrait* exister — qui perd de l'argent
   en face, pourquoi ça persiste, sur quel horizon, avec quelle capacité — et
   que le substrat de données est acquis ou acquérable dans le plafond.
2. **Inputs autorisés** : structure de marché, littérature, registre
   `BRIQUES.md`, inventaire de données (existence/couverture, **jamais les
   outcomes**). Zéro backtest.
3. **Outcomes** : aucun ne peut être produit — rien à sceller.
4. **Modifiable** : tout (c'est un memo).
5. **Gelé en sortie** : le memo de mécanisme (question décisionnelle,
   falsifieurs, substrat déclaré + exclusions, budget S1 : essais + jours).
6. **Gate** : PASS = mécanisme falsifiable + adversaire identifié + données à
   coût ≤ plafond + capacité plausible. KILL = pattern sans mécanisme, coût
   hors plafond, ou redite d'une hypothèse tuée sans information nouvelle.
7. **Budget temps** : ≤ 0,5 j.
8. **Budget capital** : 0 $ (achat data = escalade Vincent, comme aujourd'hui).
9. **Artefacts obligatoires** : `docs/programs/<P>/MECHANISM.md` hashé ; ligne
   prereg `kind=program_open` ; ligne registre.
10. **Passage** : prereg committée. Ouvre un slot S1 si le budget de
    parallélisme (§5) le permet.

### S1 · EXPLORATION RAPIDE

1. **Objectif** : produire UN candidat justifié par son mécanisme, ou tuer le
   programme vite (l'équivalent généralisé de l'étage E de M1).
2. **Inputs autorisés** : fenêtres brûlées uniquement (bornes déclarées au
   S0 ; jamais Holdout-2, jamais de forward). Harnais standard. Témoins
   présents dès le premier essai : T-BH + jumeau prix-seul (ou jumeau «
   feature retirée » adapté au mécanisme, déclaré au S0).
3. **Outcomes** : **visibles** — itération autorisée, mais chaque regard =
   une ligne AVANT dans `docs/programs/<P>/TRIALS.jsonl` (hypothèse de
   l'essai, features, fenêtre, ce qui l'invaliderait). Aucun essai hors
   registre ; les morts restent visibles.
4. **Modifiable** : tout ce qui concerne le candidat en construction.
5. **Gelé en sortie** : le bundle candidat (règles, features, paramètres,
   signe attendu, témoins, sizing) hashé — c'est **T0**. Plus l'instanciation
   des gates S2/S3/S4 (seuils numériques remplis dans les gabarits §3).
6. **Gate** : sortie ssi le candidat bat SES DEUX témoins en
   `Calmar_robuste` avec marge > 0,05 sur la fenêtre d'exploration complète,
   pessimiste (définition M1 §4.3, reprise telle quelle). Sinon, à
   épuisement du budget : **KILL programme** (équivalent E3-K1).
7. **Budget temps** : défaut ≤ 2 j / ≤ 20 essais (fixé au S0 ; jamais étendu
   en cours de route).
8. **Budget capital** : 0 $.
9. **Artefacts** : TRIALS.jsonl complet ; candidat hashé ; ligne prereg
   `kind=candidate_rule` (nombre d'essais consommés PUBLIÉ à côté — la
   pénalité de sélection est déclarée) ; ligne registre.
10. **Passage** : commit de gel horodaté (T0) + prereg → S2 immédiatement.

### S2 · STRESS HISTORIQUE STANDARDISÉ *(le stage nouveau)*

1. **Objectif** : essayer de **casser** le candidat gelé avec les données déjà
   en main, avant de dépenser du calendrier ou du capital. Asymétrie
   assumée : sur fenêtres brûlées, un stress **peut tuer, ne peut jamais
   confirmer** (le candidat a été ajusté dessus — survivre n'est pas une
   preuve, mourir est une information).
2. **Inputs autorisés** : fenêtres brûlées + le bundle gelé. Jamais Holdout-2,
   jamais de donnée post-T0.
3. **Outcomes** : visibles (tout est côté exploratoire).
4. **Modifiable** : RIEN du candidat. La batterie elle-même est du harnais,
   versionnée — son évolution ne s'applique qu'aux candidats futurs.
5. **Gelé en sortie** : le rapport de stress (hashé) rejoint le dossier du
   candidat — il fait partie de ce que le micro-live devra ne pas contredire.
6. **Gate — batterie standard, seuils instanciés et hashés à T0, AVANT
   exécution** :
   - **K-S2a friction** : coûts pessimistes ×2 → `R_an ≤ 0` sur la fenêtre
     d'exploration = KILL.
   - **K-S2b exécution** : entrée retardée d'une bougie, pire fill → la marge
     de 0,05 sur les deux témoins disparaît = KILL.
   - **K-S2c placebo** : features du mécanisme permutées/décalées (placebo
     défini au gel) à moins de 0,05 Calmar_robuste du candidat = KILL (le
     mécanisme n'apporte rien au-delà de la forme du déclencheur).
   - **K-S2d concentration** : retirer le meilleur coin (jackknife) change le
     signe de `R_an` = KILL.
   - **K-S2e fragilité** : > 50 % du voisinage ±20 % de chaque seuil gelé
     donne `R_an ≤ 0` = KILL (le candidat est un pic, pas un plateau).
   - Le reste de la batterie (sous-périodes/régimes — faible puissance
     déclarée —, sensibilité top-N, transfert inter-venue quand applicable,
     choc de funding) **rapporte sans tuer** : fragilités publiées.
   - PASS = aucun K-S2 déclenché.
7. **Budget temps** : ≤ 1 j (la batterie est automatisée dans le harnais).
8. **Budget capital** : 0 $.
9. **Artefacts** : `STRESS-REPORT.json` hashé ; ligne prereg
   `kind=stress_readout` ; ligne registre.
10. **Passage** : PASS → S3. KILL → le candidat est mort ; le programme
    retourne en S1 **ssi** son budget d'essais/jours n'est pas épuisé (le
    stress raté compte comme un essai consommé), sinon KILL programme.
    **Au plus 2 gels par budget S1** : un deuxième KILL en S2 tue le
    programme — pas de boucle gel-stress industrielle.

### S3 · SHADOW TECHNIQUE MINIMAL

1. **Objectif** : valider la **plomberie**, pas la performance : parité
   data (source live ≡ source recherche), parité signal (le runner VPS émet
   ce que le backtest reconstruit), `UNKNOWN` reconstruit, redémarrage avec
   position, latence, complétude d'archive.
2. **Inputs autorisés** : télémétrie de validité uniquement.
3. **Outcomes** : **la performance paper est SCELLÉE** — écrite chiffrée/
   inaccessible, jamais lue, jamais rapportée. C'est ce qui rend la durée
   courte légitime : un shadow dont on ne lit pas la performance ne consomme
   aucun regard et n'invite aucune décision.
4. **Modifiable** : le code d'infra seulement, chaque fix journalisé. Un fix
   qui change la sémantique du signal = nouveau candidat → retour S2.
5. **Gelé en sortie** : rien de nouveau (le candidat l'est déjà) ; le rapport
   de parité rejoint le dossier.
6. **Gate** : PASS = **14 jours consécutifs** de parité sans écart
   inexpliqué **ET ≥ 5 signaux émis bout-en-bout** (si le candidat est trop
   rare pour 5 signaux en 14 j, extension par tranches de 7 j jusqu'aux 5
   signaux — plafond 6 semaines, sinon BLOCK et revue) **ET ≥ 7 jours
   propres consécutifs APRÈS le dernier fix d'infra** **ET** préconditions
   V5.2 §12.1 : 7 j testnet sans intervention (concurrent), pre-live gate
   haché (retrait refusé par l'agent wallet, `UNKNOWN` reconstruit,
   redémarrage VPS avec position ouverte). KILL/BLOCK = écart de parité
   inexpliqué persistant, trou de données irrécupérable.
   *Pourquoi 14 j et pas moins (challenge de revue, tranché R1)* : la
   fenêtre couvre les événements qui cassent réellement la parité — **2
   rotations hebdomadaires d'univers** (lundis), 2 weekends de liquidité
   mince, ≥ 1 cycle complet de funding backfill — et coïncide avec V5.2
   §12.1 (pas de divergence silencieuse d'une spec gelée). La contrainte
   liante sera le plus souvent les 5 signaux, pas le calendrier. Métrique de
   santé à collecter dès le premier challenger V2 : incidents de parité
   apparus aux jours 8-14 — si elle reste à zéro sur plusieurs candidats,
   raccourcir sera un amendement de harnais versionné, pour les candidats
   futurs seulement.
7. **Budget temps** : 14 j calendaire visés (travail ~0,5 j) ; plafond 6 sem.
8. **Budget capital** : 0 $.
9. **Artefacts** : `PARITY-REPORT.json` ; journal shadow (scellé) ; ligne
   registre.
10. **Passage** : PASS technique + **GO Vincent** (c'est l'entrée du capital
    réel — l'unique sollicitation du pipeline). Le dossier de GO tient en une
    page : mécanisme, essais consommés, stress, parité, perte max.

### S4 · MICRO-LIVE BORNÉ

1. **Objectif** : expérience d'information sur les incertitudes **live-only**
   (fills réels, funding réalisé, slippage, opérationnel) sous perte maximale
   bornée. Ce n'est ni une récompense ni une confirmation — c'est l'achat du
   seul dataset qui reste.
2. **Inputs autorisés** : données live du candidat, strictement post-T0.
3. **Outcomes** : télémétrie opérationnelle (positions, santé, tracking
   d'exécution) **visible** en continu — le P&L réel n'est pas dissimulable
   et ne doit pas l'être. Mais **aucune décision hors regards et kills
   pré-enregistrés** : la visibilité n'ouvre aucun droit d'agir.
4. **Modifiable** : rien du candidat, rien du sizing. Infra sur incident,
   journalisée (même règle qu'en S3).
5. **Gelé en sortie** : le journal live complet (la preuve réelle).
6. **Gate** — asymétrie stricte : les regards intermédiaires peuvent tuer,
   **un seul point peut promouvoir** (R1, condition 1 de la revue) :
   - **Kills agressifs, à tout moment** : DD > 25 % de `C_micro` (kill
     opérationnel anticipé, hard stop — ce n'est **pas** le capital
     exposé, qui est `B0`, §2bis.4.3) ; tracking `|R_modélisé − R_réalisé| > 0,10R`
     médian sur ≥ 30 fills sans cause d'infra corrigée ; incident
     opérationnel non résolu en 72 h → flat + BLOCK.
   - **Regards intermédiaires OBLIGATOIRES, pilotés par N** : regard k
     (k = 1, 2) à `N ≥ 20×k trades ET T ≥ 3×k semaines`. Issues possibles :
     KILL (réfutation `hi90(SR) < 0`) ou CONTINUE — **jamais promouvoir**.
     Témoins re-calculés en paper sur la même fenêtre (SR, marge > 0,10 —
     règle A1 de M1 reprise) : témoins non battus au regard 2 = signal
     publié, pas un kill.
   - **Regard de sortie, unique** : à `N ≥ 60 ET T ≥ 9 semaines`. Tranche
     S5 / KILL.
   - **Terminal, calendaire pur** : si le regard de sortie n'est pas atteint
     à `T = 26 semaines`, un unique regard terminal tranche S5 / KILL /
     **INDÉTERMINÉ DÉFINITIF** (pas de prolongation). **N seul ne déclenche
     jamais le terminal** : toute revendication de scale porte sur
     `T ≥ 9 semaines` observées au minimum (plancher multi-régimes) — la
     vitesse s'achète côté kill (regards 1-2), jamais en raccourcissant la
     fenêtre de preuve.
   - Regard de sortie et terminal sont **mutuellement exclusifs** : un
     candidat a exactement UNE occasion de promotion, fixée par le plan.
7. **Budget temps** : ≤ 26 semaines ; les kills tombent souvent bien plus
   tôt (N-driven).
8. **Budget capital (R4 — §2bis fait foi)** : `B0 ≤ 250 $` financé sur un
   compte maître neuf et dédié, engagé et entièrement perdable ; `C_micro`
   `UNKNOWN` jusqu'à sa re-dérivation mécanique (§2bis.2) ; DD > 25 % de
   `C_micro` = kill opérationnel anticipé (point 6) ; `capital_max_loss_usd
   = B0`, compté dans l'enveloppe machine (§5). La mention R3 « ~1 000 $
   indicatif » est retirée sans remplacement : ce n'était pas une valeur
   dérivée.
9. **Artefacts** : journal live append-only ; LOOKS journalisés (M à la date
   du regard + plan des regards publiés) ; readouts hashés ; ligne registre
   à chaque regard.
10. **Passage** : vers S5 ssi, au regard de sortie (ou au terminal) :
    `LB_{1−α/M}(R_an) > 0` avec **α = 0,05 unilatéral et M = nombre de
    candidats entrés en S4 depuis l'origine de la machine, compté à la date
    du regard, journalisé dans LOOKS et la Control Tower** — ET les deux
    témoins battus (SR, marge > 0,10, même fenêtre), ET tracking vert,
    données strictement post-T0 live.
    **Pourquoi cette correction est valide (R1)** : la correction se fonde
    sur le **plan**, jamais sur les regards effectivement pris — chaque
    candidat n'a par construction qu'UN point de promotion (regard de sortie
    XOR terminal), donc pas d'optional stopping côté acceptation : les
    regards intermédiaires ne peuvent biaiser que vers le KILL, direction
    conservatrice, non corrigée à dessein. La division par M paie la
    sélection ENTRE candidats (héritage direct de la règle `α/(k×m)` d'E1).
    La borne est calculable sans ambiguïté avant le premier regard :
    quantile `1 − 0,05/M` du bootstrap stationnaire de `R_an`, M connu à la
    date du regard. L'alpha-spending séquentiel a été considéré et écarté :
    puissance marginale à N ≈ 60 contre une exigence de calculabilité sans
    ambiguïté.

### S5 · SCALE / KILL (champion)

**Philosophie, choisie explicitement (R1, condition 2 de la revue) : pari
borné renforcé, PAS preuve classique.** Le passage S4→S5 n'est **jamais
présenté comme une confirmation statistique indépendante de la sélection
machine-wide** : la borne `LB_{1−α/M}` est une barre de qualité qui paie la
sélection entre candidats entrés en S4, pas une garantie family-wise sur
toutes les recherches de la machine (les essais S1 et les gels S2 pré-filtrés
mentalement ne sont pas dans M). La protection du capital repose sur quatre
mécanismes économiques, pas sur cette borne : **échelle progressive
obligatoire** (aucun readout, si fort soit-il, ne saute un palier), **kills
continus** hérités, **preuve live cumulative** (chaque palier se rachète en
trades réels — la seule monnaie qu'aucune sélection historique ne peut
contrefaire), **champion-comparateur** pour tout challenger ultérieur (rôle
exact au point 5). Le compteur global de candidats gelés est cité dans
chaque dossier de palier.

1. **Objectif** : engager du capital proportionné à la preuve réelle
   accumulée, et le protéger de la recherche.
2. **Inputs autorisés** : journal live du candidat, économie (opex, frais,
   capacité). Jamais un re-backtest rétroactif.
3. **Outcomes** : visibles à cadence fixe (revue mensuelle, kills continus).
4. **Modifiable** : le capital, par échelle pré-enregistrée — **≤ 4 paliers,
   chaque palier ×2 max**, premier palier = `C_min` quelle que soit la force
   du readout d'entrée ; palier p+1 ssi `N ≥ 60` trades supplémentaires
   réalisés AU palier p **ET** `LB_{1−α/4}(R_an) > 0` recalculée sur le live
   cumulé depuis T0 (famille de 4 regards de palier, Bonferroni α/4, fixée
   ici — même principe : correction par le plan). Jamais les règles.
5. **Gelé** : tout le reste, pour toujours. Le champion ne se réoptimise
   pas : il se fait concurrencer par des challengers qui traversent S0→S4.
   **Rôle du champion vis-à-vis des challengers (amendement R2, figé)** —
   trois niveaux, jamais confondus :
   - **accès S4 / premier `C_min`** : gates propres du challenger + témoins
     standards (T-BH, jumeau). Le champion n'est **PAS un hard gate** ici —
     exiger de battre un champion sur N ≈ 60 serait une loterie qui
     bloquerait tout challenger honnête, contre la clause §1.0 ;
   - **comparateur obligatoire dès qu'un champion existe** : à chaque regard
     de promotion d'un challenger, la métrique comparative
     (SR même fenêtre, même agrégation) champion vs challenger est calculée
     et **publiée** au dossier — information, pas gate ;
   - **allocation marginale au-delà du pari borné initial** : là le champion
     devient **décisionnel**, selon une règle d'allocation pré-enregistrée
     **AVANT que la situation se présente** — au plus tard au premier
     moment où deux stratégies (champion + challenger promu) prétendent au
     même capital. Cette règle n'est PAS conçue ici : aucune optimisation
     portefeuille détaillée avant que le premier challenger V2 la rende
     nécessaire (elle sera une ligne prereg, comme tout gate).
6. **Gate** : montée de palier = la règle du point 4 (N supplémentaire +
   `LB_{1−α/4}` sur le live cumulé). Kills hérités V5.2 : K4 (DD > 25 %), K5
   (économie à 12 mois : profit < opex OU ratio live < 0,3 OU rendement
   extrapolé `C_max` < `J×V+opex`), K3 (tracking).
7. **Budget temps** : permanent, revue mensuelle.
8. **Budget capital** : décision Vincent à chaque palier (seul arbitrage
   récurrent du pipeline).
9. **Artefacts** : journal live ; readouts mensuels ; registre.
10. **Passage** : il n'y a pas de stage suivant — seulement des paliers, ou
    un kill.

---

## 2bis · Contrat de capital du micro-live (R4 — normatif)

*Objet : fermer les contradictions de capital de R3, et rien d'autre. R3
disait « `C_micro` re-dérivé au GO (~1 000 $ indicatif), perte max = 25 %
≈ 250 $ » : un capital jamais dérivé, un chiffre indicatif présenté comme
base, un seuil de kill confondu avec une perte maximale. Cette section
sépare trois objets — `B0`, `C_micro`, le kill — et n'en invente aucun.
Elle ne modifie aucun gate, kill, seuil ni budget des §2–§6 ; §S4.6, §S4.8
et §5 y renvoient. Métriques primaires protégées (§1.0bis) : 2 et 5.*

### 2bis.1 `B0` — le capital financé

1. **`B0` est le capital financé, engagé et entièrement perdable** du
   micro-live d'un candidat : la somme déposée sur le compte d'exécution à
   l'entrée en S4. **`B0 ≤ 250 $`.** C'est la valeur déclarée en
   `capital_engaged_usd` et `capital_max_loss_usd` à la ligne registre
   `stage_enter S4` — donc l'unité de la métrique primaire 5.
   **`capital_max_loss_usd` est une convention comptable** : le capital
   volontairement exposé, celui que Vincent a décidé de pouvoir perdre. Ce
   n'est pas une borne de toute perte physiquement possible (§2bis.1.2,
   troisième niveau).
2. **`B0` est une borne interne de capital financé, pas une garantie
   physique de l'exchange.** Trois niveaux, jamais confondus :
   - *établi par la structure du dépôt* : seul `B0` est déposé, sur un
     compte qui ne porte rien d'autre — la machine **n'expose
     volontairement** que `B0`. C'est une borne de ce qu'elle engage, pas
     de ce qui peut être perdu : la documentation n'établit pas une
     responsabilité limitée au collatéral, et cette section ne l'affirme
     pas ;
   - *règle interne de pilotage* : le kill à 25 % de `C_micro`, la
     condition d'exécutabilité (§2bis.3) et le coupe-circuit sont les
     mécanismes qui visent à arrêter **avant** la liquidation — ils
     s'exécutent à la cadence de la surveillance, jamais en continu ;
   - *risque résiduel, assumé et non borné par la machine* : la
     liquidation documentée (marge de maintenance = moitié de la marge
     initiale au levier maximal, soit 1,25 % à 16,7 % du notionnel ;
     tentative de clôture au carnet, puis liquidation de secours par le
     liquidator vault, après laquelle « le trader se retrouve avec un solde
     nul » en cross), l'auto-deleveraging (déclenché « si la valeur du
     compte devient négative », il ferme les positions **adverses** au prix
     de marque précédent — une position gagnante de la machine peut donc
     être fermée sans son consentement : incident de tracking, pas perte
     au-delà de `B0`), et ce que la documentation ne promet pas :
     insolvabilité ou halt de l'exchange, pont, oracle, compromission de la
     clé maître. La documentation ne dit **nulle part** qu'un utilisateur
     ne peut pas perdre plus que son collatéral ; la machine ne l'affirme
     pas non plus. `B0` est la perte que Vincent a décidé de pouvoir
     supporter ; le résiduel est nommé, jamais chiffré à zéro.
3. **Compte maître neuf, dédié, mode standard**, ouvert pour ce seul usage :
   aucune autre activité, aucun transfert entrant ou sortant pendant S4 hors
   le dépôt initial de `B0` et le retrait final après verdict. La clé
   d'exécution est une clé d'agent, jamais la clé maître (invariant repris).
   La documentation dit seulement que les API wallets « servent uniquement
   à signer » : le refus du retrait par l'agent n'est **pas** un fait
   documenté, c'est une propriété **prouvée par la porte pré-live**
   (précondition V5.2 §12.1, §S3.6 : retrait tenté, appel exécuté, refus
   structuré), jamais supposée.
4. **`B0` n'augmente pas** pendant S4, pour aucune raison — ni pour rendre
   un candidat exécutable, ni après un kill, ni sur incident. Un
   réapprovisionnement est l'entrée en S4 d'un **autre** candidat, avec sa
   propre ligne registre. Deux micro-lives concurrents = 2 × `B0` ≤ 500 $ :
   l'enveloppe §5 est inchangée.

### 2bis.2 `C_micro` — `UNKNOWN` jusqu'à dérivation, par une règle V2 propre

1. **`C_micro` est le capital de référence du sizing** du candidat en S4 :
   la base sur laquelle le risque par position `r` (V5.2 §3.1 :
   `r = tolérance_DD / maxDD_robuste`, `N_max = 3 % / r`, jamais choisi)
   et le kill opérationnel se calculent. **Il vaut `UNKNOWN` jusqu'à sa
   re-dérivation mécanique au GO** sur le recensement de signaux du
   candidat. **Aucune valeur n'est écrite ici** ; « ~1 000 $ indicatif »
   (R3) est retiré sans remplacement.
2. **Règle V2 de `C_micro` — règle nouvelle, propre à Machine V2, déclarée
   comme telle.** Elle n'est pas une interprétation de l'annexe G.2 : G.2
   définit `C_min`, avec un arrondi aux 500 $ supérieurs, pour l'échelle
   V5.2 (`C_min` → 10 k$ → …) — et cette définition reste **intacte**.
   `C_micro` est un objet distinct, qui **reprend par référence** les trois
   critères de G.2 et **remplace** la convention d'arrondi :
   - *repris de G.2, sans modification* : *(a)* ≥ 90 % des signaux du
     recensement survivent à la règle d'arrondi de taille (le pas
     `szDecimals` déplace le risque de moins de 10 %) ; *(b)* chaque
     position respecte le notionnel minimal d'ordre de Hyperliquid (10 $,
     §2ter.5) ; *(c)* `N_max` positions simultanées sont finançables sous le
     budget de risque brut de 3 % ;
   - *nouveau, V2* : `C_micro` = le plus petit capital satisfaisant
     *(a)(b)(c)*, **arrondi au dollar supérieur**. La raison est écrite :
     sous `B0 ≤ 250 $`, l'arrondi aux 500 $ rendrait tout candidat
     INEXÉCUTABLE par construction — le reprendre serait une décision de
     capital déguisée en convention d'échelle ; le remplacer sans le dire
     serait un changement de constitution déguisé en interprétation.
3. **La dérivation est publiée avant le premier ordre**, comme artefact
   hashé au dossier du candidat (`C-MICRO-DERIVATION.json`, au même titre
   que `STRESS-REPORT.json` et `PARITY-REPORT.json`), référencé par la ligne
   registre qui suit (`stage_enter S4` ou `block`, §2bis.3) : recensement,
   courbe de survie des signaux par capital, valeur retenue, `r`, `N_max`,
   exposition simultanée maximale, levier réglé par instrument, `szDecimals`,
   notionnel minimal et ratios de marge lus à la date de dérivation (valeurs
   courantes, non point-in-time — V5.2 §7), hash du calcul. Elle ne lit
   aucun outcome : elle dérive du recensement et de la mécanique de sizing,
   jamais des résultats (principe G.2, repris).
4. **`C_micro` n'est pas borné par `B0` a priori.** Le capital de référence
   du sizing et le capital financé sont deux objets : le premier fixe la
   taille des positions, le second ce que la machine engage volontairement
   (§2bis.1.1, §2bis.4.3 : pas une borne de toute perte possible). Leur
   relation est la condition d'exécutabilité de §2bis.3, et rien d'autre ;
   le sizing par position se calcule sur `C_micro`, jamais sur `B0`.

### 2bis.3 Exécutabilité sous `B0`, et le verdict INEXÉCUTABLE

1. **Condition d'exécutabilité — mécanique : deux implémentations
   indépendantes, mêmes entrées, même verdict.** Le candidat, au sizing
   `C_micro`, est exécutable sous `B0` si, cumulativement, à la date de
   dérivation :
   - *(i)* **coussin de marge au seuil du kill** :
     `B0 − 0,25 × C_micro ≥ IM(E_max) + F(E_max)`. Cette inégalité
     établit qu'à l'état observé au seuil — prix de marque, ratios de marge
     et frais lus à la date de dérivation — l'équité restante couvre la
     marge initiale de l'exposition simultanée maximale et le coût
     pessimiste de sa clôture, donc que la liquidation n'est **pas déjà
     atteinte** à ce seuil et que les entrées de la règle y restent
     ouvrables (sinon `perpMarginRejected` fausserait le tracking). Elle
     **ne garantit pas** que le kill, évalué à cadence discrète, agira
     avant une liquidation continue (§2bis.4.2) ;
   - *(ii)* chaque position du recensement respecte le notionnel minimal
     (10 $) et le pas `szDecimals` — les critères *(a)(b)* de §2bis.2 ;
   - *(iii)* `N_max` positions sont finançables — critère *(c)* ;
   - *(iv)* **mode de marge cross sur chaque instrument du recensement** :
     la condition *(i)* et le kill sont définis au niveau du compte, comme le
     drawdown de portefeuille dont `r` dérive (V5.2 §3.1) ; un instrument
     dont `meta.marginMode` interdit le cross (`noCross`, `strictIsolated`)
     rend le candidat INEXÉCUTABLE tel quel — l'exclure du recensement
     changerait la sémantique du signal (§1.2.4), et un mode isolé
     exigerait une règle d'allocation de marge par position qu'aucune
     source gelée ne fixe.

   **Chaque entrée est fixée par une source gelée ou une lecture datée,
   aucune n'est laissée à l'opérateur :**

   | Entrée | Règle | Source |
   |---|---|---|
   | `E_max` | Σ des `N_max` plus grands notionnels du recensement au sizing `C_micro` (`N_max = 3 % / r`, `r = 20 % / maxDD_robuste`) | V5.2 §3.1, G.1 ; recensement du candidat |
   | `F(E_max)` | `E_max × (2 × f_taker + 10 bp)` — le modèle de fill **`pessimistic`** gelé de V5.2, appliqué à une clôture forcée : frais ×2, slippage du rang de liquidité le plus défavorable (10 bp, égal au +0,10 % de la sortie stop). **Estimation conventionnelle, pas garantie de clôture** : le shadow mesure l'écart réel, et ne corrige jamais la convention rétroactivement (V5.2 §8) | V5.2 partie 8 (barème par rang, `pessimistic` décide) ; `f_taker` lu au barème de frais Hyperliquid à la date de dérivation (0,045 % vérifié 2026-08-31) |
   | `IM(E_max)` | `Σ_i notionnel_i / L_i`, avec `L_i = min(L, maxLeverage_i)` où `maxLeverage_i` est le levier maximal documenté de l'instrument au palier de marge applicable (`meta`, `marginTables`) | doc HL `trading/margining` (« marge requise = taille × prix de marque / levier »), `meta` lu à la date de dérivation |
   | `L` | **le plus petit entier `L ≥ 1` tel que *(i)* tienne** avec `L_i = min(L, maxLeverage_i)` ; s'il n'existe pas, le candidat est INEXÉCUTABLE. Règle déterministe : le levier réglé est le plus bas qui rend la règle exécutable, donc le plafond de notionnel imposé par l'exchange (`L × équité`) le plus serré compatible avec le sizing. Il ne modifie pas la marge de maintenance (définie au levier maximal, indépendante du levier réglé) ; il est réglé par `updateLeverage(isCross = true)` sur chaque instrument avant le premier ordre, publié, jamais modifié en S4 | doc HL `trading/liquidations` (maintenance = moitié de l'initiale au levier maximal) ; `exchange-endpoint` (`updateLeverage`) |
   | mode | cross, *(iv)* | `meta.marginMode` lu à la date de dérivation |

   **Conséquence dérivée, pas décidée** : `IM + F > 0` impose
   `0,25 × C_micro < B0`, donc `C_micro < 4 × B0` — le levier implicite
   `C_micro / B0` est borné par la règle du kill et par la marge, jamais par
   un plafond posé ici. `C-MICRO-DERIVATION.json` publie chaque entrée du
   tableau avec sa valeur lue, sa date et sa source, de sorte que le verdict
   se recalcule sans le producteur.
2. **INEXÉCUTABLE.** Si *(i)*, *(ii)*, *(iii)* ou *(iv)* ne tient pas, le candidat
   est **INEXÉCUTABLE sous `B0`**. Ce verdict **n'est ni un statut, ni un
   stage, ni un kind de fait** : le registre (§4.1, `registry.py`) a un
   vocabulaire fermé — huit statuts, cinq événements, dont `block` qui n'en
   change aucun — et `MACHINE-FACTS.jsonl` n'a pas de kind pour lui. Il
   s'écrit avec le mécanisme existant : **une ligne `event: block`, statut
   courant conservé** (`SHADOW`, puisque la dérivation a lieu au GO),
   `note` commençant par `INEXECUTABLE sous B0 :` suivi de la condition
   violée et des valeurs dérivées, `owner_action: "vincent: …"`, et
   `C-MICRO-DERIVATION.json` au dossier. Aucun nouveau statut, aucun nouveau
   kind : étendre le vocabulaire serait une décision de protocole **et** un
   amendement de harnais, non pris ici. Il n'est **pas un KILL** — aucune
   batterie n'a tranché — et n'entre pas dans le taux de kill par stage.
3. **`B0` n'augmente pas** pour le rendre exécutable (§2bis.1.4). La seule
   suite est une décision Vincent hors pipeline : autre candidat, ou
   révision hashée du plafond `B0` — nouvelle version, invariant 10/19.
4. Un candidat INEXÉCUTABLE ne consomme ni regard ni `M` (il n'est jamais
   entré en S4) ; il reste compté dans « candidats gelés depuis l'origine ».

### 2bis.4 Le kill opérationnel anticipé

1. **DD > 25 % de `C_micro`** reste le kill S4 (§S4.6, hard stop). Il est
   conçu pour tomber **avant** que `B0` soit consommé (§2bis.3.1 *(i)*) :
   c'est un seuil d'arrêt, pas le capital exposé. Kill déclenché = flat +
   BLOCK selon §2ter.2.6, ligne registre, retrait du `B0` restant.
2. **Le kill est évalué à la cadence de la surveillance, jamais en
   continu** : entre deux évaluations, un saut de prix peut porter la perte
   au-delà du seuil, et le dernier mécanisme qui agit alors est la
   liquidation de l'exchange, pas la machine. Aucune garantie de tick n'est
   revendiquée ; c'est pourquoi le seuil de 25 % n'est pas une borne.
3. **Cinq objets, jamais confondus.** *(1)* `B0 ≤ 250 $` : le capital
   financé et volontairement mis à risque. *(2)* `capital_max_loss_usd = B0` :
   la convention comptable de la métrique 5 (§2bis.1.1). *(3)* `25 % ×
   C_micro` : le seuil opérationnel anticipé, évalué à cadence discrète.
   *(4)* la condition de marge de §2bis.3.1 : vérifiable à un instant donné,
   sous ses hypothèses, jamais une garantie d'ordre temporel entre le kill
   et la liquidation. *(5)* les scénarios résiduels — saut de prix entre deux
   passages, liquidation, ADL, incident, exchange inaccessible,
   insolvabilité, clé maître — que **ni la machine ni la documentation ne
   bornent absolument**. La machine rend *(3)* et *(4)* aussi rares que
   possible ; `B0` est ce qui rend *(5)* supportable, pas ce qui l'exclut.
4. Les autres kills S4 (tracking `0,10R` médian sur ≥ 30 fills, incident non
   résolu en 72 h) sont inchangés.

---

## 2ter · Contrat d'identité des ordres (R4 — normatif, testable)

*Objet : fixer ce que le futur exécuteur doit rendre vrai — et testable —
contre l'API Hyperliquid réelle, avant tout testnet. Chaque clause porte sa
condition testable. Chaque fait d'API est rangé dans une des **quatre
classes de preuve** de §2ter.5 : **A** documenté et suffisant, **B**
documenté mais insuffisant pour l'invariant, **C** — dit **N2** — non
documenté et **mesuré sur testnet** parce que l'exécuteur en dépend,
**D** traité adversement sans sonde. Source « documenté » : la documentation
officielle de l'API — `hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api`,
pages *Info endpoint* et *Exchange endpoint*, et `trading/` pour la marge
et la liquidation — lue le 2026-09-03. La documentation bouge : tout
« documenté » se revérifie à la date de la sonde testnet, et une divergence
est un fait journalisé, reclassé. Cette section ne construit rien : c'est
le cahier des charges du mandat de code à venir (§2ter.6).*

### 2ter.1 Les deux identifiants

| Identifiant | Qui le crée | Statut API |
|---|---|---|
| `cloid` | l'exécuteur — **déterministe**, dérivé de (candidat, coin, frontière, intention), jamais tiré au sort | chaîne hexadécimale de 128 bits, optionnelle à l'envoi — **documenté** |
| `oid` | l'exchange, à l'acceptation | entier u64, rendu dans l'accusé (`resting` / `filled`) — **documenté** |

Le `cloid` est l'identité **de l'intention** ; l'`oid` est l'identité **du
fait d'exchange**. Le rapprochement se fait par `oid` (§2ter.3) ; le `cloid`
sert à retrouver l'`oid` quand l'accusé est perdu (§2ter.2.3).

### 2ter.2 Le cycle d'un ordre

1. **Intention durable avant envoi.** Le `cloid` est écrit durablement
   (journal, `fsync`) **avant** tout appel réseau. *Testable* : sous panne à
   chaque opération, aucun ordre n'atteint le transport sans ligne
   d'intention durable portant son `cloid` (propriétés #407 P1/P8,
   conservées).
2. **Accusé reçu.** L'accusé d'envoi est `status: ok` avec
   `response.data.statuses[i]` ∈ { `resting {oid}`, `filled {oid, totalSz,
   avgPx}`, `error "…"` } — **documenté**. Sur `resting` ou `filled`,
   l'association **`cloid ↔ oid` est écrite durablement** avant tout autre
   envoi. *Testable* : le journal porte `ack{cloid, oid}` avant le prochain
   appel au transport ; une réponse sans `oid` lisible n'est pas un accusé.
3. **Accusé perdu** (envoi sans réponse, réponse illisible, panne entre
   l'envoi et l'écriture de l'accusé) : le coin est INDÉTERMINÉ et
   l'exécuteur interroge **`orderStatus(user, cloid)`** — la requête accepte
   « soit l'`oid` u64, soit le `cloid` hex de 16 octets » — **documenté**.
   Réponse `{"status": "order", "order": {…, "oid": …}}` → l'association
   `cloid ↔ oid` est établie a posteriori et écrite ; le statut de l'ordre se
   lit ensuite selon §2ter.4. *Testable* : après un accusé perdu, aucun
   renvoi n'est possible tant que `orderStatus(cloid)` n'a pas répondu ; la
   réponse écrite est relue du journal, jamais de la mémoire.
4. **`unknownOid` reste INDÉTERMINÉ.** `{"status": "unknownOid"}` est
   **documenté** comme « ordre absent » ; **son sens pour un ordre qu'on
   vient d'envoyer n'est pas documenté** (latence d'indexation :
   classe C3, §2ter.5). L'exécuteur ne le convertit **jamais** en « jamais arrivé » —
   ni par règle, ni par délai, ni par décision humaine. Le coin reste
   INDÉTERMINÉ jusqu'à un fait positif : un `oid` retrouvé par
   `orderStatus(cloid)` (requête documentée ; la capacité de retrouver
   **bout en bout** un ordre par son `cloid` est une propriété à mesurer —
   §2ter.5, classe C), ou un rejet positif (§2ter.4.2). `historicalOrders`
   n'est pas un chemin de secours : le champ `cloid` de ses lignes et de la
   réponse `orderStatus` est montré **nul** dans les exemples officiels, et
   rien ne documente qu'il soit renseigné pour un ordre placé avec un
   `cloid` (§2ter.5, classe D). *Testable* : aucun
   événement du vocabulaire du journal ne fait passer un ordre INDÉTERMINÉ à
   « absent » sans lecture d'exchange positive ; le vocabulaire est fermé
   aux deux bouts (#407 P2).
5. **Ce que Vincent peut ordonner, et ce qu'il ne peut pas.** Vincent peut
   ordonner **flat + BLOCK**, exécuté selon §2ter.2.6 — jamais une simple
   sortie reduce-only sur une photographie de position. Vincent **ne peut
   pas créer un fait d'exchange** : aucun verbe opérateur ne marque un
   ordre « jamais arrivé », « annulé » ou « sans fill ». *Testable* : le
   journal refuse toute ligne d'origine opérateur autre que `block` /
   `unblock` et l'intention de mise à plat ; l'état d'un ordre INDÉTERMINÉ
   après un flat + BLOCK est encore INDÉTERMINÉ.
6. **Mise à plat : bloquer, neutraliser, réconcilier, relire — dans cet
   ordre.** Le contre-exemple qui impose l'ordre : intention écrite, ordre
   accepté, accusé perdu, `orderStatus(cloid)` → `unknownOid`, position lue
   nulle, sortie reduce-only qui ne fait rien, puis l'ordre d'ouverture
   toujours vivant se remplit — une position existe alors que la machine se
   croit plate et bloquée. `BLOCK` empêche les ordres nouveaux ; il
   n'annule pas un ordre déjà accepté, et une photographie de position ne
   dit rien d'un ordre qui peut encore se remplir après elle. La question
   n'est pas « la position est-elle nulle ? » mais « existe-t-il encore une
   intention non reduce-only capable de créer une position ? ». Propriété,
   testable clause par clause :
   - *(a)* **l'armement précède tout** : la ligne `block` est durable avant
     toute autre action, et dès lors aucune intention non reduce-only ne
     part (#407 P5 étendu au coin bloqué : le compteur du transport ne bouge
     pas) ;
   - *(b)* **inventaire des ordres potentiellement vivants** = toute
     intention journalisée non reduce-only dont l'issue n'est pas
     positivement terminale et réconciliée : accusé perdu, `unknownOid`,
     `open`, `triggered`, statut non classé, désaccord livre/exchange. La
     liste vient du journal, jamais de `openOrders` seul (§2ter.4.2) ;
   - *(c)* **neutralisation** : pour chacun, `cancelByCloid` (action
     documentée ; #407 l'expose déjà — `Executor.cancel_order`, trois
     issues distinctes). La réponse `success` est un accusé d'annulation à
     réconcilier ; **l'erreur documentée « Order was never placed, already
     canceled, or filled. » couvre trois faits contraires sous une seule
     chaîne et ne prouve ni annulation, ni absence, ni fill** ; une réponse
     absente ou illisible ne prouve rien. Aucune de ces réponses ne libère
     l'ordre ;
   - *(d)* **réconciliation après neutralisation** : `orderStatus(cloid)`
     puis, si un `oid` est connu, fills par `oid` et position relue — la
     lecture qui compte est celle **d'après** la neutralisation. Statut de
     la classe *Annulé* ou *Exécuté* → fills rapprochés (§2ter.4.1) ; classe
     *Rejeté* → absence établie ; `unknownOid` persistant → l'ordre reste
     INDÉTERMINÉ et le coin bloqué, la boucle reprend à la cadence de la
     surveillance, jamais convertie ;
   - *(e)* **sortie reduce-only** dimensionnée par la position relue en
     *(d)*, puis nouvelle réconciliation ;
   - *(f)* **`flat` n'est déclaré atteint que si** : aucun ordre non
     reduce-only potentiellement vivant ne subsiste, chaque `oid` connu est
     dans un statut terminal réconcilié avec ses fills, la position relue
     après *(c)–(e)* est nulle sur tous les coins, et aucune intention n'est
     en vol. Sinon l'état est **INDÉTERMINÉ, BLOCK maintenu**, publié comme
     tel — jamais « plat » ;
   - *(g)* **concurrence fill / annulation / mise à plat** : un fill qui
     arrive pendant *(c)* ou *(e)* est un fait d'exchange lu en *(d)*, pas
     un incident du journal ; tant que l'exchange ne permet pas de conclure
     (statut non terminal, `unknownOid`, lecture inutilisable), rien n'est
     conclu. Le dead man's switch de l'exchange (`scheduleCancel`,
     documenté : au moins 5 s d'avance, 10 déclenchements par jour) n'est
     **ni supposé disponible ni supposé suffisant** : s'il est armé, son
     effet est un fait d'exchange lu en *(d)* comme les autres.

   Le comportement bout en bout de `cancelByCloid` après accusé perdu est une
   propriété dont l'exécuteur **dépend** : classe C (C4, §2ter.5). #407 ne
   la couvre pas : sa mise à plat (`close_position`) lit la position puis
   envoie la sortie, sans inventaire ni neutralisation — c'est une des
   raisons de la supersession annoncée en §2ter.6.3.

### 2ter.3 Rapprochement par `oid`

1. **Ordres ouverts.** `openOrders` rend `coin, limitPx, oid, side, sz,
   timestamp` — **documenté** ; **la présence d'un `cloid` dans `openOrders`
   ou `frontendOpenOrders` n'est pas documentée** (classe D : jamais
   supposée). Le contrat que #407
   suppose (rapprochement des ordres ouverts par `cloid`) est donc non
   documenté et sera supersédé : les ordres ouverts se rapprochent par
   **`oid`**, via l'association `cloid ↔ oid` du journal.
2. **Fills.** Les lignes de `userFills` portent `oid` et `tid`, pas de
   `cloid` — **documenté**. Les fills se rapprochent par **`oid`**.
3. **Ordre ouvert dont l'`oid` est inconnu du journal → coin
   INDÉTERMINÉ, sans fenêtre. Fill dont l'`oid` est inconnu du journal →
   coin INDÉTERMINÉ s'il est daté dans la fenêtre active (révision R9).**
   Jamais ignoré, jamais attribué à une intention par ressemblance (coin,
   taille, sens). La fenêtre est `[T0 − Δ, T1 + Δ]`, bornes incluses,
   comparée au champ `time` du fill, horodatage de l'exchange que le
   transport porte : `T0` est l'instant de la première ligne du journal du
   run, qui précède la genèse de sa première tentative, `T1` celui de la
   lecture, `Δ = 24 h` tant qu'aucune autre borne n'est mesurée ; **une
   seule définition**, partagée par le noyau, le lecteur final et le
   canary. Un fill antérieur à `T0 − Δ` est **historique** : lu, compté et
   publié comme tel, jamais attribué, il ne bloque pas à lui seul. Un fill
   dont la date est absente, mal typée, négative ou postérieure à `T1 + Δ`
   n'est **jamais** historique : le coin est INDÉTERMINÉ ou la lecture
   inutilisable. Une position actuelle qu'aucune intention n'explique reste
   détectée par la lecture des positions et la dérive, sans fenêtre.
   *Testable* : une ligne `openOrders` d'`oid` inconnu, ou une ligne
   `userFills` d'`oid` inconnu datée dans la fenêtre ou sans date lisible,
   rend l'exposition du coin INDÉTERMINÉE et bloque tout nouvel ordre sur
   ce coin (#407 P4/P5 conservés — la clé passe de `cloid` à `oid`) ; une
   ligne `userFills` d'`oid` inconnu datée avant `T0 − Δ` est publiée
   historique et laisse le coin ouvrable.
4. **Une ligne sans `oid` lisible** (ou sans coin) rend la lecture entière
   inutilisable : UNKNOWN, jamais filtrée (#407, conservé).

### 2ter.4 Statuts : taxonomie officielle, fermée, `UNKNOWN` par défaut

1. **Un statut terminal ne prouve pas zéro fill.** `canceled` et toute la
   famille `*Canceled` peuvent suivre une exécution partielle ; `filled`
   n'est réconcilié qu'avec ses fills. **Avant de libérer un coin**, les
   fills par `oid` **et** la position lue (`clearinghouseState`) sont
   réconciliés avec le livre ; un désaccord rend le coin INDÉTERMINÉ (#407
   P6). *Testable* : aucun événement `reconciled` sans lecture de fills et
   de position portée par la même opération.
2. **Seul un rejet positif établit l'absence d'exécution.** Deux formes :
   *(i)* à l'envoi, `statuses[i].error` **sans `oid`** — l'ordre n'a jamais
   existé chez l'exchange : c'est le seul « jamais arrivé » ; *(ii)* par
   `orderStatus`, un statut de la classe *Rejeté* (table ci-dessous) —
   l'ordre a existé et n'a pas été exécuté, rapproché aux fills par `oid`
   (attendu : aucun). Tout autre chemin — absence dans `openOrders`,
   absence dans un historique plafonné, silence, délai écoulé — n'établit
   rien.
3. **Taxonomie officielle des statuts `orderStatus`** (documentée, lue le
   2026-09-03), classée ici une fois pour toutes. **Tout statut absent de
   cette table — y compris tout statut ajouté par l'exchange après R4 — vaut
   `UNKNOWN`**, coin INDÉTERMINÉ, jusqu'à une nouvelle version hashée.

| Classe | Statuts officiels | Conséquence pour l'exécuteur |
|---|---|---|
| **Vivant** | `open` | ordre en vie ; fills partiels possibles ; rien n'est libéré |
| **Déclenché** (transition) | `triggered` — documenté « Trigger order triggered », **la suite n'est pas documentée** (même `oid` ou ordre enfant, exécution ou repos : classe B, traité en D) | traité adversement, sans sonde : la **protection n'est plus présumée en place** ; fills par `oid` et position lue réconciliés avant toute conclusion ; coin INDÉTERMINÉ jusque-là ; jamais d'annulation ni de remplacement sur la foi de ce seul statut ; re-protection reduce-only seulement après réconciliation montrant une position sans stop vivant |
| **Exécuté** | `filled` | terminal ; réconcilier fills par `oid` et position avant libération |
| **Annulé** (fills possibles) | `canceled`, `marginCanceled`, `vaultWithdrawalCanceled`, `openInterestCapCanceled`, `selfTradeCanceled`, `reduceOnlyCanceled`, `siblingFilledCanceled`, `delistedCanceled`, `liquidatedCanceled`, `scheduledCancel` | terminal ; **ne prouve pas zéro fill** — réconciliation fills + position obligatoire ; `liquidatedCanceled` = incident (flat + BLOCK) |
| **Rejeté** (rejet positif) | `rejected`, `tickRejected`, `minTradeNtlRejected`, `perpMarginRejected`, `reduceOnlyRejected`, `badAloPxRejected`, `iocCancelRejected`, `badTriggerPxRejected`, `marketOrderNoLiquidityRejected`, `positionIncreaseAtOpenInterestCapRejected`, `positionFlipAtOpenInterestCapRejected`, `tooAggressiveAtOpenInterestCapRejected`, `openInterestIncreaseRejected`, `insufficientSpotBalanceRejected`, `oracleRejected`, `perpMaxPositionRejected` | terminal ; absence d'exécution établie, rapprochée aux fills par `oid` (attendu : aucun — un fill trouvé est un désaccord → INDÉTERMINÉ) |
| **Absent** | `unknownOid` | **INDÉTERMINÉ** (§2ter.2.4), jamais « jamais arrivé » |
| **Non classé** | tout autre | **`UNKNOWN`**, coin INDÉTERMINÉ |

`minTradeNtlRejected` et `perpMarginRejected` sont aussi les signatures
d'un candidat INEXÉCUTABLE sous `B0` (§2bis.3) : rencontrées en S4, elles
sont un incident, jamais un aléa.

### 2ter.5 Niveaux de preuve des faits d'API — quatre classes

Un champ documenté ne garantit ni qu'il soit toujours renseigné, ni qu'il
suffise à l'invariant. Chaque fait est donc rangé dans **une** des quatre
classes ; seule la classe C ouvre une sonde testnet, parce que seule la
classe C porte une propriété dont l'exécuteur **dépend**.

| Classe | Définition | Faits |
|---|---|---|
| **A — documenté, suffisant** | la documentation l'établit et l'exécuteur peut s'y appuyer tel quel, fail-closed | `cloid` = hex 128 bits optionnel à l'envoi · accusé `status: ok` + `statuses[i]` ∈ {`resting {oid}`, `filled {oid, totalSz, avgPx}`, `error`} · `orderStatus` accepte `oid` u64 **ou** `cloid` hex 16 octets, rend `unknownOid` pour un ordre absent · lignes `userFills` portent `oid` et `tid` · `userFills` ≤ 2 000 fills les plus récents (à 2 000, l'historique ne prouve l'absence de rien — #407, conservé) · `userFillsByTime` ≤ 2 000 par réponse, `startTime` obligatoire, pagination par le dernier `time`, 10 000 fills disponibles (une fenêtre S4 qui les touche est un incident) · réponses à plage : 500 éléments ou blocs · notionnel minimal « Order must have minimum value of $10. » (critère *(b)*) · `szDecimals` par instrument (`meta`, valeur courante non point-in-time — critère *(a)*) · marge initiale `taille × prix de marque / levier`, maintenance = moitié de l'initiale au levier maximal (§2bis.3.1) |
| **B — documenté, insuffisant pour l'invariant** | le fait existe, mais ne suffit pas à ce que la machine doit établir ; il est **complété** par un fait de classe A ou C, jamais utilisé seul | `openOrders` rend `coin, limitPx, oid, side, sz, timestamp` — sans `cloid` : l'ordre ouvert ne se relie à une intention **que** par l'association `cloid ↔ oid` du journal (§2ter.3.1) · `historicalOrders` ≤ 2 000, avec `status` et `statusTimestamp` — le champ `cloid` y est montré **nul** : jamais un chemin de secours · statut `triggered` — « Trigger order triggered », suite non documentée (§2ter.4.3) · `unknownOid` = « ordre absent », sans sens documenté pour un ordre qu'on vient d'envoyer · réponse d'erreur de `cancelByCloid` « Order was never placed, already canceled, or filled. » — trois faits contraires sous une chaîne : jamais une preuve (§2ter.2.6 *(c)*) · `scheduleCancel` (dead man's switch) — action documentée avec ses limites, disponibilité et suffisance pour ce compte non établies (§2ter.2.6 *(g)*) |
| **C — N2 à mesurer sur testnet** (l'exécuteur en dépend) | propriété sans laquelle le chemin nominal ne tient pas ; **mesure publiée obligatoire** avant la porte pré-live : commit, run, réseau, compte public, date. Chaque scénario est un **ordre distinct**, avec son propre `cloid`. **R7 : chaque condition de PASS est atteignable par le seul fait de l'exécuteur — aucune n'attend un mouvement du marché.** Deux primitives portent tout : **l'ordre qui repose** (`Alo` à l'écart du carnet, non exécutable à l'envoi) et **l'ordre qui s'exécute** (limite IOC traversante, fill causé). **L'issue est toujours lue, jamais supposée** | **(C1) retrouver par `cloid`**, trois ordres distincts : *C1-repos* — posté `Alo` à l'écart du carnet, **observé ouvert** (`orderStatus(cloid)` et `openOrders` rendent l'`oid` de l'accusé), puis **annulé et relu terminal** : même `oid`, statut de la classe *Annulé*, zéro fill ; *C1-repos-sans-accusé* — même posture, accusé **perdu** (réponse jetée côté client après envoi) → `orderStatus(cloid)` finit par rendre un `oid` et un statut, jamais un `unknownOid` définitif ; *C1-exécutable* — ordre **distinct, volontairement exécutable** (limite IOC traversant le carnet au prix envoyé) → `orderStatus(cloid)` rend l'`oid` de l'accusé et un statut terminal de la classe *Exécuté* · **(C2) fills par `oid`** : sur *C1-exécutable* **et sur sa clôture reduce-only**, chaque fill de `userFills` et `userFillsByTime` porte l'`oid` retrouvé, reduce-only compris ; la clôture est suivie d'une **position relue nulle** par `clearinghouseState` · **(C3) latence d'indexation** : délai mesuré sur *C1-repos-sans-accusé*, entre l'envoi dont l'accusé a été jeté et la première réponse `orderStatus` / `openOrders` / `userFills` non `unknownOid` — décisionnel pour l'**opérabilité** du chemin « accusé perdu » (un `unknownOid` prolongé n'est jamais faux, mais il immobilise le coin ; si le délai rend le chemin inutilisable, c'est la conception qui change, pas la règle) · **(C4) neutralisation après accusé perdu** (§2ter.2.6) : *C4-repos* — `cancelByCloid` sur l'ordre encore ouvert de *C1-repos-sans-accusé* : `success`, puis relecture terminale *Annulé*, zéro fill ; *C4-après-fill* — **tentative d'annulation après le fill** de *C1-exécutable* : réponse d'erreur documentée, puis `orderStatus` terminal *Exécuté* et fills retrouvés par `oid` ; *C4-concurrence* — concurrence provoquée (annulation envoyée au même instant que l'ordre traversant) : quelle que soit la réponse, `orderStatus` + fills + position concluent, et l'exécuteur ne conclut rien avant |
| **D — traité adversement, sans sonde** | l'exécuteur n'en dépend pas parce qu'un traitement fail-closed existe ; une mesure n'aurait aucune valeur décisionnelle | présence de `cloid` dans `openOrders` / `frontendOpenOrders` — jamais supposée (§2ter.3.1) · renseignement du `cloid` dans `orderStatus` / `historicalOrders` — jamais utilisé (§2ter.2.4) · plafond et complétude de `openOrders` — l'absence n'établit jamais « jamais arrivé » (§2ter.4.2) · déduplication côté exchange d'un `cloid` renvoyé — le renvoi reste fermé par le journal (#407, limite 4) · sémantique de `triggered` — protection non présumée, réconciliation obligatoire (§2ter.4.3) · disponibilité et suffisance de `scheduleCancel` — jamais supposées, effet lu comme un fait d'exchange (§2ter.2.6 *(g)*) · tout statut non classé — `UNKNOWN` |

Une mesure de classe C ne promeut jamais un fait en classe A : elle devient
un fait **mesuré, daté, à revérifier**, sur lequel le contrat ne s'appuie
que fail-closed. Si C1, C2 ou C4 échoue, le chemin nominal du §2ter.2 (ou
la neutralisation de §2ter.2.6) n'existe pas tel qu'écrit : retour en
conception, nouvelle version — jamais un contournement dans le code.

**Les deux primitives, et pourquoi elles remplacent l'attente (R7).** Une
condition de PASS qui attend un fait de marché n'est pas une mesure : c'est
un pari sur la fenêtre du run. *C1-repos* établit l'identité et la
terminaison **sans qu'aucun fill soit nécessaire** ; *C1-exécutable*
établit le fill, sa lecture, l'annulation tardive, le rattachement des
fills par `oid` et le retour à plat **en causant l'exécution** au lieu de
l'espérer. Ensemble elles couvrent ce dont l'exécuteur dépend, et chacune
est déclenchable à volonté par le seul envoi d'un ordre.

**L'issue est lue, jamais supposée (R7).** Un ordre qui repose **peut**
s'exécuter avant son annulation si le marché vient à lui. Ce n'est pas un
échec de scénario : l'annulation rend alors la réponse d'erreur documentée,
la relecture terminale rend la classe *Exécuté*, l'observation facultative
« repos → exécuté » est enregistrée, et **la position ainsi ouverte est
soldée comme celle de *C1-exécutable*** — clôture reduce-only enregistrée,
fills rattachés par `oid`, position relue nulle. Aucun chemin ne laisse une
position derrière lui.

**Observations facultatives (R7).** Le **fill partiel naturel** et le
passage **repos → exécuté** sont enregistrés et publiés **s'ils
surviennent**, jamais exigés : ils ne sont la condition de PASS d'aucun
scénario, leur absence n'empêche aucun verdict terminal et n'a jamais
valeur d'échec, et leur survenue ne remplace la mesure d'aucun autre
scénario. **Aucune campagne n'attend le marché.**

**Ce que la reclassification ne relâche pas (R7).** Une observation
facultative ne crée aucune tolérance ailleurs. Tout statut non classé reste
`UNKNOWN` ; un `unknownOid` persistant immobilise toujours le coin et
déclenche la mise à plat de §2ter.2.6 ; un ordre **potentiellement vivant**
interdit toujours toute conclusion et toute clôture de run ; une mise à
plat **non établie** — `openOrders` non lu vide, position non relue nulle —
n'est **jamais** un PASS. L'épuisement d'un budget de sondages est un arrêt
sur inconnu, jamais un verdict favorable.

**Mesure absente et mesure fausse (R7).** Un ordre **rejeté à l'entrée** —
notionnel minimal, marge insuffisante, refus du port — ne produit **aucune
mesure** : le scénario est **non mesuré**, journalisé et publié comme tel.
Ce n'est pas une propriété d'exchange trouvée fausse, et la clause de
retour en conception ci-dessus **ne s'y applique pas** : elle ne vise
qu'une propriété **mesurée et contredite**. Un non-mesuré n'est pas
davantage un PASS : la porte pré-live exige la mesure publiée, donc un
scénario non mesuré **bloque la porte** au lieu d'ordonner une nouvelle
version. *C1-exécutable* portant à lui seul C2, *C4-après-fill* et la
clôture reduce-only, son rejet à l'entrée laisse ces trois-là **non
mesurés** — un fait à corriger du côté du compte ou de la taille, jamais
du côté de la conception.

**Étiquettes (R7).** Les noms `C1a`–`C1d` et `C4a`–`C4c` sont retirés, non
redéfinis. Les documents de contrat de code qui les portent encore
décrivent le protocole antérieur à R7 et n'énumèrent plus l'ensemble à
mesurer : cet ensemble est celui de cette section, et d'elle seule. Leur
réalignement est une dette d'un mandat distinct, et **aucune mesure de
classe C ne se publie avant qu'il soit tenu**.

### 2ter.6 Statut de #407 (noyau d'exécution), sans ambiguïté

1. **Acquis.** La validation historique de #407 (`9614940` : tests écrits
   avant le code, 97 tests, 23 mutations sans survivante, verdict QA) et ses
   preuves hors ligne **restent acquises** — durabilité du journal (P1),
   relecture (P2), trois issues distinctes (P3), illisible = INDÉTERMINÉ
   (P4), aucun ordre neuf sur coin indéterminé (P5), aller-retour (P6),
   partiel (P7), accusé perdu sans doublon (P8).
2. **Aucun fichier de #407 n'est modifié sous ce mandat** — ni
   `execution.py`, ni `hl_transport.py`, ni leurs tests, ni l'artefact de
   mutations.
3. **L'adaptation future exigera probablement de superséder le transport et
   de modifier le port ou `execution.py`** : #407 rapproche les ordres
   ouverts et les fills par `cloid` (`_open_rows`, `_fills`, `reconcile`),
   ce que §2ter.3 remplace par `oid` ; il n'interroge pas `orderStatus` ;
   il n'associe pas `cloid ↔ oid` ; il ne classe pas la taxonomie
   §2ter.4.3 ; sa mise à plat n'inventorie ni ne neutralise les ordres
   potentiellement vivants (§2ter.2.6). Ce n'est pas une retouche de
   surface.
4. **Cela fera l'objet d'un mandat distinct** — le mandat de code MVP 0,
   périmètre §2quater.6 (R5) —, avec tests rouges préalables
   (chaque clause §2ter.2–2ter.5 a son test qui tombe d'abord) et
   **maintien explicite des invariants #407** : chaque propriété P1–P8 reste
   verte à l'identique, ou son remplaçant est nommé avec la raison ; la
   campagne de mutations est régénérée (`measured_on`).
5. **Aucune affirmation « noyau intact » ne doit masquer cette modification
   future.** #407 n'a pas été modifié à ce jour ; il le sera, et c'est écrit
   ici pour que personne ne le découvre dans un diff.

### 2ter.7 Les deux chemins critiques, parallèles

| Chemin | Séquence | Ce qui l'arrête |
|---|---|---|
| **Exécution** | R4 → revue → décision Vincent (rendue : R5, roadmap MVP) → mandat de code MVP 0 (§2quater.6 : transport supersédé, port / `execution.py` modifiés, tests rouges d'abord, invariants #407 maintenus, coupe-circuit, surveillance, porte pré-live) → preuves hors ligne (suite, campagne de pannes, mutations) → sonde testnet de la classe C (§2ter.5) et sonde de mise à plat → porte pré-live → approbation de l'entrée (§2quinquies) → **canary réel (MVP 0, §2quater.2)** → driver (MVP 1, §2quater.3 : paper, testnet ≥ 7 j, live). Les 7 j testnet et 14 j de parité de V5.2 §12.1 / §S3.6 restent une précondition **du candidat**, pas du canary (§2quater.2.3) | tout test rouge ; toute propriété de classe C non mesurée ; tout fichier #407 modifié hors mandat ; tout dépôt sans GO Vincent ; tout état INDÉTERMINÉ résiduel au terme du canary |
| **Candidat** | décision Vincent sur la proposition de remplacement après invalidation (« R4/remplacement » dans le mandat : `docs/machine/R4-DIFF-PROPOSE.md` sur la branche non fusionnée `claude/machine-v2-e0-harness-alignment` — **absente de `main`, non gelée, sans effet** ; son adoption éventuelle serait une révision hashée distincte, postérieure à celle-ci) et correction du collecteur de funding (sur `main`, `research/exp1/m1data.py:89` lit un taux absent comme `0.0` ; aucune correction n'est fusionnée) → nouveau T0 → crash-test → validation technique. **Hors chemin critique du premier vrai fill depuis R5** (§2quater.5 : MVP 3) | **aucun vrai fill de candidat sans candidat V2 admissible** : exécutable (§2bis), gelé sous V2, S2 PASS, S3 PASS, GO Vincent. Les seules expositions réelles hors candidat sont les expositions d'acceptation de §2quater — canary et driver, sous leur contrat propre, jamais une preuve |

**Les deux chemins ne se croisent qu'au GO d'un candidat** : un candidat
admissible sans exécuteur prouvé n'entre pas en S4 ; `B0` n'est déposé
qu'après les deux. **Depuis R5, le chemin d'exécution porte sa propre
preuve réelle** (§2quater) : un exécuteur prouvé n'attend plus un candidat
admissible pour son premier fill — il l'attend pour son premier fill *de
candidat*.

---

## 2quater · Expositions d'acceptation — canary (MVP 0) et driver (MVP 1) (R5 — normatif)

*Objet : sortir la construction de l'exécuteur de la dépendance à la
gouvernance complète des stratégies, sans en amender une ligne. Décision
produit de Vincent (2026-09-03) : la cible se construit dans l'ordre
MVP 0 (canary d'exécution réel) → MVP 1 (bot minimal end-to-end sur une
stratégie de référence) → MVP 2 (catalogue, orchestration) → MVP 3
(recherche, sélection, apprentissage). Cette section définit les deux
seules expositions réelles qui existent hors d'un candidat, leur contrat de
capital, leurs gates, leurs critères d'acceptation terminaux et le
périmètre du premier mandat de code. Elle ne modifie aucun stage, gate,
kill, seuil ni budget des §2–§6, ni §2bis, ni §2ter.1–2ter.6. Métriques
protégées (§1.0bis) : 6 et 7.*

**§2quater.0 — Convention de lecture, sans exception.** Dans toute cette
section, **« flat + BLOCK » désigne le protocole complet de §2ter.2.6
*(a)–(g)*** — BLOCK durable d'abord, inventaire depuis le journal,
neutralisation par `cancelByCloid` de tout ordre potentiellement vivant,
réconciliation par les faits d'exchange (`orderStatus`, fills par `oid`,
position relue), sortie reduce-only dimensionnée sur la position relue,
nouvelle réconciliation, et **« plat » déclaré seulement sous *(f)***,
sinon INDÉTERMINÉ avec BLOCK maintenu. Jamais une simple sortie
reduce-only sur une photographie de position. Cette convention vaut pour
chaque kill, chaque incident et chaque étape terminale du canary et du
driver, pas seulement pour le critère C8.

**Niveaux de preuve, nommés une fois.** **H** = établi hors ligne (suite
rouge-puis-verte, campagne de pannes, mutations) ; **T** = mesuré sur
testnet (classe C, §2ter.5) ; **M** = observé sur mainnet pendant le run.
Un H ou un T ne devient jamais un M parce qu'un aller-retour nominal a
ensuite réussi.

### 2quater.1 Définition, et clause de non-preuve

1. **Une exposition d'acceptation est une exposition réelle dont l'objet
   est de prouver le système d'exécution, jamais une règle de trading.**
   Deux formes, et seulement deux : le **canary** (§2quater.2) et le
   **driver** (§2quater.3). Toute autre exposition réelle est un
   micro-live S4 ou un palier S5, sous §2bis.
2. **Clause de non-preuve — testable, sans exception.**
   - **Ni le canary ni le driver ne sont des candidats** : aucune ligne
     dans `REGISTRY.jsonl`, aucun fait `freeze` dans `MACHINE-FACTS.jsonl`,
     aucun `T0`, aucun programme S0, aucune ligne `candidate_rule`. Ils
     n'entrent ni dans « candidats gelés depuis l'origine », ni dans `M`,
     ni dans le throttle §5, ni dans le taux de kill. *Vérifié par
     construction* : la Control Tower compte les faits `freeze` et les
     lignes `stage_enter S4` du registre (`tests/test_machine_control_tower.py`) ;
     le verrou prereg compte les `candidate_rule` (`tests/test_prereg.py`).
     Aucune de ces sources ne reçoit de ligne pour eux.
   - **Leurs fills vivent dans un journal d'acceptation** distinct du
     journal de fills réels S4/S5 (§1.0bis) ; chaque intention, ordre,
     fill, frais et ligne de P&L porte un `strategy_id` univoque —
     `canary-<run>` ou `driver-ema-v1` — jamais un identifiant de candidat.
     **Non-preuve n'est pas non-comptabilité** : hors de la métrique 1
     (unité `R`, candidats) et de la 2 (candidat), ils alimentent la 6
     (premier fill réel de la machine) et la 7 (coût réel d'acceptation,
     bilan réel en dollars) — chaque frais, chaque perte, chaque dollar
     déposé y figure.
   - **Leurs résultats ne sont jamais une preuve** : aucune ligne dans
     `LOOKS.jsonl`, aucun readout, aucun argument dans un dossier de GO, de
     scale, de S0, ni aucune comparaison avec la Stratégie Positionnement
     ou tout candidat. Les lignes de pré-enregistrement qui les décrivent
     (plan du canary, contrat du driver) portent **`exploratory: true`** :
     le lecteur du registre ne peut pas les convertir en lecture
     (`test_an_exploratory_entry_never_becomes_a_reading`). Un chiffre du
     driver se **publie** comme diagnostic du système ; il ne se **pilote**
     pas et ne se **cite** pas.
   - **Le driver n'est ni une ré-instanciation ni une résurrection.** Il
     est hors de l'ensemble éligible fermé de §5bis ({M1-C1}) ; il n'a ni
     `derived_from`, ni filiation. « Suivi de tendance sur EMA » appartient
     à la famille de H1 (Exp1, Donchian, tuée) — c'est précisément pourquoi
     il ne peut porter **aucune** revendication : il est choisi pour sa
     simplicité d'implémentation et sa fréquence de signaux, pas pour un
     edge. Tout candidat construit plus tard à partir des règles du driver
     est un **candidat V2 ordinaire** : S0 avec le test de redite §S0.6
     contre H1, throttle plein, nouveau `T0` — et les outcomes du driver
     sont pour lui des outcomes de **fenêtre brûlée**, jamais un forward.
   - **§1.2.2 s'applique, sans exception créée** : la fenêtre calendaire
     pendant laquelle le driver tourne avec outcomes visibles est déclarée
     dans `DATA-EPOCHS.md` (instrument, bornes) dès le premier jour de
     paper ; brûlée pour toute nouvelle sélection sur cet instrument. Elle
     ne retire à aucun candidat **déjà gelé** son propre post-`T0` sous ses
     gates pré-enregistrés — même portée que §5bis vis-à-vis de §1.2.2 ;
     M1-C1 inclus, dont le regard est mécanique et pré-enregistré.
3. **Ce que R5 ne change pas** : §2 à §6, §2bis, §2ter.1–2ter.6, §5bis, les
   invariants, `ROADMAP-V5.2`, son annexe G.2, la Stratégie Positionnement,
   son protocole et son shadow. Le pipeline S0 → S5 est la gouvernance de
   **MVP 3** : différée, pas amendée (§2quater.5).

### 2quater.2 Le canary (MVP 0) — un aller-retour réel, minimal, prouvé

1. **Objet** : **observer sur le réseau réel (M)** le chemin nominal de
   l'identité des ordres (`cloid ↔ oid` à l'accusé), une protection
   acceptée, une fermeture reduce-only, la neutralisation réelle d'un ordre
   vivant (le stop, annulé par `cancelByCloid` dans la mise à plat
   terminale), la réconciliation par `oid`, l'état final et la
   comptabilité — avec un capital minimal et **sans stratégie**. Le
   traitement de l'accusé perdu, la neutralisation après accusé perdu, le
   redémarrage avec position ouverte et les frontières de §2quater.2.8 sont
   des **préalables H et T** (point 3) : le canary mainnet ne les provoque
   pas et ne prétend pas les avoir observés. Le canary n'est pas un
   candidat, pas un micro-live, ne produit aucune preuve d'alpha et ne
   participe à aucun gate de promotion.
2. **Périmètre fermé** : le compte d'acceptation (§2quater.4) ; **un**
   instrument liquide (défaut : BTC — rang 1 de liquidité, demi-spread
   mesuré 0,06 bp le 2026-08-31 ; instancié dans le plan) ; **un** ordre
   d'ouverture au **notionnel minimal praticable** = le plus petit multiple
   du pas `szDecimals` dont le notionnel au prix de marque lu est ≥ 10 $
   (§2ter.5, classe A), **envoyé comme ordre limite IOC au prix absolu de la fiche d'intention approuvée**, rendu représentable par la règle officielle de précision avant affichage et hash (§2quinquies.2 ; R6) — jamais par le chemin `market_open` du transport gelé, dont le prix se forme hors du journal, à partir du mid lu par le SDK ; une protection reduce-only (stop) posée dès
   l'accusé d'ouverture, **à la règle de déclenchement déclarée par le plan** (R6 ; arbitrage A3, ratifié 2026-09-10 : la règle 2 % du prix exécuté de §2quater.3.2, dimensionné sur la position relue) ; une sortie reduce-only dimensionnée sur la
   position relue ; puis le protocole complet de mise à plat §2ter.2.6
   *(a)–(g)* exécuté **comme étape terminale, même à inventaire vide**.
   **Sens : LONG uniquement**, levier réglé `L = 1`
   (`updateLeverage(isCross = true)`), publié : pour un long à levier 1,
   la perte d'une position **même non protégée** est bornée par son
   notionnel (prix → 0), ce qu'aucun short ne garantit — c'est ce qui
   rend la fenêtre non protégée de §2quater.2.8 bornée par construction.
   `E_max` = un ordre au notionnel minimal. **Au plus deux intentions d'ouverture *consommées* par
   run** (§2quinquies.4 ; R6, N5, ratifié 2026-09-10), la seconde seulement si la première est positivement établie de
   classe *Rejeté* (§2ter.4.2) et réconciliée — ou, **sous N6-a, ratifié 2026-09-10**, consommée et non envoyée avec la preuve de §2quinquies.5.4, avec une nouvelle approbation ; **jamais après un INDÉTERMINÉ** ; tout autre état = arrêt,
   flat + BLOCK (§2ter.2.6). Le nombre de **propositions** par run est plafonné par le plan (arbitrage A4, ratifié 2026-09-10 : trois).
3. **Attentes supprimées, preuves conservées.** Les 14 jours de parité,
   les ≥ 5 signaux, les 7 jours propres après fix et les 7 jours de testnet
   sans intervention (§S3.6, V5.2 §12.1) protègent une **stratégie** : ils
   ne réduisent pas le risque de cet aller-retour et sont **supprimés pour
   le canary**. Sont **conservés, préalables au premier ordre réel** —
   aucun ne se supprime, parce que chacun protège l'identité,
   l'annulation, la réconciliation, la mise à plat ou le capital :
   - *(a)* **preuves hors ligne** : suite rouge-puis-verte clause par
     clause (§2ter.2–2ter.5), P1–P8 de #407 maintenues ou remplaçant nommé
     avec sa raison, campagne de pannes et de mutations régénérée
     (`measured_on`) ;
   - *(b)* **mesures de classe C publiées sur testnet** — C1 (les trois
     ordres de §2ter.5 : celui qui repose, celui qui repose sans accusé,
     celui qui s'exécute), C2, C3, C4 (§2ter.5, R7) — plus la **sonde de mise à plat** : §2ter.2.6 exécuté
     après un accusé perdu provoqué, et après un redémarrage du processus
     avec position ouverte ; chaque mesure avec commit, run, réseau, compte
     public, date. Si C1, C2 ou C4 échoue : retour en conception, jamais
     un contournement (§2ter.5) ;
   - *(c)* **porte pré-live hachée** : retrait tenté par la clé d'agent et
     **refus structuré** (appel réellement exécuté — jamais une exception
     convertie en refus, leçon #404 §3.2), `UNKNOWN` reconstruit depuis le
     journal, redémarrage avec position ouverte (sur testnet) ;
   - *(d)* **coupe-circuit armé par défaut** : absent, illisible ou
     tronqué = **armé** ; désarmé uniquement par l'autorisation de Vincent
     (point 4) pour la durée du run ; réarmé automatiquement au terme ;
   - *(e)* **déclaration** avant le premier ordre : réseau (mainnet
     **explicite**, jamais par défaut — #407, conservé), adresse publique du
     compte, `B_canary` déposé, `E_max`, instrument, `szDecimals`, prix de
     marque, barème de frais — chaque valeur avec sa date de lecture.
4. **Déclenchement et autorisation explicites.** Rien ne part sans, dans
   cet ordre : *(i)* `CANARY-PLAN.json` — instrument, taille, `B_canary`,
   réseau, compte, kills, séquence — hashé, publié, pré-enregistré
   (`exploratory: true`, `fixed_by` = commit du plan) **avant tout dépôt** ;
   *(ii)* un **GO Vincent** explicite, **acte de financement et d'ouverture du run** : un fichier d'autorisation mergé sur `main`, portant le hash du plan, le montant à déposer (`deposit_amount`), une fenêtre `not_before` / `not_after` en UTC couvrant le dépôt, la porte rejouée et la première proposition, et, pour un run qui suit un run `NON OUVERT` sur le même compte, `deposit_amount = 0`, le solde attendu `expected_balance` égal au dernier `accountValue` lu et daté, et l'identifiant du run précédent (R6, N3, ratifié 2026-09-10) ; l'exécuteur **refuse** d'envoyer si le hash autorisé ≠ hash du plan, et le C3 du run compare la lecture au solde attendu, tout écart inexpliqué valant FAIL avant tout ordre. **Le financement réel est interdit avant ce GO.** *(iii)* **l'approbation de l'entrée**, acte distinct, par la fiche d'intention de §2quinquies (R6 ; arbitrage A2, ratifié 2026-09-10 : deux actes, jamais fusionnés — le GO précède le dépôt, la fiche suit la porte rejouée et porte des valeurs datées de l'instant). Aucun dépôt, aucune clé, aucun ordre sous R6 même.
5. **Capital.** `B_canary` = le capital déposé sur le compte d'acceptation,
   engagé et entièrement perdable, **≤ 50 $ — plafond normatif de
   §2quater.4** ; dérivé mécaniquement dans le plan, jamais choisi : `B_canary ≥ notionnel_min ×
   (1 + 2 × f_taker + 10 bp) + notionnel_min` (marge initiale à `L = 1`
   plus le coût de clôture au modèle `pessimistic` de V5.2 partie 8, même
   convention que §2bis.3.1), arrondi au dollar supérieur, avec chaque
   entrée publiée (valeur, date, source). Le montant exact déposé est celui
   du GO, **≤ plafond** ; **il n'est pas supposé engagé**. Si la dérivation
   rend un montant **supérieur au plafond**, le canary est **INEXÉCUTABLE
   sous plafond** : il ne démarre pas, rien n'est déposé, et la suite est
   une décision Vincent hors pipeline (révision hashée du plafond,
   invariant 10/19) — jamais une augmentation silencieuse. `B_canary < B0`
   par construction ; compté dans l'enveloppe §5 tant qu'il est déposé, et
   dans la métrique 7 toujours. Mêmes
   trois niveaux qu'en §2bis.1.2 — structure du dépôt / règle interne de
   pilotage / résiduel non borné — et aucune garantie absolue. Retrait après
   verdict, ou conservation sur le même compte pour le driver **ou pour un run suivant du canary** (§2quater.4 ; R6, N2, ratifié 2026-09-10).
6. **Kills propres, évalués à la cadence de la surveillance** — chaque
   « flat + BLOCK » ci-dessous est le protocole §2ter.2.6 entier
   (§2quater.0) : position ou ordre hors plan (coin ≠ instrument, taille >
   `E_max`, `oid` inconnu du journal) → flat + BLOCK (§2ter.2.6) ;
   aller-retour non clos 24 h après le premier ordre → flat + BLOCK
   (§2ter.2.6) ; **position dont la protection n'est pas positivement
   établie** (stop sans accusé, `unknownOid` sur le stop, stop rejeté deux
   fois) au-delà d'une cadence de surveillance → flat + BLOCK (§2ter.2.6)
   — on sort plutôt que de rester exposé sans stop ; `unknownOid` ou
   `UNKNOWN` persistant → BLOCK maintenu, escalade Vincent — qui peut
   ordonner flat + BLOCK (§2ter.2.6), jamais créer un fait d'exchange
   (§2ter.2.5). Coupe-circuit armé → aucune intention non reduce-only ne
   part (§2ter.2.6 *(a)*).
7. **Critères d'acceptation terminaux et verdict.** Quatre verdicts, et
   seulement quatre (R6 : le quatrième, **NON OUVERT**, est N1,
   ratifié 2026-09-10 ; le reste précise R5 sans le contredire, N7–N9,
   ratifiés le même jour). **Chaque critère C1–C14 est d'abord classé**, un à un,
   dans exactement une des quatre classes : **établi** ; **contredit**
   (un fait positif le nie : fill orphelin, ordre hors plan au transport,
   écart comptable inexpliqué, action hors plan, protection non établie
   au-delà d'une cadence, aller-retour non clos à 24 h) ; **inconnu** (un
   état `UNKNOWN` / INDÉTERMINÉ empêche de le classer) ; **non établi**
   (preuve absente sans contradiction ni inconnu : critère non exercé,
   rapport non produit, run arrêté avant). Une preuve absente n'est
   jamais requalifiée en contradiction, ni l'inverse. Puis le verdict, par
   **priorité** : *(1)* un critère **inconnu** → **NON TERMINÉ**, BLOCK
   maintenu, escalade Vincent ; *(2)* sinon, un critère **contredit** →
   **FAIL** ; *(3)* sinon, un critère **requis** est **non établi** →
   **NON TERMINÉ** (N7 : preuve absente, BLOCK maintenu au terme comme
   tout run, sans escalade obligatoire) — **requis** = C1 à C14 si une
   exécution a eu lieu ; sans exécution, C1, C2, C3, C9, C11, C12, C13,
   C14, plus chacun de C4, C5 et C10 **s'il a été exercé** ; *(4)* sinon,
   une exécution a eu lieu et tout est établi → **PASS** ; *(5)* sinon —
   aucune exécution, aucun inconnu, aucune contradiction, tous les requis
   établis — → **NON OUVERT** (N1). Ainsi le cas « zéro fill, aucun
   inconnu ni contradiction, une preuve requise manquante » rend NON
   TERMINÉ par *(3)*, sans renvoi. **Le verdict ne réécrit jamais une
   classe** : chaque critère garde celle que le chemin effectivement
   exercé lui donne — C9 est établi par ses deux lectures, C13 par
   l'absence d'inconnu, C14 par le rapport publié, C4 par un `target`
   durable précédant l'appel même si l'ordre a été rejeté, **C5 par une
   association `cloid ↔ oid` durable si un accusé avec `oid` a été reçu,
   même réconcilié à zéro fill**, C10 par une comptabilité rapprochée à
   zéro fill, la partie protocole de C8 par la mise à plat terminale
   exécutée même à inventaire vide (§2quater.2.2). Un critère dont le
   chemin n'a pas été parcouru — sans fill : C6, C7, la neutralisation
   d'un ordre vivant de C8, et C5 si aucun accusé avec `oid` n'existe —
   est marqué **non exercé**, sous-classe de « non établi » qui ne
   disqualifie pas un run sans exécution ; aucun critère n'est regroupé
   par avance. **Le verdict a deux champs** (N9) : le
   verdict lui-même, et la liste des constats — chaque contradiction,
   chaque inconnu, chaque preuve absente, avec son critère — de sorte
   qu'un fait ne disparaît jamais derrière le verdict : un run NON TERMINÉ
   qui porte une contradiction ne devient jamais PASS, et devient FAIL si
   l'inconnu se résout par un fait d'exchange. **Kills** (N8) : chaque
   kill de §2quater.2.6 est un fait classé — position ou ordre hors plan,
   protection non établie, aller-retour non clos : **contredit** ;
   `unknownOid` ou `UNKNOWN` persistant : **inconnu**. **Aucune exécution**
   se prouve, jamais par vacuité : *(a)* chaque intention consommée est,
   soit non envoyée avec la preuve de §2quinquies.5.4, soit rejetée
   positivement à l'envoi — `statuses[i].error` **sans `oid`**, §2ter.4.2
   *(i)*, journalisée `closed rejected` **sans `oid`** ; il n'existe alors
   aucun `oid` à rapprocher, et aucun n'est inventé —, soit accusée avec
   `oid` et réconciliée à zéro fill par cet `oid` ; *(b)* les deux lectures
   finales de C9 sont **exploitables** (§2ter.3.4 : une ligne sans `oid`
   ou sans coin rend la lecture inutilisable, donc inconnue), montrent une
   position nulle et **aucun fill d'`oid` inconnu du journal daté dans la
   fenêtre** (§2ter.3.3, révision R9 : un tel fill rendrait le coin
   INDÉTERMINÉ, donc la classe inconnu ; un fill antérieur à la fenêtre est
   compté et publié historique, et ne fait pas à lui seul la classe) ;
   *(c)* aucun critère inconnu. Un run NON OUVERT publie son rapport avec
   **la classe réelle de chacun des quatorze critères**, en distinguant
   les critères requis pour ce verdict, les critères exercés et établis
   par ailleurs, et les critères non exercés, les intentions proposées,
   décidées, consommées,
   non envoyées prouvées, rejetées, et la métrique 7 renseignée, coûts de
   transfert compris. Jamais « PASS avec réserve ». Publiés dans
   `CANARY-REPORT.json` hashé (journal d'acceptation joint), chaque
   critère avec son **niveau de preuve** (§2quater.0) : **M** est ce que le
   canary observe ; les H et T sont ses préalables (point 3), rappelés ici
   pour qu'aucun M ne soit lu comme plus qu'il n'est.

| # | Critère | Niveau | Preuve |
|---|---|---|---|
| C1 | compte neuf, dédié, adresse publiée ; clé d'agent seule ; **retrait refusé**, appel exécuté | T puis M (porte rejouée sur le compte réel avant le premier ordre) | porte pré-live hachée, réponse structurée de l'exchange |
| C2 | réseau mainnet déclaré explicitement ; hash du GO = hash du plan | H (refus testé sur hash divergent) + M | ligne de journal |
| C3 | dépôt lu sur l'exchange = `B_canary` déclaré, avant le premier ordre | M | `clearinghouseState` daté |
| C4 | intention durable (`cloid` déterministe, `fsync`) **avant** l'appel réseau | H (P1/P8, campagne de pannes) + M (ordre du journal) | journal : intention précède l'`ack` |
| C5 | accusé → association `cloid ↔ oid` durable avant tout autre envoi | M (chemin nominal) ; le chemin accusé perdu est T (*C1-repos-sans-accusé*, §2ter.5) | journal `ack{cloid, oid}` |
| C6 | protection reduce-only acceptée (`oid`) dans la cadence de surveillance qui suit le fill d'entrée — la fenêtre antérieure est **reconnue non protégée** (point 8), jamais revendiquée | M | journal + `openOrders` par `oid` |
| C7 | fermeture reduce-only : fills rattachés par `oid`, taille = position relue | M | `userFills` par `oid`, position relue |
| C8 | mise à plat §2ter.2.6 exécutée en terminal : `block` → inventaire depuis le journal → `cancelByCloid` de tout non-terminal (**le stop, réellement vivant, réellement annulé**) → réconciliation (`orderStatus`, fills par `oid`, position relue) → flat déclaré seulement sous *(f)* | M (neutralisation d'un ordre vivant après accusé reçu) ; après accusé perdu = T (C4, §2ter.5) | journal, chaque étape horodatée |
| C9 | **état final prouvé** : deux lectures indépendantes séparées d'au moins la latence C3 mesurée — position nulle, `openOrders` vide, chaque `oid` du journal terminal et réconcilié, aucune intention en vol | M | les deux lectures au rapport |
| C10 | **comptabilité** : chaque fill avec prix, taille, frais (`fee` de `userFills`) ; P&L net = Σ fills − frais − funding ; rapproché à la variation d'`accountValue` avant/après — écart inexpliqué = FAIL ; alimente la métrique 7 | M | tableau de fills + soldes datés |
| C11 | coupe-circuit **armé au démarrage** (première ligne du journal), désarmé une fois par le GO, réarmé au terme | H (absent / illisible / tronqué = armé) + M | journal |
| C12 | aucun ordre hors plan n'a atteint le transport | M | compteur du transport = ordres du plan |
| C13 | aucun état `UNKNOWN` / INDÉTERMINÉ résiduel — sinon **NON TERMINÉ, BLOCK maintenu** | M | rapport |
| C14 | rapport hashé publié, `PILOTAGE.md` rafraîchi, métriques 6 et 7 renseignées ; aucune ligne dans `REGISTRY.jsonl`, `LOOKS.jsonl`, `MACHINE-FACTS.jsonl` | — | diff de la PR |

   Le canary s'exécute **depuis le VPS, dans son propre clone** (leçon #404
   §7.2.8 : jamais dans l'arbre des crons, tête prouvée non déplacée), avec
   un journal hors de l'arbre git (chemin obligatoire, #407). Un canary
   FAIL ou NON TERMINÉ se rejoue sous un **nouveau plan hashé** et un nouveau
   GO — jamais en retouchant le plan en cours. Un canary **NON OUVERT** se rejoue sous un **nouveau GO** ; le même plan hashé reste admis, le capital conservé est constaté, aucun budget d'un run ne se reporte sur le suivant, et aucune consommation n'est effacée du rapport (R6, N1, N3).

8. **Frontières d'exposition, et la fenêtre non protégée — reconnue, bornée,
   jamais revendiquée.** Aucune primitive documentée de l'exchange
   n'établit qu'une protection est acceptée **atomiquement** avec
   l'exposition : le regroupement `grouping: normalTpsl` de l'action
   `order` est documenté comme action, son atomicité ne l'est pas — classe
   B (§2ter.5), non utilisé sauf mesure de classe C ultérieure. Le canary
   **ne prétend donc pas** à une protection continue : entre le fill
   d'entrée et l'accusé du stop, la position est réellement ouverte sans
   protection vivante chez l'exchange. Ce que la machine tient, frontière
   par frontière (H : campagne de pannes ; T : rejouée sur testnet ; M :
   jamais provoquée) :

| Frontière | État durable | Fait connu de l'exchange | Exposition maximale | Au redémarrage / à la cadence suivante | BLOCK |
|---|---|---|---|---|---|
| F1 · fill avant accusé (réponse perdue) | intention `{cloid}` | ordre accepté, fill possible | notionnel, non protégé | `orderStatus(cloid)` → `oid` → fills par `oid` → position relue ; `unknownOid` = INDÉTERMINÉ (§2ter.2.3–2.4) | coin bloqué jusqu'à réconciliation ; aucune intention non reduce-only ; non réconcilié au-delà d'une cadence → flat + BLOCK (§2ter.2.6), sortie dimensionnée sur la position relue même si l'`oid` reste inconnu |
| F2 · crash après fill, avant écriture de l'accusé | intention `{cloid}` | fill | notionnel, non protégé | identique à F1 ; position trouvée sans stop → protection posée **après** réconciliation | idem F1 |
| F3 · crash après accusé, avant envoi du stop | `ack{cloid, oid}` | fill | notionnel, non protégé | fills par `oid`, position relue, aucun stop journalisé → re-protection reduce-only dimensionnée sur la position relue | ouverture bloquée ; reduce-only seul autorisé |
| F4 · stop envoyé sans réponse | intention stop `{cloid_stop}` | stop accepté ou non | notionnel, protection **indéterminée** | `orderStatus(cloid_stop)` : `oid` → protégé ; `unknownOid` au-delà d'une cadence → **flat + BLOCK (§2ter.2.6)** — l'inventaire *(b)* contient l'intention de stop, neutralisée en *(c)* | oui, jusqu'à *(f)* |
| F5 · stop rejeté (rejet positif) | rejet journalisé | pas de stop | notionnel, non protégé, connu | une re-pose à la cadence suivante ; second rejet → **flat + BLOCK (§2ter.2.6)** | après second rejet |
| F6 · fill partiel puis crash | intention, `ack` éventuel | fill partiel, reste peut-être vivant | ≤ notionnel | fills par `oid` → position partielle relue ; le reste est un ordre potentiellement vivant : `cancelByCloid` puis réconciliation *(d)* ; stop dimensionné sur la position relue | ouverture bloquée jusqu'à réconciliation |

   **Borne économique de la fenêtre** : LONG à `L = 1` (point 2) — la perte
   maximale d'une position non protégée est son notionnel, ≈ le notionnel
   minimal, donc `< B_canary ≤ 50 $` par construction, hors résiduel
   §2bis.1.2 (halt, insolvabilité, clé). C'est la seule garantie
   revendiquée : **une borne de capital, pas une protection technique**.
   Chaque frontière a son test H (campagne de pannes à chaque opération,
   #407 P1/P8 étendues au stop) et sa sonde T (§2quater.2.3 *(b)*) avant
   le premier ordre réel.

### 2quater.3 Le driver (MVP 1) — la stratégie de référence, driver d'acceptation

1. **Objet** : faire tourner **une** stratégie déterministe sur **un**
   instrument, en paper, testnet puis live, pour exercer entrée,
   protection, sortie, retournement, récupération après redémarrage,
   tracking net par trade, performance agrégée et attribution — avec un
   journal exploitable et réconcilié avec Hyperliquid. Ses résultats sont
   **enregistrés** ; ils ne sont jamais interprétés (§2quater.1.2).
2. **Contrat déterministe `driver-ema-v1`.** Paramètres fixés **a priori**,
   pour la simplicité d'implémentation et une fréquence raisonnable de
   signaux ; **aucun backtest n'a servi ni ne servira à les choisir**. Le
   seul usage d'un replay du driver est la référence `R_modélisé` du
   tracking, sur la fenêtre live elle-même.

| Élément | Règle, sans degré de liberté |
|---|---|
| instrument | BTC (perp Hyperliquid) — le même que le canary |
| bougies | `candleSnapshot` Hyperliquid, intervalle `1h`, prix de clôture. Une bougie d'ouverture `t` est **close** ssi `t + 3600 s ≤ now`. Une décision par heure, à `t + 3600 s + 60 s`, sur bougies closes uniquement — jamais sur la bougie en cours |
| EMA | EMA 20 et EMA 50 sur les clôtures, `α = 2 / (n + 1)`, amorcées par la SMA des `n` premières clôtures d'une **fenêtre de 200 bougies closes contiguës**, recalculées à chaque décision depuis cette fenêtre — aucun état flottant entre deux décisions |
| signal | `d_t = EMA20_t − EMA50_t`. **Croisement haussier** : `d_{t−1} ≤ 0` et `d_t > 0` → LONG. **Croisement baissier** : `d_{t−1} ≥ 0` et `d_t < 0` → SHORT. Sinon : aucune action |
| entrée | à la décision qui constate le croisement : ordre **IOC limite** au prix de marque × (1 + 0,5 %) à l'achat, × (1 − 0,5 %) à la vente ; **taille fixe = notionnel minimal praticable** (§2quater.2.2), jamais ajustée au capital ni aux résultats. Non rempli ou partiel → aucune re-tentative avant la décision suivante, et seulement si aucun croisement opposé n'est survenu ; un partiel est une position (P7) |
| position | **une seule**, dans le sens du dernier croisement ; **jamais de pyramiding** ; taille fixe |
| sortie / retournement | croisement opposé → mise à plat reduce-only de la position relue, réconciliation, **puis** entrée opposée à la décision suivante — un retournement est deux ordres réconciliés, jamais un ordre net |
| protection | stop reduce-only à déclenchement sur le prix de marque, à `prix d'entrée × (1 − 2 %)` pour un LONG, `× (1 + 2 %)` pour un SHORT, posé dès l'accusé d'entrée, **jamais déplacé** ; remplacement d'un stop : poser, obtenir l'accusé accepté, puis annuler l'ancien (#409, constat conservé comme règle) ; stop déclenché → flat jusqu'au **prochain croisement**, dans n'importe quel sens |
| données manquantes | fenêtre de 200 bougies closes non contiguë, dernière bougie close absente, lecture illisible ou horloge de bougie incohérente → **aucune décision**, position et stop conservés, ligne `UNKNOWN` journalisée — jamais FLAT ; > 3 décisions consécutives sans donnée = incident |
| approbation humaine | **obligatoire, sans commutateur** (R6, §2quinquies) : toute intention augmentant le risque — entrée, ré-entrée après stop, seconde jambe d'un retournement — est une **fiche** proposée, décidée et consommée selon §2quinquies ; en `live`, l'approbateur est Vincent seul, par Telegram ; en `paper` et `testnet`, une politique scriptée pré-enregistrée `policy:<hash>` est admise, jamais en `live` (refus structurel, testé comme l'injection synthétique) ; validité d'une fiche ≤ l'instant de la décision suivante et ≤ `W` de `DRIVER.json` ; sorties, stops, mises à plat et première jambe d'un retournement **n'attendent jamais** (§2quinquies.6) |
| injection synthétique | signal injecté autorisé **hors ligne et sur testnet seulement** ; refus structurel sur mainnet (testé) ; chaque signal injecté marqué comme tel dans le journal et exclu du tracking |
| identité | `strategy_id = driver-ema-v1`, `version = 1`, hash = sha256 de `DRIVER.json` (ces paramètres, instanciés), pré-enregistré (`exploratory: true`) **avant le premier run paper** ; toute modification = `driver-ema-v2`, nouveau hash, journal du v1 clos — aucune stratégie mutable en production |

3. **Modes déclarés, jamais par défaut** : `paper` (données live, aucun
   transport, fills simulés au modèle `pessimistic` de V5.2 partie 8 — la
   référence de tracking), `testnet`, `live` (mainnet, opt-in explicite —
   #407 conservé ; compte d'acceptation). Le mode est une entrée du journal
   à chaque décision.
4. **Capital live** : `B_acc ≤ 50 $` (plafond normatif, §2quater.4), sur le compte
   d'acceptation, `B_canary` restant réutilisé, jamais augmenté (§2quater.4)
   ; **GO Vincent distinct** du GO canary, même mécanisme (hash du
   `DRIVER.json` + montant). Kills — chacun = §2ter.2.6 entier
   (§2quater.0) : DD > 25 % de `B_acc` → flat + BLOCK (§2ter.2.6) ;
   incident opérationnel non résolu en 72 h → flat + BLOCK (§2ter.2.6) ;
   position ou ordre hors plan → flat + BLOCK (§2ter.2.6) ; protection non
   positivement établie au-delà d'une cadence (F4/F5 de §2quater.2.8) →
   flat + BLOCK (§2ter.2.6) ; coupe-circuit armé par défaut, comme le
   canary. **Fenêtre non protégée, SHORT compris** : le driver ouvre aussi
   des shorts ; entre le fill d'entrée et l'accusé du stop, la perte d'un
   short n'est **pas bornée par son notionnel**, et **`B_acc` ne borne pas
   davantage la perte totale** : il borne le capital financé et
   volontairement exposé (règle R4, §2bis.1.1–1.2), la liquidation,
   l'insolvabilité, une panne ou un comportement de l'exchange restant des
   scénarios résiduels que ni la machine ni la documentation ne bornent.
   Le driver accepte cette fenêtre parce que `B_acc ≤ 50 $` est normatif
   (§2quater.4) — c'est ce qui rend le résiduel supportable, pas ce qui
   l'exclut ; il ne revendique aucune protection continue.
5. **Gates de passage** :
   - **paper → testnet** : replay hors ligne **déterministe** (mêmes bougies
     → mêmes décisions, deux exécutions indépendantes, hash identique du
     journal de décisions) ; ≥ 1 cycle de chaque type — long, short, stop,
     retournement — obtenu par injection ; données manquantes exercées ;
   - **testnet → live** : **≥ 7 jours sans intervention** (V5.2 §12.1,
     conservé : c'est la preuve de fonctionnement non surveillé, qui réduit
     le risque du live ; **intervention** au sens de §2quinquies.7 — R6 : toute action opérateur autre qu'approuver ou refuser une fiche, tout ordre manuel, tout `unblock` hors le GO du run ; les actions de sûreté **automatiques** n'en sont jamais ; un **secours humain** de sûreté, jamais retardé, **compte** comme intervention) ; **approbateur** : la politique scriptée admise pour le volume de cycles, **plus** le chemin humain exercé par Vincent sur testnet — au moins trois approbations, un refus, un silence, un clic tardif, un double clic (§2quinquies.7) avec **≥ 10 cycles complets** (injectés admis) dont
     ≥ 2 non injectés, ≥ 1 retournement et ≥ 1 sortie par stop ; **≥ 1
     redémarrage avec position ouverte** (exposition et protection
     retrouvées — c'est ici que cette propriété se prouve, pas sur mainnet) ;
     ≥ 1 accusé perdu provoqué et résolu par §2ter.2.3 ; les six frontières
     de §2quater.2.8 rejouées ; 0 désaccord livre / exchange non
     réconcilié ; canary PASS (§2quater.2.7) ; GO Vincent.
6. **MVP 1 live est fermé par construction** (gate générique §3.2 : binaire
   ou terminal, jamais « on prolonge pour voir »). Ce que le live doit
   établir se limite à ce que **seul le réseau réel** peut établir : fills,
   frais et funding réels sur le compte réel ; un stop réellement
   déclenché par l'exchange sur le prix de marque ; un retournement réel en
   deux ordres réconciliés ; l'attribution par `oid` sans orphelin ; la
   comptabilité rapprochée. Tout le reste — cycles répétés, redémarrage,
   accusé perdu, données manquantes, injection — est H ou T (point 5).
   Bornes, **fixées par arbitrage Vincent, tranché le 2026-09-03 à la
   revue unique de R5** (second des deux arbitrages ; valeurs recommandées
   ratifiées ; toute autre valeur = révision hashée) :
   - **horizon live maximal : 4 semaines** à compter du premier ordre réel ;
   - **budget d'ordres : ≤ 20 ordres non reduce-only** ;
   - **capital consommable : `B_acc`**, déposé une fois, jamais
     réapprovisionné pendant le run (§2quater.4) ; kill à 25 % de `B_acc`
     inchangé ;
   - **arrêt au premier événement terminal** : D1–D8 établis → **PASS** ;
     horizon ou budget atteint sans D1–D8 → **NON TERMINÉ** ; critère
     positivement contredit ou kill → **FAIL**. Dans les trois cas : mise à
     plat §2ter.2.6, `DRIVER-REPORT.json`, décision Vincent (nouveau run
     sous nouveau hash, ou arrêt). **Aucune continuation live silencieuse**
     : le run s'arrête seul à l'horizon, coupe-circuit réarmé.
7. **Critères d'acceptation terminaux MVP 1 (live) — PASS ssi tous,
   `DRIVER-REPORT.json` hashé, niveau de preuve M sauf mention** :

| # | Critère |
|---|---|
| D1 | **≥ 3 trades réels complets** (entrée → sortie), dont **≥ 1 sortie par stop réellement déclenchée par l'exchange** et **≥ 1 retournement** en deux ordres réconciliés — le minimum qui exerce chaque chemin réel une fois ; les répétitions sont T |
| D2 | chaque trade : tracking net publié — fills, frais, funding, P&L net, `R_modélisé` (paper, mêmes bougies) vs `R_réalisé` ; alimente la métrique 7 |
| D3 | performance agrégée publiée **comme diagnostic du système**, avec la mention « aucune interprétation » — jamais un résultat, jamais comparée à un candidat |
| D4 | journal réconcilié avec Hyperliquid : chaque fill de `userFills` du compte attribué à une intention par `oid`, **zéro orphelin**, zéro désaccord |
| D5 | redémarrage avec position ouverte : **T obligatoire** (point 5) ; en live, non provoqué — s'il survient, exposition et protection retrouvées depuis le journal sans ordre nouveau, sinon le critère est porté par T |
| D6 | zéro action hors gate ; **approuver ou refuser une fiche d'intention (§2quinquies) est une action de gate** ; toute autre action manuelle = incident journalisé, **un secours humain de sûreté compris** — jamais retardé, toujours compté (R6, §2quinquies.7) |
| D7 | mise à plat terminale §2ter.2.6 et état final prouvé comme C9 ; retrait ou conservation du solde déclaré |
| D8 | rapport hashé, `DATA-EPOCHS.md` porte la fenêtre du driver, `PILOTAGE.md` rafraîchi, métrique 7 renseignée ; aucune ligne dans `REGISTRY.jsonl`, `LOOKS.jsonl`, `MACHINE-FACTS.jsonl` |

   Un driver rare n'allonge plus le délai indéfiniment : il rend **NON
   TERMINÉ** à l'horizon, et la décision revient à Vincent.

### 2quater.4 Le compte d'acceptation

**Un compte maître neuf, dédié aux expositions d'acceptation, distinct de
tout compte S4** — §2bis.1.3 reste intact : le compte d'un micro-live est
un autre compte, neuf, sans autre activité. Clé d'agent seule, jamais la
clé maître (invariant). **Plafond normatif : `B_acc ≤ 50 $`** — arbitrage
Vincent tranché le 2026-09-03 à la revue unique de R5, premier des deux
arbitrages, l'autre étant les bornes de MVP 1 (§2quater.3.6) (option
recommandée ratifiée : un canary
minimal ne peut pas approcher `B0` ; toute autre valeur est une révision
hashée, invariant 10/19). Le montant exact de chaque GO est ≤ plafond ; la
dérivation de §2quater.2.5 qui rend un montant > plafond rend le run
**INEXÉCUTABLE sous plafond** — rien n'est déposé, décision Vincent hors
pipeline. `B_acc` est **jamais augmenté** : un réapprovisionnement est un
nouveau run, avec sa propre ligne pré-enregistrée et son propre GO, sous le
même plafond. Aucun transfert pendant un run hors le dépôt initial et le
retrait final. **Entre deux runs d'acceptation sur le même compte**, le solde est **conservé** sans transfert ; le run suivant le constate à son C3 contre le solde attendu déclaré par son GO, et la métrique 7 le compte une fois (R6, N2, N3, ratifiés 2026-09-10). Enveloppe §5 : `B_acc + Σ B0 ≤ 500 $`. Mêmes trois niveaux
que §2bis.1.2 ; aucune affirmation qu'un utilisateur ne peut pas perdre plus
que son collatéral.

### 2quater.5 La roadmap MVP, et ce qui est différé

| MVP | Objet | Entrée | Sortie | Gouvernance |
|---|---|---|---|---|
| **0 — canary** | un aller-retour réel prouvé (§2quater.2) | mandat de code §2quater.6, sonde testnet, porte pré-live, GO Vincent, approbation de l'entrée (§2quinquies) | C1–C14 PASS ; sinon NON OUVERT / NON TERMINÉ / FAIL, toujours terminal (§2quater.2.7) | aucune stratégie |
| **1 — bot minimal** | `driver-ema-v1` en paper, testnet, live (§2quater.3) | canary PASS | PASS (D1–D8) / NON TERMINÉ (horizon 4 sem. ou 20 ordres) / FAIL — toujours terminal (§2quater.3.6) | identifiant, version, règles figées, hash, attribution univoque — **et rien de plus** |
| **2 — catalogue et orchestration** | plusieurs stratégies et instruments, activation paper/live configurable, allocation, comparaison, instances centralisées | MVP 1 PASS | *à définir par une révision hashée ultérieure* | différé |
| **3 — recherche et apprentissage** | génération et sélection de candidats, stress, champion/challenger, apprentissage, optimisation, anti-leakage / overfit / contamination | fonctionnement réel de MVP 0–2 | — | **c'est §2–§6, §2bis, §5bis, tels quels** : différés, non modifiés |

**Gouvernance minimale conservée dès MVP 1** : chaque stratégie possède
un identifiant, une version, des règles figées, un hash, et une
attribution univoque de ses ordres, fills et P&L (§2quater.3.2). Différer la
gouvernance complète **n'autorise aucune stratégie mutable en
production** : toute modification est une nouvelle version hashée. Aucun
catalogue, quota, mécanisme de promotion ni optimisation automatique n'est
requis avant MVP 2 ou 3 — et **rien de MVP 2 ou 3 ne commence** avant le
verdict PASS du MVP précédent.

**Le candidat V2** (Stratégie Positionnement, migration §5bis, ou programme
S0) **sort du chemin critique du premier vrai fill** : il reste le chemin
critique du premier fill **de candidat** (métrique 2), intact, à reprendre
sous MVP 3.

### 2quater.6 Le premier mandat de code (MVP 0) — périmètre et séquence

Mandat Opus, thread neuf, depuis cette spec gelée ; chaque PR nomme
l'incertitude réduite et la métrique protégée (§1.0bis) et respecte le
plafond de **12 fichiers** par livraison (relecture QA). Le plafond de
fichiers ne fait pas d'une livraison une unité de preuve : **la séquence
ci-dessous le fait**, ordonnée par dépendances, chaque lot fermé par une
règle d'arrêt avant l'ouverture du suivant. Après deux échecs dans la
couche de sûreté (#404, #409), le premier lot est **le plus petit lot
capable de rendre un verdict technique utile** — « le contrat d'identité
est-il implémentable fail-closed, hors ligne, sans casser P1–P8 ? ».

| Lot | Contenu | Incertitude réduite | Métrique protégée | Critère d'acceptation observable | Garanties #407 maintenues | Règle d'arrêt avant le lot suivant |
|---|---|---|---|---|---|---|
| **L1 · identité** | supersession du port et du transport : rapprochement par `oid`, `orderStatus(cloid)`, association `cloid ↔ oid` journalisée, taxonomie §2ter.4 fermée (`UNKNOWN` par défaut), `cancelByCloid` aux trois issues — point 1 ci-dessous | le contrat §2ter.2–2ter.4 tient-il hors ligne, fail-closed ? | 6 | tests rouges d'abord clause par clause, puis verts ; campagne de pannes P1/P8 étendue à l'`ack` et au stop ; mutations régénérées, 0 survivante | **P1–P8 toutes vertes à l'identique**, ou remplaçant nommé avec sa raison | toute P1–P8 non verte, toute mutation survivante, tout fichier #407 modifié hors périmètre → pas de L2 |
| **L2 · mise à plat et coupe-circuit** | protocole §2ter.2.6 *(a)–(g)* ; coupe-circuit armé par défaut ; surveillance minimale (heartbeat, position sans stop) ; les trois constats de #409 en tests rouges — point 2 | la machine peut-elle neutraliser avant de déclarer plat, et rester armée sur toute panne ? | 7 | les six frontières F1–F6 (§2quater.2.8) rejouées en campagne de pannes : chacune finit en réconcilié ou en BLOCK, jamais en « plat » présumé ; absent / illisible / tronqué = armé | P1–P8 + L1 | toute frontière sans issue BLOCK/réconcilié, tout « plat » sans *(f)* → pas de L3 |
| **L3 · sonde testnet et porte** | classe C (C1, C2, C3, C4 — §2ter.5, R7), sonde de mise à plat (accusé perdu provoqué, redémarrage avec position), porte pré-live (retrait tenté, refus structuré, `UNKNOWN` reconstruit) — points 3–4 ; plan de déploiement VPS soumis à part — point 5 | l'API réelle se comporte-t-elle comme documenté là où l'exécuteur en dépend ? | 6 | mesures publiées (commit, run, réseau, compte public, date) ; C1, C2, C4 passent ; C3 opérable ; porte verte | L1 + L2 inchangés (bytes) | C1, C2 ou C4 échoue → retour en conception, nouvelle version hashée, pas de L4 ; C3 inopérable → conception |
| **L4a-1 · registre d'intentions et fiche** *(R6)* | `intentions.jsonl` et `decisions.jsonl`, un écrivain chacun, chaînés, hors arbre ; fiche à champs fermés et hash canonique ; machine d'état §2quinquies.4 ; ancrage du journal L1 à la consommation | une intention peut-elle être proposée, décidée, publiée, consommée une fois et jamais envoyée autrement, hors ligne ? | 7 | campagne de pannes à chaque écriture : aucun `target` sans `consommée` durable, aucune `consommée` sans `approuvée` **et** `publiée` ; deux processus, une seule consommation ; aucune proposition n'efface une intention `consommée` sans `issue` ; chaque fin locale — expirée, invalidée, non envoyée — relue et dérivable des seuls fichiers ; `fsync` préalable à la publication bloqué ou levant chez le récepteur → aucune consommation ; `fsync` de la ligne `publiée` elle-même bloqué après ligne visible → consommation admise, la décision étant durable | L1–L3 inchangés (bytes) | toute mutation survivante, tout `target` sans consommation durable → pas de L4a-2 |
| **L4a-2 · récepteur Telegram** *(R6)* | service systemd utilisateur en long polling, six conditions de §2quinquies.8, ligne `publiée` après `fsync` et synchronisation du répertoire, même procédure à la reprise ; aucun import de L1, L2, du runner ni du SDK, hors les primitives durables de §2quinquies.8.2 (précision « primitives durables seules ») | un clic authentifié peut-il devenir une décision durable, et rien d'autre ? | 7 | chaque condition altérée une à une → zéro ligne ; double clic, clic tardif, message ancien, identité inconnue ; reprise avec décision non publiée et `fsync` en échec → aucune publication | L1–L3 inchangés | toute écriture hors des trois événements `approuvée`, `refusée`, `publiée`, tout import interdit → pas de L4a-3 |
| **L4a-3 · port L4 et câblage** *(R6)* | port propre au runner : ordre limite IOC au prix absolu de la fiche par le signataire partagé, `expires_after = not_after` posé avant l'appel signé et remis à `None` dans un `finally`, aucun refus de fenêtre dans le port ; reduce-only par le chemin gelé | le prix approuvé est-il le prix envoyé, et l'expiration jamais laissée posée ? | 6, 7 | prix envoyé = prix de la fiche sur la doublure ; `expires_after is None` sur tout chemin, annulations et sorties comprises ; aucun `threading` / `asyncio` / `concurrent` dans le runner, le port et le récepteur | L1–L3 inchangés (bytes) | tout écart de prix, toute expiration résiduelle → pas de L4b |
| **L4b · runner canary** | `CANARY-PLAN.json` hashé, GO par hash (§2quater.2.4), journal d'acceptation hors arbre, `CANARY-REPORT.json` C1–C14 à quatre verdicts, métriques 6–7 — point 3 ci-dessous | le run est-il exécutable et rapportable de bout en bout **sans opérateur après l'autorisation** — l'attente d'approbation est un état, pas une intervention (R6) ? | 6, 7 | **répétition générale sur testnet** produisant un rapport C1–C14 complet (niveau T) avec un refus, une expiration, un clic tardif, un hash divergent et une approbation ; refus prouvé sur hash divergent ; **deux mesures de classe C ajoutées ici, pas à L3** (R6) : forme de la réponse à une action rejetée pour `expiresAfter` périmé, forme de la réponse à un IOC sans contrepartie | L1–L3 et L4a inchangés | rapport incomplet ou un `UNKNOWN` résiduel → pas de demande de GO |
| **GO** | décision Vincent : plan pré-enregistré, montant ≤ plafond | — | — | dépôt, canary mainnet (M), rapport | — | FAIL / NON TERMINÉ → nouveau plan hashé, nouveau GO |

1. **Supersession du transport et du port** (§2ter.6) : rapprochement des
   ordres ouverts et des fills par `oid` ; `orderStatus(cloid)` ; association
   `cloid ↔ oid` journalisée ; taxonomie §2ter.4 fermée, `UNKNOWN` par
   défaut ; protocole de mise à plat §2ter.2.6 ; `cancelByCloid` aux trois
   issues. **Tests rouges d'abord**, clause par clause ; **P1–P8 maintenues**
   ou remplaçant nommé avec sa raison ; campagne de mutations régénérée.
   Réutilisé de #407 tel quel : `Journal` et `write_durably` (P1),
   `rebuild`/`exposure` et les cinq phases (P2), les trois issues et
   `TransportUnavailable` (P3), `_Undetermined` (P4), le garde du coin
   indéterminé (P5), `client_id` déterministe (P8 — le premier argument
   devient le `strategy_id`), `read_order_answer` (statut niché), la
   redaction du secret et le réseau déclaré avec opt-in mainnet. Modifié :
   `_open_rows`, `_fills`, `reconcile` (clé `cloid` → `oid`), `snapshot`
   (ajout `orderStatus`), `close_position` (supersédé par §2ter.2.6), le
   vocabulaire du journal (événements `ack`, `neutralise`, `reconciled`
   sous la même règle de fermeture aux deux bouts).
2. **Coupe-circuit, surveillance minimale, porte pré-live — reconstruits.**
   Aucune ligne de #409 (rejetée, branche conservée) ; ses **trois constats
   deviennent des tests rouges** : un coin absent des positions lues →
   refus, jamais « plat » ; un ordre absent du `rebuild` → protégé par
   défaut ; un seul prédicat « est un stop » partagé par les deux chemins.
   La limite établie par #409 est **reprise comme fait** : si le processus
   meurt avec une position ouverte, aucun composant ne détecte
   l'expiration — la garantie est la chaîne stop chez l'exchange →
   heartbeat périmé → coupe-circuit armé → réconciliation au redémarrage,
   un fail-safe à la reprise, pas une surveillance proactive.
3. **Runner canary** : `CANARY-PLAN.json` hashé, GO vérifié par hash,
   journal d'acceptation hors de l'arbre git (chemin obligatoire),
   `strategy_id`, séquence §2quater.2.2, kills §2quater.2.6,
   `CANARY-REPORT.json` avec C1–C14.
4. **Sonde testnet** : classe C (C1, C2, C3, C4 — §2ter.5, R7) et sonde de mise à
   plat (accusé perdu provoqué, redémarrage avec position ouverte) ;
   mesures publiées (commit, run, réseau, compte public, date). Aucune
   sonde hors classe C.
5. **Plan de déploiement VPS**, soumis **séparément pour autorisation** :
   clone propre, dépendances SDK / `eth-account` (absentes du VPS — fait
   établi par #409), Python 3.12.3 (mesuré). Rien n'est installé ni lancé
   sans cette autorisation ; le VPS n'est pas touché par le mandat lui-même.
6. **Hors mandat** : le driver (MVP 1), tout catalogue, toute stratégie,
   toute modification de #407 hors ce périmètre, tout dépôt réel avant GO,
   tout testnet avant la suite verte, toute retouche de la Stratégie
   Positionnement, de son collecteur ou de son shadow.

**Le verdict du mandat** : la porte pré-live verte et les mesures de
classe C publiées ouvrent la **décision de financement** de Vincent (GO
canary, montant). Rien d'autre ne l'ouvre.

---

## 2quinquies · Approbation humaine des intentions augmentant le risque (R6 — normatif)

*Objet : conditionner toute action qui augmente le risque à une décision
humaine binaire, consommable une seule fois, liée exactement à une
intention et à une courte fenêtre — sans affaiblir le fail-closed, sans
retarder une action qui réduit le risque, sans toucher un octet de L1, L2
ou L3. Décision produit de Vincent (2026-09-10). Cette section instancie
la doctrine pour le canary (§2quater.2) et le driver (§2quater.3) ;
l'instanciation pour un micro-live S4 relève de MVP 3 et n'est pas écrite
ici. Métriques protégées (§1.0bis) : 7 ; la 6 est surveillée, un lot de
délai déclaré. Convention : « flat + BLOCK » = §2ter.2.6 entier
(§2quater.0). Les arbitrages A1 à A6 et les ajouts N1 à N9 ont été tranchés par
Vincent le 2026-09-10, après verdict indépendant GO pour ratification.*

### 2quinquies.1 Doctrine, testable

1. **Aucune intention non reduce-only ne part sans une fiche proposée,
   approuvée, publiée et consommée**, dans cet ordre. `proposée`, la
   décision et `consommée` sont **durables** avant l'étape suivante ;
   `publiée` est la **preuve** de la durabilité de la décision, non une
   étape à rendre durable elle-même (§2quinquies.5.2). *Testable* : sous
   panne injectée à chaque écriture, aucun `target` non reduce-only
   n'apparaît dans le journal L1 sans ligne `consommée` durable qui le
   précède, et aucune `consommée` sans `approuvée` et `publiée` lisibles.
2. **Décision binaire** : approuver ou refuser. Aucune modification
   discrétionnaire : tout champ changé rend un autre hash, donc une autre
   intention, et invalide la précédente.
3. **Silence, erreur ou expiration = aucun ordre.** Registre absent,
   illisible, tronqué, hash divergent, fenêtre close, identité inconnue,
   publication absente : chacun rend « aucun ordre » **tant que la
   consommation n'a pas eu lieu**. Après `target`, le sort de l'ordre est
   celui de L1 et l'expiration ne s'applique plus (§2quinquies.5.4) : ce
   chemin est prévu, pas exclu. *Testable* : chaque condition altérée une
   à une **avant consommation** → zéro `target`.
4. **Une consommation par intention**, jamais rejouée, y compris après un
   redémarrage.
5. **Aucune approbation pour une action qui réduit le risque**
   (§2quinquies.6), et **aucune approbation ne résout un inconnu** : un
   état `UNKNOWN` / INDÉTERMINÉ ne se lève que par un fait d'exchange
   (§2ter.2.5, inchangé).
6. **Tout est conservé** : propositions, décisions, publications,
   expirations, consommations, issues, dans des registres append-only
   hors de l'arbre git, comme le journal L1.

### 2quinquies.2 La fiche d'intention

Un objet JSON à champs fermés — liste blanche exacte, tout champ hors
liste est un refus — et hash canonique sha256 hors champ `hash`. Le champ
« perte maximale » **n'existe pas** dans le schéma.

| Champ | Canary | Driver |
|---|---|---|
| réseau, compte | `mainnet` explicite ou `testnet` ; adresse publique | idem |
| actif, sens | BTC, LONG seul | BTC, LONG ou SHORT |
| type d'ordre, prix | **ordre limite IOC au prix absolu** = prix de marque lu et daté à la proposition × (1 + 0,5 %) à l'achat, × (1 − 0,5 %) à la vente, **rendu représentable avant affichage et hash** par la règle officielle de précision — au plus cinq chiffres significatifs, au plus `6 − szDecimals` décimales, un entier toujours admis (classe A, lue le 2026-09-10) — **arrondi vers le bas à l'achat, vers le haut à la vente**, de sorte que le prix envoyé reste dans la borne ; règle déterministe, appliquée une fois à la proposition, jamais modifiée après approbation ; ce prix représentable est celui de la fiche, du hash et de l'ordre | idem, règle d'entrée de §2quater.3.2, rendue représentable de la même façon |
| validité | `not_before`, `not_after` en UTC `Z` ; durée `W` fixée par le plan (A4, ratifié 2026-09-10 : dix minutes) | idem ; `not_after` ≤ instant de la décision suivante |
| taille | **quantité demandée**, exacte, du plan — la seule borne que le type d'ordre tient dans les deux sens : la **quantité exécutée** lui est inférieure ou égale, un IOC pouvant se remplir en partie (P7). **Notionnel à remplissage complet** = quantité demandée × prix limite, daté, **estimation affichée**. Ce que la limite borne est le **prix unitaire** : à l'achat, prix moyen ≤ limite, donc **notionnel réalisé ≤ quantité demandée × limite**, plafond tenu même en remplissage partiel ; à la vente, prix moyen ≥ limite, donc **notionnel réalisé ≥ quantité exécutée × limite** — plancher **à quantité exécutée donnée** seulement, jamais rapporté à la quantité demandée. Le notionnel réalisé est Σ (prix × taille) des fills par `oid` | notionnel minimal praticable, quantité demandée exacte ; mêmes portées selon le sens |
| risque jusqu'au stop | \|prix limite − stop\| × quantité demandée + frais estimés : **estimation à remplissage complet et au prix limite**, avec la mention « au déclenchement, prix de fill non garanti » ; le stop réel se dimensionne sur la **position relue** (P7), donc sur la quantité exécutée ; pour une vente, une exécution meilleure que la limite rend le risque par unité proportionnellement plus grand | idem |
| capital financé exposé | `B_canary` déposé, ≤ 50 $ | `B_acc`, ≤ 50 $ |
| risque résiduel non borné | LONG à L = 1 : borné par le notionnel, hors résiduel exchange (§2bis.1.2) | SHORT : `NON BORNÉ` ; LONG : comme le canary |
| stop | règle déclarée par le plan (A3, ratifié 2026-09-10 : 2 % du prix exécuté, dimensionné sur la position relue) | prix d'entrée × 0,98 ou × 1,02, dimensionné sur la position relue |
| objectif | `AUCUN OBJECTIF FIXE` | `AUCUN OBJECTIF FIXE` ; sortie au croisement opposé |
| rendement / risque attendu | `NON DÉFINI` | `NON DÉFINI` |
| frais, financement | 2 × taker au barème daté ; funding au taux lu, daté ; durée < 24 h | idem ; durée `NON DÉFINIE`, funding donné par heure, jamais en total |
| exposition totale après exécution | **estimation** = notionnel à remplissage complet ; la valeur réelle est le notionnel réalisé, ≤ l'estimation à l'achat, et à la vente ≥ quantité exécutée × limite sans autre borne que la quantité demandée et le marché ; aucune autre position sur le compte, vérifié par lecture datée à la proposition | idem |
| raison | étape du plan | croisement : `d_{t−1}`, `d_t`, horodatages des bougies closes |
| identifiant, hash, `cloid` | `canary-<run>` + séquence ; hash ; `cloid` dérivé de l'identifiant par `client_id` | `driver-ema-v1` + run + séquence ; idem |

Le `cloid` de l'ordre dérive de l'identifiant d'intention : un `target`
dans L1 sans ligne `consommée` correspondante est un incident détectable,
et le `cloid` reste dérivable sans le journal pour `orderStatus(cloid)`.

### 2quinquies.3 Ce que l'approbation lie

Réseau ; adresse publique du compte ; `strategy_id`, version, hash du plan
ou de `DRIVER.json` ; instrument ; sens ; type d'ordre ; prix limite
absolu représentable ; **quantité demandée** exacte — la seule borne de
taille tenue dans les deux sens — et notionnel à remplissage complet,
daté, dont la portée est celle de §2quinquies.2 : plafond du notionnel
réalisé à l'achat, plancher à quantité exécutée donnée à la vente,
jamais un plafond du notionnel réalisé d'une vente ; règle du stop ;
identifiant d'intention ; hash d'intention ; nonce de la décision ;
`not_before`, `not_after` ; `attempts_max = 1` ; mode ; origine de
l'approbateur, `telegram:<id>` ou `policy:<hash>` ; identifiant Telegram
admis. Le digest des modules reste lié au GO de run (§2quater.2.4), pas à
chaque approbation. Le canal qui porte la fiche n'a **aucune autorité** :
seuls les registres en ont.

### 2quinquies.4 Machine d'état, unicité, budgets

`proposée → en_attente → approuvée | refusée | expirée | invalidée →
publiée → consommée → issue`.

- **Unicité** : une seule intention non terminale par `(strategy_id,
  coin)` ; une nouvelle proposition invalide la précédente.
- **Décision** écrite par le récepteur seul (§2quinquies.8) ;
  **publication** par le récepteur seul, après durabilité (§2quinquies.5) ;
  **consommation** et **issue** par le runner seul.
- **Consommation** : le runner relit la ligne `proposée`, recalcule le
  hash, exige `approuvée` **et** `publiée` concordantes, vérifie
  `not_before ≤ now ≤ not_after`, position nulle et aucun `cloid` du run
  parmi les ordres ouverts, puis écrit `consommée` durablement avec
  l'**ancrage du journal L1** — nombre de lignes et empreinte du préfixe à
  cet instant — puis fait le **dernier contrôle local** de fenêtre et
  appelle `Executor.open_position`. Hors fenêtre à ce dernier contrôle :
  aucun appel L1, aucun `target`, et le runner écrit l'**issue locale**
  `non_envoyée`, raison « fenêtre close », avec les quatre conditions de
  §2quinquies.5.4 ; **la consommation n'est pas effacée et compte dans le
  budget du run** (N5).
- **Envoi** : `target` durable, puis le port propre au runner pose
  `expires_after = not_after` sur le signataire partagé, envoie l'ordre
  limite IOC au prix de la fiche, remet `expires_after` à `None` dans un
  `finally`, rend `read_order_answer`. Le port **ne refuse jamais pour une
  raison de fenêtre** : un refus après `target` orphelinerait une
  intention que L2 ne peut pas réconcilier (§2quinquies.5.4).
- **Issue** : le runner écrit la fin de l'intention consommée, de deux
  natures et jamais confondues : une **issue d'exchange**, recopie de
  l'état L1 du `cloid` — `ack`, `closed rejected`, `undetermined` — ou
  une **issue locale** — `non_envoyée`, avec la raison et les quatre
  conditions de §2quinquies.5.4 chacune notée tenue, ou `indéterminée`
  quand l'une d'elles ne tient pas. Une issue locale n'est jamais
  assimilée à un refus d'exchange.
- **Fins locales, toutes conservées.** Chaque transition a son écrivain,
  sa représentation durable ou sa dérivation reproductible, et sa preuve :

| Transition | Écrivain | Représentation | Preuve |
|---|---|---|---|
| `proposée` | runner | ligne dans `intentions.jsonl`, chaînée | chaîne intacte |
| `approuvée` / `refusée` | récepteur | ligne dans `decisions.jsonl`, chaînée | ligne `publiée` (§2quinquies.5.2) |
| `expirée`, raison `fenêtre` — avant décision, ou approuvée non consommée | dérivée | `proposée` sans `consommée`, et `not_after` dépassé ; le runner écrit une ligne `expirée` (raison `fenêtre`) qui **constate** le fait, ne le crée pas | dérivation reproductible par tout lecteur des deux fichiers, sur les seuls horodatages des lignes |
| `expirée`, raison `restart` — non consommée à un redémarrage | dérivée | `proposée` sans `consommée` à l'instant du redémarrage, **que `not_after` soit dépassé ou non** : la règle de reprise expire immédiatement toute intention non consommée ; le runner écrit `expirée` (raison `restart`) en référençant la ligne `block` « reprise après arrêt » que `Safety.recover` écrit dans le journal L1 au redémarrage | dérivation reproductible : une intention `proposée` avant cette ligne `block` et sans `consommée` avant elle est expirée par la reprise ; la fenêtre n'est pas affirmée close, elle est rendue sans objet |
| `invalidée` | runner | ligne `invalidée` (raison : nouvelle proposition sur la même clé), écrite **avant** la nouvelle `proposée` ; admise seulement pour `proposée` ou `approuvée` non consommée | test : une proposition sur une clé portant une intention `consommée` sans `issue` est **refusée**, la consommation reste, la garde L1 « ordre en vol sur ce coin » refuse en défense en profondeur |
| `consommée` | runner | ligne avec l'ancrage du journal L1 | campagne de pannes : aucun `target` sans elle |
| `issue` d'exchange | runner | ligne recopiant L1 | égalité avec le journal L1 |
| `issue` locale `non_envoyée` | runner | ligne avec raison et les quatre conditions notées | les quatre conditions de §2quinquies.5.4, chacune vérifiable sur les fichiers |
| `issue` locale `indéterminée` | runner | ligne avec la condition qui ne tient pas | l'état INDÉTERMINÉ de L1/L2, BLOCK maintenu |

  Une intention `consommée` sans `issue` est **en vol** et non terminale ;
  rien ne l'efface, rien ne la remplace. Une ligne `expirée` ou
  `invalidée` écrite pour une intention `consommée` est un défaut de
  fichier : le lecteur le déclare incohérent, aucune consommation ne suit.
- **Budgets** : « au plus deux intentions d'ouverture par run »
  (§2quater.2.2) compte les intentions **consommées** ; le plafond de
  propositions par run est un paramètre du plan ; aucun budget ne se
  réinitialise dans un run, aucun ne se reporte sur le suivant.
- **Reprise** : `en_attente` et `approuvée` non consommées → `expirée
  (restart)`, jamais envoyées plus tard ; `consommée` → §2quinquies.5.4.

### 2quinquies.5 Registres, durabilité, publication, modèle de panne

1. **Deux fichiers, un écrivain chacun**, hors de l'arbre git :
   `intentions.jsonl` (runner : `proposée`, `invalidée`, `expirée`,
   `consommée`, `issue`) et
   `decisions.jsonl` (récepteur : `approuvée`, `refusée`, `publiée`).
   Chaque fichier a sa chaîne `seq` / `prev_sha256` / `sha`, tenue par son
   seul écrivain, qui prend un **verrou exclusif** sur son fichier pour la
   durée du processus ; une seconde instance ne démarre pas. L'autre
   processus n'ouvre le fichier qu'en lecture. Aucun marqueur : la ligne
   durable est l'unique fait. Toute écriture passe par `write_durably`
   de L1.
2. **Publication, seule preuve de durabilité pour un lecteur.** Après
   `flush`, une ligne est lisible par un autre processus avant d'être
   durable ; le verrou ne publie rien. Le récepteur écrit donc, pour
   chaque décision, une ligne `publiée` (identifiant, nonce, empreinte de
   la ligne de décision) par **une seule procédure de publication, la
   même au chemin nominal et à la reprise** : *(a)* `fsync` du fichier
   `decisions.jsonl` par son propre descripteur ; *(b)* synchronisation
   du répertoire ; *(c)* `write_durably` de la ligne `publiée`. Voir
   `publiée` implique que *(a)* et *(b)* ont rendu la main, donc que la
   décision est durable ; que `publiée` soit elle-même durable est sans
   effet sur la sûreté. Un `fsync` qui lève empêche *(c)* ; un `fsync`
   suspendu la retarde ; le runner attend, et l'intention expire. **À la
   reprise du récepteur**, une décision relue sans `publiée` — visible
   depuis le cache après un `fsync` interrompu ou en échec, système
   resté debout — n'est **jamais** republiée sur simple relecture : elle
   passe par la même procédure *(a)–(c)*, création du fichier comprise,
   et seulement si elle est encore dans sa fenêtre ; sinon elle expire.
   Le récepteur ne réécrit jamais une décision. **Deux synchronisations
   à ne pas confondre** : celles qui **précèdent** la publication, *(a)* et
   *(b)*, portent la garantie ; celle de la ligne `publiée` elle-même,
   dans *(c)*, n'en porte aucune. *Testable, deux processus* : `fsync`
   **préalable** *(a)* ou *(b)* bloqué ou levant → `approuvée` visible,
   aucune `publiée`, aucune `consommée`, aucun `target` ; `fsync` **de la
   ligne `publiée`** bloqué ou levant **après** que cette ligne est visible
   et complète → consommation **admise**, parce que la décision est
   durable — c'est la garantie choisie ; le récepteur se déclare alors
   brisé et n'écrit plus, ce qui n'affecte aucune consommation ; arrêt du
   récepteur après une décision visible non durable, redémarrage, `fsync`
   de reprise levant → aucune publication ; `publiée` d'empreinte
   discordante → aucune consommation. En défense en profondeur, déclarée
   et non exigée, le runner peut `fsync`er son propre descripteur de
   lecture avant de consommer : propriété du système d'exploitation cible,
   établie par un test d'effet sur cette machine, jamais substituée à la
   ligne `publiée`.
3. **Modèle de panne, et la portée de ce qui est prouvé.** Les propriétés
   « ligne tronquée ⇒ écriture jamais rendue ⇒ étape suivante jamais
   commencée » et « aucun `target` sans `consommée` durable » valent sous
   le **modèle fail-stop** — processus ou système arrêté net, stockage
   honorant `fsync` — et s'établissent par la campagne de pannes de #407
   P1 étendue à chaque écriture des registres. Elles **ne valent pas**
   hors de ce modèle : corruption après coup, système de fichiers perdant
   ou réordonnant des données `fsync`ées, édition manuelle, restauration.
   Le lecteur ne distingue pas les deux modèles ; hors du premier, toute
   fin tronquée ou chaîne rompue est **INDÉTERMINÉE** et suit le point 4.
4. **Preuve de non-envoi, et sa négation.** Pour une intention
   `consommée`, « aucun envoi » n'est établi que si **les quatre**
   tiennent : le journal L1 existe au chemin déclaré et se lit
   entièrement sans refus ; aucune fin tronquée (`quarantine_torn_tail`
   rend `None`) ; le journal prolonge l'ancrage de la ligne `consommée` —
   même empreinte de préfixe sur le même nombre de lignes ; aucune ligne
   `target` ne porte le `cloid` de l'intention. Sinon **INDÉTERMINÉ** :
   coupe-circuit armé, `orderStatus(cloid)` sur le `cloid` dérivable,
   `unknownOid` jamais converti (§2ter.2.4), BLOCK maintenu, escalade
   Vincent qui peut ordonner flat + BLOCK et rien d'autre. Un `target`
   sans accusé est la frontière F1 de §2quater.2.8 : réconcilié par `oid`
   si l'exchange rend un statut, sinon INDÉTERMINÉ jusqu'au budget de
   sondage, puis BLOCK terminal tranché par Vincent — **jamais « jamais
   arrivé »**. Une action rejetée par l'exchange pour `expiresAfter`
   périmé rend une enveloppe dont la forme n'est pas documentée : `UNKNOWN`
   dans L1 jusqu'à la mesure de classe C de §2quater.6 L4b.

### 2quinquies.6 Exemption par propriété, jamais par verbe

Une action est exemptée d'approbation si, et seulement si, elle **ne peut
ni augmenter l'exposition ni retirer une protection établie**. Par
construction : une sortie reduce-only dimensionnée sur la position relue ;
la pose d'un stop reduce-only sur une position sans stop vivant ; le
remplacement d'un stop dans l'ordre gelé « poser, accusé accepté, puis
annuler l'ancien » ; la neutralisation d'un ordre non reduce-only ; le
protocole §2ter.2.6 entier ; la récupération au redémarrage
(`Safety.recover`) ; la première jambe d'un retournement. L'annulation
d'un stop vivant hors des deux cas prévus **augmente le risque** : elle
n'est ni approuvable ni exemptée, elle **n'existe pas** dans le runner.
*Testable* : liste blanche exacte des méthodes de `Safety` et
d'`Executor` que le runner appelle ; aucune annulation reçue par le
signataire pour un `cloid` de stop sans accusé accepté d'un stop
remplaçant, hors ligne `block` antérieure ; le prédicat `is_a_stop` du
noyau est le seul qui décide.

### 2quinquies.7 Intervention, approbateur, testnet

**Intervention** : toute action opérateur autre qu'approuver ou refuser
une fiche ; tout ordre manuel ; tout `unblock` hors le GO du run. Deux
sortes d'actions de sûreté, à ne pas confondre : les **actions de sûreté
automatiques** — stop posé par la machine, `Safety.watch`, flat + BLOCK
déclenché par un kill, `Safety.recover` — ne sont **jamais** des
interventions ; un **secours humain de sûreté** — flat + BLOCK ordonné par
Vincent (§2ter.2.5), désarmement, mise à plat lancée à la main — **n'est
jamais retardé ni soumis à approbation**, et **compte** : c'est une
intervention pour le gate « 7 jours » et un incident journalisé pour D6.
Une période qui a exigé un secours humain n'est pas déclarée autonome. Le
gate « 7 jours sans intervention » de §2quater.3.5 se lit avec cette
définition. **Approbateur** : en `live`,
Vincent seul, origine `telegram:<id>` ; en `paper` et `testnet`, une
**politique scriptée pré-enregistrée** `policy:<hash>` est admise —
approuve, refuse et laisse expirer selon une règle déterministe — et
Vincent exerce en plus le chemin humain : au moins trois approbations, un
refus, un silence, un clic tardif, un double clic. `policy` en `live` est
un **refus structurel**, testé comme l'injection synthétique sur mainnet.

### 2quinquies.8 Frontière de confiance : le récepteur Telegram

1. **Ce qui existe** : l'envoi (`notify/telegram.py`), utilisé depuis le
   VPS et depuis GitHub Actions ; deux bots dont les jetons transitent par
   les secrets GitHub (`envsync.yml`). **Aucun code ne reçoit.**
2. **Le récepteur** : processus systemd utilisateur sur le VPS, sur le
   modèle de `deploy/hlflow.service`, en long polling `getUpdates`, sans
   port ouvert ni webhook, indépendant de GitHub Actions. Il ne connaît
   que `decisions.jsonl`, la lecture d'`intentions.jsonl` et le jeton du
   bot. Il n'importe ni L1, ni L2, ni le runner, ni le SDK, ni `wiring`.
   **Précision « primitives durables seules » (révision R8)** : « n'importer
   ni L1 » s'entend des modules d'ordre, de transport Hyperliquid, du
   runner, du SDK, de la sûreté d'exécution et du câblage. Le récepteur
   réutilise, directement ou par les registres livrés, les primitives
   communes d'écriture durable que §2quinquies.5.1 exige, et n'en tient
   aucune copie — ni de `write_durably`, ni de la synchronisation du
   répertoire, ni d'aucune autre primitive de durabilité.
3. **Un clic est accepté si, et seulement si, dans cet ordre** : *(i)*
   `callback_query.from.id` est l'unique identifiant Telegram admis, fixé
   dans la configuration hashée du run et repris dans l'ensemble lié du
   GO ; *(ii)* `message.chat.id` est le chat privé attendu ; *(iii)* la
   `callback_data` porte le nonce d'une intention dont la ligne `proposée`
   existe et dont aucune ligne terminale n'existe ; *(iv)* le `message_id`
   est celui enregistré à la proposition ; *(v)* `not_before ≤ now ≤
   not_after` ; *(vi)* pour une approbation, le second appui « Confirmer »
   est arrivé sur le même nonce et le même `from.id` (A5, ratifié 2026-09-10).
   Alors seulement : ligne de décision durable, publication
   (§2quinquies.5.2), `answerCallbackQuery`, édition du message. Tout
   échec → réponse explicative, **aucune ligne**.
4. **Parcours** : notification → fiche complète dans le message, réseau et
   compte en première ligne, expiration en seconde → boutons `Approuver` /
   `Refuser` → confirmation par édition du message → statut réel de
   l'ordre après l'issue L1 → clôture avec P&L net et frais lus. Aucune
   page web : aucun besoin essentiel ne sort de Telegram.
5. **Clics tardifs, doublons, messages anciens, indisponibilités** :
   chacun rend une réponse et aucune ligne ; Telegram, récepteur ou runner
   indisponible → expiration → aucun ordre.
6. **Limites de confiance, chacune acceptée nommément par Vincent le
   2026-09-10 pour le MVP (A6-1, A6-2, A6-3), sous compte dédié et
   plafond `B_acc ≤ 50 $` — ce plafond restant le capital financé, jamais
   une garantie de perte totale, sans autoriser une augmentation future de
   capital** :
   *(A6-1)* un jeton de bot détenu ailleurs permet `editMessageText`,
   donc une fiche affichée altérée ; un consentement peut être obtenu
   sous un affichage trompeur ; l'effet technique est borné à une
   intention conforme au plan — ce qui **ne protège pas le
   consentement** ; atténuation sans nouveau système d'authentification :
   à l'appui « Confirmer », une alerte `answerCallbackQuery` dont le texte
   vient du registre, seconde lecture d'origine différente, pas une
   preuve ; le bot dédié (A1, ratifié 2026-09-10) réduit l'exposition du jeton
   sans rendre le scénario impossible ; *(A6-2)* un téléphone déverrouillé
   volé approuve comme Vincent ; *(A6-3)* un VPS compromis contourne
   l'approbation comme il contourne le coupe-circuit. Un retrait ultérieur de
   l'acceptation A6-1 imposerait une mesure hors Telegram, à concevoir alors.

### 2quinquies.9 Mesure

Trois registres append-only, distincts, `exploratory: true`, sans ligne
dans `REGISTRY.jsonl`, `LOOKS.jsonl` ni `MACHINE-FACTS.jsonl`, hors
métrique 1 : **A** intentions proposées, transitions, origine, latence,
heure du jour ; **B** résultat **modélisé** de chaque intention de A,
quelle que soit sa décision — `B0` à l'instant de la décision du driver,
`B1` à l'instant de la consommation sur la marque lue et journalisée —
au modèle `pessimistic` de V5.2 partie 8, jamais réalisé, jamais
additionné à C ; **C** trades exécutés, fills, frais, funding, P&L net,
`R_réalisé`, par `oid`. `B1 − B0` = délai de décision ; `C − B1` =
exécution ; `C − B0` = écart total ; composante non datée = `NON
DÉFINI`. Pour le canary, B est `NON DÉFINI` par construction. Schéma fixé
dans `DRIVER.json` hashé avant le premier paper ; diagnostic MVP 1,
**jamais un préalable au premier fill**. **Clause** : la comparaison
entre propositions et approbations mesure une **politique conjointe
stratégie + humain**, confondue par la disponibilité de Vincent, par ce
qu'il voit du marché et par la latence ; elle ne constitue pas une preuve
causale d'amélioration de l'edge ; **aucun edge n'est établi ni
revendiqué** pour le driver (§2quater.1.2) ; les performances des
intentions approuvées et refusées ne démontrent pas causalement la valeur
du filtre humain, dans un sens ni dans l'autre ; ces diagnostics ne
servent ni à garder ni à retirer l'approbation humaine — toute
revendication de ce type serait une hypothèse V2 ordinaire, sous MVP 3.

### 2quinquies.10 Ce que R6 ne change pas

*Énoncé de **R6** sur R6, conservé tel quel. R7 révise §2ter.5 — voir le
bloc R7 du préambule ; §2quinquies n'est pas touché.*

§2 à §6, §2bis, §2ter.1–2ter.6, §5bis, §2quater.1, §2quater.2.3,
§2quater.2.6, §2quater.2.8, les invariants, `ROADMAP-V5.2`, son annexe
G.2, la Stratégie Positionnement, son protocole et son shadow. Aucun
fichier de L1, L2 ou L3 ; le port du runner est un module neuf, sur le
précédent de l'unité B1. Le plafond `B_acc ≤ 50 $`, la fenêtre non
protégée reconnue entre le fill et l'accusé du stop, « `UNKNOWN` n'est
jamais `FLAT` », et l'interdiction pour un humain de créer un fait
d'exchange sont repris tels quels.

---

## 3 · Gates génériques

Tout gate de la machine a la même forme, sans exception :

1. **Pré-enregistré** : condition numérique + données admissibles + action
   PASS + action KILL, hashés AVANT que la donnée qui le tranche existe ou
   soit lue.
2. **Binaire ou terminal** : PASS, KILL, ou (uniquement aux regards
   terminaux) INDÉTERMINÉ DÉFINITIF. Jamais de « on prolonge pour voir ».
3. **Obligatoire dès sa condition atteinte** — jamais optionnel (leçon
   E1 : les regards « autorisés » deviennent des regards pris).
4. **Asymétrie des données** : l'historique brûlé peut tuer (S2), seul le
   post-T0 peut promouvoir (S4/S5). Aucun gate ne viole cette flèche.
5. **Témoins partout** : aucun gate de promotion sans témoins calculés sur la
   même fenêtre, même univers, mêmes coûts, marge explicite, égalité = non
   battu.
6. **Correction séquentielle fondée sur le plan (R1)** : toute revendication
   confirmatoire est testée à un **unique point de promotion pré-enregistré
   par candidat**, au niveau `α/M` (M = candidats entrés dans le stage à
   capital depuis l'origine, compté à la date du regard, journalisé). Les
   regards intermédiaires ne peuvent que tuer ou continuer. La correction ne
   dépend JAMAIS du nombre de regards effectivement pris — un candidat sorti
   tôt paie la même borne que le plan complet l'exigeait.
7. **Invariant 10/19** : un gate ne se modifie jamais pour être franchi ;
   toute révision = nouvelle version hashée qui invalide l'antérieur.

Les seuils par défaut (marges 0,05/0,10, ×2 coûts, 25 % DD, N=20k, etc.)
sont des **gabarits** : chaque candidat les instancie à T0 — il peut les
durcir librement, tout assouplissement exige une justification écrite dans la
prereg (visible en revue), jamais un ajustement silencieux.

---

## 4 · Registry / Control Tower

**Deux fichiers, un principe : le JSONL est la vérité, le MD est une vue.**

### 4.1 `docs/machine/REGISTRY.jsonl` — append-only, une ligne par transition

```json
{
  "ts": "2026-09-01T07:00:00Z",
  "program": "M1",
  "candidate": "M1-C1",
  "stage": "S_SHADOW",             // état ATTEINT par cette transition
  "event": "stage_enter",           // stage_enter | look | kill | block | note
  "commit": "719407c",
  "sha_bundle": "3d029f3e7bdb1fcc",
  "capital_engaged_usd": 0,
  "capital_max_loss_usd": 0,
  "outcomes": "sealed",             // sealed | visible
  "next_gate": "regard 1: N>=40 & T>=8 sem — hi90(SR)<0 tue, GO si SR>=0.5 & lb90>-0.5 & temoins & validite",
  "next_gate_earliest": "2026-10-27",
  "status": "SHADOW",
  "owner_action": null              // null | "vincent: GO micro-live" | "chatgpt: revue X"
}
```

Protégé comme les autres registres : append-only, testé
(`tests/test_machine_registry.py`, à créer), et le prereg-reader étendu aux
kinds `program_open`, `stress_readout`, `machine_v2_freeze`.

### 4.2 `docs/machine/CONTROL-TOWER.md` — la vue, régénérée depuis le JSONL

Une table, une ligne par candidat vivant + les morts de l'année :

| Programme | Candidat | Stage | Hash | Capital (max loss) | Outcomes | Prochain gate (au plus tôt) | Statut | Action owner |
|---|---|---|---|---|---|---|---|---|
| M1 | M1-C1 | S-SHADOW *(protocole propre, grandfathered)* | `3d029f3e` | 0 $ (0 $) | scellés | regard 1 : N≥40 & T≥8 sem (~2026-10-27) | SHADOW | — |

Plus trois compteurs machine, toujours affichés (l'anti-multiple-testing
rendu **visible**) :

- **candidats gelés depuis l'origine** (dénominateur de sélection, cité
  obligatoirement dans tout dossier de scale) **et M = candidats entrés en
  S4** — M n'est plus documentaire : c'est un **input de gate** (S4.10) ;
- **capital total engagé / perte max agrégée** vs enveloppe (§5), et le
  **taux de kill par stage** (santé machine : un S2 qui tue tout est aussi
  malade qu'un S2 qui ne tue rien) ;
- **fenêtres brûlées** → pointeur `docs/machine/DATA-EPOCHS.md` (la carte
  brûlé / scellé / forward, mise à jour à chaque T0 et chaque regard) ;
- **les cinq métriques primaires (§1.0bis)** — R net réel,
  time-to-first-real-risk, time-to-economic-verdict, R improvement velocity,
  capital maximal perdable par verdict — la première ligne qu'on lit, parce
  que c'est la machine qu'on pilote, pas ses filtres.

`PILOTAGE.md` pointe vers la Control Tower ; il reste le « où/pourquoi/
ensuite/qui » narratif, la tour est l'état exhaustif.

---

## 5 · Budget de parallélisme proposé

| Ressource | Plafond | Justification |
|---|---|---|
| Programmes ouverts (S0 passé, non clos) | **3** (M1 en occupe un) | assez pour pipeline plein, pas assez pour mitrailler |
| Explorations S1 simultanées | **2**, mécanismes disjoints | l'effort et la contamination-chercheur se concentrent ici |
| **Gels de candidats** (throttle machine) | **≤ 2 / mois glissant** — nouvelles hypothèses et nouveaux candidats de recherche ; **une ré-instanciation legacy conforme à §5bis n'y compte pas** (elle compte partout ailleurs) | le frein anti-multiple-testing principal : on ne peut pas industrialiser ce qu'on ne peut pas geler |
| Shadows S3 concurrents | 3 | coût VPS marginal, surface d'incident bornée |
| Micro-lives S4 concurrents | **2**, jamais 2 du même programme | indépendance des paris ; 2 candidats du même mécanisme = preuve corrélée déguisée en réplication |
| **Perte max agrégée S4+** | **500 $** (2 × `B0`, `B0 ≤ 250 $` chacun — §2bis) tant que la machine n'a pas de champion ; revu par Vincent au premier passage S5 | la seule enveloppe que Vincent doit garder en tête |
| **Expositions d'acceptation** (R5, §2quater) | **un seul compte d'acceptation**, **`B_acc ≤ 50 $` — plafond normatif** (arbitrage Vincent, §2quater.4), jamais augmenté, **compté dans les 500 $** tant qu'il est déposé (`B_acc + Σ B0 ≤ 500 $`) et dans la métrique 7 toujours ; jamais un candidat, jamais dans `M`, le throttle ni le dénominateur | prouver l'exécution sans attendre un candidat, sans jamais pouvoir la faire passer pour une preuve |
| Ouverture Holdout-2 | 1 fois, jamais par défaut, prereg avant | réserve stratégique |

Le parallélisme est **sans partage d'état** : chaque candidat a son T0, son
dossier, ses gates instanciés ; le seul couplage autorisé est le harnais
(read-only, versionné) et les compteurs machine (append-only).

### 5bis · Migration legacy — règle générale (R3, décision Vincent après revue ChatGPT)

*Objet : corriger une erreur de classification du throttle §5, pas créer
une exception pour obtenir un résultat plus vite. Le throttle est un frein
anti-multiple-testing sur les **hypothèses** ; ré-instancier sous V2 une
règle déjà gelée, à l'identique, n'ajoute ni hypothèse ni degré de liberté
— elle est déjà comptée. Rien ici n'est nominatif.*

**Éligibilité — ensemble fermé au gel.** Est *legacy* un candidat dont le
T0 est antérieur au commit d'adoption de Machine V2 (`1fe00b3`,
2026-09-01), **vivant** sous son protocole propre (aucun verdict KILL /
INDÉTERMINÉ) **et n'ayant journalisé aucun regard forward**
(`docs/v5/LOOKS.jsonl`). Aucun candidat futur ne peut être legacy : geler
hors V2 pour migrer ensuite est impossible par construction. Au gel de R3,
l'ensemble éligible est exactement **{M1-C1}** ; H1, H2 et H-R1 sont tués
— les ré-instancier serait la redite d'une hypothèse tuée sans information
nouvelle (S0.6) et rouvrirait Exp1/Exp2, clos.

**Un candidat legacy peut être ré-instancié UNE SEULE FOIS sous V2 sans
consommer le quota mensuel de nouveaux gels si, cumulativement :**

1. règles de trading **strictement identiques** ;
2. paramètres **strictement identiques** ;
3. features et signes attendus **identiques** ; témoins identiques ; sizing
   par position identique — seuls le capital `C_micro`, l'instanciation des
   gates S2/S3/S4 et la version de protocole sont nouveaux (c'est ce qui
   rend le `sha_bundle` différent, §1.1, pour une règle au hash identique :
   les deux hashs sont journalisés) ;
4. **aucune exploration ni optimisation supplémentaire** — S1 est déclaré
   consommé par référence au registre d'essais legacy, jamais rejoué ;
5. **aucun outcome post-gel lu ou utilisé** pour décider ou modifier la
   migration — condition testable : zéro regard journalisé pour le legacy à
   la date du nouveau T0 ; son premier regard clôt l'éligibilité ;
6. **nouveau T0 obligatoire** (commit de gel du bundle V2) ;
7. **aucun forward antérieur au nouveau T0** n'est utilisable pour
   promouvoir ; la fenêtre `[T0 legacy, T0 nouveau)` est déclarée
   **interdite** au candidat migré dans `DATA-EPOCHS.md` (c'est le forward
   scellé du legacy — y lire un outcome serait un regard volé) ; le
   crash-test S2 ne lit que les fenêtres brûlées par l'exploration legacy ;
8. **filiation `derived_from` obligatoire et auditable** : ligne prereg et
   ligne registre portent le nom et le `sha_bundle` du legacy, le hash de
   règle commun, et le commit épinglé du code de règle ;
9. la migration **compte comme tentative supplémentaire du programme**
   (2ᵉ gel du budget S1 — ≤ 2, §S2.10 : un KILL au crash-test tue le
   **programme**) **et dans les compteurs globaux de sélection** (candidats
   gelés depuis l'origine, M à l'entrée en S4) — partout sauf le throttle ;
10. **aucune troisième ré-instanciation** ; tout candidat dérivé d'un
    candidat migré (correction d'infra changeant la sémantique, §1.2.4)
    est un candidat V2 **ordinaire** : throttle plein ;
11. **jamais deux expositions live simultanées du même programme** (§5) :
    tant que le candidat migré est en S4/S5, le gate GO du legacy ne peut
    ouvrir aucun capital — le legacy continue intact (regards calculés,
    publiés, journalisés), sa décision économique est absorbée ;
12. **aucune décision ne traverse les deux voies** : un KILL du migré
    n'arrête pas le legacy, une réfutation du legacy n'arrête pas le migré
    (ses propres kills voient les mêmes trades). Seule circule de
    l'**information** : le rapport de stress S2 figure dans tout dossier de
    GO du legacy — information, jamais gate (même principe que le
    champion-comparateur, §S5.5).

**Portée exacte vis-à-vis de §1.2.2 (revue ChatGPT, R3).** Un regard pris
par la voie legacy après le nouveau T0 ne retire pas au candidat migré,
**déjà gelé**, le droit d'utiliser **son propre post-T0** selon **ses gates
pré-enregistrés** — et rien de plus :

- la fenêtre lue par la voie legacy est et reste **brûlée machine-wide**
  pour toute nouvelle sélection : aucun futur candidat, aucune nouvelle
  recherche, aucun autre usage confirmatoire ne la retrouve « non brûlée » ;
- cette portée ne réinterprète pas §1.2.2 pour un autre candidat ni un
  autre cas : elle ne vaut que pour un candidat dont le T0 précède le
  regard, et seulement pour son propre forward ;
- les deux lectures (legacy et migré) sont déclarées **preuves corrélées**
  (§6.7), constat obligatoire au dossier de scale — jamais deux preuves
  indépendantes.

**Le throttle mensuel continue de s'appliquer intégralement à toute
nouvelle hypothèse et à tout nouveau candidat de recherche.**

---

## 6 · Principaux risques de contamination / overfit — et la parade

1. **Le chercheur unique.** Claude voit tous les outcomes exploratoires de
   tous les programmes ; sa « mémoire » contamine tout historique. *Parade
   structurelle : la confirmation est TOUJOURS strictement post-T0 — aucun
   candidat n'est jamais promu sur une fenêtre qu'un humain ou un modèle a
   déjà regardée.*
2. **Multiple-testing industriel par empilement de candidats.** 20 essais ×
   N programmes × gels répétés = un « survivant » garanti par hasard.
   *Parades : throttle ≤ 2 gels/mois (nouvelles hypothèses ; la migration
   legacy §5bis en est exclue mais compte dans M et le dénominateur) ; ≤ 2
   gels par budget S1 ; témoins
   battus avec marge à CHAQUE étage de promotion ; et depuis R1 le compteur
   a des dents — `α/M` au point de promotion (M = candidats entrés en S4).
   Limite déclarée : M sous-compte la sélection réelle (les essais S1 et mes
   pré-filtres mentaux n'y sont pas) — c'est exactement pourquoi S5 est
   déclaré pari borné, pas preuve classique.*
3. **Le stress qui devient une boucle d'optimisation.** Geler → stresser →
   « corriger » → regeler converge vers un candidat sur-ajusté à la batterie.
   *Parades : le stress ne peut que tuer ; un KILL S2 consomme un essai ; 2
   KILL S2 tuent le programme ; la batterie est figée par version de harnais,
   pas ajustable par candidat.*
4. **Le faux positif de survie au stress.** Survivre à S2 sur fenêtres
   brûlées sera lu comme une demi-preuve. *Parade : asymétrie écrite dans le
   gate générique 4 — S2 PASS n'apparaît jamais comme argument de promotion,
   seulement comme absence d'objection.*
5. **La fuite de performance en shadow.** Lire « juste une fois » le paper
   P&L du shadow transforme un test technique en regard non compté. *Parade :
   scellement mécanique (le collecteur n'écrit pas de métrique de
   performance en clair), et tout bris de scellé = regard journalisé dans
   LOOKS. Limite déclarée : le scellement est PROCÉDURAL, pas adversarial —
   le constructeur du collecteur est aussi le chercheur ; la garantie réelle
   est le journal append-only, le hash, et la revue externe, pas la
   cryptographie.*
6. **Le micro-live qu'on pilote à l'œil.** Le P&L réel est visible ; la
   tentation est d'agir entre les regards. *Parade : kills automatiques
   (DD/tracking) — tout le reste attend le regard ; toute action hors gate =
   incident, journalisé, et invalide la ligne de preuve du candidat.*
7. **La preuve corrélée entre challengers parallèles.** Deux candidats promus
   sur la même fenêtre live partagent le régime ; deux succès ≠ deux preuves.
   *Parades : jamais 2 micro-lives du même programme ; la revue de scale
   considère la corrélation des journaux (constat qualitatif obligatoire au
   dossier).*
8. **Le champion réoptimisé par la bande.** Un « fix d'infra », un « nouveau
   sizing », un « paramètre remis au goût du jour ». *Parades : identité par
   hash — tout changement sémantique = nouveau candidat en S2 ; le champion
   ne se défend qu'à l'allocation marginale, par la règle pré-enregistrée de
   S5.5, jamais par une retouche.*
9. **La règle 8 semaines re-généralisée en silence** (ou l'inverse : le
   shadow réduit à zéro). *Parade : les durées sont des gabarits instanciés
   et hashés à T0 — les changer après T0 est un invariant-10.*
10. **L'overkill S2** — le risque symétrique, assumé : la batterie tue sur
    fenêtres brûlées avec une puissance inconnue, et certains kills (K-S2e
    voisinage) peuvent exécuter des mécanismes légitimement régime-dépendants.
    L'erreur ne coûte que de l'opportunité, jamais du capital — mais une
    machine qui tue tout ne promeut jamais rien. *Parade : taux de kill par
    stage publié dans la Control Tower ; recalibrage de la batterie =
    amendement de harnais versionné, jamais rétroactif, jamais pour sauver
    un candidat déjà tué.*

---

## 7 · Changements au repo / process — exécutés au gel vs différés

**Exécutés au gel (ce commit et le suivant — documentaire uniquement) :**

1. **Ce document** devient `docs/MACHINE-V2.md`, hashé dans `FREEZE.json`,
   pré-enregistré (`machine-v2-freeze`, kind `protocol_freeze` existant —
   aucun changement de code requis pour le gel).
2. **`docs/machine/`** créé : `REGISTRY.jsonl` (seedé avec M1-C1,
   grandfathered sous son protocole propre), `CONTROL-TOWER.md` (vue),
   `DATA-EPOCHS.md` (carte brûlé/scellé/forward).
3. **`PILOTAGE.md`** : pointeur Control Tower.
   - **R3 (même jour)** : §1.0bis et §5bis ajoutés, nouveau sha256 dans `FREEZE.json`
     (`machine_v2` : R2 conservé comme `superseded`), ligne
     `machine-v2-r3-freeze` au registre. Documentaire uniquement — la
     numérotation §7.4–7.6 citée par le harnais est inchangée.
   - **R4 (2026-09-03)** : §2bis et §2ter ajoutés, §S4.6/§S4.8/§5 alignés
     par renvoi, nouveau sha256 dans `FREEZE.json` (`machine_v2` : R3
     rejoint R2 en `superseded`), ligne `machine-v2-r4-freeze` au registre.
     Documentaire uniquement, périmètre borné par le mandat à ces trois
     fichiers : `PILOTAGE.md`, la Control Tower et `ETAT.md` ne sont **pas**
     rafraîchis ici (dette déclarée, à porter avec la décision Vincent qui
     suit la revue). Aucun fichier de #407 touché (§2ter.6). **Adjudication
     adverse 2026-09-03, avant gel** : cinq objections VALID corrigées
     (§2bis.1.2, §2bis.2, §2bis.3, §2bis.4, §2ter.2.4, §2ter.4.3, §2ter.5) ;
     nouveau sha256, ligne `machine-v2-r4-freeze-adjugee` qui remplace
     `machine-v2-r4-freeze` (jamais en vigueur). Aucune extension du
     vocabulaire de `registry.py` ni de `facts.py`. **Seconde passe, même
     jour** : trois objections résiduelles VALID corrigées (§2ter.2.5–2.6,
     §2ter.5 C1–C4, §2bis.1.1–1.2, §2bis.3.1, §2bis.4.3, §S4.6) ; nouveau
     sha256, ligne `machine-v2-r4-freeze-adjugee-2` qui remplace
     `machine-v2-r4-freeze-adjugee` (jamais en vigueur).
   - **R5 (2026-09-03, décision produit Vincent — roadmap MVP 0 → 3)** :
     §2quater ajouté ; §1.0bis (métriques 1, 2, 5), §2ter.6.4, §2ter.7 et
     §5 alignés par renvoi ; nouveau sha256 dans `FREEZE.json` (`machine_v2` :
     R4 rejoint R3 et R2 en `superseded`), ligne `machine-v2-r5-freeze` au
     registre. Documentaire uniquement, aucun code, aucun fichier de #407,
     aucun registre de candidats touché (`REGISTRY.jsonl`,
     `MACHINE-FACTS.jsonl` inchangés — le canary et le driver n'y ont pas
     de place, par construction). `PILOTAGE.md` rafraîchi (changement de
     phase) ; Control Tower et `ETAT.md` non rafraîchis (dette déclarée,
     inchangée depuis R4). **Adjudication unique, même jour** (revue
     indépendante, sept objections : six VALID corrigées — §1.0bis 6–7,
     §2quater.0, 2.1, 2.2, 2.6–2.8, 3.4–3.7, 5, 6 — deux arbitrages
     Vincent, tranchés le 2026-09-03 : plafond `B_acc ≤ 50 $` normatif
     (§2quater.4) et bornes terminales de MVP 1, quatre semaines / vingt
     ordres (§2quater.3.6)) ; nouveau sha256, ligne
     `machine-v2-r5-freeze-adjugee` qui remplace `machine-v2-r5-freeze`
     (jamais en vigueur). **Passe mécanique de cohérence, même jour, après
     ratification** : deux arbitrages nommés partout, la perte d'un short
     n'est bornée ni par le notionnel ni par `B_acc` (règle R4 rappelée
     en §2quater.3.4) ; nouveau sha256, ligne
     `machine-v2-r5-freeze-final` qui remplace
     `machine-v2-r5-freeze-adjugee` (jamais en vigueur).

**Différés au mandat d'exécution (Opus, à partir de cette spec — RIEN de ceci
n'est construit ici) :**

4. **Harnais** : batterie de stress S2 en module réutilisable au-dessus du
   moteur exp1 (consulter `BRIQUES.md` avant toute reconstruction) ; shadow
   runner et témoins existent déjà (briques M1/Exp2).
   **Contrôles diagnostiques (revue R1, cadrage figé)** : H1/H2 (Exp1) et
   H-R1 (Exp2) peuvent être passés dans la batterie sur leurs données déjà
   brûlées, comme **diagnostic** du comportement de la batterie — **jamais
   comme cible de calibration, et leur kill n'est PAS une condition de
   validation** : régler les seuils pour tuer les morts connus serait
   overfitter la batterie sur trois points.
5. **Outillage registre** : kinds `program_open` / `stress_readout` dans le
   prereg-reader ; `tests/test_machine_registry.py` (append-only, schéma,
   transitions légales) ; générateur de la vue Control Tower.
6. **Rien d'autre ne bouge** : M1-C1, ses crons, Holdout-2, la quarantaine
   v4, les décisions Vincent en attente (ETAT §décisions) restent exactement
   où ils sont.
7. **Alignement R3 du harnais (différé, aucun code touché ici)** : la ligne
   KPI de la Control Tower (`control_tower.py`) rend encore les cinq noms de
   R2 — à renommer selon §1.0bis, `UNKNOWN` conservé ; la docstring du
   harnais cite R2 ; le **journal de fills réels** (source de 1 et 2)
   n'existe pas et se construit avec le premier S4. Pour §5bis : le compteur
   de throttle de la Control Tower compte aujourd'hui tout gel — il doit
   exclure les lignes portant `derived_from` ; le verrou « un seul candidat
   ouvert » de `research/prereg.py` (comex 2026-08-16, ère v4) refuse une
   deuxième `candidate_rule` tant que le legacy est ouvert — amendement de
   harnais versionné requis avant toute migration. Chacune de ces tâches
   passe par la règle de gouvernance §1.0bis.

---

*Sources : mandat Vincent 2026-09-01 · revues stratégiques ChatGPT du même
jour (R0 : GO WITH CONDITIONS, 3/3 intégrées ; R1 : GO FREEZE WITH ONE
AMENDMENT, intégré) · mandat Vincent R3 du même jour (North Star &
Operating Metrics ; règle générale de migration legacy après revue
ChatGPT — dernière modification avant freeze) · mandat documentaire Vincent
2026-09-03 (R4 : capital + identité, après revue ChatGPT GO WITH CONDITIONS)
· décision produit Vincent 2026-09-03 (R5 : roadmap MVP 0 → 3, expositions
d'acceptation) · verdicts #407 (noyau, mergé `9614940`) et #409 (rejetée,
trois constats devenus tests rouges du mandat MVP 0)
· documentation officielle de l'API Hyperliquid, pages *Info endpoint* et
*Exchange endpoint* (`hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api`,
lues le 2026-09-03) · `ROADMAP-V5.2.md` + `FREEZE.json` ·
`EXPERIMENT-3-M1-PROTOCOL.md` (doctrine deux-étages, définitions Calmar
robuste / témoins / regards reprises telles quelles) · `PREREGISTRATIONS.jsonl` ·
`BRIQUES.md`.*
