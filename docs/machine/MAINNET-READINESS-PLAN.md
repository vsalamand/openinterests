# Finaliser le produit swing pour son premier usage Mainnet — plan borné

*Révision 4, 2026-10-21 (une extension nommée de M3 — **les niveaux identifiables** —, sur le cadrage d'Opus `openinterests-reviews/37-trigger-levels/` et l'évaluation indépendante de Fable, révision 2, du même jour ; décisions de Vincent du 2026-10-21 : contrat actuel conservé pour les familles mobiles, aucune option de gel ni champ, valeur et origine d'un niveau fixe conservées jusqu'à l'échéance, Why distingue par le contenu existant ; budget ajouté, ligne d'arrêt du 2026-11-10 et preuves finales inchangées ; **ratifiée par Vincent le 2026-10-21 sur la tête 962a7f8f de la PR #1086**, tout le reste est le texte ratifié). Révision 3.1, 2026-10-20 (consigne de Vincent : aucune liste de stratégies figée pour le premier usage, il choisit et
modifie ses stratégies dans le Builder ; l'arbitrage A2 est retiré ; la sortie par la thèse et l'entrée sur une unité
1H entrent dans le périmètre de la validation Testnet, sur des configurations représentatives ; les scénarios sont
nommés par leur fonction avant leur numéro ; la révision 3.1 attend la ratification de Vincent sur sa tête exacte).
Révision 3, 2026-10-19 (un chantier M3 — l'entrée préparée — ajouté sur le brief de Vincent du même jour, restitution
`openinterests-reviews/35-prepared-entry/` révision 5 : le modèle corrigé par Vincent — quand envoyer × comment entrer —, « cassure puis
retest » (la limite persistante posée après le déclencheur) dans le besoin principal, une feuille Entry du Builder en
deux décisions, une limite unique ; révision 6 : prix connu et confirmé à Confirm, garanties par état pour A, B et C,
aucun repli automatique, ligne d'arrêt jour 20 → 22 soumise à ratification ; aucun arbitrage matériel restant ; la révision 3 attend sa ratification sur sa tête exacte ; tout le
reste est le texte ratifié). Révision 2.2, 2026-10-19 (aucun montant fixe : les paramètres économiques sont ceux du Profil, Vincent ; la révision 2.1 avait précisé le contrat et la conservation des preuves). La révision 2 consolide la révision 1 (#1045) avec la revue indépendante du même jour, favorable
aux deux chantiers : le choix du réseau sur le parcours commun et l'extension du catalogue de mutations.
**Une fois ratifié par Vincent, ce plan est l'autorité unique de cette finalisation** (Vincent, 2026-10-19 : sans
nouvelle fonctionnalité, sans nouveau cycle de cadrage, sans mandat supplémentaire). Il ne rouvre aucun chantier
produit terminé et n'ajoute aucun champ ni aucun geste. **Il ne donne aucun GO** : chaque construction et chaque
opération attendent l'autorisation qu'il nomme (§8).*

> **RATIFIÉ par Vincent le 2026-10-19** (« ok ratifie »), sur la révision 2.2, tête `4aad5fcc`, après la revue
> indépendante favorable du même jour. La ratification autorise la construction de M1, M1b et M2 (§8). Elle ne
> donne aucun GO Testnet ni Mainnet.
>
> **Invariants rappelés par la revue, vérifiés par les tests ordinaires du chantier, sans checkpoint nouveau :**
> - les positions admises restent gérées ;
> - les chiffres historiques enregistrés restent inchangés ;
> - modifier le Profil ne modifie jamais silencieusement un ordre confirmé : celui-ci part tel quel, ou il est
>   refusé avec sa raison et redemande un Confirm.

## 0 · Le résultat attendu

1. **Un réseau, choisi une fois.** Le parcours commun est raccordé au réseau autorisé de bout en bout : compte,
   cotation, ordre, protections, suivi, gestes et résultat. Un seul circuit sert les deux réseaux.
2. **Les derniers parcours exercés sur Testnet.** Les parcours swing pas encore exercés sur le compte le sont, et
   les preuves acquises sont conservées avec leur provenance.
3. **Les mutations couvrent le chemin d'ordre actuel**, celui qui engagerait le capital.
4. **Un dossier final sur le code candidat**, avec un contrat de capital concret soumis à la décision de Vincent.

**Ce que le plan exclut :**
- toute qualification économique par stratégie ;
- tout réglage tiré des huit trades de la campagne ;
- toute nouvelle stratégie, tout champ, tout geste — **sauf M3**, l'entrée préparée, que Vincent demande le
  2026-10-19 (§3) : ses lignes Order, Max size, Until et ses gestes Cancel et Revoke, et rien d'autre ;
- toute matrice de permissions par fonctionnalité ;
- tout nouveau gate, registre ou processus.

La perte de la campagne (−36,57 $) reste comptée telle quelle.

## 1 · Où en est chaque parcours : tests automatiques et usage réel sur le compte

| Parcours | Tests automatiques (CI, sur `main`) | Exercé sur le compte Testnet | Provenance de l'usage réel |
|---|---|---|---|
| Approve → Confirm → ordre → fill, Long et Short | parcours web et Telegram, `test_recommendations_trader.py`, `test_momentum_testnet_trader.py` | **Oui**, 8 fois | campagne 2026-10-11 → 18, commits du §4 du bilan |
| Chiffres montrés = confirmés = envoyés | `test_swing_trader_reliability.py`, `test_l4_approved_order.py` | **Oui**, 5 devis | idem |
| Protection stop + Target après le fill | `test_after_fill_trader.py`, `test_momentum_testnet_trader.py` | **Oui**, 8 fois (1,7 à 3,2 s) | idem |
| Sortie au stop | idem | **Oui**, 7 fois, en entier | idem |
| Marge isolée, liquidation au-delà du stop | `test_momentum_isolated_margin.py`, mutations de `margin.py` | **Oui**, 4 positions | depuis `f74d1d27` |
| Refus sans ordre (marge libre) | `test_momentum_margin.py` | **Oui**, RENDER #78 | `f74d1d27` |
| Fermeture au marché, borne de 1 % du prix médian (chemin de Close) | `test_momentum_close_position.py`, `test_close_position_short.py` | **Une fois, par la règle de marge** (PYTH #76), pas par le geste | `75b8a119` |
| **Sortie à la Target** | `test_after_fill_trader.py` | **Non** : jamais remplie | — |
| **Move stop** | `test_swing_move_stop.py`, `test_swing_gesture_sheets.py` | **Non** | — |
| **Move Target, Reduce** | `test_swing_target_reduce.py`, `test_swing_gesture_sheets.py` | **Non** | — |
| **Close, geste de Vincent** | `test_momentum_close_position.py`, `test_swing_gesture_sheets.py` | **Non** | — |
| **Sortie par la thèse** | `test_after_fill_trader.py`, `test_swing_thesis_message.py`, `test_swing_thesis_and_signal.py` | **Non** | — |
| **Entrée sur une unité 1H** | `test_strategies_hourly_engine.py`, `test_strategies_timeframes.py` | **Non** : une proposition, aucun ordre | — |
| **xyz (DEX HIP-3)** | lecture de marge par DEX | **Non** : jamais proposé à l'exécution (`web_decide.py`, « not executed on Testnet yet ») | — |
| **Mainnet** | `i_know_this_is_real` (`test_hl_transport.py`) ; négociant lié à Testnet (`test_the_process_builds_testnet_only…`) | **Non** : le négociant ne sait viser que Testnet | — |

**Les gestes après le GO.** La gestion d'une position admise ne dépend pas d'une campagne ouverte : protection,
remplacement du stop, gestes et fermeture continuent quand le GO expire ou change. L'incident PYTH #76 l'a
d'ailleurs montré à ses dépens. Mais aucun test ne fixe explicitement cet invariant : M1 l'écrit (§3).

## 2 · Les seuls arbitrages encore nécessaires

| # | Arbitrage | Recommandation | Si autrement |
|---|---|---|---|
| A1 | **Le contrat de capital R5** (Annexe A) : il remplace tout `docs/CONTRAT-CAPITAL.md`. Il décrit les règles et les responsabilités, sans aucun montant | **L'adopter.** Les paramètres économiques sont ceux du Profil : capital alloué et risque maximum par trade. Tu en choisis les valeurs initiales dans le produit avant le premier usage Mainnet ; les changer est un geste ordinaire, sans révision hashée. Le dépôt reste ton geste | — |

**Ce qui n'est plus un arbitrage :**
- **Aucune liste de stratégies du premier usage** (Vincent, 2026-10-20 : « Je choisis et modifie mes stratégies dans
  le Builder »). La validation porte sur les capacités du produit configurable, pas sur des stratégies : ni
  homologation économique, ni autorisation individuelle par stratégie. Les Apply ordinaires restent des gestes du
  produit, sans nouvelle campagne par stratégie : l'empreinte du GO porte le code (§4), pas les configurations.
- **Aucun montant fixe** (Vincent, 2026-10-19). Ni 250 $, ni 5 $, ni seuil de perte de 25 % : ni dans le contrat,
  ni dans le code.
- **Aucun arrêt automatique.** L'arrêt automatique de R4 (25 % de perte sur `C_micro`) est remplacé par le
  disjoncteur manuel de Vincent. Aucun autre n'est ajouté.
- **La base du risque ne change pas.** Le pourcentage du risque maximum porte sur le capital alloué, comme
  aujourd'hui.
- **xyz** reste hors exécution, comme aujourd'hui. Aucune déclaration nouvelle n'est nécessaire.
- **Les quatre gestes** (Close, Move stop, Move Target, Reduce) sont validés ensemble. Aucune permission par geste.
- **La machine éphémère** est réutilisée telle quelle, avec ses plafonds (§6).

## 3 · Le code qui manque, et seulement lui

### M1 — Le réseau autorisé, de bout en bout, dans un seul circuit

*Aujourd'hui.* Le GO nomme déjà son réseau, mais le code refuse tout autre que Testnet (`campaign.py` : « the GO
names another network than Testnet »).

