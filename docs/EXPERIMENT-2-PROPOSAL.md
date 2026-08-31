# Experiment #2 · PROTOCOLE · GELÉ

2026-08-31. **Statut : GELÉ ET PRÉ-ENREGISTRÉ** après deux passes de revue
adversariale ChatGPT (6 objections, toutes instruites VALID et intégrées) et
décision Vincent (GO — FREEZE). Aucune évaluation d'issue exécutée avant ce
gel. sha256 dans `docs/v5/FREEZE.json`.

**Arbitrages Vincent (2026-08-31, verbatim opérationnel) :**
1. **Mandat H-R1 long-only : OUI** — le timing de bêta long-only est un
   candidat légitime au premier système live ; sans préjuger de
   l'architecture future de la machine.
2. **Côté short : EXCLU** — toute hypothèse short = challenger/expérience
   séparée avec son propre pré-enregistrement.
3. **Économie reconduite** : `C_max` = 100 000 $, `J` = 15 j/an,
   `V` = 400 $/j, tolérance DD 20 %, kill 25 %, K5(c) = 6,2 %/an.
   **Le micro-live n'est PAS fixé à 2 000 $** : la règle de dérivation
   `C_min` est validée, le montant concret sera la sortie mécanique du
   protocole, connu avant tout engagement.
4. **Amendement de signe K3 autorisé** — appliqué le même jour à
   ROADMAP-V5.2.md (K3 et porte H lisent désormais `R_modélisé − R_réalisé`).
5. **La déviation « stop implicite sur C0 » est documentée comme anomalie
   spec/code d'Exp1** — pas de rerun, pas de réinterprétation, aucun
   résultat corrigé ; le doré no-stop d'E2-0 la verrouille pour l'avenir.

---

## 1. La question exacte

> **L'exposition de régime déclarée dans V5.2 sous le nom C0 — long, à risque
> égal, chaque instrument de l'univers point-in-time dont le propre
> `close_1d > SMA50_1d`, flat sinon — possède-t-elle, net de friction ET de
> funding complet, (a) un R_an positif et (b) un `R_an/maxDD_robuste`
> SUPÉRIEUR à celui du même panier détenu sans filtre, suffisants pour en
> faire le premier système live de la machine ?**

La clause (b) est le cœur : la valeur documentée d'un filtre de tendance est
la **réduction du drawdown**, pas l'augmentation du rendement — et comme
`rendement = ratio × tolérance` (V5.2 §1.1), battre le buy-and-hold en Calmar
**est** battre l'alternative économique réelle (détenir le panier sans rien
faire). Un filtre qui ne bat pas le B&H du même panier n'a pas de raison
d'exister, quel que soit son R_an absolu.

## 2. Hypothèse et témoins

**H-R1 (« Regime-1 »)** — la spec C0 de V5.2, **à l'identique, zéro
paramètre modifié** : régime par instrument `close_1d > SMA50_1d` (bougies
closes seulement) ; univers point-in-time top-25 (règle V5.2 §7 inchangée) ;
entrée à l'ouverture 4h suivant le basculement ; sortie au basculement
inverse ; sizing 1R = 2,5×ATR(14) (dénominateur de sizing, pas un stop — **aucun ordre
stop dans aucun des deux bras** : les sorties sont des décisions à la clôture
exécutées taker, donc la limite mark-vs-last de V5.2 §8.2 est SANS OBJET pour
cette expérience, en backtest comme en live) ;
une position par coin ; taker, barème de slippage par rang inchangé ;
funding horaire facturé aux taux réalisés.

*Une seule correction, d'implémentation et non de réglage :* dans Exp1, une
position C0 expirait à 60 bougies et ne ré-entrait qu'au basculement suivant
— un accident d'implémentation documenté au verdict (« l'exposition du
témoin est PARTIELLE »). La spec déclarée était « long TANT QUE le régime
est haussier » : H-R1 l'implémente telle quelle (détention continue), avec
un test doré dédié écrit avant le correctif. Aucun autre écart.

