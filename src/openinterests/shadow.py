"""LE PRODUIT LECTEUR EN SHADOW — il tourne, il ne publie plus.

Vincent, 2026-08-15 : *« Ok avec A »*, sur la recommandation unanime des
quatre voix du comex. Le fait qui l'a emporté : le produit lecteur perd
**−0,473R par trade** et un contrôle mécanique 2R le bat (−0,166R). Le
CPO : *« le lecteur reçoit des briefs perdants aujourd'hui ; geler ou
passer le produit en shadow jusqu'à ce que le maillon sélection soit
mesuré proprement est la seule position défendable »*.

CE QUI S'ARRÊTE, CE QUI CONTINUE
--------------------------------
Shadow n'est pas une pause. **Tout continue sauf la publication au
lecteur** — c'est la condition pour que la mesure avance pendant la
réparation, et c'est tout l'intérêt par rapport à un gel :

* le brief est GÉNÉRÉ, gaté, linté, écrit dans `briefs/` — SAUF si le
  cran zéro (`OI_SHADOW_ZERO`, Vincent 2026-08-16) est armé : la
  génération, le judge et les panels s'arrêtent alors aussi, parce
  qu'ils coûtaient ~30-45 $/mois pour des briefs sans destinataire ;
  tout le reste de cette liste tient à 0 $ par construction ;
* les cartes sont ÉMISES et RÉSOLUES — le R continue de s'accumuler,
  donc la phase 4 peut démarrer son compteur ;
* le dashboard, le panel, le smoke, le health check : inchangés ;
* le bot de l'AGENT continue (post-mortems, événements de cartes) : ce
  sont les faits de mesure, pas le brief perdant, et le comex demande
  précisément que la mesure reste visible.

Seul le **bot BRIEF** se tait.

POURQUOI LA COUPURE EST PAR DESTINATION
---------------------------------------
Le projet porte déjà la frontière : deux produits, deux canaux
(2026-08-06). Le bot BRIEF porte le brief et son `Previous call` ; le bot
AGENT porte tout ce qui concerne les cartes. Couper par DESTINATAIRE
plutôt que par site d'appel ferme la classe « on a oublié un envoi » par
construction : il y a une quinzaine de `telegram_send` dans le runner, et
un shadow qui en oublie un publie un brief perdant en croyant se taire.

L'ENVELOPPE EST POSÉE UNE FOIS, À L'ENTRÉE
------------------------------------------
`wrap_send` remplace la fonction d'envoi elle-même. Aucun site d'appel
n'a de condition à porter, donc aucun ne peut la manquer — et un envoi
ajouté demain est couvert sans que personne y pense.
"""
from __future__ import annotations

#: L'interrupteur. Absent ou vide -> le produit publie, exactement comme
#: avant : un shadow qui s'active par défaut serait une panne muette.
ENV_KEY = "OI_SHADOW"

#: Ce que la bannière dit, sur toutes les surfaces. Une seule chaîne,
#: parce qu'un état affiché à deux endroits avec deux libellés est le
#: défaut de jumeaux que ce projet paie en boucle.
BANNER = ("SHADOW — le produit lecteur ne publie pas. Les cartes "
          "continuent d'être émises et résolues.")

#: La condition de sortie, écrite le jour de l'entrée. Un shadow sans
#: critère de fin devient un gel permanent que personne n'a décidé.
EXIT_CONDITION = ("Sortie : quand le maillon sélection est mesuré "
                  "proprement (phase 1 réparée, phase 2 pré-enregistrée) "
                  "— arbitrage de Vincent, jamais de l'agent.")


def is_shadow(env: dict) -> bool:
    """Le produit lecteur est-il en shadow ?

    Tolérant sur la forme (« 1 », « true », « yes ») et strict sur le
    défaut : tout ce qui n'est pas explicitement vrai publie.
    """
    raw = (env or {}).get(ENV_KEY)
    return str(raw or "").strip().lower() in ("1", "true", "yes", "on")


