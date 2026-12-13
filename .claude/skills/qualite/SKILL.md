---
name: qualite
description: "Pendant la construction et avant de présenter une livraison, des écrans, une page publique ou un texte marketing d'OpenInterests, ou avant de dire qu'un travail est fini : choisit les contrôles que le changement appelle (tests, revue de justesse à contexte neuf, revue adverse pour ce qui touche le capital, sécurité, écrans, revue produit et marketing) et porte la liste « Avant de présenter à Vincent ». Déclencheurs : « revue », « review », « vérifie », « écrans », « maquettes », « page publique », « landing », « marketing », « c'est prêt ? », « sécurité », « ordres », « capital »."
---

# Qualité

Ce skill choisit les contrôles selon ce que le changement touche ; chacun laisse une ligne de trace. Un contrôle requis
et non fait se dit : la livraison ne se présente pas comme terminée. La preuve est proportionnée au risque ; une
protection coûte moins que le sinistre qu'elle évite.

## 1. Toujours : ce que vaut une preuve

- Le contre-cas exact, pas un test voisin ; un test qui échoue sans le changement et passe avec lui.
- Le résultat relu (carnet de l'exchange, état enregistré, écran), jamais l'appel lancé.
- Chaque garantie annoncée (« jamais », « toujours ») confrontée aux échecs, aux opérations partielles et aux
  changements d'état pendant l'action (skill `verification-contradictoire`) ; les conclusions ne disent pas plus que les
  preuves.
- La cause avant le correctif (Vincent, 2026-11-28 : « As-tu au moins cherché à comprendre le problème ? ») : un
  défaut, un refus d'un service extérieur ou une source vide se reproduit, se relit une seconde fois, se compare à un
  cas qui marche (autre machine, autre chemin, le client même de l'app) et sa cause est établie par une lecture ;
  tant qu'elle ne l'est pas, elle se dit « cause non prouvée » et aucun contournement ne se construit. Le
  2026-11-27, un refus de Binance pris pour définitif sans relecture a fait construire deux contournements et
  proposer un collecteur ; relu le lendemain, Binance répondait.
- Appliqué sans dépendre de ce texte (Vincent, 2026-11-28) : le brief d'un agent qui construit ou corrige cite son
  cadrage ou dit « Cause : <ce qui a été lu> », un message qui réoriente un agent lancé aussi, sinon le hook le
  refuse (`scripts/brief_guard.py`, sur `Agent` et `SendMessage`) ; au merge,
  une PR de correctif porte « **Cause.** », une nouvelle source, un collecteur ou un service « **Framing.** » (`pr_says.py`).
- Un défaut corrigé devient un test de sa famille (chiffres divergents entre surfaces, navigation qui saute, lien sans
  destination, aperçu inutilisable), pas de son seul cas ; la règle violée est nommée. Seulement pour le capital ou
  un parcours essentiel : un cas rare de mise en page n'a jamais de test navigateur (Vincent, 2026-12-07 :
  « N'optimise pas pour les edge cases » ; le hook `scripts/test_impact_guard.py` le refuse), il devient une limite.
- `python3 scripts/local_tests.py` sur les tests concernés, leurs tests navigateur selon son plan (un test changé en
  entier, un test tiré par fichier), aucune CI ne les joue avant la fusion. La suite entière ne tourne jamais ici (le
  hook Bash la refuse) ; quand elle tourne et les règles communes à tout harness : `AGENTS.md`.

## 2. Du code (`src/`, `scripts/`) : la revue de justesse

Un relecteur à contexte neuf, en lecture seule, sur la tête livrée (Vincent, 2026-11-27 ; Anthropic, best-practices :
un relecteur qui n'a pas vu le code s'écrire, ses outils limités par Claude Code). Le modèle est fixé dans sa définition :
- le code du produit, les scripts, les workflows : `/code-review` (skill `code-review`, sous-agent neuf, Opus) ;
- un cadrage ou un texte : l'agent `relecteur` (`.claude/agents/relecteur.md`, Opus), le diff écrit dans un fichier ;
- pendant l'itération, une relecture intermédiaire de routine (documents, tests seuls, petits changements) : l'agent
  `relecteur-routine` (Sonnet).
La revue indépendante avant fusion se fait avec Claude Opus. Sonnet est permis pour les relectures intermédiaires de
routine pendant l'itération. Codex ne relit pas. (La même règle, pour tout harness : `AGENTS.md`.)

- Demander la justesse, pas le style : un relecteur à qui l'on demande des problèmes en trouvera toujours (Anthropic,
  best-practices).
- Chaque constat reproduit, puis trié : corrigé s'il touche le capital, une action irréversible ou une garantie
  annoncée ; sinon un cas rare, récupérable et sans capital devient une limite dite. La solution la plus simple.
- Deux passes au plus, gardées par `scripts/review_budget.py` ; les constats de la seconde, corrigés avec leur test ou
  dits en limite, font le reçu de fusion (`"verdict": "triaged"`, `docs/ci-pilote.md`). Deux passes sans changement
  pour l'utilisateur : s'arrêter.

## 3. Ce qui touche la colonne de droite (ordres, signature, clés, capital, isolation des comptes, Mainnet)

- Revue adverse ciblée sur les garanties annoncées, seulement ici : l'agent `relecteur-adverse`
  (`.claude/agents/relecteur-adverse.md`, Fable), le diff et les garanties écrits dans un fichier ; son brief dit
  « Colonne de Vincent : <ce qui est revu> », sinon le hook refuse (`scripts/brief_guard.py`). Une revue adverse
  demandée hors de cette colonne : l'agent `relecteur` (Opus), consigné en adversaire (Vincent, 2026-12-08 :
  « C'est un peu overkill »).
  Un travail bloqué, quel que soit son sujet : un agent à contexte neuf dès le deuxième essai sans cause, puis Fable
  s'il ne trouve pas, pour enquêter ou concevoir, jamais pour une revue de plus, son brief disant « Blocage : <ce qui
  a été essayé> » (Vincent, 2026-12-10 : « si tu n'y arrives
  pas, on n'est plus dans l'overkill. On est juste dans le blocage »).
  Deux passes au plus ; un constat qui revient au même endroit renvoie au cadrage avant toute correction.
- Skill `verification-contradictoire` avant de présenter.
- Ce qu'exécute Testnet : les mutations ciblées du défaut tuées — `scripts/mutate_execution.py --check` vérifie
  seulement leurs ancres ; ce sont les verdicts d'une exécution qui l'attestent. La campagne complète seulement sur
  demande de Vincent, sur la machine éphémère (`docs/DEVBOX.md`), jamais sur le Mac.

## 4. Sécurité (sessions, clés, permissions, données personnelles)

Une revue explicite : skill `security-review`, ou l'agent `relecteur-adverse`. Les alertes automatiques du plugin
`security-guidance` ne la remplacent pas.

## 5. Ce qu'un utilisateur voit ou fait

- Avant toute modification d'écran, même petite : la passe courte `revue-produit-ux` §0 bis (besoin, ce que l'écran
  demande).
