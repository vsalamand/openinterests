# Machine V2 R4 — diff normatif minimal (PROPOSITION, non gelée)

**2026-09-02. Rien ici n'est en vigueur.** C'est une proposition soumise à
Vincent, écrite **avant** toute lecture des données corrigées — et c'est la
seule fenêtre où elle peut l'être honnêtement. Écrite après, elle serait
une règle choisie en connaissant sa réponse, c'est-à-dire exactement ce que
l'invariant 10/19 interdit :

> Le protocole gelé ne se modifie **jamais** pour faire passer un critère.
> Toute révision est une nouvelle version hashée qui **invalide les
> résultats antérieurs**.

**Aucun résultat corrigé ne sera ouvert avant la décision de Vincent et le
gel de cette version.**

---

## Ce que R4 doit débloquer, et rien d'autre

Trois murs empêchent aujourd'hui tout candidat de remplacement, tous dans
le texte gelé, aucun avec de porte de sortie écrite :

| # | Mur | Où |
|---|---|---|
| 1 | Budget S1 de M1 épuisé — 2 gels sur 2 | §S2.10, §5bis.9 |
| 2 | §5bis épuisée — « une seule fois », aucune troisième ré-instanciation | §5bis, §5bis.10 |
| 3 | Throttle à 4/2, dépassé | §5 |

R4 ne touche à rien d'autre. Pas un stage, pas un kill, pas un seuil, pas
un budget de capital.

---

## §5ter · Remplacement après invalidation (nouveau, normatif)

> **Objet.** Un gel dont l'exécution s'est révélée invalide pour cause de
> donnée fausse n'a produit aucun verdict. La spec gelée le rend terminal
> mais ne dit pas ce qui peut lui succéder ; en l'absence de règle, un
> programme meurt d'un bug de collecte plutôt que d'un résultat. Cette
> section comble ce trou, **une fois**, et sans rien assouplir d'autre.
>
> **Éligibilité — ensemble fermé au gel de R4.** Est *remplaçable* un
> candidat dont le motif terminal déclaré au registre est
> `invalidation` — jamais `battery_kill`, jamais un motif non déclaré — et
> dont l'invalidation porte sur la QUALITÉ D'UNE DONNÉE REQUISE, établie
> par une mesure publiée avant ce gel. Au gel de R4, l'ensemble éligible
> est exactement **{M1-C1-V2}**.
>
> **Un candidat invalidé ouvre droit à EXACTEMENT UN remplaçant**, si
> cumulativement :
>
> 1. **règles, paramètres, features, signes attendus, témoins et sizing
>    STRICTEMENT IDENTIQUES** — même hash de règle, même implémentation
>    importée. Le remplaçant n'existe que parce que la donnée était
>    fausse, pas parce que la règle méritait un ajustement ;
> 2. **aucune exploration, aucune optimisation, aucune hypothèse
>    nouvelle.** S1 est déclaré consommé par référence au registre
>    d'essais historique, jamais rejoué ;
> 3. **données restreintes aux périodes réellement cotées** sur le venue
>    d'exécution. Une barre antérieure à la cotation d'un instrument n'est
>    pas une barre à donnée nulle : elle n'existe pas ;
> 4. **toute donnée requise absente rend la barre NON ÉVALUABLE**, et un
>    coin dont la fenêtre de règle contient une barre non évaluable est
>    indéterminé. Jamais de valeur par défaut, jamais zéro ;
> 5. **aucune cible historique recalibrée après observation.** La
>    validation du driver se fait par parité de CODE (§5ter bis), jamais
>    en ajustant un nombre pour qu'il tombe ;
> 6. **nouveau T0 obligatoire**, commit de gel du bundle ;
> 7. **nouveau crash-test historique, KILL-ONLY**, sur les seules fenêtres
>    brûlées par l'exploration historique. Y survivre reste une absence
>    d'objection et jamais une confirmation (§S2.1) ;
> 8. **toutes les horloges vers le micro-live repartent de zéro** —
>    validation technique, testnet, jours sans incident, compteur de
>    signaux. Rien n'est repris de l'exécution invalidée ;
> 9. **filiation `replaces` obligatoire et auditable** : nom et
>    `sha_bundle` de l'invalidé, hash de règle commun, commit épinglé du
>    code de règle, et le rapport de mesure qui a établi l'invalidation ;
> 10. **si le crash-test corrigé TUE, le programme est arrêté
>     définitivement.** Pas de troisième tentative, pas de nouvelle
>     mesure, pas d'autre remplaçant : ce serait la boucle
>     gel-stress-corriger-regeler que §6.3 nomme comme mode d'échec ;
> 11. **aucun deuxième remplacement.** Un remplaçant invalidé à son tour
>     ne rouvre pas cette clause : il escalade.
>
> **Comptage — et l'exception ne devient JAMAIS invisible** (correction
> Vincent, 2026-09-02).
>
> Le remplacement ne consomme ni le quota mensuel de gels (§5) ni un gel du
> budget S1 du programme : le gel invalidé les a déjà consommés, et les
> faire payer deux fois punirait un bug de collecte comme s'il était une
> hypothèse. **Mais rien n'est effacé, rien n'est remboursé, et l'exception
> se compte.**
>
> | Compteur | Avant | Après le gel du remplaçant |
> |---|---|---|
> | Budget S1 ordinaire du programme | 2/2 | **2/2 — inchangé** |
> | Throttle mensuel §5 | 4/2 | **4/2 — inchangé** |
> | **Exception de remplacement §5ter** | 0/1 | **1/1 — épuisée** |
> | Candidats gelés depuis l'origine | 5 | **6** |
> | `M` à l'entrée en S4 | 0 | inchangé jusqu'à S4 |
>
> **Le nouveau compteur `exception de remplacement : n/1` est OBLIGATOIRE
> sur la page d'état**, à côté du throttle et du budget, jamais à leur
> place. Une exemption qui n'apparaît nulle part est une exemption que
> personne ne peut contester, et la première chose qu'un lecteur futur
> croira est qu'il n'y en a jamais eu. Le dénominateur monte à 6 pour la
> même raison : un gel a eu lieu ; l'invalidation du précédent ne le fait
> pas ne pas avoir eu lieu, et le dénominateur mesure la recherche
> effectuée, jamais la recherche réussie.
>
> **Une fois l'exception à 1/1, elle est épuisée pour toujours** —
> §5ter.11. Elle ne se recharge par aucun événement, y compris par une
> seconde invalidation.
>
> **Ce que cette clause ne fait pas.** Elle ne débrûle aucune fenêtre
> (§1.2.1 tient), n'ouvre pas Holdout-2 (§1.2.3 tient), ne rend aucun
> regard, et ne transforme pas une absence d'objection en preuve.

