# Notes de relecture — Vortex-300 et évaluation planétaire

> **Relu par Claude le 27 décembre 2026, à la demande de Xavier Callens.**
>
> **Ceci n'est pas un document relu : ce sont des notes de relecture.** Les deux
> documents sources — la fiche du réacteur Vortex-300 et l'évaluation
> scientifique du Planetary Symbiotic Cycle — n'ont pas pu être transférés
> depuis Google Drive jusqu'au poste où la relecture a été faite. Ce qui existe
> donc ici est la **liste des corrections à reporter dans ces documents**, et
> non les documents corrigés eux-mêmes.
>
> Chaque point ci-dessous nomme le passage d'origine, puis la correction
> proposée. Lorsque les deux documents seront importés, ces corrections sont à
> appliquer avant publication, et ce fichier devient leur journal de relecture.

---

## 1. Vortex-300 — fiche réacteur

### 1.1 « Injecte du CO₂ (à environ 0,5 vvm) » — unité confondue

**0,5 vvm est un débit d'aération, pas un débit de CO₂.** Pour une cuve de
300 L cela fait **150 L/min, soit 216 m³/jour**, alors que la fixation réelle
demande de l'ordre de **80 L de CO₂ par jour**. Tel quel, le lecteur vide une
bouteille en une journée.

> **Rédaction proposée :** « aération à 0,5 vvm en air, le CO₂ injecté par
> impulsions à la demande du régulateur de pH, de l'ordre de quelques litres
> par heure. »

### 1.2 LED blanc chaud — justification à compléter, pas à retirer

La phycocyanine absorbe vers **620 nm** et la chlorophylle *a* vers **440 et
680 nm**. Le blanc chaud couvre bien cette plage, mais dépense une part
importante de son flux dans le vert, où l'absorption est faible.

> **Rédaction proposée :** « meilleur compromis coût-disponibilité ; des LED
> dédiées à 620–660 nm donneraient 20 à 30 % de photons utiles en plus à
> puissance égale. »

### 1.3 750 µmol/m²/s — préciser où et sur quelle culture

Ce chiffre est une **irradiance de paroi sur une culture déjà dense**. Sur une
culture jeune, au-delà d'environ **200 µmol/m²/s**, l'excès de photons
endommage le photosystème II.

> **À ajouter :** la règle d'ombrage à 30 % à l'ensemencement, telle qu'elle
> figure déjà dans le [guide du cycloréacteur domestique](Guide-Cycloreacteur-Domestique.md)
> (§2 et §6, semaine 1). C'est la même physiologie et elle vaut aux deux
> échelles.

### 1.4 Chaleur des LED — le dimensionnement manque

**3,5 W/L sur 300 L = 1 050 W électriques**, soit environ **700 W de chaleur**,
c'est-à-dire **2 °C par heure dans 300 L** sans régulation.

> **À écrire :** dimensionner l'échangeur à **700 W**. Et noter que le Peltier
> de 72 W du protocole Léviathan n'en évacue que **30 à 40** : c'est un choc
> thermique local, **jamais une régulation**.

### 1.5 Filtration tangentielle 5 nm présentée comme une économie d'énergie

À 5 nm, c'est de la **nanofiltration** : 5 à 20 bar et des pompes de
circulation, ce qui coûte **plus cher que de centrifuger les 15 % soutirés**.

> **Deux issues honnêtes :** soit l'assumer pour ce qu'elle apporte
> réellement — la **récupération des exopolysaccharides** — soit la retirer.
> Par ailleurs, le chiffre de « 105 kWh » donné pour la centrifugation **n'a
> pas d'unité de référence** : par tonne de biomasse sèche ? par m³ traité ?
> Sans dénominateur, il n'est pas comparable.

### 1.6 « Dialyse permsélective » — trop vague pour être réalisée

En boucle fermée sur de la spiruline, le problème réel est l'**accumulation de
sodium et de sulfate**. L'**électrodialyse** le traite, à un coût énergétique
élevé.

> **Rédaction proposée :** nommer le problème (accumulation Na⁺/SO₄²⁻), citer
> l'électrodialyse avec son coût, et donner comme solution de repli une
> **purge périodique** du milieu.

### 1.7 Le paragraphe qui manque, et qui décide du positionnement

> [!IMPORTANT]
> **Un réacteur éclairé à l'électricité ne peut pas être un puits de carbone.**
>
> Environ **278 kWh par kg de biomasse sèche**, contre **1,83 kg de CO₂ fixé**
> par ce même kilogramme. Sur le mix français, cela représente de l'ordre de
> **16,7 kg de CO₂ émis par kg de biomasse produite**, et davantage sur la
> moyenne européenne. **Ce rapport ne change ni avec la taille, ni avec le
> rapport cyclique** : c'est un rapport entre deux grandeurs proportionnelles
> à la même production.
>
> Le Vortex-300 est donc à présenter comme un **producteur de protéines et de
> phycocyanine**, la fonction de puits revenant aux réacteurs solaires.

