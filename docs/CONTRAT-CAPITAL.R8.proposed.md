# Contrat de capital — gelé par hash (révision R8)

*Les règles et les responsabilités du produit sur Hyperliquid, pour chaque utilisateur de la bêta. Toute modification de ce texte est une révision hashée décidée par Vincent. Les valeurs du Profil n'en font pas partie. R7 se lit par git. R8 rend le stop et la Target facultatifs pour un trade manuel (Vincent, 2026-11-27) : sans stop, l'utilisateur tape la taille et choisit le levier, et une position sans stop n'arrête plus les nouvelles entrées ; les autres clauses reprennent R7 mot pour mot.*

## Les trois invariants

1. **La clé d'exécution est une clé d'agent, jamais la clé maître.** Elle naît et reste dans le navigateur de l'utilisateur, dans le signataire, sur une origine distincte de celle de l'application ; aucun message ne la rend. Hyperliquid ne permet à un agent ni retrait ni transfert vers une autre adresse. Le signataire ne signe que les ordres, leurs annulations, leurs modifications et le levier, sur un marché perpétuel, et seulement l'action que le serveur a préparée pour ce compte, conforme au résumé que le serveur en donne à la page ; tout autre type d'action est refusé. Cette conformité est celle de l'action et de son résumé : elle ne vérifie pas l'affichage et ne prouve pas le consentement, qui est le geste de l'utilisateur à l'écran. Le serveur ne détient aucune clé capable de signer pour un compte.

2. **Le Mainnet exige un consentement explicite.** Le réseau est un réglage du service, lu avant toute préparation ; le signataire refuse une action d'un autre réseau que le sien. Le Mainnet n'est servi qu'après le GO d'ouverture de Vincent, nommant le commit et le nom.

3. **Chaque ordre est décidé et confirmé par l'utilisateur**, par son geste à l'écran, et signé dans son navigateur. Une idée ou une stratégie recommande ; elle n'envoie jamais. Un geste peut compter plusieurs actions signées par le navigateur sans autre geste — le levier, les protections que le trade porte, l'entrée. Une entrée interrompue voit ce qu'elle avait posé retiré au geste suivant, quel qu'il soit ; une entrée refusée au relais, aussitôt. Son stop, quand elle en portait un, reste pourtant en place quand une position est tenue sur ce marché du côté qu'il ferme, même ouverte ailleurs : il la protège. La page montre alors cette position et ses protections telles que Hyperliquid les tient. Le plan de l'entrée ne lui est attribué que si l'historique des exécutions du compte, lu chez Hyperliquid, montre que la position tenue est celle que l'entrée a ouverte, sans passage par zéro depuis ; un historique incomplet ou plafonné ne prouve rien, et le plan n'est pas attribué. Cet historique peut être en retard sur la position : une exécution faite ailleurs et pas encore listée n'y est pas vue. Une position fermée puis rouverte ailleurs du même côté, à la même taille et au même prix moyen (à 0,01 % près), avant que l'historique ne le montre, peut alors recevoir l'ancien plan — une limite dite, non défendue. Le serveur prépare, contrôle et relaie ; il ne signe rien et n'envoie aucune action hors d'un geste de l'utilisateur : aucun automatisme.

## §1 · Le capital : qui décide quoi

1. **Le dépôt et le retrait sont les gestes de l'utilisateur**, sur Hyperliquid, par son wallet principal. Ce que porte son compte est entièrement perdable : c'est la perte qu'il accepte en déposant. Le produit ne dépose, ne transfère et ne retire jamais rien.

2. **Le compte est celui de l'utilisateur** : l'adresse de son wallet principal. Il peut porter des positions et des ordres passés ailleurs : le produit les montre. Les ordres passés ailleurs ne sont pas gérés par ses pages ; une position, d'où qu'elle vienne, peut être fermée, protégée, réduite ou voir sa Target déplacée par les gestes de l'utilisateur, et une clôture retire aussi les protections de la position, y compris celles posées ailleurs.

