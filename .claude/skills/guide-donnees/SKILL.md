---
name: guide-donnees
description: Rassembler les faits du guide des Caves friandises, des Paléocaves et des Caves patates - fiches guide/donnees/<cave>.json produites par .claude/outils/donnees.py à partir des relevés du simulateur et du code des mods (créatures, apprivoisement, reproduction, butins, coffres, blocs, recettes en grilles, géographie, structures observées). À utiliser avant d'écrire ou de vérifier une ligne du carnet.
---

# Les faits du guide

Règle d'or : **chaque chiffre et chaque mécanique du carnet vient d'une fiche, d'un relevé de `data/`, ou d'une
ligne de code citée (`fichier:ligne`)**. On distingue toujours « mesuré en simulation » et « lu dans le code ».
Rien ne s'invente : une information introuvable est signalée comme telle.

## Produire les fiches
1. Relevés à jour (skill `luanti-headless`) : `sim.sh dump`, `run nourriture`, `run creatures`, `run butins`,
   `run cavite mode=complete axe=xz`, `run caverne demi=140 axe=xz` ; Caves patates : `run patates mode=complete
   axe=xz`, et leurs créatures et coffres à part (`data/creatures-patates/`, `data/butins-patates/`, voir
   `maj_carnet.sh`). `donnees.py` lit tous les `data/creatures*/` et `data/butins*/`.
2. Icônes et portraits (skill `guide-illustrations`) : `textures.py icones`, `modele.py portraits`.
3. `python3 .claude/outils/donnees.py` → `guide/donnees/caves-friandises.json`, `paleocaves.json` et
   `caves-patates.json`.

À refaire après toute modification d'un mod (le hook de démarrage signale les relevés plus vieux que le code).

## Contenu d'une fiche
| Clé | Contenu | Origine |
|---|---|---|
| `releve` | date, moteur, graine, révisions des mods | `data/<relevé>/meta.json` |
| `geographie` | nombre de caves sur la carte, profondeurs, tailles, coordonnées, cave relevée, commande pour la trouver | scénarios `cavite` / `caverne` |
| `observe` | repères comptés dans la cave relevée (coffres, sundrops, ambersols...), nœuds les plus présents | `reperes.json`, `noeuds.json` |
| `creatures[]` | nom FR/EN, PV, dégâts, passif, aliments, **règles** (repas pour apprivoiser, petits seulement, empreinte, naissance œuf/vivante, capture au filet/lasso), apprivoisement **mesuré**, comportement mesuré, butin, portrait, dessin, milieu d'apparition | `entites.json`, `creatures.json`, code des mods |
| `coffres` | par sorte de coffre : coffres tirés, piles moyennes, objets (% présence, min-max) | `butins.json` |
| `blocs[]`, `objets[]` | nom FR/EN, catégorie, icône, lumière, PV si mangé, nombre observé, formes (scie circulaire) | `objets.json`, `nourriture.json` |
| `recettes[]` | type (forme, sans forme, cuisson), grille 3×3 de références `{name, nom_fr, icone}`, sortie | `recettes.json`, `cuisson.json` |

## Où vérifier dans le code (lecture seule)
- Caves friandises : `../Friandises/README.md`, `mobs.lua` (`mobs:feed_tame(self, clicker, repas, reproduction,
  apprivoisement)`, `capture_mob`, butins), `chests.lua` (tables COMMON et RICH), `food.lua`, `mapgen.lua`,
  `structures.lua`.
- Paléocaves : `../Prehistocave/README.md`, `src/spawning.lua` (milieux, poids, groupes), `src/structures.lua`
  (ruines, coffres LOOT), `src/ambience.lua` (brume).
- Caves patates : `../Cavepatate/README.md`, `src/cave.lua` (une cave par cellule de 10 000, hameaux, arène),
  `src/structures.lua` et `src/hamlets.lua` (structures, coffres `loot` et `loot_rich`, foyers des créatures),
  `src/loot.lua` (tables COMMON et RICH), `src/mobs.lua`, `germinator.lua`, `patatastrophe.lua`, `tuberculon.lua`,
  `purulente.lua` (constantes `TAME_FEED`, `TAME_RIDE`, captures, butins), `src/machines.lua` (tables `station`,
  pile, tubercule flottant), `src/grapple.lua`, `src/cannon.lua` (munitions), `src/items.lua` et `wood.lua`
  (`eat_risky` : aliments qui rendent des PV sauf une fois sur n), `src/ambience.lua` (brume dorée). `donnees.py`
  lit ces constantes (`cavepatate_rules`, `cavepatate_machines`, `cavepatate_risques`).
- PaleoTest : `.deps/mods/paleotest/api/api.lua` (`paleotest.feed_tame` : seuls les petits s'apprivoisent quand
  `tame = self.child` ; `paleotest.breed` : femelle et mâle de même maître, œuf ou naissance toutes les 10 à 20 min,
  réglage `breeding`), `mobs/<espèce>.lua` (`imprint_tame`, `live_birth`, `follow`).

## Noms
- Noms exacts des caves : **« Caves friandises »**, **« Paléocaves »** et **« Caves patates »**.
- Objets : `description_fr` (traductions des mods). PaleoTest n'a pas de traduction : `donnees.py` traduit
  (`NOMS_CREATURES` d'après le README de paleocave, `MOTS` pour les objets). Compléter ces tables plutôt que de
  traduire à la main dans le texte.
