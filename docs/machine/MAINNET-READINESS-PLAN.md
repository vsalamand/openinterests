# Finaliser le produit swing pour son premier usage Mainnet — plan borné

*Révision 2.2, 2026-10-19 (aucun montant fixe : les paramètres économiques sont ceux du Profil, Vincent ; la révision 2.1 avait précisé le contrat et la conservation des preuves). La révision 2 consolide la révision 1 (#1045) avec la revue indépendante du même jour, favorable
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
- toute nouvelle stratégie, tout champ, tout geste ;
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
| A2 | **Les stratégies du premier usage**, nommées | Celles que Vincent activera, une à la fois. V5 n'est obligatoire que si l'une d'elles a une règle de sortie, V6 que si l'une entre en 1H | Un parcours non exercé à la fin de la fenêtre : prolonger, le retirer du premier usage en n'activant pas la stratégie qui l'exige, ou l'accepter sur la preuve des tests |

**Ce qui n'est plus un arbitrage :**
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

| # | Scénario | Constaté quand, relu sur Testnet |
|---|---|---|
| V1 | Move stop, resserré | Un seul stop repose, au nouveau prix, sur toute la quantité ; l'ancien est annulé |
| V2 | Move Target | Une seule Target, au nouveau prix, sur toute la quantité |
| V3 | Reduce 25 % | Pour chaque envoi : le journal donne le prix médian de référence et la limite à 1 % de ce prix, l'exchange un fill reduce-only à la limite ou mieux, de la quantité confirmée. Stop et Target sont ramenés au reste |
| V4 | Close | Pour chaque envoi : la même preuve de limite et de fill. La position est à plat, plus aucun ordre ouvert |
| V5 | Sortie par la thèse *(si A2)* | Clôture vérifiée sous la règle → alerte « Thesis invalid » → position à plat → « Closed · Thesis exit » |
| V6 | Entrée 1H *(si A2)* | Une recommandation à entrée 1H approuvée, confirmée, envoyée, protégée |
| V7 | Sortie à la Target | La Target remplie en entier, la position à plat |

- **V1 à V4 se jouent sur une ou deux positions.** C'est Vincent qui fait le geste ; ils ne dépendent pas du
  marché. Chacune de ces positions exerce aussi, sur `E`, l'entrée, la protection et le suivi.
- **V5, V6 et V7 dépendent du marché.** Un scénario non obtenu dans la fenêtre n'est jamais forcé : il est
  rapporté comme non exercé, et Vincent tranche (A2).
- **V7 est utile, pas exigé.** La Target est un ordre déclencheur côté exchange, comme le stop exercé sept fois.
  Son absence est une limite dite au dossier.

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
ratification de ce plan, A1 et A2 (Vincent)
  → M1 et M1b (construction autorisée par la ratification) → /checkpoint Testnet sur E (GO de Vincent)
       ├→ V1 – V7, sept jours au plus (GO de campagne de Vincent)
       └→ M2, hors ligne → campagne de mutations sur F (GO de Vincent pour la machine éphémère)
  → dossier → revue indépendante → GO de capital (Vincent) → /checkpoint Mainnet
```

| Étape | Autorisation |
|---|---|
| Construire M1, M1b et M2, merger sous `docs/LIVRAISON.md` | la ratification de ce plan |
| Déployer `E` sur Testnet, ouvrir la campagne V1 – V7 | le GO de Vincent par `/checkpoint` |
| Créer la machine éphémère | le GO de Vincent |
| Une PR `deploy/` (unités, clé par réseau) | la ratification de Vincent, PR par PR |
| Les écrans Mainnet (libellés du réseau) | la validation de Vincent sur captures, avant le dossier |
| Modifier `docs/CONTRAT-CAPITAL.md` | la décision de Vincent sur A1 |
| Les valeurs initiales du Profil sur Mainnet | Vincent, dans le produit, avant le premier usage |
| Toute opération Mainnet, toute clé, tout dépôt | le GO de capital de Vincent |

- **Budget, une estimation** : M1 600 à 900 lignes, M1b 200 à 350, M2 700 à 1 100, soit 1 500 à 2 350 lignes ;
  10 à 14 PR ; 9 à 13 jours de construction, plus la fenêtre de marché.
- **Ligne d'arrêt** : jour 15 de construction, ou un second rouge d'une même cause. Dans les deux cas : rapport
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
