# Vers le premier usage Mainnet — plan borné, à valider par Vincent

*Préparé le 2026-10-19 à la suite de la revue indépendante du bilan de campagne
(`docs/reviews/CAMPAIGN-2026-10-18.md`). Celle-ci est favorable à la clôture comme preuve technique des parcours
exercés. Elle relève que le bilan n'autorise pas le Mainnet sur le code actuel : gestes, entrées 1H, sortie par
thèse et xyz ne sont pas exercés sur le compte, et le rapport de mutations date du 21 septembre. **Ce plan ne
construit rien, n'ouvre aucune campagne et n'opère aucun compte : chaque étape attend la décision qu'elle nomme.***

## 0 · Ce que le plan fait, et ce qu'il exclut

**Il fait deux choses, dans l'ordre :**
1. une validation Testnet ciblée des parcours prévus pour le premier usage Mainnet, et d'eux seuls ;
2. le dossier de capital sur le SHA candidat, selon les exigences existantes de `docs/LIVRAISON.md` (« capital
   réel ») et `docs/CONTRAT-CAPITAL.md` :
   - une campagne complète de mutations ;
   - une revue indépendante ;
   - le GO explicite de Vincent ;
   - le checkpoint.

**Il exclut :**
- toute qualification économique par stratégie ;
- tout réglage tiré des huit trades de la campagne ;
- toute nouvelle stratégie ;
- tout geste ou champ nouveau ;
- tout nouveau gate, registre ou processus.

La perte de la campagne (−36,57 $) reste comptée telle quelle.

## 1 · Les preuves acquises, réutilisées sans les rejouer

Bilan de campagne, section 8 :
- la chaîne Approve → Confirm → ordre → fill → protection → sortie, huit fois, en Long et en Short ;
- les chiffres montrés égaux aux chiffres envoyés (cinq devis) ;
- le stop posé 1,7 à 3,2 s après le fill, sur toute la quantité ;
- sept sorties au stop, chacune entière ;
- la marge isolée relue avec une liquidation au-delà du stop (quatre positions) ;
- le refus sans ordre quand la marge libre manque ;
- la fermeture de la campagne à chaque déploiement ;
- la porte de retrait refusée à la clé d'agent ;
- le résultat net lu au centime près.

Ces parcours ne sont pas revalidés. Ils le seraient seulement si le lot M1 (§3) touchait leur code : le
checkpoint le dirait.

## 2 · Les décisions de Vincent qui bornent tout le reste

| # | Décision | Recommandation | Ce qu'elle change |
|---|---|---|---|
| D1 | Le périmètre de marché du premier usage Mainnet | **Le DEX principal seul, sans xyz.** Le Mainnet refuse par le code tout ordre hors périmètre | Avec xyz : un scénario Testnet de plus (V7) et la marge du DEX xyz à prouver |
| D2 | Les gestes ouverts sur Mainnet | **Les quatre déployés : Close, Move stop, Move Target, Reduce.** Ils sont validés ensemble sur une même position. Un geste non validé est refusé sur Mainnet, jamais seulement « inutilisé » | Moins de gestes : moins de scénarios, et les boutons retirés sur Mainnet |
| D3 | Les stratégies du premier usage, nommées | Celles que Vincent activera, une à la fois. Leurs unités d'entrée et leurs règles de sortie décident de V5 et V6 | Une entrée 1H ou une règle de sortie présente rend V5 ou V6 obligatoire ; absente, le Mainnet la refuse |
| D4 | La révision hashée du contrat de capital | À rédiger par Claude, à décider par Vincent : `B0`, `B_acc ≤ 50 $`, marge croisée au levier le plus bas (§2bis) contre la marge isolée en service, capital alloué du Profil (mandat produit swing §1, « Capital, avant tout ordre Mainnet ») | Sans elle, aucun dossier de capital |
| D5 | La machine éphémère pour la campagne de mutations | Une machine Scaleway le temps d'une campagne, comme le 2026-09-21 (`docs/DEVBOX.md`), détruite après | Sans elle, pas de campagne complète : jamais sur le Mac |

## 3 · Ce qui manque au code, et seulement cela

