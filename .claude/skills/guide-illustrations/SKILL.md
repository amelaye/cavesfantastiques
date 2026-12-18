---
name: guide-illustrations
description: Fabriquer les images du carnet des Caves friandises, des Paléocaves et des Caves patates à partir du vrai jeu - icônes de tous les blocs et objets (cubes isométriques), portraits 3D des créatures (modèles B3D), coupes verticales et plans vus de dessus des caves générées, dessins et peintures rupestres des mods. À utiliser pour toute image du guide sauf les photos F12 (skill guide-photos-f12).
---

# Illustrations du carnet

Outils Python purs (pas de PIL sur la machine) dans `.claude/outils/`. Toutes les images vont dans `guide/images/`.
Elles restent en **vraies couleurs** : l'aspect carnet (papier, ruban adhésif, légère teinte sépia) est fait en
CSS par le carnet, jamais en abîmant les PNG.

| Image | Commande | Sortie |
|---|---|---|
| Icônes de tous les objets du jeu (blocs en cube isométrique, objets à plat) | `python3 .claude/outils/textures.py icones` | `guide/images/icones/<mod>__<nom>.png`, `icones.json` |
| Portraits 3D des créatures | `python3 .claude/outils/modele.py portraits` | `guide/images/creatures/<mod>__<nom>.png`, `portraits.json` |
| Coupe verticale d'une cave | `python3 .claude/outils/photo.py coupe data/cavite/coupe_z.json guide/images/caves-friandises-coupe.png --echelle 3 --recadrer --air "#fbeef2"` | PNG |
| Plan du sol vu de dessus | `python3 .claude/outils/photo.py carte data/caverne/carte.json guide/images/paleocaves-plan.png --echelle 3` | PNG |
| Une texture composée, agrandie | `python3 .claude/outils/textures.py voir "a.png^[colorize:#ff0000:80" sortie.png` | PNG |

Prérequis : `data/inventaire/` (icônes, portraits), `data/creatures/` (portraits), `data/cavite/` et
`data/caverne/`, `data/patates/` (coupes et plans). Couleur de l'air des coupes : Caves friandises `#fbeef2`,
Caves patates `#f4ebc8` (avec `--pleine-lumiere 12` : leur lumière invisible en grille laisse l'air à 12 ou 13),
Paléocaves `#d3e6c8`
(la brume verte du mod).

## Ce que montrent les images
- Plan des Caves friandises : sol de glaçage rose, lacs de soda violet, château (grand carré), maisons de pain
  d'épices, sucettes, bouteilles géantes. Plan des Paléocaves : volcan, lac de lave et coulées d'obsidienne, mers,
  piliers (cercles clairs), squelettes et ruines.
- Portraits : rendu des vrais modèles B3D avec leur texture, pose de repos (les rotations de repos des os des
  exports Blender de PaleoTest sont gérées). Le Rond de gelée est un modèle OBJ, non rendu : utiliser l'icône de son
  bonbon (`friandises__jelly_ring_candy.png`).
- Dessins de PaleoTest (planches de son « field guide ») : `.deps/mods/paleotest/textures/paleotest_<espèce>_fg_male.png`.
- Peintures rupestres des Paléocaves : textures `paleocave_cave_painting_<espèce>.png` (tyrannosaure, tricératops,
  brachiosaure, mosasaure).

## Légendes
Toujours dire d'où vient l'image : « coupe relevée dans un monde généré (graine 42), x de ... à ... » (les outils
l'affichent à chaque rendu). Ne jamais présenter une coupe ou un plan comme une capture d'écran du jeu.
