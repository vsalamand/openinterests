# DOSSIER-004 · Revue indépendante brute — sept passes, messages consolidés transmis par Vincent, tels quels

*Reviewer : ChatGPT, lecture seule, un message consolidé par passe. Le
wrapper `scripts/review_loop.sh` n'a pas été utilisé ; ce fichier tient
lieu de `REVIEW-CODEX.md`. Les objets revus sont identifiés par leur
sha256 dans `BRIEF-AS-REVIEWED.md`.*

**Statut de lecture, à ne pas perdre de vue.** Ce fichier est la
**transcription brute** des messages du reviewer, passe par passe, y compris
les objections marquées BLOCKER telles qu'elles ont été formulées. **Toutes
ont été adjugées VALID et fermées dans l'objet de la passe suivante** ; les
numéros de lignes cités par le reviewer désignent des brouillons hors dépôt,
jamais le texte gelé. L'adjudication objection par objection, avec la
section du texte gelé qui la ferme, est dans `INSTRUCTION.md` ; le verdict
final de la passe 7 est **GO pour ratification**, sans constat ouvert.
Aucune ligne ci-dessous ne décrit un défaut subsistant dans
`docs/MACHINE-V2.md` R6.*

---

## Passe 1 — dossier `0401f7f9…`

**Suite donnée** : chaque objection de cette passe a été adjugée VALID
et fermée dans le dossier suivant `APPROBATION-INTENTIONS-REVUE-2-ADDENDUM-1.md` (sha256 `04f64067…`) ; adjudication détaillée dans
`INSTRUCTION.md`, passe 1 ; fermeture constatée par le reviewer à la
passe 2.

Revue consolidée : GO sur l'orientation, BLOCK sur le gel de ce contrat.
Aucun changement à L3 ni message à Opus. Quatre constats à adjuger
ensemble.

1. Prix approuvé et expiration. Objection : la borne absolue du prix et
   la fenêtre d'autorisation ne sont pas tenues par les mécanismes
   décrits. Pourquoi : sur main 5aa407b, hl_transport.py appelle
   market_open avec px=None et un slippage relatif. Une vérification
   locale de px_max avant consommation ne garantit pas que la borne
   absolue approuvée soit celle de l'ordre envoyé. Par ailleurs, une
   suspension du processus entre consommation et envoi permet une
   reprise après expiration sans crash. À vérifier : présente le chemin
   exact entre l'approbation, la consommation durable et l'appel signé,
   y compris la formation du prix transmis. Donne les comportements
   testables pour variation du marché et suspension après consommation.
   Distingue expiration de l'autorisation d'envoi et expiration d'un
   ordre déjà accepté. Si les garanties exigent de modifier une surface
   gelée, déclare le conflit au lieu de présumer le gel compatible.
   Sévérité : BLOCKER.
2. Auteur de l'approbation et consommation concurrente. Objection :
   « Seul Vincent approuve » et « une seule consommation » sont annoncés
   sans mécanisme suffisant dans le texte. Pourquoi : tu déclares que le
   registre ne prouve pas son auteur. Une valeur origin=vincent et une
   commande située hors du runner ne prouvent pas, à elles seules, une
   décision humaine. Deux consommateurs peuvent aussi lire la même
   approbation avant d'écrire chacun leur consommation. À vérifier :
   définis la frontière de confiance minimale : qui peut écrire
   l'approbation, ce que le runner peut réellement faire, et la limite
   assumée sur une machine compromise. Établis la propriété sous deux
   consommateurs simultanés, double clic et redémarrage. Ne propose pas
   une nouvelle plateforme : décris le mécanisme minimal compatible avec
   l'exigence ou l'arbitrage humain nécessaire. Sévérité : BLOCKER.
3. Reprise et actions de sécurité. Objection : deux raccourcis risquent
   de transformer une absence d'information ou une étiquette en
   garantie. Pourquoi : « target absent → aucun envoi » exige le journal
   exact, complet et lisible, lié à cette intention. Une absence de
   fichier ou une queue tronquée ne suffit pas. De plus, annuler un stop
   protecteur peut augmenter le risque. À vérifier : rends explicitement
   indéterminée toute absence de target qui ne repose pas sur une lecture
   probante. Maintiens les contrôles existants pour
   annulation/remplacement des protections : aucune attente humaine pour
   la sûreté, mais aucune exemption générale fondée seulement sur le nom
   d'un verbe. Sévérité : IMPORTANT.