*Ce qui est déjà juste.* Le transport (`machine/hl_transport.py`) est indexé par réseau et refuse le Mainnet sans
`i_know_this_is_real`. Les appels du négociant passent tous par lui et ne dépendent que d'une constante
(`momentum_trader.py:40`) :
- la cotation à l'envoi et l'ordre ;
- la marge ;
- les protections ;
- le suivi ;
- les gestes ;
- le funding.

L'ordre approuvé refuse déjà une fiche dont le réseau ou le compte diffère du transport
(`l4/approved_order.py`). La place d'enregistrement d'un trade connaît déjà `Hyperliquid Mainnet`
(`record.VENUES`, décision Vincent 2026-09-30) : un trade Mainnet y devient mesurable, sans changement.

*Ce qui ne l'est pas.* Le reste du parcours commun lit Testnet en direct, hors du transport, par sept lecteurs
construits séparément :
- le lecteur du service d'approbation ;
- `market.py` ;
- `web.py` ;
- `profile.py` ;
- `trades.py` ;
- `order_funding.py` ;
- celui de l'éditeur de stratégies ;
- plus deux adresses Testnet écrites dans le JavaScript des pages : le flux de prix et les bougies.

Ces lecteurs servent la cotation de l'Approve et du Confirm, la page du compte et Positions, les ordres qui
reposent, les gestes, le résultat et le Journal. L'identité d'une proposition exécutable est aussi « testnet » à
plusieurs endroits : `testnet.is_testnet`, `rendering.est_testnet`, `trader._is_order`, le refus « Mainnet is out
of this mandate » de `web_decide.py`. Relevé : environ 46 sites dans 25 fichiers, 33 avec les libellés
(Annexe B).

*Le lot.*
- **Un seul lecteur d'information par réseau**, fabriqué une fois, choisi par le GO en vigueur. Les sept lecteurs
  et les deux adresses du navigateur le remplacent par lui. Le prix des niveaux reste celui du Mainnet, comme
  aujourd'hui.
- **Une identité de réseau**, au lieu de « testnet » : une proposition est exécutable sur le réseau du GO. Le
  journal, le registre des trades et l'état restent séparés par réseau : `testnet/` aujourd'hui, `mainnet/` à
  côté.
- **Une entrée, sans valeur par défaut** : le réseau du GO. `mainnet` exige `i_know_this_is_real`, la clé
  d'agent du compte Mainnet et la porte de retrait rejouée.
  - Le refus « another network than Testnet » devient : « un réseau non déclaré, ou Mainnet sans
    consentement ».
  - Les règles propres à Testnet ne s'appliquent qu'à Testnet : l'écart de 1 % à l'envoi, l'alerte d'écart de 2 %
    sur un trade ouvert, le prix Testnet hors des niveaux, l'exclusion des trades Testnet du risque Mainnet
    (`risk.on_testnet`).
  - Le refus des marchés xyz, écrit aujourd'hui « on Testnet », vaut sur les deux réseaux.
  - Sur Mainnet, la cotation, l'ordre, les protections, le suivi et le résultat lisent le même réseau.
  - Les libellés « Testnet » des pages et des messages deviennent le nom du réseau, sans texte nouveau. Une
    mention devenue fausse sur Mainnet disparaît sur Mainnet : « Testnet funds — no real capital » dans la fiche
    scellée. Les références visuelles Testnet ne changent pas. Les écrans Mainnet, qui ne diffèrent que par ces
    mots, sont montrés à Vincent en captures avant le dossier (§8).
  - Les unités et la clé : un fichier d'environnement et une clé d'agent par réseau, sur le modèle de
    `momentum_testnet_key.sh`. La clé Mainnet n'est déposée qu'au GO de capital. Toute PR `deploy/` est ratifiée
    par Vincent.
- **L'invariant des positions admises, écrit en test.** Après l'expiration du GO, une empreinte différente ou un
  réseau changé :
  - une position admise garde sa protection, son suivi, ses quatre gestes et sa fermeture ;
  - une position ouverte sur un réseau est toujours gérée sur ce réseau, jamais sur l'autre ;
  - seule une **nouvelle** entrée est refusée.
- **La preuve de Close.** Chaque envoi de fermeture, Reduce compris, inscrit au journal :
  - le prix médian de référence lu pour cet envoi ;
  - la limite calculée sur ce prix (1 %, la règle du SDK) ;
  - son identifiant d'ordre.

  Le fill se lit ensuite sur l'exchange : à la limite ou mieux (au-dessus pour une vente, au-dessous pour un
  achat). Aujourd'hui, le SDK calcule cette limite sans la rendre (`market_open`) : la preuve ne serait pas
  lisible.

*Niveau et preuve.* Niveau « testnet » de `docs/LIVRAISON.md`. Les tests tombent sans le changement :
- Mainnet refusé sans consentement ;
- un réseau non déclaré refusé ;
- chaque étape lit le réseau du GO ;
- Testnet inchangé (suites existantes vertes) ;
- l'invariant des positions admises ;
- le journal de Close.

Les mutations ciblées sont tuées (`scripts/mutate_execution.py --check`).

*Taille, une estimation.* 600 à 900 lignes, tests compris, 4 à 6 PR :
- le lecteur commun et ses raccordements ;
- l'identité de réseau ;
- le GO, l'invariant et la preuve de Close ;
- les libellés ;
- les unités, par une PR `deploy/`.

### M1b — Le Profil, seule source des paramètres économiques

*Ce qui est déjà juste* (vérifié dans le code le 2026-10-19). La taille d'un ordre lit le Profil au moment où ses
chiffres sont calculés (`profile.attach`, `testnet.size_at`, `quotes.quote`) :
- le risque est le plus petit de deux montants : celui de la stratégie, sa fraction de risque du **capital
  alloué**, et le risque maximum par trade du Profil, en dollars ou en pourcentage du capital alloué ;
- la valeur de la position est plafonnée au capital alloué ;
- sans capital alloué ou sans risque maximum : « Allocated capital not set », aucun chiffre, aucun ordre ;
- aucun montant fixe de capital, de risque ou de perte n'est dans ce chemin.

Le levier (au plus 10×, liquidation au-delà du stop), le notionnel minimal de Hyperliquid et les contrôles de
marge sont des protections, pas des paramètres économiques. Ils restent.

*Ce qui ne l'est pas : trois restes d'avant le Profil sur le parcours, et un texte faux.*
1. **Le capital de référence de l'administration** (`capital.json`, saisi dans l'ancienne administration
   Momentum, `record.write_capital`).
   - Le moteur n'émet aucune recommandation sans lui (`strategies/engine._capital` : « the reference amount is
     not entered »).
   - Il dimensionne leur lecture de référence, les chiffres « Reference ».
   - C'est un second montant économique, hors du Profil, dont dépend tout le parcours.
2. **Des montants de repli sur ce capital de référence**, quand un chiffre n'a pas de capital alloué : la part du
   risque déclarée après le fill (`trader._allocated_of`), la carte Telegram (`telegram.py`), la page de décision
   (`web_decide.py`), la carte du marché (`market.py`).
3. **Une fraction de risque par défaut de 1 %** (`profile.DEFAULT_FRACTION`, `testnet.RISK_FRACTION`) pour un
   plan qui n'en porte pas. Les recommandations portent toujours la fraction de leur stratégie ; seuls les
   anciens plans Momentum l'atteignent.
