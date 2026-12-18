---
name: luanti-headless
description: Faire tourner le vrai Luanti 5.18 en headless pour le guide des Caves friandises, des Paléocaves et des Caves patates - inventaire du contenu, recettes, nourriture, comportement et apprivoisement des créatures, butins des coffres, génération réelle d'une cave (coupe, plan, repères), export d'une zone pour les photos F12. À utiliser pour toute question « que fait vraiment le jeu ? » et pour rafraîchir data/ après une modification des mods.
---

# Simuler Luanti en headless

Un seul point d'entrée : `.claude/sim/sim.sh`. Il démarre le **vrai moteur** (`luanti --server`) dans un monde
**temporaire** hors du projet, avec les mods de `.claude/sim/sim.conf`, et une sonde (`.claude/sim/cfsim/`, copiée
dans ce monde) qui exécute un scénario Lua, écrit ses résultats puis arrête le serveur. Les résultats arrivent dans
`data/<scénario>/` avec `meta.json` (date, moteur, graine, révision git de chaque mod) et `journal.txt`.

| But | Commande |
|---|---|
| Environnement (moteur, mods, révisions, derniers résultats) | `.claude/sim/sim.sh status` |
| Scénarios disponibles et leurs arguments | `.claude/sim/sim.sh list` |
| Chargement de tous les mods (erreurs, avertissements) | `.claude/sim/sim.sh check` |
| Scénario | `.claude/sim/sim.sh run <nom|fichier.lua> [clé=valeur ...]` |
| Monde de jeu pour vérifier à la main (`--launch` ouvre une fenêtre, seulement à la demande) | `.claude/sim/sim.sh world [--new] [--launch]` |
| Supprimer les mondes gardés après un échec | `.claude/sim/sim.sh clean` |

Variables : `SEED` (42), `TIMEOUT`, `ONLY=friandises` (un seul mod étudié), `KEEP=1` (garder le monde), `OUT=nom`
(dossier de résultats), `LUANTI_BIN`. Codes : 0 OK, 1 échec, 2 impossible de lancer.

## Scénarios intégrés (`.claude/sim/cfsim/scenarios/`)

| Scénario | Ce qu'il mesure | Fichiers dans data/ |
|---|---|---|
| `check` | chargement, ce que chaque mod enregistre | `bilan.json` |
| `inventaire` (= `dump`) | objets, nœuds (noms EN/FR, textures, groupes), recettes, cuisson, entités, ABM/LBM, commandes ; lexique de tout le jeu | `objets.json`, `recettes.json`, `entites.json`, `lexique.json`... |
| `nourriture` | PV rendus par chaque objet mangé, objet laissé en main, effets (ex. saut ×1,5) | `nourriture.json` |
| `creatures` | chaque créature dans une cage de verre : déplacements, animations, puis apprivoisement avec son aliment | `creatures.json` |
| `butins` | 500 coffres de chaque sorte remplis par les vraies fonctions des mods : % de présence, quantités | `butins.json` |
| `cavite` | une Cave friandise générée : liste des 8 caves, coupe, plan du sol (`mode=complete`), repères (coffres, sundrops...) | `cavite.json`, `coupe_*.json`, `carte.json`, `reperes.json` |
| `patates` | une Cave patate générée (`mode=complete axe=xz`) : les 4 caves de la carte avec leurs hameaux et leur arène, coupe, plan, repères (coffres, piédestaux, foyers des créatures, friteuses) | `caves.json`, `cave.json`, `coupe_*.json`, `carte.json`, `reperes.json`, `noeuds.json` |
| `caverne` | une Paléocave générée (`niveau=1..5`, `demi=`, `cible=volcan`) : coupe, plan, créatures placées | `cavernes.json`, `coupe_*.json`, `carte.json`, `creatures.json` |
| `zone` | une boîte quelconque `x1= y1= z1= x2= y2= z2=` : coupe, plan, comptage, recherche de nœuds | `zone.json`... |
| `vue` | export d'une zone pour les photos F12 (blocs, lumière, créatures) : voir le skill `guide-photos-f12` | `vue.json`, `noeuds.bin.z`, `lumiere.bin.z` |
| `carnet` | le livre du mod : chaque double page FR/EN construite, textures et objets cités, bouton Unified Inventory, objet, recette, `/carnet` | `carnet.json`, `fs_<langue>_<nn>.txt` |