3. **Les paramètres économiques sont ceux de son Profil**, réglés par l'utilisateur dans le produit, par le parcours « Set my risk » :

   - le **capital de trading** (Trading capital) ;

   - le **drawdown toléré** (Max drawdown), en pourcentage du capital de trading : la baisse depuis un sommet que l'utilisateur dit accepter de voir sur son capital. Il fixe le **mouvement du jour visé** de chaque position : le capital de trading × le drawdown toléré ÷ 2,5 ÷ √365 (un drawdown maximum d'environ 2,5 fois la volatilité annuelle, ramenée au jour) ;

   - la **perte maximum par trade** (Max loss per trade), en dollars ou en pourcentage du capital de trading.

   Les changer est un geste ordinaire, daté par le Profil. Ce n'est pas une révision de ce contrat. Le capital de trading peut dépasser la valeur du compte. Aucun montant de capital, de drawdown, de mouvement, de risque ou de perte n'est écrit dans ce contrat ni codé en dur ; les valeurs que le produit propose au premier réglage sont des choix du produit, hors de ce contrat, et se changent sans révision.

## §2 · La taille et la marge

1. **La perte estimée au stop d'un ordre qui porte un stop** est au plus la perte maximum par trade du Profil, quand elle est réglée ; pour un trade de stratégie, au plus aussi la fraction de risque de la stratégie. Ce maximum est un plafond, pas la perte de chaque trade. Un trade de stratégie exige le capital de trading, le drawdown toléré et la perte maximum : sans eux, aucun chiffre et aucun ordre. **Un trade manuel n'est jamais bloqué par un Profil incomplet** : chaque réglage s'applique quand il est réglé ; sans perte maximum, le risque est celui que l'utilisateur tape pour ce trade ; avec un stop et sans aucun risque ni taille tapée, aucune taille. **Le stop et la Target d'un trade manuel sont facultatifs**, chacun : c'est le choix de l'utilisateur pour ce trade, visible à l'écran avant sa confirmation. Sans stop, il n'existe pas de perte au stop : la perte maximum par trade ne s'applique pas à ce trade, aucun risque ni RR ne lui est montré, et sa taille est celle que l'utilisateur tape ; sans taille tapée, aucun ordre. Un trade de stratégie porte toujours son stop. Le Profil n'a ni valeur de repli ni montant caché : un réglage absent n'est jamais remplacé par une valeur.

2. **La taille** est la plus petite de trois tailles, chacune quand ses données existent : la perte maximum divisée par la distance au stop ; le capital de trading divisé par le prix ; le mouvement du jour visé divisé par le prix et par la volatilité de l'actif (ATR 14 sur bougies journalières, en part du prix). Chaque position est dimensionnée seule, sans dépendre des autres positions ni des ordres au repos. **Sans stop**, la taille est celle que l'utilisateur tape, au plus le capital de trading divisé par le prix quand il est réglé ; ni la perte maximum par trade ni le mouvement du jour visé ne la bornent. **Le risque d'un trade peut être forcé** par l'utilisateur, pour ce trade seulement : la taille est alors le risque forcé divisé par la distance au stop, au plus le capital de trading divisé par le prix, et le risque forcé est au plus la perte maximum par trade quand elle est réglée (§2.1) ; le Profil ne change pas. La volatilité est lue à la cotation et gelée avec elle ; sans volatilité lisible pour l'actif, ou sans drawdown toléré, la taille du mouvement du jour ne s'applique pas : une lecture manquante n'est jamais une valeur devinée, et le trade n'est pas bloqué. Sans capital de trading, un trade manuel n'a pas d'autre plafond de valeur que la marge libre (§2.3). Les chiffres montrés sont rejugés à l'appui sur le carnet lu alors, et au relais : des chiffres changés demandent une nouvelle confirmation, jamais un envoi en silence.

