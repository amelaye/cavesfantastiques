#!/usr/bin/env python3
"""Portraits des créatures (modèles B3D) pour le guide. Adapté de l'aperçu B3D du mod Cavepatate,
avec les rotations de repos des os (exports Blender de PaleoTest).

  python3 .claude/outils/modele.py portraits   -> guide/images/creatures/<mod>__<nom>.png

Aperçu d'un modèle B3D animé : rendu logiciel (Python pur, sans PIL) en planche PNG.

Usage :
  python3 .claude/models_src/preview.py MODELE.b3d TEXTURE.png[^CALQUE.png...] \\
      [--frames 0,55,112,160] [--views front,side,34,back,top] [--scale 6] [--out PLANCHE.png]

Lit le fichier B3D tel que l'écrit write_b3d (gen_fun_fry.py) : sommets, triangles, os,
poids et clés. Il l'anime comme Irrlicht (os : position de la clé, puis rotation
transposée), éclaire chaque face, et rend en projection orthogonale avec z-buffer et
alpha testé (comme Luanti avec use_texture_alpha = false). Une ligne par image, une
colonne par vue. La texture peut empiler des calques (« a.png^b.png »), comme en jeu.
"""
import argparse
import importlib.util
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import textures as pixelart  # noqa: E402  (png_read, png_write du guide)
ROOT = pixelart.ROOT


# --- Lecture du B3D ---------------------------------------------------------------

def chunks(data, pos, end):
    while pos + 8 <= end:
        tag = data[pos:pos + 4].decode()
        size = struct.unpack_from("<i", data, pos + 4)[0]
        yield tag, pos + 8, pos + 8 + size
        pos += 8 + size


def read_node(data, start, end, parent, out):
    name_end = data.index(b"\0", start)
    name = data[start:name_end].decode()
    pos = name_end + 1
    px, py, pz, _, _, _, qw, qx, qy, qz = struct.unpack_from("<10f", data, pos)
    pos += 40
    node = {"name": name, "parent": parent, "pos": (px, py, pz), "rot": (qw, qx, qy, qz), "weights": [], "keys": {}}
    out.append(node)
    for tag, s, e in chunks(data, pos, end):
        if tag == "MESH":
            p = s + 4
            for t2, s2, e2 in chunks(data, p, e):
                if t2 == "VRTS":
                    flags, nsets, nfloats = struct.unpack_from("<3i", data, s2)
                    stride = 4 * (3 + (3 if flags & 1 else 0) + (4 if flags & 2 else 0) + nsets * nfloats)
                    verts = []
                    for q in range(s2 + 12, e2, stride):
                        x, y, z = struct.unpack_from("<3f", data, q)
                        u, v = struct.unpack_from("<2f", data, q + stride - 8)
                        verts.append((x, y, z, u, v))
                    out_mesh = out[0].setdefault("mesh", {})
                    out_mesh["verts"] = verts
                elif t2 == "TRIS":
                    tris = [struct.unpack_from("<3i", data, q) for q in range(s2 + 4, e2, 12)]
                    out[0].setdefault("mesh", {}).setdefault("tris", []).extend(tris)
        elif tag == "BONE":
            node["weights"] = [struct.unpack_from("<if", data, q) for q in range(s, e, 8)]
        elif tag == "KEYS":
            flags = struct.unpack_from("<i", data, s)[0]
            stride = 4 + (12 if flags & 1 else 0) + (12 if flags & 2 else 0) + (16 if flags & 4 else 0)
            for q in range(s + 4, e, stride):
                frame = struct.unpack_from("<i", data, q)[0]
                r = q + 4
                key = {}
                if flags & 1:
                    key["pos"] = struct.unpack_from("<3f", data, r)
                    r += 12
                if flags & 2:
                    r += 12
                if flags & 4:
                    key["rot"] = struct.unpack_from("<4f", data, r)
                node["keys"][frame] = key
        elif tag == "NODE":
            read_node(data, s, e, out.index(node), out)
    return node


def read_b3d(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:4] == b"BB3D", path
    nodes = []
    for tag, s, e in chunks(data, 12, len(data)):
        if tag == "NODE":
            read_node(data, s, e, None, nodes)
    return nodes


# --- Animation --------------------------------------------------------------------

def quat_matrix(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]


def transpose(m):
    return [[m[j][i] for j in range(3)] for i in range(3)]


def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def apply(m, v):
    return tuple(sum(m[i][k] * v[k] for k in range(3)) for i in range(3))


