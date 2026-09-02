# Note de gouvernance — candidat invalidé, et ce que la spec permet ensuite

**2026-09-02. Aucun résultat n'est ouvert ici. Aucune donnée corrigée n'est
lue.** Cette note dit ce que le protocole gelé autorise, pour que la
prochaine décision de Vincent se prenne sur des règles, pas sur des
souvenirs.

---

## 1 · Le texte applicable

`docs/MACHINE-V2.md` §1.2.4, verbatim :

> **La recherche ne touche jamais un gelé** : candidats gelés, champions et
> leurs journaux vivent sous des chemins que S1 n'importe jamais ; toute
> correction d'infra sur un gelé qui change la sémantique du signal =
> nouveau candidat (retour S2).

Et §1.1, qui en donne la conséquence d'identité :

> **Candidat** : […] sha256 du bundle (règles + paramètres + témoins +
> signe attendu). **Toute modification = nouveau candidat, nouveau T0,
> preuve antérieure annulée**.

**Application.** Corriger le funding ne touche pas une ligne de règle, mais
change les signaux produits — PUMP le démontre : `funding` réel positif,
donc branche A muette, alors que le zéro fabriqué la déclenchait. C'est un
changement de sémantique du signal au sens de §1.2.4. Le candidat ne se
répare pas sous la même identité.

---

## 2 · État imposé au candidat

| | |
|---|---|
| Candidat | `M1-C1-V2`, `sha_bundle` `8886859535eb167e` |
| Registre | statut technique `KILLED` — le seul terminal que §2 rende atteignable depuis STRESSED |
| **Motif terminal déclaré** | **`invalidation`** — champ autoritatif `verdict_kind`, dont dépendent TOUS les compteurs et §S2.10 |
| Page d'état | affiche **`S-INVALIDÉ`** et **INVALIDÉ *(exécution invalide — aucun verdict)*** — jamais « killed » |
| Crash-test, issues | **0 PASS · 0 KILL · 1 INVALIDATION** |
| Micro-live | **non éligible**, définitivement sous cette identité |
| Crash-test | rapport `83ecc550…` conservé, **son PASS ne vaut plus** |
| Validation technique | horloge du `2026-09-02T09:11:34Z` **sans aucun crédit décisionnel** |
| Signaux | **0 / 5** ; PUMP exclu (fabriqué, démontré) |
| Collecteur du candidat | arrêté (agent de planification déchargé) |
| Collecteur de la stratégie historique | **EN QUARANTAINE** — refuse de tourner, même défaut |

**Rien n'est supprimé.** Les cycles, parités, signaux et rapports restent
lisibles : un journal qui efface ses lignes ne prouve plus qu'elles ont
existé, et c'est précisément ce qu'un audit doit voir.

**Le motif est une donnée, plus une phrase.** `KILLED` est le seul état
terminal que la state machine rende atteignable depuis STRESSED : il porte
donc deux faits sans rapport. Le champ `verdict_kind` les sépare —
`battery_kill` (un verdict, qui compte et déclenche §S2.10) contre
`invalidation` (une exécution invalide, qui ne compte nulle part et ne
déclenche rien). Un terminal sans motif déclaré **invalide le registre** :
ni l'un ni l'autre par défaut, et visible au lieu de se ranger du côté qui
arrange. Confondre les deux ferait tuer un programme par un bug de
collecte.

**Invalidation ≠ KILL.** Le §S2.10 fait tuer le *programme* par un KILL
**déclaré par la batterie** quand le budget de gels est épuisé. Ici la
batterie n'a rien tranché : elle a tourné sur des données fausses. La
conséquence §S2.10 n'est donc **pas déclenchée d'office**, et le sort du
programme reste la décision de Vincent — pas un effet de bord d'une ligne
de registre. *Lecture explicite, à contredire si Vincent la juge trop
favorable.*

---

## 3 · Effet sur les compteurs et le throttle

| Compteur | Effet |
|---|---|
| Candidats gelés depuis l'origine | **reste 5.** Un gel a eu lieu ; l'invalider ne le fait pas disparaître. Le dénominateur de sélection mesure la recherche effectuée, pas la recherche réussie |
| `M` (entrés en micro-live) | **0**, inchangé |
| Capital engagé / perte max | **0 $**, inchangé |
| Throttle mensuel | **4/2, inchangé.** La ré-instanciation n'y comptait pas (§5bis) et l'invalidation ne rend aucun slot |
| Budget de gels du programme M1 | **consommé : 2/2** (§5bis.9 — la migration était le 2ᵉ et dernier). Un nouveau candidat sous M1 **n'a plus de budget S1** |
| Taux de kill par stage | **`S-STRESSED 0/1`** — l'invalidation n'y entre pas, parce qu'elle ne répond ni à « ce stage tue-t-il trop » ni à « pas assez » |

Le point dur est la ligne « budget de gels » : **la spec gelée ne prévoit
pas de rendre un gel invalidé.** C'est le premier obstacle formel à un
nouveau candidat sous M1.

