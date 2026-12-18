#!/usr/bin/env python3
"""« Photos » des caves à partir des relevés du simulateur (data/<scénario>/coupe_*.json, carte.json).

  coupe : vue en coupe verticale, chaque nœud peint avec sa vraie texture (réduite à `echelle` pixels),
          l'air éclairé en blanc chaud, l'air sombre en gris ; un liseré d'encre souligne les parois.
  carte : plan du sol vu de dessus (couleur du dessus de chaque nœud), ombré par le relief.

Usage :
  python3 .claude/outils/photo.py coupe data/cavite/coupe_z.json guide/images/caves-friandises-coupe.png
          [--echelle 3] [--recadrer] [--air "#d8e8cf"] [--pleine-lumiere 13]
  python3 .claude/outils/photo.py carte data/cavite/carte.json guide/images/caves-friandises-plan.png
          [--echelle 2]
--recadrer retire les rangées et colonnes de roche pleine au bord (la cave remplit alors l'image).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textures as tx  # noqa: E402

ROOT = tx.ROOT
PAPER_LIT = (246, 238, 220)      # air bien éclairé
PAPER_DARK = (120, 112, 100)     # air sombre
INK = (58, 42, 30)

_DEFS = None


def defs():
    """Définitions des nœuds (data/inventaire/objets.json) complétées par les nœuds courants du jeu."""
    global _DEFS
    if _DEFS is None:
        _DEFS = {}
        path = os.path.join(ROOT, "data", "inventaire", "objets.json")
        if os.path.exists(path):
            for d in json.load(open(path, encoding="utf-8")):
                _DEFS[d["name"]] = d
    return _DEFS


def node_tiles(name):
    """Liste des tuiles d'un nœud : objets.json, sinon devinée (« mod:nom » -> « mod_nom.png »)."""
    d = defs().get(name)
    if d:
        tiles = tx.tiles_of(d)
        if tiles:
            return tiles, d.get("drawtype"), d.get("liquidtype")
    mod, _, base = name.partition(":")
    guesses = [f"{mod}_{base}.png", f"{base}.png", f"default_{base}.png"]
    for g in guesses:
        if g in tx.texture_index():
            liquid = "source" if base.endswith("_source") or base.endswith("water") else None
            return [g], None, liquid
    # quelques nœuds de Minetest Game au nom irrégulier
    special = {"default:water_source": "default_water.png", "default:lava_source": "default_lava.png",
               "default:river_water_source": "default_river_water.png", "default:dirt_with_grass":
               "default_grass.png", "default:stone_with_coal": "default_stone.png^default_mineral_coal.png",
               "default:stone_with_iron": "default_stone.png^default_mineral_iron.png"}
    if name in special:
        return [special[name]], None, "source" if "water" in name or "lava" in name else None
    return [], None, None


_PALETTE = {}


def node_look(name, which):
    """(image, couleur moyenne, est_vide, est_liquide) pour un nœud ; which = 'cote' ou 'dessus'."""
    key = (name, which)
    if key in _PALETTE:
        return _PALETTE[key]
    if name in ("air", "ignore"):
        res = (None, None, True, False)
    else:
        tiles, drawtype, liquid = node_tiles(name)
        if drawtype == "airlike":
            res = (None, None, True, False)
        else:
            spec = tx.face(tiles, 0 if which == "dessus" else 2) if tiles else None
            img = tx.compose(spec) if spec else None
            res = (img, tx.average(img) or (128, 128, 128), False, bool(liquid))
    _PALETTE[key] = res
    return res


def crop_bounds(rows, names, margin=4):
    """Bornes (y0, y1, x0, x1) qui retirent la roche pleine autour du vide."""
    void = {i for i, n in enumerate(names) if node_look(n, "cote")[2]}
    ys = [y for y, row in enumerate(rows) if any(v in void for v in row)]
    xs = [x for x in range(len(rows[0])) if any(row[x] in void for row in rows)]
    if not ys or not xs:
        return 0, len(rows) - 1, 0, len(rows[0]) - 1
    return (max(0, ys[0] - margin), min(len(rows) - 1, ys[-1] + margin),
            max(0, xs[0] - margin), min(len(rows[0]) - 1, xs[-1] + margin))


