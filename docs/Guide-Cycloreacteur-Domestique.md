# Guide Complet de Réalisation d'un Cycloréacteur Domestique : Capture de CO₂ et Valorisation en Biomasse

> **Relu et corrigé par Claude le 27 décembre 2026, à la demande de Xavier
> Callens.** Le contenu technique de la version d'origine est conservé ;
> quatre sections de sécurité ont été ajoutées (§4.0 électricité, §3.4 gaz et
> pression, §6.4.0 contrôle avant consommation) et neuf passages corrigés. Le
> détail des modifications figure en fin de document, sous « Provenance et
> corrections ».

> [!CAUTION]
> **Trois sections de ce guide ne sont pas optionnelles.**
>
> - **§4.0 — Sécurité électrique.** Un cycloréacteur, c'est de l'eau salée et
>   alcaline, donc conductrice, à côté de l'électricité.
> - **§3.4 — Gaz et pression.** Le CO₂ est inodore, plus lourd que l'air, et
>   s'accumule dans les points bas d'un garage fermé.
> - **§6.4.0 — Contrôle avant consommation.** Une culture ouverte peut être
>   envahie par d'autres cyanobactéries. Aucune récolte ne se consomme sans un
>   passage au microscope.
>
> Si vous ne lisez que trois choses avant de commencer, lisez celles-là.

---

## 1. Fondements et Vision : le Cycle Planétaire Symbiotique (PSC)

Le cycloréacteur est un dispositif d'expérimentation : il capte du carbone
atmosphérique et le convertit en biomasse par médiation biologique, au lieu de
puiser dans le carbone fossile. C'est l'idée du Cycle Planétaire Symbiotique
(PSC) : transformer un déchet gazeux en ressource tangible.

> [!NOTE]
> **À l'échelle d'un garage, la contribution climatique est négligeable, et il
> faut le dire d'emblée.** Les simulations de ce dépôt
> ([`physics/cyclo_earth/`](../physics/cyclo_earth/)) donnent l'ordre de
> grandeur : 50 millions de modules de 1 000 L retireraient environ **0,3 ppm
> de CO₂ à l'horizon 2100**, soit moins de 0,01 °C. L'intérêt de ce montage est
> pédagogique, alimentaire et expérimental — produire sa propre biomasse,
> comprendre la physiologie d'une culture, instrumenter une boucle de
> régulation. Ce n'est pas un instrument de séquestration à l'échelle
> planétaire, et aucun chiffre de ce guide ne doit être lu comme tel.

