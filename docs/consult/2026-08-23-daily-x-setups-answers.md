# Réponses des sièges — flux quotidien de setups X (daily-x-setups-v1)

**Round du 2026-08-23, 14:43-14:46 UTC, lens comex, 4/4 voix.**
Trace brute sur le VPS : `data/consult/2026-08-23-daily-x-setups-20260823T144357Z.out`,
sha256 `c3cd0aad0947a0df`. Contexte soumis : 98 lignes, sha256
`79e452f8a362efea`, head effectif `8d28ec9`.

## Synthèse — ce qui converge

1. **Bras témoin autonome `x-setups-1.0` (option b), 4/4** : jamais
   poolé, jamais publié, champ explicite `source: llm-extracted`. La
   clause « never LLM-extracted » reste vraie du produit parce que
   l'objet mesuré est l'alpha de X, pas notre lecture — avec un
   « firewall métrique » (ChatGPT) : aucune décision produit ne
   s'optimise sur ce bras sans pré-enregistrement.
2. **Double tir 06:33 ET 13:00 UTC dès le premier jour** (Claude,
   ChatGPT, Gemini) : ne pas débattre de l'heure, mesurer les deux
   fenêtres (champ `fenetre_capture`), la donnée tranche sous 14 jours.
   Gemini chiffre l'attente : choisir une heure au débat = ~200 setups
   non observés.
3. **Péremption** : horizon déclaré par l'auteur s'il existe, sinon
   fin de journée UTC, plafond 24 h ; à l'expiration sans touche,
   clôture au prix de la bougie 5m d'expiration (mark-to-market,
   Gemini) — pas de position témoin éternelle.
4. **Garde anti-hallucination déterministe AVANT journalisation, 4/4 —
   LA condition pour que le R témoin vaille preuve** : URL obligatoire
   + texte brut du post stocké ; niveau à ≤ X % du spot au moment de la
   capture ; cohérence interne (pour un long : invalidation < entrée <
   cible, inverse pour un short, sinon rejet) ; niveau pas déjà touché
   AVANT la capture (Claude) ; instrument sur la liste résolvable
   Binance 5m (Gemini) ; audit manuel d'un échantillon contre les posts
   originaux.
5. **Compteur de santé quotidien** (Claude/CTO, ChatGPT, Grok) :
   captés / rejetés par motif / résolus / URL mortes, avec alerte si
   zéro capté deux jours de suite — « un jour à zéro est-il un marché
   calme ou une panne Grok ? ». Sans agrégats, la dérive de Grok
   (distribution des rejets qui bouge) est invisible.
6. **Coût approuvé 4/4** : +2-4 $/mois pour deux tirs quotidiens,
   résolveur à 0 $, contre le plafond de ~50 $.

## Le dissentiment (Grok, 2/5)

La clause « never LLM-extracted » serait « violée en pratique », l'edge
X non prouvé, risque de dilution. Les trois autres voix répondent par le
statut de l'objet (on mesure X, pas nous) et le champ source explicite.
Enregistré ; c'est exactement ce que le bras témoin existe pour trancher
par la donnée.

## Ce que le cadrage n'avait pas vu

1. **[Claude/Risk] Les auteurs suppriment leurs posts perdants** :
   journaliser l'URL au moment de la capture rend la suppression
   détectable a posteriori — c'est une donnée en soi (biais de
   survivant mesurable côté source).
2. **[ChatGPT/CPO] Le vrai risque produit est la pollution de
   l'attention**, pas la perte du flux — d'où la séparation stricte et
   des métriques dédiées.
3. **[ChatGPT/Risk] Dérive adaptative de Grok** : si le prompt ou les
   rejets « apprennent », la distribution change — journaux + compteurs
   + audit aléatoire.
4. **[Gemini/CEO] Garde de périmètre** : ne pas dériver vers
   l'interprétation d'images/charts sans texte explicite.
5. **[Claude/CTO] Question figée versionnée** comme les deux autres :
   une dérive du prompt est une dérive de mesure.

## Les niveaux qui restent à Vincent (clause du 2026-08-12)

- **L'écart maximal au spot** pour rejeter un niveau suspect : les
  voix proposent 0,8 % (Grok), 5 % majors / 10 % alts (ChatGPT),
  15 % (Gemini).
- **Le seuil d'alerte de rejets** (Grok propose > 30 %/jour).
- **La taille de l'audit manuel** : 5/semaine (Claude) à 20/jour
  (ChatGPT).
