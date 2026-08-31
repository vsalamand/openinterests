# Les quatre arbitrages · à rendre avant l'étape C2

Préparé le 2026-08-31, pendant l'étape A. Chaque arbitrage est présenté en
décision concrète : options raisonnables, ce que chacune change dans le
système, conséquences, recommandation, et le choix qui maximiserait la seule
probabilité de R réel et durable. **Vos réponses seront ajoutées au registre de
pré-enregistrement (annexe B-17) avant toute évaluation d'issue.**

---

## Arbitrage 1 · `C_max`, `J`, `V` — l'économie du projet

**La question réelle : si la preuve est faite dans 12-18 mois, quel capital
êtes-vous réellement prêt à mettre derrière — et ce montant justifie-t-il le
projet ?** Déclaré maintenant, avant tout résultat, sinon il sera choisi après
coup pour valider ce qu'on aura trouvé.

Rendement annuel minimal exigé par K5(c) (= `J × V + 250 $` rapporté à `C_max`) :

| | J=10, V=300 $ | J=15, V=400 $ | J=20, V=500 $ |
|---|---|---|---|
| `C_max` = 25 000 $ | 13,0 % | 25,0 % | 41,0 % |
| `C_max` = 50 000 $ | 6,5 % | **12,5 %** | 20,5 % |
| `C_max` = 100 000 $ | 3,2 % | **6,2 %** | 10,2 % |
| `C_max` = 150 000 $ | 2,2 % | 4,2 % | 6,8 % |

À rapprocher de l'attente raisonnable sous l'hypothèse E-2 (ratio 0,4-0,8,
tolérance 20 %) : **8 à 16 %/an**. Lecture par option :

- **A · `C_max` = 25 000 $** — la barre K5 (13-41 %) est au-dessus de
  l'attente raisonnable dans presque tous les cas : **le projet serait
  construit pour un critère d'arrêt qu'il échouera probablement**, même si
  l'edge est réel. Option honnête seulement si l'alternative est zéro.
- **B · `C_max` = 50 000 $** — barre à 6,5-20,5 % : le projet ne se justifie
  que si le ratio mesuré sort en haut de fourchette (≥ 0,6). Pari jouable,
  fragile.
- **C · `C_max` = 100 000 $** — barre à 3-10 % : **un système simplement
  médiocre-positif paie déjà le temps**. C'est le premier palier où la réussite
  statistique et la réussite économique coïncident largement.
- **D · `C_max` ≥ 150 000 $** — barre ≤ 7 % : confortable, mais le chiffre
  doit être un vrai engagement patrimonial, pas un chiffre de confort — K5
  extrapole les rendements réels dessus, et un `C_max` déclaré trop haut
  affaiblit le critère d'arrêt.

**Sur `J` et `V`.** `J` = plafond de jours-opérateur/an en régime stationnaire
(pas pendant la construction) : le système visé est autonome, 10-15 j/an est
réaliste (revues mensuelles + incidents). `V` = ce que vaut une de vos
journées : prenez votre coût d'opportunité réel, pas un tarif de confort — un
`V` sous-évalué fabrique un K5 complaisant.

**Recommandation : `C_max` = 100 000 $, `J` = 15, `V` = 400 $** — à la
condition expresse que 100 k$ soit un montant que vous engageriez réellement
sur preuve. Sinon, déclarez le montant vrai et acceptez ce que K5 en conclut :
**un `C_max` honnête qui tue le projet en 12 mois vaut mieux qu'un `C_max`
flatteur qui le laisse survivre sans raison.**

**Si le seul objectif était le R réel et durable :** identique — C, 100 k$.
C'est le premier palier où un edge modeste mais réel survit à son propre
critère économique ; en dessous, on exige de l'edge une performance que la
classe de stratégie ne promet pas.

---

## Arbitrage 2 · Tolérance de drawdown — le seul paramètre de risque

**Ce qu'elle commande mécaniquement :** `r = tolérance / maxDD_robuste`,
`N_max = 3 % / r`, K4 (kill à 1,25 × tolérance), et le rendement
(`≈ ratio × tolérance`). Le rendement est **linéaire** en tolérance : la
diviser par deux divise le rendement attendu par deux.

| Option | Rendement attendu (ratio 0,4-0,8) | Perte au kill (K4, sur 10 k$) | Lecture |
|---|---|---|---|
| **A · 10 %** | 4-8 %/an | −1 250 $ | Sous la barre K5 à tout `C_max` < 100 k$ : **tue le projet par prudence** |
| **B · 15 %** | 6-12 %/an | −1 875 $ | Défendable si `C_max` ≥ 100 k$ |
| **C · 20 %** | **8-16 %/an** | **−2 500 $** | L'équilibre : la doctrine du pari borné garde un sens, K5 reste franchissable |
| **D · 25 %** | 10-20 %/an | −3 125 $ | Le gain marginal n'achète plus grand-chose ; un DD de 25 % + le facteur 1,25 = 31 % avant kill, psychologiquement intenable en réel |

