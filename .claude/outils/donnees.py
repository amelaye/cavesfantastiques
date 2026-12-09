#!/usr/bin/env python3
"""Fiches de données du guide, une par cave, tirées des relevés du simulateur (data/) et du code des mods.

  python3 .claude/outils/donnees.py            -> guide/donnees/caves-friandises.json, paleocaves.json

Blocs, objets et recettes : UNIQUEMENT ceux du mod de la cave (friandises, paleocave). Les objets d'autres mods
n'apparaissent que comme ingrédients d'une recette ou butin (créature, coffre). references.json liste tous les
objets montrés : textures.py icones ne fait que leurs icônes.

Chaque fiche contient : géographie (nombre de caves, profondeurs, tailles, cave relevée), structures
observées, créatures (PV, dégâts, aliment, apprivoisement mesuré et règles lues dans le code, reproduction,
butin, habitat, portrait), coffres (butins mesurés), blocs et objets (noms FR, catégorie, icône,
PV rendus quand on les mange) et recettes (grilles 3×3). Tout chiffre vient d'un fichier : la clé
« sources » liste les fichiers lus.
"""
import json
import os
import re

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "guide", "donnees")
FRIANDISES = os.path.normpath(os.path.join(ROOT, "..", "Friandises"))
PALEOTEST = os.path.join(ROOT, ".deps", "mods", "paleotest")
PREHISTOCAVE = os.path.normpath(os.path.join(ROOT, "..", "Prehistocave"))


def paleocave_species():
    """Table d'apparition des créatures des Paléocaves, lue dans src/spawning.lua (variable locale du mod)."""
    path = os.path.join(PREHISTOCAVE, "src", "spawning.lua")
    out = []
    for m in re.finditer(r'\{name = "([^"]+)", where = "(\w+)", weight = (\d+), group = \{(\d+), (\d+)\}'
                         r'(?:, room = (\d+))?(?:,\s*max = (\d+))?', open(path, encoding="utf-8").read()):
        out.append({"name": m.group(1), "where": m.group(2), "weight": int(m.group(3)),
                    "group": [int(m.group(4)), int(m.group(5))], "max": int(m.group(7)) if m.group(7) else None})
    return out

SHAPES = re.compile(r"(^|[:_])(stair|slab|panel|micro|slope|wall|fence|inner|outer|alt)(_|$)")

CAVES = {
    "caves-friandises": {
        "nom": "Caves friandises", "mod": "friandises", "releve": "cavite",
        "categories": [
            ("Chocolat", ["chocolate"]), ("Gâteau et biscuit", ["cake", "cookie", "wafer", "dough"]),
            ("Glaçages", ["frosting"]), ("Glaces", ["ice_cream"]), ("Pain d'épices", ["gingerbread"]),
            ("Sucre d'orge et menthe", ["candy_cane", "peppermint"]),
            ("Bonbons de roche", ["rock_candy"]), ("Bonbons durs", ["hard_candy"]),
            ("Regalisse", ["regalisse"]), ("Gélatine", ["gelatin", "gummy", "jelly"]),
            ("Soda", ["soda", "bottle"]), ("Sucettes et décor", ["lollipop", "sprinkles", "sweet_puff", "sundrop"]),
        ],
    },
    "paleocaves": {
        "nom": "Paléocaves", "mod": "paleocave", "releve": "caverne",
        "categories": [
            ("Calcaire", ["limestone"]), ("Ambre et lumière", ["amber", "ambersol"]),
            ("Os et fossiles", ["bone", "fossil", "skull"]), ("Peintures rupestres", ["painting"]),
            ("Flore primordiale", ["grass", "vine", "fern", "tree_star", "cycad", "horsetail", "metasequoia",
                                   "moss", "leaves", "sapling"]),
            ("Viandes", ["meat"]),
        ],
    },
}


