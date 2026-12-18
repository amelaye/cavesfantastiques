---
name: guide-photos-f12
description: Photos à la première personne des Caves friandises, des Paléocaves et des Caves patates, comme si un joueur appuyait sur F12 à un bel endroit - choisir le point de vue sur le plan de la cave, exporter la zone générée par le vrai moteur (scénario vue), puis la rendre en perspective avec la caméra headless (textures, lumière, brume, créatures). À utiliser pour toute « photo » ou « capture » d'une cave dans le guide.
---

# Photos F12

Le client Luanti ne prend une capture que sur la touche F12 (aucune API, pas de mode sans fenêtre). On rend donc
la vue nous-mêmes, à partir des blocs **réellement générés** par le moteur : même graine, mêmes mods, même lumière.

## Étapes
1. **Choisir l'endroit** sur le plan de la cave (`guide/images/<cave>-plan.png`, skill `guide-illustrations`) et dans
   les repères (`data/cavite/reperes.json`, `data/caverne/reperes.json`, `cavernes.json`) :
   - Caves friandises : le château (coffres `gingerbread_chest_treasure`), un village (coffres `_loot`, repères
     `gingerbread_man_spawn`), un lac de soda avec une bouteille géante (`bottle_cap`), un bosquet de regalisses ;
   - Paléocaves : le volcan vu depuis un rivage, un troupeau de tricératops, une ruine avec une peinture rupestre,
     les piliers et les boules d'ambre au plafond.
   Œil à **1,625 nœud** au-dessus du sol (hauteur des yeux d'un joueur), sur un sol solide, vers le sujet.
2. **Exporter la zone** autour de l'œil et du sujet (une boîte d'environ 200 × 110 × 200 suffit) :
   `.claude/sim/sim.sh run vue x1= y1= z1= x2= y2= z2= nom=<cave>-<lieu>`
   → `data/vue-<cave>-<lieu>/` : `vue.json` (dimensions, palette, créatures), `noeuds.bin`, `lumiere.bin`.
   Les créatures des Paléocaves sont celles du générateur. Pour les Caves friandises, la sonde peut poser les
   bonshommes en pain d'épices sur leurs repères, les poissons dans le soda et quelques oursons près des
   regalisses (`creatures=1`), là où le mod les fait naître quand un joueur arrive. Pour les Caves patates
   (`creatures=1`), la sonde appelle les fonctions d'apparition du mod sur ses marqueurs (Fun frites dans les
   chaumières, Germinators aux terriers et autels, Patatastrophes aux potagers et silos). Une seule zone couvre toute
   la cave relevée (`data/vue-patates/`) : les trois photos (hameau, arène, potager) y sont cadrées.
3. **Textures** : `python3 .claude/outils/vue.py atlas data/vue-<cave>-<lieu>` (atlas des blocs et maillages des
   créatures, composés avec les vraies textures).
4. **Rendu** : `node .claude/outils/camera.mjs data/vue-<cave>-<lieu> --oeil x,y,z --regard x,y,z
   [--fov 72] [--taille 1280x720] [--hud] --sortie guide/images/<cave>-<lieu>.png`
   Valeurs de Luanti : champ de vision 72°, portée 190 nœuds, lumière douce (smooth lighting) avec occlusion
   ambiante. Paléocaves : brume `rgb(64,86,52)` (vert sombre) qui commence à la moitié de la portée, saturation 1,1 (comme
   `src/ambience.lua`). Caves friandises : ciel par défaut de Luanti sous terre. Caves patates : brume dorée `#e9d89a` à 75 % de la
   portée, ciel uni de la même couleur, saturation 1,1 (`Cavepatate/src/ambience.lua`). `--hud` ajoute la barre d'objets,
   les cœurs et le réticule, comme une vraie capture F12.

## Leçons des premiers cadrages
- `vue.py cadrer` lit le sol sur le plan vu de dessus : sur un château, le « sol » est le haut de la tour. Viser
  plus bas (`--hauteur` négative) ou donner le regard à la main.
- L'œil peut tomber dans une cime d'arbre : la caméra prévient quand l'objectif touche un bloc à moins de 1,5 nœud.
  Décaler l'œil, ou le monter de quelques nœuds (un joueur en vol créatif).
- L'œil et le sujet doivent être dans la zone exportée ; hors zone, la caméra ne voit que la brume.
- Une vue réussie : le sujet au tiers ou au centre, un premier plan (plantes, créatures), la voûte ou la brume au fond.
  Exemples gardés dans `guide/images/photos.json` (château, lac de soda, volcan, ruine).

## Règles
- Regarder chaque image rendue avant de la garder : sujet visible, pas de mur collé à l'objectif, horizon droit.
- Légende **dans le personnage** (ce que l'explorateur voit : « Le château de pain d'épices, vu d'en haut depuis le
  sud. »), sans rien de technique. La provenance (rendu headless, graine, créatures posées par la sonde) va dans le
  champ `provenance` de `guide/images/photos.json`, jamais dans le livre.
- Garder dans `guide/images/photos.json` l'œil, le regard et la commande de chaque photo, pour pouvoir la refaire
  après une modification des mods.