def skin(nodes, frame, rest_rot=True):
    """Sommets animés pour l'image `frame` (0-based). Chaque os : position et rotation de repos
    (exports Blender), remplacées par celles de la clé de l'image quand elle en a."""
    verts = nodes[0]["mesh"]["verts"]
    bind, anim = {}, {}
    for i, n in enumerate(nodes):
        key = n["keys"].get(frame + 1, {})
        q0 = n["rot"] if rest_rot else (1, 0, 0, 0)
        rr = transpose(quat_matrix(q0))
        ar = transpose(quat_matrix(key.get("rot", q0)))
        ap = key.get("pos", n["pos"])
        if n["parent"] is None:
            bind[i], anim[i] = (rr, n["pos"]), (ar, ap)
        else:
            br, bp = bind[n["parent"]]
            bind[i] = (mat_mul(br, rr), tuple(a + b for a, b in zip(bp, apply(br, n["pos"]))))
            pr, pp = anim[n["parent"]]
            anim[i] = (mat_mul(pr, ar), tuple(a + b for a, b in zip(pp, apply(pr, ap))))
    out = [None] * len(verts)
    for i, n in enumerate(nodes):
        br, bp = bind[i]
        inv = transpose(br)
        r, p = anim[i]
        for vi, _ in n["weights"]:
            x, y, z = verts[vi][:3]
            local = apply(inv, (x - bp[0], y - bp[1], z - bp[2]))
            out[vi] = tuple(a + b for a, b in zip(p, apply(r, local)))
    for vi in range(len(out)):
        if out[vi] is None:
            out[vi] = verts[vi][:3]
    return out


# --- Rendu ------------------------------------------------------------------------

VIEWS = {"front": (0, 10), "side": (90, 10), "34": (35, 22), "back": (180, 10), "top": (20, 60),
         "left": (-90, 10)}
BG = (232, 226, 214, 255)
GROUND = (204, 196, 182, 255)


def load_texture(spec):
    """Texture d'un modèle : chemin absolu, ou chaîne de texture Luanti (cherchée dans les mods)."""
    if os.path.isabs(spec):
        return pixelart.png_read(spec)
    img = pixelart.compose(spec)
    if not img:
        raise FileNotFoundError(f"texture introuvable : {spec}")
    return img


def fit_scale(nodes, frame, size, views):
    """Échelle (pixels par unité) pour que le modèle occupe ~80 % de l'image dans toutes les vues."""
    pos = skin(nodes, frame)
    xs, ys, zs = zip(*pos)
    extent = max(max(xs) - min(xs), max(zs) - min(zs), (max(ys) - min(ys)) * 1.4) or 1
    return 0.8 * size / extent


def placed(nodes, frame, offset=(0, 0, 0), k=1.0):
    """Sommets animés d'une pièce, mis à l'échelle k puis décalés (unités du modèle)."""
    return [(x * k + offset[0], y * k + offset[1], z * k + offset[2]) for x, y, z in skin(nodes, frame)]


def render(nodes, tex, frame, view, size, scale, parts=None):
    """Rendu d'un modèle ; `parts` : liste de (nœuds, texture, sommets placés) rendus dans le même z-buffer
    (le Tuberculon : sa tête et ses anneaux)."""
    parts = parts or [(nodes, tex, skin(nodes, frame))]
    allpos = [p for _, _, ps in parts for p in ps]
    yaw, pitch = (math.radians(a) for a in VIEWS[view])
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)

    def cam(p):
        # caméra devant le modèle (côté +Z) qui tourne de `yaw` autour de lui vers sa droite
        x, y, z = p
        x1 = x * cy - z * sy
        z1 = x * sy + z * cy
        y2 = y * cp - z1 * sp
        z2 = y * sp + z1 * cp
        return x1, y2, z2

    W = H = size
    zbuf = [[-1e9] * W for _ in range(H)]
    img = [[BG] * W for _ in range(H)]
    ox, oy = W / 2, H * 0.78
    oy += min(p[1] for p in allpos) * scale
    if len(parts) > 1:  # plusieurs pièces : cadrer leur ensemble tel que la caméra le voit
        xs, ys = zip(*[cam(p)[:2] for p in allpos])
        scale = 0.88 * W / max(max(xs) - min(xs), (max(ys) - min(ys)) * 1.25)
        ox = W / 2 - (min(xs) + max(xs)) / 2 * scale
        oy = H * 0.86 + min(ys) * scale
    # sol : une ligne
    for x in range(W):
        for y in range(int(oy), H):
            img[y][x] = GROUND
    light = (0.35, 0.8, 0.5)
    ln = math.sqrt(sum(c * c for c in light))
    light = tuple(c / ln for c in light)
    for pnodes, ptex, pos in parts:
        raster(pnodes, ptex, pos, cam, scale, ox, oy, W, H, zbuf, img, light)
    return img