4. **Un texte faux dans le Builder.** L'aperçu d'une version dit « the trader applies 1 % » et la marque « Not
   executable today » au-delà (`strategies/limits.EXECUTION`, `composer.statuses`). En réalité, le négociant
   applique la fraction de la stratégie, plafonnée par le Profil. Le texte décrit une ancienne limite qui
   n'existe plus sur les ordres.

*La correction, sans champ nouveau : on retire.*
- **La lecture de référence lit le capital alloué du Profil.** `capital.json` et son champ d'administration sont
  retirés. Les recommandations déjà émises gardent les chiffres enregistrés à leur émission. Effet visible : les
  montants « Reference » des nouvelles recommandations suivent le capital alloué.
- **Les replis sont retirés.** Un chiffre sans capital alloué est dit inconnu, jamais calculé sur un autre
  capital.
- **La fraction par défaut est retirée du chemin d'ordre.** Un plan sans fraction de risque n'a pas de taille.
  Les anciens plans Momentum ne sont pas exécutables sur Mainnet : seules les recommandations ont l'identité de
  réseau de M1.
- **Le motif « the trader applies 1 % » est retiré** de l'aperçu du Builder, comme son « Not executable today »
  pour ce seul motif. Le motif de distance du stop reste.

*Preuve.* Les tests tombent sans le changement :
- changer le Profil change la taille de l'ordre suivant, sur les deux réseaux ;
- sans Profil, aucun chiffre ni ordre ;
- la présence, l'absence ou la valeur de `capital.json` ne change ni une émission, ni un chiffre, ni un ordre ;
- aucun repli sur un autre capital ;
- une stratégie à plus de 1 % est exécutable, plafonnée par le risque maximum du Profil.

*Taille, une estimation.* 200 à 350 lignes, 2 PR.

### M2 — Le catalogue de mutations du chemin d'ordre actuel

*Aujourd'hui.* `scripts/mutate_execution.py` mute la machine du canary de septembre (`research/machine/`, l4, 946
mutations, rapport `docs/machine/MUTATION-EXECUTION.json` mesuré sur `dbd60702`) et `margin.py`. Il ne mute ni
`momentum_breakout/trader.py`, ni `testnet.py`, ni `moves.py`, ni `research/exit_rules.py`, ni le passage du devis
à l'ordre (`web_decide.py`), ni le raccordement de M1.

*Le lot.*
- Les mutations de ces fichiers, chacune avec le test qui doit la tuer, et leurs suites portées dans `CARRIED`.
- Les survivantes sont adjugées comme le 2026-09-22 : tuées par un test, ou équivalence démontrée.
- Une survivante qui révèle un défaut du code est corrigée par une PR ordinaire, test d'abord. Cela change le code
  exécuté (§4).

*Niveau.* Sans capital (outillage). Construit hors ligne, en parallèle de la validation Testnet.

*Taille, une estimation.* De l'ordre de 80 à 120 mutations, 700 à 1 100 lignes, 3 à 4 PR. Le nombre réel suit
le code, pas l'estimation.

### M3 — L'entrée préparée : une limite qui repose, ou un envoi après le déclencheur

> **Révision 3 RATIFIÉE par Vincent le 2026-10-19** (« OK ratifié par moi »), sur la tête `d90815f7` de la PR #1053,
> après la revue indépendante favorable du même jour — **budget et ligne d'arrêt au jour 22 compris**. La ratification
> autorise la construction de M3 (lots P1 – P5) sous `docs/LIVRAISON.md`, M1 et M2 étant mergés. Elle ne donne aucun GO
> de mesure, Testnet, Mainnet, déploiement, compte ni capital : chacun reste nommé au §8.
>
> **Révision 4 — l'extension « niveaux identifiables » — RATIFIÉE par Vincent le 2026-10-21, budget inclus**, sur la
> tête `962a7f8f` de la PR #1086. L'extension (lots N2 – N4) suit l'intégration des surfaces de l'entrée préparée (P4),
> même propriétaire, dans le périmètre prévu ; la ligne d'arrêt reste le 2026-11-10 et les preuves finales sont
> préservées. Cette ratification ne valide pas les écrans encore en attente (UX-P) et ne donne aucun GO de mesure,
> Testnet, Mainnet, déploiement, compte ni capital.

*Ajouté en révision 3 (brief de Vincent du 2026-10-19 ; restitution consolidée de Fable
`openinterests-reviews/35-prepared-entry/`, README et onze planches). Vincent lève pour ce seul chantier l'exclusion
« toute nouvelle fonctionnalité » du §0 ; M3 n'ouvre aucun autre chantier produit. Les faits de code cités sont
vérifiés sur `f0b99d03`.*

*Le résultat.* Vincent prépare et confirme une entrée à l'avance ; l'application attend ce que la stratégie prévoit,
pose ou envoie l'ordre qu'elle prévoit, protège la position et le tient informé. **Deux décisions, portées par la
version dans le Builder, une fois** : **quand envoyer** — à la confirmation (le setup est valide), ou après le
déclencheur de la version (la clôture de l'unité d'entrée qui passe le critère *Entry*) — × **comment entrer** — à
l'instant, borné par un prix maximal (IOC, le comportement d'aujourd'hui), ou par une **limite persistante au prix
confirmé** (GTC), qui repose jusqu'à son fill, son annulation, son échéance ou l'invalidation prévue. Trois intentions
de stratégie en découlent, aucune présumée plus rentable, jamais changées l'une en l'autre par l'application :
- **repli sur setup valide (A)** : la limite posée à Confirm ;
- **cassure ou confirmation (B)** : à la clôture déclenchante, une entrée à l'instant dans des plafonds (prix maximal,
  quantité plafond, risque maximum) ;
- **cassure puis retest (C)** : à la clôture déclenchante, la limite au prix confirmé est **posée** ; si le marché est
  au-delà elle repose, s'il revient au prix ou mieux elle remplit, sinon elle attend — **jamais une entrée immédiate
  plus chère**, et le prix confirmé ne poursuit pas le marché.
Le parcours immédiat d'aujourd'hui (confirmation + à l'instant) est **inchangé** ; une version en service garde son
comportement jusqu'à un Apply explicite. Rien n'est posé sur Hyperliquid avant une clôture déclenchante : une limite
d'achat au-dessus du prix remplirait. **Une limite unique** pour cette livraison ; les achats répartis sur plusieurs
niveaux sont une extension distincte, nommée, ni construite ni imposée.

*Comment ces intentions s'expriment avec les règles existantes.* L'entrée d'une version porte déjà `kind`
(`confirmation` | `trigger`), `timeframe`, `wait`, `max_over` et les critères de rôle *Entry* (cassure du plus haut de
N bougies, clôture au-dessus d'une EMA, un critère propre) ; M3 lui ajoute un attribut `order` : `once` (implicite
aujourd'hui) ou `limit` avec un prix **connu et confirmé à Confirm, jamais calculé plus tard** — « at B » ; « the breakout
level », le niveau du déclencheur tel qu'il est lu à Confirm, **figé** (s'il a bougé quand la clôture déclenche, la
limite confirmée reste, jamais déplacée en silence) ; « N % under the close », sous la clôture de confirmation —
« N % sous la clôture de déclenchement » est hors de cette livraison, nommée — et une durée de repos : la validité du
plan, comptée depuis la pose. Le catalogue des déclencheurs n'est pas élargi par la révision 3 (la révision 4 l'étend aux niveaux identifiables,
ci-dessous, sous sa propre ratification) ; le prix de la limite ne crée aucun niveau nouveau. La feuille Entry du Builder porte les deux décisions (Send · Order) ; la page
Trade présente directement le plan qui en résulte, sans questionnaire quotidien ni option de plus.

*Les garanties, par état et non par parcours — A, B et C, avant et après la pose.* Autorisation en attente (rien
sur l'exchange) : identité scellée ; compte dans « un trade par marché » (`held_for`, et Confirm refuse une seconde
autorisation sur le marché) ; sa marge soustraite de la marge libre à tout Confirm suivant ; un Profil incompatible la
révoque avec son motif ; rien à protéger ; survit au redémarrage ; révoquée par Cancel, la fin de l'attente, une
invalidation, une version retirée, un GO clos. Ordre au carnet (A dès Confirm, C après la clôture) : compte dans « un
trade par marché » (`why_no_trade`, `consumption._ancrage_l1`) ; sa marge tenue par l'exchange ; le stop attaché au
parent part **avec la pose**, à Confirm pour A et à la clôture déclenchante pour C ; chaque fill lu est protégé pour la
quantité remplie ; en panne, identique pour A et C ; annulé vérifié (fills croisés comptés) ; sans réponse, marché
indéterminé et sortie reduce-only permise ; à toute sortie, reliquat annulé dans le même cycle sans attendre ; un
Profil incompatible l'annule, vérifié, avec son motif, jamais redimensionné. Position : comme aujourd'hui.

