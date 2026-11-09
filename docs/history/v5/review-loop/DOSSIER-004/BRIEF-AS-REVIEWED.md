# DOSSIER-004 · Brief tel que revu — objets, empreintes, limites de forme

Ce dossier **s'écarte du wrapper** `scripts/review_loop.sh` : la revue a
été conduite par le reviewer indépendant (ChatGPT) sur des objets
transmis par Vincent, un message consolidé par passe, conformément à la
convention de revue de `PILOTAGE.md` §5. Aucun dossier isolé n'a été
généré par le script ; le fichier `REVIEW-INDEPENDANTE.md` tient lieu de
`REVIEW-CODEX.md` et porte les messages tels que transmis. Les objets
revus étaient des fichiers hors dépôt, identifiés par leur sha256 ; leur
contenu est intégralement absorbé par le texte gelé et par
`INSTRUCTION.md`, et aucun n'a jamais été en vigueur.

Base de code lue : `origin/main` `5aa407b791e725b851d5973e0dd2bad482725881`,
puis `6261b76d5d04c80d0f12307d44fb3d0f082c24ba` ; `docs/MACHINE-V2.md` R5
au sha256 `87fea039d15ae0b8abfae8ee0384db6c4fab94f942a9f17265bcdb7b489bf550`
sur les deux têtes.

| Passe | Objet revu | sha256 | Verdict du reviewer |
|---|---|---|---|
| 0 | brief initial de Vincent (mandat) | — | — |
| 1 | `APPROBATION-INTENTIONS-REVUE-2.md`, dossier intégral | `0401f7f98880063ab1d797a2e03f68475c7b576ab708bc9fd1131d9e819c1030` | GO orientation, BLOCK gel ; 4 constats |
| 2 | `APPROBATION-INTENTIONS-REVUE-2-ADDENDUM-1.md` | `04f640674842084d0d8becac173e4af3a00f2cebe26de2fdf5204bde0df96df8` | 2 BLOCKER + correction d'autorité |
| 3 | `APPROBATION-INTENTIONS-REVUE-2-ADDENDUM-2.md` | `f32249a74917a96527c6fd27c10a296140a154a801c71a6de4f07306dac14c77` | GO WITH CONDITIONS rédaction consolidée ; 2 BLOCKER |
| 4 | `MACHINE-V2-R6-PROJET.md`, projet 1 | `9c9dfa236eb2b0345d7d3adccd45b8095a7d4136366c2c01b87bfa2dbb1fb6d8` | BLOCK gel ; 1 BLOCKER, 3 IMPORTANT |
| 5 | projet 2 | `148acf18b8ed5d1bef5f94f65bd35b717e0aad5167f2ccedec61d2aa049b87a8` | BLOCK gel ; 1 BLOCKER, 2 IMPORTANT |
| 6 | projet 3 | `e8db79d0fe14ffa37110601dce4ed8f9c8f958195c8119feb001e01f7175c40f` | GO WITH CONDITIONS ratification, note 4/5 ; 1 MINOR |
| 7 | projet 4 | `96e489845e3539b0d872d2420f3401408f3186feb58d644d9f777e03e494e075` | **GO pour ratification** |

Diffs contre R5 vérifiés par le reviewer à chaque projet : 399/28,
435/28, 469/28, 469/28 ajouts/retraits.

Texte gelé issu du projet 4 par finalisation des décisions de Vincent
(dix-sept marques « À RATIFIER » remplacées par leur valeur ratifiée,
en-tête complété par la chaîne de revue) : `docs/MACHINE-V2.md`, sha256
`abdb33b4a5c6b109ba89c141f4fff89ddd677a0d0b38aa34b5f0023ffbb3d41e`.

commit_reviewed: 6261b76d5d04c80d0f12307d44fb3d0f082c24ba (base R5 ; le
texte R6 n'existait dans aucun commit pendant la revue)
turn_budget: 7 passes · sandbox: lecture seule · scope: conception, aucun
code