---

## 4 · Procédure existante pour enregistrer un nouveau candidat aux mêmes règles

**Il n'y en a pas.** Trois obstacles, tous dans le texte gelé :

1. **§5bis est épuisée.** « Une SEULE FOIS », ensemble éligible fermé au
   gel `{M1-C1}`, et « aucune troisième ré-instanciation ». Le harnais le
   refuse déjà mécaniquement (`prereg.migrations_of`).
2. **Un nouveau candidat serait ORDINAIRE** (§5bis.10 : « tout candidat
   dérivé d'un candidat migré est un candidat V2 ordinaire : throttle
   plein »). Il paierait donc le throttle — **actuellement 4/2, dépassé**.
3. **Le budget S1 du programme M1 est épuisé** (2 gels sur 2, §S2.10).

**Conclusion : autoriser un nouveau candidat n'est pas une opération de
routine.** C'est un arbitrage de Vincent qui doit être écrit, et
probablement une nouvelle version hashée de la spec — voir §7.

---

## 5 · Traitement autorisé des fenêtres déjà brûlées

Inchangé, et ce n'est pas une bonne nouvelle :

- la fenêtre d'exploration `2024-10-29 → 2026-06-01` **reste brûlée**. Une
  donnée corrigée ne « débrûle » rien : ce qui a été regardé l'a été ;
- elle reste utilisable pour **explorer (S1) et casser (S2)**, jamais pour
  confirmer (§1.2.1) ;
- **Holdout-2 reste scellé** (§1.2.3) — ouverture unique, décision Vincent,
  pré-enregistrée AVANT ;
- la fenêtre `[T0 legacy, T0 migré)` reste interdite au migré ; le migré
  étant mort, la clause perd son objet mais pas sa trace.

**Le vrai coût est ailleurs** : l'exploration historique qui a *sélectionné*
la stratégie a lu ces fenêtres avec le même funding fabriqué. Refaire une
exploration sur données corrigées **relirait des fenêtres déjà brûlées**, et
ne produirait donc pas une preuve — seulement un nouveau candidat à geler
puis à confirmer en avant.

---

## 6 · Valider un nouveau driver sans recalibrer les témoins

Le problème, énoncé nettement : les cibles de parité
(`Calmar_robuste` 0,831 / −0,023 / −0,008) viennent du run contaminé. Sur
données corrigées, **elles ne peuvent pas être reproduites** — et les
changer pour coller à un nouveau run serait ajuster le témoin à la réponse
qu'il est censé fournir indépendamment. C'est interdit, et ça le reste.

Trois voies existent, par ordre de solidité :

1. **Parité de CODE, pas de RÉSULTAT.** Épingler la ré-expression des
   témoins contre l'implémentation historique **sur les mêmes données
   d'entrée** — contaminées ou non, peu importe : ce qui est prouvé est que
   les deux calculent la même chose. C'est ce que fait déjà
   `tests/test_e2_adapter.py` pour l'adaptateur Exp1 (`_entries_for`
   reproduit `run._entries` exactement). **C'est la voie propre**, et elle
   ne demande aucune cible chiffrée ;
2. **Cibles gelées AVANT le run**, dérivées analytiquement et
   pré-enregistrées — possible seulement là où le résultat est calculable à
   la main ;
3. **Aucune cible**, et les témoins déclarés non validés. Inacceptable :
   K-S2b tranche sur eux.

**Recommandation : la voie 1.** Elle ne dépend d'aucun chiffre historique,
donc la contamination ne l'atteint pas.

---

## 7 · Faut-il une nouvelle version de la Machine V2 finale ?

**Oui, si Vincent veut autoriser un nouveau candidat sous M1.** Pas pour
l'invalidation elle-même — la spec la gère : §1.2.4 la qualifie, §2 rend
`KILLED` terminal, les compteurs suivent.

Mais trois blocages de §4 n'ont **aucune porte de sortie écrite** :
budget S1 épuisé, §5bis épuisée, throttle dépassé. Les franchir sans
amendement serait exactement ce que l'invariant 10/19 interdit :

> Le protocole gelé ne se modifie **jamais** pour faire passer un critère.
> Toute révision est une nouvelle version hashée qui **invalide les
> résultats antérieurs**.

Un amendement honnête serait une **R4** traitant la question générale — *que
devient un gel dont le run s'est révélé invalide pour cause de donnée
fausse ?* — décidée **avant** de savoir ce que donneront les données
corrigées, et jamais après. Écrire cette règle en connaissant déjà le
résultat serait la définition même de ce que la clause interdit.

---

## 8 · La décision qui revient à Vincent

**Arrêter définitivement le programme Positionnement**, ou **autoriser un
nouveau candidat correctement pré-enregistré** — ce qui suppose de trancher
les trois blocages du §4, probablement par une nouvelle version hashée.

**Aucun résultat corrigé ne sera ouvert avant cette décision et son gel.**
