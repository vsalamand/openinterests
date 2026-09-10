# DOSSIER-004 · Instruction (builder) — adjudications par passe, toutes VALID, corrections absorbées par le texte gelé

Chaque objection a reçu VALID, INVALID ou UNCERTAIN. Sur l'ensemble des
sept passes : **vingt-et-une objections, vingt-et-une VALID, aucune
INVALID, aucune UNCERTAIN.** Chaque correction est vérifiable dans
`docs/MACHINE-V2.md` R6 (sha256 `abdb33b4…`) à la section citée.

## Passe 1 — dossier intégral (`0401f7f9…`)

1. Prix approuvé et expiration — VALID (BLOCKER). Le transport gelé forme
   le prix hors du journal (`market_open`, `px=None`, mid lu par le SDK).
   Résolution : port propre au runner, ordre limite IOC au prix absolu de
   la fiche, `expiresAfter` documenté posé avant l'appel signé et remis à
   `None` dans un `finally` → §2quinquies.4, §2quater.6 L4a-3.
2. Auteur et consommation concurrente — VALID (BLOCKER). Identité
   Telegram vérifiée par un récepteur séparé, six conditions ; deux
   fichiers, un écrivain chacun, verrou exclusif → §2quinquies.5.1, 8.3.
3. Reprise et sûreté — VALID (IMPORTANT). Absence de `target` probante
   sous quatre conditions ; exemption d'approbation par propriété →
   §2quinquies.5.4, 6.
4. Complétude et « edge » — VALID (BLOCKER de forme). Livrable intégral
   hashé ; « aucun edge n'est établi ni revendiqué » → §2quinquies.9.

## Passe 2 — addendum 1 (`04f64067…`)

1. Approbation visible ≠ durable — VALID (BLOCKER). Ligne `publiée`
   écrite après le retour de l'écriture durable ; règle du lecteur →
   §2quinquies.5.2.
2. Trou dans les verdicts terminaux — VALID (BLOCKER). `NON OUVERT`
   défini par l'absence d'exécution établie, N6 nommé → §2quater.2.7.
   Autorité — VALID (IMPORTANT) : les limites cessent d'être « acceptées »
   par le builder ; A6 soumis à Vincent.

## Passe 3 — addendum 2 (`f32249a7…`)

1. Publication après reprise — VALID (BLOCKER). Procédure de publication
   unique, `fsync` du fichier et du répertoire puis ligne `publiée`, la
   même à la reprise → §2quinquies.5.2.
2. Verdicts et preuves — VALID (BLOCKER). Quatre classes par critère,
   priorité, verdict à deux champs, kills classés, rejet sans `oid` prouvé
   par le rejet et par des lectures exploitables sans fill d'`oid` inconnu
   → §2quater.2.7 (N1, N7, N8, N9).

## Passe 4 — projet 1 (`9c9dfa23…`)

1. Prix représentable, notionnel — VALID (BLOCKER). Arrondi directionnel
   avant affichage et hash ; « notionnel maximal » retiré → §2quinquies.2–3.
2. Publication contradictoire — VALID (BLOCKER de mandat). Doctrine,
   tests et règle d'arrêt alignés ; « erreur → zéro target » borné avant
   consommation → §2quinquies.1, 5.2, L4a-1, L4a-2.
3. NON OUVERT écrasant les classes — VALID (IMPORTANT) → §2quater.2.7.
4. Secours humain — VALID (IMPORTANT). Automatique contre humain, jamais
   retardé, toujours compté → §2quinquies.7, §2quater.3.5, D6.

## Passe 5 — projet 2 (`148acf18…`)

1. Fins d'intention locales — VALID (BLOCKER). Issue d'exchange et issue
   locale ; table des transitions avec écrivain, représentation, preuve ;
   une consommation engagée ne s'efface pas → §2quinquies.4, 5.1.
2. NON OUVERT, C5 et renvoi — VALID (IMPORTANT). Classe réelle selon le
   chemin exercé ; priorité *(3)* sans renvoi → §2quater.2.7.
3. Remplissage partiel — VALID (IMPORTANT). Quantité demandée, exécutée,
   notionnel réalisé ; plancher à quantité exécutée seulement →
   §2quinquies.2–3.

## Passe 6 — projet 3 (`e8db79d0…`)

1. Expiration `restart` contre `fenêtre` — VALID (MINOR, rédactionnel).
   Deux lignes de table ; la reprise expire sans affirmer la fenêtre
   close, preuve = ligne `block` de reprise du journal L1 → §2quinquies.4.

## Passe 7 — projet 4 (`96e48984…`)

GO pour ratification, aucun constat. Décisions de Vincent, 2026-09-10 :
A1 bot dédié ; A2 deux actes ; A3 stop du canary à 2 % du prix exécuté,
dimensionné sur la position relue ; A4 dix minutes, trois propositions ;
A5 double appui ; A6-1, A6-2, A6-3 acceptés pour le MVP sous compte dédié
et `B_acc ≤ 50 $`, ce plafond restant le capital financé, jamais une
garantie de perte totale, sans augmentation future de capital ; N1 à N9
ratifiés dans leur formulation présente ; N6 option a.

## Limites déclarées

Le wrapper `review_loop.sh` n'a pas été utilisé ; les objets revus sont
hors dépôt et identifiés par leur sha256 ; leur contenu est absorbé par
le texte gelé. Les preuves de code L4 sont dues après le gel, sous un
mandat distinct. Le libellé de l'invariant I3 du contrat du pilote de
sonde, « `target` orphelin réconcilié par L2 », est à aligner dans une
révision documentaire ultérieure : L2 le laisse INDÉTERMINÉ.