- Les parcours suivis dans un vrai navigateur, à 400 et 1 280 px, menus ouverts ; un même objet cohérent entre les
  pages ; les états utiles (vide, chargement, refus, sans configuration) ; l'esthétique jugée contre Hyperliquid ou
  pump.fun. Captures : skill `capture-ecrans`.
- Un changement visible change une référence validée : il revient à Vincent. Avant de le lui demander :
  `python3 scripts/local_tests.py --references`, toutes les pages qui diffèrent dans une seule demande, sur une page
  publiée (jamais un dossier GitHub), copiée dans `openinterests-reviews`.
- Une seule revue indépendante consolidée (`revue-produit-ux` §8 ou l'agent `relecteur`) ; défauts ordinaires corrigés sans
  redemander.

## 6. Une page publique ou un texte marketing

Ratifié par Vincent le 2026-11-25 (#1531) : la présentation (`web/landing/`), ses sous-pages, son image de partage,
ses métadonnées, tout texte marketing. Avant sa validation :
1. l'auto-revue `revue-produit-ux` ;
2. deux agents à contexte neuf, lancés ensemble : un product designer (parcours du visiteur, 400 et 1 280 px, fidélité
   aux capacités de l'app) et un marketeur de la conversion (d'abord 5 à 8 pages de référence avec liens, puis
   accroche, sous-titre, boutons, métadonnées, image de partage, avec des remplacements exacts) ; chacun note sur 5 ;
3. reproduire, corriger, faire relire ce qui a changé ; arrêt quand aucun constat matériel ne reste ouvert ;
4. présenter les notes avant et après et le sort des constats ; la PR porte « **Marketing review.** ».

## 7. Avant de présenter à Vincent — la liste

Toute demande de décision, de validation ou de ratification — page publiée, chat, PR — dit ces dix points. Une page
publiée les porte dans un encadré « Ce que j'ai vérifié » (`id="oi-checklist"`, une ligne `data-check="<clé>"` par
point) ; le hook de publication (`scripts/presentation_check.py`) refuse une page qui demande une décision sans lui.
Cette liste n'a que cet endroit.

<!-- checklist -->
- `besoin` — le besoin de l'utilisateur dans ses mots et ce que l'écran lui demande, l'écart en une ligne (skill `revue-produit-ux`, §0 bis).
- `sources` — pour chaque option soumise : les produits de référence et sources primaires consultés, avec leurs liens, ce qu'ils établissent et ce qui reste une inférence ; sinon pourquoi aucune recherche n'était nécessaire (« Rechercher avant de proposer », skill `cadrage`, §3).
- `recommandation` — une recommandation par décision, jamais des options nues ; ce qui n'est pas réservé à Vincent est tranché, pas demandé.
- `ecrans` — les écrans regardés à 400 et 1 280 px, menus ouverts, contre leur référence validée ; avant toute question de validation, `python3 scripts/local_tests.py --references` a joué toutes les références épinglées et chaque page qu'il liste comme différente figure dans la demande.
- `servi` — le produit servi relu en lecture seule après déploiement, ou ce qui reste à relire et quand.
- `preuves` — les tests qui échouent sans le changement, les mesures avec leur nombre, ce qui n'a pas été observé (« Ce que vaut une preuve », §1).
- `revue` — la revue indépendante de la page elle-même et du code : outil, tête, issue, sort des constats ; pour des écrans ou des maquettes, la skill `revue-produit-ux` (auto-revue §0 bis, puis revue indépendante en product designer contre des produits de référence) et sa note sur 5, nommées sur cette ligne — le hook refuse sinon ; pour une page publique, la revue produit et la revue marketing, avec leurs notes (§6).
- `testeurs` — pour des écrans, des maquettes ou une page qu'un utilisateur voit : les utilisateurs simulés (agents neufs dans la peau d'un trader qui utilise Hyperliquid, TradingView, Coinglass, des terminaux à la Bloomberg) qui les ont essayés sans explication AVANT la présentation, leurs tâches, ce qui les a bloqués et ce qui a changé, dits simulés, jamais preuve d'utilisateurs réels (skill `revue-produit-ux`, §7 bis ; Vincent, 2026-12-13 : « avant de me montrer, faut que tu fasses tester par les traders. Ça doit être une règle. ») ; pour une page sans écran ni maquette seulement, pourquoi aucun n'était nécessaire.
- `mots` — seuls ses mots nomment une validation ; le retour d'un relecteur, même transmis par lui, n'est pas sa décision.
- `limites` — les limites dites ; une échéance d'affichage distinguée des contrôles serveur qui valident l'exécution.
<!-- /checklist -->

## 8. Après un déploiement

Le produit servi est le résultat validé : SHA servi, parcours concernés relus en lecture seule (skill `livraison`, §6).

## Trace

Dans `REVIEW.md` du dossier et dans la PR, une ligne par contrôle : outil réellement utilisé, tête, issue (obtenue ou
échouée, et pourquoi), sort des constats.
