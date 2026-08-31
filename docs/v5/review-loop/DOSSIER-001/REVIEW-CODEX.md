**Verdict global : BLOCK**

1. **{gravité : BLOQUANTE, citation exacte : « De l'OI/mark/funding HL à cadence ~1 s existe depuis 2024-10-29 »**, **motif :** l’échantillon ne prouve cette cadence et ces champs que pour BTC le 2025-03-01. La date du 2024-10-29 est une couverture globale documentée par Tardis, alors que le document reconnaît ne pas avoir vérifié la couverture par instrument et par champ. La conclusion extrapole donc au-delà de la vérification décrite.}

2. **{gravité : MAJEURE, citation exacte : « les deux buckets répondent 403 (bucket réel, requester-pays) »**, **motif :** un HTTP 403 ne prouve pas à lui seul l’existence du bucket : AWS indique qu’un bucket inexistant ou inaccessible peut produire indifféremment 400, 403 ou 404. La documentation Hyperliquid soutient leur existence, mais la requête décrite ne la vérifie pas. [AWS HeadBucket](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadBucket.html)}

3. **{gravité : MAJEURE, citation exacte : « un audit de couverture par instrument à coût nul »**, **motif :** les seuls premiers jours mensuels permettent des contrôles ponctuels. Ils ne permettent pas d’auditer la continuité intramensuelle, les trous ni la couverture sur toute la période, précisément laissés « non vérifiés » dans le tableau.}

4. **{gravité : MAJEURE, citation exacte : « sur ~22 mois d'historique »**, **motif :** ce total inclut juin–août 2026, soit Holdout-2, que le document interdit d’échantillonner. Présentée comme capacité de recherche disponible maintenant, la durée mélange donc données utilisables et période scellée.}

5. **{gravité : MAJEURE, citation exacte : « ~4 ans (2020→2024-05) ANTÉRIEURS à toute fenêtre jamais évaluée »**, **motif :** Exp1 commence le 2024-05-20. « 2024-05 » inclut donc potentiellement une portion déjà observée ; l’antériorité intégrale affirmée n’est pas établie et masque une frontière de contamination.}