Deux choses à savoir en choisissant : *(i)* un système de tendance **visitera**
la moitié ou les deux tiers de sa tolérance en fonctionnement normal — si voir
−12 % sur le compte vous ferait intervenir manuellement, la tolérance déclarée
de 20 % n'est pas la vôtre, et l'intervention manuelle détruirait le gel qui
fabrique N3 ; *(ii)* c'est **votre** contrainte patrimoniale et émotionnelle
qu'on encode, pas un paramètre d'optimisation.

**Recommandation : C · 20 %.** **Si le seul objectif était le R réel et
durable :** 20 % aussi — pas 25 %, parce que la durabilité inclut l'opérateur :
un kill à −31 % a de bonnes chances de tuer aussi l'envie de re-tenter, et le
live gelé est le seul générateur de preuve du projet.

---

## Arbitrage 3 · H3 et la lettre du mandat

**La question :** H3 (momentum cross-sectionnel : long le quintile des
plus forts en régime haussier, short celui des plus faibles en régime
baissier) est directionnelle **en exposition** — jamais dollar-neutre, le
mandat l'exige et c'est verrouillé — mais une partie de son rendement vient du
**classement relatif** entre perps, pas du sens du marché. Le témoin T2 mesure
exactement cette part (`H3 − panier sous même régime`). La méthodologie est
propre ; la question restante est de goût de mandat : **« être long des
instruments les plus forts pendant un régime haussier », est-ce le trading
directionnel que vous entendez ?**

- **A · Oui, H3 activée en T2** — après un survivant en T1, elle est mesurée
  contre son témoin ; son intérêt principal est la **cadence** (rebalance
  quotidienne, N élevé) qui raccourcit les intervalles de confiance. Coût :
  0,5 j + un slot de multiplicité (z durcit pour tous).
- **B · Non, H3 écartée** — le portefeuille candidat se réduit à H1 + H2 (+ H4
  en T2). Plus lent à conclure, zéro ambiguïté de mandat, un slot de
  multiplicité économisé.
- **C · Reporter la décision** — H3 reste en T2 non activée ; vous tranchez au
  moment où T1 a un survivant, avec les chiffres de T1 sous les yeux. **Aucun
  coût aujourd'hui** : rien dans T1 ne dépend de H3.

**Recommandation : C.** La décision n'est bloquante qu'à l'étape E′ ; la
prendre aujourd'hui n'achète rien (invariant directeur : ne pas décider ce qui
n'a pas besoin de l'être). **Si le seul objectif était le R réel et durable :**
A — la cadence est la ressource rare du projet et H3 en est la source la moins
chère ; l'ambiguïté est traitée par le témoin, qui dira quelle part du
rendement vient du classement.

---

## Arbitrage 4 · La doctrine du pari borné

**Le fait, chiffré (§3.3, §5.2) :** avec 2,28 ans de substrat dont 1,28 déjà
regardé en recherche, la conviction statistique (`t > 2`) demande ~4 ans de
données **gelées** à SR vrai = 1,0. **Aucun chemin n'existe vers « prouver
d'abord, engager ensuite ».** Trois postures possibles, et il faut en signer
une :

- **A · Accepter la doctrine (V5.2 §5.5).** Après N1 + N2 + validité, engager
  10 000 $ en live gelé, perte bornée par K4 à `1,25 × tolérance` (−2 500 $ à
  20 %). Prix chiffré et assumé : **~10 % de probabilité que du bruit pur
  atteigne le micro-live** (et le live gelé est précisément ce qui le
  démasque, K3/K5) ; ~25-30 % qu'une bonne hypothèse soit tuée avant, par
  manque de puissance. Le live devient le générateur de la preuve N3.
- **B · Refuser : exiger la preuve avant tout capital.** Cohérent, et alors
  **le projet s'arrête à l'étape E** — dites-le maintenant et l'étape F/G/H ne
  se construit pas. C'est un choix légitime ; ce qui ne l'est pas, c'est de le
  découvrir à la porte du live.
- **C · Accepter avec un plancher réduit** (5 000 $, perte bornée ~−1 250 $).
  Réduit le coût du scénario bruit, mais : les minimums de taille (`szDecimals`)
  excluent davantage de signaux (contrôle C1), la friction relative monte, et
  60 trades de la porte 25 k$ prennent le même temps pour une preuve moitié
  moins chargée en $. Le risque baisse moins que l'information.

**Recommandation : A**, aux conditions déjà écrites (mécanisme documenté hors
crypto, économie viable au ponctuel, perte pré-écrite). **Si le seul objectif
était le R réel et durable : A sans hésiter** — chaque mois de live gelé est un
mois de données N3 qu'aucune autre décision ne peut acheter ; B garantit de ne
jamais savoir, et C achète surtout du confort.

---

## Format de réponse attendu (sera pré-enregistré tel quel)

```
C_max = ______ $        J = ______ j/an        V = ______ $/j
tolérance_DD = ______ %
H3 : activée / écartée / reportée à E′
doctrine : acceptée / refusée / plancher réduit à ______ $
```