3. **La marge** est isolée par position. Pour un ordre qui porte un stop, le levier est le plus haut dont la liquidation est au-delà du stop, au plus le levier maximum que Hyperliquid publie pour l'actif ; aucun plafond de levier n'est propre au produit. L'utilisateur peut choisir le levier d'un trade jusqu'à ce maximum ; un levier dont la liquidation estimée ne serait pas au-delà du stop est refusé avant l'envoi, jamais abaissé en silence. **Sans stop**, le levier est celui que l'utilisateur choisit pour ce trade, jusqu'à ce maximum ; le produit lui montre d'abord celui que Hyperliquid tient pour ce marché sur son compte, lu, jamais une valeur du produit ; sans levier lu ni choisi, aucun ordre. Le prix de liquidation estimé à ce levier est montré avant la confirmation. La marge libre du compte, lue selon son mode (unifié ou standard), 2 % gardés, borne la valeur de l'ordre à ce levier. Après le remplissage, le produit ne ferme rien de lui-même : ce qu'il constate est dit à l'écran ; la fermeture est un geste de l'utilisateur.

## §3 · L'arrêt

1. **Aucun arrêt automatique sur le compte, et aucune pause des entrées.** Une position sans stop n'arrête rien : elle est montrée comme telle partout où elle apparaît, avec le geste qui lui pose un stop ; les positions ouvertes restent protégées par ce que Hyperliquid a accepté, gérables par leurs gestes et fermables. Une entrée confirmée avec un stop ne part que si Hyperliquid a accepté ce stop et le liste : jamais une entrée sans stop à la place d'une entrée avec stop. La Target d'une entrée immédiate suit la même règle ; la Target d'une limite est attachée à l'ordre, et son refus laisse la limite posée, ce que l'écran dit. Un état du compte illisible n'est jamais tenu pour lisible : sans la marge libre et les positions du compte lues, l'entrée est refusée, et un état inconnu ne lui est jamais présenté comme une autorisation.

2. **Les protections acceptées par Hyperliquid continuent sans le produit** : page fermée, serveur arrêté ou agent expiré, le stop et la Target de la position s'exécutent à leur déclenchement, selon leurs conditions. Un agent expiré ou révoqué empêche toute nouvelle action signée par nos pages — protection et fermeture comprises — jusqu'à « Enable trading » ; l'utilisateur garde Hyperliquid, où son compte et « Revoke » restent à sa main.

## §4 · Ce que ces règles ne bornent pas

Cinq objets, jamais confondus :

1. **le dépôt** : ce que l'utilisateur expose ;

2. **la perte maximum par trade** : un montant au stop, si le stop est exécuté à son prix, hors glissement ; un trade sans stop n'en a pas, et le produit ne borne pas sa perte ;

3. **le drawdown toléré et le mouvement du jour visé** : une tolérance qui guide la taille de chaque position, prise seule, à partir d'amplitudes passées ; ni une borne des mouvements futurs, ni un écart-type, ni une perte, ni un plafond du drawdown du compte : plusieurs positions ouvertes ensemble, un risque forcé, ou un trade sans stop dont la taille est tapée, peuvent le dépasser ;

4. **la marge isolée** : une position ne consomme que sa marge ;

5. **le résiduel**, que le produit ne borne pas : saut de prix, exécution du stop au-delà de son prix ou en partie dans un carnet mince, liquidation, auto-deleveraging, arrêt de l'exchange, oracle, pont ; une signature obtenue, utilisable directement chez Hyperliquid jusqu'à son échéance (trente secondes au plus), hors de notre relais ; la compromission du navigateur de l'utilisateur, de son wallet principal, ou de notre serveur — dite, non défendue.

La documentation de Hyperliquid ne dit nulle part qu'un utilisateur ne peut pas perdre plus que son collatéral, et ce contrat ne l'affirme pas.
