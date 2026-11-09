# Contrat de preuve L3 — ADDENDUM 1.10

**Statut : normatif.** Il ne remplace ni le 1.2 consolidé, ni les addenda
1.3 à 1.9 : il **étend un point nommé**, la clé d'attribution des fills de
§5.6, et il **date la qualification** de la politique de retrait (§7.6). Mandat
autonome de Vincent du 2026-09-21 (porte pré-live) : le redémarrage avec
position ouverte se mesure le jour même, sur le même compte, et les fills des
campagnes précédentes restent attribués à leurs identités.

```
addendum 1.9
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.9-ADDENDUM.md
  sha256  daa4941152ae7209b000d47123856198078adb8848e4b1eac648c8fe1ead7085
  129 lignes, 6635 octets — inchangé
```

**Autorité applicable = 1.2 + 1.3 à 1.9 + le présent addendum.** Là où ils se
contredisent, le plus récent fait foi, et seulement sur les points qu'il
nomme.

## 1 · L'attribution s'étend aux identités durables du préfixe ancré

Au paragraphe **Attribution** de §5.6 s'ajoute une troisième source : un fill
est aussi attribué si son `oid` est **accusé (`ack`) dans le préfixe du
journal L1 que la genèse de la tentative ancre** (`journal_len_at_open`,
`journal_sha_at_open`). Un run qui **prolonge** le journal d'une campagne
antérieure y trouve les identités de ses fills : ils sont attribués, comptés
(`prior_fills` du verdict `FLAT_PROVEN`), jamais reclassés, jamais
historiques. Un fill qu'aucune identité n'accuse reste orphelin dans la
fenêtre, et bloque. Le noyau attribuait déjà par ce même journal ; le lecteur
final le rejoint (#549).

**Conséquence pour le plan.** Le redémarrage provoqué n'exige plus `Δ = 24 h`
ni un compte distinct : il suffit que son journal prolonge celui de la
campagne dont les fills tombent dans la fenêtre. La continuité se vérifie par
égalité de préfixe avec le journal publié de cette campagne.

## 2 · Les fills se comptent distincts

`historical_fills` et `prior_fills` comptent des fills **distincts**,
`(oid, tid, time)` : les deux verbes et chaque relecture rendent les mêmes
lignes.

## 3 · La politique de retrait est qualifiée

§7.6 est exécuté : la politique quitte le vide par une entrée de base
`documented` (#548), version 2, sha256 `771320b4…`, exercée sur un appel réel
par la campagne `testnet-l3-retrait-20260921` (`refused_permission`). Rapport :
`docs/machine/PORTE-PRE-LIVE.md`.

## 4 · Ce que cet addendum ne change pas

La fenêtre (1.9), la clé `(run, tentative, oid)` pour les identités de la
tentative, les trois manières d'établir un `oid`, la table des faits, §6
(reprise, verdict, rejeu) et §7 hors §7.6 : inchangés.
