# Les étapes 2 et 3 ne sont pas mesurées — question aux sièges Risk et CPO

MARQUEUR DE VERSION : `stages-2-3-v1`

Vincent, 2026-08-23, après la revue hebdo : *« Tu parlais d'un trou :
2 étapes ne sont pas mesurées. Je veux un plan d'action là-dessus. »*

Ce document ne propose PAS de solution. Il établit les faits, puis pose
la question — dans cet ordre, parce que la clause du 2026-08-15 dit
qu'un siège à qui l'on soumet un plan fini ne peut que noter ce plan,
jamais dire « la question est mal posée », et que c'est justement la
réponse chère.

## Le fait, tel que le produit le dit de lui-même

Le rapport d'étape 7 scellé le 2026-08-23 (`briefs/2026-08-23-stage7.md`)
rend deux lignes vides sur sept :

| étape | mesure | axe d'amélioration déclaré |
|---|---|---|
| 2. Catégorisation | **non mesurée** | « aucune métrique — la couverture des familles n'est comparée à rien » |
| 3. Plans de trades | **non mesurée** | « la géométrie n'est pas un terme attribuable : les deux groupes partagent les niveaux du détecteur. Recalculable sur MFE/MAE, pas encore fait. » |

Le rapport nomme lui-même ce vide comme « le résultat le plus important
de ce tableau ». Il refuse d'inventer un chiffre pour remplir la ligne,
ce qui est la bonne discipline.

## Ce que j'ai vérifié dans le code, et qui change la question

**La donnée existe déjà pour les deux étapes.** Ce n'est donc pas un
problème de capture, et rien ici n'exige d'attendre.

1. **Étape 2 — l'étiquette est sur CHAQUE carte.**
   `scripts/intraday_scan.py:960` écrit `"context": {"family":
   setup["family"], "arm": arm, ...}` à l'émission. Les familles vivies
   sont nommées dans le même fichier : `t1_sweep_cvd`, `t2_absorption`,
   `t3_capitulation`, `t4_pullback`, T5 (liquidations),
   `t6_cvd_oi`, `t7_crowded`, `t8_liq_compression`, plus la strate
   week-end. Le journal porte 864 lignes.
   **Donc : le R par famille est calculable aujourd'hui, rétroactivement,
   sur tout le journal. Personne n'a écrit la lecture.**

2. **Étape 3 — MFE/MAE sont sur CHAQUE résolution.**
   `src/openinterests/cards/resolver.py` (lignes 158, 237-238, 370-371)
   journalise `mfe_r` et `mae_r` à chaque résolution, depuis l'origine.
   **Donc : rejouer une géométrie différente (cible plus proche, stop
   plus large, sortie partielle) sur les MÊMES touches est calculable
   aujourd'hui, sans nouvelle capture.**

## Le piège, et c'est lui qui motive cette consultation

L'instrument disponible pour l'étape 3 — rejouer des cibles et des stops
sur les MFE/MAE de cartes déjà résolues — est **formellement
indiscernable d'un balayage de paramètres en échantillon**. C'est-à-dire
exactement ce que `docs/RESEARCH-INTEGRITY.md` interdit sous le nom de
reparamétrage : « même instrument, nouveaux paramètres, jusqu'à ce que ce
soit vert », la définition du data mining. Ce projet a déjà brûlé un edge
de +0,50R fabriqué par un lookahead, et enterré cinq familles mécaniques
dont les gains en échantillon mouraient hors échantillon.

Et le rapport d'étape 7 dit pourquoi l'attribution manque : « les deux
groupes partagent les niveaux du détecteur ». Il n'y a pas de groupe
contrôle sur la géométrie — les deux bras portent la MÊME géométrie.

## Les questions

**Au siège Risk — l'intégrité de la mesure :**

1. L'étape 3 peut-elle être mesurée sans devenir du reparamétrage ?
   Quelle est la FORME légitime : une lecture descriptive (« la
   géométrie coûte ou rapporte X, voici l'intervalle »), un bras témoin
   à géométrie alternative émis en parallèle à partir de maintenant, ou
   les deux ? Si un rejeu sur données passées est acceptable, quelle
   contrainte le sépare d'un balayage (pré-enregistrement de la
   géométrie testée avant de regarder ? une seule alternative ?
   validation hors échantillon obligatoire) ?
2. L'étape 2 : un R par famille sur n petit est du bruit présenté comme
   une mesure. Quel plancher, et que fait-on des familles qui ne
   l'atteindront jamais — les fusionner, les déclarer non lisibles, ou
   les laisser vides comme le fait l'étape 7 aujourd'hui ?

**Au siège CPO — la valeur, et ce que le temps coûte :**

3. **Quelle DÉCISION un chiffre par famille changerait-il ?** Si la
   réponse est « aucune pour l'instant », alors mesurer l'étape 2 est de
   la décoration et le trou n'en est pas un — il faut le dire, pas le
   combler. Si une décision en dépend (couper une famille, en ouvrir une
   autre), laquelle, et à partir de quel N devient-elle prenable ?
4. Entre les deux étapes, laquelle rapporte le plus vite du R, sachant
   que le lien sélection est mesuré à **−0,247R par trade** et que deux
   axes de sélection sont mesurés comme NUISIBLES avec un intervalle de
   confiance excluant zéro (`spot_premium` −0,706, `funding` −0,485,
   rapport `briefs/2026-08-23-calibration.md`) ? Mesurer une étape qui
   ne l'est pas est-il prioritaire sur réparer une étape qui l'est et
   qui détruit de la valeur ?

**Contrainte permanente, rappelée** (clause durcie le 2026-08-23) : la
forme par défaut de toute proposition est celle qui commence à apprendre
AUJOURD'HUI. Une réponse dont le premier point de donnée arrive après
une attente doit être reformulée avant d'être proposée. Les deux étapes
ont leur donnée déjà capturée — l'attente n'est pas une excuse
disponible ici.
