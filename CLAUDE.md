# Caves fantastiques : le carnet de voyage, mod Luanti

Ce projet est **le mod Luanti `cavesfantastiques`** : un **livre en jeu**, le carnet de voyage des trois caves aux noms
exacts **« Caves friandises »** (mod `friandises`), **« Paléocaves »** (mod `paleocave`, peuplé par PaleoTest) et
**« Caves patates »** (mod `cavepatate`, ajouté le 2026-12-18 ; nom choisi par analogie, le mod dit « cave à patates »).
On l'ouvre par un **bouton dans Unified Inventory**, avec l'objet **Carnet de voyage** ou par `/carnet`.
**La racine du projet est le mod** (comme Friandises, Prehistocave et Cavepatate) ; l'outillage vit dans `.claude/`.

## Plan imposé, pour chaque cave
1. **Présentation** et **photos F12** (vues à la première personne aux plus beaux endroits), puis coupe et plan.
2. **Structures** (et le butin mesuré de leurs coffres).
3. **Créatures** : comment les apprivoiser, les faire se reproduire, ce qu'elles lâchent, etc.
4. **Blocs** et **recettes associées dessinées en grilles 3×3** (croquis au crayon, vraies icônes du jeu).
Caves patates : entre les blocs et les recettes, une section **Machines et outils** (friteuse, trancheuse, raffinerie,
pile, piédestal, tubercule flottant, grappin, canon à patate) : **comment chacun marche et pourquoi** (demande de
l'utilisatrice), avec ce qu'on lui donne et ce qu'il rend, dessiné, et les munitions du canon.

**Bilingue français / anglais** : chaque joueur lit la langue de son client (`/carnet fr|en` pour forcer). Les noms
« Caves friandises », « Paléocaves » et « Caves patates » ne se traduisent pas. Style **carnet de voyage** : titres manuscrits (images),
photos scotchées, croquis ; le texte courant est dans la police du jeu (un formspec ne peut pas changer de police).
**Le carnet reste dans le roleplay** : c'est un objet du jeu écrit par un explorateur. Dans le livre, jamais de
commande (`/candycave`, `/paleocave`, `/cavepatate`, `/teleport`), de privilège, de nom de mod ou de réglage (Mobs Redo, More
Blocks, Farming Redo, PaleoTest, Everness...), de moteur ou de version (Luanti 5.18), de graine, de « headless »,
de « sonde » ni de « mesuré en simulation » : on écrit « blocs » (pas « nœuds »), « Essai : ... », « Sur 500
coffres fouillés ». La provenance technique reste hors du livre (`photos.json`, `data/*/meta.json`, README).
Blocs et objets listés : **uniquement ceux de `friandises`, `paleocave` et `cavepatate`** ; les autres mods
n'apparaissent que comme ingrédient d'une recette ou dans un butin. **Rien n'est décrit des autres mods, Farming
compris** (consigne du 2026-12-18) : ni teintures (blocs teints, recettes de teinture), ni munition, transformation
ou usage d'un objet d'un autre mod. Ajouter une cave ne change pas les chapitres existants : `donnees.py <cave>` ne
refait que sa fiche, et leurs doubles pages doivent rester identiques à celles de `main`.

## Règles
- **Les mods décrits sont en lecture seule** : `../Friandises`, `../Prehistocave`, `../Cavepatate`, `.deps/mods/`. Un
  hook demande confirmation avant toute écriture dedans. Ne jamais lancer les générateurs du mod Cavepatate
  (`.claude/models_src/gen_*.py`, `pixelart.py`) : ils réécrivent ses modèles et textures.
- **Aucun fait inventé** : chaque chiffre ou mécanique vient d'une fiche (`guide/donnees/`), d'un relevé du simulateur
  (`data/`) ou d'une ligne de code citée. « Mesuré » quand ça vient de la simulation.
- `src/donnees.lua` et les textures `cavesfantastiques_t_*`, `_photo_*`, `_portrait_*` sont **générés** par
  `.claude/outils/livre.py` : on modifie les sources (`guide/textes/`, fiches, images), jamais le résultat.
- Légendes honnêtes : une coupe n'est pas une capture ; des créatures posées par la sonde sont signalées.
- Les autres projets de `~/Documents` n'ont rien à voir (sauf les trois mods et `~/Documents/Awards/.audit_src`, source
  locale des dépendances lue par `.claude/sim/deps.sh`). Exception : **Everness**, que le jeu décrit utilise (grès
  minéral, squelettes, volcan violet des Paléocaves), a été copié une fois depuis `~/Documents/chester/.cache/mods_src`
  (seule copie locale, lue sans rien y modifier) ; il est actif dans `.claude/sim/sim.conf`.