4. Complétude du livrable et du périmètre. Objection : le texte transmis
   est tronqué : section 3.2, fin du GO canary, tableau des
   contradictions et schéma de mesure §4 incomplets. Pourquoi : les
   parties manquantes portent précisément l'autorisation et la mesure. Le
   décompte de T0 à trois fichiers omet aussi potentiellement brief,
   marqueur et artefacts mécaniques ; cette omission a déjà bloqué le
   mandat précédent. À vérifier : livre un fichier Markdown intégral,
   lisible directement, avec SHA-256. Inclue les quatre adjudications
   VALID / INVALID / UNCERTAIN ; le contrat consolidé, sans nouvel
   addendum ; le traitement de l'expiration du GO après dépôt mais avant
   ordre, sans redépôt ni effacement des coûts ; le schéma de mesure
   intégral, distinguant performance réelle et contrefactuelle ; le
   compte complet de chaque livraison, preuves et fichiers de cadrage
   compris. Ne présente pas « le driver n'a aucun edge » comme un fait :
   aucun edge n'est établi ou revendiqué. Tout contrefactuel reste
   modélisé, et les performances acceptées/refusées ne démontrent pas
   causalement la valeur du filtre humain. Sévérité : BLOCKER pour le gel
   du livrable incomplet.

Aucune nouvelle stratégie, aucun objectif de prix inventé, aucun
élargissement de L3. Le canary reste une exposition d'acceptation,
distincte d'un micro-live de candidat. Termine par les seuls arbitrages
réellement nécessaires à Vincent et par un verdict sur la possibilité de
geler R6. Aucun code ni modification du dépôt.

Précision produit transmise en cours de passe : Vincent veut examiner et
approuver les intentions depuis son iPhone, même lorsque son Mac est
fermé. Telegram est déjà utilisé par l'ancien bot ; privilégie sa
réutilisation comme interface du MVP. Le dépôt contient déjà l'envoi
Telegram dans src/openinterests/notify/telegram.py et des usages depuis
le VPS. La réception des approbations reste à construire. Parcours
souhaité : notification → fiche complète → boutons Approuver / Refuser →
confirmation de l'enregistrement → statut réel de l'ordre. Réseau
TESTNET/RÉEL, compte et expiration doivent être immédiatement
identifiables. Évalue la réutilisation du bot et de la conversation
existants ; l'identification de Vincent par son identifiant Telegram et
les limites de confiance ; le lien exact entre clic, intention, hash et
consommation unique ; le fonctionnement Mac fermé, réception
indépendante de GitHub Actions ; les clics tardifs, doublons, messages
anciens et indisponibilités ; la présentation de la fiche sur mobile. Une
page web dédiée n'est nécessaire que si un besoin essentiel ne tient pas
dans Telegram. Ce complément ne modifie pas le mandat L3 en cours et
n'autorise ni connexion au bot, ni lecture de secrets, ni changement VPS.

---

## Passe 2 — addendum 1 `04f64067…`

**Suite donnée** : chaque objection de cette passe a été adjugée VALID
et fermée dans l'addendum 2 (sha256 `f32249a7…`) ; adjudication détaillée dans
`INSTRUCTION.md`, passe 2 ; fermeture constatée par le reviewer à la
passe 3.

Les corrections progressent dans le bon sens. Deux points restent
BLOCKER avant gel ; merci de les adjuger ensemble dans un addendum court,
sans reprendre intégralement le dossier.

1. Approbation visible ≠ approbation durable. Objection : §2.2 permet au
   runner de consommer une décision dès que decisions.jsonl est
   entièrement lisible et sa chaîne valide. Cela ne démontre pas que
   l'écriture du récepteur est durable. Pourquoi : à la base 5aa407b,
   execution.py, write_durably, lignes 364–369 : écriture, flush, puis
   fsync et synchronisation du répertoire à la création. Le lecteur peut
   voir la ligne complète entre flush et fsync. Le verrou exclusif détenu
   par l'écrivain pendant sa vie ne constitue pas, à lui seul, une
   barrière de publication pour l'autre processus lecteur. À vérifier :
   séquence à deux processus : décision complète visible → fsync
   suspendu ou en échec → tentative de consommation. Établir pourquoi
   aucun target ne peut apparaître avant une preuve de durabilité.
   Proposer le mécanisme minimal dans le contrat, pas du code. Dans la
   même adjudication, borner l'affirmation « ligne consommée tronquée ⇒
   aucun envoi » au modèle de panne qui la justifie. Une corruption
   observée n'établit pas universellement qu'un appel antérieur n'a
   jamais rendu la main. Sévérité : BLOCKER.