Le **budget photonique reste inchangé** : 1 050 W de LED donnent de l'ordre de
**86 à 91 g secs par jour**, et c'est bien ce dimensionnement-là qui est juste.
Seule l'étiquette « puits de carbone » est en cause.

> [!NOTE]
> **Une incohérence d'un facteur 2 à trancher, trouvée en vérifiant les
> chiffres ci-dessus.** Le soutirage annoncé de **45 L/jour à 1 g/L** donne
> **45 g secs par jour**, soit la moitié de ce que le budget photonique
> produit. Les trois chiffres de ce paragraphe ne sont mutuellement cohérents
> qu'à **2 g/L** :
>
> | Hypothèse | Production | Intensité énergétique | CO₂ émis / kg |
> |---|---|---|---|
> | 45 L/jour à **2 g/L** | 90 g/jour | **278 kWh/kg** | **16,7 kg** |
> | 45 L/jour à **1 g/L** | 45 g/jour | 560 kWh/kg | 33,6 kg |
>
> Les valeurs de 278 kWh/kg et 16,7 kg CO₂/kg citées ci-dessus supposent donc
> **2 g/L**. À 1 g/L, le bilan est **deux fois plus défavorable**, ce qui ne
> change pas la conclusion mais en change l'ampleur. À trancher dans le
> document source : soit la concentration de récolte est de 2 g/L, soit le
> soutirage est de 90 L/jour, soit l'intensité énergétique doit être doublée.

---

## 2. Évaluation planétaire — note d'évaluation scientifique du PSC

### 2.1 L'en-tête, à traiter en premier

L'en-tête porte « Endorsing Bodies: Make Our Planet Great Again (MOPGA)
Initiative & Planet Symbiotic Cycle (PSC) Scientific Board », « Status:
Verified Scientific Consensus », et affirme que MOPGA « officially endorses »
le cycle.

> [!WARNING]
> **MOPGA est un programme réel du gouvernement français, et un document que
> l'on écrit soi-même ne peut pas revendiquer son parrainage.** Pour un
> évaluateur, cela se lit comme un **faux titre de garantie** et fait écarter
> le dossier **avant même que le fond soit lu**. C'est le point le plus coûteux
> du document, et il ne coûte rien à corriger.

> **Remplacement proposé, qui ne retire rien au contenu :**
>
> ```
> Note d'évaluation scientifique — Planetary Symbiotic Cycle
> Auteur : Xavier Callens, SocrateAI Lab — OpenCycloInitiative
> Statut : note de travail, soumise dans le cadre de l'appel MOPGA
> Date : …
> ```

Supprimer partout « Verified Scientific Consensus », « officially endorses »,
« officially verify », « MOPGA validates » et « it is the official stance of
the PSC », et mettre à la place « la littérature indique », « nous retenons »
ou « cette note recommande ».

### 2.2 Productivité de la biomasse — donner les deux chiffres

« 50 to 100 tonnes of biomass per hectare per year », d'où « 90 to 180 tonnes
of CO₂/ha/yr ».

> **Rédaction proposée :** « 15 à 30 t/ha/an en bassin ouvert, 50 à 100 t/ha/an
> en projection de photobioréacteur optimisé », soit **30 à 60 t CO₂/ha/an en
> réel** — en donnant les deux chiffres et en disant lequel est une projection.

### 2.3 Référence 2 — copie pirate

La référence 2 est une copie de *Industrial Wastewater Reuse* hébergée sur
`dokumen.pub`.

> **À remplacer par la source primaire.** Citer une copie pirate dans un
> fichier public est une **ligne d'attaque gratuite** contre le reste du
> document.

### 2.4 Ammoniac de synthèse — la fourchette est plus solide que le meilleur cas

« Synthetic ammonia emits 1,2 kg of CO₂ per 1 kg of NH₃ ».

> **Rédaction proposée :** « 1,2 kg/kg pour les meilleures unités européennes,
> **1,6 à 2,9 kg/kg en moyenne mondiale** ». Retenir la meilleure valeur
> disponible pour l'intrant **le plus pénalisant** affaiblit l'argument ; la
> fourchette le renforce.

### 2.5 Capture aux amines — donner la base de calcul

« Amine-based capture … approximately 378 kWh per tonne ».

