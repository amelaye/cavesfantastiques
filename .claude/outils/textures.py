#!/usr/bin/env python3
"""Textures Luanti en Python pur (sans PIL) : lecture/écriture PNG, composition des textures
(« a.png^b.png », [colorize, [multiply, [transform, [opacity), couleur moyenne, et icônes
d'inventaire (cube isométrique pour les blocs, image plate pour les objets et les plantes).

Usage en ligne de commande :
  python3 .claude/outils/textures.py icones [--objets data/inventaire/objets.json]
          [--sortie guide/images/icones] [--taille 32]
      -> une icône PNG par objet que le guide montre (guide/donnees/references.json) + icones.json
  python3 .claude/outils/textures.py voir "friandises_chocolate.png^[colorize:#ff0000:80" sortie.png

Les textures sont cherchées dans les dossiers textures/ des mods de .claude/sim/sim.conf et des
mods du jeu (Minetest Game). Lecture PNG reprise de l'outil pixelart.py du mod Cavepatate.
"""
import argparse
import json
import os
import struct
import sys
import zlib

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
USER_DIR = os.path.expanduser("~/Library/Application Support/minetest")

# --------------------------------------------------------------------------- PNG


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def png_read(path):
    """(largeur, hauteur, rangées de tuples RGBA). Types 0/2/3/4/6, profondeurs 1-16, non entrelacé."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} : pas un PNG")
    pos, idat, palette, trns = 8, b"", [], None
    width = height = depth = ctype = interlace = None
    while pos < len(data):
        length, tag = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif tag == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif tag == b"tRNS":
            trns = body
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
    if interlace:
        raise ValueError(f"{path} : PNG entrelacé non supporté")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    bpp = max(1, channels * depth // 8)
    stride = (width * channels * depth + 7) // 8
    raw = zlib.decompress(idat)
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(height):
        ftype = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if ftype == 1:
                line[x] = (line[x] + a) & 0xFF
            elif ftype == 2:
                line[x] = (line[x] + b) & 0xFF
            elif ftype == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                line[x] = (line[x] + _paeth(a, b, c)) & 0xFF
        rows.append(line)
        prev = line

    def samples(line):
        if depth == 8:
            return list(line)
        if depth == 16:
            return [line[k] for k in range(0, len(line), 2)]
        out, mask = [], (1 << depth) - 1
        for byte in line:
            for shift in range(8 - depth, -1, -depth):
                out.append((byte >> shift) & mask)
        return out

    scale = 255 // ((1 << depth) - 1) if depth < 8 else 1
    pixels = []
    for line in rows:
        s = samples(line)
        row = []
        for x in range(width):
            if ctype == 3:
                idx = s[x]
                r, g, b = palette[idx]
                a = trns[idx] if trns is not None and idx < len(trns) else 255
            elif ctype == 0:
                r = g = b = s[x] * scale
                a = 255
            elif ctype == 4:
                r = g = b = s[2 * x]
                a = s[2 * x + 1]
            elif ctype == 2:
                r, g, b = s[3 * x:3 * x + 3]
                a = 255
            else:
                r, g, b, a = s[4 * x:4 * x + 4]
            row.append((r, g, b, a))
        pixels.append(row)
    return width, height, pixels


def png_bytes(width, height, pixels):
    raw = bytearray()
    for row in pixels:
        raw.append(0)
        for r, g, b, a in row:
            raw += bytes((r, g, b, a))

    def chunk(tag, body):
        c = struct.pack(">I", len(body)) + tag + body
        return c + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def png_write(path, width, height, pixels):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png_bytes(width, height, pixels))


# --------------------------------------------------------------------------- index des textures


def mod_dirs():
    """Dossiers des mods : ceux de sim.conf, puis ceux du jeu Minetest Game."""
    dirs = []
    conf = os.path.join(ROOT, ".claude", "sim", "sim.conf")
    with open(conf, encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].split()
            if len(line) >= 3:
                path = os.path.expanduser(" ".join(line[2:]))
                path = path if os.path.isabs(path) else os.path.join(ROOT, path)
                if os.path.isdir(path):
                    dirs.append(os.path.normpath(path))
    game = os.path.join(USER_DIR, "games", "minetest_game", "mods")
    if os.path.isdir(game):
        dirs += [os.path.join(game, d) for d in sorted(os.listdir(game))]
    return dirs


_INDEX = None


def texture_index():
    global _INDEX
    if _INDEX is None:
        _INDEX = {}
        for d in mod_dirs():
            for base, _, files in os.walk(d):
                if "/.git" in base or "/.claude" in base:
                    continue
                for name in files:
                    if name.endswith(".png") and name not in _INDEX:
                        _INDEX[name] = os.path.join(base, name)
    return _INDEX


# --------------------------------------------------------------------------- composition

_CACHE = {}


def blank(w=16, h=16):
    return w, h, [[(0, 0, 0, 0)] * w for _ in range(h)]


def load(name):
    path = texture_index().get(name)
    if not path:
        return None
    if path not in _CACHE:
        try:
            _CACHE[path] = png_read(path)
        except Exception as e:  # PNG exotique : on l'ignore
            print(f"  (texture illisible {name} : {e})", file=sys.stderr)
            _CACHE[path] = None
    return _CACHE[path]


def scale_to(img, w, h):
    sw, sh, px = img
    if (sw, sh) == (w, h):
        return img
    return w, h, [[px[y * sh // h][x * sw // w] for x in range(w)] for y in range(h)]


def parse_hex(c):
    c = c.strip().lstrip("#")
    if len(c) in (3, 4):
        c = "".join(ch * 2 for ch in c)
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    a = int(c[6:8], 16) if len(c) >= 8 else 255
    return r, g, b, a


def overlay(base, top):
    w, h, bp = base
    top = scale_to(top, w, h)
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            r1, g1, b1, a1 = bp[y][x]
            r2, g2, b2, a2 = top[2][y][x]
            if a2 == 255 or a1 == 0:
                row.append((r2, g2, b2, a2) if a2 else (r1, g1, b1, a1))
            elif a2 == 0:
                row.append((r1, g1, b1, a1))
            else:
                t = a2 / 255
                row.append((round(r1 + (r2 - r1) * t), round(g1 + (g2 - g1) * t), round(b1 + (b2 - b1) * t),
                            max(a1, a2)))
        out.append(row)
    return w, h, out


def modifier(img, mod):
    w, h, px = img
    name, _, arg = mod.partition(":")
    if name == "colorize" or name == "multiply":
        parts = arg.split(":")
        r, g, b, a = parse_hex(parts[0])
        ratio = (int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else a) / 255
        out = []
        for row in px:
            nrow = []
            for (pr, pg, pb, pa) in row:
                if name == "multiply":
                    nrow.append((pr * r // 255, pg * g // 255, pb * b // 255, pa))
                else:
                    nrow.append((round(pr + (r - pr) * ratio), round(pg + (g - pg) * ratio),
                                 round(pb + (b - pb) * ratio), pa))
            out.append(nrow)
        return w, h, out
    if name == "opacity":
        k = int(arg or 255) / 255
        return w, h, [[(r, g, b, round(a * k)) for (r, g, b, a) in row] for row in px]
    if name == "brighten":
        return w, h, [[(r + (255 - r) // 2, g + (255 - g) // 2, b + (255 - b) // 2, a) for (r, g, b, a) in row]
                      for row in px]
    if name.startswith("transform"):
        t = name[len("transform"):]
        for op in [t[i:i + 3] if t[i] == "R" else t[i:i + 2] for i in range(len(t)) if t[i] in "RF"]:
            if op == "FX":
                px = [list(reversed(row)) for row in px]
            elif op == "FY":
                px = list(reversed(px))
            elif op.startswith("R"):
                turns = {"R90": 1, "R18": 2, "R27": 3}.get(op[:3], 0)
                for _ in range(turns):
                    px = [list(row) for row in zip(*px[::-1])]
        return len(px[0]), len(px), px
    return img  # modificateur inconnu : ignoré


def split_top(spec):
    """Découpe sur les ^ hors parenthèses."""
    parts, depth, cur = [], 0, ""
    for ch in spec:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "^" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return parts


def compose(spec):
    """Image (w, h, pixels) d'une chaîne de texture Luanti, ou None."""
    if isinstance(spec, dict):
        spec = spec.get("name") or spec.get("image") or ""
    if not spec or not isinstance(spec, str):
        return None
    img = None
    for part in split_top(spec):
        part = part.strip()
        if part.startswith("(") and part.endswith(")"):
            layer = compose(part[1:-1])
        elif part.startswith("["):
            if img is not None:
                img = modifier(img, part[1:])
            continue
        else:
            layer = load(part)
        if layer is None:
            continue
        img = layer if img is None else overlay(img, layer)
    return img