2. Trou dans les verdicts terminaux. Objection : §2.1 autorise consommée
   durable → fenêtre expirée au dernier contrôle → aucun appel L1. N1
   définit pourtant NON OUVERT par l'absence de toute intention
   consommée. Pourquoi : cette séquence connue, sans ordre ni violation
   nécessaire, ne satisfait pas N1 et ne justifie pas automatiquement
   FAIL ou NON TERMINÉ selon leurs définitions R5. À vérifier : donner le
   verdict de cette séquence et vérifier l'exhaustivité des issues
   financé/sans ordre, sans effacer une consommation, réinitialiser les
   budgets ou convertir un inconnu en non-envoi. Nommer précisément
   l'ajustement normatif nécessaire. Sévérité : BLOCKER.

Correction d'autorité — IMPORTANT. Les limites Telegram/téléphone/VPS
marquées « Accepté » restent soumises à Vincent, sauf référence à une
décision explicite couvrant exactement le risque. L'absence de
modification du réseau réel ne protège pas contre un consentement obtenu
sous un affichage trompeur. Les recommandations A1–A5 restent proposées,
non ratifiées. Les ajouts N1–N5 restent également à ratifier sur leur
formulation finale. Livrable : VALID / INVALID / UNCERTAIN, passages de
remplacement strictement nécessaires et arbitrages restants. Pas de
nouveau dossier intégral ni de campagne de code. Ensuite, revue du texte
R6 déjà prévue, sans ajouter un checkpoint distinct. Aucun gel,
transmission à Opus ou acte externe. L3 reste inchangé.

---

## Passe 3 — addendum 2 `f32249a7…`

**Suite donnée** : chaque objection de cette passe a été adjugée VALID
et fermée dans le projet de texte R6 n° 1 (sha256 `9c9dfa23…`) ; adjudication détaillée dans
`INSTRUCTION.md`, passe 3 ; fermeture constatée par le reviewer à la
passe 4.

GO WITH CONDITIONS pour la rédaction consolidée de R6 ; aucun GO de gel.
Ne produis pas un troisième addendum autonome : adjuge les points
suivants dans le retour accompagnant le texte R6 déjà prévu.

1. Publication après reprise — BLOCKER. Objection : la publication après
   retour de write_durably ferme le chemin nominal. La reprise du
   récepteur ne précise cependant pas comment une décision relue sans
   publication est établie durable avant sa republication. Pourquoi :
   contre-exemple : décision écrite et flushée → fsync interrompu ou en
   échec → arrêt du récepteur, mais pas du système → redémarrage →
   décision complète encore visible dans le cache → publication visible
   avant sa propre synchronisation. Le runner peut alors retrouver les
   deux lignes sans qu'une synchronisation préalable de la décision ait
   réussi. À vérifier : établir la condition de durabilité avant toute
   republication, création du fichier comprise. La simple relecture ne
   suffit pas. Couvrir cette séquence dans les preuves exigées du futur
   mandat. Ce constat porte sur une omission du contrat, pas sur un échec
   de code reproduit.
2. Verdicts terminaux et preuves disponibles — BLOCKER. Objection : la
   table §2.2 n'est pas encore justifiée comme exhaustive et conforme à
   R5. Pourquoi : « critère non établi » n'équivaut pas, sans
   démonstration supplémentaire, à « critère positivement contredit ».
   Par ailleurs, le rejet positif peut produire closed rejected sans
   oid : execution.py à la base 5aa407b, lignes 1258–1263. La ligne
   exigeant sa réconciliation par oid suppose donc une donnée qui peut ne
   pas exister. À vérifier : distinguer preuves absentes, contradictions
   positives et états d'exchange inconnus. Définir la preuve applicable
   au rejet sans oid, sans inventer d'identifiant ni conclure par vacuité
   sur une liste vide. Traiter aussi la coexistence d'une contradiction
   prouvée et d'un UNKNOWN : aucun des deux faits ne doit disparaître
   derrière le verdict. Toute modification normative de priorité ou de
   traitement doit être nommée, pas annoncée « R5 inchangé ».