L'avantage des micro-algues, et de la spiruline (*Arthrospira platensis*) en
particulier, face aux cultures terrestres et à l'élevage est réel : croissance
rapide, teneur en protéines élevée (jusqu'à 70 % de la matière sèche), aucune
terre arable requise, et une empreinte en eau par kilogramme de protéines sans
commune mesure avec celle de la viande bovine.

> [!NOTE]
> **Les deux chiffres de comparaison de la version d'origine ont été retirés
> plutôt que corrigés.** Elle avançait « jusqu'à 500 fois plus de protéines que
> l'élevage bovin » et « 2 500 litres contre 13 500 litres par kg de
> protéines ». Le premier n'a pas de source ; le second **sous-estime** l'écart,
> l'empreinte en eau de la protéine bovine étant d'un ordre de grandeur
> au-dessus. N'ayant pas de source vérifiable sous la main, ce guide énonce la
> comparaison sans chiffre : un chiffre faux, même favorable à la thèse, coûte
> plus cher qu'un chiffre absent. Si vous publiez une version chiffrée, citez
> l'étude.

---

## 2. Principes Physiques et Biologiques de la Transformation

Le cycloréacteur imite l'environnement des lacs volcaniques alcalins. Par
photosynthèse, la biomasse convertit la lumière, le CO₂ et les minéraux en une
matrice riche en phycocyanine, en protéines et en fer.

### Paramètres de culture

| Paramètre | Valeur | Notes |
|---|---|---|
| **Température** | 30–35 °C | Croissance maximale. Sous 18 °C, hibernation. Au-dessus de 42 °C, mort thermique. |
| **pH** | 9,5–10,5 | C'est l'alcalinité qui protège des contaminants — voir §6.4.0. |
| **Luminosité** | 12–16 h/jour | Attention à la photo-inhibition, ci-dessous. |
| **Agitation** | **Douce et continue** | Voir ci-dessous : la version d'origine indiquait 15 min/heure. |

**pH au-delà de 11.** La croissance s'arrête. Une **odeur d'œuf pourri est un
signal différent** : elle signe une couche anaérobie au fond du vaisseau, et se
corrige par l'agitation et le nettoyage du fond, pas par le pH. *(La version
d'origine attribuait cette odeur au pH 11 lui-même ; le mécanisme est le
dégagement d'H₂S par le sédiment anaérobie.)*

**Agitation.** La spiruline sédimente en quelques minutes. **45 minutes
d'immobilité par heure, c'est précisément ce qui crée la couche anaérobie**
décrite ci-dessus. Visez une agitation douce continue ; à défaut, 15 min toutes
les 15 min. Le critère n'est pas la minuterie, c'est qu'il n'y ait **jamais de
dépôt visible au fond**.

**Photo-inhibition** (et non « photolyse », et sans rapport avec le froid) :
au-delà d'environ 200 µmol/m²/s sur une culture encore peu dense, l'excès de
photons endommage le photosystème II. D'où l'ombrage à 30 % à l'ensemencement
(§6, semaine 1).

### Dynamique du CO₂

Le bicarbonate de sodium sert à la fois de tampon pH et de réserve de carbone.
Le bullage de CO₂ gazeux nourrit les algues tout en faisant redescendre le pH
lorsque l'activité photosynthétique l'a rendu trop alcalin.

---

## 3. Matériels et Inventaire DIY

### 3.1 Géométrie du vaisseau

Bouteilles PET (2 L) ou tubes acryliques, **à fond tronconique ou arrondi**.
Les angles droits créent des zones mortes où l'algue sédimente et pourrit.
Disposition verticale modulaire sur châssis en bois ou étagère métallique.

### 3.2 Système de distribution de gaz

Pompe d'aquarium (débit minimum 1 000 L/h pour 500 L de culture), tubulure
silicone, clapet anti-retour. Collecteur : un manifold d'arrosage donne une
distribution uniforme vers chaque réacteur, via des pierres de diffusion fines.

### 3.3 Électronique de monitoring open-source

Arduino Nano ou Raspberry Pi ; thermomètre DS18B20 étanche, capteur de
luminosité BH1750, sonde pH analogique avec carte d'interface.

### 3.4 Gaz et pression ⚠️

> [!WARNING]
> **Le CO₂ est inodore et plus lourd que l'air.** Il s'accumule au sol et dans
> les points bas, et un garage fermé est exactement le mauvais volume. Une
> ventilation **basse** vaut mieux qu'une ventilation haute.

**Le CO₂ en bouteille.** Détendeur à deux manomètres. Bouteille **debout et
sanglée à un point fixe, jamais couchée**. Clapet anti-retour entre
l'électrovanne et le réacteur, sinon le milieu alcalin remonte dans la vanne et
la bloque. **Un détecteur de CO₂ dans la pièce, avec alarme sonore à 5 000 ppm.**

**L'électrovanne peut rester ouverte sur panne, et c'est le mode de défaillance
le plus courant** — bobine collée, microcontrôleur figé, coupure de courant
pendant l'ouverture. Trois parades, **cumulatives** :

1. Un **limiteur de débit mécanique** en amont, dimensionné pour que l'ouverture
   permanente reste tolérable.
2. Une **minuterie matérielle indépendante** qui coupe l'alimentation de la
   vanne au-delà d'une durée d'injection donnée.
3. **La fermeture du robinet de bouteille quand personne n'est là.**

**La pression dans les réacteurs.** Un **évent permanent et non obturable** sur
chaque vaisseau, percé au-dessus du niveau haut du liquide. **Le tube de sortie
n'est pas un évent** : il se bouche par le biofilm — précisément ce que la
semaine 3 (§6) demande de nettoyer tous les mois.

**Pression de service nulle par conception.** Une bouteille PET de 2 L neuve
est conçue pour la pression ; une bouteille vieillie, percée, collée à la
cyanoacrylate et exposée aux UV pendant six mois ne l'est plus. Le montage ne
doit **jamais pouvoir monter en pression, même si tous les tubes sont pincés en
même temps**.

**Sur tube acrylique, pas de collage cyanoacrylate** : il provoque un faïençage
sous contrainte qui fissure des semaines plus tard, sans prévenir. Joints
toriques, presse-étoupes ou silicone neutre. La colle à chaud aux passages de
tubes vieillit mal à 31 °C en atmosphère humide : prévoyez-la comme un
consommable.

---

## 4. Guide de construction pas-à-pas

### 4.0 Sécurité électrique ⚠️

> [!WARNING]
> **Un cycloréacteur, c'est de l'eau salée et alcaline, donc conductrice, à
> côté de l'électricité. Les règles ci-dessous ne sont pas optionnelles.**

- **Différentiel 30 mA pour tout le montage.** Un bloc différentiel mobile
  coûte une vingtaine d'euros si le tableau du garage n'en a pas.
- **Rien en 230 V dans ou sur l'eau.** Pompes, éclairage immergé, chauffage,
  sondes : en très basse tension, 12 ou 24 V, bloc d'alimentation **hors zone
  d'éclaboussure**.
- **Boucle d'égouttement sur chaque câble.** Connecteurs au-dessus du niveau
  d'eau, bandes LED **IP65 au minimum**, aucune soudure ni domino sous le
  niveau haut de la cuve.
- **Pas de multiprise au sol sous la cuve**, pas de rallonge enroulée derrière
  le châssis : une fuite de 300 L trouve toujours le point bas.
- **Chauffage piloté par un thermostat indépendant du microcontrôleur**, avec
  un **thermofusible en série**. Un verrou logiciel n'est pas un organe de
  sécurité, et un chauffage d'aquarium sorti de l'eau sous tension éclate.
- **Interrupteur général accessible sans se pencher au-dessus de la cuve.**
  Coupure avant toute manipulation, y compris pour rincer une sonde.
- **La sonde pH n'est pas une mise à la terre.** Si elle est la seule liaison
  entre le liquide et le montage, un défaut d'isolement passe par elle — et par
  la main.
- **Bac de rétention, ou sol en pente vers une évacuation, sous l'ensemble du
  râtelier.**

### Étape 1 — Préparation et stérilisation

Nettoyez les contenants à l'eau de Javel diluée, **puis rincez trois fois à
l'eau claire, neutralisez avec 1 g/L de thiosulfate de sodium, rincez encore,
et laissez sécher 24 h à l'air avant ensemencement.**

> Un résidu d'hypochlorite tue l'inoculum, et l'échec est alors mis sur le
> compte d'autre chose. La version d'origine ne donnait aucune consigne de
> rinçage.

**Note critique sur l'eau.** Si vous utilisez de l'eau du robinet, laissez-la
dégazer et s'agiter **12 à 24 heures** avant l'ensemencement, afin que le chlore
s'évapore et que le calcaire précipite.

### Étape 2 — Assemblage du manifold

Raccordez la pompe au manifold, assurez l'étanchéité des filetages au ruban
Téflon, placez les pierres de diffusion au fond des vaisseaux.

### Étape 3 — Éclairage et étanchéité

Bandes LED horticoles (450 nm bleu / 660 nm rouge) ou exposition au sud. Percez
les bouchons pour le passage des tubes et scellez au pistolet à colle ou à la
cyanoacrylate — **sauf sur acrylique, voir §3.4**. Un léger chanfreinage des
entrées de tubes est recommandé. **N'oubliez pas l'évent de §3.4 : il se perce
à cette étape, pas après.**

---

## 5. Préparation du milieu : protocole Zarrouk et low-tech

### Formulation minérale, méthode A-B-C-D

Mélangez A, B et D séparément dans de l'eau distillée ou stérilisée **avant**
d'ajouter le composant C, pour éviter la précipitation.

| | Composant | Dose |
|---|---|---|
| **A** | Phosphate de potassium K₂HPO₄ | 500 mg/L (dissoudre à part) |
| **B** | Sulfate de fer FeSO₄ | 10 mg/L (dissoudre à part) |
| **C** | Bicarbonate de soude NaHCO₃ | 8 à 16 g/L |
| **D** | Nitrate de potassium | 2,5 g/L |
| | Sulfate de potassium | 1 g/L |
| | Sel marin | 1 g/L |
| | Sulfate de magnésium | 0,2 g/L |

### Option low-tech (protocole Gilles Planchon)

**Fer.** Sulfate de fer heptahydraté **de qualité alimentaire**, 10 mg/L, ou
chélate de fer EDTA horticole à la même dose. Quelques euros le sachet, et la
composition est connue.

> La version d'origine proposait un « jus de clous rouillés » — 100 g de clous
> en fer dans du vinaigre et du jus de citron, dix jours de macération. **La
> composition des clous est inconnue** : zinc de galvanisation, plomb, cuivre,
> cadmium selon la provenance. Le protocole dissout tout cela et le verse dans
> une culture alimentaire. Le sachet de sulfate de fer coûte moins cher que
> l'analyse qui vous dirait ce qu'il y avait dans les clous.

**Azote et phosphore par l'urine — réservé aux cultures non alimentaires.**
10 ml/L, avec du vinaigre pour stabiliser l'ammoniac. À réserver à la
démonstration, à la biomasse pour compost ou pour méthanisation. **Une culture
nourrie à l'urine ne se consomme pas** : l'urine n'est stérile ni à l'émission
ni après stockage, et elle véhicule les résidus médicamenteux de qui l'a
produite.

---

## 6. Roadmap d'expérimentation sur 1 mois

### Semaine 1 — Inoculation

Introduisez la souche mère. **Ombragez à 30 %** pour éviter le choc lumineux
(photo-inhibition, §2). Surveillez le pH : s'il chute, la culture brunit ; s'il
dépasse 10,5, injectez du CO₂.

### Semaine 2 — Croissance et mesures

Spirumètre (disque de Secchi) :

| Secchi | Signification |
|---|---|
| 4 cm | Concentration minimale — **ne pas récolter** |
| 2 cm | Concentration maximale — phase de récolte atteinte |

### Semaine 3 — Maintenance préventive

Nettoyez mensuellement les parois inférieures pour éviter les biofilms. **Ce
nettoyage conditionne aussi l'évent de §3.4.**

### Semaine 4 — Récolte

#### 6.4.0 Contrôle avant consommation ⚠️

> [!WARNING]
> **Une culture ouverte peut être envahie par d'autres cyanobactéries.**
> *Microcystis* produit des **microcystines**, hépatotoxiques, que **ni la
> cuisson, ni le séchage, ni la congélation ne détruisent**, et qui **n'ont ni
> goût ni odeur**. Aucune récolte ne se consomme sans un passage au microscope.

**Contrôle au microscope à chaque récolte.** Un microscope d'occasion à 400×
suffit ; une goutte sur lame, sans coloration.

**Ce que vous devez voir :** des filaments hélicoïdaux de 200 à 500 µm,
mobiles, régulièrement enroulés, qui occupent nettement le champ.

**Ce qui doit faire jeter le lot :**

- des cellules sphériques isolées ou en amas gélatineux ;
- une population de petites cellules immobiles qui prend le dessus ;
- des filaments droits et non enroulés en majorité ;
- des protozoaires qui broutent les filaments.

**Signes macroscopiques d'alerte :** virage vers un vert-bleu trouble ou vers
le brun, mousse persistante, odeur de moisi ou de vase, film huileux. **En cas
de doute, on ne goûte pas pour vérifier.**

**Trois règles de conduite :**

1. **Maintenir le pH au-dessus de 9,5 et le bicarbonate au-dessus de 8 g/L.**
   C'est l'alcalinité, et non un filtre, qui empêche les contaminants de
   s'installer. **Une culture descendue sous pH 9 pendant plusieurs jours est
   une culture dont on ne mange pas la récolte.**
2. **Ne jamais consommer une culture nourrie à l'urine ou au fer de
   récupération** (§5).
3. **Séchage sous 60 °C, à l'abri de la lumière.** Pâte fraîche consommée sous
   48 h au réfrigérateur.

> Pour une consommation régulière, un **kit ELISA des microcystines une fois par
> trimestre** est le seul contrôle réellement concluant. Le microscope écarte
> les contaminations visibles ; **il ne mesure pas la toxine.**

#### Récolte proprement dite

Filtrez sur une maille de 30–50 microns. En low-tech, un tissu de type *Poonam
Saree* est une alternative efficace. Pressez la biomasse jusqu'à obtenir une
pâte ferme. Compensez immédiatement avec **200 ml de milieu nutritif pour 100 g
de biomasse fraîche récoltée**.

---

## 7. Automatisation et IA

**Logique de contrôle :** SI pH > 9,5 ALORS ouvrir électrovanne_CO₂.

> [!IMPORTANT]
> Cette logique est la **consigne de procédé**, pas la sécurité. Les trois
> parades de §3.4 — limiteur de débit, minuterie matérielle, robinet de
> bouteille — restent nécessaires quelle que soit la qualité du code. Le
> logiciel de ce dépôt applique la même séparation : voir
> [`software/opencyclo_os/`](../software/opencyclo_os/), où les verrouillages
> sont distincts du régulateur PID.

**Edge computing :** carte NVIDIA Jetson Nano avec caméra et OpenCV pour
analyser la saturation du vert (densité cellulaire) et prédire les pics de
croissance.

**Matériel recommandé :** DS18B20 pour la régulation thermique, BH1750 pour
ajuster l'intensité des LED selon l'ensoleillement naturel.

---

## 8. Conclusion et valorisation

**Valorisation nutritionnelle :** consommation fraîche, ou *Spiro-papad*
(galettes séchées) — **après le contrôle de §6.4.0, sans exception**.

> La version d'origine proposait aussi un « Spiro-gel », mélange de poudre et de
> gelée de pétrole pour applications cutanées ou pharmaceutiques. **Retiré** :
> ni stérilité, ni qualité pharmaceutique, ni conservateur. Un gel aqueux non
> conservé appliqué sur la peau est un milieu de culture.

**Biocarburant : non, pas avec de la spiruline.** Elle contient 6 à 8 % de
lipides, dans des cellules qui ne se pressent pas. La voie du biodiesel algal
vise des souches oléagineuses à 20–50 %, comme *Nannochloropsis*, avec une
extraction au solvant — hors de portée d'un montage domestique.

**Ce que ce montage produit réellement :** de la biomasse alimentaire, une
boucle de régulation que l'on peut instrumenter et comprendre, et des données
exploitables. C'est déjà beaucoup pour un garage. Ce n'est pas une unité de
séquestration carbone, et §1 dit pourquoi.

---

## Provenance et corrections

Ce guide est l'import d'un document de travail externe, **corrigé à
l'import**. Quatre sections ont été ajoutées et neuf passages remplacés.

### Sections ajoutées

| Section | Pourquoi elle manquait |
|---|---|
| **§4.0 Sécurité électrique** | Aucune consigne électrique dans la version d'origine, pour un montage mêlant 230 V et plusieurs centaines de litres d'eau conductrice |
| **§3.4 Gaz et pression** | Ni détection de CO₂, ni évent, ni parade à l'électrovanne bloquée ouverte |
| **§6.4.0 Contrôle avant consommation** | Aucun contrôle microscopique avant de manger une culture ouverte |
| **§7 encadré** | La logique de régulation y était présentée comme tenant lieu de sécurité |

### Passages remplacés

| # | Version d'origine | Raison |
|---|---|---|
| 1 | « Jus de clous rouillés » | Composition inconnue (zinc, plomb, cuivre, cadmium), dissoute dans une culture alimentaire |
| 2 | « Urine saine (bio) : 10 ml/L » | Pathogènes et résidus médicamenteux ; l'option est conservée, réservée au non-alimentaire |
| 3 | « Nettoyez à l'eau de Javel diluée » | Aucun rinçage : le résidu tue l'inoculum |
| 4 | « À pH 11 … odeur d'œuf pourri » | Mauvais mécanisme : l'H₂S vient du sédiment anaérobie |
| 5 | « Agitation : 15 min/heure » | La spiruline sédimente en minutes ; 45 min d'immobilité créent la couche anaérobie de la ligne précédente |
| 6 | « Photolyse … si le milieu est trop froid » | C'est la photo-inhibition, et elle ne dépend pas du froid |
| 7 | « Spiro-gel » (gelée de pétrole) | Ni stérilité ni conservateur — retiré |
| 8 | « L'huile algale … convertie en biodiesel » | 6–8 % de lipides ; le biodiesel algal vise des souches oléagineuses |
| 9 | « 500 fois plus de protéines », « 2 500 contre 13 500 L » | Sans source, et le second sous-estime l'écart — chiffres retirés plutôt que devinés |

### Une incohérence laissée telle quelle

§3.2 dimensionne la pompe pour **500 L de culture** tandis que §3.1 décrit des
**bouteilles de 2 L**. Les deux viennent de la version d'origine. Le
dimensionnement de la pompe dépend du volume total du râtelier, pas de celui
d'un vaisseau, mais le guide ne dit nulle part combien de vaisseaux il
suppose : à préciser par qui le mettra en œuvre.