def raster(nodes, tex, pos, cam, scale, ox, oy, W, H, zbuf, img, light):
    tw, th, tpx = tex
    verts = nodes[0]["mesh"]["verts"]
    tris = nodes[0]["mesh"]["tris"]
    for a, b, c in tris:
        pa, pb, pc = (cam(pos[i]) for i in (a, b, c))
        # normale dans l'espace caméra
        ux, uy, uz = (pb[k] - pa[k] for k in range(3))
        vx, vy, vz = (pc[k] - pa[k] for k in range(3))
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
        if nz / nl <= 0:
            continue                                        # face arrière
        shade = 0.55 + 0.45 * max(0.0, (nx * light[0] + ny * light[1] + nz * light[2]) / nl)
        sa = (ox + pa[0] * scale, oy - pa[1] * scale)
        sb = (ox + pb[0] * scale, oy - pb[1] * scale)
        sc = (ox + pc[0] * scale, oy - pc[1] * scale)
        x0 = max(0, int(min(sa[0], sb[0], sc[0])))
        x1 = min(W - 1, int(max(sa[0], sb[0], sc[0])) + 1)
        y0 = max(0, int(min(sa[1], sb[1], sc[1])))
        y1 = min(H - 1, int(max(sa[1], sb[1], sc[1])) + 1)
        den = (sb[1] - sc[1]) * (sa[0] - sc[0]) + (sc[0] - sb[0]) * (sa[1] - sc[1])
        if abs(den) < 1e-9:
            continue
        ua, va = verts[a][3:5]
        ub, vb = verts[b][3:5]
        uc, vc = verts[c][3:5]
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px_, py_ = x + 0.5, y + 0.5
                w1 = ((sb[1] - sc[1]) * (px_ - sc[0]) + (sc[0] - sb[0]) * (py_ - sc[1])) / den
                w2 = ((sc[1] - sa[1]) * (px_ - sc[0]) + (sa[0] - sc[0]) * (py_ - sc[1])) / den
                w3 = 1 - w1 - w2
                if w1 < -1e-6 or w2 < -1e-6 or w3 < -1e-6:
                    continue
                z = w1 * pa[2] + w2 * pb[2] + w3 * pc[2]
                if z <= zbuf[y][x]:
                    continue
                u = w1 * ua + w2 * ub + w3 * uc
                v = w1 * va + w2 * vb + w3 * vc
                tx = min(tw - 1, max(0, int(u * tw)))
                ty = min(th - 1, max(0, int(v * th)))
                col = tpx[ty][tx]
                if col[3] < 128:
                    continue
                zbuf[y][x] = z
                img[y][x] = tuple(min(255, int(ch * shade)) for ch in col[:3]) + (255,)


def tuberculon_parts(head_nodes, head_tex, models, frame=0):
    """Le Tuberculon : sa tête suivie de ses anneaux, comme en jeu (Cavepatate src/tuberculon.lua : GAP_HEAD
    entre la tête et le 1er anneau, GAP entre deux anneaux, TAPER pour les quatre derniers ; RINGS_MIN anneaux).
    Unités du modèle : 10 par bloc. Le corps ondule un peu, comme quand il rampe."""
    src = os.path.join(ROOT, "..", "Cavepatate", "src", "tuberculon.lua")
    text = open(src, encoding="utf-8").read() if os.path.exists(src) else ""
    import re
    m = re.search(r"local GAP_HEAD, GAP = ([\d.]+), ([\d.]+)", text)
    gap_head, gap = (float(m.group(1)), float(m.group(2))) if m else (3.5, 3.0)
    m = re.search(r"local TAPER = \{ ([\d., ]+) \}", text)
    taper = [float(x) for x in m.group(1).split(",")] if m else [0.45, 0.6, 0.75, 0.88]
    m = re.search(r"local RINGS_MIN, RINGS_MAX = (\d+), (\d+)", text)
    rings = int(m.group(1)) if m else 7
    ring_mesh = models.get("cavepatate_tuberculon_ring.b3d")
    if not ring_mesh:
        return None
    ring_nodes = read_b3d(ring_mesh)
    ring_tex = load_texture("cavepatate_tuberculon_ring.png")
    parts = [(head_nodes, head_tex, placed(head_nodes, frame))]
    for i in range(rings):
        k = taper[rings - 1 - i] if rings - 1 - i < len(taper) else 1.0   # depuis la queue
        z = -10 * (gap_head + gap * i)
        x = 10 * 1.4 * math.sin(i * 0.9)
        parts.append((ring_nodes, ring_tex, placed(ring_nodes, frame, (x, 0, z), k)))
    return parts