# PaleoTest n'a pas de traduction française. Noms des créatures : README de paleocave.
NOMS_CREATURES = {
    "velociraptor": "Vélociraptor", "stegosaurus": "Stégosaure", "triceratops": "Tricératops",
    "carnotaurus": "Carnotaure", "tyrannosaurus": "Tyrannosaure", "brachiosaurus": "Brachiosaure",
    "sarcosuchus": "Sarcosuchus", "spinosaurus": "Spinosaure", "plesiosaurus": "Plésiosaure",
    "dunkleosteus": "Dunkleosteus", "mosasaurus": "Mosasaure", "pteranodon": "Ptéranodon",
    "quetzalcoatlus": "Quetzalcoatlus", "mammoth": "Mammouth", "elasmotherium": "Élasmothérium",
    "procoptodon": "Procoptodon", "dire_wolf": "Loup sinistre", "smilodon": "Smilodon", "thylacoleo": "Thylacoléo",
}
MOTS = [("Raw ", "crue "), ("Cooked ", "cuite "), ("Dinosaur Meat", "Viande de dinosaure"),
        ("Reptile Meat", "Viande de reptile"), ("Fish Meat", "Chair de poisson"), ("Mammal Meat", "Viande de mammifère"),
        ("Fossil Block", "Bloc de fossiles"), ("Fossil", "Fossile"), ("Cycad Seeds", "Graines de cycas"),
        ("Cycad", "Cycas"), ("Horsetail", "Prêle"), ("Metasequoia Leaves", "Feuilles de métaséquoia"),
        ("Metasequoia Sapling", "Pousse de métaséquoia"), ("Metasequoia Wood Planks", "Planches de métaséquoia"),
        ("Metasequoia Log", "Rondin de métaséquoia"), ("Metasequoia", "Métaséquoia"), ("Egg", "Œuf")]


FIXES = {"Ancient Bones": "Os anciens", "DNA Cultivator": "Cultivateur d'ADN", "Fossil Analyzer": "Analyseur de fossiles",
         "Prehistoric Field Guide": "Guide de terrain préhistorique", "Pursuit Ball": "Balle de poursuite",
         "Whip": "Fouet", "Horsetail Spores": "Spores de prêle", "Plant Fossil": "Fossile végétal",
         "Fossilized Seeds": "Graines fossilisées", "Fossilized Horsetail Spores": "Spores de prêle fossilisées",
         "Fossilized Cycad Seeds": "Graines de cycas fossilisées", "Petrified Metasequoia Sapling": "Pousse de métaséquoia pétrifiée"}
ESPECE_EN = {k.replace("_", " ").title(): v for k, v in NOMS_CREATURES.items()}


def de(nom):
    """« de mammouth », « d'élasmothérium »."""
    n = nom[0].lower() + nom[1:]
    return ("d'" if n[0] in "aeéèêiïoôuh" else "de ") + n


def traduire(en):
    """Nom français d'un objet PaleoTest (sans traduction) : cru/cuit placés après le nom."""
    if not en:
        return en
    if en in FIXES:
        return FIXES[en]
    if en in ESPECE_EN:
        return ESPECE_EN[en]
    for suffix, fr in ((" DNA", "ADN"), (" Egg", "Œuf"), (" Embryonic Sac", "Sac embryonnaire"), (" Syringe", "Seringue")):
        if en.endswith(suffix) and en[:-len(suffix)] in ESPECE_EN:
            return f"{fr} {de(ESPECE_EN[en[:-len(suffix)]])}"
    out, etat = en, ""
    for a, b in MOTS:
        if a in out:
            if a in ("Raw ", "Cooked "):
                etat, out = b.strip(), out.replace(a, "")
            else:
                out = out.replace(a, b)
    return f"{out} {etat}".strip() if etat else out


class Icones(dict):
    """Nom du fichier d'icône d'un objet (textures.py icones l'écrit sous ce nom)."""

    def get(self, name, default=None):
        if isinstance(name, str) and ":" in name and not name.startswith("group:"):
            return name.replace(":", "__") + ".png"
        return default


