#!/usr/bin/env python3
"""Photos F12, préparation de la caméra headless (.claude/outils/camera.mjs).

  python3 .claude/outils/vue.py cadrer --cave caves-friandises|paleocaves|caves-patates --sujet X,Z [--hauteur 5]
          [--distance 40]
          [--azimut 200] [--portee 190]
      Place l'œil sur le sol de la cave, à `distance` nœuds du sujet, dans la direction `azimut` (degrés depuis
      le nord, sens horaire : 180 = l'œil au sud du sujet), à 1,625 au-dessus du sol (yeux d'un joueur). Affiche
      l'œil, le regard et les commandes d'export (scénario vue) et de rendu.
  python3 .claude/outils/vue.py atlas data/vue-<nom> [--hotbar mod:a,mod:b,...]
      -> data/vue-<nom>/atlas.json : pour chaque bloc de la palette, son rendu (cube, plante, liquide, nodebox,
         plaque murale) et ses 6 faces en RGBA ; les maillages des créatures (B3D, OBJ) avec leur texture ; les
         images du HUD (barre d'objets, cœurs) et les icônes de la barre.
"""
import argparse
import base64
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textures as tx  # noqa: E402
import modele  # noqa: E402

ROOT = tx.ROOT
DATA = os.path.join(ROOT, "data")
EYE = 1.625

AMBIANCES = {
    # brume, début de la brume (fraction de la portée), saturation : valeurs de Luanti et des mods
    "caves-friandises": {"brume": "#545454", "brume_debut": 0.4, "saturation": 1.0,
                         "note": "ciel par défaut de Luanti sous terre : gris « indoors » (100,100,100) × luminosité"},
    "paleocaves": {"brume": "#405634", "brume_debut": 0.5, "saturation": 1.1,
                   "note": "Prehistocave/src/ambience.lua : HAZE (64,86,52), fog_start 0.5, saturation 1.1"},
    "caves-patates": {"brume": "#e9d89a", "brume_debut": 0.75, "saturation": 1.1,
                      "note": "Cavepatate/src/ambience.lua : HAZE #e9d89a (ciel uni de la même couleur), "
                              "fog_start 0.75, saturation 1.1"},
}
HOTBARS = {
    "caves-friandises": ["friandises:candy_cane_block", "friandises:chocolate_block", "friandises:gingerbread_block",
                         "friandises:frosting_pink", "friandises:sundrop", "friandises:caramel_apple",
                         "friandises:sweetish_fish_candy", "friandises:gummy_bear_candy"],
    "paleocaves": ["paleocave:limestone_brick", "paleocave:amber", "paleocave:ambersol", "paleocave:cave_painting_tyrannosaurus",
                   "paleocave:limestone", "paleocave:archaic_vine", "paleocave:primordial_grass",
                   "paleocave:cave_painting_triceratops"],
    "caves-patates": ["cavepatate:grappling_hook", "cavepatate:potato_block", "cavepatate:tuberstone",
                      "cavepatate:peel_turf", "cavepatate:glow_sprout", "cavepatate:tuber_fruit",
                      "cavepatate:mighty_potato", "cavepatate:baked_brick"],
}
RELEVES = {"caves-friandises": "cavite", "paleocaves": "caverne", "caves-patates": "patates"}


