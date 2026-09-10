# DOSSIER-004 · Revue de conception de Machine V2 R6 — approbation humaine des intentions augmentant le risque

Rôle : reviewer indépendant, LECTURE SEULE, verdict par passe (GO / GO
WITH CONDITIONS / BLOCK), objections numérotées {sévérité, citation,
motif, à vérifier}. Objet : la décision produit de Vincent du 2026-09-10 —
avant chaque action qui augmente le risque, Vincent examine une fiche
d'intention et l'approuve ou la refuse — instanciée pour le canary
(MVP 0) et le driver (MVP 1) de `docs/MACHINE-V2.md`, gelée en R5
(sha256 `87fea039…bf550`, base `origin/main` `5aa407b` puis `6261b76`).

Mandat initial transmis par Vincent, tel quel :

> Revue de conception unique — validation humaine des intentions avant
> augmentation du risque. Lis d'abord les sources actuelles du dépôt :
> `docs/MACHINE-V2.md` R5, `docs/v5/FREEZE.json`, `docs/PILOTAGE.md`, les
> contrats du canary, du driver, du GO par hash, du journal et de la mise
> à plat, l'état de L3/L4 sur `origin/main`. Décision produit : avant
> chaque action qui augmente le risque, Vincent doit pouvoir examiner une
> fiche d'intention et l'approuver ou la refuser avant tout envoi d'ordre.
> La fiche présente au minimum : actif et sens ; prix prévu et durée de
> validité ; taille ; risque planifié et exposition financée ; stop ;
> objectif, ou absence explicite d'objectif fixe ; rendement/risque
> attendu, ou `NON DÉFINI` ; frais et financement estimés, datés ;
> exposition totale après exécution ; raison du signal ou raison
> technique du canary ; identifiant et hash uniques. Doctrine : décision
> humaine binaire ; aucune modification discrétionnaire, toute
> modification crée une nouvelle intention ; silence, erreur ou
> expiration = aucun ordre ; autorisation consommable une seule fois, liée
> exactement à l'intention et à une courte fenêtre ; aucune approbation
> humaine pour une action réduisant le risque ; tout est conservé. Cette
> exigence ne bloque pas L3 ni le premier contact testnet ; doit être
> conçue, implémentée et testée avant le GO du canary réel ; ne doit
> produire aucun nouvel addendum — si R5 doit changer, R6 consolidée ; ne
> doit pas être transmise à Opus avant verdict. Douze points adverses à
> trancher, dont : approbation obligatoire contre le commutateur OFF de
> R5 ; « sans opérateur » de L4 ; sept jours testnet « sans
> intervention » ; le GO du canary vaut-il approbation ; `AUCUN OBJECTIF
> FIXE` et `NON DÉFINI` ; jamais de « perte maximale » finie non garantie ;
> machine d'état fermée avec reprise, anti-rejeu, unicité ; ce que
> l'autorisation lie ; fill partiel, expiration pendant l'envoi, accusé
> perdu, prix hors limite, intention déjà consommée ; trois mesures
> séparées ; politique conjointe stratégie + humain sans preuve causale ;
> fail-closed, L1–L3, reduce-only automatique, `B_acc ≤ 50 $`, Stratégie
> Positionnement préservés.

Précision produit ajoutée en cours de revue : approbation depuis
l'iPhone de Vincent, Mac fermé, par Telegram, en réutilisant le bot
existant si son usage le permet ; parcours notification → fiche → boutons
→ confirmation → statut réel ; réseau, compte et expiration
immédiatement identifiables.

INTERDITS : proposer une stratégie, inventer un objectif ou un
rendement/risque, élargir L3, transformer le canary en micro-live de
candidat, présenter le plafond de 50 $ comme une garantie de perte
totale, écrire du code, transmettre à Opus, contacter un réseau.

Format de réponse du builder : VALID / INVALID / UNCERTAIN par objection,
correction vérifiable sur l'objet hashé suivant, limites résiduelles,
décisions restantes pour Vincent.
