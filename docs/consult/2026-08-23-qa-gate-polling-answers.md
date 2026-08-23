# Réponses du siège CTO — `qa-gate-polling-v1` (2026-08-23)

Round tiré le 2026-08-23 à 20:52 UTC sur `main` à `d0107b9`.
**4/4 voix ont répondu.** Contexte soumis : 110 lignes, sha256
`df25f3bbd649232c`. Trace brute sur le VPS :
`data/consult/2026-08-23-qa-gate-polling-20260823T205205Z.out`,
sha256 `19a5e6354bf92f1c`.

**Notes : 3/5 aux quatre voix.** Unanimité rare, et son motif est le
même partout — le diagnostic est bon, les mitigations manquent. Claude
le résume : *« Le diagnostic est excellent (chiffres réconciliés, causes
structurelles identifiées), mais le plan pose ses trois modes de panne
silencieux sans livrer leurs mitigations. Un garde-fou qui peut devenir
« vert par absence » n'est pas lançable tel quel. »*

## Le verdict qui compte : le plan proposé N'EST PAS livrable tel quel

**Unanime, et c'est la convergence la plus forte du round.** La question
2 (« un événement absent ⇒ aucun gate ⇒ aucun blocage — acceptable ? »)
est **disqualifiante en l'état**.

- Claude (Risk) : *« Le point 2 est disqualifiant en l'état :
  `paths-ignore` → aucun événement → aucun gate → **fusion API libre**.
  Le fail-closed doit être reconstruit **AVANT** le changement de
  déclencheur, pas après. »*
- ChatGPT (Risk) : *« un chemin où `tests` ne tourne pas ⇒ pas
  d'événement ⇒ pas de gate ⇒ **fusion silencieuse**. C'est exactement
  la classe de défaut la plus chère ; il faut un garde-fou
  orthogonal. »*
- ChatGPT (CEO), qui requalifie la nature du changement : *«
  `workflow_run` change un invariant : "tout push éligible produit un
  verdict". À traiter comme **changement de contrat, pas
  optimisation**. »*
- Grok (Risk) : *« absence d'événement workflow_run crée un « vert par
  défaut » non détecté, violation majeure de l'intégrité du
  garde-fou. »*
- Gemini (Risk) : *« Danger critique de « vert par absence » si `tests`
  ne se déclenche pas. »*

## Et mon repli « baisser le plafond » ne récupère presque rien

C'est le point d'ingénierie décisif du round, et il tue l'option que
j'avais nommée comme la moins risquée. Claude (CPO) :

> *« **l'option 4 seule ne récupère presque rien car les 4 min d'attente
> sont la durée réelle de la suite, pas le plafond.** »*

ChatGPT confirme et chiffre le repli minimal : *« baisser le plafond
récupère peu et garde le pire (runner qui dort)… Si on doit faire "safe
minimal" : **plafond à 6 min** (moy 4:00 + ~50 %) ⇒ économie ~40 % de
l'attente »*. CFO ChatGPT : *« **baisser le plafond ne suffit pas.** »*

## L'option que personne n'avait posée — et qu'aucune voix ne réfute

Claude, améliration n°2, verbatim :

> *« **Basculer l'étape d'attente (ou le gate entier) sur le runner
> auto-hébergé du VPS** : minutes facturées ≈ 0, sémantique inchangée,
> **aucune des trois questions ouvertes**. Sert de bras témoin pendant
> le canari `workflow_run`. »*

Et son CFO : *« le VPS déjà payé peut absorber l'attente à coût marginal
nul — chiffrer cette option avant d'accepter tout risque sémantique. »*

Elle est la seule option sur la table qui fait disparaître la question
des minutes **sans toucher à la sémantique d'échec**, donc sans ouvrir
aucune des trois pannes silencieuses. Aucune des trois autres voix ne la
mentionne, aucune ne la réfute. À noter que le gate SSHe DÉJÀ sur le VPS
pour faire son travail : le runner GitHub est un intermédiaire qui
dort, puis délègue.

## Registre des pannes silencieuses nommées — toutes à fermer

1. `tests` écarté par `paths` / `paths-ignore` / un `if:` → aucun
   événement (ChatGPT, Grok).
