# M1 · Contrôle de faisabilité contre les seuils pré-déclarés

Ouvert 2026-08-31 sur GO conditionnel de Vincent (plafond données : 100 $,
dépensé à ce jour : **0 $**). Document vivant jusqu'au verdict
faisable/renversé. Décompte d'effort (seuil ≤ 3 j) : **~0,5 j consommé**.

| Seuil pré-déclaré | Verdict | Preuve |
|---|---|---|
| **1a. Funding continu ≥ 15 instruments** (2024-10-29 → 2026-05-31) | **PASS — 152 instruments à ≥ 99 %** | Notre propre archive (`data/hl/funding.jsonl.gz`), zéro coût |
| **1b. OI continu ≥ 15 instruments** | **EN ATTENTE** | Tardis rate-limité (retry unique en attente) ; **voie primaire : inventaire S3 `asset_ctxs`** — bloqué par credentials AWS (demande précise ci-dessous) |
| **2. Marge fraîcheur/demi-vie ≥ 10×** | **PASS — marge ≥ 60×** | Benchmark réel : `metaAndAssetCtxs` = 0,33 s médian pour les 233 instruments en un appel → cadence minute triviale vs demi-vie ≥ 1 h |
| **3a. Coût récurrent ≤ 250 $/an** | **Tardis complet : FAIL** — grille publique vérifiée : Solo 700 $/mois (perpetuals), achat one-off minimum 300 $ > plafond 100 $. **La voie S3 est donc la seule compatible** avec les seuils gelés ; son coût : à chiffrer par inventaire AVANT tout octet | tardis.dev (grille publique) |
| **3b. Effort ≤ 3 j jusqu'au premier dataset exploitable** | EN COURS (0,5 j) | ce document |

## Conséquence intermédiaire

Le chemin d'acquisition M1 se résout de lui-même : **S3 `asset_ctxs`
(officiel, requester-pays, sous plafond 100 $) pour l'historique OI, notre
archive pour le funding, notre collecte minute pour le forward.** Tardis
reste utile uniquement via ses échantillons gratuits (audit ponctuel, si le
rate-limit se lève) — l'abonnement est hors seuils et n'est pas demandé.

## Demande précise à Vincent (débloquante pour 1b)

1. Créer un compte AWS (aws.amazon.com) — la facturation ne portera que les
   transferts requester-pays réellement effectués.
2. Console IAM → utilisateur `openinterests-data`, politique
   `AmazonS3ReadOnlyAccess`, générer une access key.
3. Déposer les deux valeurs dans `.env` local (JAMAIS commité — le
   .gitignore couvre déjà `.env`) :
   `AWS_ACCESS_KEY_ID=…` / `AWS_SECRET_ACCESS_KEY=…`
4. Je lance alors : inventaire `aws s3 ls --request-payer requester`
   (coût ~négligeable), **chiffrage écrit du transfert** (~0,09 $/Go
   sortant), et téléchargement SEULEMENT si le chiffre tient sous 100 $ —
   sinon retour à vous avec le chiffre. Outillage prêt (`awscli` installé).

## Ce qui renverse (rappel des conditions gelées)

Couverture OI < 15 instruments continus → M1 s'affaiblit (bascule non
automatique — M2 exigerait sa propre justification) · coût S3 > plafond ET
Tardis hors seuils → M1 inaccessible à nos moyens · effort > 3 j → idem.