**M1 — Le négociant sait viser le Mainnet, sous consentement.**
- *Aujourd'hui* : le réseau est une constante (`NETWORK = "testnet"` dans `momentum_breakout/testnet.py`,
  `campaign.py` et `scripts/machine/momentum_trader.py`).
- *Le lot* : le réseau devient une entrée du GO, sans valeur par défaut.
  - `mainnet` exige `i_know_this_is_real` (`machine/hl_transport.py`).
  - Le GO déclare aussi les DEX et les gestes ouverts (D1, D2), comme il déclare déjà les directions confirmées.
  - Sur Mainnet, la règle d'écart de prix Testnet ↔ Mainnet de 1 % disparaît : il n'y a qu'un prix.
- *Niveau et preuve* :
  - niveau « testnet » de `docs/LIVRAISON.md` ;
  - tests qui tombent sans le changement : Mainnet refusé sans consentement, DEX ou geste hors GO refusé avant
    tout envoi, Testnet inchangé ;
  - mutations ciblées tuées.
- *Taille* : 250 – 400 lignes, 2 – 3 PR.
- Il se déploie sur Testnet par `/checkpoint` (GO de Vincent). Son SHA devient le **SHA candidat**.

**M2 — Le catalogue de mutations couvre le chemin d'ordre d'aujourd'hui.**
- *Aujourd'hui* : `scripts/mutate_execution.py` mute la machine du canary de septembre (`research/machine/`, l4,
  946 mutations, rapport `docs/machine/MUTATION-EXECUTION.json` mesuré sur `dbd60702`) et `margin.py`.
- *Ce qu'il ne mute pas* :
  - `momentum_breakout/trader.py` (1 457 lignes) : taille, protection, fermeture, Reduce, Move stop et Move
    Target, marge relue, sortie par la thèse ;
  - `testnet.py` (`size_at`, net) ;
  - `moves.py` (refus des gestes) ;
  - `research/exit_rules.py` ;
  - le passage devis → ordre de `web_decide.py`.
- Une campagne « complète » sur le SHA candidat ne mesurerait donc pas le chemin qui engagerait le capital.
- *Le lot* :
  - les mutations de ces fichiers, chacune avec son test nommé ;
  - leurs suites portées dans `CARRIED` ;
  - les survivantes adjugées comme le 2026-09-22 : tuées par un test, ou équivalence démontrée.
- *Niveau* : sans capital (outillage).
- *Taille* : 80 – 120 mutations, 700 – 1 100 lignes, 3 – 4 PR.
- Il se construit hors ligne, en parallèle de la validation Testnet.

## 4 · La validation Testnet ciblée — un GO de campagne, des scénarios déclarés

**Le cadre** : un GO de Vincent par `/checkpoint` sur le SHA candidat.
- Compte `0x2e50…6ba7`.
- Taille au risque du Profil.
- Fenêtre de sept jours.

**Les conditions d'arrêt** sont celles de la campagne close :
- une issue UNKNOWN ;
- une position non protégée ;
- un ordre différent des chiffres confirmés ;
- une empreinte différente ;
- le disjoncteur.

S'y ajoute **un geste dont l'état relu sur Testnet diffère de sa confirmation**.

Vincent fait chaque Approve, chaque Confirm et chaque geste. Claude relit chaque état sur Testnet
(`clearinghouseState`, `frontendOpenOrders`, fills).

| # | Scénario | Constaté quand, relu sur Testnet | Dépend de |
|---|---|---|---|
| V1 | Move stop, resserré | Un seul stop repose, au nouveau prix, sur toute la quantité ; l'ancien est annulé | D2 |
| V2 | Move Target | Une seule Target, au nouveau prix | D2 |
| V3 | Reduce 25 % | Un fill reduce-only de la quantité confirmée ; stop et Target ramenés au reste ; le Journal en net | D2 |
| V4 | Close | La position à plat ; le fill dans la borne de 1 % du prix médian ; plus aucun ordre ouvert | D2 |
| V5 | Sortie par la thèse | Clôture vérifiée sous la règle → alerte « Thesis invalid » → position à plat → « Closed · Thesis exit » | D3, le marché |
| V6 | Entrée 1H | Une recommandation à entrée 1H approuvée, confirmée, envoyée, protégée | D3, le marché |
| V7 | xyz | Un ordre xyz, isolé sur son DEX, protégé, suivi jusqu'à sa sortie | D1 |
| V8 | Sortie à la Target | La Target remplie en entier, la position à plat | le marché |