def cmd_coupe(args):
    s = json.load(open(args.json, encoding="utf-8"))
    rows, names, light = s["rows"], s["names"], s.get("light")
    y0, y1, x0, x1 = (crop_bounds(rows, names) if args.recadrer else (0, len(rows) - 1, 0, len(rows[0]) - 1))
    k = args.echelle
    W, H = (x1 - x0 + 1) * k, (y1 - y0 + 1) * k
    out = [[(0, 0, 0, 255)] * W for _ in range(H)]
    looks = [node_look(n, "cote") for n in names]
    air = tx.parse_hex(args.air)[:3]
    for yy in range(y0, y1 + 1):
        for xx in range(x0, x1 + 1):
            img, avg, empty, liquid = looks[rows[yy][xx]]
            if empty:
                # les lumières invisibles (airlike) comptent comme de l'air bien éclairé
                lv = light[yy][xx] if light and names[rows[yy][xx]] == "air" else 14
                t = min(1, lv / args.pleine_lumiere)
                base = tuple(round(PAPER_DARK[c] + (air[c] - PAPER_DARK[c]) * t) for c in range(3))
            for j in range(k):
                for i in range(k):
                    if empty:
                        col = base
                    else:
                        w, h, px = img if img else (1, 1, [[avg + (255,)]])
                        r, g, b, a = px[(j * h) // k][(i * w) // k]
                        if a < 128:
                            r, g, b = avg
                        if liquid:  # liquides : un peu transparents sur le fond clair
                            r, g, b = (r * 3 + air[0]) // 4, (g * 3 + air[1]) // 4, (b * 3 + air[2]) // 4
                        col = (r, g, b)
                    out[(yy - y0) * k + j][(xx - x0) * k + i] = col + (255,)
    # liseré d'encre entre le vide et la matière
    void = [[looks[v][2] for v in row[x0:x1 + 1]] for row in rows[y0:y1 + 1]]
    for yy in range(len(void)):
        for xx in range(len(void[0])):
            if void[yy][xx]:
                continue
            edge = any(0 <= yy + dy < len(void) and 0 <= xx + dx < len(void[0]) and void[yy + dy][xx + dx]
                       for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)))
            if edge:
                for j in range(k):
                    for i in range(k):
                        r, g, b, _ = out[yy * k + j][xx * k + i]
                        out[yy * k + j][xx * k + i] = ((r + INK[0]) // 2, (g + INK[1]) // 2, (b + INK[2]) // 2, 255)
    tx.png_write(args.sortie, W, H, out)
    print(f"{args.sortie} : {W}×{H} px, {x1 - x0 + 1}×{y1 - y0 + 1} nœuds "
          f"(horizontale {s.get('horizontale')} de {s['h_min'] + x0} à {s['h_min'] + x1}, "
          f"y de {s['y_max'] - y1} à {s['y_max'] - y0})")


def cmd_carte(args):
    m = json.load(open(args.json, encoding="utf-8"))
    rows, heights, names = m["rows"], m["heights"], m["names"]
    k = args.echelle
    H, W = len(rows), len(rows[0])
    looks = [node_look(n, "dessus") for n in names]
    valid = [h for row in heights for h in row if h != -1]
    hmin, hmax = (min(valid), max(valid)) if valid else (0, 1)
    out = [[(0, 0, 0, 255)] * (W * k) for _ in range(H * k)]
    for z in range(H):
        for x in range(W):
            v = rows[z][x]
            if v == -1:
                col = (92, 84, 74)  # roche pleine
            else:
                img, avg, _, liquid = looks[v]
                h = heights[z][x]
                # ombrage : pente vers le nord-ouest éclairée
                hn = heights[z - 1][x] if z > 0 and heights[z - 1][x] != -1 else h
                hw = heights[z][x - 1] if x > 0 and heights[z][x - 1] != -1 else h
                slope = (h - hn) + (h - hw)
                shade = 1.0 + max(-0.35, min(0.35, slope * 0.08))
                alt = 0.85 + 0.15 * (h - hmin) / max(1, hmax - hmin)
                f = shade * (1 if liquid else alt)
                col = tuple(max(0, min(255, round(c * f))) for c in avg)
            for j in range(k):
                for i in range(k):
                    out[z * k + j][x * k + i] = col + (255,)
    tx.png_write(args.sortie, W * k, H * k, out)
    print(f"{args.sortie} : {W * k}×{H * k} px, x {m['x_min']}..{m['x_max']}, z {m['z_min']}..{m['z_max']} "
          f"(nord en haut), sol de {hmin} à {hmax}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("coupe")
    c.add_argument("json")
    c.add_argument("sortie")
    c.add_argument("--echelle", type=int, default=3)
    c.add_argument("--recadrer", action="store_true")
    c.add_argument("--air", default="#f6eedc", help="couleur de l'air éclairé (ex. #d8e8cf : brume verte)")
    c.add_argument("--pleine-lumiere", dest="pleine_lumiere", type=int, default=13,
                   help="niveau de lumière rendu comme l'air le plus clair (Caves patates : 12, leur lumière "
                        "invisible en grille laisse l'air à 12 ou 13)")
    c.set_defaults(func=cmd_coupe)
    m = sub.add_parser("carte")
    m.add_argument("json")
    m.add_argument("sortie")
    m.add_argument("--echelle", type=int, default=2)
    m.set_defaults(func=cmd_carte)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
