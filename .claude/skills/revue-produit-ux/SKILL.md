---
name: revue-produit-ux
description: "Revue produit et UX AVANT de présenter un cadrage, des maquettes ou des écrans construits à Vincent : l'auto-revue du builder (besoin réel, parcours complets dans la peau de l'utilisateur, simplicité, cohérence entre surfaces, transitions d'une interface mise à jour sans rechargement, fidélité des calculs, preuves, note sur cinq), puis une revue indépendante par un agent à contexte neuf. Utiliser pour toute livraison destinée à validation, avant de republier toute modification d'écran (même petite, même faite sur un commentaire de Vincent : la passe courte du §0 bis), pour traiter une revue reçue (objections, note) ou quand Vincent demande de prendre de la hauteur. Ne pas utiliser pour un statut, une revue de code sans enjeu de parcours ou une opération."
---

# Auto-revue produit et UX — avant de présenter

Question de la première passe : **une personne peut-elle accomplir son objectif, comprendre sa décision et ses
conséquences, puis retrouver le résultat ?** Des champs présents et des tests verts ne suffisent pas.

**Le point de vue de l'utilisateur passe avant tout le reste** (Vincent, 2026-11-07 : « il faut que ce soit facile à
utiliser, prends de la hauteur et mets-toi à la place de l'utilisateur. Quel est son besoin ? […] C'est primordial ») :
la section 0 bis se fait en premier, à chaque revue, et ses conclusions ouvrent le rendu.

Cette revue est celle du constructeur, nommée **auto-revue**. Elle prépare la présentation. Elle ne remplace ni une
revue indépendante, ni la validation de Vincent. Elle n'autorise aucun développement, merge, déploiement ou opération :
ces règles restent dans les skills `livraison` et `qualite` et `CLAUDE.md`. Après la
validation de Vincent, l'agent merge lui-même ; il ne lui propose jamais de merger (skill `livraison`, §5).

## 0. Cadrer ce qui est revu

Nommer le stade : cadrage, maquette, produit construit, scène de test ou exécution réelle. Nommer aussi la tête exacte,
les surfaces touchées et les références validées dont on part (skill `qualite`, §5, mémoire du projet). Regarder
soi-même chaque capture, à 400 et 1 280 px. Un rapport de sous-agent est une déclaration à vérifier, pas une preuve.

## 0 bis. Le point de vue de l'utilisateur, d'abord

Avant de regarder les écrans en détail, et avant toute règle :

1. **Son besoin, en une phrase et dans ses mots** — ce qu'il veut obtenir, jamais la fonction qu'on construit
   (« je veux le Fib du mouvement que je vois », pas « choisir les pivots d'ancrage »).
2. **Son modèle mental** — comment pense-t-il la chose ? L'interface suit ce modèle, pas celui de nos données ou de nos
   calculs (il pense « ce mouvement-là », pas « tel sommet, puis tel creux »).
3. **Le chemin le plus court** — combien de gestes et de choix pour l'intention la plus courante ? Viser un geste par
   intention ; chaque choix de plus se justifie par une décision qu'il veut prendre.
4. **Le défaut juste** — sans rien toucher, le résultat est-il celui qu'il veut le plus souvent ? Le choix manuel est
   une issue, jamais le chemin.
5. **Les options** — sait-il laquelle prendre sans réfléchir ? Retirer toute option qui mène à un résultat qu'il ne
   voudrait jamais ; trois options lisibles valent mieux que dix exactes.
6. **Ses mots** — chaque mot à l'écran est-il un mot de trader ? Le vocabulaire de construction (pivot, ZigZag, ATR,
   « passed », anchor, quote) ne s'affiche pas.
7. **Ce qu'il voit pour décider** — au téléphone, sans le graphique derrière, peut-il encore choisir en sachant ce
   qu'il choisit ?
8. **Le signal des règles** — si le comportement demande beaucoup de règles pour être défini, l'interface est trop
   compliquée : simplifier le modèle avant d'écrire les règles.

L'auto-revue commence par deux lignes : « Le besoin de l'utilisateur » et « Ce que l'écran lui demande » (gestes,
choix, mots), puis l'écart entre les deux. Un écart qui rend l'intention courante difficile est IMPORTANT, BLOCKER s'il
la rend impossible ; il se corrige en changeant le modèle, pas en ajoutant une explication.

**La passe courte, à chaque modification d'écran** (Vincent, 2026-11-13 : « est-ce que le process de qualité inclut
bien une étape où on se met à la place de l'utilisateur ? »). Avant de republier ou de pousser une modification, même
petite, même demandée en commentaire, quatre questions sur l'écran modifié tout entier, pas sur le seul bloc touché :