Recommandations proposées à Vincent, toujours non ratifiées : A1–A5
inchangés ; N6-a, sous non-envoi prouvé, nouvelle approbation et plafond
inchangé de deux consommations. A6 reste à accepter ou refuser
nommément ; aucune acceptation implicite. Livrable : un texte R6
cohérent, accompagné de l'adjudication de ces deux constats et des
décisions encore nécessaires. Distinguer explicitement projet de texte et
version ratifiée. Pas de nouvelle architecture par défaut ni de
checkpoint supplémentaire : la revue R6 prévue doit suffire à décider du
gel si les conditions sont satisfaites. Aucun code, gel, transmission à
Opus ou acte externe. L3 inchangé.

---

## Passe 4 — projet 1 `9c9dfa23…`

**Suite donnée** : chaque objection de cette passe a été adjugée VALID
et fermée dans le projet n° 2 (sha256 `148acf18…`) ; adjudication détaillée dans
`INSTRUCTION.md`, passe 4 ; fermeture constatée par le reviewer à la
passe 5.

Ancrage : main distant vérifié à 0ca3a8d ; R5 reste gelée au hash
87fea039…bf550. Les trois empreintes correspondent. Le diff reconstruit
exactement le projet : 399 ajouts, 28 retraits. Les deux constats
précédents sont fermés sur le fond : procédure de publication unique,
reprise comprise ; distinction des preuves et traitement du rejet sans
oid. Ne pas les reconcevoir. Verdict : GO WITH CONDITIONS sur la
direction, BLOCK sur le gel de ces octets. Quatre adjudications
consolidées :

1. Prix représentable et portée du notionnel — BLOCKER. Ligne 1586 :
   prix = marque × 1,005, envoyé tel quel. Ligne 1608 : l'approbation lie
   aussi un « notionnel maximal ». La formule peut produire un prix
   invalide : 60 001 × 1,005 = 60 301,005, non conforme à la précision
   HL. Pour un SHORT, une limite de vente borne le prix par le bas : une
   exécution à meilleur prix peut dépasser quantité × prix limite. Fixer
   la représentation admissible avant affichage et hash, avec règle
   déterministe pour chaque sens, sans modification après approbation.
   Distinguer notionnel daté, plafond réellement tenu et estimation. Ne
   pas ajouter une garantie que le type d'ordre ne fournit pas. Source :
   tick-and-lot-size.
2. Doctrine, procédure et tests de publication contradictoires — BLOCKER
   de mandat. Lignes 1553–1555 : chaque étape est durable avant la
   suivante. Lignes 1670–1672 : publiée n'a pas besoin d'être durable.
   Lignes 1680–1683 et lot L4a-1 : tout fsync du récepteur bloqué ou
   levant semble interdire toute consommation. Ligne 1483 : arrêt sur
   écriture hors « deux verbes », contre trois événements autorisés ligne
   1655. Aligner doctrine, tests et règle d'arrêt sur la garantie
   choisie. Distinguer les synchronisations préalables à la publication
   de celle de la publication elle-même. Borner aussi « erreur/expiration
   → zéro target » au stade où cette assertion est encore vraie : une
   expiration après target reste un chemin explicitement prévu. Aucun
   mécanisme supplémentaire demandé.
3. NON OUVERT ne doit pas écraser les classifications — IMPORTANT. Lignes
   1253–1255 : C1, C2, C3 et C11 sont classés, tous les autres marqués
   « non établi ». C9 peut être établi, C13 également, C14 lorsque le
   rapport est publié ; une consommation suivie d'un rejet peut aussi
   avoir établi C4. Conserver la classification réelle de chaque critère,
   tout en distinguant ceux qui sont requis pour NON OUVERT de ceux qui
   ne sont pas exercés. La priorité normative proposée demeure soumise à
   Vincent ; elle ne constitue pas une autorisation de supprimer une
   preuve.
4. Action de sûreté automatique ou secours humain — IMPORTANT. Lignes
   1736–1739, reprises dans §2quater.3.5 : toute action opérateur hors
   approbation est une intervention, mais les actions de sûreté n'en
   sont « jamais ». Une mise à plat manuelle de secours satisfait les
   deux descriptions. Distinguer explicitement les actions automatiques
   des interventions humaines de sûreté. Ne jamais retarder un secours ;
   le compter honnêtement dans le gate d'autonomie et dans D6.