> **À préciser :** la régénération d'une amine classique demande environ
> **3,5 GJ/t de chaleur**, soit près de **970 kWh thermiques**, plus
> l'électricité. Dire si les 378 kWh sont un **équivalent électrique** ou une
> **installation optimisée**.

### 2.6 Rendement en carbone de la bio-huile

« Optimized processes officially retain approximately 70 % of the original
biomass carbon within this bio-oil ».

> **Rédaction proposée :** « **50 à 65 % du carbone** dans la fraction
> organique ». La pyrolyse rapide atteint bien 60 à 75 % de rendement liquide
> en masse, mais **une part importante de ce liquide est de l'eau**.

### 2.7 1,82 t CO₂e par tonne de bio-huile séquestrée (source : Charm Industrial)

Ce chiffre est **proche du plafond carbone** d'une tonne de bio-huile, ce qui
suppose des pertes quasi nulles, et la source est **le blog de l'opérateur**,
non une ACV revue.

> **À faire :** le créditer explicitement comme **donnée fournisseur**, et
> tempérer « undergoes rapid polymerization … solidifying » — le comportement
> géologique de la bio-huile injectée reste **mal caractérisé**.

### 2.8 Section 7 — deux monnaies différentes additionnées

La section 7 compte la fermentation des gaz sidérurgiques comme
« net-negative ». **C'en est une émission évitée, pas un retrait** : l'éthanol
est brûlé et le carbone revient.

> [!IMPORTANT]
> **Séparer explicitement les deux monnaies dans tout le document** — retraits
> d'un côté, émissions évitées de l'autre. Sans cela, l'agrégat de
> **10 GtCO₂/an additionne des unités qui ne s'additionnent pas**, et c'est le
> chiffre que retiendra un lecteur pressé.

### 2.9 Desolenator — vérifier la fiche produit

« 15 to 20 cubic meters of ultra-pure water per day per standard modular
footprint » est **nettement au-dessus des performances publiées** du produit.

> **À faire :** vérifier la fiche technique, ou retirer le chiffre.

### 2.10 LanzaTech — donnée d'entreprise

« Up to 125 000 metric tons of CO₂ annually » par usine.

> **À faire :** créditer comme **donnée d'entreprise**, et classer sous
> **émissions évitées** (voir 2.8).

### 2.11 Section 8 — à ne pas toucher

> [!NOTE]
> **La section 8, sur la pénalité d'albédo, est la meilleure page du corpus.**
> Elle est correctement sourcée et traite un effet que la plupart des dossiers
> de capture du carbone ignorent entièrement. **La laisser exactement telle
> qu'elle est** — elle mérite seulement d'être mentionnée dans le résumé, où
> elle ne figure pas.

---

## 3. Réserve sur la publication de l'évaluation planétaire

> [!WARNING]
> Les affirmations planétaires de ce dépôt **viennent d'être retirées** dans la
> [PR #4](https://github.com/xaviercallens/OpenCycloInitiative/pull/4), sur la
> base de son propre simulateur corrigé, qui donne environ **0,3 ppm à
> l'horizon 2100 pour 50 millions de modules de 1 000 L**.
>
> Une évaluation planétaire publiée par-dessus **ou bien confirmera ces
> retraits, ou bien les contredira**. Si elle les contredit, le garde-fou
> `scripts/check_claims.py` fera échouer la compilation — et **ce sera le
> garde-fou qui fonctionne**, non un obstacle à contourner. Dans ce cas, c'est
> le texte qu'il faut corriger, pas le garde-fou.

---

## 4. Ce que ces notes ne couvrent pas

Ces notes portent sur ce qui a pu être vérifié par le calcul ou par
recoupement avec le code de ce dépôt. Elles **ne constituent pas une
vérification des deux documents sources**, qui n'ont pas pu être lus
directement : les points ci-dessus proviennent de la relecture faite côté
Drive et des recalculs faits ici. Lorsque les documents seront importés, il
restera à vérifier :

- les références que ces notes n'ont pas pu ouvrir ;
- les chiffres du Vortex-300 qui dépendent de la géométrie réelle de la cuve,
  laquelle n'existe encore nulle part dans `hardware/cad/` — voir la
  [PR #4](https://github.com/xaviercallens/OpenCycloInitiative/pull/4), qui
  signale que les fichiers STEP et STL du dépôt sont des souches de 206 à
  246 octets ;
- la cohérence entre le volume du Vortex-300 et les **quatre volumes de cuve**
  déjà incohérents dans le dépôt (1 000 L dans le profil industriel, 79 L dans
  la CAO, 304 L dans la configuration de vision, 19 L au banc).