- **Son besoin ici**, dans ses mots — pas la demande telle qu'écrite, ce qu'elle cherche à obtenir.
- **Ce qu'il veut voir en premier** sur cet écran, au téléphone comme à l'ordinateur — la modification le respecte-t-elle ?
- **Doublon** — ce qu'on ajoute existe-t-il déjà à l'écran ou sur la page (même chiffre, même libellé, même liste) ?
  « Une chose, un seul endroit ».
- **Ses mots** — chaque mot ajouté est-il un mot de trader, et dit-il quelque chose ?

La trace : deux lignes dans la réponse au commentaire ou dans le dossier — « Le besoin : … » et « Ce que l'écran lui
demande : … ». Si la réponse change la demande (un doublon, un ordre à inverser), le dire et proposer mieux plutôt
qu'appliquer à la lettre. Ce qui l'a rendue nécessaire : une lecture du marché ajoutée en tête de Data redisait la
liste en dessous, des soldes passaient devant les positions au téléphone, « Manual » restait sans sens — relevés par
Vincent, pas par le builder.

Exemple vécu (2026-11-07, bornes du Fib) : deux listes de pivots, une mention « passed », six règles — le besoin était
« le Fib du mouvement que je vois » ; la réponse simple est un seul choix parmi trois mouvements, chacun tracé.

## 1. Prendre de la hauteur

- **Rechercher avant de proposer** (skill `cadrage`, §3) : avant de soumettre une option,
  une règle, un libellé ou un seuil, regarder ce que font les produits de référence et ce que définissent les sources
  primaires ; trancher d'après cette étude ; une décision réservée à Vincent lui arrive avec ses sources et une
  recommandation, jamais en options nues.

- Quel besoin réel ? La solution le résout-elle, ou déplace-t-elle la complexité ailleurs ?
- Quelle complexité est introduite : nouvel état, nouvelle règle, nouveau champ, nouvelle surface ? Est-elle justifiée
  par une décision de l'utilisateur ?
- Une règle économique nouvelle (une fin d'ordre, une sortie, un défaut) se présente **à ratification**. Elle ne passe
  jamais pour une conséquence de la simplification ou d'un standard.

## 2. Se mettre dans la peau de l'utilisateur

Suivre un même utilisateur, un même objet et des données cohérentes, de la découverte jusqu'au suivi. Prendre les cas
représentatifs, pas seulement le cas heureux. Pour chaque étape :

**intention → ce que je comprends → informations disponibles → choix et geste → conséquence attendue → état obtenu**

Relever les allers-retours, les ressaisies, les dépendances cachées et les capacités manquantes. Relever aussi les
étapes de démonstration présentées comme imposées. Les états en attente et les états terminaux doivent rester distincts
(attendre, autoriser, ordre au carnet, position, annulation demandée, annulation établie). Voir
[parcours-et-pieges.md](references/parcours-et-pieges.md) pour les pièges déjà rencontrés.

## 3. Simplifier sans perdre la décision

- Garder le minimum de champs, de texte, de gestes et de choix simultanés. Un paramètre arbitraire se remplace par une
  convention sourcée ou par une règle produit dite comme telle, jamais par une valeur par défaut cachée.
- **Conserver l'information de décision déjà validée.** Toute disparition se signale ; une demande de simplification ne
  l'autorise pas.
- Réutiliser les composants validés, sans panneau ni refonte ajoutés. Pas de texte explicatif dans l'interface. Un
  objet principal et une action dominante par état. Un bouton dit son effet.

## 4. Vérifier la cohérence et la vérité

- **Surfaces :** Builder, listes, Telegram, page, graphique, confirmation et suivi disent la même chose, avec les mêmes
  identifiants, chiffres et mots, sur téléphone comme sur ordinateur.
- **Calculs :**
  - les chiffres de scène se **calculent** depuis les données de la scène, avec les fonctions du produit ou une
    référence écrite, jamais tapés ;
  - recalculer unités, arrondis, sens, instant et ancrages ;
  - vérifier que chaque option satisfait sa propre définition, son admissibilité et ses fins à l'instant montré.
- **Schémas :** ils expliquent la mécanique. Ne pas dessiner une grandeur dont l'origine est inconnue, par exemple une
  Target sans entrée.
- **Sources :** pour une convention, chercher la source de référence. Distinguer définition reconnue, défaut de
  plateforme et décision produit.
- **Compatibilité :** séparer les non-régressions exigées des changements attendus. Ces derniers sont listés, mesurés
  et ratifiés.
- **Une contradiction de scène est un BLOCKER.** Relire la règle dans le code, pas seulement la capture.

## 4 bis. Interfaces mises à jour sans rechargement

Une page qui se met à jour en place multiplie les états intermédiaires. Partir des **garanties de l'utilisateur**, puis
chercher ce qui les casse :

- **Garanties :** une réponse dépassée ne remplace jamais l'état récent ; chaque bouton visible correspond à une action
  encore disponible ; un choix n'est jamais perdu en silence ; ce qui est affiché est ce qui est enregistré.
- **Contre-cas à chercher :** une réponse retardée ou inversée ; une nouvelle action pendant une lecture ; une lecture
  pendant une écriture ; un échec réseau ; une transition automatique (rafraîchissement programmé, minuterie, clic
  produit par le code lui-même) pendant une interaction.
- **Éléments persistants :** suivre chacun sur le cycle complet de l'objet — par exemple préparation → confirmation →
  ordre → position → clôture → nouvelle préparation. Un bouton fixe, un menu ouvert ou un contrôle dont l'action disparaît
  doivent suivre l'état, pas l'écran de départ.
- **Ce que l'utilisateur voit doit être vrai** : un message de succès, une valeur dans un champ ou un état affiché
  correspondent à ce qui est tenu, jamais à une demande seulement envoyée. La preuve technique de chaque contre-cas
  (contre-cas exact, test qui échoue sans la correction, résultat observable) suit le skill `qualite`, §1 « Ce que vaut
  une preuve » ; pour les réponses retardées, `tests/inplace_harness.py`.

Principes de conception qui en découlent : [parcours-et-pieges.md](references/parcours-et-pieges.md), « Interfaces
mises à jour sur place ».

## 5. Prouver au bon stade

Dire pour chaque affirmation ce qui la porte : maquette, produit construit, scène de test (« TEST SCENE ») ou exécution
réelle. Une valeur injectée à la main dans une scène ne prouve pas que le producteur l'émet : vérifier le raccordement
entre producteur et consommateur. Nommer ce qui n'a pas été observé.

## 5 bis. Contrôles obligatoires avant de noter

Ils appliquent le skill `qualite`, §5 (Vincent, 2026-11-13), qui fait foi :
parcours suivis dans le navigateur, cohérence d'un même objet entre les pages, rendu final, états utiles (scène isolée
quand le compte ne les montre pas), tests de comportement pour chaque famille de défaut rencontrée. Vincent n'a pas à
les demander.