def load(*parts, default=None):
    path = os.path.join(DATA, *parts)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def first_line(s):
    return s.split("\n")[0].strip() if isinstance(s, str) else None


def nom_fr(o):
    """Nom français d'une entrée d'objets.json ou du lexique (traduction du guide pour PaleoTest)."""
    fr, en = first_line(o.get("description_fr")), first_line(o.get("description_en"))
    if o.get("name", "").startswith("paleotest:") and fr == en:
        return traduire(en)
    return fr


def category(name, cats):
    base = name.split(":", 1)[1]
    for label, words in cats:
        if any(w in base for w in words):
            return label
    return "Divers"


def item_ref(name, objets, icones):
    """Petite fiche d'un objet : nom, nom FR, icône."""
    if not name:
        return None
    count = 1
    if " " in name:
        name, c = name.split(" ", 1)
        count = int(c.split()[0]) if c.split()[0].isdigit() else 1
    o = objets.get(name, {})
    ref = {"name": name, "nom_fr": nom_fr(o) or name, "nom_en": first_line(o.get("description_en")) or name,
           "icone": icones.get(name)}
    if count != 1:
        ref["nombre"] = count
    if name.startswith("group:"):
        group = name[6:]
        ref["groupe"] = group
        for n, d in objets.items():
            if group in (d.get("groups") or {}):
                ref["exemple"] = n
                ref["icone"] = icones.get(n)
                ref["nom_fr"] = "n'importe quel « " + group + " » (ex. " + (nom_fr(d) or n) + ")"
                ref["nom_en"] = "any \"" + group + "\" (e.g. " + (first_line(d.get("description_en")) or n) + ")"
                break
    return ref