## §5ter bis · Validation d'un driver sans cible historique

> Quand les cibles numériques d'un run historique sont elles-mêmes issues
> de données invalidées, elles ne peuvent plus servir de référence, et les
> remplacer par celles d'un nouveau run reviendrait à ajuster le témoin à
> la réponse qu'il doit fournir indépendamment.
>
> **La validation se fait alors par PARITÉ DE CODE** : la ré-expression
> d'un témoin est épinglée contre l'implémentation historique **sur des
> entrées identiques**, et doit produire une sortie identique. Ce qui est
> prouvé est que les deux calculent la même chose — proposition
> indépendante de la qualité des données, donc que la contamination
> n'atteint pas.
>
> Une parité de RÉSULTAT contre un nombre publié reste admissible **quand
> ce nombre provient d'un run dont la validité est établie**. Elle est
> interdite sinon.

---

## Critères de validation du driver de remplacement

À satisfaire **avant** que le crash-test corrigé puisse tourner. Aucun ne
demande de connaître un résultat.

**La parité de code ne suffit pas** (correction Vincent, 2026-09-02).
Prouver que deux chemins appellent la même fonction prouve qu'ils
calculent la même chose — pas que ce qu'ils calculent est juste. Deux
chemins peuvent partager une erreur, et c'est précisément ce qui s'est
produit : `m1data.build_coin` et le collecteur portaient le MÊME
`.get(…, 0.0)`, donc une parité parfaite entre eux n'aurait rien révélé.

D'où des **fixtures indépendantes**, synthétiques, sans réseau ni archive.
Une deuxième raison les impose : l'archive d'exploration (`data/binance/`,
140 Mo) est hors dépôt, donc toute validation qui en dépend ne tourne que
sur une machine — en intégration continue elle rendait « faux » là où elle
ne pouvait rien mesurer. Livrées :
`tests/test_data_quality_fixtures.py`, 19 cas.