*Le parcours quotidien* : ouvrir → ajuster Entry, si on veut (feuille bornée au plan) → Approve → Confirm. La condition
se lit dans Why, le prix se règle par Entry, stop, Target et risque gardent leur place, **une échéance affichée à la
fois** (la fin de l'attente ; puis, l'ordre posé, la validité depuis la pose). Les états distinguent l'attente du
déclencheur (Waiting, Prepared : rien sur l'exchange), l'ordre au carnet (Order resting : accusé relu) et la position.
Puis, sans aucune touche : attente → exécution (la pose, le fill, la protection) ou attente → annulation (le geste,
l'échéance, une invalidation, une version retirée, un GO clos, un Profil incompatible). Aucune phrase explicative
permanente, aucune répétition des plafonds, aucun écran pour expliquer le mécanisme.

*Le contrat de l'autorisation* (la fiche scellée et hashée de `intentions.jsonl`, trois champs de plus : `send_after`,
`order`, `tif` ; absents = parcours immédiat, inchangé octet pour octet) : réseau, compte, marché, sens ; version et
configuration (après déclencheur : l'identité de la configuration armée) ; la condition d'envoi (aucune, ou la clôture
de l'unité d'entrée qui passe le critère *Entry*) ; l'ordre (à l'instant, ou limite) ; `limit_px` (limite : **le prix
exact**, fixé à Confirm ; à l'instant : le prix maximal, Long, ou minimal, Short) ; `quantity` (limite : exacte, risque ÷
|prix − stop| ; à l'instant : plafond = risque maximal ÷ |prix plafond − stop|) ; `risk_to_stop` (à l'instant : un
**maximum**, jamais une dépense — à l'envoi quantité = min(plafond, risque max ÷ |limite − stop|), donc risque réel ≤
maximum : plafond 11,41, stop 10,42, risque max 5,00 → 5,05 AVAX ; à 10,95, 5,05 AVAX et 2,68 $, jamais 9,43 ; limite :
le risque du Profil au prix de la limite) ; stop (niveau, ou règle gelée quand il dépend du fill) ; Target (niveau ou
règle, calculée à la limite pour une limite) ; `not_after` (A : validité de la recommandation ; B et C : la fin de
l'attente, puis pour C la validité comptée depuis la pose). Long : limite ≤ plafond, stop < limite ; Short : limite ≥
plancher, stop > limite ; les trois bornes tiennent ensemble. Un `cloid`, un envoi au plus (`_refuse_a_known_identifier`) ;
l'envoi réel est `dans_les_plafonds` (`l4/approved_order.py`) ; un ordre inadmissible à l'envoi (prix au-delà du
plafond, configuration invalidée, marché occupé, version hors service, RR, marge) est refusé avec son motif ; un ordre
au carnet devenu inadmissible est annulé avec son motif ; jamais transformé ; rejet, annulation, expiration, fermeture
n'autorisent aucune tentative sans nouvel Approve → Confirm. Ce qui n'est pas déterminable avant le déclencheur pour
une entrée à l'instant — prix, quantité exacte, Target en R, RR effectif, stop quand il dépend du fill — est borné par
ces plafonds, et rien d'autre ; pour une limite, tout est déterminé à Confirm.

*La vie de l'ordre* (restitution §4, à construire telle quelle) : « resting ✓ » seulement sur l'accusé relu ; les
fills sont lus par `oid` à chaque réconciliation et **chaque quantité remplie est protégée** (le stop suit la quantité
réelle : `_protect`), la Target reposée à chaque accroissement pour la quantité tenue (`_target_again`) ; **fills
successifs acceptés jusqu'à la fin de l'entrée** (fill complet, échéance, annulation vérifiée, invalidation, retrait
de version, GO clos, sortie), où R et risque initial se figent sur la moyenne et la quantité finales ; la règle après
fill compte depuis le premier fill ; **à toute sortie (stop exécuté, Close, Reduce, règle), l'annulation du reliquat
et la sortie partent dans le même cycle, et la sortie n'attend jamais la réponse de l'annulation** (reduce-only, sur
une lecture fraîche) — le défaut actuel de `_exit` (seuls les ordres reduce-only sont annulés, `trader.py:1000-1003`)
devient un test avant d'être corrigé ; le stop reste tant que la position n'est pas lue à plat ; « closing » tant que
le reliquat n'est pas lu terminal ; un fill tardif est fermé au marché reduce-only, jamais re-protégé ; « Closed » à
plat et reliquat terminal ; une annulation sans réponse rend le marché indéterminé **sans** interdire la sortie
reduce-only (règle du 2026-09-02), la protection intacte, la réconciliation concluant par `orderStatus(cloid)` ; un changement du Profil ne
redimensionne jamais une autorisation — devenue inadmissible, elle est révoquée avec son motif ; un ordre au carnet et
une autorisation B comptent dans « un trade par marché » et dans les contrôles de marge (engagements lus dans
`intentions.jsonl`, marge réservée par Hyperliquid mesurée au lot P1) ; une autorisation survit au redémarrage du
négociant (la règle « confirmed while the trader was not running » ne s'applique qu'au parcours immédiat) ;
`modify` et le dead man's switch de Hyperliquid (il annule les stops) ne sont pas utilisés.

*Panne : un choix de risque (D5, décidé par Vincent le 2026-10-19).* Fermer l'application ne change rien. Service
arrêté : l'ordre A reste au carnet (GTC, sans expiration côté exchange) et le stop est posé par le service ; un reboot
du VPS ne redémarre pas le négociant (unité jamais activée, clé en mémoire). **L'option à éprouver : le stop attaché
au parent** — l'ordre A part avec un enfant SL (`bulk_orders`, `grouping: normalTpsl`, déclencheur marché au niveau du
stop, taille fixe = celle du parent, `cloid` à nous, journalisé `stop` sur l'accusé), posé par Hyperliquid au fill
complet ou quand un parent partiel est annulé pour marge insuffisante (doc), que `_protect` lit comme un stop qui
convient ou remplace nouveau-d'abord. Limites démontrées : rien au fill partiel tant que le parent vit ; annulé
quand **nous** annulons un parent partiel — donc notre stop repose pour la quantité remplie avant que le reliquat
soit annulé ; marché à 10 % de glissement ; le statut de l'enfant avant le fill n'est pas documenté et un statut
inconnu rend le marché indéterminé. L'épreuve : au lot P1 sans remplissage (`oid` et statut de l'enfant, son sort à
l'annulation du parent), en V8 – V9 avec remplissage (pose au fill complet, délai). **Si l'épreuve échoue, aucun
repli automatique** vers la protection à la reprise seule : le lot s'arrête sur un rapport — le résultat et le
changement de risque — et Vincent décide. Résiduel de l'option : un fill partiel pendant un arrêt. Une échéance
passée pendant l'arrêt est annulée à la reprise ; B n'envoie rien sur une clôture passée. Reprise :
réconciliation, aucun doublon, stops lus jamais annulés en bloc ; pas de dead man's switch.

*Les lots et leurs preuves* (tests qui tombent sans le changement, mutations ciblées tuées, niveau « testnet » de
`docs/LIVRAISON.md`) :
- **P1 contrat et port** — champs scellés, `tif`, fin d'entrée au journal du négociant, stop attaché au parent, et
  les mesures **sans remplissage** sous un **GO de mesure** minimal et distinct (`/checkpoint` sur le code de P1 : un
  ordre GTC loin du prix avec son enfant, relu puis annulé, une journée ; un tel ordre peut quand même remplir, le
  négociant tourne, un fill serait une position admise et protégée) : marge réservée par un ordre au carnet, `oid`
  et statut de l'enfant avant le fill, son sort quand le parent est annulé. Les mesures **avec remplissage** (délai
  fill → stop, pose de l'enfant au fill complet, protection au fill partiel) ne se lisent qu'en V8 – V9 ; un ordre
  loin du prix ne permet pas de les revendiquer. Aucun ordre réel avant l'un de ces GO. Preuves : fiche A/B validée
  et hashée ; GTC pour A, IOC inchangé pour l'immédiat et pour B ; `expires_after` toujours remis à `None` ; scène
  « repose · fills successifs · annulation croisant un fill · annulation sans réponse pendant Close » ; les trois
  bornes tenues ensemble, Long et Short ;
- **P2 vie de l'ordre A** — états, expiration, invalidation, retrait, GO, Profil, reliquat annulé avant toute sortie,
  Target par accroissement, R à la fin, reprise, messages ; mutations « sortie sans annuler le reliquat », « R figé au
  premier fill », « annulation crue sans lecture » tuées ;
- **P3 après le déclencheur (B et C)** — enregistrement « waiting » d'une configuration armée (même schéma de
  recommandation), page Waiting, Approve → Confirm (plafonds pour une entrée à l'instant, prix exact pour une
  limite), à la clôture : envoi à l'instant dans les plafonds **ou pose de la limite GTC au prix scellé**, sans second
  clic, puis la vie de l'ordre au carnet de P2 ; révocation ; « un trade par marché » sur les autorisations ; preuves :
  prix limite atteint avant le déclencheur, rien n'est envoyé ; déclencheur confirmé et marché au-delà de la limite,
  ordre au carnet sans achat plus cher ; retour au prix, fill puis protection ; annulation avant le déclencheur et
  après la pose ; expiration et invalidation dans les deux états ; Long et Short ; mutations « plafond ignoré »,
  « envoi sur une clôture passée », « limite transformée en entrée immédiate » tuées ;
- **P4 surfaces** — la feuille Entry du Builder en deux décisions (Send · Order, le prix de la limite, la durée de
  repos), la feuille Entry sur la page Trade, Positions › Orders (groupe, pas de page), Telegram (le message
  du trade édité ; une version existante ne change pas sans Apply),
  la simplification décidée par Vincent le 2026-10-19, portée sur les vrais écrans, aucun champ supplémentaire (la
  ligne Entry avec un chevron ; la condition dans Why, le prix dans Entry ; aucune phrase explicative ni répétition ;
  position et reliquat distincts dans le bloc existant ; des états qui distinguent l'autorisation en attente de l'ordre
  réellement au carnet ; Cancel seul ; le comptage des positions sans stop gardé dans le résumé de Positions ; aucune
  répétition entre Why, Entry, le bouton et la ligne d'état ; pendant l'attente au carnet, Stop et Target montrent les
  niveaux prévus sans les présenter comme posés ; aucun champ ni paragraphe supplémentaire), fixtures
  et références après UX-P, auto-revue de product designer ;
- **P5 preuves de bout en bout** — catalogue de mutations réancré (M2 d'abord), scénarios V8 – V13 (§5), dossier.

*Fichiers et propriétaire.* `machine/l4/intention.py`, `proposal.py`, `approved_order.py`, `service.py`, `reponse.py` ;
`machine/execution.py` (aucune modification attendue : une scène de test) ; `momentum_breakout/trader.py`,
`testnet.py`, `quotes.py`, `web_decide.py`, `web.py`, `trade_view.py`, `trades.py`, `ui.py` ; `strategies/engine.py`,
`armed.py`, `builder_page.py`, `configuration.py`, `composer.py` ; `recommendations.py`,
`recommendations_telegram.py` ; `scripts/mutate_execution.py`. Aucun fichier `deploy/`, aucun service nouveau, aucun
second exécuteur. **Un seul propriétaire, Opus, après le merge de M1 (#1048 – #1051) et de M2 (#1052)** : aucune
branche M3 avant, jamais deux branches sur un même fichier.

*Bornes propres à M3* (en plus des permissions du §8) : le type de l'ordre d'entrée n'est modifiable que **dans M3**
et seulement par l'attribut `order` d'une version que Vincent applique — l'entrée à la confirmation à l'instant
reste une limite IOC exécutée dans l'instant, reliquat annulé ; aucun réglage utilisateur de la politique des fills ;
une limite unique ; aucune poursuite du prix, aucun réarmement, aucune tentative illimitée ; aucun élargissement du
catalogue des déclencheurs ni des niveaux hors l'extension de la révision 4, une fois ratifiée ; aucune transformation d'une intention en une autre ; aucune nouvelle
page, statistique ou panneau ; aucun texte explicatif permanent ; une échéance affichée à la fois ; aucune référence
visible figée avant UX-P. Escalade anticipée, seuls motifs : un fait du code qui contredit ce chantier (fichier et ligne), la mesure du
lot P1 qui invalide la politique des fills (D1), un changement de périmètre, de budget ou d'autorité, la ligne
d'arrêt.

*Taille, une estimation.* 2 500 à 3 550 lignes (code et tests), 15 à 21 PR, 11 à 16 jours ; marge 1,5× ; **ligne
d'arrêt au jour 22** depuis le premier commit de P1 — **une modification du budget soumise à ratification** (jour 20
dans les révisions précédentes, +150 à +250 lignes du modèle corrigé) ; sans elle, la ligne d'arrêt reste au jour 20. Checkpoints de Vincent, seuls : la ratification de cette
révision ; **UX-P** (écrans réels de P2 et P4, avant tout figement de référence) ; le GO Testnet de V8 – V13 (§5). Pas
de retour par lot ni par test.

*Arbitrages* (restitution §11). Décidés par Vincent le 2026-10-19 : D1 fills successifs jusqu'à la fin de l'entrée
; D2 la feuille Entry sur la page Trade dès
la première livraison, bornée au plan ; D3 M3 fait partie du premier usage Mainnet, donc de `F` ; D4 M3 après M1 et
M2, avant la campagne de mutations sur `F` ; D5 le stop attaché au parent, à éprouver, sans repli automatique ; le
modèle en deux décisions, « déclencheur puis limite persistante » compris, une limite unique.
Aucun repli automatique d'aucune sorte : une fragilité révélée par V9 ou V13 produit un rapport et une décision de
Vincent. **Aucun arbitrage matériel ne reste.** Les actes de Vincent : la ratification de cette révision sur sa tête —
qui porte aussi **la modification du budget : la ligne d'arrêt du jour 20 au jour 22** ; le GO
de mesure sans remplissage ; le GO Testnet de V8 – V13 ; sa décision sur le changement de risque si l'épreuve de
l'option 1 échoue.

*Extension de la révision 4 — les niveaux identifiables (ratifiée le 2026-10-21, tête 962a7f8f, PR #1086).* Origine : la recherche de
Vincent, le cadrage d'Opus (`openinterests-reviews/37-trigger-levels/README.md`, 1639ae8 : le code vérifié, le
réutilisable, ce qui manque), l'évaluation indépendante de Fable (révision 2, e9e405c : le critère vivant sous un
plafond figé est le contrat ratifié, pas un défaut ; la préparation se juge par élément ; les libellés gardent leur
origine), et les décisions de Vincent du 2026-10-21.

*Le résultat.* Le déclencheur d'une attente peut nommer un **niveau identifiable** : le point B de la structure
confirmée ; un **niveau fixe d'une période** — l'ouverture (Open, fixe dès l'ouverture, même quand la période est en
cours) et les Previous High, Low et Mid d'une période terminée, du 4H à l'annuel ; le **dernier pivot confirmé** de
l'unité (force 2, 3 ou 5, connu à la clôture qui le confirme). L'événement est celui qui existe : une clôture de
l'unité d'entrée au-delà du niveau. La façon d'entrer est celle de M3, inchangée : à l'instant dans les plafonds (B),
ou la limite au prix confirmé posée à la clôture (C). **Les familles mobiles — les extrêmes de N bougies et l'EMA —
gardent leur critère évolutif, avec le plafond d'exécution figé à Confirm** (le contrat ratifié de la révision 3) :
aucune option de gel, aucun champ. Le besoin « un plan sur un niveau connu » est servi par les niveaux identifiables :
**valeur et origine conservées jusqu'à l'échéance de l'attente** — un « Previous week high » confirmé la semaine du
13 octobre déclenche sur cette valeur après le lundi suivant, libellé sur sa semaine d'origine par le libellé existant,
et la nouvelle valeur de la définition ne déclenche pas.

*Garanties.* Le niveau confirmé est le seul qui déclenche une attente autorisée sur un niveau fixe. La préparation se
juge **par élément, jamais par le seul état** de la matrice : Open et Previous High/Low/Mid sont préparables ; Current
High/Low/Mid ne le sont pas (ils bougent pendant l'attente) et restent disponibles au chemin immédiat ; un pivot ne sert
qu'une fois confirmé. Plafonds, quantité, risque et RR minimum restent scellés comme en P3 ; les versions et
autorisations existantes ne changent pas, octet pour octet : les nouveaux choix ne valent que pour une version que
Vincent applique. Hors périmètre, nommés : les zones d'offre et de demande (aucune définition objective livrée), tout
classement de rentabilité entre familles, tout renommage d'un extrême de N bougies en « résistance », l'empilement de
confirmations.

*Surfaces, sans sélecteur nouveau ni phrase permanente.* La feuille Entry du Builder, une fois : le segment Trigger
propose, en plus de N-candle high et EMA, « Close beyond B » (configuration en structure seulement), « Close beyond a
key level » (période et élément, parmi les seuls niveaux fixes, pour ce choix seulement), « Close beyond the last
pivot » (unité et force). **Why distingue par le contenu existant** : la règle pour un indicateur évolutif (« 1H close >
6-candle high », le chiffre figé étant le plafond), le niveau et son prix pour une référence fixe (« 4H close >
Previous week high · $3.50 ») ; le graphique trace le niveau fixe à sa valeur. Les mots exacts se jugent sur les écrans
réels, dans la validation groupée des surfaces (UX-P), sans checkpoint de plus.

*Lots, après P4 mergé, même propriétaire, jamais deux branches sur un même fichier* : **N2 niveaux** —
`trigger_level` étendu à B, aux niveaux fixes et au dernier pivot confirmé, la règle par élément, les deux comparaisons
« clôture au-delà de B » et « au-delà du dernier pivot confirmé », la valeur et l'origine scellées à la proposition
(`strategies/arming.py`, `evaluate.py`, `sweep.py`, `engine.py`, tests) ; **N3 feuille et mots** — Builder, Why, ligne
Entry, graphique (`builder_page.py`, `armed.py`, `trade_view.py`, `plan_chart.py`), rattaché à UX-P ; **N4 preuves** —
par famille fixe, une attente préparée, autorisée, déclenchée par une clôture au-delà de la valeur confirmée et
seulement par elle, la nouvelle valeur après changement de période ne déclenchant pas, le libellé gardant l'origine ;
un élément Current refusé à la proposition (aucune attente créée, motif lisible), Open accepté malgré l'état EVOLVING,
un pivot non confirmé jamais utilisé ; les familles mobiles sous le contrat ratifié, dans les deux sens (niveau qui
baisse : envoi borné ; niveau qui monte : refus dit au-delà du plafond) ; versions existantes inchangées ; mutations
tuées sur chaque garantie. Le « N1 » du cadrage n'existe pas : le contrat des familles mobiles est conservé.

*Budget de l'extension, une estimation* : 550 à 800 lignes (code et tests), 4 à 6 PR, 2,5 à 3,5 jours ; marge 1,5×.
M3 devient 3 050 à 4 350 lignes, 19 à 27 PR, 13,5 à 19,5 jours. **La ligne d'arrêt ne bouge pas : jour 22 depuis le
premier commit de P1 (e57d5f2d, 2026-10-20), soit le 2026-11-10.** Si elle est atteinte, **l'extension est retirée
en premier, jamais P5 ni les preuves finales** (catalogue de mutations réancré, V8 – V13 sous GO Testnet, dossier) ;
les scénarios V8 – V13 ne changent pas et ne sont pas réduits ; une version qui porte un niveau identifiable peut
s'y jouer, sans scénario ajouté ni trade forcé. Aucun checkpoint nouveau : N3 rejoint UX-P. Les actes de Vincent :
la ratification de cette révision 4 sur sa tête exacte ; rien d'autre ne change au §8.

## 4 · La provenance des preuves : le code exécuté et la tête finale

Deux objets, jamais confondus :
- **`E`, le code exécuté sur Testnet** : le SHA déployé par `/checkpoint` pour la validation ciblée, celui que
  nomme l'empreinte du GO.
- **`F`, la tête finale** : le SHA mesuré par la campagne complète de mutations et revu. Il contient au moins, en
  plus de `E`, le catalogue M2 et la révision du contrat.

**La règle de report.** Une preuve obtenue sur `E` vaut pour `F` si **ses composants pertinents sont inchangés**
entre les deux. Chaque scénario du §5 et chaque preuve du dossier nomme ses composants pertinents : les modules
qu'il exerce, ses pages et ses lecteurs.
- **Dans l'empreinte du chemin d'ordre** (`campaign.modules_digest()`, 185 fichiers : la clôture des imports du
  chemin d'ordre et les unités `deploy/`), chaque fichier a déjà son sha256. La comparaison se fait fichier par
  fichier entre les empreintes de `E` et de `F`.
- **Hors de l'empreinte**, une comparaison ciblée `git diff E F -- <fichiers>` suffit. Ce chantier touche les
  fichiers suivants hors empreinte :
  - `momentum_breakout/market.py`, `web.py`, `trades.py`, `order_funding.py`, `pages.py`, `watch.py`,
    `profile_page.py` ;
  - `strategies/edit_page.py` ;
  - les scripts `paper.py`, `momentum_trader_watch.py`, `recommendations_notify.py`, `approval.py`,
    `strategy_editor.py`.
- Si un composant pertinent a changé, par exemple à cause d'un correctif issu de M2, `F` est déployé par un nouveau
  checkpoint et seuls les scénarios qui l'exercent sont rejoués. Aucun nouvel outillage, aucun rejeu général.
- **Chaque preuve garde le SHA sur lequel elle a été obtenue.** Le dossier ne réécrit jamais une provenance.

**Les preuves de la campagne close** gardent leurs propres commits (bilan, §4). Par la même règle, elles ne se
reportent pas sur `F` : leur composant pertinent, `trader.py`, a changé depuis avec les lots 1a à 5 du chantier
swing. Les positions ouvertes pour V1 à V4
exercent de toute façon, sur `E`, l'entrée, la protection et le suivi. La campagne reste la preuve que ces
parcours ont tenu huit fois sur leur code d'alors.

## 5 · La validation Testnet ciblée — un GO de campagne, des scénarios déclarés

**Le cadre** : un GO de Vincent par `/checkpoint` sur `E`.
- Compte `0x2e50…6ba7`.
- Taille au risque du Profil.
- **Une fenêtre de sept jours au plus** : une borne, pas une durée minimale. La campagne se ferme dès que les
  scénarios exigés sont constatés.

**Les conditions d'arrêt** sont celles de la campagne close :
- une issue UNKNOWN ;
- une position non protégée ;
- un ordre différent des chiffres confirmés ;
- une empreinte différente ;
- le disjoncteur.

S'y ajoute **un geste dont l'état relu sur Testnet diffère de sa confirmation**.

Vincent fait chaque Approve, chaque Confirm et chaque geste. Claude relit chaque état sur Testnet
(`clearinghouseState`, `frontendOpenOrders`, fills, statut d'ordre).

| Scénario | # | Constaté quand, relu sur Testnet |
|---|---|---|
| Move stop, resserré | V1 | Un seul stop repose, au nouveau prix, sur toute la quantité ; l'ancien est annulé |
| Move Target | V2 | Une seule Target, au nouveau prix, sur toute la quantité |
| Reduce 25 % | V3 | Pour chaque envoi : le journal donne le prix médian de référence et la limite à 1 % de ce prix, l'exchange un fill reduce-only à la limite ou mieux, de la quantité confirmée. Stop et Target sont ramenés au reste |
| Close | V4 | Pour chaque envoi : la même preuve de limite et de fill. La position est à plat, plus aucun ordre ouvert |
| Sortie par l'invalidation de la thèse, sur une configuration représentative | V5 | Clôture vérifiée sous la règle → alerte « Thesis invalid » → position à plat → « Closed · Thesis exit » |
| Entrée sur une unité 1H, sur une configuration représentative | V6 | Une recommandation à entrée 1H approuvée, confirmée, envoyée, protégée |
| Sortie à la Target | V7 | La Target remplie en entier, la position à plat |
| Limite qui repose, Long et Short | V8 *(M3)* | L'ordre lu dans `frontendOpenOrders` au prix et à la quantité confirmés ; aucun fill avant qu'il soit touché |
| Fill d'un ordre au carnet, partiel ou complet | V9 *(M3)* | Chaque quantité remplie protégée, délai fill → stop mesuré ; Target posée pour la quantité tenue ; puis expiration ou Cancel du reste, vérifié ; R figé à la fin de l'entrée |
| Entrée après le déclencheur | V10 *(M3, dépend du marché)* | Confirmée pendant l'attente ; rien sur Testnet avant la clôture ; envoyée après, dans les plafonds, sans second clic |
| Close ou stop avec un reliquat vivant | V11 *(M3)* | Le reliquat annulé d'abord ; aucune réouverture ; position à plat, plus aucun ordre |
| Redémarrage du négociant avec un ordre au carnet | V12 *(M3)* | État exact relu ; aucun doublon ; stops conservés |
| Cassure puis retest : la limite posée après le déclencheur | V13 *(M3, dépend du marché)* | Confirmée pendant l'attente ; rien sur Testnet avant la clôture ; la limite posée après, lue au carnet au prix confirmé alors que le marché est au-delà ; remplie au retour du prix, protégée — ou annulée ; Long et Short |

- **Le resserrement du stop, le déplacement de la Target, la réduction et la fermeture (V1 à V4) se jouent sur une
  ou deux positions.** C'est Vincent qui fait le geste ; ils ne dépendent pas du marché. Chacune de ces positions exerce aussi, sur `E`, l'entrée, la protection et le suivi.
- **Les configurations représentatives** de la sortie par la thèse et de l'entrée 1H sont celles que Vincent a
  actives dans le Builder pendant la fenêtre : il suffit qu'une porte une règle de sortie par la thèse, une autre
  (ou la même) une entrée sur une unité 1H. Si aucune ne les porte, le scénario est rapporté non exercé ; Vincent
  peut en régler une par un Apply ordinaire, sans nouvelle campagne. Aucune homologation économique, aucune
  autorisation par stratégie.
- **La sortie par la thèse, l'entrée 1H et la sortie à la Target (V5, V6, V7) dépendent du marché.** Aucun trade
  n'est forcé. Un événement qui ne survient pas dans la fenêtre est rapporté comme non exercé, au bilan comme au
  dossier, avec ses tests automatiques ; cette limite n'est jamais masquée.
- **La sortie à la Target (V7) est utile, pas exigée.** La Target est un ordre déclencheur côté exchange, comme le stop exercé sept fois.
  Son absence est une limite dite au dossier.
- **Les scénarios de l'entrée préparée (V8 à V13) se jouent après M3**, sous un GO de campagne distinct ou le même prolongé, avec les Approve, Confirm et
  Cancel de Vincent ; aucun trade forcé ; V10 et V13 dépendent du marché et ne sont jamais forcés. **Les mesures du lot P1** : sans remplissage (marge réservée par un ordre au carnet,
  `oid` et statut de l'enfant attaché, son sort à l'annulation du parent) sous un **GO de mesure** minimal et distinct — un
  ordre GTC loin du prix avec son enfant, relu puis annulé, une journée ; un tel ordre peut quand même remplir, le
  négociant tourne, un fill serait une position admise et protégée ; avec remplissage (délai fill → stop, pose de
  l'enfant au fill complet, protection au fill partiel) en V8 – V9 seulement. Aucune campagne n'est ouverte, aucun
  ordre réel avant l'un de ces GO. Le parcours immédiat est rejoué
  tel quel, références inchangées.

## 6 · La campagne complète de mutations, sur la machine éphémère existante

- **La machine** : celle de `docs/DEVBOX.md`, réutilisée telle quelle, avec ses plafonds (bail par défaut, maximum
  de 240 min, marge de nettoyage, plafond mensuel de 10 €) écrits dans `scripts/devbox/session.py`. Aucune règle
  nouvelle.
- **La durée** : une campagne n'est admise que si le bail restant couvre sa durée bornée **et** la marge de
  nettoyage. Le 2026-09-21, 946 mutations ont pris 2 h 11 sur 6 travailleurs. Avec M2, si la durée estimée par un
  échantillon dépasse ce que le bail admet, la campagne se fait en deux sessions, chacune nettoyée. Jamais une
  campagne tuée pour tenir l'heure.
- **Sur `F`**, le rapport est publié tel que mesuré, ses survivantes adjugées.

## 7 · Le dossier final, sur `F`

Dans l'ordre, chaque pièce nommant son SHA :
1. **le contrat de capital R5** décidé par Vincent (A1), hashé dans `docs/v5/FREEZE.json` ;
2. **le rapport de mutations sur `F`** (§6) ;
3. **les preuves Testnet**, chacune avec sa provenance (§4) :
   - le bilan de la campagne close ;
   - le rapport de la validation ciblée, généré comme lui par `scripts/machine/campaign_review.py` ;
   - la règle de report de `E` à `F` vérifiée par l'empreinte ;
4. **l'état Mainnet relu**, en lecture publique, sans clé :
   - le compte (solde, positions, ordres) ;
   - l'agent autorisé et sa validité (`0x7f13…d941` lu le 2026-09-22, valide jusqu'en 2027-03) ;
   - la preuve que la clé d'exécution n'est pas la clé maître ;
5. **la revue indépendante** de `F` et du dossier ;
6. **le GO de capital de Vincent**, puis `/checkpoint` Mainnet : le dépôt de Vincent, relu, puis le premier
   geste réel.

Le format est celui du dossier du 2026-09-22 (`docs/machine/GATE-CAPITAL-2026-09-22.md`).

## 8 · Ordre, autorisations, budget, ligne d'arrêt

```
ratification de ce plan et A1 (Vincent)
  → M1 et M1b (construction autorisée par la ratification) → /checkpoint Testnet sur E (GO de Vincent)
       ├→ gestes et sorties, V1 – V7, sept jours au plus (GO de campagne de Vincent)
       └→ M2, hors ligne
  → M3 (après le merge de M1 et M2) → GO de mesure (Vincent) → UX-P (Vincent) → /checkpoint Testnet, entrée préparée V8 – V13 (GO de Vincent)
  → campagne de mutations sur F, M3 compris (GO de Vincent pour la machine éphémère)
  → dossier → revue indépendante → GO de capital (Vincent) → /checkpoint Mainnet
```

| Étape | Autorisation |
|---|---|
| Construire M1, M1b et M2, merger sous `docs/LIVRAISON.md` | la ratification de ce plan |
| Construire M3 (lots P1 – P5), merger sous `docs/LIVRAISON.md` | la ratification de la révision 3 |
| Construire l'extension « niveaux identifiables » de M3 (lots N2 – N4), après P4 | la ratification de la révision 4 — **donnée le 2026-10-21** |
| Figer une référence visible de M3 | la validation UX-P de Vincent sur les écrans réels |
| Les mesures sans remplissage du lot P1 (un ordre GTC loin du prix, relu puis annulé) | le GO de mesure de Vincent par `/checkpoint` |
| Déployer M3 sur Testnet, ouvrir les scénarios de l'entrée préparée (V8 – V13) | le GO de Vincent par `/checkpoint` |
| Déployer `E` sur Testnet, ouvrir la campagne des gestes et sorties (V1 – V7) | le GO de Vincent par `/checkpoint` |
| Créer la machine éphémère | le GO de Vincent |
| Une PR `deploy/` (unités, clé par réseau) | la ratification de Vincent, PR par PR |
| Les écrans Mainnet (libellés du réseau) | la validation de Vincent sur captures, avant le dossier |
| Modifier `docs/CONTRAT-CAPITAL.md` | la décision de Vincent sur A1 |
| Les valeurs initiales du Profil sur Mainnet | Vincent, dans le produit, avant le premier usage |
| Toute opération Mainnet, toute clé, tout dépôt | le GO de capital de Vincent |

- **Budget, une estimation** : M1 600 à 900 lignes, M1b 200 à 350, M2 700 à 1 100, soit 1 500 à 2 350 lignes ;
  10 à 14 PR ; 9 à 13 jours de construction, plus la fenêtre de marché. **M3** : 2 500 à 3 550 lignes, 15 à 21 PR,
  11 à 16 jours, marge 1,5×, comptés à part depuis le premier commit de P1 ; avec l'extension « niveaux
  identifiables » de la révision 4 (550 à 800 lignes, 4 à 6 PR, 2,5 à 3,5 jours, une fois ratifiée) : 3 050 à 4 350
  lignes, 19 à 27 PR, 13,5 à 19,5 jours.
- **Ligne d'arrêt** : jour 15 de construction pour M1 – M2, jour 22 pour M3, soit le 2026-11-10 (jour 20 → 22 ratifié avec la révision 3 ; **inchangé par la révision 4**, dont
  l'extension est retirée la première si la ligne est atteinte, jamais P5 ni les preuves finales), ou un second rouge d'une même cause. Dans les deux cas : rapport
  avec la tête exacte et ce qui manque, puis attente.

---

## Annexe A — Contrat de capital, révision R5 proposée : texte complet soumis à Vincent

*Si Vincent l'adopte, ce texte remplace `docs/CONTRAT-CAPITAL.md` en entier, invariants introductifs compris, et
son sha256 remplace l'ancien dans `docs/v5/FREEZE.json`. Il ne garde aucune clause de R4 qui le contredise :*
- *le plafond `B_acc ≤ 50 $`, inscrit parmi les invariants introductifs de R4 ;*
- *le capital financé `B0 ≤ 250 $` ;*
- *le micro-live d'un candidat V5.2, le stage S4 et le capital de référence `C_micro` dérivé d'un recensement de
  signaux ;*
- *la condition d'exécutabilité et la marge croisée au levier le plus bas ;*
- *l'arrêt automatique à 25 % de `C_micro` ;*
- *le « compte maître neuf ».*

*Ces montants venaient du cadre de recherche, pas d'une exigence du produit. La machine de recherche que R4
cadrait est close (PILOTAGE §1, 2026-09-24). R4 reste lisible par git (invariant 10/19 : une nouvelle version
hashée, jamais une retouche). R5 ne contient aucun montant : changer une valeur du Profil n'est pas une révision.*

---

> # Contrat de capital — gelé par hash (révision R5)
>
> *Les règles et les responsabilités du produit swing sur Hyperliquid Mainnet. Épinglé par sha256 dans
> `docs/v5/FREEZE.json` : toute modification **de ce texte** est une révision hashée décidée par Vincent. Les
> valeurs du Profil n'en font pas partie. R4 (micro-live V5.2) est remplacée en entier ; elle se lit par git.*
>
> ## Les trois invariants
>
> 1. **La clé d'exécution est une clé d'agent, jamais la clé maître.** Le refus du retrait par l'agent est
>    prouvé à chaque démarrage du négociant par la porte de retrait (`refused_permission`), jamais supposé.
> 2. **Le Mainnet exige un consentement explicite dans le code** (`i_know_this_is_real`, `machine/hl_transport.py`).
>    Le réseau est déclaré dans le GO et lu avant le premier ordre.
> 3. **Chaque ordre d'entrée est approuvé puis confirmé par Vincent.** Une stratégie recommande ; elle n'envoie
>    jamais.
>
> ## §1 · Le capital : qui décide quoi
>
> 1. **Le dépôt est le geste de Vincent**, par la clé maître, comme tout retrait. Ce que porte le compte
>    d'exécution est entièrement perdable : c'est la perte que Vincent accepte en déposant. La machine ne dépose,
>    ne transfère et ne retire jamais rien.
> 2. **Le compte d'exécution est dédié** : `0x2e50…6ba7`, sans autre activité.
> 3. **Les paramètres économiques sont ceux du Profil**, réglés par Vincent dans le produit :
>    - le **capital alloué** ;
>    - le **risque maximum par trade**, en dollars ou en pourcentage du capital alloué.
>
>    Les changer est un geste ordinaire, daté par le Profil. Ce n'est pas une révision de ce contrat. Aucun
>    montant de capital, de risque ou de perte n'est écrit dans ce contrat ni codé en dur.
>
> ## §2 · La taille et la marge
>
> 1. **Le risque d'un ordre** est le plus petit de deux montants : le risque de la stratégie, sa fraction de risque
>    du capital alloué, et le risque maximum par trade du Profil. Ce maximum est un plafond, pas le risque de
>    chaque trade. Sans capital alloué ou sans risque maximum : aucun chiffre et aucun ordre. Le Profil n'a ni
>    valeur par défaut ni montant de repli.
> 2. **La taille** est ce risque divisé par la distance au stop. La valeur de la position est plafonnée au
>    capital alloué, et elle est contrôlée au Confirm contre le solde du compte et la marge utilisable sur le DEX.
> 3. **La marge** est isolée par position, au levier le plus haut, au plus 10× et au plus le maximum du contrat,
>    dont la liquidation est au-delà du stop. Elle est relue après le fill, une fois la position protégée :
>    - **conforme** : la position est gardée ;
>    - **illisible** : elle reste inconnue, jamais « conforme », et elle est relue au cycle suivant ; le stop
>      protège déjà ;
>    - **non conforme constatée** : seule cette lecture déclenche la fermeture, avec une alerte.
>
> ## §3 · L'arrêt
>
> 1. **Aucun arrêt automatique sur le compte.** Le disjoncteur de Vincent arrête les nouvelles entrées ; les
>    positions ouvertes restent protégées, suivies, gérables par leurs gestes et fermables.
> 2. Un GO expiré ou modifié n'empêche jamais la protection, le suivi ou la fermeture d'une position admise. Il
>    empêche seulement une nouvelle entrée.
>
> ## §4 · Ce que ces règles ne bornent pas
>
> Quatre objets, jamais confondus :
> 1. **le dépôt** : ce que Vincent expose ;
> 2. **le risque maximum par trade** : un montant au stop, hors glissement ; la campagne Testnet a mesuré de
>    −1,02 à −1,31R sur quatre de ses huit trades ;
> 3. **la marge isolée** : une position ne consomme que sa marge ;
> 4. **le résiduel**, que la machine ne borne pas : saut de prix, liquidation, auto-deleveraging, arrêt de
>    l'exchange, oracle, pont, compromission de la clé maître.
>
> La documentation de Hyperliquid ne dit nulle part qu'un utilisateur ne peut pas perdre plus que son
> collatéral, et ce contrat ne l'affirme pas.

## Annexe B — Le raccordement au réseau, relevé dans le code (2026-10-19)

*Sous `src/openinterests/research/` : `mb/` = `momentum_breakout/`, `l4/` = `machine/l4/`. Trois sortes de
sites :*
- *(a) une lecture, un envoi ou un contrôle, qui suit le réseau autorisé ;*
- *(b) un libellé ;*
- *(c) une règle qui reste propre à Testnet.*

| Étape | Sites (a), sauf mention |
|---|---|
| Déjà indexé par réseau | `machine/hl_transport.py` (adresses, consentement Mainnet), `machine/wiring.py`, `l4/approved_order.py` (refus d'un réseau ou compte différent) ; tous les appels du négociant (`mb/trader.py` : cotation à l'envoi, ordre, marge, protections, suivi, gestes, funding) |
| GO et campagne | `mb/campaign.py` (`NETWORK`, refus d'un autre réseau) ; `mb/trader.py` (`TESTNET_DIR` : GO, journal, registre, état) |
| Unités et clé | `scripts/machine/momentum_trader.py` (`NETWORK`, `Wiring` sans consentement) ; `deploy/openinterests-momentum-trader.service` (`testnet.env`) ; `scripts/machine/momentum_testnet_key.sh` ; libellés (b) dans les autres unités |
| Identité de l'ordre | `mb/testnet.py` (`NETWORK`, `is_testnet`) ; `recommendations_telegram.py` ; `l4/rendering.py` (`est_testnet`) ; `l4/reponse.py` ; `mb/trader.py` (`_is_order`) ; `l4/service.py` ; `mb/web_decide.py` (refus « Mainnet is out of this mandate ») ; `mb/notify.py` |
| Lectures du compte | `recommendations_telegram.py` (`meta`) ; `mb/notify.py` ; `mb/market.py` (`account_state`) ; `mb/profile.py` (solde, DEX) ; `mb/trades.py` (`book`) |
| Cotation (Approve, Confirm) | `l4/service.py` (`_prix_testnet`, `coter`, `_display_read`) ; `mb/web_decide.py` (refus de prix, « At the stops after ») ; `recommendations_telegram.py` (RR) ; `mb/order_funding.py` ; `mb/risk.py` (c : exclusion du risque Mainnet) |
| Protections | `mb/web_decide.py` (`_resting`, `_steps`) |
| Suivi | `mb/web_decide.py` (`_position_view`) ; `mb/web.py` (`testnet_marks`) ; `scripts/machine/recommendations_notify.py` ; `scripts/machine/momentum_trader_watch.py` et `mb/watch.py` ; flux de prix et bougies du navigateur (`mb/ui.py`, `mb/chart.py`, `mb/market.py`, `mb/trade_view.py`, `mb/trades.py`) |
| Gestes | `mb/web_decide.py` (`_move_facts`) ; les envois passent par le transport |
| Résultat | `mb/trades.py` (fills, funding) ; `mb/record.py` (`EXECUTION_VENUE`) |
| Règles propres à Testnet (c) | écart de 1 % à l'envoi (`mb/trader.py`, `mb/testnet.py`, `mb/web_decide.py`) ; alerte d'écart de 2 % ; prix Testnet hors des niveaux (`mb/telegram.py`) ; xyz « not executed on Testnet yet » (à étendre aux deux réseaux) ; `risk.on_testnet` |
| Libellés (b) | `mb/testnet.py`, `mb/telegram.py`, `recommendations_telegram.py`, `mb/watch.py`, `l4/service.py`, `mb/trader.py`, `mb/ui.py`, `mb/web.py`, `mb/pages.py`, `mb/market.py`, `mb/trade_view.py`, `mb/quotes.py`, `mb/margin.py`, `strategies/preview.py`, `strategies/edit_page.py` |
| Hors du parcours swing (non comptés) | `machine/probe_pilot.py`, `l4/canary_*` (le canary), `machine/identity_check.py` |

**Comptes, approximatifs** :
- environ 46 sites (a) : 14 contrôles d'identité ou constantes, 27 lectures hors transport (dont 2 dans le
  navigateur), 5 d'unités et de clé ;
- 8 emplacements (c) ;
- 25 fichiers avec des sites (a), environ 33 avec les libellés.

Deux scripts hors de ce relevé sont aussi touchés : `scripts/machine/approval.py` (lecteur Testnet implicite) et
`scripts/machine/strategy_editor.py`.