def load_json(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------- cadrer

def cmd_cadrer(a):
    releve = RELEVES[a.cave]
    carte = load_json(DATA, releve, "carte.json")
    rows, heights, names = carte["rows"], carte["heights"], carte["names"]
    x0, z1 = carte["x_min"], carte["z_max"]

    def floor_at(x, z):
        r, c = z1 - z, x - x0
        if 0 <= r < len(rows) and 0 <= c < len(rows[0]) and rows[r][c] != -1:
            return heights[r][c], names[rows[r][c]]
        return None, None

    sx, sz = (int(v) for v in a.sujet.split(","))
    sy0, _ = floor_at(sx, sz)
    if sy0 is None:
        sys.exit(f"pas de sol connu en ({sx}, {sz}) dans data/{releve}/carte.json")
    sy = sy0 + a.hauteur
    ang = math.radians(a.azimut)
    ex, ez = sx + a.distance * math.sin(ang), sz + a.distance * math.cos(ang)
    best = None
    for r in range(0, 9):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if max(abs(dx), abs(dz)) != r:
                    continue
                x, z = round(ex) + dx, round(ez) + dz
                h, n = floor_at(x, z)
                if h is None or any(w in n for w in ("water", "soda", "lava", "source", "flowing")):
                    continue
                best = (x, h, z, n)
                break
            if best:
                break
        if best:
            break
    if not best:
        sys.exit("aucun sol sec près de l'œil : changer --distance ou --azimut")
    x, h, z, n = best
    eye = (x, h + 0.5 + EYE, z)
    # zone à exporter : le champ de vision jusqu'à la portée, limité à la cave
    fwd = (sx - eye[0], sz - eye[2])
    norm = math.hypot(*fwd) or 1
    fwd = (fwd[0] / norm, fwd[1] / norm)
    side = (-fwd[1], fwd[0])
    spread = a.portee * math.tan(math.radians(54))
    pts = [(eye[0], eye[2])]
    for k in (-1, 1):
        pts.append((eye[0] + fwd[0] * a.portee + side[0] * spread * k, eye[2] + fwd[1] * a.portee + side[1] * spread * k))
        pts.append((eye[0] + side[0] * 12 * k - fwd[0] * 12, eye[2] + side[1] * 12 * k - fwd[1] * 12))
    bx1, bx2 = min(p[0] for p in pts), max(p[0] for p in pts)
    bz1, bz2 = min(p[1] for p in pts), max(p[1] for p in pts)
    if a.cave in ("caves-friandises", "caves-patates"):
        cav = load_json(DATA, releve, "cavite.json" if a.cave == "caves-friandises" else "cave.json")
        lim = (cav["x"] - cav["ext"]["x"], cav["y"] - cav["ext"]["y"], cav["z"] - cav["ext"]["z"],
               cav["x"] + cav["ext"]["x"], cav["y"] + cav["ext"]["y"], cav["z"] + cav["ext"]["z"])
    else:
        lv = load_json(DATA, "caverne", "caverne.json")["level"]
        r = lv["radius"] + 8
        lim = (lv["x"] - r, lv["ymin"], lv["z"] - r, lv["x"] + r, lv["ymax"], lv["z"] + r)
    box = (max(lim[0], math.floor(bx1)), lim[1], max(lim[2], math.floor(bz1)),
           min(lim[3], math.ceil(bx2)), lim[4], min(lim[5], math.ceil(bz2)))
    vol = (box[3] - box[0] + 1) * (box[4] - box[1] + 1) * (box[5] - box[2] + 1)
    nom = a.nom or f"{a.cave}-{sx}_{sz}"
    print(f"sujet  : ({sx}, {sy}, {sz})  (sol à {sy0} + {a.hauteur})")
    print(f"œil    : ({eye[0]}, {eye[1]}, {eye[2]})  sur {n} à {h}, distance {math.hypot(x - sx, z - sz):.0f}")
    print(f"zone   : ({box[0]}, {box[1]}, {box[2]}) → ({box[3]}, {box[4]}, {box[5]}), {vol / 1e6:.1f} millions de nœuds")
    crea = " creatures=1" if a.cave in ("caves-friandises", "caves-patates") else ""
    print("export :")
    print(f"  .claude/sim/sim.sh run vue x1={box[0]} y1={box[1]} z1={box[2]} x2={box[3]} y2={box[4]} z2={box[5]}"
          f"{crea} sortie=vue-{nom}")
    print(f"  python3 .claude/outils/vue.py atlas data/vue-{nom}")
    print("rendu :")
    print(f"  node .claude/outils/camera.mjs data/vue-{nom} --oeil {eye[0]},{eye[1]},{eye[2]} --regard {sx},{sy},{sz}"
          f" --sortie guide/images/{a.cave}-f12-{nom.split('-')[-1]}.png")


# --------------------------------------------------------------------------- atlas

CUBE = {None, "normal", "allfaces", "allfaces_optional", "glasslike", "glasslike_framed",
        "glasslike_framed_optional", "plantlike_rooted"}
ALPHA = {"allfaces", "allfaces_optional", "glasslike", "glasslike_framed", "glasslike_framed_optional"}


def first_frame(img):
    """Première image d'une texture animée (bande verticale), réduite à 32 px au plus."""
    if not img:
        return None
    w, h, px = img
    if h > w and h % w == 0:
        px, h = px[:w], w
        img = (w, h, px)
    if w > 32:
        img = tx.scale_to(img, 32, 32 * h // w)
    return img


def pack(img):
    if not img:
        return None
    w, h, px = img
    raw = bytearray()
    for row in px:
        for r, g, b, al in row:
            raw += bytes((r, g, b, al))
    return {"w": w, "h": h, "rgba": base64.b64encode(bytes(raw)).decode()}


def has_holes(img):
    return bool(img) and any(p[3] < 128 for row in img[2] for p in row)


def node_entry(name, d):
    if name in ("air", "ignore") or not d or d.get("drawtype") == "airlike":
        return {"name": name, "type": "air"}
    dt = d.get("drawtype")
    tiles = tx.tiles_of(d)
    faces = [first_frame(tx.compose(tx.face(tiles, i))) if tiles else None for i in range(6)]
    if not any(faces):
        return {"name": name, "type": "air", "note": "sans texture"}
    faces = [f or next(x for x in faces if x) for f in faces]
    e = {"name": name, "faces": [pack(f) for f in faces]}
    if dt in ("liquid", "flowingliquid"):
        alpha = sum(p[3] for p in (pix for row in faces[0][2] for pix in row)) / (255 * faces[0][0] * faces[0][1])
        e.update(type="liquide", opacite=1.0 if "lava" in name else (alpha if alpha < 0.98 else 0.72),
                 lumineux="lava" in name)
    elif dt in ("plantlike", "firelike", "torchlike") or (dt == "mesh" and not d.get("walkable", True)):
        e["type"] = "plante"
    elif dt == "signlike":
        e["type"] = "plaque"
    elif dt == "nodebox":
        nb = d.get("node_box") or {}
        boxes = nb.get("fixed") if isinstance(nb, dict) and nb.get("type") == "fixed" else None
        if isinstance(boxes, list) and boxes and isinstance(boxes[0], (int, float)):
            boxes = [boxes]
        if boxes:
            e.update(type="boites", boites=[b for b in boxes if isinstance(b, list) and len(b) == 6])
        else:
            e["type"] = "cube"
        e["transparent"] = True
    else:
        e["type"] = "cube"
        e["transparent"] = dt in ALPHA or has_holes(faces[0])
    return e


def load_obj(path):
    """Maillage OBJ comme le lit Luanti (X inversé) : sommets, uv, triangles."""
    vs, vts, verts, tris = [], [], [], []
    for line in open(path, encoding="utf-8", errors="replace"):
        p = line.split()
        if not p:
            continue
        if p[0] == "v":
            vs.append((-float(p[1]), float(p[2]), float(p[3])))
        elif p[0] == "vt":
            vts.append((float(p[1]), 1 - float(p[2])))
        elif p[0] == "f":
            idx = []
            for q in p[1:]:
                parts = q.split("/")
                vi = int(parts[0]) - 1
                ti = int(parts[1]) - 1 if len(parts) > 1 and parts[1] else 0
                verts.append(vs[vi] + (vts[ti] if vts else (0, 0)))
                idx.append(len(verts) - 1)
            for k in range(1, len(idx) - 1):
                tris.append((idx[0], idx[k], idx[k + 1]))
    return verts, tris


def model_entry(mesh, texture, models):
    path = models.get(mesh)
    if not path:
        return None
    img = tx.compose(texture) if texture else None
    if not img:
        return None
    if mesh.endswith(".b3d"):
        nodes = modele.read_b3d(path)
        pos = modele.skin(nodes, 0)
        uv = [v[3:5] for v in nodes[0]["mesh"]["verts"]]
        tris = nodes[0]["mesh"]["tris"]
        verts = [p + tuple(t) for p, t in zip(pos, uv)]
    elif mesh.endswith(".obj"):
        verts, tris = load_obj(path)
    else:
        return None
    flat = [round(c, 4) for v in verts for c in v[:5]]
    return {"sommets": flat, "triangles": [i for t in tris for i in t], "texture": pack(img)}


def cmd_atlas(a):
    vue = load_json(a.dossier, "vue.json")
    defs = {d["name"]: d for d in load_json(DATA, "inventaire", "lexique.json")}
    defs.update({d["name"]: d for d in load_json(DATA, "inventaire", "objets.json")})
    noeuds = [node_entry(n, defs.get(n)) for n in vue["names"]]
    models = {}
    for d in tx.mod_dirs():
        md = os.path.join(d, "models")
        if os.path.isdir(md):
            for f in os.listdir(md):
                models.setdefault(f, os.path.join(md, f))
    modeles, missing = {}, set()
    vue["creatures"] = vue.get("creatures") or []
    for c in vue["creatures"]:
        key = f"{c.get('mesh')}|{c.get('texture')}"
        if key not in modeles and key not in missing:
            m = model_entry(c.get("mesh") or "", c.get("texture"), models)
            if m:
                modeles[key] = m
            else:
                missing.add(key)
        c["modele"] = key if key in modeles else None
    cave = ("paleocaves" if any(n.startswith("paleocave:") for n in vue["names"]) else
            "caves-patates" if any(n.startswith("cavepatate:") for n in vue["names"]) else "caves-friandises")
    hotbar = a.hotbar.split(",") if a.hotbar else HOTBARS[cave]
    icons_dir = os.path.join(ROOT, "guide", "images", "icones")
    hud = {
        "barre": pack(tx.compose("gui_hotbar.png")),
        "barre_choisie": pack(tx.compose("gui_hotbar_selected.png")),
        "coeur": pack(tx.png_read("/Applications/luanti.app/Contents/Resources/textures/base/pack/heart.png"))
        if os.path.exists("/Applications/luanti.app/Contents/Resources/textures/base/pack/heart.png") else None,
        "objets": [pack(tx.png_read(os.path.join(icons_dir, n.replace(":", "__") + ".png")))
                   if os.path.exists(os.path.join(icons_dir, n.replace(":", "__") + ".png")) else None
                   for n in hotbar],
    }
    out = {"cave": cave, "ambiance": AMBIANCES[cave], "noeuds": noeuds, "creatures": vue.get("creatures", []),
           "modeles": modeles, "hud": hud}
    path = os.path.join(a.dossier, "atlas.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)
    kinds = {}
    for e in noeuds:
        kinds[e["type"]] = kinds.get(e["type"], 0) + 1
    print(f"{path} : {len(noeuds)} blocs ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}), "
          f"{len(modeles)} modèles de créatures, {sum(1 for c in out['creatures'] if c.get('modele'))}/"
          f"{len(out['creatures'])} créatures rendues, ambiance {cave}")
    if missing:
        print("  modèles non rendus :", ", ".join(sorted(missing)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cadrer")
    c.add_argument("--cave", choices=["caves-friandises", "paleocaves", "caves-patates"], required=True)
    c.add_argument("--sujet", required=True, help="X,Z du sujet")
    c.add_argument("--hauteur", type=float, default=5, help="hauteur du point visé au-dessus du sol du sujet")
    c.add_argument("--distance", type=float, default=40)
    c.add_argument("--azimut", type=float, default=180, help="direction sujet -> œil, degrés depuis le nord")
    c.add_argument("--portee", type=float, default=190)
    c.add_argument("--nom", help="nom court de la vue (dossier data/vue-<nom>)")
    c.set_defaults(func=cmd_cadrer)
    t = sub.add_parser("atlas")
    t.add_argument("dossier")
    t.add_argument("--hotbar", help="objets de la barre, séparés par des virgules")
    t.set_defaults(func=cmd_atlas)
    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
