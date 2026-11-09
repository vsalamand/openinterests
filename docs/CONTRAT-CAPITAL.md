# Contrat de capital — gelé par hash (révision R5)

*Les règles et les responsabilités du produit sur Hyperliquid. Toute modification de ce texte est une révision hashée décidée par Vincent. Les valeurs du Profil n'en font pas partie. R4 est remplacée en entier ; elle se lit par git.*

## Les trois invariants

1. **La clé d'exécution est une clé d'agent, jamais la clé maître.** Le refus du retrait par l'agent est prouvé à chaque démarrage du négociant par la porte de retrait, jamais supposé.

2. **Le Mainnet exige un consentement explicite dans le code.** Le réseau est déclaré dans l'autorisation et lu avant le premier ordre.

3. **Chaque ordre d'entrée est décidé et confirmé par Vincent.** Une stratégie recommande ; elle n'envoie jamais.

## §1 · Le capital : qui décide quoi

1. **Le dépôt est le geste de Vincent**, par la clé maître, comme tout retrait. Ce que porte le compte d'exécution est entièrement perdable : c'est la perte que Vincent accepte en déposant. La machine ne dépose, ne transfère et ne retire jamais rien.

2. **Le compte d'exécution est dédié** : `0x2e50…6ba7`, sans autre activité.

3. **Les paramètres économiques sont ceux du Profil**, réglés par Vincent dans le produit, par le parcours « Set my risk » :

   - le **capital de trading** (Trading capital) ;

   - le **mouvement du jour** (Daily move), en dollars ou en pourcentage du capital de trading : le plafond du mouvement typique estimé d'une position un jour normal ;

   - la **perte maximum par trade** (Max loss per trade), en dollars ou en pourcentage du capital de trading.

   Les changer est un geste ordinaire, daté par le Profil. Ce n'est pas une révision de ce contrat. Aucun montant de capital, de mouvement, de risque ou de perte n'est écrit dans ce contrat ni codé en dur ; les valeurs que le produit propose au premier réglage sont des choix du produit, hors de ce contrat, et se changent sans révision.

## §2 · La taille et la marge

1. **La perte estimée au stop d'un ordre** est au plus la perte maximum par trade du Profil ; pour un trade de stratégie, au plus aussi la fraction de risque de la stratégie. Ce maximum est un plafond, pas la perte de chaque trade. Sans capital de trading, sans mouvement du jour ou sans perte maximum : aucun chiffre et aucun ordre. Le Profil n'a ni valeur de repli ni montant caché.

2. **La taille** est la plus petite de trois tailles : la perte maximum divisée par la distance au stop ; le capital de trading divisé par le prix ; le mouvement du jour divisé par le prix et par la volatilité de l'actif (ATR 14 sur bougies journalières, en part du prix). Chaque position est dimensionnée seule, sans dépendre des autres positions ni des ordres au repos. La volatilité est lue à la cotation et gelée avec elle ; sans volatilité lisible pour l'actif, aucun chiffre et aucun ordre : une lecture manquante n'est jamais une valeur ; la taille est contrôlée au Confirm contre le solde du compte et la marge utilisable sur le DEX.

3. **La marge** est isolée par position, au levier le plus haut, au plus 10× et au plus le maximum du contrat, dont la liquidation est au-delà du stop. Elle est relue après le fill, une fois la position protégée : conforme, la position est gardée ; illisible, elle reste inconnue, jamais « conforme », et elle est relue au cycle suivant, le stop protégeant déjà ; non conforme constatée, seule cette lecture déclenche la fermeture, avec une alerte.

## §3 · L'arrêt

1. **Aucun arrêt automatique sur le compte.** Le disjoncteur de Vincent arrête les nouvelles entrées ; les positions ouvertes restent protégées, suivies, gérables par leurs gestes et fermables. L'utilisateur voit « New orders paused » et la cause dans ses mots.

2. Une autorisation expirée ou modifiée n'empêche jamais la protection, le suivi ou la fermeture d'une position admise. Elle empêche seulement une nouvelle entrée.

## §4 · Ce que ces règles ne bornent pas

Cinq objets, jamais confondus :

1. **le dépôt** : ce que Vincent expose ;

2. **la perte maximum par trade** : un montant au stop, si le stop est exécuté à son prix, hors glissement ;

3. **le mouvement du jour** : une estimation du mouvement typique d'une position à la préparation, à partir d'amplitudes passées ; ni une borne des mouvements futurs, ni un écart-type, ni une perte ;

4. **la marge isolée** : une position ne consomme que sa marge ;

5. **le résiduel**, que la machine ne borne pas : saut de prix, exécution du stop au-delà de son prix, liquidation, auto-deleveraging, arrêt de l'exchange, oracle, pont, compromission de la clé maître.

La documentation de Hyperliquid ne dit nulle part qu'un utilisateur ne peut pas perdre plus que son collatéral, et ce contrat ne l'affirme pas.
