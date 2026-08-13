# Architecture du collecteur — v2, avec le code de la référence

Round 2. Le round 1 a tourné **sans siège CTO** : six sièges dont deux
(monétisation, expérience de lecture) ont répondu, correctement, que le
sujet ne les concernait pas. Un comité sans ingénieur ne peut pas
arbitrer une décision d'ingénierie, et les échecs coûteux de ce projet
sont des échecs d'ingénierie — **des choses qui cassent en silence**. Le
siège CTO existe à partir de ce round.

Round 1 a aussi été jugé sur **mon résumé** de la référence. Ici le code
est cité, pour que vous jugiez la référence et pas ma lecture.

## Le besoin (inchangé)

Six des treize instruments du labo sont sur **Hyperliquid**, dont les
bougies ne portent aucun split acheteur/vendeur. Sans lui, cinq des huit
familles de détection ne tournent pas sur eux. Le flux doit être
reconstruit trade par trade et agrégé en buckets de 5 minutes, en
continu, sur une VPS de 961 Mo, en Python, à capital zéro.

Contraintes dures : `recentTrades` est **plafonné à 10 trades** (~1 s de
tape sur BTC, qui en fait 1444 par bougie 5m) ; aucun endpoint REST
historique ; le WebSocket documenté est
`{"method":"subscribe","subscription":{"type":"trades","coin":"..."}}`.
**La collecte ne se backfille pas.**

## Ce que le round 1 a conclu (4 voix sur 4)

WebSocket persistant · systemd `Restart=always` · reconnexion + backoff ·
écriture atomique · marqueurs de trou explicites · WAL des trades bruts
(condition de Fable pour un 5/5 : *« aucun trade reçu n'est perdu »*).

## LE CODE DE LA RÉFÉRENCE (tradingstrategy-ai/trade-executor)

### 1. Une abstraction de store, un seul point d'entrée

```python
class StateStore(abc.ABC):
    @abc.abstractmethod
    def is_pristine(self) -> bool: ...
    @abc.abstractmethod
    def load(self) -> State: ...
    @abc.abstractmethod
    def sync(self, state: State): ...
```

Chez nous : trois marches parallèles sur les mêmes fichiers
(`_read_jsonl` dans le scan, une autre dans le collecteur, une troisième
dans `hlflow`). J'allais en ajouter une quatrième.

### 2. Valider AVANT de sérialiser, puis remplacement atomique

```python
def sync(self, state: State, validate=True):
    temp = tempfile.NamedTemporaryFile(mode='wt', delete=False, dir=dirname)
    with temp as out:
        data = state.to_dict(encode_json=False)
        if validate:
            validate_nested_state_dict(data)   # lève AVANT le disque
        txt = json.dumps(data, cls=_ExtendedEncoder)
        out.write(txt)
    shutil.move(temp.name, self.path)          # atomique, même montage
```

### 3. Sauver l'état AVANT ce qui peut planter

```python
if live:
    # To be extra careful,
    # save the state if we are going to crash
    # in statistics calculations, so we have a trace
    # of broadcasted transactions
    self.store.sync(state)
```

### 4. Une tâche morte REMONTE, elle ne redémarre pas en silence

```python
class LiveSchedulingTaskFailed(Exception):
    """Main loop dies uncleanly."""

def die(exc: Exception):
    logger.exception(exc)
    scheduler.shutdown(wait=False)
    crash_exception = exc
...
if crash_exception:
    raise LiveSchedulingTaskFailed(
        "trade-executor closed because one of the scheduled tasks failed"
    ) from crash_exception
```

### 5. Le déclencheur de cycle est un CHOIX explicite

```python
class StrategyCycleTrigger(enum.Enum):
    cycle_offset = "cycle_offset"
    since_last_cycle_end = "since_last_cycle_end"
    trading_pair_data_availability = "trading_pair_data_availability"
    # "Poll trading pair data availability endpoint and immediately
    #  attempt to execute live trading cycle when new data is available."
```

### 6. Refuser de trader sur des données périmées

```python
def check_data_age(..., best_before_duration=..., 
                   best_before_duration_liquidity=timedelta(days=2)):
    """Ensure we do not try to execute live trades with stale data.
    :raise DataTooOld: in the case data is too old to execute."""
```

Tolérances **différentes par type** — leur commentaire : *« liquidity
data is not as critical as candle data »*.

## LA TENSION QUE ÇA CRÉE AVEC LE ROUND 1

Le round 1 a recommandé `Restart=always`. La référence est construite
contre exactement ça : redémarrer en silence, indéfiniment, est le mode
de défaillance que `die()` existe pour empêcher. Un collecteur qui boucle
sur un crash pendant une semaine pendant que le health check dit vert
est le défaut le plus cher de ce projet, sous un autre nom.

**Question ouverte au CTO** : `Restart=always` + compteur de redémarrages
persisté + health check qui ÉCHOUE au-delà d'un seuil — est-ce la bonne
synthèse, ou faut-il carrément que le service refuse de redémarrer après
N échecs rapprochés (`StartLimitBurst`) et laisse le système mort et
visible ?

## L'ARCHITECTURE PROPOSÉE (v2)

1. démon WebSocket asyncio, 6 instruments, sous systemd ;
2. **WAL append-only des trades bruts** + fsync, dédupliqué sur `tid` ;
3. **un `FlowStore` unique** (`load/sync/is_pristine`) — aucune marche
   parallèle ; le WAL est un JOURNAL (append, jamais réécrit), les
   buckets sont un ÉTAT (validé, remplacé atomiquement) ;
4. **validation des invariants avant écriture** : `tb <= v`, bucket
   aligné sur 300 s, `tid` monotone, `seen >= 0` ;
5. watermarks par instrument, marqueurs de trou explicites, métrique de
   temps déconnecté ;
6. **consommation pilotée par le watermark** : le scan ne lit un bucket
   que si le collecteur le déclare clos ;
7. **`DataTooOld`** : le scan REFUSE d'émettre sur un cache périmé,
   tolérance déclarée par type de donnée ;
8. redémarrages comptés et rendus visibles (voir la tension ci-dessus).

## Les questions

1. **Le CTO d'abord** : quels modes de défaillance de cette v2 cassent
   EN SILENCE ? C'est le seul critère qui compte ici.
2. La tension `Restart=always` contre `die()` : tranchez.
3. Quels patterns de la référence **NE se transposent PAS** ? Elle gère
   du capital réel sur des DEX ; nous sommes à capital zéro sur un labo
   de mesure. Dites ce qu'il ne faut PAS copier — c'est plus utile que
   la liste de ce qu'il faut copier.
4. Le point 3 (WAL journal + buckets état) est-il la bonne synthèse
   entre leur modèle « un état cohérent remplacé atomiquement » et notre
   modèle « tout est journal append-only » ?
5. **NOTE /5** de la v2, et la seule chose qui la ferait monter.

## Contraintes de contexte

- **Le faux négatif est l'erreur chère.** Une architecture qui refuse
  trop affame un labo déjà à ~1 setup sélectionné par jour.
- **Zéro capital.** Aucune perte financière possible : le seul danger
  réel est de **fabriquer une mesure fausse**.
- **La collecte ne se backfille pas** — chaque jour sans collecteur est
  perdu pour toujours sur six instruments. Une solution parfaite dans
  deux semaines vaut moins qu'une solution correcte demain ; dites-le si
  vous n'êtes pas d'accord.
- Une IA à qui l'on demande plus de robustesse propose souvent
  d'**ingérer moins**. Si votre réponse revient à cela, dites-le et
  justifiez.
