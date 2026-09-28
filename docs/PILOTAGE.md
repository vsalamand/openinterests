# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier
répond en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite,
qui agit. Il POINTE vers les sources, il ne les duplique pas. **Il se
réécrit, il ne s'empile pas** (mandat Vincent 2026-09-18) : le récit des
phases précédentes se lit par `git log -p docs/PILOTAGE.md`.*

## 1 · Cap (révisé le 2026-09-24, lecture ajoutée le 2026-09-28)

**Déléguer la veille du marché, jamais la décision.** OpenInterests permet
à un utilisateur de recruter des spécialistes : chacun surveille un univers
défini, reconnaît un setup précis, explique en faits simples pourquoi il
mérite l'attention maintenant, montre son plan et son risque, puis attend
le choix de l'utilisateur, en deux appuis dans Telegram. Un spécialiste ne
passe jamais un ordre de sa propre initiative ; l'exécution après approbation
est un contrat distinct (`docs/CONTRAT-CAPITAL.md`, chemin canary). Le
produit final est mainnet ; le pilote actuel suit ses plans depuis un prix
de référence, sans ordre.

Ce que le cap n'est plus (décision Vincent 2026-09-24) : **une machine de
recherche d'edge.** Les expériences V5.2 (K1), Exp2 (E2-K1) et le candidat
M1-C1 sont clos et ne se rouvrent pas ; le driver EMA était un banc d'essai
de la machine, jamais une stratégie. Aucun edge n'est prétendu pour un
spécialiste : son historique est tenu honnêtement, en deux lectures jamais
sommées — recommandations émises (résultat de référence) et trades exécutés
après décision. Pas de moteur de backtest maison, pas de machine à preuves,
pas de période de qualification, pas d'archive Hyperliquid exhaustive ;
TradingView ne sert qu'au backtest ponctuel, hors production.

Les spécialistes sont construits et réglés par l'équipe avec un **outil
admin** ; les utilisateurs choisissent dans un **catalogue**, ils ne règlent
pas de stratégie. Les signaux et les alertes vivent dans OpenInterests.
Hyperliquid est notre première venue d'exécution et notre première source
de données, pas une limite permanente. Binance spot et perps et Deribit
peuvent apporter des observations distinctes, notamment sur le
positionnement et les options ; leurs connecteurs sont des capacités
recensées dans `docs/BRIQUES.md`. Derive, notamment v3, reste une venue
stratégique envisagée, potentiellement aussi pour une future exécution ;
aucun connecteur n'en existe. Toute intégration est un arbitrage de
Vincent (précision du 2026-09-28).