def portraits(argv):
    """portraits [--creatures data/creatures/creatures.json ...] [--sortie guide/images/creatures] [--taille 260]
    Sans --creatures : tous les relevés data/creatures*/creatures.json (créatures des trois caves)."""
    import glob
    import json
    ap = argparse.ArgumentParser(prog="modele.py portraits")
    ap.add_argument("--creatures", nargs="*",
                    default=sorted(glob.glob(os.path.join(ROOT, "data", "creatures*", "creatures.json"))))
    ap.add_argument("--sortie", default=os.path.join(ROOT, "guide", "images", "creatures"))
    ap.add_argument("--taille", type=int, default=260)
    ap.add_argument("--vue", default="34")
    a = ap.parse_args(argv)
    os.makedirs(a.sortie, exist_ok=True)
    models = {}
    for d in pixelart.mod_dirs():
        md = os.path.join(d, "models")
        if os.path.isdir(md):
            for f in os.listdir(md):
                models.setdefault(f, os.path.join(md, f))
    done = {}
    ents = {}
    inv = os.path.join(ROOT, "data", "inventaire", "entites.json")
    if os.path.exists(inv):
        ents = {e["name"]: e for e in json.load(open(inv, encoding="utf-8"))}
    # seulement les créatures du guide (fiches guide/donnees/*.json)
    guide = set()
    fiches = os.path.join(ROOT, "guide", "donnees")
    for f in (os.listdir(fiches) if os.path.isdir(fiches) else []):
        if f.endswith(".json") and f != "references.json":
            guide |= {c["name"] for c in json.load(open(os.path.join(fiches, f), encoding="utf-8")).get("creatures", [])}
    releves = [c for f in a.creatures for c in json.load(open(f, encoding="utf-8"))]
    for c in releves:
        if guide and c["name"] not in guide:
            continue
        e = ents.get(c["name"], {})
        ip = e.get("initial_properties") if isinstance(e.get("initial_properties"), dict) else {}
        mesh = c.get("mesh") or ip.get("mesh") or e.get("mesh")
        tex = None
        # textures choisies à l'apparition : texture_list (Mobs Redo), male_texture (PaleoTest)
        for cand in (e.get("texture_list"), e.get("male_textures"), e.get("male_texture"), e.get("female_textures"), c.get("textures"),
                     ip.get("textures"), e.get("textures")):
            t = cand
            while isinstance(t, list):
                t = t[0] if t else None
            if isinstance(t, str) and t.endswith(".png") and "blank" not in t:
                tex = t
                break
        if not mesh or not mesh.endswith(".b3d") or mesh not in models or not isinstance(tex, str):
            print(f"  {c['name']} : pas de modèle B3D rendable ({mesh})")
            continue
        nodes = read_b3d(models[mesh])
        texture = load_texture(tex)
        frame = 0
        parts = tuberculon_parts(nodes, texture, models, frame) if c["name"] == "cavepatate:tuberculon" else None
        if parts:
            pos = [p for _, _, ps in parts for p in ps]
            xs, ys, zs = zip(*pos)
            scale = 0.8 * a.taille / (max(max(xs) - min(xs), max(zs) - min(zs), (max(ys) - min(ys)) * 1.4) or 1)
        else:
            scale = fit_scale(nodes, frame, a.taille, [a.vue])
        img = render(nodes, texture, frame, a.vue, a.taille, scale, parts)
        fname = c["name"].replace(":", "__") + ".png"
        pixelart.png_write(os.path.join(a.sortie, fname), a.taille, a.taille, img)
        done[c["name"]] = fname
        print(f"  {c['name']} : {fname}")
    for f in os.listdir(a.sortie):  # retire les portraits de créatures absentes du guide
        if f.endswith(".png") and f not in done.values():
            os.remove(os.path.join(a.sortie, f))
    with open(os.path.join(a.sortie, "portraits.json"), "w", encoding="utf-8") as f:
        json.dump(done, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"{len(done)} portraits dans {a.sortie}")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "portraits":
        return portraits(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("texture")
    ap.add_argument("--frames", default="0")
    ap.add_argument("--views", default="front,side,34,back")
    ap.add_argument("--size", type=int, default=220)
    ap.add_argument("--scale", type=float, default=8.0, help="pixels par unité du modèle (10 = 1 nœud)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    nodes = read_b3d(args.model)
    tex = load_texture(args.texture)
    frames = [int(f) for f in args.frames.split(",")]
    views = args.views.split(",")
    size = args.size
    sheet = [[BG] * (size * len(views)) for _ in range(size * len(frames))]
    for r, f in enumerate(frames):
        for c, v in enumerate(views):
            img = render(nodes, tex, f, v, size, args.scale)
            for y in range(size):
                sheet[r * size + y][c * size:(c + 1) * size] = img[y]
    out = args.out or os.path.splitext(os.path.basename(args.model))[0] + "_preview.png"
    pixelart.png_write(out, size * len(views), size * len(frames), sheet)
    print(out)


if __name__ == "__main__":
    main()