Adjuge les quatre points ensemble. Livrer le texte consolidé corrigé et
son diff, sans nouveau dossier autonome ni nouvelle architecture par
défaut. Distinguer corrections de cohérence et arbitrages normatifs.
A1–A6 et N1–N9 restent non ratifiés. Aucun gel, code, transmission à Opus
ou acte externe. L3 inchangé. Note le plan sur 5.

---

## Passe 5 — projet 2 `148acf18…`

**Suite donnée** : chaque objection de cette passe a été adjugée VALID
et fermée dans le projet n° 3 (sha256 `e8db79d0…`) ; adjudication détaillée dans
`INSTRUCTION.md`, passe 5 ; fermeture constatée par le reviewer à la
passe 6.

Ancrage : main distant vérifié à 6261b76d5d04c80d0f12307d44fb3d0f082c24ba ;
R5 reste gelée au hash 87fea039…bf550. Les trois empreintes
correspondent. Le diff reconstruit exactement le projet : 435 ajouts, 28
retraits. Verdict : BLOCK sur le gel de ces octets. Un BLOCKER, deux
IMPORTANT. La publication durable, reprise comprise, et le comptage des
secours humains sont fermés au niveau conception : ne pas les
reconcevoir.

1. Fins d'intention locales — BLOCKER. Dans le périmètre : §2quinquies.1,
   .4 et .5. Les expirations, invalidations et consommations sans envoi
   doivent être conservées. Pourtant, intentions.jsonl n'admet que
   proposée, consommée et issue ; issue recopie exclusivement ack, closed
   rejected ou undetermined de L1 « et rien d'autre » (lignes
   1663–1676). Le chemin explicitement prévu lignes 1653–1656 —
   consommation durable, fenêtre close, aucun appel L1 — ne produit aucun
   de ces états. Son issue locale ne peut ni être assimilée à un refus
   d'exchange, ni disparaître. Donner la correspondance entre chaque
   transition locale, son écrivain, sa représentation durable ou sa
   dérivation reproductible, et sa preuve. Inclure expiration avant
   consommation, invalidation et consommation sans envoi. Vérifier qu'une
   nouvelle proposition ne peut pas effacer une consommation déjà
   engagée. Une table courte suffit ; aucun troisième registre ou nouvelle
   architecture demandé.
2. NON OUVERT — IMPORTANT. Lignes 1258–1259 : le texte admet une
   intention accusée avec oid puis réconciliée à zéro fill. C5 peut alors
   être établi, contrairement au regroupement « non exercé » lignes
   1242–1244. Lignes 1236–1237 : un critère requis non établi sans
   exécution renvoie à (1)–(3), alors que (3), lignes 1230–1232, exige
   une exécution. Conserver la classe réelle de C5 comme des autres
   critères selon le chemin effectivement exercé. Écrire sans renvoi
   ambigu le verdict pour zéro fill, aucun inconnu ni contradiction, mais
   une preuve requise manquante. Ne pas ajouter de statut.
3. Notionnel et remplissage partiel — IMPORTANT. Lignes 1606, 1614 et
   1627–1628. Quantité demandée × prix limite n'est pas un plancher du
   notionnel exécuté d'une vente IOC partiellement remplie. Exemple :
   demande de 0,00017 à limite 60 000 ; seulement 0,0001 rempli à
   60 100. Notionnel réalisé 6,01, inférieur aux 10,20 calculés sur toute
   la demande. La limite borne le prix unitaire ; la quantité
   effectivement remplie peut être moindre. Distinguer quantité
   demandée, quantité exécutée et notionnel réalisé. Qualifier la portée
   du plancher à quantité exécutée donnée ou à remplissage complet.
   Conserver P7 et le dimensionnement du stop sur la position réelle.

Adjuge les trois points ensemble. Livrable : correction ciblée du texte
consolidé et diff, pas de nouveau dossier autonome. Les preuves de code
L4 restent dues après le gel, pas exigées artificiellement avant celui-ci.
A1–A6 et N1–N9 restent non ratifiés. Le plafond de 50 $ conserve sa
sémantique R5 : capital financé, jamais garantie universelle de perte
maximale. Aucun gel, code, transmission à Opus ou acte externe. L3
inchangé.

---

## Passe 6 — projet 3 `e8db79d0…`

