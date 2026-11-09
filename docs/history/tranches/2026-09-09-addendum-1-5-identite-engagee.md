---
resultat_executable: le §6.4 dit désormais de quelles identités il exige un statut terminal, et cette définition est hashée
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 1
---

# Tranche — addendum 1.5 : l'identité engagée de la tentative rompue

*Livraison **documentaire**. Aucun code, aucun test, aucun comportement.
Elle s'intercale entre C1 (mergée, PR #443) et C1b, parce qu'une
clarification normative substantielle se hashe avant d'être implémentée —
jamais après, et jamais dans le même commit que son usage.*

## Incertitude décisionnelle réduite

*De quelles identités le §6.4 exige-t-il un `orderStatus` terminal ?* Le
texte dit « chaque `cloid` du plan de la tentative rompue » sans définir ce
syntagme, et emploie dans la même phrase une expression distincte pour
l'autre condition. Mesuré sur une reprise réelle : le plan porte dix
identités, une tentative rompue tôt n'en engage qu'une, les neuf autres
rendent `unknownOid`. Lu comme désignant les dix, le §6.4 rend toute
tentative interrompue non probante à jamais — et le rejeu du §6.5, qui
part de `FLAT_PROVEN`, n'a plus de chemin d'accès. L'unité C ne peut pas
s'écrire tant que la question est ouverte.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Une ambiguïté normative découverte
pendant l'implémentation coûte un arrêt et un aller-retour d'arbitrage ;
la fermer par un texte hashé avant le code évite qu'elle soit tranchée
implicitement par une ligne de programme que personne ne relira comme une
décision.

## Chemin nominal

Un fichier neuf, `L3-PROOF-CONTRACT-1.5-ADDENDUM.md`, dans le dossier des
révisions autoritatives. Il porte les empreintes des trois documents
antérieurs — vérifiées, pas recopiées de mémoire —, définit l'identité
engagée par ses deux conditions cumulatives, borne la condition de statut
terminal du §6.4 à ces identités, et conserve explicitement l'inventaire L2
et la couverture globale du §6.4. Son empreinte est calculée et publiée
dans `PILOTAGE.md`, où l'autorité normative est déjà ancrée.

## Chemin d'erreur

Aucun chemin d'exécution : ce sont deux fichiers de texte. Le seul mode de
défaut est **une empreinte fausse** — citée sans être calculée, ou calculée
puis invalidée par une retouche du fichier. Il est fermé par l'ordre des
opérations : le texte est figé, l'empreinte calculée sur les octets écrits,
puis seulement citée ailleurs. Une empreinte qui ne correspond pas rend la
révision non vérifiable, donc sans autorité.

## Interruption

Interrompue, cette livraison ne laisse aucun état partiel : un fichier écrit
ou non écrit, et git le dit. Aucun processus, aucune ressource, aucun
verrou. Un addendum à moitié écrit qui serait mergé se verrait à la
relecture — il ne se lirait pas comme une règle appliquée.

## Reprise

Relancer, c'est réécrire le fichier et recalculer l'empreinte : l'opération
est idempotente sur des octets identiques. La révision précédente n'est
jamais réécrite, donc aucune reprise ne peut détruire ce qui la précède.

## Surfaces jumelles

- **le texte normatif** — l'addendum ne recopie aucun passage du 1.2 : il
  cite ses sections et les borne. Recopier créerait deux versions d'une
  même règle, et le jour où l'une bouge on ne saurait plus laquelle
  s'applique.
- **les empreintes des documents antérieurs** — calculées sur l'arbre au
  moment de l'écriture, jamais reprises d'un autre document qui les cite.
- **l'ancrage** — `PILOTAGE.md` pointe vers l'addendum et son empreinte ;
  il ne redit pas la règle.

## Doubles nécessaires

Aucun. Il n'y a rien à simuler : la vérification est un calcul d'empreinte
sur des octets présents dans l'arbre, reproductible par quiconque avec
`shasum -a 256`.

## Bloqueur MVP contre dette

**Bloqueur, tenu ici** : la définition, sa borne, la conservation explicite
de l'inventaire L2 et des cinq exigences de couverture globale du §6.4, et
la mention que C1 n'est pas modifiée rétroactivement.

**Aucune dette ouverte par cette livraison.** Les dettes D1, D2 et D3 de C1
restent inchangées avec leurs checkpoints ; aucune n'est rouverte.

**Ce qui est délibérément absent** : toute autre règle, optimisation ou
interprétation. L'addendum transcrit l'adjudication ratifiée, et rien de
plus.

## Tests d'effet attendus

Aucun test automatisé : il n'y a pas de comportement. Ce qui tiendrait lieu
de test est **mécaniquement vérifiable et l'a été** — `shasum -a 256` sur
les quatre documents rend les quatre empreintes citées ; une retouche d'un
octet de l'un d'eux ferait diverger la valeur publiée dans `PILOTAGE.md`.

L'effet attendu se constatera dans **C1b** : son brief citera cet addendum
et son empreinte comme source autoritative, et ses tests exerceront une
identité engagée, une identité jamais engagée, et un `call place` orphelin
de ligne `plan`.

## Règle d'arrêt

- **Toute question normative qui apparaîtrait en rédigeant** arrête cette
  livraison : elle ne se tranche pas dans le texte qui devait clore la
  précédente.
- **Toute ligne de code** dans cette livraison l'arrête : elle est
  documentaire, et mélanger la règle et son usage empêche de relire l'une
  sans l'autre.
- **Second BLOCK de la même famille** après le premier push : arrêt et
  rapport.