- **V1 à V4 se jouent sur une ou deux positions.** C'est Vincent qui fait le geste ; ils ne dépendent pas du
  marché.
- **V5, V6 et V8 dépendent du marché.** Un scénario non obtenu dans la fenêtre n'est jamais forcé. Il est
  rapporté comme non exercé ; Vincent décide alors de prolonger, de retirer ce parcours du premier usage (refusé
  par le code, D2/D3), ou de l'accepter sur la seule preuve des tests.
- La Target est un ordre déclencheur côté exchange, comme le stop exercé sept fois. Elle n'a jamais été remplie
  en réel.

## 5 · Le dossier de capital, sur le SHA candidat

Dans l'ordre, chaque pièce nommant le même SHA :
1. **la révision du contrat de capital** décidée par Vincent (D4), hashée dans `docs/v5/FREEZE.json` ;
2. **la campagne complète de mutations** sur le SHA candidat, catalogue M2 compris, sur la machine éphémère
   (D5) : rapport `docs/machine/MUTATION-EXECUTION.json` publié tel que mesuré, survivantes adjugées ;
3. **les preuves Testnet** :
   - le bilan de campagne (§1 ci-dessus) ;
   - le rapport de la validation ciblée (§4), généré comme le bilan par `scripts/machine/campaign_review.py` ;
4. **l'état Mainnet relu**, en lecture publique, sans clé :
   - le compte (solde, positions, ordres) ;
   - l'agent autorisé et sa validité (l'agent `0x7f13…d941` lu le 2026-09-22, valide jusqu'en 2027-03) ;
   - la preuve que la clé d'exécution n'est pas la clé maître ;
5. **la revue indépendante** du SHA et du dossier ;
6. **le GO de capital de Vincent**, puis `/checkpoint` Mainnet : le premier geste réel, dans le périmètre D1 –
   D3.

Le format est celui du dossier du 2026-09-22 (`docs/machine/GATE-CAPITAL-2026-09-22.md`).

## 6 · Ordre, budget, ligne d'arrêt

```
D1 – D5 (Vincent) → M1 → checkpoint Testnet (SHA candidat)
                         ├→ validation ciblée V1 – V8 (fenêtre de 7 jours)
                         └→ M2, hors ligne → campagne complète sur le SHA candidat (machine éphémère)
                    → dossier → revue indépendante → GO de capital → /checkpoint Mainnet
```

- **Budget, une estimation** : 950 – 1 500 lignes, 6 – 9 PR, 5 – 8 jours de construction, plus la fenêtre de
  marché. La campagne de mutations a duré 2 h 11 le 2026-09-21 pour 946 mutations sur 6 travailleurs : compter
  3 à 4 h avec M2.
- **Ligne d'arrêt** : jour 10 de construction, ou un second rouge d'une même cause. Dans les deux cas : rapport
  avec la tête exacte et ce qui manque, puis attente.
- **Un changement de code pendant la validation** referme la campagne, comme toute modification de l'empreinte du
  GO. Le SHA candidat change alors, et les scénarios déjà constatés sur l'ancien SHA sont redits, un par un,
  touchés ou non par le changement.

## 7 · Ce que Claude peut faire sans revenir, et ce qu'il ne peut pas

**Sans revenir :**
- construire M1 et M2 sous `docs/LIVRAISON.md` et merger quand la CI est verte ;
- rédiger la révision du contrat de capital, comme proposition ;
- générer les rapports ;
- lire Testnet et Mainnet par les API publiques.

**Jamais sans le GO correspondant de Vincent :**
- ouvrir une campagne, déployer sur le compte, faire un geste ou passer un ordre ;
- créer la machine éphémère ;
- modifier un fichier gelé ;
- toucher une clé ou un secret ;
- activer une stratégie ;
- toute opération Mainnet.