#: Le cran au-dessus (Vincent, 2026-08-16 : *« je veux qu'on passe à
#: zéro à moins que ça empêche de faire tourner l'agent de trading »*) :
#: en shadow, le brief était encore GÉNÉRÉ — Sonnet, judge, panels,
#: ~30-45 $/mois dépensés pour des briefs que personne ne reçoit. Ce
#: cran coupe la dépense LLM du produit lecteur : pas de génération,
#: donc pas de judge ni de panel. Ce qui reste tourne à 0 $ par
#: construction : l'état est assemblé (l'archive market_history est
#: quotidienne et irrécupérable), les cartes ouvertes se résolvent, le
#: labo intraday scanne, la chaîne R, l'étape 7 et la calibration
#: lisent, le dashboard s'écrit, le bot AGENT parle. La vérification a
#: précédé la décision : la boucle de l'agent ne consomme aucun LLM.
ZERO_KEY = "OI_SHADOW_ZERO"


def zero_cost(env: dict) -> bool:
    """Shadow à dépense nulle ? SUBORDONNÉ à `is_shadow` par
    construction : le cran zéro sans le shadow serait un produit qui
    publie sans rien générer — un état qui n'existe pas. Un
    `OI_SHADOW_ZERO=1` orphelin est donc inerte, et health_check tient
    la paire cohérente dans les runners.
    """
    raw = (env or {}).get(ZERO_KEY)
    on = str(raw or "").strip().lower() in ("1", "true", "yes", "on")
    return on and is_shadow(env)


def zero_armed_in_runners(root) -> bool:
    """Le cran zéro est-il armé DANS LE DÉPÔT — le texte des runners ?

    Constat de la revue de code sur la phase 0a : le garde du panel ne
    lisait que l'environnement, or les décisions shadow/zéro vivent dans
    les runners (`export OI_SHADOW=1` / `export OI_SHADOW_ZERO=1`), pas
    dans `.env`. Un processus lancé HORS des runners — le canal marqueur
    panel.yml, qui ne charge que `.env` — n'hérite d'aucun export et
    payait donc un round complet contre la coupure, sur le seul chemin
    qui n'hérite pas. Même autorité que health_check.shadow_zero_is_armed :
    une décision produit se lit là où elle est écrite.

    ET (pas OU) entre les deux drapeaux, comme `zero_cost` : un cran
    zéro sans shadow n'existe pas. `any` par runner : un seul runner
    armé suffit — la parité entre runners est déjà un échec à part
    entière côté health_check.
    """
    try:
        texts = [(root / "deploy" / sh).read_text(encoding="utf-8")
                 for sh in ("run-daily.sh", "run-intraday.sh",
                            "run-eventcheck.sh")]
    except OSError:
        return False
    return (any("export OI_SHADOW=1" in t for t in texts)
            and any("export OI_SHADOW_ZERO=1" in t for t in texts))


#: Ce que dit le repli quand aucun jeton de bot BRIEF n'est identifiable.
#: Bruyant par conception : le cas est une configuration incomplète, pas
#: un état normal.
CANNOT_MUTE = (
    "[shadow] AUCUN jeton de bot BRIEF identifié (OI_TG_TOKEN_AGENT "
    "n'est probablement pas configuré séparément) : TOUT envoi est "
    "coupé, y compris les événements de cartes. Le pipeline continue — "
    "les cartes s'émettent et se résolvent.")


class ShadowCannotMute(RuntimeError):
    """Le shadow est armé et n'a rien à couper.

    CONSTAT [Q1/Q6] DU GATE QA, sur la première version : `brief_tokens`
    se construit par union des jetons du bot BRIEF moins celui du bot
    AGENT — et `_agent_creds` RETOMBE sur le jeton du brief quand
    `OI_TG_TOKEN_AGENT` est absent. Sur une configuration à un seul bot,
    la soustraction vidait donc l'ensemble : shadow armé, bannière
    affichée, health_check vert, et le produit publiait exactement les
    briefs perdants qu'il prétendait taire.

    C'est la classe de défaut la plus chère de ce projet — l'écart entre
    « le code est juste » et « la chose déployée fait son travail » — et
    elle s'était glissée dans la mise en œuvre d'une décision prise pour
    arrêter de perdre du R.
    """


