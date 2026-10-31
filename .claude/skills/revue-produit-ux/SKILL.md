---
name: revue-produit-ux
description: "Auto-revue produit et UX du builder AVANT de présenter un cadrage, des maquettes ou des écrans construits à Vincent : besoin réel, parcours complets dans la peau de l'utilisateur, simplicité, cohérence entre surfaces, fidélité des calculs et schémas, preuves, note argumentée sur cinq. Utiliser pour toute livraison d'écrans ou de parcours destinée à validation, pour traiter une revue reçue (objections, note) ou quand Vincent demande de prendre de la hauteur ou de se mettre à la place de l'utilisateur. Ne pas utiliser pour un statut, une revue de code sans enjeu de parcours ou une opération."
---

# Auto-revue produit et UX — avant de présenter

Question de la première passe : **une personne peut-elle accomplir son objectif, comprendre sa décision et ses
conséquences, puis retrouver le résultat ?** Des champs présents et des tests verts ne suffisent pas.

Cette revue est celle du constructeur, nommée **auto-revue**. Elle prépare la présentation. Elle ne remplace ni une
revue indépendante, ni la validation de Vincent. Elle n'autorise aucun développement, merge, déploiement ou opération :
ces règles restent dans `docs/LIVRAISON.md` (« Revue de product designer », « Merger ») et `CLAUDE.md`.

## 0. Cadrer ce qui est revu

Nommer le stade : cadrage, maquette, produit construit, scène de test ou exécution réelle. Nommer aussi la tête exacte,
les surfaces touchées et les références validées dont on part (`docs/LIVRAISON.md`, mémoire du projet). Regarder
soi-même chaque capture, à 400 et 1 280 px. Un rapport de sous-agent est une déclaration à vérifier, pas une preuve.

## 1. Prendre de la hauteur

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

## 5. Prouver au bon stade

Dire pour chaque affirmation ce qui la porte : maquette, produit construit, scène de test (« TEST SCENE ») ou exécution
réelle. Une valeur injectée à la main dans une scène ne prouve pas que le producteur l'émet : vérifier le raccordement
entre producteur et consommateur. Nommer ce qui n'a pas été observé.

## 5 bis. Contrôles obligatoires avant de noter

Quatre contrôles, chacun conclu par écrit, même quand le résultat est « rien à signaler » :
1. **Écran contre référence validée, ligne par ligne,** pour chaque écran du parcours principal, à 400 et à 1 280 px ;
   les autres écrans à une largeur au moins. Une information validée retirée sans décision est IMPORTANT, et BLOCKER
   si elle manque pour décider.
2. **Règles économiques.** Lister tout ce qui change quels ordres existent, s'exécutent ou s'annulent : fins, sorties,
   défauts, admissibilité. Chacun est-il présenté à ratification et lisible avant Approve ?
3. **Justifications et compatibilité.** Chaque « redondant », « inchangé », « sans effet » ou « conforme » revendiqué
   est vérifié par un contre-exemple cherché dans le code ou les données.
4. **Un seul dossier, une seule vérité.** Les documents du dossier (cadrage, inventaire, maquettes, BUILT, REVIEW) se
   contredisent-ils ? Une contradiction sur la règle soumise à validation est un BLOCKER ; ailleurs, IMPORTANT.

Chaque contrôle se conclut en une ou deux lignes. Un défaut que le builder a lui-même noté « ouvert » reste un défaut. Il est corrigé avant de présenter s'il est
ordinaire. S'il est matériel, il va dans les arbitrages.

## 6. Noter et conclure en une passe

Joindre l'auto-revue au dossier de revue (`REVIEW.md` dans `openinterests-reviews`), puis la citer dans la PR qui livre
les écrans :

1. **Verdict et note sur cinq**, argumentés et bornés au stade revu :
   - 3 : présent mais ambigu ;
   - 4 : parcours principal autonome, limites dites ;
   - 5 : parcours représentatifs simples et démontrés au stade annoncé. Jamais 5/5 sur des maquettes seules pour un
     produit.
2. **Ce qui fonctionne**, puis les **parcours suivis**.
3. **Défauts prioritaires.** Chacun porte une observation vérifiable, l'effet pour l'utilisateur et le résultat visé.
   Trois sévérités : BLOCKER, IMPORTANT, MINOR.
4. **Améliorations nécessaires pour viser 5/5**, et ce qui les démontrerait.
5. **Non vérifié**, avec le stade de chaque preuve.

## 7. Ne pas boucler

- **Fermer explicitement** chaque objection résolue : « fermée par … ». Ne pas la rouvrir sous une autre forme.
- **Corriger en autonomie** les défauts ordinaires dans le mandat, avant de présenter. Ne pas demander de validation par
  retouche.
- **Regrouper les vrais arbitrages** dans un seul retour, avec une recommandation chacun : changement matériel de
  parcours, règle économique, budget, GO.
- **S'arrêter** quand les preuves suffisent à la décision. Pas de campagne de finition, pas d'objectif artificiel de 5/5.