Durées constatées : chargement 10 s, inventaire 9 s, créatures 40 s, une cave complète 45 s.

## Environnement
- Luanti 5.18.0 (`/Applications/luanti.app`), jeu Minetest Game de `~/Library/Application Support/minetest/games`.
- Le mod du projet (`projet cavesfantastiques .` dans `sim.conf`) et les mods étudiés, lus **en direct et jamais
  modifiés** : `../Friandises` (friandises), `../Prehistocave` (paleocave), `../Cavepatate` (cavepatate).
- Dépendances : copies figées dans `.deps/mods/` (PaleoTest, mobkit, mob_core, Mobs Redo, Farming Redo, More Blocks),
  faites par `.claude/sim/deps.sh` depuis `~/Documents/Awards/.audit_src` (aucun téléchargement). `.deps/MANIFEST.txt`
  donne l'origine et la révision de chacune.
- Graine 42, mapgen v7, carte ±10000 (`MAPGEN_LIMIT`), comme le prévoient les deux mods.

## Pièges connus
- Sans joueur, rien n'est généré : les scénarios appellent `cfsim.emerge(p1, p2, suite)`.
- Les LBM et les ABM ne tournent que dans des blocs actifs : `cfsim.forceload(p1, p2)`. Les créatures des Caves
  friandises naissent par LBM quand un joueur arrive : une génération headless n'en contient donc aucune. Celles
  des Paléocaves sont posées par le générateur et comptées (`core.add_entity` est intercepté).
- Faire apparaître une entité : origine à `-collisionbox[2]` au-dessus du sol, sinon les grands dinosaures
  traversent le sol et tombent.
- `vm:calc_lighting()` hors générateur provoque un avertissement en 5.18 : `vm:write_to_map(true)` suffit.
- `core.find_nodes_in_area` refuse les grandes zones : `cfsim.find_nodes` découpe en 64³.
- PaleoTest n'a pas de traduction française : `guide-donnees` traduit ses noms.

## Écrire un scénario sur mesure
Un fichier Lua (dans `.claude/sim/cfsim/scenarios/` s'il doit servir encore, sinon dans le scratchpad), lancé par
`sim.sh run chemin.lua clé=valeur`. Ses lignes `--` de tête le décrivent ; `-- timeout: N` fixe le délai.
API (table globale `cfsim`) :
- `cfsim.start(fn)` (obligatoire), `cfsim.done(ok, message)`, `cfsim.fail(message)`, `cfsim.wait(s, fn)`, `cfsim.need("mod")`
- arguments : `cfsim.arg(k, défaut)`, `num`, `bool`, `list` ; journal : `cfsim.log(fmt, ...)`, `warn`
- sorties : `cfsim.write_json(nom, valeur[, styled])` (toute valeur Lua est nettoyée en JSON), `write_text`
- carte : `emerge`, `forceload`, `section(axe, fixe, h1, h2, y1, y2, {light})`, `surface_map(p1, p2)`,
  `count_nodes`, `find_nodes`, `build_box`, `fill`, `top`, `summary`
- simulation : `fake_player({hp, pos})` (journalise chaque appel), `sample(obj)`, `rightclick(obj, joueur, objet)`,
  `punch`, `cfsim.added` (entités ajoutées), `registry(mods)` (inventaire), `text(desc, "fr")`

Le hook de fin d'écriture lance luacheck sur les fichiers Lua de `.claude/sim/`.

## Compte rendu
Recopier la commande et les vraies lignes `[cfsim]`, citer les fichiers de `data/` produits, dire ce qui n'a pas
pu être mesuré (et pourquoi). Un échec reste un échec.