Six contrôles, chacun conclu par écrit, même quand le résultat est « rien à signaler » :
1. **Écran contre référence validée, ligne par ligne,** pour chaque écran du parcours principal, à 400 et à 1 280 px ;
   les autres écrans à une largeur au moins. Une information validée retirée sans décision est IMPORTANT, et BLOCKER
   si elle manque pour décider.
2. **Règles économiques.** Lister tout ce qui change quels ordres existent, s'exécutent ou s'annulent : fins, sorties,
   défauts, admissibilité. Chacun est-il présenté à ratification et lisible avant Approve ?
3. **Justifications et compatibilité.** Chaque « redondant », « inchangé », « sans effet » ou « conforme » revendiqué
   est vérifié par un contre-exemple cherché dans le code ou les données.
4. **Un seul dossier, une seule vérité.** Les documents du dossier (cadrage, inventaire, maquettes, BUILT, REVIEW) se
   contredisent-ils ? Une contradiction sur la règle soumise à validation est un BLOCKER ; ailleurs, IMPORTANT.
5. **Un même objet, les mêmes chiffres.** Pour chaque objet du parcours (une position, un trade fermé, une idée),
   relever ses chiffres, son origine et son état sur chaque surface qui le montre, à données et instants comparables ;
   une différence non comprise à l'écran est IMPORTANT. Puis les **états utiles** : vide, chargement, donnée manquante,
   refus, utilisateur sans configuration.
6. **Finition visuelle du rendu final** (Vincent, 2026-11-12 : « pas mal d'éléments d'UI pas très bien faits ou mal
   alignés »). **Une revue fonctionnelle favorable ne clôt jamais la vérification visuelle** : elle se fait à part, avec
   le skill `frontend-design`, sur chaque surface modifiée, à 400 et à 1 280 px, **menus et panneaux ouverts compris**.
   Regarder chaque capture soi-même et noter, puis **juger l'esthétique d'ensemble** par écrit (hiérarchie, densité,
   rythme, espaces vides, équilibre, comparés à Hyperliquid ou pump.fun : conforme aux références ne veut pas dire
   réussi) ; noter aussi : alignements (bords gauches communs, colonnes), espacements, largeurs
   (colonne centrée des pages du compte, aucun formulaire collé à gauche), typographie (échelle `--oi-fs-*`), contrôles
   identiques aux composants validés (cartes `pcard`/`prow`, champs des feuilles, boutons `btn`), **aucun texte rogné ni
   élément masqué**. Un défaut visuel ordinaire se corrige avant de présenter ; le bilan sépare la qualité des parcours
   de la qualité visuelle.

