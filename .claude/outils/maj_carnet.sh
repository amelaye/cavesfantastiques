#!/usr/bin/env bash
# Met le carnet à jour après une modification d'un mod décrit : refait toute la chaîne, dans l'ordre.
#   1. relevés : inventaire, nourriture, créatures, butins, cave(s) ;
#   2. photos F12 : export des zones (guide/images/photos.json, clé « export ») puis nouveau rendu (clé « commande ») ;
#   3. coupes et plans, fiches, icônes, portraits ;
#   4. livre en jeu (livre.py) et test dans le moteur (sim.sh run carnet).
# Usage : .claude/outils/maj_carnet.sh [caves-friandises|paleocaves|caves-patates|toutes]   (défaut : toutes)
# Les textes (guide/textes/) ne sont pas réécrits : relire ce qui cite un contenu modifié.
#
# Les créatures et les coffres des Caves patates ont leurs propres relevés (data/creatures-patates/,
# data/butins-patates/) : mesurés à part, ils ne changent pas ceux des deux autres caves (le butin des
# Paléocaves choisit ses objets dans des groupes, et ce choix dépend des mods chargés).
set -euo pipefail
cd "$(dirname "$0")/../.."
CAVE="${1:-toutes}"
SIM=.claude/sim/sim.sh
OUT=.claude/outils
step() { printf "\n== %s\n" "$*"; }
want() { [ "$CAVE" = toutes ] || [ "$CAVE" = "$1" ]; }

step "Relevés du jeu"
$SIM dump | tail -1
$SIM run nourriture | tail -1
if want caves-friandises || want paleocaves; then
	$SIM run creatures mods=friandises,paleotest duree=20 | tail -1
	ONLY=friandises,paleocave $SIM run butins | tail -1
fi
if want caves-patates; then
	$SIM run creatures mods=cavepatate duree=20 sortie=creatures-patates | tail -1
	ONLY=cavepatate $SIM run butins sortie=butins-patates | tail -1
fi
if want caves-friandises; then $SIM run cavite mode=complete axe=xz | tail -1; fi
if want paleocaves; then $SIM run caverne demi=140 axe=xz | tail -1; fi
if want caves-patates; then $SIM run patates mode=complete axe=xz | tail -1; fi

step "Photos F12"
python3 - "$CAVE" <<'PY' > "${TMPDIR:-/tmp}/maj_carnet_photos.sh"
import json, sys
cave = sys.argv[1]
ph = [p for p in json.load(open("guide/images/photos.json", encoding="utf-8")) if cave in ("toutes", p["cave"])]
seen = set()
for p in ph:
    if p["zone"] not in seen:
        seen.add(p["zone"])
        print(p["export"] + " | tail -1")
        print(f"python3 .claude/outils/vue.py atlas data/{p['zone']}")
for p in ph:
    print(p["commande"])
PY
bash -e "${TMPDIR:-/tmp}/maj_carnet_photos.sh"

step "Coupes, plans, fiches, icônes, portraits"
if want caves-friandises; then
	python3 $OUT/photo.py coupe data/cavite/coupe_z.json guide/images/caves-friandises-coupe.png --echelle 3 --recadrer --air "#fbeef2"
	python3 $OUT/photo.py carte data/cavite/carte.json guide/images/caves-friandises-plan.png --echelle 2
fi
if want paleocaves; then
	python3 $OUT/photo.py coupe data/caverne/coupe_x.json guide/images/paleocaves-coupe.png --echelle 4 --recadrer --air "#d3e6c8"
	python3 $OUT/photo.py carte data/caverne/carte.json guide/images/paleocaves-plan.png --echelle 3
fi
if want caves-patates; then
	python3 $OUT/photo.py coupe data/patates/coupe_x.json guide/images/caves-patates-coupe.png --echelle 3 --recadrer \
		--air "#f4ebc8" --pleine-lumiere 12
	python3 $OUT/photo.py carte data/patates/carte.json guide/images/caves-patates-plan.png --echelle 2
fi
# une seule cave : seule sa fiche est refaite, celles des autres restent telles quelles (chapitres inchangés)
FICHES=""; [ "$CAVE" = toutes ] || FICHES="$CAVE"
python3 $OUT/donnees.py $FICHES | tail -1
python3 $OUT/textures.py icones
python3 $OUT/modele.py portraits | tail -1
python3 $OUT/donnees.py $FICHES | tail -1

step "Livre en jeu"
python3 $OUT/livre.py | tail -2
$SIM run carnet | grep -E "doubles pages|FIN|ÉCHEC"