| Cas exigé | Couverture |
|---|---|
| funding **absent** | rend `None`, jamais 0 ; et le test de mutation montre que l'ancienne version rendait 0, satisfaisant `funding <= 0` |
| funding **positif** | sommé exactement |
| funding **négatif** | sommé exactement, reste négatif — il DOIT déclencher : c'est le mécanisme |
| funding **exactement nul** | **conservé** : un zéro OBSERVÉ est une mesure. C'est le cas qui sépare les deux zéros |
| barre **partielle** | jamais sommée, quelle que soit l'heure manquante |
| **avant cotation Hyperliquid** | aucune donnée ; et la première barre évaluable est la première ENTIÈREMENT couverte, pas la première heure reçue |
| **frontière des 180 barres** | 180 passe, 179 échoue, et un seul trou n'importe où dans la fenêtre échoue |
| **alignement des timestamps** | des taux décalés d'une demi-heure ne comptent pas ; les heures de la barre suivante ne fuient jamais dans celle-ci |
| **réponse API tronquée** | détectée en comptant le reçu contre le demandé (460 heures manquantes sur 960) ; les coupures au milieu aussi |
| **mutation : valeur par défaut** | la version fautive est réimplémentée dans le test et comparée à la correcte — la première rend 0, la seconde `None` |

| # | Critère | Preuve attendue |
|---|---|---|
| 1 | **Parité de code du candidat** | Le driver importe `m1candidate` ; aucune ré-implémentation. Test d'identité du hash de règle |
| 2 | **Parité de code des témoins** | Le jumeau prix-seul et le panier long produisent, sur des entrées identiques, exactement la sortie de l'implémentation historique. Comparés position par position, pas en agrégat |
| 3 | **Aucune cible chiffrée historique** | Le module ne contient plus de constante `PARITY_TARGET` ni équivalent. Vérifié par test |
| 4 | **Périodes réellement cotées** | Par instrument, la fenêtre évaluable commence à la première donnée de funding disponible sur le venue. Bornes publiées |
| 5 | **Donnée requise absente ⇒ barre non évaluable** | Une barre sans couverture complète ne porte pas la feature ; un coin dont la fenêtre de règle est trouée est indéterminé. Testé aux deux bornes |
| 6 | **Aucune valeur par défaut** | Test de mutation livré : la version fautive est réimplémentée à côté de la correcte et leur divergence est asserée |
| 7 | **Allowlist de fenêtre fail-closed** | Holdout-2 et tout forward postérieur au T0 refusés, séries tronquées avant les résolveurs, postcondition vérifiée |
| 8 | **Preuve d'accès mesurée** | Les horodatages réellement indexés sont enregistrés, jamais les fenêtres demandées |
| 9 | **Seuils hashés au T0** | Le crash-test refuse de tourner si les seuils ne hashent pas à la valeur gelée |
| 10 | **Arbre propre et commit épinglé** | Un run produit par du code non committé n'est pas recevable |
| 11 | **Validation portable** | Toute règle de qualité de donnée est prouvée par fixture synthétique, sans archive. Un contrôle qui ne tourne que sur une machine ne garde rien ailleurs |
| 12 | **Archive identifiable par contenu** | Empreinte publiée et manifeste par fichier committé ; la parité historique se rejoue depuis l'empreinte, jamais depuis « ma machine » |

---

## Faut-il vraiment une nouvelle version ?

**Oui pour autoriser un remplaçant. Non pour l'invalidation elle-même** —
la spec la gère déjà : §1.2.4 la qualifie, §2 rend le terminal terminal,
le motif déclaré fait le reste.

Et **non, si Vincent choisit d'arrêter le programme.** Dans ce cas rien
n'est à amender : la machine reste gelée telle quelle, le candidat reste
invalidé, le programme reste bloqué sans candidat éligible, et R4 n'existe
pas. **C'est l'option qui ne coûte aucune dette de gouvernance**, et elle
doit être considérée à égalité — la spec est plus solide sans exception
qu'avec une exception écrite pour le cas où on se trouve.

---

*Proposition. Non gelée, non hashée, sans effet. Sa mise en vigueur
supposerait un `sha256` dans `FREEZE.json` et une ligne dans
`PREREGISTRATIONS.jsonl`, avant toute lecture de données corrigées.*
