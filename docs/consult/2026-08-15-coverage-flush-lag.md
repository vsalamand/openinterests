# Décision — un bucket est figé avant que sa fin soit sur le disque

**Statut : soumis au siège CTO (clause du 2026-08-13 — ceci change la
sémantique d'agrégation et de durabilité). Rien n'est modifié.**

---

## 1. Le fait mesuré

708 buckets agrégés, couverture réelle :

```
min 0,003 · q1 0,292 · médiane 0,601 · q3 0,946 · max 1,000 · σ 0,336
≥ 0,80 : 273 / 708  (38,6 %)
HYPE 0,459 · BRENT 0,586 · GOLD 0,688 · SILVER 0,705 · SP500 0,596 · XYZ100 0,526
```

**Le dénominateur est bon.** Une unité différente (la venue comptant des
fills là où le flux compte des trades) se serrerait autour d'une
constante. Écart-type 0,336, histogramme quasi plat, et **222 buckets
atteignent 0,9–1,0 avec un maximum exactement à 1,000** : un flux qui
atteint 100 % du compte de la venue mesure la même chose qu'elle.
`MIN_COVERAGE = 0.80` juge donc contre la bonne référence, et il n'y a
pas d'arbitrage de seuil à demander. C'est de la perte.

## 2. L'hypothèse que j'avais, et pourquoi elle est fausse

J'ai d'abord accusé les redémarrages du daemon (un par déploiement,
trois hier). L'arithmétique la tue : trois redémarrages × six books =
~18 buckets touchés. Il y en a **435 sous 0,80**. Ça n'explique rien.

## 3. La cause, lue dans le code

`deploy/hlflow_ws.py` :

```python
FLUSH_EVERY_S = 30                       # le WAL est vidé toutes les 30 s

ready = [hlflow.row_for(w, r, venue_counts.get(w))
         for w, r in sorted(folded.items())
         if w + hlflow.SPAN <= now_ts]   # bucket clos = fenêtre finie
```

Un bucket est déclaré clos **à l'instant où sa fenêtre se termine**,
alors que le WAL n'est vidé que toutes les 30 secondes — et
l'agrégateur est un **processus séparé** qui ne lit que le FICHIER. Les
dernières secondes du bucket sont encore dans la mémoire du daemon.

Et c'est définitif : `store.append(ready)` écrit le bucket une fois. Il
n'est jamais recalculé quand le reste arrive. **Chaque bucket est figé
sur ce que le fichier contenait à l'instant où l'agrégateur est passé.**

La forme colle : perte variable selon l'instant du passage, mode à 1,0
quand le passage tombe après un vidage, et une queue jusqu'à 0,003.

## 4. Ce que je propose

**P1 — Ne clore un bucket qu'une fois le WAL prouvé vidé au-delà de sa
fin** : `w + SPAN + FLUSH_EVERY_S <= now_ts`. Une ligne, et le bucket
n'est plus jamais lu à moitié écrit. Coût : chaque bucket est disponible
30 secondes plus tard, ce qui n'a aucun lecteur en aval (l'agrégateur
tire toutes les 5 minutes).

**P2 — Le rendre observable.** La couverture est déjà stockée par
bucket ; ce qui manque est qu'elle soit LUE. Une ligne dans le
health_check : couverture médiane sur 24 h sous 0,80 = FAIL. Sans ça, le
correctif se vérifie une fois et se dégrade en silence — la classe que
ce projet paie en boucle.

**P3 — Ce que je ne propose pas.** Baisser `MIN_COVERAGE`. Le seuil
n'est pas le problème ; le mesurer contre une donnée amputée l'est.

## 5. Ce que je veux voir challengé

1. **P1 suffit-il ?** 30 s de marge sur 300 s couvre le vidage
   périodique. Existe-t-il un chemin où le WAL prend plus de 30 s à
   porter la fin d'un bucket — reconnexion, lot volumineux, `fsync`
   lent ?
2. **Les 708 buckets déjà écrits sont-ils perdus ?** Le WAL brut est
   conservé ; ils sont donc RECALCULABLES. Faut-il les recalculer, ou
   est-ce que réécrire un journal déjà lu par d'autres est le genre de
   commodité qui casse quelque chose en silence ?
3. Le daemon écrit, l'agrégateur lit, et rien ne les synchronise. Est-ce
   que la marge de 30 s est un contrat, ou un pansement sur une absence
   de contrat ?
4. Note /5, et ce qui manque pour 5.