def brief_tokens(env: dict, assets, *, asset_creds, agent_creds) -> set:
    """Les jetons du produit LECTEUR, à couper — extrait pour être testé.

    Le calcul vivait en ligne dans `run()`, donc aucun test ne pouvait
    l'exercer avec les vraies fonctions de résolution : tous passaient
    des jetons construits à la main. Le gate l'a signalé, et c'est
    exactement pourquoi le défaut ci-dessus était invisible.
    """
    if not assets:
        return set()
    agent = {agent_creds(env, a)[0] for a in assets}
    brief = {env.get("TELEGRAM_BOT_TOKEN")}
    brief |= {asset_creds(env, a)[0] for a in assets}
    return {t for t in brief - agent if t}


def wrap_send(send, env: dict, *, muted_tokens):
    """`send`, mais muet vers les destinations du produit lecteur.

    `muted_tokens` est l'ensemble des jetons du bot BRIEF. Un envoi vers
    un jeton absent de cet ensemble — le bot AGENT — passe normalement.

    Rend une fonction qui a la MÊME signature, donc les appelants sont
    inchangés ; et qui IMPRIME ce qu'elle avale, parce qu'un envoi
    supprimé en silence est indiscernable d'un envoi qui a échoué, ce qui
    est exactement la classe de défaut de ce projet.
    """
    if not is_shadow(env):
        return send
    muted = {t for t in (muted_tokens or ()) if t}
    # UN SHADOW QUI NE SAIT PAS QUOI COUPER COUPE TOUT — il ne publie
    # pas, et il n'arrête pas le pipeline non plus.
    #
    # La première version levait `ShadowCannotMute`, que `run()`
    # transformait en `return 2` : le run ENTIER s'arrêtait, donc plus
    # aucune carte émise ni résolue — exactement ce que « shadow n'est
    # pas un gel » promettait d'éviter, sur la configuration même que le
    # correctif visait (constat [Q2] du gate QA).
    #
    # Les trois issues possibles, et pourquoi celle-ci : publier
    # contredit une décision de Vincent ; arrêter le pipeline arrête la
    # mesure qui est la raison d'être du shadow ; tout couper ne perd
    # que les événements de cartes sur une configuration à un seul bot,
    # et le dit fort. Le coût est réel, il est nommé, il est le plus
    # petit des trois.
    mute_all = not muted
    if mute_all:
        print(CANNOT_MUTE)

    def _send(token, chat_id, text, *a, **kw):
        if mute_all or token in muted:
            head = (text or "").strip().splitlines()
            print(f"[shadow] envoi lecteur supprimé "
                  f"({len(text or '')} caractères) : "
                  f"{head[0][:70] if head else '(vide)'}")
            return None
        return send(token, chat_id, text, *a, **kw)

    return _send


def wrap_send_photo(send_photo, env: dict, *, muted_tokens):
    """`send_photo`, mais muet vers les destinations du produit lecteur —
    le pendant image de `wrap_send`.

    TROUVÉ 2026-08-23 (revue hebdo) : `wrap_send` ne couvrait que
    `telegram_send`. Le chart de plan (`_send_plan_chart`) appelle
    `send_photo` directement avec le jeton/chat BRUTS du bot BRIEF —
    jamais enveloppé — donc chaque check-in (5 jours sur 7) et chaque
    resend depuis le cache envoyaient encore l'image du plan, légende
    entrée/cible/invalidation comprise, pendant que le texte se taisait.
    Exactement le brief perdant que la décision du 2026-08-15 existe
    pour arrêter de publier, un canal que la première version de
    l'enveloppe n'a jamais couvert.

    Signature différente de `wrap_send` à dessein — `text or ""` ne
    tient pas pour un chemin de fichier PNG, donc pas de réutilisation
    générique ici, sous peine de faire planter le log de suppression."""
    if not is_shadow(env):
        return send_photo

    def _noop(*a, **kw):
        return None
    if send_photo is None:
        return _noop
    muted = {t for t in (muted_tokens or ()) if t}
    mute_all = not muted
    # `mute_all` est déjà annoncé par `wrap_send` pour le même run — pas
    # de second CANNOT_MUTE ici, un seul suffit à alerter.

    def _send_photo(token, chat_id, png_path, *a, **kw):
        if mute_all or token in muted:
            caption = kw.get("caption") or (a[0] if a else "")
            print(f"[shadow] chart lecteur supprimé : "
                  f"{(caption or '(sans légende)')[:70]}")
            return None
        return send_photo(token, chat_id, png_path, *a, **kw)

    return _send_photo
