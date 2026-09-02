# Amendements de harnais — registre append-only

*Le harnais est « versionné, golden-pinné — jamais spécifique à une
expérience » (`docs/MACHINE-V2.md` §1.1). Une batterie, un registre ou un
compteur qui change en silence est un gate qui a bougé sans que personne
l'ait décidé. Ce fichier est la trace : une entrée par amendement, ajoutée,
jamais modifiée.*

**Ce qu'un amendement ne peut jamais faire** (invariant 10/19, §3.7) :
franchir un gate, sauver un candidat déjà tué, ou s'appliquer
rétroactivement à un candidat dont le T0 précède l'amendement. Un
recalibrage de la batterie S2 ne vaut que pour les candidats futurs
(§6.10). Chaque entrée dit donc explicitement à qui elle s'applique.

**Règle de gouvernance §1.0bis** : chaque entrée nomme l'incertitude
décisionnelle qu'elle réduit et la métrique primaire qu'elle améliore ou
protège.

---

## H-A1 · 2026-09-02 — alignement du harnais sur R3 (§7.7)

| | |
|---|---|
| **Clause servie** | `MACHINE-V2.md` §7.7 (différé au mandat d'exécution), qui met en œuvre §1.0bis et §5bis |
| **Incertitude réduite** | Aucune ré-instanciation legacy §5bis n'est inscriptible aujourd'hui : quatre pièces du harnais la refusent. On ne sait donc pas si le premier candidat V2 peut exister — et c'est la seule question qui sépare la machine de son premier fill réel |
| **Métrique primaire protégée** | 2 — *time-to-first-real-risk*. Accessoirement 3 et 5, qui deviennent calculables au lieu d'être des colonnes vides |
| **Portée** | Le harnais seul. Aucun stage, gate, kill, seuil ni budget touché. Aucun candidat existant affecté : M1-C1 reste grandfathered sous son protocole propre, intact |
| **Outcomes lus** | Aucun. Rien de ce commit n'ouvre une archive, ne lance un backtest ni ne touche `LOOKS.jsonl` |
| **Commit** | voir `git log` de ce fichier |

**Les cinq corrections.**

1. **`research/prereg.py` — le verrou « un seul candidat actif ».** Verrou
   du comex 2026-08-16 (ère v4) : il refusait une deuxième `candidate_rule`
   tant que M1-C1 est ouverte. §5bis.11 rend l'état à deux *obligatoire*
   (« le legacy continue intact »). Le verrou ne cède désormais que devant
   une filiation §5bis.8 complète — quatre champs, ancêtre inscrit, vivant,
   jamais déjà migré, jamais lui-même un migré. Toute autre deuxième
   candidate reste refusée à l'identique. `active_candidate` devient
   `open_candidates` (pluriel) : décider sur « la » candidate active
   revenait à décider sur le legacy en croyant parler du migré.

2. **`machine/registry.py` — le schéma.** `derived_from` était un champ
   « hors gabarit §4.1 (typo ?) », et `build` refuse de dessiner une source
   qui ne valide pas : **la ligne de filiation exigée par §5bis.8 aurait
   rendu la Control Tower inaffichable.** Non annoncé par §7.7 ; trouvé au
   commit `053b495`.

3. **`machine/registry.py` — le point d'entrée.** Tout candidat non
   grandfathered devait entrer en `EXPLORING`. Un migré n'explore jamais
   (§5bis.4 : S1 consommé par référence, jamais rejoué) et son entrée EST
   son gel (§5bis.6). Il entre donc en `FROZEN` — **d'un cran, pas de
   deux** : entrer en `STRESSED` ou au-delà sauterait le crash-test, le
   seul stage qui puisse encore le tuer sur fenêtres brûlées. Non annoncé
   par §7.7.

4. **`machine/control_tower.py` — le throttle.** Il comptait tout gel ; le
   gel du migré aurait affiché 5/2 au lieu de 4/2. §5bis : « une
   ré-instanciation legacy conforme n'y compte pas (elle compte partout
   ailleurs) ». Elle reste donc dans le dénominateur de sélection et dans
   M, et la page **nomme** l'exemption. Propriété centrale, testée :
   *l'exemption se mérite par une filiation complète ; une filiation
   malformée FAIT LEVER, elle ne fait jamais baisser le compteur.*

5. **`machine/control_tower.py` — la ligne KPI.** Elle rendait les cinq
   noms de R2 sous forme de cinq tirets qu'aucun code ne calculait. Elle
   rend maintenant les cinq métriques primaires de §1.0bis, **mesurées**
   sur les sources append-only, avec leur source publiée et `UNKNOWN`
   assorti de sa raison — jamais 0. `PREREGISTRATIONS.jsonl` devient la
   troisième source lue (uniquement ses lignes `program_open`, qui
   démarrent les horloges 2 et 3).

**Ce que cet amendement n'établit pas.** Il rend la migration
*inscriptible*, pas *justifiée* : l'identité stricte des règles (§5bis.1-3),
l'absence de regard forward (§5bis.5) et l'interdit de fenêtre (§5bis.7)
ont chacun leur gardien ailleurs — le hash de règle, `docs/v5/LOOKS.jsonl`,
`DATA-EPOCHS.md` et l'allowlist du driver S2. Aucun n'est présumé ici.