2. **Un commit ne touchant que le marqueur** `deploy/.qa` supprime
   l'événement sans alerte (Grok).
3. Workflow `tests` **renommé** → le déclencheur ne correspond plus à
   rien, en silence (ChatGPT).
4. Permissions `workflow_run` / contexte de fork (ChatGPT).
5. Un `concurrency` **annulant** → l'événement « completed » n'arrive
   jamais (ChatGPT).
6. `tests` terminant en **`skipped`** — ni vert ni bloquant (ChatGPT).
   *(Déjà vécu ce soir : un `--amend` + push forcé a rendu le gate
   `skipped`, et un run `skipped` ressemble à un run terminé.)*
7. **`head_sha` mal manipulé** : `workflow_run` tourne sur le contexte
   par défaut, donc un checkout qui atterrit silencieusement sur le
   mauvais arbre ; le marqueur doit être re-détecté sur le bon SHA
   (Claude, Gemini, Grok).
8. **Gates concurrents sur `/tmp/oi-tree.lock`**, où *« `flock -w 900`
   **masque** les collisions au lieu de les signaler »* (Claude).
9. Protection de branche n'exigeant pas le statut `qa` (Gemini).

## Ce qui converge encore (4/4)

- `workflow_run` est la bonne DIRECTION ; le repli sur le plafond n'est
  pas la réponse à lui seul.
- `flock -w 900` seul est insuffisant : ajouter un `concurrency` natif
  GitHub. Aucune voix ne défend `flock` seul.
- `github.event.workflow_run.head_sha` doit être extrait ET validé
  explicitement, et le marqueur `deploy/.qa` re-détecté sur ce SHA.

## Les divergences

**D1 — Où vit le fail-closed ?** Quatre emplacements différents :
au **point de fusion** (Claude — *« l'étape de merge API refuse de
fusionner sans check `qa` vert sur le `head_sha` exact »*) ; un statut
requis **`qa-presence` sur `push`** + un routeur garantissant que
`tests` se déclenche (ChatGPT) ; la **protection de branche** (Gemini) ;
un **job de surveillance qui ALERTE** sous 5 min (Grok). Distinction
matérielle pour ce dépôt : l'agent fusionne par API, donc l'alerte de
Grok est la plus faible des quatre contre la « fusion API libre », et la
protection de branche seule ne couvre pas ce chemin — ce que la ceinture
`qa.yml` existante est justement là pour rattraper.

**D2 — Granularité du `concurrency`.** Par branche (Claude, ChatGPT :
`qa-${{ github.event.workflow_run.head_branch || github.ref }}`,
`cancel-in-progress: false`) contre **un seul groupe global sur l'arbre
VPS** (Gemini `qa-vps-lock`, Grok « groupe par arbre VPS »). Ce n'est
pas une querelle de mots : un groupe **par branche** laisse deux
branches différentes taper simultanément sur l'unique
`~/openinterests` — exactement la collision que le verrou existe pour
empêcher. Le groupe global sérialise correctement.

**D3 — Sort de `flock`.** Le garder en ceinture (ChatGPT, Gemini) ;
le remplacer (Grok, seul) ; le garder mais rendre la contention BRUYANTE
(Claude — clause d'observabilité qu'aucune autre voix n'énonce).

**D4 — Plafond si on prend le repli.** 6 min (ChatGPT, Grok) contre
120 s (Gemini) contre aucun/runner auto-hébergé (Claude). Le 120 s de
Gemini est incohérent avec sa propre mesure : contre une suite de 4 min
réelles, il bloquerait en routine.

**D5 — Durée du canari.** 24 h (Gemini) · 48 h (Grok) · **une semaine**
(Claude) · non précisée (ChatGPT).

## Le contre-argument de coût, à garder

Claude (CRO) inverse le calcul du CFO : *« un « vert par absence » qui
laisse passer un brief faux détruit l'actif de confiance ; **le coût
aval dépasse largement 272 minutes.** »* Et son CDO : *« un gate muet
qui livre du rouge est la pire expérience possible. »*

Grok (CFO) est la seule voix à chiffrer en euros : *« 272 min/mois
économisées = ~9 $ à 50 $/mois ; retour immédiat, mais **dette de
surveillance non chiffrée**. »*