Chaque contrôle se conclut en une ou deux lignes. Un défaut que le builder a lui-même noté « ouvert » reste un défaut. Il est corrigé avant de présenter s'il est
ordinaire. S'il est matériel, il va dans les arbitrages.

## 6. Noter et conclure en une passe

La page présentée porte l'encadré « Ce que j'ai vérifié » du skill `qualite`, §7 « Avant de présenter à Vincent — la
liste » (trois lignes `data-check`) ; le hook de publication refuse la page sans lui.

Joindre l'auto-revue au dossier de revue (`REVIEW.md` dans `openinterests-reviews`), puis la citer dans la PR qui livre
les écrans :

0. **Le besoin de l'utilisateur et ce que l'écran lui demande** (section 0 bis), l'écart en une ligne.
1. **Verdict et note sur cinq — sur la solution pour l'utilisateur, jamais sur le document** (skill `qualite`,
   « La note juge la solution pour l'utilisateur »), argumentés et bornés au stade revu :
   - 3 : présent mais ambigu ;
   - 4 : parcours principal autonome, limites dites ;
   - 5 : parcours représentatifs simples et démontrés au stade annoncé. Jamais 5/5 sur des maquettes seules pour un
     produit.
2. **Ce qui fonctionne**, puis les **parcours suivis**.
3. **Défauts prioritaires.** Chacun porte une observation vérifiable, l'effet pour l'utilisateur et le résultat visé.
   Trois sévérités : BLOCKER, IMPORTANT, MINOR.
4. **Améliorations nécessaires pour viser 5/5**, et ce qui les démontrerait.
5. **Non vérifié**, avec le stade de chaque preuve.

## 7. S'arrêter quand c'est démontré

- **Une revue indépendante consolidée avant de présenter** (§8), puis les défauts ordinaires corrigés et prouvés en
  autonomie, dans le mandat (skill `livraison`).
- **S'arrêter** quand les critères du stade sont démontrés et qu'aucun défaut matériel ne reste ouvert. La recherche
  d'une meilleure note ne justifie pas une nouvelle passe ; une nouvelle revue seulement si une correction change ce
  qu'un utilisateur voit ou risque.
- **Une revue qui reste basse renvoie au dessin, jamais à Vincent** (Vincent, 2026-12-01, sur un Market Outlook présenté
  après une seconde passe à 2,5/5 : « Je ne comprend pas qu'on s'arrete à 2,5/5. Incroyable »). « Deux passes au plus »
  borne les relectures d'une même version, pas la qualité exigée : si la dernière passe laisse un défaut matériel ou une
  note faible pour l'utilisateur, l'écran repart en conception (autres formats, comparés à nos références), puis passe
  une nouvelle revue sur la nouvelle version. On présente un écran dont aucun défaut matériel ne reste ouvert — la note
  est une appréciation, pas un objectif, mais une note basse n'est jamais présentable telle quelle.
- **Deux passes sur un document sans changement pour l'utilisateur : s'arrêter**, puis prototyper ou mesurer sur les
  données d'usage ; un défaut du produit en service trouvé en chemin part seul, tout de suite, test d'abord.
- **Fermer explicitement** chaque objection : « fermée par … », après l'avoir reproduite (skill `qualite`, §1 « Ce que
  vaut une preuve »). Ne pas la rouvrir sous une autre forme ; ne pas rouvrir une surface validée sans conséquence
  démontrée.
- **Un seul bilan au checkpoint prévu.** Solliciter Vincent entre-temps seulement pour une décision réservée :
  changement matériel de parcours ou de contrat, règle économique, budget, autorisation indispensable. Le reste se
  tranche selon CLAUDE.md, « Décider et avancer » : comparer, choisir soi-même, annoncer en une ligne,
  avancer — jamais un menu d'options à trancher.

## 7 bis. Faire tester par des traders simulés avant de présenter