def average(img):
    """Couleur moyenne (r, g, b) pondérée par l'alpha, ou None si transparente."""
    if not img:
        return None
    tr = tg = tb = ta = 0
    for row in img[2]:
        for r, g, b, a in row:
            tr += r * a
            tg += g * a
            tb += b * a
            ta += a
    if ta == 0:
        return None
    return tr // ta, tg // ta, tb // ta


# --------------------------------------------------------------------------- icônes

FLAT = {"plantlike", "plantlike_rooted", "torchlike", "signlike", "firelike", "raillike", "mesh", "nodebox",
        "airlike", "fencelike"}


def tiles_of(defn):
    tiles = defn.get("tiles") or defn.get("tile_images") or []
    if isinstance(tiles, dict):
        tiles = [tiles[k] for k in sorted(tiles, key=lambda k: int(k))]
    return tiles if isinstance(tiles, list) else [tiles]


def face(tiles, i):
    if not tiles:
        return None
    return tiles[min(i, len(tiles) - 1)]


def iso_cube(top, left, right, a=32):
    """Cube isométrique (2a × 2a) : dessus, face gauche (-Z), face droite (+X), assombries."""
    size = 2 * a
    out = [[(0, 0, 0, 0)] * size for _ in range(size)]
    faces = []
    for img, shade in ((top, 1.0), (left, 0.82), (right, 0.64)):
        img = img or blank()
        faces.append((img, shade))

    def sample(img, u, v, shade):
        w, h, px = img
        x = min(w - 1, max(0, int(u * w)))
        y = min(h - 1, max(0, int(v * h)))
        r, g, b, al = px[y][x]
        return (round(r * shade), round(g * shade), round(b * shade), al)

    for py in range(size):
        for pxl in range(size):
            X, Y = pxl + 0.5, py + 0.5
            dx = X - a
            u = (2 * Y / a + dx / a) / 2
            v = (2 * Y / a - dx / a) / 2
            if 0 <= u < 1 and 0 <= v < 1:
                out[py][pxl] = sample(faces[0][0], u, v, faces[0][1])
                continue
            if X < a:
                u = X / a
                v = (Y - a / 2 - u * a / 2) / a
                if 0 <= u < 1 and 0 <= v < 1:
                    out[py][pxl] = sample(faces[1][0], u, v, faces[1][1])
            else:
                u = (X - a) / a
                v = (Y - a + u * a / 2) / a
                if 0 <= u < 1 and 0 <= v < 1:
                    out[py][pxl] = sample(faces[2][0], u, v, faces[2][1])
    return size, size, out