## Dossiers
```
mod.conf, init.lua, README.md       le mod (optional_depends : unified_inventory, default, friandises, paleocave,
                                    cavepatate...)
src/livre.lua                       le livre : pages, double page, onglets, sommaire, navigation, langue du joueur
src/acces.lua                       bouton Unified Inventory, objet cavesfantastiques:carnet (+ recette), /carnet
src/donnees.lua                     GÉNÉRÉ : les pages FR et EN
textures/                           décor du carnet, croquis, titres manuscrits, photos, portraits (en partie générés)
locale/                             template.txt + cavesfantastiques.fr.tr (textes de l'interface)
guide/                              SOURCES du carnet : donnees/ (fiches), textes/<cave>.fr.md et .en.md, images/
data/                               relevés du simulateur, un dossier par scénario (meta.json = provenance) ;
                                    Caves patates : patates/, creatures-patates/, butins-patates/, vue-patates/
.deps/mods/                         copies figées des dépendances (PaleoTest, Mobs Redo, Unified Inventory...)
.claude/
  skills/   luanti-headless, guide-donnees, guide-illustrations, guide-photos-f12, guide-carnet
  agents/   simulateur-luanti, documentaliste, illustrateur, redacteur-carnet, verificateur
  hooks/    session_start.sh, garde_mods.sh, lint_lua.sh, carnet_auto.sh   (branchés dans settings.json)
  sim/      sim.sh (simulateur headless), sim.conf, deps.sh, cfsim/ (sonde + scénarios)
  outils/   maj_carnet.sh (toute la chaîne), textures.py, photo.py, modele.py, vue.py, camera.mjs, donnees.py,
            livre.py, apercu.py
```

## Chaîne de fabrication
| Étape | Commande | Skill | Agent |
|---|---|---|---|
| 1. Relevés du vrai jeu | `.claude/sim/sim.sh dump`, `run nourriture`, `run creatures mods=friandises,paleotest`, `ONLY=friandises,paleocave … run butins`, `run cavite mode=complete axe=xz`, `run caverne demi=140 axe=xz` ; Caves patates : `run creatures mods=cavepatate sortie=creatures-patates`, `ONLY=cavepatate … run butins sortie=butins-patates`, `run patates mode=complete axe=xz` | `luanti-headless` | `simulateur-luanti` |
| 2. Fiches | `python3 .claude/outils/donnees.py` | `guide-donnees` | `documentaliste` |
| 3. Images | `textures.py icones`, `modele.py portraits`, `photo.py coupe|carte ...` | `guide-illustrations` | `illustrateur` |
| 4. Photos F12 | `sim.sh run vue ...`, `vue.py atlas ...`, `node .claude/outils/camera.mjs ...` | `guide-photos-f12` | `illustrateur` |
| 5. Textes | `guide/textes/<cave>.fr.md` et `.en.md` | `guide-carnet` | `redacteur-carnet` |
| 6. Livre en jeu | `python3 .claude/outils/livre.py` (≈ 25 s si les images sont en cache, ≈ 8 min la première fois) | `guide-carnet` | `redacteur-carnet` |
| 7. Test | `.claude/sim/sim.sh run carnet` (toutes les doubles pages FR/EN, textures, bouton, objet, commande) puis `python3 .claude/outils/apercu.py data/carnet/fs_fr_NN.txt` (aperçu d'une double page) | `guide-carnet` | `verificateur` |
| 8. En jeu | `.claude/sim/sim.sh world --new` puis ouvrir le monde `cavesfantastiques_dev` (bouton du carnet dans l'inventaire) | `luanti-headless` | (l'utilisatrice) |

Après une modification d'un mod décrit : `.claude/outils/maj_carnet.sh [caves-friandises|paleocaves|caves-patates|toutes]` refait
les étapes 1 à 4, 6 et 7 (relevés, photos F12 depuis `guide/images/photos.json`, coupes, plans, fiches, icônes,
portraits, livre, test) ; relire ensuite les textes qui citent un contenu modifié. Le hook de démarrage signale
les relevés périmés.

## Hooks (`.claude/settings.json`)
- **SessionStart** `session_start.sh` : état du guide (révisions des mods contre celles des relevés, fichiers présents).
- **PreToolUse** `garde_mods.sh` (Edit, Write) : confirmation avant d'écrire dans un mod décrit ou dans `.deps/`.
- **PostToolUse** `lint_lua.sh` (Edit, Write) : luacheck sur `src/`, `init.lua` et `.claude/sim/`.
- **PostToolUse** `carnet_auto.sh` (Edit, Write) : régénère le livre (`livre.py`) après une modification de `guide/textes/`.

## Environnement
- Luanti 5.18.0 : `/Applications/luanti.app/Contents/MacOS/luanti` ; données dans `~/Library/Application Support/minetest/`.
  Serveur cible : *Amelaye in Minerland*, Luanti 5.15 (le mod n'utilise que formspec_version 6 et des API ≥ 5.8).
- Python 3.14 **sans PIL** (les outils lisent et écrivent les PNG eux-mêmes), Node 24 (caméra F12), Google Chrome
  (rendu sans fenêtre des titres manuscrits et des photos scotchées), luacheck. Graine des relevés : 42, carte ±10000.