Vincent, 2026-12-12 : « utiliser un personnage, un bot de test qui se fait passer pour un utilisateur. Tu lui soumets
toutes tes maquettes, tu lui poses des questions, tu lui demandes des feedbacks et tu mettes à jour en fonction, jusqu'à
avoir la meilleure version à me proposer. Ensuite, tu me poses des questions. » ; 2026-12-13 : « avant de me montrer,
faut que tu fasses tester par les traders. Ça doit être une règle. »

Après l'auto-revue et avant la revue indépendante (§8), qui juge ainsi la version présentée, des agents neufs jouent un trader (Hyperliquid, TradingView, Coinglass, terminaux à la
Bloomberg au quotidien) et ne voient que les captures, jamais le cadrage ni nos intentions : à quoi sert l'écran, ce que
veut dire chaque chiffre et depuis quand, où cliquer et ce qu'on en attend, une tâche réelle. Corriger, puis refaire
tester, jusqu'à ce qu'aucun blocage sérieux ne reste ; présenter alors une seule version recommandée, leurs retours dits
simulés (dits sur la ligne `preuves` de la liste, skill `qualite`, §7), et seulement les questions qu'ils ne savent pas trancher.

## 8. Revue indépendante avant présentation

Après l'auto-revue et avant de présenter à validation, confier la revue à un **agent distinct, à contexte neuf**, dans
les budgets et limites du mandat. Consigne type : [revue-independante.md](references/revue-independante.md).

Le relecteur est celui du skill `qualite` (§2 et §3, qui font foi) : l'agent `relecteur` au cadrage et sur un texte,
`/code-review` sur du code, l'agent `relecteur-adverse` pour les ordres, le capital, les autorisations et l'isolation.
La sortie se garde dans le dossier de revue ; `REVIEW.md` et la PR disent l'outil, la tête, l'issue
et le sort des constats.

- **Ce qu'il reçoit :** le besoin de l'utilisateur, les décisions ratifiées, le mandat et les sources d'autorité, les
  artefacts sur la tête exacte (code, captures, tests). Il forme son premier avis **avant** de lire l'auto-revue.
- **Ce qu'il fait :** il reconstruit le parcours et les garanties attendues, puis examine le besoin produit, le contrat,
  la cohérence entre surfaces, le fonctionnement et la solidité des preuves. Pour chaque promesse importante, il cherche
  un contre-exemple réaliste et vérifie que les preuves couvrent réellement la promesse. Il distingue fait démontré,
  hypothèse et information non vérifiée.
- **L'ergonomie, sur chaque écran nouveau ou modifié** (Vincent, 2026-12-01 : « je veux dire sur tous les nouveaux
  ecrans et ceux que tu modifies pour la revue d'ergonomie ») : il juge en product designer exigeant, contre des produits
  de référence nommés, d'abord ceux du benchmark du projet (`openinterests-reviews/78-discovery-retail/REFERENCES.md` :
  pump.fun, Fomo, l'app Hyperliquid ; Vincent, 2026-12-01 : « appuie-toi sur les apps qu'on a déjà benchmark »), puis
  Binance, TradingView, Coinglass, Robinhood, Revolut, Coinbase ; Linear, Stripe, Vercel pour l'Admin, le parcours geste par geste (ouvrir, comprendre, choisir, agir, revenir), la hiérarchie (ce que
  l'œil lit d'abord), les proportions et l'équilibre visuel (taille relative des mots, des chiffres, des barres et des
  marges ; captures regardées à l'échelle 1, jamais réduites) et, pour chaque élément affiché, la question « sert-il une décision ? » — une cellule ne porte que
  son chiffre (le titre dit la métrique), une source ou une précision secondaire vit derrière un ⓘ, rien de décoratif ni
  de redondant. Un ancien mandat ne justifie pas un élément inutile : la décision la plus récente de Vincent fait foi.
- **Ce qu'il rend :** seulement les constats qui peuvent changer la décision, et sa note. Aucun quota d'objections.
- **Ensuite, le builder :** reproduit chaque objection (un rapport d'agent est une déclaration), corrige en autonomie les
  défauts ordinaires fondés avec leur preuve, et s'arrête selon le §7 — sans rejouer les surfaces inchangées.
- **Ce que voit Vincent :** un résultat consolidé et ses limites restantes, jamais les échanges internes. Ses validations
  UX et ses décisions matérielles restent celles du mandat.

## 9. Une page publique : revue produit ET revue marketing

Décision Vincent 2026-11-25, ratifiée (#1531). Pour la présentation (`web/landing/`), ses sous-pages, son image de partage, ses métadonnées ou tout texte marketing : la procédure est au skill `qualite`, §6 (deux revues indépendantes lancées ensemble, notées sur 5, itérées ; la PR porte **Marketing review.**).