**T-BH (témoin décisionnel), formalisé** — le témoin d'**attribution** :
même univers point-in-time, même venue, même sizing, mêmes coûts, seule
différence = le filtre. *(i)* Entrée à l'ouverture 4h suivant l'entrée du
coin dans le top-25 ; sortie à l'ouverture 4h suivant sa sortie d'univers ;
clôture forcée au délisting. L'appartenance est son seul « signal ».
*(ii)* Sizing `1R = 2,5×ATR(14, 4h)` **à l'entrée, figé pour la vie de la
position** — jamais re-basé, aucun rebalance ; l'ATR ne sert qu'une fois, au
dénominateur. *(iii)* Frais : même barème taker/slippage, sur ses seules
entrées/sorties de churn — T-BH trade structurellement moins que H-R1 : le
biais de friction joue **contre** H-R1. *(iv)* Funding horaire aux taux
réalisés, payé en continu. *(v)* **Limite déclarée** : T-BH isole la
contribution du timing dans le même instrument ; il ne répond pas à
« fallait-il détenir du spot » (autre instrument, sans funding) — question de
mandat, hors expérience. Tout `Δ` décisionnel se lit contre lui.

**Règle de symétrie, tranchée ici (pré-outcome)** : V5.2 fait survivre une
position à la sortie d'univers (l'univers ne gate que les entrées), mais la
sortie d'univers EST la sortie de T-BH — les deux livres divergeraient pour
une raison étrangère au filtre. **Pour Exp2, la sortie d'univers force la
clôture dans les DEUX bras** : déviation pré-enregistrée de la convention
V5.2, motivée par l'attribution, appliquée symétriquement, jamais réglée.

**Descriptif (jamais décisionnel)** : B&H BTC seul (le panier vs l'actif
unique), et la décomposition funding/frais/prix du R.