def recipe_grid(r, objets, icones):
    """Recette du moteur -> {type, grille 3×3 de références (ou None), sortie}."""
    items = r.get("items") or []
    if isinstance(items, dict):
        items = {int(k): v for k, v in items.items()}
    else:
        items = {i + 1: v for i, v in enumerate(items)}
    method, width = r.get("method", "normal"), r.get("width", 0) or 0
    kind = "cuisson" if method == "cooking" else ("sans forme" if width == 0 else "forme")
    grid = [[None] * 3 for _ in range(3)]
    if kind == "forme":
        for i, v in items.items():
            row, col = (i - 1) // width, (i - 1) % width
            if row < 3 and col < 3 and v:
                grid[row][col] = item_ref(v, objets, icones)
    else:
        for k, (i, v) in enumerate(sorted(items.items())):
            if k < 9 and v:
                grid[k // 3][k % 3] = item_ref(v, objets, icones)
    return {"type": kind, "grille": grid, "sortie": item_ref(r.get("output"), objets, icones)}


def mobs_redo_rules(path):
    """Règles d'apprivoisement des mobs Mobs Redo d'un fichier : feed_tame, capture_mob, par mob."""
    rules = {}
    if not os.path.exists(path):
        return rules
    src = open(path, encoding="utf-8").read()
    blocks = re.split(r'mobs:register_mob\("([^"]+)"', src)
    for i in range(1, len(blocks) - 1, 2):
        name, body = blocks[i], blocks[i + 1]
        r = {}
        m = re.search(r"mobs:feed_tame\(self, clicker, (\d+), (\w+), (\w+)\)", body)
        if m:
            r["repas_pour_apprivoiser"] = int(m.group(1))
            r["reproduction"] = m.group(2) == "true"
            r["apprivoisable"] = m.group(3) == "true"
        m = re.search(r"mobs:capture_mob\(self, clicker, (\d+), (\d+), (\d+)", body)
        if m:
            r["capture"] = {"main": int(m.group(1)), "filet": int(m.group(2)), "lasso": int(m.group(3))}
        r["protection"] = "mobs:protect(self, clicker)" in body
        rules[name] = r
    return rules


def paleotest_rules(name):
    """Règles PaleoTest lues dans mobs/<espèce>.lua : repas, qui s'apprivoise, empreinte, naissance."""
    path = os.path.join(PALEOTEST, "mobs", name.split(":")[1] + ".lua")
    if not os.path.exists(path):
        return {}
    src = open(path, encoding="utf-8").read()
    r = {}
    m = re.search(r"paleotest\.feed_tame\(self, clicker, (\d+), ([\w.]+), (\w+)\)", src)
    if m:
        r["repas_pour_apprivoiser"] = int(m.group(1))
        r["apprivoisable_en_nourrissant"] = {"self.child": "petits seulement", "true": "oui", "false": "non"}.get(
            m.group(2), m.group(2))
    r["empreinte"] = bool(re.search(r"imprint_tame\s*=\s*true", src))
    m = re.search(r"live_birth\s*=\s*(\w+)", src)
    r["naissance"] = "vivante" if m and m.group(1) == "true" else "œuf"
    m = re.search(r"follow\s*=\s*paleotest\.global_(\w+)", src)
    if m:
        r["regime"] = {"meat": "viande", "fish": "poisson", "flora": "plantes", "leaves": "feuillages"}.get(
            m.group(1), m.group(1))
    m = re.search(r"defend_owner\s*=\s*(\w+)", src)
    r["defend_son_maitre"] = bool(m and m.group(1) == "true")
    return r


def build(key, conf, inv, extra):
    objets = {o["name"]: o for o in inv.get("lexique", [])}
    objets.update({o["name"]: o for o in inv["objets"]})
    mod_objets = {o["name"]: o for o in inv["objets"]}
    icones = extra["icones"]
    mods = [conf["mod"]]  # blocs, objets, recettes : uniquement le mod de la cave (règle du guide)
    sources = ["data/inventaire/*.json", "data/nourriture/nourriture.json", "data/creatures/creatures.json",
               "data/butins/butins.json", f"data/{conf['releve']}/*.json", "code : Friandises/mobs.lua, Prehistocave/src/spawning.lua, paleotest/mobs/*.lua"]
    food = {r["name"]: r for r in extra["nourriture"] if r.get("mange")}
    fiche = {"cave": key, "nom": conf["nom"], "mod": conf["mod"], "sources": sources}

    # Relevé et géographie
    meta = load(conf["releve"], "meta.json", default={})
    fiche["releve"] = {k: meta.get(k) for k in ("date", "luanti", "seed", "mapgen", "mapgen_limit", "args")}
    fiche["releve"]["mods"] = {m: v.get("rev") for m, v in (meta.get("mods") or {}).items()}
    if key == "caves-friandises":
        lst = load("cavite", "cavites.json", default={}).get("cavites", [])
        cav = load("cavite", "cavite.json", default={})
        fiche["geographie"] = {
            "nombre": len(lst), "carte": "±%d" % (meta.get("mapgen_limit") or 10000),
            "profondeur": [min(c["y"] - c["ry"] for c in lst), max(c["y"] + c["ry"] for c in lst)] if lst else None,
            "largeur": [min(2 * min(c["rx"], c["rz"]) for c in lst), max(2 * max(c["rx"], c["rz"]) for c in lst)]
            if lst else None,
            "hauteur": [min(2 * c["ry"] for c in lst), max(2 * c["ry"] for c in lst)] if lst else None,
            "caves": [{"x": c["x"], "y": c["y"], "z": c["z"], "largeur": 2 * c["rx"], "profondeur_z": 2 * c["rz"],
                       "hauteur": 2 * c["ry"]} for c in lst],
            "cave_relevee": {"centre": [cav.get("x"), cav.get("y"), cav.get("z")], "largeur_x": 2 * cav.get("rx", 0),
                             "largeur_z": 2 * cav.get("rz", 0), "hauteur": 2 * cav.get("ry", 0),
                             "niveau_du_soda": cav.get("soda_level")},
            "commande": "/candycave",
        }
    else:
        lst = load("caverne", "cavernes.json", default=[])
        cv = load("caverne", "caverne.json", default={})
        fiche["geographie"] = {
            "nombre": len(lst), "carte": "±%d" % (meta.get("mapgen_limit") or 10000),
            "caves": [{"x": c["x"], "z": c["z"], "mer": c["sea"], "de": c["ymin"], "a": c["ymax"],
                       "rayon": c["radius"], "volcan": [c["volcano"]["x"], c["volcano"]["z"]] if c.get("volcano")
                       else None} for c in lst],
            "profondeur": [min(c["ymin"] for c in lst), max(c["ymax"] for c in lst)] if lst else None,
            "cave_relevee": {"niveau": cv.get("niveau"), "centre": cv.get("centre"), "zone": cv.get("zone")},
            "commande": "/paleocave",
        }

    # Structures observées dans la cave relevée
    rep = load(conf["releve"], "reperes.json", default={})
    counts = {e["name"]: e["n"] for e in load(conf["releve"], "noeuds.json", default={}).get("comptes", [])}
    # repères invisibles : icône et nom de ce qu'ils font naître
    alias = {"friandises:gingerbread_man_spawn": ("friandises__gingerbread_man.png",
                                                  "Point de naissance des bonshommes", "Gingerbread men spawn point")}
    fiche["observe"] = {
        "reperes": {n: {"nombre": c, "nom_fr": nom_fr(objets.get(n, {})) or n,
                        "nom_en": first_line(objets.get(n, {}).get("description_en")) or n}
                    for n, c in (rep.get("totaux") or {}).items()
                    if c and not n.endswith("_light") and not SHAPES.search(n.split(":")[1])
                    and (objets.get(n, {}).get("drawtype") != "airlike" or n in alias)},
        "noeuds": [{"name": n, "nombre": c, "nom_fr": nom_fr(objets.get(n, {})) or n,
                    "icone": icones.get(n)} for n, c in sorted(counts.items(), key=lambda kv: -kv[1])
                   if n.split(":")[0] == conf["mod"]][:60],
    }
    for n, (ic, fr_, en_) in alias.items():
        if n in fiche["observe"]["reperes"]:
            fiche["observe"]["reperes"][n].update(icone=ic, nom_fr=fr_, nom_en=en_)

    # Créatures
    sim = {c["name"]: c for c in extra["creatures"]}
    ents = {e["name"]: e for e in inv["entites"]}
    if key == "caves-friandises":
        names = [n for n in sim if n.startswith("friandises:")]
        redo = mobs_redo_rules(os.path.join(FRIANDISES, "mobs.lua"))
        table = {}
        placed = {}
    else:
        table = {t["name"]: t for t in paleocave_species()}
        names = list(table)
        redo = {}
        placed = {n: v.get("ajoutees", 0) for n, v in load("caverne", "creatures.json", default={}).items()}
    creatures = []
    for n in names:
        s, e = sim.get(n, {}), ents.get(n, {})
        ip = e.get("initial_properties") if isinstance(e.get("initial_properties"), dict) else {}
        c = {
            "name": n,
            "nom_fr": first_line(e.get("description_fr")) or s.get("nom_fr") or NOMS_CREATURES.get(n.split(":")[1]),
            "nom_en": first_line(e.get("description_en")) or s.get("nom_en") or n.split(":")[1].capitalize(),
            "pv": [e.get("hp_min"), ip.get("hp_max")] if e.get("hp_min") else e.get("max_hp") or ip.get("hp_max"),
            "degats": e.get("damage"), "portee": e.get("reach"),
            "passif": e.get("passive"), "type": e.get("type"),
            "habitat_simule": s.get("habitat"),
            "comportement_simule": s.get("suivi"),
            "apprivoisement_simule": s.get("apprivoisement"),
            "portrait": extra["portraits"].get(n),
            "aliments": [item_ref(f, objets, icones) for f in (e.get("follow") or [])
                         if isinstance(f, str)][:6] if isinstance(e.get("follow"), list) else None,
            "butin": [dict(item_ref(d.get("name"), objets, icones), min=d.get("min"), max=d.get("max"),
                           chance=d.get("chance")) for d in (e.get("drops") or []) if isinstance(d, dict)],
        }
        if n in redo:
            c["regles"] = redo[n]
        if n.startswith("paleotest:"):
            c["regles"] = paleotest_rules(n)
            fg = n.split(":")[1]
            c["dessin"] = next((f for f in (f"paleotest_{fg}_fg_male.png", f"paleotest_{fg}_fg_female.png")
                                if os.path.exists(os.path.join(PALEOTEST, "textures", f))), None)
        if n in table:
            t = table[n]
            c["apparition"] = {"milieu": {"land": "terre ferme", "shore": "rivages", "water": "mers profondes",
                                          "air": "sous les hauts plafonds"}.get(t.get("where"), t.get("where")),
                               "poids": t.get("weight"), "groupe": t.get("group"), "max": t.get("max")}
            c["placees_dans_la_zone_relevee"] = placed.get(n, 0)
        creatures.append(c)
    fiche["creatures"] = creatures

    # Coffres
    b = extra["butins"]
    fiche["coffres"] = b.get("caves_friandises") if key == "caves-friandises" else b.get("paleocaves")
    for kind in (fiche["coffres"] or {}).values():
        for o in kind["objets"]:
            o["icone"] = icones.get(o["name"])
            o["nom_fr"] = nom_fr(objets.get(o["name"], {"name": o["name"], "description_fr": o.get("nom_fr")})) or o["name"]
            o["nom_en"] = first_line(objets.get(o["name"], {}).get("description_en")) or o["name"]

    # Blocs et objets
    blocs, objets_list, formes = [], [], {}
    for n, o in mod_objets.items():
        mod = n.split(":")[0]
        if mod not in mods:
            continue
        groups = o.get("groups") or {}
        if groups.get("not_in_creative_inventory") or o.get("drawtype") == "airlike":
            continue
        if SHAPES.search(n.split(":")[1]):
            formes[n] = True
            continue
        oeuf = n in {e["name"] for e in inv["entites"]}  # Mobs Redo : l'œuf porte le nom de la créature
        if oeuf:
            continue  # œufs d'apparition : objets du mode créatif, hors du guide
        entry = {"name": n, "nom_fr": (nom_fr(o) or n) + (" (œuf d'apparition)" if oeuf else ""),
                 "nom_en": (first_line(o.get("description_en")) or n) + (" (spawn egg)" if oeuf else ""),
                 "icone": icones.get(n),
                 "categorie": "Œufs d'apparition (créatif)" if oeuf else category(n, conf["categories"]),
                 "lumiere": o.get("light_source") or None,
                 "mange_pv": food.get(n, {}).get("pv"),
                 "observe": counts.get(n)}
        (blocs if o.get("type") == "node" else objets_list).append(entry)
    order = [c[0] for c in conf["categories"]] + ["Divers", "Œufs d'apparition (créatif)"]
    sort = lambda e: (order.index(e["categorie"]) if e["categorie"] in order else 99, e["nom_fr"])  # noqa: E731
    fiche["blocs"] = sorted(blocs, key=sort)
    fiche["objets"] = sorted(objets_list, key=sort)
    # formes (escaliers, dalles, micro-blocs...) : comptées sur le bloc dont le nom est le plus long contenu
    par_bloc = {}
    for n in formes:
        base = max((b["name"].split(":")[1] for b in fiche["blocs"] if b["name"].split(":")[1] in n.split(":")[1]),
                   key=len, default=None)
        if base:
            par_bloc[base] = par_bloc.get(base, 0) + 1
    for b in fiche["blocs"]:
        b["formes"] = par_bloc.get(b["name"].split(":")[1])
    fiche["formes"] = par_bloc

    # Recettes : celles qui produisent un bloc ou un objet de la cave
    wanted = {e["name"] for e in fiche["blocs"] + fiche["objets"]}
    recettes, seen = [], set()
    for r in inv["recettes"]:
        out = (r.get("output") or "").split(" ")[0]
        if out in wanted and not SHAPES.search(out.split(":")[1]):
            g = recipe_grid(r, objets, icones)
            ings = [c["name"] for row in g["grille"] for c in row if c]
            if ings and all(":" in i and SHAPES.search(i.split(":")[1]) for i in ings):
                continue  # More Blocks : recoller des formes en bloc entier, pas une recette du mod
            k = json.dumps(g, sort_keys=True)
            if k not in seen:
                seen.add(k)
                recettes.append(g)
    deja = {(g["grille"][0][0] or {}).get("name") for g in recettes if g["type"] == "cuisson"}
    for c in inv.get("cuisson", []):
        if c["entree"] in deja:
            continue  # déjà donnée par get_all_craft_recipes
        if c["entree"] in wanted or c["sortie"].split(" ")[0] in wanted:
            recettes.append({"type": "cuisson", "temps": c.get("temps"),
                             "grille": [[item_ref(c["entree"], objets, icones), None, None], [None] * 3, [None] * 3],
                             "sortie": item_ref(c["sortie"], objets, icones)})
    recettes.sort(key=lambda g: (g["type"] == "cuisson", g["sortie"]["nom_fr"] if g["sortie"] else ""))
    fiche["recettes"] = recettes
    return fiche


def main():
    inv = {k: load("inventaire", k + ".json", default=[]) for k in ("objets", "recettes", "entites", "cuisson", "lexique")}
    if not inv["objets"]:
        raise SystemExit("data/inventaire/objets.json absent : lancer d'abord .claude/sim/sim.sh dump")
    icon_manifest = os.path.join(ROOT, "guide", "images", "icones", "icones.json")
    portraits = os.path.join(ROOT, "guide", "images", "creatures", "portraits.json")
    extra = {
        "icones": Icones(),
        "portraits": json.load(open(portraits, encoding="utf-8")) if os.path.exists(portraits) else {},
        "nourriture": load("nourriture", "nourriture.json", default=[]),
        "creatures": load("creatures", "creatures.json", default=[]),
        "butins": load("butins", "butins.json", default={}),
    }
    os.makedirs(OUT, exist_ok=True)
    refs = set()

    def collect(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("name", "exemple") and isinstance(x, str) and ":" in x and not x.startswith("group:"):
                    refs.add(x)
                else:
                    collect(x)
        elif isinstance(v, list):
            for x in v:
                collect(x)

    for key, conf in CAVES.items():
        fiche = build(key, conf, inv, extra)
        path = os.path.join(OUT, key + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(fiche, f, ensure_ascii=False, indent=1)
        collect({k: v for k, v in fiche.items() if k not in ("observe",)})
        refs.update(fiche["observe"]["reperes"])  # blocs comptés dans la cave relevée (coffres, repères)
        print(f"{path} : {len(fiche['creatures'])} créatures, {len(fiche['blocs'])} blocs, "
              f"{len(fiche['objets'])} objets, {len(fiche['recettes'])} recettes, "
              f"{sum(len(k['objets']) for k in (fiche['coffres'] or {}).values())} lignes de butin")
    entites = {e["name"] for e in inv["entites"]}
    refs = sorted(r for r in refs if r not in entites)
    with open(os.path.join(OUT, "references.json"), "w", encoding="utf-8") as f:
        json.dump(refs, f, ensure_ascii=False, indent=1)
    autres = sorted({r.split(":")[0] for r in refs} - {"friandises", "paleocave"})
    print(f"{os.path.join(OUT, 'references.json')} : {len(refs)} objets montrés (ingrédients et butins d'autres mods : "
          f"{', '.join(autres) or 'aucun'})")


if __name__ == "__main__":
    main()
