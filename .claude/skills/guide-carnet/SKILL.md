---
name: guide-carnet
description: Écrire et fabriquer le carnet de voyage en jeu (mod cavesfantastiques) des Caves friandises, des Paléocaves et des Caves patates - plan imposé (présentation et photos F12, structures, créatures avec apprivoisement, reproduction et butin, blocs et recettes dessinées), textes bilingues guide/textes/<cave>.fr.md et .en.md, génération du livre par .claude/outils/livre.py, test dans le moteur (sim.sh run carnet), aperçu des doubles pages, monde de jeu. À utiliser pour rédiger, mettre en page, tester ou livrer le carnet.
---

# Le carnet de voyage en jeu

Livrable : **le mod `cavesfantastiques`** (racine du projet). Un livre en double page (formspec) qu'on ouvre par le
**bouton de Unified Inventory**, l'objet **Carnet de voyage** (`cavesfantastiques:carnet`, recette : livre + charbon)
ou `/carnet`. Chaque joueur le lit dans la langue de son client (FR si `fr…`, EN sinon) ; `/carnet fr|en` force.
Noms exacts et identiques dans les deux langues : **« Caves friandises »**, **« Paléocaves »**, **« Caves patates »**.

## Plan imposé, pour chaque cave (un chapitre, avec son onglet)
1. **Présentation** (texte + fiche de terrain : profondeur, nombre sur la carte, commande) et **photos F12**, puis
   coupe et plan (skills `guide-photos-f12`, `guide-illustrations`).
2. **Structures** : une entrée par structure ; puis une page par sorte de coffre avec le butin mesuré.
3. **Créatures** : une planche de vignettes cliquables, puis une page par créature : polaroïd, PV, dégâts, milieu,
   description, **apprivoiser**, **reproduction**, **butin** (règles lues dans le code, chiffres mesurés).
4. **Blocs** (icônes du jeu, nom, PV si ça se mange, lumière, formes) et **recettes** en croquis : grille 3×3 au
   crayon, vraies icônes dans les cases, flèche, résultat entouré, quantité ; petit four pour la cuisson.
Blocs et objets : **uniquement** ceux de `friandises`, `paleocave` et `cavepatate` (pas les œufs d'apparition).
Rien n'est décrit des autres mods, Farming compris : ni teintures, ni munition, transformation ou usage de leurs
objets (ils restent possibles comme ingrédient, nourriture qui apprivoise ou butin).
Caves patates : entre les blocs et les recettes, une section **Machines et outils** (`## machines` dans les textes,
une sous-section `### cavepatate:<objet>` par machine ou outil, avec **Comment** et **Pourquoi**) ; `livre.py` y
dessine ce qu'on donne à chaque machine et ce qu'elle rend (fiche `machines`), et les munitions du canon.

## Textes : `guide/textes/<cave>.fr.md` et `guide/textes/<cave>.en.md`
Deux fichiers par cave, mêmes sections et sous-sections dans le même ordre, mêmes faits :
```
## presentation
Paragraphes... (« > note » = note de marge au stylo bleu, **gras**, *italique*, `commande`)
## structures
### Château de pain d'épices
Texte...
## creatures
Intro de la section.
### friandises:gummy_bear
Mœurs de la créature (les règles d'apprivoisement et le butin sont ajoutés depuis la fiche).
## blocs
Intro de la planche des blocs.
## recettes
Intro des recettes.
```
Ton : carnet d'explorateur à la première personne, phrases courtes et précises, un brin d'humour ; noms d'objets du
jeu dans la langue du texte (`nom_fr`, `nom_en` des fiches). Aucune mécanique inventée (skill `guide-donnees`).
**Le carnet reste dans le roleplay** : c'est un objet du jeu écrit par un explorateur. Dans le livre, jamais de
commande (`/candycave`, `/paleocave`, `/teleport`), de privilège, de nom de mod ou de réglage (Mobs Redo, More
Blocks, Farming Redo, PaleoTest, Everness...), de moteur ou de version (Luanti 5.18), de graine, de « headless »,
de « sonde » ni de « mesuré en simulation » : on écrit « blocs » (pas « nœuds »), « Essai : ... », « Sur 500
coffres fouillés ». La provenance technique reste hors du livre (`photos.json`, `data/*/meta.json`, README).
Contrôle après génération :
`grep -i -E "/candycave|/paleocave|/cavepatate|teleport|luanti|graine|headless|sonde|mesur|measured|mobs redo|more blocks|farming redo|minetest|everness|réglage|nœud" src/donnees.lua`
(seuls des identifiants d'objets ou des noms d'objets du jeu, comme « Graines de cycas », peuvent rester).
Longueur : une structure ou une créature tient en 2 à 5 lignes ; au-delà le texte défile dans sa zone.

## Fabriquer, tester, regarder
1. `python3 .claude/outils/livre.py` : rend par Chrome les titres manuscrits (Caveat Brush, Reenie Beanie), le décor
   (carnet ouvert, onglets, croquis), les photos scotchées et les polaroïds (`textures/cavesfantastiques_*`), puis
   écrit `src/donnees.lua`. Les rendus sont en cache (`$TMPDIR/cavesfantastiques_livre/cache`) : 25 s si rien ne
   change d'aspect. Le hook `carnet_auto.sh` le lance après chaque modification de `guide/textes/`.
2. `.claude/sim/sim.sh run carnet` : le vrai moteur construit chaque double page en FR et en EN, vérifie les
   textures et les objets cités, le bouton de Unified Inventory, l'objet, la recette, `/carnet`.
3. `python3 .claude/outils/apercu.py data/carnet/fs_fr_NN.txt sortie.png` : redessine une double page (positions du
   formspec, polices du navigateur) ; **la regarder** avant de livrer (chevauchements, textes coupés, blancs).
4. `.claude/sim/sim.sh world --new` : monde créatif `cavesfantastiques_dev` avec tous les mods ; l'utilisatrice
   l'ouvre dans Luanti et clique sur le carnet dans l'inventaire (`--launch` ouvre Luanti, seulement si elle le demande).

## Mise en page (src/livre.lua)
formspec_version 6, livre 20 × 12,5 sous une rangée d'onglets alignés à droite ; pages : gauche x 1,55 → 9,45,
droite x 10,55 → 19,0, hauteur 10,35. Types de page : couverture, sommaire (cliquable), texte (+ fiche, + vignettes),
photos, structures, coffre (15 objets par page), creature, blocs (11 sous le titre, puis 15 par page), recettes
(4 sous le titre, puis 5 par page), blanc, fin. **Toutes les pages sont en une seule colonne** : en deux colonnes, les
noms longs chevauchaient la colonne voisine en jeu (police plus grosse que dans l'aperçu). Un chapitre dont le mod
n'est pas installé disparaît. Pas de symboles hors police du jeu (♥ ☀ ⚔ ↳) : des mots.
