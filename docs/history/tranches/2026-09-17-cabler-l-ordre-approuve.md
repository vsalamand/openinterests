---
resultat_executable: À partir d'un accord enregistré, publié et consommable, le runner consomme l'accord une fois et remet à un port strict exactement l'ordre limite IOC de la fiche — identité, marché, sens, quantité, prix et expiration lus des registres durables — puis écrit l'issue prévue, sans jamais envoyer d'ordre réel.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 440
branches_non_nominales: 8
budget_semantique: 5
---

# Tranche — Câbler l'ordre approuvé (port du runner et câblage, L4a-3)

*Lot « port L4 et câblage » (L4a-3) de `MACHINE-V2.md` §2quater.6, après
le récepteur Telegram hors ligne (L4a-2, #488 à #495) et le registre
d'intentions (L4a-1, #487). Mandat Vincent du
2026-09-17 : livrer ce lot hors ligne. **Aucun jeton Telegram, aucun appel
Hyperliquid, aucune clé réelle, aucun ordre réel** : le signataire est une
doublure stricte derrière la vraie enveloppe du câblage, ou le vrai objet
du SDK dont l'envoi est capturé.
Base réelle au cadrage : `a06bbd7` ; base réévaluée après intégration de
`main` : `d252ccf` (#505).*

**Condition de démarrage vérifiée.** La règle d'arrêt du récepteur
Telegram (§2quater.6) se juge hors ligne, et le critère de ce lot « sur la
doublure » : aucun contact Telegram n'est imposé avant ce travail.

## Incertitude décisionnelle réduite

**Le prix approuvé est-il le prix envoyé, et l'expiration jamais laissée
posée ?** (§2quater.6, L4a-3). Et un accord consommé peut-il produire un
autre ordre que celui de sa fiche, ou deux ? Chaque étape existe seule
(#477 à #490), rien ne relie la consommation à l'exécuteur, et le seul
transport envoie un ordre au marché, sans prix limite ni expiration.

## Métrique primaire

Métrique 7 (§1.0bis, §2quinquies) : aucun ordre non reduce-only ne part
sans une fiche proposée, approuvée, publiée et consommée. Métrique 6
surveillée : l'identité de l'ordre reste celle de la fiche (`cloid`
dérivé), donc retrouvable par `orderStatus(cloid)`.

## Chemin nominal

Un seul module neuf, `l4/approved_order.py`, deux objets.

**Le port propre au runner** (`ApprovedOrderPort`), construit sur la fiche
consommée et sur le transport partagé du câblage L3 :

- une ouverture n'est acceptée que si l'ordre que l'exécuteur lui remet est
  EXACTEMENT celui de la fiche — `cloid`, `coin`, sens, quantité — et une
  seule fois ; le prix vient de la fiche, jamais de l'ordre reçu ;
- il pose `set_expires_after(not_after en millisecondes)` sur le signataire
  partagé, envoie l'ordre limite `Ioc` au prix absolu de la fiche, et remet
  l'expiration à `None` dans un `finally` ; il rend `read_order_answer` ;
- il ne refuse jamais pour une raison de fenêtre (§2quinquies.4, « Envoi ») ;
- une sortie, un stop et une annulation passent par le chemin gelé du
  transport, après une remise à `None` de l'expiration — le signataire est
  partagé, et une expiration résiduelle ferait rejeter une mise à plat.

L'expiration se pose par la MÉTHODE du SDK : l'enveloppe du câblage
(`_CloidSigner`) ne délègue que la lecture, une affectation resterait sur
elle. Les scènes traversent la vraie enveloppe, une
mutation « affectation d'attribut » y est tuée, et deux tests de contrat
le prouvent sur le vrai `Exchange`, hors réseau.

**Le câblage** (`ApprovedOrderRunner`), écrivain unique
d'`intentions.jsonl` (il hérite du consommateur, donc de son verrou) :

1. relit les deux registres et juge l'accord (`consumable.juger`) ;
2. vérifie le rattachement AVANT tout effet : le `cloid` de la fiche est
   `client_id(strategy_id, coin, frontière, "open")`, réseau et compte de la
   fiche sont ceux du transport, sens, quantité, prix et `not_after`
   lisibles ; le signataire se résout ;
3. consomme (ligne `consommée` durable avec l'ancrage du journal L1) ;
4. refait le dernier contrôle local de fenêtre ; hors fenêtre → issue
   locale `non_envoyée`, raison « fenêtre close », aucun appel L1 ;
5. appelle `Executor.open_position` avec le sens, la quantité et la
   frontière de la fiche, sous le `strategy_id` de la proposition ;
6. écrit l'issue : d'exchange (recopie de L1 — `ack`, `closed rejected`,
   `undetermined`) s'il existe un `target` du `cloid`, locale sinon (les
   quatre conditions de §2quinquies.5.4, par la procédure existante de
   `local_issue`, empruntée et non recopiée).

La frontière, seule valeur fournie, doit redonner le `cloid` durable.

## Chemin d'erreur

Huit branches, huit gestes distincts :

1. **Accord non consommable ou mal rattaché** (absent, refusé, non publié,
   expiré, déjà consommé, `cloid` non dérivé de la frontière, réseau ou
   compte d'un autre transport, fiche illisible) → refus nommé, **aucune
   ligne, aucun appel**. Geste : corriger l'accord ou reproposer.
2. **Signataire indisponible** (clé ou SDK absents) → refus **avant la
   consommation**. Geste : fournir le signataire, l'accord reste utilisable
   dans sa fenêtre.
3. **Fenêtre close au dernier contrôle** → issue locale `non_envoyée`
   prouvée, la consommation compte dans le budget (N5). Geste : aucun, une
   nouvelle proposition.
4. **Refus de l'exécuteur avant `target`** (coin indéterminé, coupe-circuit
   armé, ordre en vol) → issue locale `non_envoyée` prouvée, raison = le
   refus. Geste : réconcilier ou désarmer selon le refus.
5. **Refus ou panne du port après `target`** → L1 écrit `closed` ou
   `undetermined` ; l'issue d'exchange les recopie ; aucune seconde
   tentative. Geste : réconciliation, `orderStatus(cloid)`.
6. **`target` sans issue lisible** (exception du port hors des trois
   issues, ou retour de l'exécuteur sans issue dans L1) → aucune issue
   écrite, l'intention reste **en vol** et un refus remonte. Geste : réconciliation de la frontière F1.
7. **Journal L1 illisible au constat** → issue locale `indéterminée`
   nommant la condition. Geste : BLOCK maintenu, escalade.
8. **Écriture du registre levée** → l'écrivain se brise et garde son
   verrou. Geste : redémarrer le processus.

## Interruption

Avant la consommation : rien d'écrit. Entre consommation et `target` : en
vol, la reprise établit le non-envoi. Entre `target` et l'accusé
(frontière F1) : en vol jusqu'à ce que L1 porte une issue.

## Reprise

`reprendre(intention_id)` n'envoie **jamais** rien. Pour une intention en
vol : `target` du `cloid` présent et issue lisible dans L1 → issue
d'exchange ; aucun `target` → issue locale par les quatre conditions ;
`target` sans issue → rien, l'intention reste en vol. Un second `envoyer`
sur le même accord est refusé par le jugement (« déjà terminale »), et une
seconde instance ne démarre pas (verrou). Deux processus réels le
prouvent.

## Surfaces jumelles

- **Fermée** : la preuve de non-envoi reste `IssueWriter.constater_non_envoi`,
  empruntée par le câblage, jamais recopiée.
- **Fermée** : le jugement d'accord reste `consumable.juger`, appelé deux
  fois (pré-contrôle, puis sous verrou dans `consume`), jamais réécrit.
- **Fermée** : l'identité reste `client_id`, importée ; la lecture de la
  réponse reste `read_order_answer`, importée.
- **`docs/PILOTAGE.md`**, document actif modifié par cette livraison :
  son bloc « Approbation humaine » et son §4 redisent l'état du lot (livré
  hors ligne, preuve sur l'objet réel du SDK en dette, runner canary
  restant). Ils doivent dire la même chose que ce brief et que la PR —
  aucune preuve revendiquée qui n'y soit pas.
- **`.github/workflows/tests.yml`** : l'étape SDK nomme les tests de
  contrat un par un ; `tests/test_wiring_sdk_contract.py` et cette liste
  doivent rester égales, ce que tient le garde de topologie de la CI.
- **`docs/CI-LIMITS.md`**, document de la famille du workflow : sa section
  « Le contrat de forme du SDK » dit ce que l'étape nommée tient, ordre
  approuvé compris, et ce qu'elle n'atteste pas.
- **Tenue deux fois, déclarée** : la liste des issues d'exchange
  (`ack`, `closed rejected`, `undetermined`) est écrite ici, `lifecycle`
  laissant expressément ce jugement au câblage.

## Doubles nécessaires

- **Signataire strict** (`tests/l4_signer_double.py`) : quatre méthodes
  seulement — `set_expires_after`, `order`, `cancel_by_cloid` et le prix
  agressif du chemin gelé —, tout autre attribut lève ; `order` exige un
  `Cloid` et note l'expiration posée À L'INSTANT de l'appel. Il sert aussi
  de second processus réel.
- **Transport** : le vrai `_SignedTransport` du câblage L3 avec ce
  signataire injecté et un `http` qui lève — aucune lecture n'est attendue.
- **Objet réel du SDK** : le vrai `Exchange` épinglé, `post` capturé, dans
  `tests/test_wiring_sdk_contract.py` (marqueur `sdk_contract`). Ses deux
  tests sont nommés dans l'étape SDK de `.github/workflows/tests.yml` :
  le garde `test_every_frontier_contract_test_is_named_in_the_ci_step`
  l'exige, et un test non nommé ne tournerait nulle part. Retirés au
  premier round pour préserver le merge autonome, ils sont réintégrés au
  troisième sur constat VALID du gate et GO de Vincent : le merge revient
  à Vincent.
- Registres et journal L1 écrits par les vrais écrivains.

## Bloqueur MVP contre dette

**Bloqueur** : prix envoyé = prix de la fiche ; `expires_after is None` sur
tout chemin ; un accord ne produit qu'un ordre au plus.

**Dette nommée** : le runner canary (L4b — plan hashé, GO par hash,
rapport C1–C14) ; la forme réelle d'un rejet pour `expiresAfter` périmé et
d'un IOC sans contrepartie (classe C, L4b).

## Justification de cohésion

Un seul contrat : « l'accord consommé détermine seul l'ordre préparé ». Le
port sans câblage ne sait pas de quelle fiche il tient le prix ; le câblage
sans port enverrait un ordre au marché sans expiration. Les preuves
(prix envoyé, expiration remise, issue écrite, pas de double envoi) ne
s'observent qu'en traversant les deux. Les couper doublerait la campagne
de mutations et la CI sans réduire le risque. L'estimation : environ 290
lignes de module et 100 de catalogue de mutations, soit 390 pour une cible
de 300 et un refus dur de 450 — marge de 60 lignes, incertitude surtout
sur le nombre de mutations.

**Deux chiffres, conservés.** Estimation au cadrage : **390**. Mesure
avant le premier push : **431** (264 lignes de module, 167 de catalogue).
L'écart vient du catalogue, sous-estimé : une mutation par garantie donne
39 mutations, pas une vingtaine. Aucun comportement ajouté, résultat
identique, douze fichiers au plus ; recalibré sous le refus dur de 450,
marge restante 19 lignes. Aucune mutation ni aucun test retiré pour
tenir le chiffre : les lignes blanches entre mutations l'ont été.

**Round correctif du gate (#504), troisième chiffre : 440.** Le gate a
bloqué, à raison : le chemin nominal d'`envoyer` rendait le résultat du
constat sans refuser un `None`. La garde avait été retirée au cadrage
comme inatteignable — l'exécuteur gelé écrit l'accusé ou le refus avant de
rendre la main —, mais le câblage s'appuyait alors en silence sur cet
invariant d'un autre module. Les deux chemins sont désormais traités
ensemble : un `target` sans issue lisible n'est jamais un succès (+5
lignes, +4 de mutation). Même résultat, aucun comportement ajouté, marge
restante 10 lignes.

**Troisième et dernière soumission (GO Vincent, 2026-09-17).** Le gate a
bloqué sur l'absence de preuve contre le vrai SDK (VALID) et s'est abstenu
sur un morceau. Réintégrés : les deux tests de contrat réels et leurs
identités dans le workflow — **11 fichiers sur 12** : 8, plus le fichier
de contrat et le workflow (10, chiffre du GO), plus `docs/CI-LIMITS.md`,
que le contrôle de cadrage de #505 exige dès que le workflow bouge. Aucune
ligne de production en plus. Le morceau
abstenu portait sur le constat en cas de journal illisible : vérifié par
le chemin réel `envoyer` (issue locale `indéterminée`, condition
`journal_lisible`, zéro appel signé), aucun défaut produit ; la scène de
reprise existante est étendue à ce chemin. Merge par Vincent.

## Tests d'effet attendus

- prix, quantité, sens, `cloid`, expiration relevés par la doublure égaux
  à la fiche ; un ordre altéré est refusé sans appel signé ;
- l'expiration est `None` après une acceptation, un rejet, une exception
  du signataire, une sortie, une annulation — tombe si le `finally` saute ;
- chaque cause de refus d'accord → aucune ligne, zéro appel ;
- fenêtre close au dernier contrôle → issue locale prouvée, zéro appel ;
- port en panne → `undetermined` dans L1 et dans l'issue ; port rejeté →
  `closed rejected` ; second `envoyer` → refus, zéro second appel ;
- deux processus réels → une consommation, un appel signé ;
- reprise sans `target` → issue locale ; avec `target` seul → aucune ligne.

## Règle d'arrêt

Écart de prix, expiration résiduelle, second appel signé pour un accord,
mutation survivante → pas de merge, pas de L4b.

## Clôture

Voir le commentaire de clôture de la PR.