def icon(defn, a=32):
    """Icône (w, h, pixels) d'un objet ou d'un nœud de objets.json, ou None."""
    inv = defn.get("inventory_image")
    if inv:
        img = compose(inv)
        if img:
            return scale_to(img, 2 * a, 2 * a)
    tiles = tiles_of(defn)
    if defn.get("type") == "node" and defn.get("drawtype") not in FLAT:
        top = compose(face(tiles, 0))
        if top:
            return iso_cube(top, compose(face(tiles, 5)) or top, compose(face(tiles, 2)) or top, a)
    img = compose(face(tiles, 0)) if tiles else None
    return scale_to(img, 2 * a, 2 * a) if img else None


def safe_name(name):
    return name.replace(":", "__")


def cmd_icones(args):
    with open(args.objets, encoding="utf-8") as f:
        objets = json.load(f)
    if args.lexique and os.path.exists(args.lexique):  # définitions des objets des autres mods
        names = {d["name"] for d in objets}
        objets += [d for d in json.load(open(args.lexique, encoding="utf-8")) if d["name"] not in names]
    # seulement les objets que le guide montre (guide/donnees/references.json, écrit par donnees.py)
    if not os.path.exists(args.references):
        sys.exit(f"{args.references} absent : lancer d'abord python3 .claude/outils/donnees.py")
    wanted = set(json.load(open(args.references, encoding="utf-8")))
    objets = [d for d in objets if d["name"] in wanted]
    os.makedirs(args.sortie, exist_ok=True)
    manifest, missing = {}, []
    for d in objets:
        img = icon(d, args.taille // 2)
        if not img:
            missing.append(d["name"])
            continue
        fname = safe_name(d["name"]) + ".png"
        png_write(os.path.join(args.sortie, fname), *img)
        manifest[d["name"]] = fname
    # retire les icônes d'objets que le guide ne montre plus
    for f in os.listdir(args.sortie):
        if f.endswith(".png") and f not in manifest.values():
            os.remove(os.path.join(args.sortie, f))
    with open(os.path.join(args.sortie, "icones.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"{len(manifest)} icônes dans {args.sortie}" + (f", {len(missing)} sans texture" if missing else ""))
    if missing:
        print("  sans texture :", " ".join(missing[:30]) + (" ..." if len(missing) > 30 else ""))


def cmd_voir(args):
    img = compose(args.spec)
    if not img:
        sys.exit(f"texture introuvable : {args.spec}")
    png_write(args.sortie, *scale_to(img, img[0] * 8, img[1] * 8))
    print(args.sortie, "couleur moyenne", average(img))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("icones")
    a.add_argument("--objets", default=os.path.join(ROOT, "data", "inventaire", "objets.json"))
    a.add_argument("--sortie", default=os.path.join(ROOT, "guide", "images", "icones"))
    a.add_argument("--lexique", default=os.path.join(ROOT, "data", "inventaire", "lexique.json"))
    a.add_argument("--references", default=os.path.join(ROOT, "guide", "donnees", "references.json"))
    a.add_argument("--taille", type=int, default=32)
    a.set_defaults(func=cmd_icones)
    v = sub.add_parser("voir")
    v.add_argument("spec")
    v.add_argument("sortie")
    v.set_defaults(func=cmd_voir)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