**Lecture du 2026-09-28 (cadrage stratégique, Fable, revue Astra).** Un
spécialiste vaut par son parcours, pas par sa carte : un phénomène
économique nommé, l'observable qui le montre dans les données que nous
avons réellement, ce que ces données ne prouvent pas, une thèse et son
invalidation, des coûts d'exécution, une place dans le catalogue. La
compétence économique ne vient ni d'un pattern de prix de manuel ni d'une
exploration systématique : elle vient d'un mécanisme, confronté aux données
une fois, sous un plafond visible. Le catalogue se compose par situations
de marché couvertes, tenues pour des **hypothèses de couverture**, jamais
par variantes d'un même pari. La création des spécialistes devient
**conversationnelle** : un assistant quant de l'admin, à deux entrées
(« J'ai une idée », « Propose-moi des pistes »), qui rend un brouillon
construit, rejoué et prévisualisé — jamais une preuve d'edge, jamais une
admission, jamais une activation. L'admission au catalogue reste un
jugement de Vincent, sans seuil ni période de validation.

## 2 · Position actuelle (2026-09-28)

**MVP 1 paper clos sur son résultat** : boucle Telegram → décision → journal
→ tableau de bord validée par Vincent le 2026-09-24 (`main cb3b8e17`,
contrat `docs/machine/MVP1-PAPER-CONTRACT.md` §0 et §6bis). Canary mainnet
PASS le 2026-09-22 ; gate de capital GO sous bornes. Le driver EMA v2 tourne
encore sur le VPS jusqu'à l'activation d'un premier spécialiste, qui le
suspend.

**MVP 2 en cours, non terminé.** Ses composants sont construits et
déployés ; aucune expérience utilisateur n'est validée, aucun spécialiste
n'est admis ni activé.

| composant | état exact |
|---|---|
| Tranche 1 (2026-09-24, #609–#613, #615, #616) : famille Value Pullback, magasin d'agents, pilote suivant un plan en niveaux, aperçu et démonstration isolée, page admin et catalogue | construite, déployée le 2026-09-24 |
| Tranche 2 (2026-09-25, #624–#628, #630) : contrat minimal des familles, famille Range Reclaim, aperçu avant sauvegarde, rejeu de deux versions en un passage, démonstration sur le scénario du 18 juin 2026 | construite ; **déployée sur le VPS à `b58a5ad3`** (services admin et approbation redémarrés le 2026-09-25 16:48 UTC, vérifié en lecture seule le 2026-09-28) |
| Value Pullback · BTC v1 | **non activée** (décision Vincent 2026-09-25, simulation historique −28,9 R sur 179 trades) ; famille en brouillon |
| Range Reclaim · BTC v1 et v2 | construites, rejouées (14 trades −10,44 R ; 11 trades −10,16 R, ce n'est pas une performance) ; **aucun verdict UX utilisateur** : la vérification sur les vrais écrans n'a pas eu lieu |
| formulaire de création de la tranche 2 | **rejeté par Vincent comme UX cible de création** (2026-09-28) ; il reste une fondation, pas une expérience à valider ni à activer |
| Tranche 3 (depuis le 2026-09-28) : création conversationnelle | construite hors ligne et mergée (#633–#637, `main` 4dc83734), déployée le 2026-09-28 (`main` 972855e5), clé déposée ; aucun spécialiste activé |
| magasin d'agents sur le VPS | vide (0 agent) ; le pilote suit toujours le driver EMA |
| premier spécialiste admis au catalogue | **aucun** |

**Contraintes actives.** `B_acc ≤ 50 $`, contrat de capital inchangé ;
1 R = 10 $ ; les exclusions de merge autonome de `docs/LIVRAISON.md`
(dont `deploy/`, ratification mécanique de Vincent). Throttle §5 de
Machine V2 sans objet pour un spécialiste : ce n'est pas un candidat de
recherche.

## 3 · Pourquoi cette étape

La machine sait proposer, faire décider, journaliser et exécuter ; les
tranches 1 et 2 du MVP 2 lui ont donné un contrat de famille, un magasin
versionné, un rejeu, un aperçu et une démonstration isolée. Ce qui manque
n'est pas la capacité de construire : c'est un spécialiste au métier
utile, et un parcours de création que l'admin conduit lui-même, sans
builder et sans passer d'un outil à l'autre. Les deux familles construites
prouvent une capacité de construction, pas une valeur économique. La
tranche 3 est donc la **création conversationnelle des spécialistes**,
sur les fondations des tranches 1 et 2, réutilisées sans être tenues pour
validées.

## 4 · Prochaine décision, et le livrable qui la permet

**MVP 2 · tranche 3 — création conversationnelle des spécialistes.**
Mandat : `docs/machine/MVP2-T3-CONVERSATIONAL-CREATION-MANDATE.md`,
ratifié par sa fusion (#631, `ca9eb8a1`) et le lancement de Vincent le
2026-09-28. **En construction depuis le 2026-09-28 (jour 1 ; ligne
d'arrêt au jour 12). Construite hors ligne le jour 1.** Le bac à sable
tient ses plafonds à côté des services du VPS
(`docs/machine/MVP2-T3-SANDBOX-FEASIBILITY.md`, #633) ; un filtre unique
de disponibilité à l'instant T sert toutes les décisions et le funding
atteint les familles (#634) ; chaque trade d'un rejeu se revérifie au
centime depuis les données (#635) ; les familles brouillons s'écrivent note
et scènes d'oracle d'abord et ne tournent que dans le bac à sable (#636,
essayé sur le VPS : 5 000 heures rejouées en 0,34 s de CPU) ; l'assistant,
ses sept outils, son registre et l'onglet Assistant existent (#637). Code
et tests : environ 3 900 lignes, au-delà de l'estimation haute du mandat
(2 800). Aucun déploiement, aucune clé, aucune activation.

La CI, arrêtée par la facturation GitHub de 11:53 UTC à la hausse du budget par Vincent, a rejugé #635 à #637 : vertes et mergées le 2026-09-28 (`main` 4dc83734).

**Ce que le mandat livre** : un onglet « Assistant » dans la page admin,
deux entrées ; trois résultats observables séparés — création sur un cas
fixé avant la séance (funding BTC), discernement sur une série manquante,
recherche bornée ou « rien de fondé » ; un contrat commun de disponibilité
des données à l'instant de décision ; des scènes d'oracle écrites depuis
la règle avant lecture du code généré ; l'isolation exigée du code généré,
hors de portée de la ligne d'arrêt ; un contrat UX bref, jugé une fois sur
les vrais écrans. Résultat promis : **un brouillon construit, rejoué et
prévisualisé sur données récentes** ; pas « prêt à surveiller » tant que
la promotion Git et le chargement par le pilote sont exclus. Budget
1 750 à 2 800 lignes, 5 à 10 jours, arrêt au jour 12 ; première livraison
de la tranche : la faisabilité du bac à sable à côté des services du VPS.

**La prochaine vérification UX porte sur ce parcours intégré**, pas sur
le formulaire de la tranche 2. Vincent n'a ni à valider ni à activer
l'ancien formulaire pour avancer.

**Déployée le 2026-09-28** (`main` 972855e5, admin redémarré, rejeu du
journal identique, aucun spécialiste actif) ; la clé API est déposée par
Vincent dans `/etc/openinterests/admin.env` (600, root), chargée par
l'admin seul et acceptée par l'API (modèle `claude-opus-5` servi).

**Ce qui revient à Vincent, et rien d'autre**, dans l'ordre : la séance
(R3, puis R1 et R2 sur le cas fixé) ; le verdict UX ; le jugement
d'admission d'un candidat ; toute activation.

### La métrique qui manquait

**Jours écoulés entre une décision et le fait réel qui la teste.**

| décision | prise le | testée par le réel le | jours |
|---|---|---|---|
| premier aller-retour réel (MVP 0) | 2026-09-03 | 2026-09-22 (canary mainnet PASS, #567) | 19 |
| MVP 1 paper : l'expérience de décision | 2026-09-22 | 2026-09-24 (UX validée sur le parcours réel) | 2 |
| MVP 2 tranche 1 : construire un spécialiste dans l'admin | 2026-09-24 | 2026-09-25 (capacité prouvée ; v1 non activée sur son historique — **pas un spécialiste au catalogue**) | 1 |
| MVP 2 tranche 2 : créer et faire évoluer un spécialiste | 2026-09-25 | — (déployée à `b58a5ad3` ; verdict UX utilisateur jamais rendu ; formulaire rejeté comme UX cible le 2026-09-28) | **non testée** |
| MVP 2 tranche 3 : création conversationnelle | 2026-09-28 (mandat ratifié, construction lancée) | — | — |

## 5 · Qui agit

**Vincent** : la ratification du mandat de la tranche 3, puis les
décisions nommées au §4. **Claude, concepteur adverse (Fable)** a produit
le cadrage et le mandat ; il revient seulement sur un changement matériel
de périmètre, de risque ou de source de vérité, ou pour la revue d'une
tranche suivante. **Claude, builder (Opus)** construit la tranche 3 dans
les bornes de `docs/LIVRAISON.md` et du mandat, après ratification et
bascule de modèle par Vincent, sans revenir pour un choix ordinaire.
**ChatGPT (Astra)** : revue en lecture seule sur demande de Vincent.

**Choix du modèle — bascule Fable (règle Vincent, 2026-09-01).** Claude ne
peut pas changer son propre modèle : `/model` est une commande de Vincent.
Défaut = **Opus** (exécution, code, chaîne de preuve). **Fable** ne se
justifie que sur la conception adverse : figer un protocole, chercher ce qui
invaliderait un résultat, arbitrer une décision structurante. La bascule se
fait entre deux tâches et avant la question de fond ; Fable n'est pas
délégable.

**Revue indépendante — format (convention Vincent, 2026-09-01).** ChatGPT
est strictement READ-ONLY ; une revue = un message consolidé, annotations
avec chemin, ligne et SHA ; le reviewer ne propose jamais de correctif ;
Claude répond à chaque objection (VALID → correction + preuve ; INVALID →
contradiction + preuve ; UNCERTAIN → escalade) ; sévérités BLOCKER /
IMPORTANT / MINOR ; verdict et prochaine action autorisée.

---
*Sources : mandat de la tranche 3
`docs/machine/MVP2-T3-CONVERSATIONAL-CREATION-MANDATE.md` · mandats des
tranches 1 et 2 `docs/machine/MVP2-SPECIALIST-CONTRACT.md`,
`MVP2-SPECIALIST-CONTRACT-ADDENDUM-1.md`, `MVP2-T2-MANDATE.md` · ce qui est
conservé `docs/machine/MVP1-PAPER-CONTRACT.md` · contrat de livraison
`docs/LIVRAISON.md` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
architecture `docs/MACHINE-V2.md` · dossiers de preuve sous `docs/machine/`
(canary, gate de capital, porte pré-live) · photographie historique
`docs/ETAT.md` (2026-08-31, non tenue à jour).*