**Explicitement exclus de cette expérience** (chacun = un futur
pré-enregistrement séparé s'il doit exister) : le côté short en régime
baissier, toute variante de SMA (20/100/200), tout filtre additionnel
(funding, vol), toute pondération non égale. **Toute variante tue la
propreté du test — la spec est à prendre ou à laisser, pas à améliorer.**

## 3. Données propres / données contaminées

| Fenêtre / donnée | Statut | Pourquoi |
|---|---|---|
| **Research-1 : 2024-05-20 → 2025-08-31** | **CONTAMINÉE — interdite à toute évaluation d'issue Exp2** | Les 4 regards d'Exp1 y ont lu le résultat de C0 (+100R/an). Elle a produit le lead ; elle ne peut plus le juger. Usage résiduel autorisé : recensements sans `R` (comptages, expositions), rien d'autre |
| Le readout C2 d'Exp1 (`C2-research-readout.json`) | **CONTAMINÉ** | Aucun seuil, calibration ou attente chiffrée d'Exp2 ne peut en dériver |
| **Research-2 : 2025-09-01 → 2026-05-31 (0,74 an)** | **PROPRE** | Ancienne fenêtre validation V5.2 : l'étape E n'a jamais tourné, aucune issue n'y a jamais été calculée (vérifiable : LOOKS.jsonl ne contient que des évaluations research-1) |
| **Holdout-2 : 2026-06-01 → 2026-08-31 (0,25 an)** | **PROPRE, scellé** | Jamais lu ; le verrou temporel de `run.evaluate` en refuse la lecture |
| **Forward : > 2026-08-31** | **PROPRE, croît chaque jour** | Le gel du protocole en fait du N3 |
| Archive bougies/funding elle-même | Non contaminée | La contamination porte sur les **issues lues**, pas sur les données |

**Total propre : ~1,0 an + le forward.** À dire sans fard : c'est peu, la
fenêtre couvre surtout la phase 2025-2026 (volumes en décrue — plutôt
défavorable à un long-only, donc un test *dur*, pas complaisant), et le
verdict sera de la classe « estimation ponctuelle + doctrine du pari borné »,
comme le prévoit V5.2 §3.4. La conviction N3 viendra du forward gelé.

## 4. Séquence minimale et gates

| # | Étape | Regards | GO | KILL |
|---|---|---|---|---|
| **E2-0** | Outillage : *(a)* **fix « une évaluation = un regard »** + test ; *(b)* correctif détention continue H-R1 + doré ; *(c)* **funding 233/233 complet et vérifié** — bloquant, voir §6 ; *(d)* **vrai chemin sans stop** dans le moteur + doré — **divulgation (fait de code, pas de résultat)** : `resolve_trade` pose `level = stop0` inconditionnellement, donc le C0 d'Exp1 portait un stop implicite 2,5×ATR contraire à sa déclaration « dénominateur de sizing seulement » — 3e déviation d'implémentation, biais encore BAISSIER sur le chiffre Exp1 (un stop-out attend le re-flip), chiffre de toute façon contaminé ; *(e)* verrou : Research-1 refusée par `evaluate()` pour Exp2 | 0 | tests verts | — |
| **E2-C1** | Recensement **sans R** sur Research-2 : basculements/an, temps en position, expositions simultanées, `L`, **`C_min` re-dérivé par la règle gelée sur les signaux H-R1** (le 2 000 $ d'Exp1 est indicatif, pas hérité) | 0 | — (mesure) | — |
| **E2-C2** | **Évaluation unique sur Research-2** — H-R1 et T-BH, **3 modèles de fill, `pessimistic` décide** (la dimension « modèles de stop » est SANS OBJET : aucun des deux bras ne porte d'ordre stop, voir E2-0d). **Regard 1/2** | 1 | **Écran d'existence, forme V5.2** : `R_an(H-R1) > 0` et `SR > 0,3` en ponctuel ; réfutation si borne haute 90 % de `SR` < 0,3. La comparaison à T-BH est publiée ici en **descriptif** (même regard, ne fonde rien) — *le Calmar sur 0,74 an pend à un épisode de maxDD observé une fois : la revue ChatGPT a relevé, à raison, que c'est le défaut exact qui avait fait descendre le gate Calmar de C2 vers N2 dans V5.2* | **E2-K1** : l'écran échoue → **STOP, coût total ~2-3 jours** — pas de rattrapage, pas de variante |
| **E2-D** | Validité : invariance par préfixe (régime 1d inclus) ; permutation | 0 (validité) | fuite exclue | fuite → retour E2-0 |
| **E2-E** | **Holdout-2, une fois** (**regard 2/2**) + dérivation de `r` + stress de capacité à `C_max` | 1 | **E2-N2** : signe conservé · **`Calmar_robuste(H-R1) ≥ Calmar_robuste(T-BH)` — décisionnel ICI et seulement ici**, avec `maxDD_robuste = max(Q95 bootstrap-365j Research-2, maxDD observé Holdout-2)` calculé **pour chaque bras** · `R_an/maxDD_robuste ≥ 0,4` | **E2-K2** : dégradation totale ou ratio < 0,4 ou ≤ T-BH en robuste |
| **E2-F/G/H** | *(seulement si E2-N2 passe, et rien n'en est construit avant)* : exécuteur + testnet 7 j → shadow 14 j (parité signal) → **micro-live borné au `C_min` DÉRIVÉ d'Exp2** (règle gelée, re-lu avec le `r` d'E2-E ; les 2 000 $ d'Exp1 sont indicatifs), 90 j, gelé | 0 | portes V5.2 §12.1 inchangées | K3/K4/K5 inchangés — **avec l'amendement de signe K3 requis avant G** (incohérence déjà déclarée au handoff) |

**N3 (conviction)** : borne basse 95 % de `R_an` > 0 sur **Holdout-2 +
forward gelé uniquement**, Bonferroni sur le registre confirmatoire.

## 5. Budget de regards et multiplicité

- **Deux évaluations d'issue pour toute l'expérience** (E2-C2, E2-E), après
  correction de l'outillage — la leçon des 4/3 d'Exp1 est corrigée AVANT, pas
  après. Aucune exemption ; toute exécution supplémentaire compte,
  `α/(k×m)`.
- **Registre confirmatoire : 2 tests** — `R_an(H-R1)` en borne sur données
  propres, et `Calmar_robuste(H-R1) − Calmar_robuste(T-BH)` à E2-E. z ≈ 2,24.
- **Statut de l'écran E2-C2, formalisé** : c'est un **gate d'ÉLIMINATION**
  (le statut N1 de V5.2 — « élimine, ne démontre rien »), PAS un test
  confirmatoire, et il ne consomme pas la multiplicité. Justification
  pré-outcome : la correction de multiplicité borne la probabilité de fausse
  ACCEPTATION ; passer l'écran n'affirme rien (37 % des nulles le passent,
  caractéristique pré-enregistrée) — un gate qui ne peut que tuer ne produit
  pas de fausse acceptation. L'effet de sélection qu'il induit (seuls les
  survivants atteignent E2-E) est neutralisé par construction : l'estimation
  confirmatoire porte sur **Holdout-2, fenêtre disjointe jamais utilisée par
  l'écran** — conditionnellement au passage, elle reste non biaisée. Tout le
  reste est descriptif et ne peut fonder aucune acceptation.
- Zéro paramètre libre : la spec H-R1 est un copier-coller de la déclaration
  C0 pré-Exp1 ; le seul choix nouveau (T-BH comme témoin) ne comporte aucun
  nombre à régler.

## 6. Économie, et le risque économique n°1 : le funding

Arithmétique de constantes (pas un regard) : la seule composante d'INTÉRÊT du
funding HL est 0,00125 %/h ≈ **10,9 %/an du notionnel**. Au sizing
`1R = 2,5×ATR`, le notionnel vaut 13-40× le risque, donc **l'intérêt seul
coûte ~1,5-4,4R/an par position tenue en continu** — avant la prime, qui est
positive (contre les longs) précisément en régime haussier. Un système
long-quasi-permanent sur perps porte donc un drag structurel de première
grandeur que le +100R d'Exp1 ne facturait que partiellement (funding 29/233
au moment du run — biais optimiste déclaré au verdict).

**Conséquences protocolaires :** *(a)* funding complet = bloquant E2-0 ;
*(b)* la décomposition prix/frais/funding est publiée à chaque readout ;
*(c)* si H-R1 échoue à cause du funding, c'est un **résultat économique**
(la forme perp ne convient pas à une exposition longue permanente) — pas un
motif d'inventer un correctif dans cette expérience.

Barre économique : inchangée de V5.2 — `R_an/maxDD_robuste ≥ 0,4` à E2-E,
K5(c) à 6,2 %/an à `C_max`, tolérance 20 %, kill à 25 %. **Micro-live borné
au `C_min` D'EXP2** : ce qui est gelé est la **règle** (survie ≥ 90 % à
l'arrondi `szDecimals`, arrondi aux 500 $ sup., notionnel min 10 $, `N_max`
finançable), le nombre est une **sortie** — re-dérivé en E2-C1 sur la
distribution de signaux de H-R1, puis re-lu avec le `r` dérivé à E2-E, avant
tout engagement. *Les 2 000 $ d'Exp1 (signaux H1/H2, `r` provisoire 0,5 %)
ne sont qu'une mesure indicative ; à ce niveau la perte max au kill serait
25 % × 2 000 = 500 $.*

## 7. Temps et coût jusqu'au premier verdict utile

| | Effort |
|---|---|
| E2-0 outillage | 0,5-1 j |
| E2-C1 + E2-C2 | 0,75 j |
| E2-D + E2-E | 1 j |
| **Total dev jusqu'au verdict recherche** | **~2-3 jours** |
| Chemin STOP le plus court | E2-K1 au jour ~2 |
| Si GO complet : F/G/H | +2,5 j dev, puis 7+14+90 jours calendaires |

Coût API/infra : ~0 $ (données publiques, VPS existant, zéro LLM).

## 8. Décisions qui nécessitent Vincent

1. **Geler ou amender cette proposition** après la revue ChatGPT — puis
   pré-enregistrement hashé (nouvelle entrée, nouveau doc versionné).
2. **Signature de mandat** : le premier système live serait un **timing de
   bêta long-only** (long crypto en régime haussier, flat sinon). C'est
   directionnel au sens strict, mais c'est une identité — elle mérite un
   oui explicite, pas un défaut.
3. **Confirmer l'exclusion du côté short** de cette expérience (différé,
   futur prereg séparé) — ou l'exiger maintenant, ce qui ajoute un slot de
   multiplicité et ~0,5 j.
4. **Confirmer la reconduction** de `C_max`/`J`/`V`/tolérance, et que le
   capital micro-live sera le **`C_min` dérivé d'Exp2** par la règle gelée
   (2 000 $ Exp1 = indicatif seulement).
5. L'amendement de signe K3 (déjà signalé) — à hasher avec le gel Exp2 ou
   avant toute étape G.

## 9. Risques de contamination/overfit — le fait que C0 a été découvert par Exp1

| # | Risque | Réalité | Mitigation dans ce protocole |
|---|---|---|---|
| 1 | **Sélection conditionnée au résultat observé** : on étudie C0 PARCE QU'il a brillé sur Research-1 | Réel et irréductible — c'est du post-hoc de sélection | *(a)* les paramètres de C0 ont été gelés AVANT toute évaluation d'Exp1 (jamais réglés sur le résultat) ; *(b)* le mécanisme (filtre de tendance SMA) a 50 ans de littérature multi-actifs — le prior existe hors de nos données ; *(c)* l'évaluation n'utilise QUE des fenêtres jamais lues ; *(d)* la barre exige de battre T-BH, pas seulement d'être positif |
| 2 | **Forking paths sur les variantes** (SMA100 ? short ? filtre funding ?) | Le chemin classique vers le faux positif | Spec verrouillée à l'identique ; toute variante = prereg séparé + slot de multiplicité ; interdiction écrite §2 |
| 3 | **Le builder connaît Research-1** | Je sais ce qui y a marché | Aucun nombre d'Exp2 ne diffère de la déclaration pré-Exp1 ; le seul ajout (T-BH) durcit le test, il ne l'assouplit pas |
| 4 | **Fenêtre propre courte (~1 an), une seule phase de marché** | Verdict sous-puissant, « indéterminé » probable | Assumé et écrit (§3) ; doctrine du pari borné (500 $ de perte max au kill) ; le forward gelé est l'accumulateur N3 ; la phase couverte est plutôt DÉFAVORABLE au long-only — le biais de fenêtre joue contre l'hypothèse, pas pour |
| 5 | **Le +100R d'Exp1 comme ancre mentale** | Attentes gonflées (funding partiel, borne basse d'exposition, phase haussière) | Aucun seuil d'Exp2 ne référence ce chiffre ; le readout Exp1 est déclaré contaminé (§3) ; le drag de funding est chiffré d'avance (§6) |
| 6 | Réutiliser la fenêtre validation de V5.2 comme research d'Exp2 | Changement d'affectation d'une fenêtre | Légitime : jamais lue (LOOKS en fait foi) ; l'affectation est re-déclarée dans le nouveau prereg hashé |

---

**Revue adversariale ChatGPT (2026-08-31) : GO WITH CONDITIONS — les trois
objections instruites VALID et intégrées ci-dessus** : (1) le gate Calmar
retiré de E2-C2 (statistique d'extrême sur 0,74 an), décisionnel à E2-E en
robuste seulement ; (2) T-BH formalisé (sizing figé à l'entrée, churn
d'univers, funding continu, limite spot déclarée, symétrie de sortie
d'univers tranchée) ; (3) `C_min` redevient une sortie mécanique de la règle
gelée, le 2 000 $ d'Exp1 est indicatif.

*STOP. Aucun backtest, aucun readout Exp2 n'a été exécuté. Prochaine étape :
revue adversariale ChatGPT de ce document, arbitrages §8, gel + prereg, puis
E2-0.*
