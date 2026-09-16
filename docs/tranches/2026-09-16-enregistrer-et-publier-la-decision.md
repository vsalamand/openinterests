---
resultat_executable: Un appui accepté devient une décision durable — la ligne approuvée ou refusée est écrite depuis la proposition relue, puis publiée par la procédure de durabilité, la même au chemin nominal et à la reprise, sans jamais réécrire ni republier.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 266
branches_non_nominales: 5
budget_semantique: 3
---

# Tranche — Enregistrer et publier durablement la décision d'un appui accepté

*Deuxième livraison de « Recevoir l'approbation authentifiée de Vincent dans
Telegram, sans envoyer d'ordre » — lot du récepteur Telegram (L4a-2) de
`MACHINE-V2.md` §2quater.6, sous la précision « le récepteur réutilise les
seules primitives d'écriture durable » (révision R8). Elle suit « Juger un
appui Telegram selon les six conditions, sans rien écrire » (#488). L'étape
demandée par Vincent portait deux résultats exécutables ; elle se découpe
avant d'être écrite : ici la décision durable, ensuite « Répondre au clic dans
Telegram par une doublure stricte ». Aucun contact Telegram, aucun jeton,
aucun appel exchange, aucun ordre.*

## Incertitude décisionnelle réduite

**Un clic accepté peut-il devenir une décision durable sans jamais en écrire
deux, ni republier ce qui l'est déjà ?** Aujourd'hui, le validateur rend un
verdict et rien ne l'enregistre : `Recorder.decide` et `Publisher.publish`
existent, mais personne ne les enchaîne, et rien ne traite une décision visible
sans ligne `publiée` après une panne. §2quinquies.8 point 3 exige, après les
six conditions : « ligne de décision durable, publication (§2quinquies.5.2) ».
§2quinquies.5.2 exige **une seule procédure**, la même au nominal et à la
reprise, et interdit la republication sur simple relecture.

## Métrique primaire

Métrique 7 de §2quinquies : un clic ne peut devenir qu'une décision durable —
et une seule.

## Chemin nominal

`Decideur(decisions_path, now=…).enregistrer(verdict)` — le verdict vient du
validateur d'appui, les registres sont déjà lus, l'instant est FOURNI :

1. le verdict est `approuvée` ou `refusée` — une demande de confirmation ou un
   refus n'écrit rien ;
2. la ligne de décision se construit depuis la **proposition relue** que porte
   le verdict : `intention_id`, `nonce`, `not_before`, `not_after` — jamais
   une valeur que l'appelant aurait pu substituer ; un champ absent **ou
   présent et nul** est un refus, car le contrôle des champs obligatoires juge
   l'absence de la clé, pas sa valeur ;
3. aucune décision n'existe déjà pour cette intention ; sinon, rien n'est
   écrit ;
4. `Recorder.decide` écrit la ligne — lisible, pas encore durable ;
5. `Publisher.publish({intention_id, sha})` applique *(a)* `fsync` du fichier,
   *(b)* synchronisation du répertoire, *(c)* `write_durably` de `publiée` ;
6. rend l'identité, la ligne de décision et la ligne `publiée`.

**Reprise** : `reprendre()` relit `decisions.jsonl`, et pour chaque décision
sans `publiée` **encore dans sa fenêtre** applique la MÊME procédure ; hors
fenêtre, elle expire sans ligne. Elle rend un **compte rendu**
`{"publiées", "expirées"}` : une approbation expirée avant sa publication est
NOMMÉE, pour que son appelant l'affiche ou l'alerte — jamais écrite, la règle
d'arrêt du lot n'autorisant que `approuvée`, `refusée` et `publiée`. Aucune
décision n'est jamais réécrite.

## Chemin d'erreur

Cinq branches, cinq actions correctives distinctes :

1. **Verdict non accepté** (confirmation demandée, refus des six conditions) →
   rien n'est écrit ; l'appelant répond, il ne réessaie pas.
2. **Décision déjà enregistrée pour cette intention** → aucune seconde
   décision ; si la publication manque et que la fenêtre est ouverte, seule la
   publication est reprise.
3. **Synchronisation préalable en échec** — *(a)* ou *(b)* lève → aucune ligne
   `publiée` n'a été tentée, l'écrivain se brise et garde son verrou ; le
   runner attend, l'intention expire.
4. **Publication levée en *(c)*** → l'état est CONSTATÉ sur le journal relu,
   jamais déduit : publiée valable, absente établie, ou indéterminée. On ne
   republie ni ne répare.
5. **Registre non intact** → aucune écriture, aucune publication ; l'appelant
   rapporte.

## Interruption

Panne entre l'écriture et la publication : la décision est visible, non
durable. Aucune consommation ne s'ensuit — le runner exige la ligne `publiée`.
La reprise la publie si la fenêtre est ouverte, sinon l'intention expire.

## Reprise

Un décideur neuf relit le registre : une décision publiée est terminale ; une
décision sans publication passe par la procédure complète, création du fichier
comprise, et seulement dans sa fenêtre. Aucune reprise automatique hors de cet
appel explicite.

## Surfaces jumelles

- **Fermée** : le nonce et la fenêtre viennent de la proposition relue, et la
  publication les relit sur la décision durable (`Publisher._enregistree`) —
  l'appelant ne fournit que l'identité.
- **Fermée** : la procédure de durabilité vit une seule fois, dans
  `Publisher.publish` ; la reprise l'appelle, elle ne la recopie pas.
- **Nommée, non fermée** : le texte montré à l'utilisateur est construit par la
  livraison suivante à partir du REGISTRE (limite de confiance A6-1) ; ici, la
  décision ne rend que des lignes, jamais une phrase d'interface.

## Doubles nécessaires

- **Pannes de synchronisation** : la doublure de système de fichiers déjà
  livrée avec la publication — stricte, elle échoue sur une interaction non
  déclarée au lieu de rendre une valeur plausible.
- **Aucun double Telegram** : cette livraison ne parle à personne.

## Bloqueur MVP contre dette

**Bloqueur** : la décision durable, unique, reprise comprise.

**Dette nommée** : l'accusé du clic, l'édition du message et l'alerte dont le
texte vient du registre — livraison suivante, « Répondre au clic dans Telegram
par une doublure stricte » ; puis la boucle d'écoute, le rendu de la fiche, le
test de clôture d'import et l'unité systemd.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| un verdict accepté devient une décision publiée | scène nominale, approbation et refus |
| une confirmation demandée ou un refus des conditions n'écrit rien | deux scènes, registres identiques à l'octet |
| jamais deux décisions pour une intention | scène « second appui accepté après décision » |
| le nonce et la fenêtre viennent de la proposition | scène où l'appelant en fournit d'autres |
| la reprise publie une décision non publiée, dans sa fenêtre | scène de reprise |
| hors fenêtre, la reprise ne publie pas | scène de reprise tardive |
| une synchronisation préalable en échec ne laisse aucune `publiée` | scène de doublure de système de fichiers |
| une publication levée est constatée, jamais republiée | scènes publiée valable, absente établie, indéterminée |
| registre non intact → aucune écriture | scène |
| un champ présent mais nul n'est pas un champ | quatre scènes, une par champ obligatoire |
| une décision expirée avant publication est nommée, jamais écrite | scène de reprise tardive : compte rendu non vide, registre identique à l'octet |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un octet des couches d'exécution, de mise à
plat ou de sonde testnet (L1–L3), une horloge lue, un contact Telegram, une
copie de la procédure de publication, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | **200 estimées, 242 puis 266 mesurées et déclarées** | 34 sur 300 | recalibré dans le plafond, avant tout push, sans retirer un test ni une mutation. Estimation : ~120 le module, ~60 mutations, ~20 l'extension. Mesure : 152 le module de décision, 64 le catalogue de mutations (4 ancres réécrites + 10 mutations neuves), 24 le module de publication, 2 le jugement d'accord. **Écart** : la fermeture de la surface jumelle — nommer une seule fois la concordance entre une décision et sa ligne `publiée` — pesait deux fichiers de plus que prévu, et le catalogue porte dix gardes au lieu des six estimées. Résultat exécutable, périmètre et comportements inchangés. **Second recalibrage, 266 lignes** : le round correctif du gate ajoute la garde des champs présents mais nuls, le compte rendu de reprise qui nomme les décisions expirées, leurs scènes et deux mutations. Aucun test, aucune mutation, aucune explication retirée pour faire baisser le compteur |
| `branches_non_nominales` | 5 | 3 sur 8 | — |
| `budget_semantique` | 3 | 3 sur 6 | ~25 000 caractères hors artefact |
| fichiers | 6 | 6 sur 12 | brief, marqueur, module, scènes, catalogue de mutations, artefact |

**Paquet complet du récepteur, estimé avant la première livraison** : décision
durable (ici, 200) ; réponse Telegram sur doublure stricte (~180) ; boucle
d'écoute (~200) ; rendu de la fiche et du clavier (~150) ; test de clôture
d'import et unité systemd (~80). Chacune tient sous le plafond ; aucune ne se
découpe a posteriori.
