---
resultat_executable: Une campagne de mutations interrompue reprend au premier mutant non terminé quand sa clé établit que toutes les entrées exécutées sont identiques, et repart de zéro sinon, sans jamais publier l'artefact officiel avant une campagne complète.
source_autoritative: scripts/mutate_execution.py
lignes_production_estimees: 250
branches_non_nominales: 4
budget_semantique: 5
---

# Tranche — Reprendre exactement une campagne interrompue

*Mandat Vincent 2026-09-16, second résultat. Base réelle : `1077347`
(`origin/main`, contient « Répondre aux clics », #495). La session produit
a confirmé n'avoir ni campagne en cours ni modification non intégrée du
harnais ou de son artefact ; cette session est propriétaire du harnais, de
l'artefact et du créneau de mesure jusqu'à la clôture. Plan matériel déjà
relu adversairement par Fable.*

## Incertitude décisionnelle réduite

**Une campagne interrompue doit-elle se repayer en entier ?** Une campagne
complète coûte 52 à 55 minutes à trois travailleurs (clôture de #495). Une
veille du Mac, un redémarrage ou une expiration au 400e mutant sur 492
jetait tout. La question se ferme en rendant la reprise **possible et
exacte** : elle ne réutilise un résultat que si la clé établit que ce qui
l'a produit est identique à ce qui s'exécuterait maintenant.

## Métrique primaire

Aucune métrique de la machine. La livraison protège la **vitesse
d'amélioration** (`ROADMAP-V5.2` §1.0bis) sans toucher aux preuves : aucun
verdict de mutation ne change de sens.

## Chemin nominal

1. `run()` construit les arbres de campagne, puis calcule la **clé de
   reprise** AVANT la suite de référence : six familles d'empreintes —
   `arbre` (chaque fichier de l'arbre copié, `.git` exclu), `catalogue`,
   `commande` (interpréteur et argv exacts, désélections comprises),
   `harnais` (ses octets), `configuration` (délai, échantillon, nombre de
   travailleurs), `environnement` (`environnement()`, interpréteur, version
   complète, plateforme) — et, pour chaque mutant, l'empreinte de l'**arbre
   complet après application** de ce mutant.
2. `main()` nomme un journal par destination, hors du dépôt **et hors du
   répertoire temporaire**, sous `~/.cache/openinterests/campagne-reprise/`
   : le garde mémoire qui lance les campagnes fixe `TMPDIR` sur un dossier
   qu'il supprime en sortie, et y ranger le journal l'aurait effacé à chaque
   interruption (constaté en lisant le garde avant la démonstration réelle). S'il existe et que sa clé est identique, chaque ligne valide
   rend un mutant **déjà terminé**, qui n'est pas rejoué.
3. Le journal est réécrit durablement (en-tête et mutants repris), puis
   chaque mutant terminé y est ajouté par une ligne `fsync`ée **avant**
   d'être compté.
4. Avant chaque suite, le fichier muté sur le disque est comparé à
   l'empreinte que la clé lui attribue.
5. La campagne complète rend ses résultats dans l'ordre du catalogue,
   repris et neufs mêlés ; une campagne reprise porte
   `reprise.mutants_repris`, que `normaliser()` retire comme les durées.
6. L'artefact est publié par le remplacement atomique existant, puis le
   journal est retiré.

## Chemin d'erreur

Quatre branches, quatre gestes :

1. **Entrée différente ou journal abîmé** (clé différente, en-tête
   illisible, ligne illisible, rang en double ou hors catalogue, clé de
   mutant ou mutation qui ne correspond pas) → « REPRISE REFUSÉE — <motif> :
   campagne complète », qui nomme les **familles** qui diffèrent ; le
   journal est remplacé et **tout** est rejoué. Geste : aucun, la campagne
   complète est la réponse.
2. **Fichier muté sur le disque différent de celui que la clé nomme** →
   `CampagneIndeterminee`, fichier restauré, rien publié. Geste : relancer ;
   le mutant n'est ni tué ni survivant.
3. **Arbres de campagne différents entre travailleurs** → arrêt avant toute
   mesure. Geste : relancer, l'environnement de copie est en cause.
4. **Journal impossible à écrire** → panne d'un travailleur, arrêt de tous,
   comme toute panne. Geste : libérer le disque et relancer.

## Interruption

Expiration, `SIGTERM` ou `Ctrl-C` : le mutant en vol n'a aucune ligne — il
n'est **ni tué ni survivant** et sera rejoué ; les mutants terminés restent
dans le journal, déjà sur le disque. L'artefact officiel n'est pas touché.
Une dernière ligne coupée en cours d'écriture est ignorée : seul ce mutant
est rejoué.

## Reprise

Relancer **la même commande**. Toute différence d'entrée — code, tests,
catalogue, commande, harnais, configuration ou environnement — refuse la
reprise en bloc : aucune réutilisation partielle.

## Surfaces jumelles

- **La commande de la suite** : une seule définition, `_commande()`, lue
  par `_suite()` pour lancer et par `identite()` pour reconnaître.
- **Le fichier muté** : l'empreinte que la clé attribue et le contenu que
  `_mesurer()` écrit sont confrontés sur le disque avant chaque suite.
- **La normalisation** : `normaliser()` reste la seule définition, utilisée
  par la comparaison des campagnes ; elle retire la note de reprise comme
  elle retire les durées.

## Doubles nécessaires

Le double de la suite est **strict et déterministe** : il ne connaît pas le
catalogue, lit l'arbre, refuse deux fichiers mutés à la fois, et décide
tué/survécu sur l'empreinte du contenu muté — un résultat réutilisé à tort
se verrait. Il expire à l'appel déclaré. Les arbres de campagne sont réels
(copies du dépôt), les journaux et artefacts sont de vrais fichiers.

## Bloqueur MVP contre dette

**Bloqueur** : chaque interruption repaye une heure de campagne, et la
seule parade était de ne pas interrompre.

**Dette nommée** :

- un journal abandonné (campagne jamais relancée, worktree retiré) reste
  dans le cache de l'utilisateur ; il ne sert qu'à une destination au
  chemin identique et n'est jamais une preuve. Checkpoint : aucun.
- le harnais n'est pas dans son propre catalogue (il ne peut pas se muter
  lui-même) : ses garanties sont tenues par des tests, et une passe de
  mutations manuelles a été jouée avant le push (ci-dessous).

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| une interruption après plusieurs mutants ne garde que les terminés | `test_an_interruption_keeps_only_the_finished_mutants` |
| une reprise exacte ne rejoue pas les mutants terminés | `test_an_exact_resume_does_not_replay_finished_mutants` |
| résultat final identique à une campagne complète | `test_a_resumed_campaign_equals_a_complete_one` (deux interruptions) |
| idem à deux travailleurs, ordre du catalogue | `test_a_resume_with_several_workers_keeps_the_catalogue_order` |
| refus pour chaque famille : arbre (test, code), catalogue, commande, harnais, environnement, configuration (délai, travailleurs) | `test_any_changed_input_refuses_the_resume` ×6, deux scènes de configuration, `test_a_changed_interpreter_is_a_changed_command` |
| chaque famille nommée seule | `test_each_family_is_named_alone` |
| un refus remplace le journal | `test_a_refused_resume_starts_a_new_journal` |
| journal abîmé refusé en bloc, neuf formes | `test_a_damaged_journal_is_refused_whole` |
| ligne coupée : seul ce mutant est rejoué | `test_a_torn_last_line_replays_only_that_mutant` |
| fichier muté confronté à la clé, puis restauré | `test_a_mutated_file_that_is_not_the_keyed_one_stops_the_campaign` |
| la clé nomme le fichier que la suite a réellement trouvé | `test_the_key_names_the_file_the_suite_actually_ran_on` |
| artefact précédent identique à l'octet après interruption et reprise refusée ; publié et journal retiré à la fin | `test_the_former_artefact_is_byte_identical_until_completion` |
| le journal réel vit hors du dépôt et hors du répertoire temporaire | `test_the_real_journal_lives_outside_the_repo_and_the_temp_dir` (fichier de frontière) |
| un essai ne reprend pas l'officiel | `test_a_trial_never_resumes_the_official_campaign` |
| format inchangé sans reprise | `test_a_complete_uninterrupted_campaign_carries_no_resume_note` |

**Passe de mutations manuelles, avant le push** : vingt-deux défauts
injectés dans le code de reprise (file non filtrée, clé ignorée, clé de
mutant ignorée, doublon accepté, mutation non vérifiée, journal non retiré,
fichier muté non confronté, chaque famille vidée, dernière ligne gardée,
inscription sautée, refus ignoré, en-tête non typé, note de reprise absente
ou non normalisée, arbre du mutant ignoré, arbre réduit aux tests, journal
dans le répertoire temporaire, journal commun à toutes les destinations).
Deux survivaient au premier passage — le nombre de travailleurs et un arbre
réduit aux tests ; deux scènes ont été ajoutées, puis **vingt-deux sur
vingt-deux tuées**, la base étant verte sous le même interpréteur.

## Round correctif — gate du premier push

Run `35154311501`, tête `95565e1` : `tests` vert ; gate **INCOMPLET** (deux
pannes d'API), rejoué une fois par `--failed` sans repayer la suite, puis
**BLOCK** sur le seul morceau du fichier de reprise : « aucun test ne
vérifie que la vraie valeur du journal est hors du dépôt et hors de
`TMPDIR` ». **Vérifié faux mécaniquement** — la scène existe dans
`tests/test_mutation_frontier.py`, jugée dans un autre morceau, et tue la
mutation « journal dans le répertoire temporaire ». Correctif : le renvoi
est écrit à côté de la fixture qui isole le journal. Au passage, le
commentaire sur l'ordre de l'échantillon, resté au-dessus d'une ligne
déplacée, rejoint son affectation.

**Dette nommée** (constat non bloquant) : le chemin du journal est calculé
à l'import par `Path.home()`, qui lèverait sous un compte sans répertoire
personnel résolvable ; les campagnes se lancent à la main sur le Mac.
Checkpoint : avant toute campagne lancée par un service.

## Démonstration réelle, avant le push

*Observation sur le vrai harnais, pas une preuve de CI.* Sous le garde
mémoire, interpréteur 3.12 sans SDK, `PYTHONPATH=src`, trois travailleurs,
essai de 30 mutants vers une sortie hors dépôt :

1. interrompue par `SIGTERM` au groupe de la charge : **9 mutants** dans le
   journal, aucun essai publié, `KeyboardInterrupt` de démontage ;
2. **la même commande** relancée : « REPRISE : 9 mutant(s) déjà terminé(s)
   sur 30, entrées identiques », **21 mesurés**, 0 survivante, 131,5 s,
   journal retiré après publication ;
3. une campagne complète des mêmes 30 mutants, sans interruption, vers une
   autre sortie : 184,8 s ;
4. `scripts/compare_campagnes.py` : **IDENTIQUES sur 30 résultats
   normalisés** — détections, tests tombés, comptes, ordre.

L'artefact officiel `docs/machine/MUTATION-EXECUTION.json` n'a pas été
touché (empreinte identique à `origin/main`).

Deux leçons de la démonstration, sans effet sur le code livré : la sortie
d'une campagne redirigée vers un fichier est tamponnée (guetter le journal,
pas le journal de sortie), et la charge se cible par son groupe, jamais par
une recherche qui attrape le garde.

## Règle d'arrêt

L'unité s'abandonne si elle exige : de modifier le catalogue ou une règle
de verdict, de publier un artefact partiel, de réutiliser un résultat sous
une clé différente, de relancer la campagne officielle sans nécessité, ou
plus de douze fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | **250** | 50 sous la cible de 300 | mesurée : **250** lignes ajoutées dans le harnais, dont la liste d'arguments déplacée dans `_commande()` |
| `branches_non_nominales` | 4 | 4 sur 8 | — |
| `budget_semantique` | **5** (estimé 4) | 1 sur 6 | mesuré 7 au premier scellement, ramené à 5 en laissant en place un commentaire que le déplacement doublait et en resserrant l'en-tête des tests ; le harnais seul, fichier de 4 300 lignes, se découpe en deux morceaux — sous-estimation, pas élargissement : même périmètre |
| fichiers | **5** (estimés 4) | 7 sur 12 | brief, harnais, tests de reprise, tests de frontière (isolement du journal), marqueur |

**Aucune campagne officielle n'est relancée** : aucun fichier muté ni le
catalogue ne changent, et l'empreinte de l'artefact reste celle du code
mesuré. **Chevauchement** : aucune PR ouverte ne touche ces fichiers.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
par le bloc de `scripts/cloture_livraison.py` dès que celui-ci est sur
`main`.