**Suite donnée** : chaque objection de cette passe a été adjugée VALID
et fermée dans le projet n° 4 (sha256 `96e48984…`) ; adjudication détaillée dans
`INSTRUCTION.md`, passe 6 ; fermeture constatée par le reviewer à la
passe 7.

Verdict indépendant : GO WITH CONDITIONS pour passer à la ratification.
Note de conception documentaire : 4/5, sans revendication de preuve
d'implémentation. Objet relu : sha256 e8db79d0…, base R5 à 6261b76. Le
diff fourni reconstruit exactement le projet : 469 ajouts, 28 retraits.
Les trois constats précédents sont fermés sur leur objet : représentation
des issues locales, classification de NON OUVERT, notionnel d'une vente
partiellement exécutée. Aucun nouveau BLOCKER identifié. Une précision
mineure reste à adjuger, sans nouvelle conception. Objection :
§2quinquies.4, table lignes 1686–1687, conditionne l'expiration au
dépassement de not_after, même pour la raison restart. La clause de
reprise, lignes 1702–1703, impose pourtant l'expiration immédiate des
intentions non consommées. Un redémarrage à 10 h 02 d'une intention
valable jusqu'à 10 h 10 doit être représentable conformément à la règle
de reprise, sans affirmer que sa fenêtre temporelle est déjà close.
Distinguer dans cette table les preuves des raisons fenêtre et restart,
en conservant exactement la règle de reprise existante. Aucun nouveau
statut, registre ou mécanisme demandé. Sévérité : MINOR. S'il révèle un
changement de garantie plutôt qu'une simple cohérence rédactionnelle,
signale-le. A1–A6 et N1–N9 restent non ratifiés. Ce message ne vaut ni
acceptation des risques A6, ni autorisation de gel, de transmission à
Opus ou d'action externe. R5 reste en vigueur ; L3 reste inchangé.

---

## Passe 7 — projet 4 `96e48984…`

**Suite donnée** : aucun constat ; les décisions de Vincent qui suivent
sont reprises dans le texte gelé, `INSTRUCTION.md` passe 7 et
`PILOTAGE.md`.

Verdict indépendant final : GO pour ratification de R6. Objet vérifié :
MACHINE-V2-R6-PROJET.md sha256 96e48984… ; R6-PROJET.diff sha256
a7e6e1dc… ; le diff reconstruit exactement le projet depuis R5 : 469
ajouts, 28 retraits. L'alignement restart/fenêtre est VALID. Il ferme le
dernier constat sans changer la garantie : l'expiration par fenêtre
dépend de not_after ; l'expiration par restart découle du redémarrage et
de la ligne block de reprise. Aucun nouveau constat matériel. Pas de
nouvelle revue générale.

Décisions Vincent : A1 bot Telegram dédié — RATIFIÉ. A2 GO de
financement et approbation de l'entrée comme deux actes séparés —
RATIFIÉ. A3 stop du canary à 2 % du prix exécuté, dimensionné sur la
position relue — RATIFIÉ. A4 validité de dix minutes et trois
propositions maximum par run — RATIFIÉ. A5 double appui Approuver puis
Confirmer — RATIFIÉ. A6-1 risque d'affichage trompeur en cas de
compromission du jeton — ACCEPTÉ pour le MVP sous les bornes R6. A6-2
risque d'approbation depuis un téléphone déverrouillé volé — ACCEPTÉ
pour le MVP sous les bornes R6. A6-3 risque de contournement depuis un
VPS compromis — ACCEPTÉ pour le MVP sous les bornes R6. Cette acceptation
des risques A6 vaut sous compte dédié et plafond B_acc ≤ 50 $, sans
transformer ce plafond en garantie de perte totale et sans autoriser une
augmentation future de capital. N1 à N9 : RATIFIÉS dans leur formulation
actuelle. N6 : option a RATIFIÉE — deuxième intention admise uniquement
après non-envoi positivement prouvé, avec nouvelle approbation, jamais
après un état indéterminé et sans dépasser les budgets.

Mandat : préparer la livraison documentaire de gel R6 selon l'inventaire
de onze fichiers annoncé ; rapporter avant merge la tête exacte de la PR,
le nouveau hash de MACHINE-V2.md, les artefacts de gel et les verdicts
CI/QA portant sur cette même tête. Ce mandat autorise uniquement la
préparation de la PR documentaire de gel. Aucun code L4, aucune
transmission à Opus, aucun testnet, VPS, accès aux clés, dépôt ou ordre.
