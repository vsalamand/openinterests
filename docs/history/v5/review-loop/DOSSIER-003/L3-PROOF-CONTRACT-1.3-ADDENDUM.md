# Contrat de preuve L3 — ADDENDUM 1.3

**Statut : normatif.** Il ne remplace pas le contrat 1.2 consolidé : il en
**corrige des passages nommés** et **enregistre des garanties qu'il ne
portait pas**. Le 1.2 reste versionné tel quel, octet pour octet, et n'est
pas réécrit.

```
contrat 1.2 consolidé
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
  sha256  56615c4feabf2850b0944e88e343372de5d61edf4cec8c6604f9df8bbca61cef
  853 lignes, 47 231 octets — inchangé
```

**Autorité applicable = 1.2 + le présent addendum.** Là où les deux se
contredisent, l'addendum fait foi, et seulement sur les points qu'il nomme.

---

## Pourquoi cet addendum existe

Deux revues indépendantes de la tranche L3-1, puis le gate QA, ont nommé
des défauts que le 1.2 ne fermait pas. Les corrections acceptées font, sur
deux points, **l'inverse de ce que le 1.2 décrivait**. Laisser le contrat
décrire une autre implémentation que le code ferait de l'autorité un
document que personne ne peut opposer au code : chacun aurait raison.

Une CI verte prouve qu'un fichier est intégrable. Elle ne prouve pas qu'il
décrit le code.

---

## 1 · Ce qui est REMPLACÉ dans le 1.2

### 1.1 §7.2 « Non-injectabilité » — la phrase sur l'objet lié par identité

**Le 1.2 dit :**

> « seul l'objet porte, lié par identité à la constante de production, rend
> un verdict »

**Cette phrase est retirée.** Elle décrit exactement la fuite qu'une revue a
exhibée : la constante est un dictionnaire, donc **mutable**. Un lien
d'identité vers elle ne protège rien — un appelant y ajoute une entrée au
runtime, aucun octet du fichier ne bouge, l'empreinte reste bonne parce
qu'elle ne parle que des octets, et la porte passe.

**À la place :** la porte ne tient aucun lien d'identité vers un objet en
mémoire. Elle lit un **instantané autoritaire** issu des **octets vérifiés**
du fichier gelé (§2.1). `prelive.py` **n'importe pas** la constante.

Le reste de §7.2 reste en vigueur, précisé par §2.6 : ni la porte ni le
câblage n'acceptent de paramètre de politique ; la fonction pure prend une
politique en argument et rend une **classe de refus**, jamais un verdict de
porte ; le verdict publie version et empreinte de la politique **utilisée**,
au sens strict de §2.2.

### 1.2 §9.1, ligne 1 du tableau — « politique importée du module gelé »

**Le 1.2 dit :**

> `prelive.py` — modifié : paramètre de politique retiré, politique importée
> du module gelé

**Remplacé par :** `prelive.py` — modifié : paramètre de politique retiré ;
**aucune importation de la constante** ; la politique active est un
**instantané relu des octets vérifiés** du module gelé.

### 1.3 §7.2 et §9.1 ligne 5 — « un test d'introspection le tient »

**Précisé :** un test d'introspection par **liste noire de noms** ne tient
rien. Un paramètre renommé rouvre la faille sans le faire rougir. La
garantie est une **liste blanche exacte** (§2.6).

---

## 2 · Ce qui est AJOUTÉ, et devient normatif

### 2.1 L'instantané autoritaire

La politique qui qualifie est obtenue par **une seule lecture** du fichier
gelé, produisant ensemble : les **octets**, leur **empreinte**, la
**structure décodée** et la **version**. Le décodage se fait par évaluation
littérale — rien qui s'exécute, rien qui se calcule — et le module doit ne
contenir qu'une docstring et l'affectation de la constante (§7.1 du 1.2) :
toute autre forme ne rend aucune politique.

### 2.2 Unicité : instantané → qualification → publication

Le **même** instantané qualifie la réponse **et** est publié. Aucune
relecture n'intervient entre les deux. Un rapport qui publierait une version
ou une empreinte relues après coup annoncerait une base qui n'a rien
qualifié.

### 2.3 Contrôle des octets après l'appel

Après l'appel de retrait, les octets du fichier sont comparés à ceux de
l'instantané. S'ils diffèrent, l'issue est **`UNKNOWN` explicite** — jamais
`REFUSED_PERMISSION`, jamais verte : un contrôle dont la base a bougé
pendant qu'il s'exécutait ne conclut pas.

### 2.4 Fichier absent, illisible ou de forme invalide

Issue **`NOT_RUN`**, **zéro appel**. Aucune exception ne traverse la porte :
une porte qui lève n'est pas une porte, et on ne tente pas un retrait sur une
base qu'on n'a pas pu lire.

### 2.5 Le SHA publié identifie le code EXÉCUTÉ

Lire `HEAD` ne suffit pas : dans un arbre où un fichier suivi est modifié
sans être committé, `HEAD` ne bouge pas d'un caractère, et le rapport
annonce le code d'avant.

La sonde **refuse** dès que l'arbre s'écarte de `HEAD` — modification,
suppression, ou fichier non suivi. La lecture d'état énumère les fichiers
non suivis **un par un** : repliée en répertoire, elle rendrait un greffon
indiscernable d'une sortie autorisée. Un état d'arbre **illisible** est un
refus : « je n'ai pas pu regarder » n'est pas « rien n'a changé ».

**Seule exception, exhaustive :** les chemins que la campagne a le droit
d'**écrire**, déclarés dans le code et aujourd'hui limités à :

```
data/probe/
```

La liste est écrite, étroite, et son étroitesse est tenue par un test.
L'élargir est une décision relue, jamais un effet de bord.

### 2.6 Listes blanches exactes des interfaces

Les paramètres admis par le constructeur de la porte et par celui du câblage
sont **énumérés** ; tout paramètre absent de la liste est refusé, quel que
soit son nom. Les méthodes publiques de la porte n'acceptent **aucun**
argument.

Une liste noire ne tient pas la propriété : `rules`, `config`, `overrides`,
`table` réintroduisent une politique injectable sans figurer dans aucune
liste noire. Reproduction : une porte dont le constructeur prend
`rules={"version": 1, "entries": ()}` **passe** la liste noire et est
**attrapée** par la liste blanche, qui nomme `rules`.

---

## 3 · Ce que cet addendum ne change pas

La règle d'arrêt de L3-1, le périmètre de douze fichiers, le découpage
L3-1 / L3-2, la table de gel à quatre empreintes, les cinq issues de la
porte, la politique de production **vide**, les deux bases admises et les
preuves qu'elles exigent, les identités de scénarios (§5.2, §5.3, §5.8) et
les mesures de classe C — inchangés.

**Rien n'est installé, lancé, signé ni déposé sans l'autorisation explicite
de Vincent.**
