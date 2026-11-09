# Répétition générale du canary sur testnet — protocole proposé

*Proposition du 2026-09-18, lot « Runner canary » (L4b) de
`docs/MACHINE-V2.md` §2quater.6, brief
`docs/tranches/2026-09-18-repeter-le-canary-hors-ligne.md`. **Rien de ce
protocole n'est autorisé** : il attend une revue adversariale puis un GO
distinct de Vincent. Il ne touche jamais le mainnet, ni un capital réel,
ni Telegram.*

## 1 · Ce que la répétition doit établir

Le rapport C1–C14 complet d'un run exécuté de bout en bout sans opérateur
après l'autorisation, avec **un hash divergent, un refus, une expiration,
un clic tardif et une approbation** (§2quater.6, ligne L4b). Elle mesure
en plus les deux formes de classe C propres à ce lot : la réponse à une
action rejetée pour `expiresAfter` périmé, et la réponse à un IOC sans
contrepartie. Niveau de preuve : **T**, jamais M.

Ce que la même séquence établit déjà **hors ligne**, sur la doublure à
carnet et comptes, par la même commande : la scène
`tests/test_l4_canary_rehearsal.py::test_the_general_rehearsal_offline`.
Le testnet n'y ajoute qu'une chose, et c'est la seule qui compte : ce
qu'Hyperliquid répond réellement.

## 2 · Préalables bloquants — aucun n'est levé aujourd'hui

1. **Porte de retrait verte.** La politique gelée
   (`src/openinterests/research/machine/withdrawal_policy.py`) est vide :
   la porte rend « à qualifier », et le runner s'arrête avant tout ordre
   (C1 non établi, NON TERMINÉ — prouvé hors ligne par
   `test_a_run_that_is_not_finished_exits_in_failure`). Il faut une
   révision hashée de la politique, sur base documentée ou différentielle,
   autorisée par Vincent.
2. **Latence de classe C mesurée** — la valeur de `--ecart-s` entre les
   deux lectures finales (C9).
3. **Compte testnet dédié** : adresse publique publiée, **clé d'agent
   seule**, mode de compte standard lu (`userAbstraction` = `disabled`),
   rattachement de l'agent lu (`userRole`), fonds de test au moins égaux à
   `B_canary`.
4. **Machine d'exécution** : un clone propre au SHA exact de `main` mergé,
   Python 3.12 et le SDK épinglé (`deploy/probe-requirements.txt`),
   répertoire du run hors de tout arbre git. Le VPS de production n'est pas
   utilisé sans un plan de déploiement autorisé à part.

## 3 · Déroulé, commande par commande

Variables : `R` (répertoire du run, hors git), `A` (adresse du compte),
`K` (clé d'agent, dans l'environnement `HL_AGENT_KEY`, jamais affichée).

1. **Lire** la marque, `szDecimals` et le barème taker sur testnet, datés
   (lecture publique `metaAndAssetCtxs`, sans clé).
2. **Geler la politique** de répétition dans `R/politique.json` :
   `{"schema": "canary-policy/1", "gestes": ["refuser", "cliquer_tard",
   "approuver"]}` ; son empreinte `policy:<sha>` est l'approbateur du plan.
3. **Plan** :
   `python scripts/machine/canary.py plan --run T1 --network testnet
   --account A --instrument BTC --sz-decimals <lu> --mark <lu>
   --mark-read-at <date> --taker <lu> --taker-read-at <date>
   --approver policy:<sha> --out R/CANARY-PLAN.json`.
   Au-dessus de 50 $, la commande refuse (INEXÉCUTABLE) : on s'arrête.
4. **Pré-inscription** du plan (`exploratory: true`, `fixed_by` = commit du
   plan) — merge par Vincent.
5. **Hash divergent** : un GO de test dont `plan_sha256` est faux, puis
   `python scripts/machine/canary.py derouler …` — attendu : code 2,
   « empreinte du GO », aucun ordre, aucun rapport. Ce run jetable a son
   propre répertoire.
6. **GO de répétition** (fichier mergé par Vincent) : run `T1`, empreinte
   du plan, empreinte des modules (`canary_plan.modules_digest()` au SHA
   exact), `deposit_amount` = fonds de test, fenêtre UTC de deux heures au
   plus.
7. **Préparer** :
   `python scripts/machine/canary.py preparer --plan R/CANARY-PLAN.json
   --go R/GO.json --repertoire R`.
8. **Désarmer** (acte d'opérateur) :
   `python scripts/machine/probe_unblock.py --journal R/execution.jsonl
   --candidate canary-T1 --run T1 --why "GO répétition du <date>"`.
9. **Dérouler** :
   `python scripts/machine/canary.py derouler --plan R/CANARY-PLAN.json
   --go R/GO.json --repertoire R --politique R/politique.json --retrait 1
   --ecart-s <latence C3>`.
   Déroulé attendu : fiche 1 refusée ; fiche 2 laissée expirer, clic
   tardif sans ligne ; fiche 3 approuvée, IOC envoyé avec `expiresAfter`,
   stop à 2 %, sortie, mise à plat avec le stop annulé, deux lectures,
   comptes. Code 0 et `R/CANARY-REPORT.json` au verdict PASS ; sinon le
   verdict réel, ses constats et leurs causes, publiés quand même.
10. **Mesures de classe C** (même GO, même compte, après le rapport) :
    une action d'ordre signée avec un `expiresAfter` déjà passé ; un IOC
    au prix de la fiche sans contrepartie. Chaque réponse est enregistrée
    brute, avec commit, réseau, compte public et date.

## 4 · Bornes

- **Réseau** : testnet uniquement ; la commande refuse tout autre plan.
- **Taille** : un ordre au notionnel minimal (≈ 10 $ de test) ; trois
  fiches et deux ouvertures consommées au plus ; aller-retour borné à 24 h.
- **Durée** : la fenêtre du GO, deux heures au plus.
- **Arrêts** : tout inconnu → BLOCK maintenu et escalade Vincent ; aucune
  reprise sans un nouveau GO et un nouveau répertoire ; un run FAIL ou NON
  TERMINÉ se rejoue sous un nouveau plan.

## 5 · Réversibilité

- La mise à plat terminale s'exécute toujours, même à vide ; le journal
  finit armé.
- Aucun fonds réel, aucune clé maître ; la clé d'agent de test est
  révoquée après la répétition.
- Les journaux et le rapport restent hors de l'arbre git, archivés avec
  leur empreinte ; rien n'est écrit dans `REGISTRY.jsonl`, `LOOKS.jsonl`
  ni `MACHINE-FACTS.jsonl`.

## 6 · Livrables attendus

`R/CANARY-REPORT.json` (PASS attendu, sinon le verdict réel et ses
constats) ; les journaux d'exécution, d'acceptation, d'intentions et de
décisions ; les deux réponses de classe C ; `PILOTAGE.md` rafraîchi par la
PR de clôture. Coût : zéro dollar réel.

## 7 · Ce que le GO de répétition n'autorise pas

Aucun mainnet, aucun dépôt réel, aucun Telegram réel, aucun service
déployé, aucune modification de la politique de retrait sans sa propre
autorisation, aucune seconde répétition sans nouveau GO.
