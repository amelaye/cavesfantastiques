#!/usr/bin/env python3
"""Génère le contenu du mod cavesfantastiques (le carnet de voyage en jeu) à partir du guide :

  python3 .claude/outils/livre.py

  - textures/cavesfantastiques_*.png : fond du carnet ouvert, onglets, flèches, titres manuscrits (FR et EN),
    photos F12 scotchées, coupes et plans, portraits en polaroïd, croquis des grilles de recettes ;
  - src/donnees.lua : les pages du carnet (FR et EN), généré, à ne pas modifier à la main.

Sources : guide/donnees/<cave>.json (faits), guide/textes/<cave>.fr.md et .en.md (récit), guide/images/
(photos.json, photos F12, coupes, plans, portraits). Les images manuscrites et les photos scotchées sont rendues
par Google Chrome sans fenêtre (polices Caveat Brush et Reenie Beanie, Google Fonts).
"""
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textures as tx  # noqa: E402

ROOT = tx.ROOT
GUIDE = os.path.join(ROOT, "guide")
IMG = os.path.join(GUIDE, "images")
TEX = os.path.join(ROOT, "textures")
SRC = os.path.join(ROOT, "src")
WORK = os.path.join(os.environ.get("TMPDIR", "/tmp"), "cavesfantastiques_livre")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
P = "cavesfantastiques_"
CAVES = [("caves-friandises", "friandises", "#c2386f"), ("paleocaves", "paleocave", "#47772f")]
NOMS = {"caves-friandises": "Caves friandises", "paleocaves": "Paléocaves"}
FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Caveat+Brush&'
         'family=Reenie+Beanie&display=block">')
INK, BLUE = "#36281e", "#1f448c"


# --------------------------------------------------------------------------- rendu par Chrome

def empreinte(texte):
    """Clé de cache : le texte ET le contenu des fichiers qu'il cite (file://...). Sans le contenu, une
    photo refaite sous le même nom gardait l'ancien rendu en cache (photos d'une ancienne Paléocave)."""
    h = hashlib.md5(texte.encode())
    for chemin in sorted(set(re.findall(r"file://([^\"')\s]+)", texte))):
        try:
            with open(chemin, "rb") as f:
                h.update(hashlib.md5(f.read()).digest())
        except OSError:
            pass
    return h.hexdigest()


def chrome(html, width, height, out, fonts=False):
    os.makedirs(os.path.join(WORK, "cache"), exist_ok=True)
    key = empreinte(f"{width}x{height}|{html}")
    cached = os.path.join(WORK, "cache", key + ".png")
    if os.path.exists(cached):
        return tx.png_read(cached)
    page = os.path.splitext(out)[0] + ".html"
    with open(page, "w", encoding="utf-8") as f:
        f.write(html)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--default-background-color=00000000", f"--virtual-time-budget={9000 if fonts else 1500}",
                    f"--window-size={width},{height}", f"--screenshot={out}", "file://" + page],
                   check=True, capture_output=True)
    import shutil
    shutil.copy2(out, cached)
    return tx.png_read(out)


def crop(img, x0, y0, x1, y1):
    w, h, px = img
    return x1 - x0, y1 - y0, [row[x0:x1] for row in px[y0:y1]]


def cached_trim(key, make, pad=4):
    """Image rognée gardée en cache sous `key` (le rognage en Python pur est lent)."""
    os.makedirs(os.path.join(WORK, "cache"), exist_ok=True)
    path = os.path.join(WORK, "cache", empreinte(key) + "_t.png")
    if os.path.exists(path):
        return tx.png_read(path)
    img = trim(make(), pad)
    tx.png_write(path, *img)
    return img


def trim(img, pad=4):
    w, h, px = img
    ys = [y for y in range(h) if any(p[3] > 8 for p in px[y])]
    xs = [x for x in range(w) if any(px[y][x][3] > 8 for y in ys)]
    if not ys or not xs:
        return 1, 1, [[(0, 0, 0, 0)]]
    x0, x1 = max(0, xs[0] - pad), min(w, xs[-1] + 1 + pad)
    y0, y1 = max(0, ys[0] - pad), min(h, ys[-1] + 1 + pad)
    return crop(img, x0, y0, x1, y1)


def save(img, name):
    tx.png_write(os.path.join(TEX, P + name + ".png"), *img)
    return {"tex": P + name + ".png", "w": img[0], "h": img[1]}


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def slug(text):
    h = hashlib.md5(text.encode()).hexdigest()[:8]
    base = re.sub(r"[^a-z0-9]+", "_", text.lower().encode("ascii", "ignore").decode())[:24].strip("_")
    return f"{base}_{h}"


# --------------------------------------------------------------------------- titres manuscrits

STYLES = {
    "grand": "font-family:'Caveat Brush',Noteworthy,cursive;font-size:96px;line-height:1.05",
    "titre": "font-family:'Caveat Brush',Noteworthy,cursive;font-size:64px;line-height:1.1",
    "sous": "font-family:'Caveat Brush',Noteworthy,cursive;font-size:44px;line-height:1.1",
    "note": "font-family:'Reenie Beanie',Noteworthy,cursive;font-size:44px;line-height:1.05",
}


class Titres:
    """Collecte les textes manuscrits à rendre ; tout est rendu en une passe par feuille de 40."""

    def __init__(self):
        self.items = {}

    def add(self, text, style, color):
        key = f"t_{style}_{slug(text + color)}"
        self.items[key] = (text, style, color)
        return key

    def render(self):
        out, keys = {}, list(self.items)
        cell_w, cell_h = 1500, 230
        todo = []
        for k in keys:  # déjà rendus et rognés : en cache
            path = os.path.join(WORK, "cache", empreinte("titre|" + repr(self.items[k])) + "_t.png")
            if os.path.exists(path):
                out[k] = save(tx.png_read(path), k)
            else:
                todo.append(k)
        keys = todo
        for start in range(0, len(keys), 40):
            chunk = keys[start:start + 40]
            divs = "".join(
                f'<div style="position:absolute;left:10px;top:{i * cell_h + 20}px;width:{cell_w - 40}px;'
                f'{STYLES[self.items[k][1]]};color:{self.items[k][2]};white-space:nowrap">{esc(self.items[k][0])}</div>'
                for i, k in enumerate(chunk))
            html = (f"<html><head>{FONTS}<style>html,body{{margin:0;background:transparent}}</style></head>"
                    f"<body>{divs}</body></html>")
            sheet = chrome(html, cell_w, cell_h * len(chunk), os.path.join(WORK, f"titres_{start}.png"), fonts=True)
            for i, k in enumerate(chunk):
                img = cached_trim("titre|" + repr(self.items[k]),
                                  lambda i=i: crop(sheet, 0, i * cell_h, cell_w, (i + 1) * cell_h))
                out[k] = save(img, k)
        return out


# --------------------------------------------------------------------------- décor du carnet

def render_decor():
    d = {}
    book = f'''<html><head><style>
html,body{{margin:0;background:transparent}}
.cuir{{position:absolute;inset:6px;border-radius:26px;background:radial-gradient(ellipse at 30% 20%,#7a5234,#4a2f1b 70%);
  box-shadow:0 10px 24px rgba(0,0,0,.45)}}
.page{{position:absolute;top:34px;bottom:34px;width:742px;background-color:#f4ecd9;
  background-image:linear-gradient(rgba(70,105,160,.13) 1px,transparent 1px),linear-gradient(90deg,rgba(70,105,160,.13) 1px,transparent 1px);
  background-size:24px 24px}}
.g{{left:46px;border-radius:12px 2px 2px 12px;box-shadow:inset -40px 0 40px -30px rgba(80,50,20,.45), -3px 0 0 #e5d9bf,-6px 0 0 #d8c9a8}}
.d{{right:46px;border-radius:2px 12px 12px 2px;box-shadow:inset 40px 0 40px -30px rgba(80,50,20,.45), 3px 0 0 #e5d9bf,6px 0 0 #d8c9a8}}
.marge{{position:absolute;top:0;bottom:0;left:64px;width:2px;background:rgba(194,56,111,.28)}}
.reliure{{position:absolute;left:792px;top:40px;bottom:40px;width:16px}}
.anneau{{position:absolute;left:-10px;width:36px;height:14px;border:4px solid #8d8d8d;border-radius:10px;
  background:transparent;box-shadow:0 2px 2px rgba(0,0,0,.35)}}
</style></head><body><div class="cuir"></div><div class="page g"><div class="marge"></div></div>
<div class="page d"></div><div class="reliure">{"".join(f'<div class="anneau" style="top:{18 + i * 58}px"></div>' for i in range(16))}</div>
</body></html>'''
    d["livre"] = save(chrome(book, 1600, 1000, os.path.join(WORK, "livre.png")), "livre")
    # onglets de couleur (le texte est un titre manuscrit posé dessus)
    for name, color in (("onglet_sommaire", "#e8d9a8"), ("onglet_friandises", "#e7a6c3"), ("onglet_paleo", "#b7d59c")):
        html = (f'<html><body style="margin:0;background:transparent"><div style="position:absolute;left:4px;top:4px;'
                f'width:300px;height:90px;background:{color};border-radius:16px 16px 0 0;'
                f'box-shadow:1px -2px 4px rgba(0,0,0,.25)"></div></body></html>')
        d[name] = save(trim(chrome(html, 310, 100, os.path.join(WORK, name + ".png")), 0), name)
    # zone cliquable transparente, survol, icône du carnet (pixel art 16×16)
    save((1, 1, [[(0, 0, 0, 0)]]), "vide")
    save((4, 4, [[(255, 255, 255, 46)] * 4 for _ in range(4)]), "survol")

    # croquis au crayon : grille 3×3, flèches, cercle, four, cadre de note, croix
    rng = random.Random(7)

    def wob(x1, y1, x2, y2, amp=1.6):
        n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 16))
        pts = []
        for i in range(n + 1):
            t = i / n
            j = 0 if i in (0, n) else rng.uniform(-amp, amp)
            dx, dy = (y2 - y1), -(x2 - x1)
            ln = math.hypot(dx, dy) or 1
            pts.append((x1 + (x2 - x1) * t + dx / ln * j, y1 + (y2 - y1) * t + dy / ln * j))
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    def pencil(x1, y1, x2, y2, w=3.2):
        a = wob(x1 + rng.uniform(-2, 2), y1 + rng.uniform(-2, 2), x2 + rng.uniform(-2, 2), y2 + rng.uniform(-2, 2))
        b = wob(x1 + rng.uniform(-3, 3), y1 + rng.uniform(-3, 3), x2 + rng.uniform(-3, 3), y2 + rng.uniform(-3, 3), 1)
        return f'<path d="{a}" stroke-width="{w}"/><path d="{b}" stroke-width="{w * .55}" opacity=".5"/>'

    def svg(body, w, h, name):
        html = (f'<html><body style="margin:0;background:transparent"><svg width="{w}" height="{h}">'
                f'<g fill="none" stroke="#4e463e" stroke-linecap="round" stroke-linejoin="round">{body}</g>'
                f'</svg></body></html>')
        return save(chrome(html, w, h, os.path.join(WORK, name + ".png")), name)

    for v in range(3):
        c, o = 100, 8
        body = "".join(pencil(o, o + i * c, o + 3 * c, o + i * c) + pencil(o + i * c, o, o + i * c, o + 3 * c)
                       for i in range(4))
        d[f"grille{v}"] = svg(body, 3 * c + 2 * o, 3 * c + 2 * o, f"grille{v}")
    d["fleche"] = svg(pencil(10, 50, 120, 50, 4) + f'<path d="M95,26 L124,50 L95,74" stroke-width="4"/>', 140, 100,
                      "fleche")
    pts = [(80 + (66 + rng.uniform(-4, 4)) * math.cos(t / 12 * 2 * math.pi + .3),
            80 + (66 + rng.uniform(-4, 4)) * math.sin(t / 12 * 2 * math.pi + .3)) for t in range(14)]
    d["cercle"] = svg('<path d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '" stroke-width="3.5"/>', 160,
                      160, "cercle")
    four = (pencil(10, 10, 210, 10) + pencil(10, 10, 10, 230) + pencil(210, 10, 210, 230) + pencil(10, 230, 210, 230)
            + pencil(40, 150, 180, 150, 2.4)
            + '<path d="M110,222 C88,204 94,184 104,174 C104,190 116,190 116,180 C130,194 134,212 110,222 Z" '
              'fill="#e2702c" stroke="#a8431a" stroke-width="2"/>')
    d["four"] = svg(four, 220, 240, "four")
    d["cadre"] = svg(pencil(8, 8, 792, 8) + pencil(792, 8, 792, 292) + pencil(792, 292, 8, 292) + pencil(8, 292, 8, 8),
                     800, 300, "cadre")
    for side, path in (("prec", "M70,20 L20,50 L70,80 M22,50 L130,50"), ("suiv", "M80,20 L130,50 L80,80 M128,50 L20,50")):
        d[side] = svg(f'<path d="{path}" stroke-width="7"/>', 150, 100, side)
    d["fermer"] = svg(pencil(14, 14, 86, 86, 6) + pencil(86, 14, 14, 86, 6), 100, 100, "fermer")
    return d


# --------------------------------------------------------------------------- couverture et médaillon

GOLD = "#e3c063"


def medallion_svg(size=400):
    """Médaillon émaillé et doré : à gauche les friandises, à droite la préhistoire."""
    import math as m
    cx = cy = 200
    # spirale de la sucette
    pts = []
    for k in range(0, 200):
        t = k / 199 * 6.2 * m.pi
        r = 2 + 3.5 * t
        pts.append(f"{118 + r * m.cos(t):.1f},{150 + r * m.sin(t):.1f}")
    spiral = "M" + " L".join(pts)
    # feuilles de la fougère
    leaves = []
    for k in range(9):
        t = k / 8
        x, y = 300 + 26 * t, 300 - 120 * t
        ln = 26 - 16 * t
        leaves.append(f'<ellipse cx="{x - ln / 2:.1f}" cy="{y:.1f}" rx="{ln / 2:.1f}" ry="5" transform="rotate(-25 {x:.1f} {y:.1f})"/>')
        leaves.append(f'<ellipse cx="{x + ln / 2:.1f}" cy="{y - 4:.1f}" rx="{ln / 2:.1f}" ry="5" transform="rotate(25 {x:.1f} {y:.1f})"/>')
    star = lambda x, y, r: (f'<path d="M{x},{y - r} Q{x + r * .2},{y - r * .2} {x + r},{y} Q{x + r * .2},{y + r * .2} '
                            f'{x},{y + r} Q{x - r * .2},{y + r * .2} {x - r},{y} Q{x - r * .2},{y - r * .2} {x},{y - r}Z"/>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="{size}" height="{size}">
<defs>
 <radialGradient id="rim" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="#fff3c2"/><stop offset=".45" stop-color="#e3c063"/>
  <stop offset=".8" stop-color="#a77a2a"/><stop offset="1" stop-color="#6e4d16"/></radialGradient>
 <linearGradient id="rose" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f8c9dc"/><stop offset="1" stop-color="#d9709c"/></linearGradient>
 <linearGradient id="vert" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d7ecb9"/><stop offset="1" stop-color="#6f9f55"/></linearGradient>
 <linearGradient id="soda" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b78ae6"/><stop offset="1" stop-color="#6a3aa8"/></linearGradient>
 <linearGradient id="lave" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffd27a"/><stop offset="1" stop-color="#e2541c"/></linearGradient>
 <radialGradient id="reflet" cx="30%" cy="22%" r="60%"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/></radialGradient>
 <clipPath id="disque"><circle cx="{cx}" cy="{cy}" r="160"/></clipPath>
 <clipPath id="gauche"><path d="M0,0 L205,0 C185,70 222,130 196,200 C176,262 214,330 198,400 L0,400Z"/></clipPath>
 <clipPath id="droite"><path d="M400,0 L205,0 C185,70 222,130 196,200 C176,262 214,330 198,400 L400,400Z"/></clipPath>
 <filter id="ombre"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#2a1608" flood-opacity=".55"/></filter>
</defs>
<circle cx="{cx}" cy="{cy}" r="194" fill="url(#rim)" filter="url(#ombre)"/>
<circle cx="{cx}" cy="{cy}" r="177" fill="none" stroke="#6e4d16" stroke-width="3"/>
{"".join(f'<circle cx="{cx + 185 * m.cos(k / 36 * 2 * m.pi):.1f}" cy="{cy + 185 * m.sin(k / 36 * 2 * m.pi):.1f}" r="3.2" fill="#fff0b8" stroke="#8a6420" stroke-width="1"/>' for k in range(36))}
<g clip-path="url(#disque)">
 <g clip-path="url(#gauche)">
  <rect width="400" height="400" fill="url(#rose)"/>
  <path d="M40,330 C90,300 150,320 210,300 L210,400 L40,400Z" fill="url(#soda)" opacity=".9"/>
  <g stroke="{GOLD}" stroke-width="3" stroke-linecap="round" fill="none">
   <line x1="118" y1="190" x2="118" y2="300" stroke="#fffaf0" stroke-width="9"/><line x1="118" y1="190" x2="118" y2="300"/>
   <circle cx="118" cy="150" r="44" fill="#fff6fb"/><path d="{spiral}" stroke="#e0457e" stroke-width="7"/><circle cx="118" cy="150" r="44"/>
   <path d="M166,300 L166,182 C166,150 136,150 136,172" stroke="#fffaf0" stroke-width="15"/>
   <path d="M166,300 L166,182 C166,150 136,150 136,172" stroke="#d8323f" stroke-width="15" stroke-dasharray="7 9" stroke-linecap="butt"/>
   <path d="M166,300 L166,182 C166,150 136,150 136,172" stroke="{GOLD}" stroke-width="2" opacity=".0"/>
   <path d="M60,250 Q75,222 90,250 Z" fill="#7fd0c4"/><path d="M88,262 Q103,234 118,262 Z" fill="#f2d14f"/>
   <path d="M140,262 Q155,234 170,262 Z" fill="#9b6ad8"/>
  </g>
  <g fill="#ffe680" stroke="#b88a22" stroke-width="1.5">{star(70, 92, 13)}{star(160, 80, 9)}{star(185, 228, 8)}{star(52, 175, 8)}</g>
 </g>
 <g clip-path="url(#droite)">
  <rect width="400" height="400" fill="url(#vert)"/>
  <path d="M200,232 L262,128 L278,138 L294,124 L346,232 Z" fill="#6c5a4e" stroke="{GOLD}" stroke-width="3" stroke-linejoin="round"/>
  <path d="M278,138 C272,160 286,172 279,196 C275,210 284,218 282,232" fill="none" stroke="url(#lave)" stroke-width="7" stroke-linecap="round"/>
  <path d="M264,130 C256,152 262,170 252,186" fill="none" stroke="#ff9a3c" stroke-width="4" stroke-linecap="round"/>
  <ellipse cx="278" cy="132" rx="15" ry="5" fill="#ff7a2a"/>
  <g fill="#f4efe6" stroke="{GOLD}" stroke-width="2" opacity=".95">
   <circle cx="276" cy="108" r="10"/><circle cx="290" cy="94" r="13"/><circle cx="270" cy="82" r="9"/><circle cx="300" cy="72" r="10"/>
  </g>
  <path d="M190,268 C200,262 220,250 232,240 C236,224 238,210 242,198 C243,192 252,190 254,195 C255,199 250,200 248,201
           C246,214 244,228 244,244 C252,250 262,252 270,250 C290,248 312,254 330,262 C340,266 356,270 372,268
           C356,276 338,276 322,274 L322,296 L314,296 L312,277 L272,278 L270,296 L262,296 L260,276 C244,276 232,272 226,264
           C214,268 202,270 190,268 Z" fill="#33572a" stroke="{GOLD}" stroke-width="2.5" stroke-linejoin="round"/>
  <g fill="#4f8a3c" stroke="{GOLD}" stroke-width="1.5">{"".join(leaves)}</g>
  <path d="M300,300 C306,260 318,220 326,180" stroke="{GOLD}" stroke-width="3" fill="none"/>
  <path d="M232,326 C262,312 300,318 340,306 L360,400 L210,400 Z" fill="#8a6a3c" opacity=".85"/>
 </g>
 <path d="M205,0 C185,70 222,130 196,200 C176,262 214,330 198,400" fill="none" stroke="{GOLD}" stroke-width="5"/>
 <circle cx="{cx}" cy="{cy}" r="160" fill="url(#reflet)"/>
</g>
<circle cx="{cx}" cy="{cy}" r="160" fill="none" stroke="{GOLD}" stroke-width="5"/>
<circle cx="{cx}" cy="{cy}" r="166" fill="none" stroke="#8a6420" stroke-width="2"/>
</svg>"""


def render_cover():
    """Couverture du carnet (FR, EN), médaillon pour le bouton, couverture miniature pour l'objet."""
    d = {}
    med = medallion_svg(400)
    html = f'<html><body style="margin:0;background:transparent">{med.replace(chr(10), " ")}</body></html>'
    d["medaillon"] = save(chrome(html.replace('width="400" height="400"', 'width="256" height="256"'), 256, 256,
                                 os.path.join(WORK, "medaillon.png")), "medaillon")
    castle = os.path.join(IMG, "caves-friandises-f12-chateau.png")
    volcan = os.path.join(IMG, "paleocaves-f12-volcan.png")
    textes = {
        "fr": ("Carnet de voyage", "Caves friandises &nbsp;✦&nbsp; Paléocaves",
               "Si vous le trouvez, rapportez-le au camp de base !", "Expédition n° 1"),
        "en": ("Travel journal", "Caves friandises &nbsp;✦&nbsp; Paléocaves",
               "If found, please return it to base camp!", "Expedition No. 1"),
    }
    for lang, (sous, bas, tag, num) in textes.items():
        page = f"""<html><head>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cinzel+Decorative:wght@700;900&family=IM+Fell+English+SC&family=Caveat:wght@600&display=block">
<style>
html,body{{margin:0;background:transparent}}
.pol{{position:absolute;background:#fbf9f3;padding:7px 7px 22px;box-shadow:0 3px 6px rgba(0,0,0,.4)}}
.pol img{{display:block}}
.pages{{position:absolute;left:96px;top:74px;width:822px;height:1180px;border-radius:14px 26px 26px 14px;background:#efe4c8;
  background-image:repeating-linear-gradient(90deg,rgba(120,90,50,.18) 0 1px,transparent 1px 4px);box-shadow:0 8px 18px rgba(0,0,0,.45)}}
.cuir{{position:absolute;left:80px;top:58px;width:820px;height:1180px;border-radius:16px 30px 30px 16px;overflow:hidden;
  background:radial-gradient(ellipse at 38% 30%,#93623d 0%,#6b4226 45%,#3e2414 100%);box-shadow:inset 0 0 60px rgba(20,10,4,.75),0 4px 10px rgba(0,0,0,.5)}}
.grain{{position:absolute;inset:0;opacity:.32;mix-blend-mode:multiply}}
.dos{{position:absolute;left:0;top:0;bottom:0;width:70px;background:linear-gradient(90deg,rgba(20,10,4,.65),rgba(20,10,4,0))}}
.couture{{position:absolute;inset:26px 34px 26px 52px;border:3px dashed rgba(236,212,160,.55);border-radius:12px 22px 22px 12px}}
.coin{{position:absolute;width:86px;height:86px;background:linear-gradient(135deg,#fff1b8,#c99a3c 55%,#7a5518)}}
.titre{{position:absolute;left:56px;right:132px;top:118px;text-align:center;font-family:'Cinzel Decorative',serif;font-weight:900;
  font-size:68px;line-height:1.08;letter-spacing:1px;background:linear-gradient(180deg,#fff6c9 0%,#e8c46a 40%,#a87a26 75%,#f6dc8a 100%);
  -webkit-background-clip:text;color:transparent;filter:drop-shadow(0 3px 0 rgba(25,12,4,.75)) drop-shadow(0 0 1px rgba(25,12,4,.6))}}
.sous{{position:absolute;left:0;right:76px;top:348px;text-align:center;font-family:'IM Fell English SC',serif;font-size:44px;color:#ecd08a;
  letter-spacing:4px;text-shadow:0 2px 0 rgba(25,12,4,.8)}}
.filet{{position:absolute;top:378px;height:2px;width:120px;background:linear-gradient(90deg,transparent,#e3c063)}}
.bas{{position:absolute;left:0;right:76px;bottom:92px;text-align:center;font-family:'IM Fell English SC',serif;font-size:36px;color:#ecd08a;
  letter-spacing:3px;text-shadow:0 2px 0 rgba(25,12,4,.8)}}
.med{{position:absolute;left:142px;top:440px;filter:drop-shadow(0 8px 10px rgba(10,5,2,.6))}}
.elastique{{position:absolute;left:806px;top:58px;width:30px;height:1180px;background:linear-gradient(90deg,#1c120c,#3a2a20 45%,#120a06);
  box-shadow:-2px 0 4px rgba(0,0,0,.5)}}
.onglet{{position:absolute;width:46px;height:96px;border-radius:0 12px 12px 0;box-shadow:2px 2px 3px rgba(0,0,0,.3)}}
.ruban{{position:absolute;width:34px;height:120px;top:1228px;clip-path:polygon(0 0,100% 0,100% 100%,50% 82%,0 100%)}}
.tag{{position:absolute;left:640px;top:870px;width:240px;height:128px;background:#d9b98a;border-radius:6px 30px 30px 6px;transform:rotate(-14deg);
  box-shadow:2px 3px 6px rgba(0,0,0,.45);font-family:'Caveat',cursive;font-size:23px;line-height:1.05;color:#1f448c;padding:14px 18px 10px 30px;box-sizing:border-box}}
.tag::before{{content:"";position:absolute;right:16px;top:50px;width:14px;height:14px;border-radius:50%;background:#3e2414;box-shadow:0 0 0 4px #c9a46e}}
.ficelle{{position:absolute;left:820px;top:880px;width:70px;height:2px;background:#e8dcc0;transform:rotate(-30deg);transform-origin:left}}
</style></head><body>
<div class="onglet" style="left:896px;top:250px;background:#e7a6c3"></div>
<div class="onglet" style="left:896px;top:372px;background:#b7d59c"></div>
<div class="pages"></div>
<div class="ruban" style="left:660px;background:linear-gradient(90deg,#c2386f,#e7709e)"></div>
<div class="ruban" style="left:700px;background:linear-gradient(90deg,#47772f,#7fb05e)"></div>
<div class="cuir">
 <svg class="grain" width="820" height="1180"><filter id="g"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="3" seed="4"/>
  <feColorMatrix values="0 0 0 0 .3  0 0 0 0 .18  0 0 0 0 .08  0 0 0 1.4 -.25"/></filter><rect width="820" height="1180" filter="url(#g)"/></svg>
 <div class="dos"></div><div class="couture"></div>
 <div class="coin" style="right:0;top:0;clip-path:polygon(0 0,100% 0,100% 100%)"></div>
 <div class="coin" style="right:0;bottom:0;clip-path:polygon(100% 0,100% 100%,0 100%)"></div>
 <div class="titre">Caves<br>fantastiques</div>
 <div class="filet" style="left:150px"></div><div class="filet" style="right:150px;transform:scaleX(-1)"></div>
 <div class="sous">{sous}</div>
 <div class="med">{med.replace(chr(10), " ").replace('width="400" height="400"', 'width="460" height="460"')}</div>
 <div class="bas">{bas}</div>
</div>
<div class="elastique"></div>
</body></html>"""
        img = cached_trim("couverture|" + page, lambda page=page: chrome(page, 1000, 1360, os.path.join(WORK, f"couverture_{lang}.png"),
                                                                         fonts=True), 0)
        d[f"couverture_{lang}"] = save(img, f"couverture_{lang}")
    # couverture miniature (sans texte) pour l'objet : le cuir, le médaillon, l'élastique
    mini = f"""<html><body style="margin:0;background:transparent">
<div style="position:absolute;left:5px;top:2px;width:50px;height:60px;border-radius:3px 7px 7px 3px;
 background:radial-gradient(ellipse at 38% 30%,#93623d,#4a2c18 90%);box-shadow:1px 2px 2px rgba(0,0,0,.5)"></div>
<div style="position:absolute;left:8px;top:14px">{med.replace(chr(10), " ").replace('width="400" height="400"', 'width="38" height="38"')}</div>
<div style="position:absolute;left:47px;top:2px;width:5px;height:60px;background:#1c120c"></div>
<div style="position:absolute;left:55px;top:12px;width:6px;height:10px;background:#e7a6c3;border-radius:0 3px 3px 0"></div>
<div style="position:absolute;left:55px;top:25px;width:6px;height:10px;background:#b7d59c;border-radius:0 3px 3px 0"></div>
</body></html>"""
    d["carnet"] = save(chrome(mini, 64, 64, os.path.join(WORK, "carnet.png")), "carnet")
    return d


def framed(src_path, name, width, tilt, polaroid=False):
    """Photo tirée sur papier photo, inclinée, tenue par du ruban adhésif (PNG transparent)."""
    bottom = 46 if polaroid else 14
    tape = ('<div style="position:absolute;width:130px;height:34px;background:rgba(238,224,168,.75);top:-16px;'
            'left:50%;margin-left:-65px;transform:rotate(-4deg);box-shadow:0 1px 2px rgba(0,0,0,.25)"></div>'
            if polaroid else
            '<div style="position:absolute;width:120px;height:32px;background:rgba(238,224,168,.75);top:-12px;left:-34px;'
            'transform:rotate(-34deg);box-shadow:0 1px 2px rgba(0,0,0,.25)"></div>'
            '<div style="position:absolute;width:120px;height:32px;background:rgba(238,224,168,.75);top:-12px;right:-34px;'
            'transform:rotate(31deg);box-shadow:0 1px 2px rgba(0,0,0,.25)"></div>')
    pix = "image-rendering:pixelated;" if polaroid and "icones" in src_path else ""
    html = (f'<html><body style="margin:0;background:transparent"><div style="position:absolute;left:60px;top:60px;'
            f'transform:rotate({tilt}deg);background:#fbf9f3;padding:12px 12px {bottom}px;'
            f'box-shadow:0 4px 10px rgba(60,40,20,.4)"><img src="file://{src_path}" style="display:block;width:{width}px;'
            f'{pix}">{tape}</div></body></html>')
    img = cached_trim("photo|" + html, lambda: chrome(html, width + 200, int(width * 1.3) + 220,
                                                      os.path.join(WORK, name + ".png")), 2)
    return save(img, name)


# --------------------------------------------------------------------------- textes -> hypertext Luanti

def ht_inline(s):
    s = s.replace("\\", "\\\\").replace("<", "\\<")
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)
    s = re.sub(r"`(.+?)`", r"<style color=#1f448c><b>\1</b></style>", s)
    return s


def md_to_ht(block):
    """Markdown réduit -> balisage hypertext de Luanti."""
    out, para = [], []

    def flush():
        if para:
            out.append(ht_inline(" ".join(para)))
            para.clear()

    for line in block.splitlines():
        t = line.strip()
        if not t:
            flush()
        elif t.startswith("> "):
            flush()
            out.append(f"<style color={BLUE}><i>» {ht_inline(t[2:])}</i></style>")
        elif t.startswith("- "):
            flush()
            out.append("• " + ht_inline(t[2:]))
        else:
            para.append(t)
    flush()
    return "\n\n".join(out)


def read_text(cave, lang):
    path = os.path.join(GUIDE, "textes", f"{cave}.{lang}.md")
    out, sec, sub, buf = {}, None, "", []

    def store():
        if sec is not None:
            out.setdefault(sec, []).append((sub, "\n".join(buf).strip()))

    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("## "):
            store()
            sec, sub, buf = line[3:].strip().lower(), "", []
        elif line.startswith("### "):
            store()
            sub, buf = line[4:].strip(), []
        else:
            buf.append(line)
    store()
    return out


def section(t, sec, sub=""):
    return next((v for k, v in t.get(sec, []) if k == sub), "")


# --------------------------------------------------------------------------- pages

def lua(v, ind=""):
    if isinstance(v, dict):
        items = [f'{ind}\t{k} = {lua(x, ind + chr(9))},' if re.match(r"^[a-z_][a-z0-9_]*$", k)
                 else f'{ind}\t["{k}"] = {lua(x, ind + chr(9))},' for k, x in v.items() if x is not None]
        return "{\n" + "\n".join(items) + f"\n{ind}}}"
    if isinstance(v, (list, tuple)):
        return "{" + ", ".join(lua(x, ind) for x in v) + "}"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def pv(c):
    p = c.get("pv")
    return f"{p[0]}–{p[1]}" if isinstance(p, list) and p[0] != p[1] else str(p[0] if isinstance(p, list) else p)


def taming_text(c, lang):
    r, s = c.get("regles") or {}, c.get("apprivoisement_simule") or {}
    al = c.get("aliments") or []
    names = ", ".join(a["nom_fr" if lang == "fr" else "nom_en"] for a in al[:2])
    regime = {"viande": ("viande", "meat"), "poisson": ("poisson", "fish"), "plantes": ("plantes", "plants"),
              "feuillages": ("feuillages", "leaves")}.get(r.get("regime"), ("?", "?"))[0 if lang == "fr" else 1]
    fr = lang == "fr"
    if c["name"].startswith("paleotest:"):
        n, mode = r.get("repas_pour_apprivoiser"), r.get("apprivoisable_en_nourrissant")
        if mode == "petits seulement":
            t = (f"Seuls les <b>petits</b> s'apprivoisent : {n} repas ({regime})." if fr else
                 f"Only <b>young</b> ones can be tamed: {n} meals ({regime}).")
        elif r.get("empreinte"):
            t = ("Par <b>empreinte</b> : être à moins de 3 blocs de l'œuf quand il éclot." if fr else
                 "By <b>imprinting</b>: be within 3 blocks of the egg when it hatches.")
        else:
            t = "Ne s'apprivoise pas en le nourrissant." if fr else "Cannot be tamed by feeding."
        if s.get("repas") and not s.get("apprivoisee"):
            t += (f"\n<i>Essai : un adulte est resté sauvage après {s['repas']} repas.</i>" if fr else
                  f"\n<i>Tried it: an adult stayed wild after {s['repas']} meals.</i>")
        return t
    if r.get("apprivoisable"):
        t = (f"Nourrir avec <b>{names}</b> : {r['repas_pour_apprivoiser']} repas." if fr else
             f"Feed it <b>{names}</b>: {r['repas_pour_apprivoiser']} meals.")
        if s.get("apprivoisee"):
            t += (f"\n<i>Essai : apprivoisé au {s['repas']}e repas.</i>" if fr else
                  f"\n<i>Tried it: tamed on meal {s['repas']}.</i>")
    else:
        t = "Ne s'apprivoise pas." if fr else "Cannot be tamed."
    cap = r.get("capture") or {}
    parts = [(f"filet {cap['filet']} %" if fr else f"net {cap['filet']}%")] if cap.get("filet") else []
    parts += [(f"lasso {cap['lasso']} %" if fr else f"lasso {cap['lasso']}%")] if cap.get("lasso") else []
    if parts:
        t += ("\nCapture : " if fr else "\nCapture: ") + ", ".join(parts) + "."
    return t


def breeding_text(c, lang):
    r, fr = c.get("regles") or {}, lang == "fr"
    if c["name"].startswith("paleotest:"):
        egg = r.get("naissance") != "vivante"
        if fr:
            return ("Une femelle et un mâle du même maître, ou deux sauvages, côte à côte : "
                    + ("un <b>œuf</b>" if egg else "un <b>petit</b>") + " toutes les 10 à 20 minutes."
                    + (" L'œuf éclot près d'une lumière vive, comme l'ambersol ou une torche." if egg else ""))
        return ("A female and a male with the same owner, or two wild ones, side by side: "
                + ("an <b>egg</b>" if egg else "a <b>baby</b>") + " every 10 to 20 minutes."
                + (" The egg hatches next to a bright light, like ambersol or a torch." if egg else ""))
    if r.get("reproduction"):
        n = r.get("repas_pour_apprivoiser")
        return (f"Après ses {n} repas, il est prêt : deux individus prêts côte à côte donnent un petit." if fr else
                f"After its {n} meals it is ready: two ready ones side by side have a baby.")
    return "Pas de reproduction par la nourriture." if fr else "Does not breed through feeding."


def build():
    os.makedirs(TEX, exist_ok=True)
    os.makedirs(SRC, exist_ok=True)
    for f in os.listdir(TEX):
        if f.startswith(P + "t_") or f.startswith(P + "photo_") or f.startswith(P + "portrait_"):
            os.remove(os.path.join(TEX, f))
    print("décor du carnet (Chrome)...")
    decor = render_decor()
    print("couverture et médaillon (Chrome)...")
    decor.update(render_cover())
    T = Titres()
    photos = json.load(open(os.path.join(IMG, "photos.json"), encoding="utf-8"))
    pages, chapitres = [], []

    def title(fr, en, style, color):
        return {"fr": T.add(fr, style, color), "en": T.add(en, style, color)}

    # couverture et sommaire
    pages.append({"type": "couverture", "titre": title("Carnet de voyage", "Travel journal", "grand", INK),
                  "sous": title("Deux caves fantastiques, loin sous nos pieds", "Two fantastic caves, far beneath our feet",
                                "note", BLUE),
                  "note": title("Notes prises sur le terrain, au fil des descentes", "Field notes, written on the way down",
                                "note", BLUE)})
    pages.append({"type": "sommaire", "titre": title("Sommaire", "Contents", "titre", INK)})
    print("photos et portraits (Chrome)...")
    k_photo = 0
    for cave, mod, color in CAVES:
        f = json.load(open(os.path.join(GUIDE, "donnees", f"{cave}.json"), encoding="utf-8"))
        fr, en = read_text(cave, "fr"), read_text(cave, "en")
        if len(pages) % 2:  # un chapitre commence sur une page de gauche
            pages.append({"type": "blanc"})
        start = len(pages)
        chap = {"cave": cave, "mod": mod, "nom": NOMS[cave], "couleur": color, "debut": start + 1,
                "titre": T.add(NOMS[cave], "titre", color), "sections": []}

        def sec_title(fr_t, en_t):
            return title(fr_t, en_t, "sous", color)

        # présentation : texte à gauche, photos à droite
        g = f["geographie"]
        prof = g.get("profondeur") or ["?", "?"]
        fiche = {"fr": f"<b>Profondeur</b> : de {prof[0]} à {prof[1]}\n<b>Cavernes connues</b> : {g.get('nombre')}",
                 "en": f"<b>Depth</b>: from {prof[0]} to {prof[1]}\n<b>Known caverns</b>: {g.get('nombre')}"}
        chap["sections"].append({"titre": sec_title("Présentation", "Overview"), "page": len(pages) + 1})
        pages.append({"type": "texte", "chapitre": True, "titre_chapitre": chap["titre"],
                      "titre": sec_title("Présentation", "Overview"),
                      "texte": {"fr": md_to_ht(section(fr, "presentation")), "en": md_to_ht(section(en, "presentation"))},
                      "fiche": fiche})
        shots = [p for p in photos if p["cave"] == cave]
        framed_shots = []
        for p in shots:
            k_photo += 1
            img = framed(os.path.join(IMG, p["fichier"]), f"photo_{k_photo}", 560, (-1.8, 1.4, -1.2, 2)[k_photo % 4])
            framed_shots.append({"image": img, "legende": {"fr": p["legende_fr"], "en": p["legende_en"]}})
        pages.append({"type": "photos", "photos": framed_shots[:2]})
        extra = framed_shots[2:]
        for kind, fr_l, en_l in (("coupe", "Coupe de la caverne, relevée au fil de l'exploration.",
                                  "Cross-section of the cavern, drawn while exploring."),
                                 ("plan", "Plan du sol vu de dessus, nord en haut.",
                                  "Floor plan seen from above, north up.")):
            path = os.path.join(IMG, f"{cave}-{kind}.png")
            if os.path.exists(path):
                k_photo += 1
                extra.append({"image": framed(path, f"photo_{k_photo}", 600, (1.2, -1.5)[k_photo % 2]),
                              "legende": {"fr": fr_l, "en": en_l}})
        for i in range(0, len(extra), 2):
            pages.append({"type": "photos", "photos": extra[i:i + 2]})
        # structures : textes, puis coffres et blocs comptés
        if len(pages) % 2:
            pages.append({"type": "blanc"})
        chap["sections"].append({"titre": sec_title("Structures", "Structures"), "page": len(pages) + 1})
        sfr = [(k, v) for k, v in fr.get("structures", []) if k]
        sen = [(k, v) for k, v in en.get("structures", []) if k]
        items = []
        for i, (kf, vf) in enumerate(sfr):
            ke, ve = sen[i] if i < len(sen) else (kf, vf)
            items.append({"titre": sec_title(kf, ke), "texte": {"fr": md_to_ht(vf), "en": md_to_ht(ve)}})
        # autant de structures par page que la place le permet (hauteur estimée d'après le texte le plus long)
        page_items, used, first = [], 0.9, True
        for it in items:
            chars = max(len(re.sub(r"<[^>]+>", "", it["texte"][lg])) for lg in ("fr", "en"))
            it["h"] = round(0.75 + 0.33 * (chars // 82 + 1) + 0.25, 2)
            if page_items and used + it["h"] > 10.3:
                pages.append({"type": "structures", "titre": sec_title("Structures", "Structures") if first else None,
                              "items": page_items})
                page_items, used, first = [], 0, False
            page_items.append(it)
            used += it["h"]
        if page_items:
            pages.append({"type": "structures", "titre": sec_title("Structures", "Structures") if first else None,
                          "items": page_items})
        coffres = []
        names = {"loot": ("Coffres des maisons et des tours", "House and tower chests"),
                 "treasure": ("Coffres de la tour en sucre d'orge", "Candy cane tower chests"),
                 "ruines": ("Coffres des ruines", "Ruin chests")}
        for kind, data in (f.get("coffres") or {}).items():
            coffres.append({"titre": sec_title(*names.get(kind, (kind, kind))),
                            "note": {"fr": f"Sur {data['coffres']} coffres fouillés : {data['piles_moyennes']} piles en moyenne.",
                                     "en": f"Out of {data['coffres']} chests searched: {data['piles_moyennes']} stacks on average."},
                            "objets": [{"name": o["name"], "fr": o["nom_fr"], "en": o["nom_en"],
                                        "pct": o["presence"], "min": o["min"], "max": o["max"]} for o in data["objets"]]})
        for c in coffres:  # une seule colonne : 15 objets par page au plus
            for i in range(0, len(c["objets"]), 15):
                pages.append({"type": "coffre", **c, "objets": c["objets"][i:i + 15],
                              "suite": i > 0})
        # créatures : une page chacune
        if len(pages) % 2:
            pages.append({"type": "blanc"})
        chap["sections"].append({"titre": sec_title("Créatures", "Creatures"), "page": len(pages) + 1})
        intro = {"type": "texte", "titre": sec_title("Créatures", "Creatures"), "vignettes": [],
                 "texte": {"fr": md_to_ht(section(fr, "creatures")), "en": md_to_ht(section(en, "creatures"))}}
        pages.append(intro)
        for c in f["creatures"]:
            portrait = os.path.join(IMG, "creatures", c["portrait"]) if c.get("portrait") else None
            if not portrait or not os.path.exists(portrait):
                drop = (c.get("butin") or [{}])[0]
                portrait = os.path.join(IMG, "icones", drop.get("icone") or "")
            k_photo += 1
            img = framed(portrait, f"portrait_{c['name'].split(':')[1]}", 230, (-2, 1.5, -1, 2.2)[k_photo % 4],
                         polaroid=True) if os.path.exists(portrait) else None
            ap = c.get("apparition") or {}
            milieu = {"fr": ap.get("milieu") or ("soda violet" if "soda" in (c.get("habitat_simule") or "") else "sol"),
                      "en": {"terre ferme": "dry land", "rivages": "shores", "mers profondes": "deep seas",
                             "sous les hauts plafonds": "under the high ceilings"}.get(ap.get("milieu"))
                      or ("purple soda" if "soda" in (c.get("habitat_simule") or "") else "ground")}
            intro["vignettes"].append({"portrait": img, "page": len(pages) + 1,
                                       "nom": {"fr": c["nom_fr"], "en": c["nom_en"]}})
            pages.append({
                "type": "creature", "name": c["name"], "portrait": img,
                "dessin": c.get("dessin"),
                "titre": title(c["nom_fr"], c["nom_en"], "sous", color),
                "stats": {"fr": f"<b>{pv(c)} PV</b>" + (f"   <b>Dégâts</b> {c['degats']}" if c.get("degats") else "")
                          + f"\nMilieu : {milieu['fr']}"
                          + (f"\n{c['placees_dans_la_zone_relevee']} comptés lors de mon relevé" if ap else ""),
                          "en": f"<b>{pv(c)} HP</b>" + (f"   <b>Damage</b> {c['degats']}" if c.get("degats") else "")
                          + f"\nHabitat: {milieu['en']}"
                          + (f"\n{c['placees_dans_la_zone_relevee']} counted during my survey" if ap else "")},
                "texte": {"fr": md_to_ht(section(fr, "creatures", c["name"])),
                          "en": md_to_ht(section(en, "creatures", c["name"]))},
                "apprivoiser": {"fr": taming_text(c, "fr"), "en": taming_text(c, "en")},
                "reproduction": {"fr": breeding_text(c, "fr"), "en": breeding_text(c, "en")},
                "butin": [{"name": b["name"], "fr": b["nom_fr"], "en": b["nom_en"], "min": b.get("min"),
                           "max": b.get("max"), "chance": b.get("chance")} for b in c.get("butin") or []],
                "titres": {"apprivoiser": title("Apprivoiser", "Taming", "note", color),
                           "reproduction": title("Reproduction", "Breeding", "note", color),
                           "butin": title("Butin", "Drops", "note", color)},
            })
        # une seule colonne par page : les listes sont coupées en morceaux, plus courts sous le titre et l'intro
        def morceaux(liste, premier, suivants):
            i, n = 0, premier
            while i < len(liste):
                yield i, liste[i:i + n]
                i, n = i + n, suivants

        # blocs : 11 sous le titre, puis 15 par page
        if len(pages) % 2:
            pages.append({"type": "blanc"})
        chap["sections"].append({"titre": sec_title("Blocs", "Blocks"), "page": len(pages) + 1})
        blocs = [{"name": b["name"], "fr": b["nom_fr"], "en": b["nom_en"], "pv": b.get("mange_pv"),
                  "lumiere": b.get("lumiere"), "formes": b.get("formes")} for b in f["blocs"] + f["objets"]]
        for i, part in morceaux(blocs, 11, 15):
            pages.append({"type": "blocs", "titre": sec_title("Blocs", "Blocks") if i == 0 else None,
                          "intro": {"fr": md_to_ht(section(fr, "blocs")), "en": md_to_ht(section(en, "blocs"))} if i == 0 else None,
                          "blocs": part})
        # recettes : 4 sous le titre, puis 5 par page
        chap["sections"].append({"titre": sec_title("Recettes", "Recipes"), "page": len(pages) + 1})
        rec = []
        for r in f["recettes"]:
            grid = [[(c or {}).get("name") or "" for c in row] for row in r["grille"]]
            rec.append({"type": r["type"], "grille": grid, "sortie": r["sortie"]["name"],
                        "nombre": r["sortie"].get("nombre", 1), "fr": r["sortie"]["nom_fr"], "en": r["sortie"]["nom_en"]})
        for i, part in morceaux(rec, 4, 5):
            pages.append({"type": "recettes", "titre": sec_title("Recettes", "Recipes") if i == 0 else None,
                          "intro": {"fr": md_to_ht(section(fr, "recettes")), "en": md_to_ht(section(en, "recettes"))} if i == 0 else None,
                          "recettes": part})
        chapitres.append(chap)
    if len(pages) % 2:
        pages.append({"type": "fin", "note": title("Fin du carnet... pour l'instant.", "End of the journal... for now.",
                                                    "note", BLUE)})
    print(f"{len(T.items)} titres manuscrits (Chrome)...")
    titres = T.render()

    def resolve(v):
        if isinstance(v, str) and v.startswith("t_") and v in titres:
            return titres[v]
        if isinstance(v, dict):
            return {k: resolve(x) for k, x in v.items()}
        if isinstance(v, list):
            return [resolve(x) for x in v]
        return v

    data = resolve({"decor": decor, "chapitres": chapitres, "pages": pages,
                    "onglets": {"sommaire": title("Sommaire", "Contents", "note", INK),
                                "friandises": T.add("Caves friandises", "note", INK),
                                "paleocave": T.add("Paléocaves", "note", INK)}})
    # les onglets ont été ajoutés après le rendu : les rendre maintenant
    late = {k: v for k, v in T.items.items() if k not in titres}
    if late:
        t2 = Titres()
        t2.items = late
        titres.update(t2.render())
        data = resolve(data)
    path = os.path.join(SRC, "donnees.lua")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("-- Pages du carnet de voyage, en français et en anglais.\n"
                 "-- GÉNÉRÉ par .claude/outils/livre.py depuis guide/ : ne pas modifier à la main.\n"
                 "return " + lua(data) + "\n")
    n_tex = len([f for f in os.listdir(TEX) if f.startswith(P)])
    size = sum(os.path.getsize(os.path.join(TEX, f)) for f in os.listdir(TEX) if f.startswith(P))
    print(f"{path} : {len(pages)} pages ({len(pages) // 2} doubles pages), {len(chapitres)} chapitres")
    print(f"textures : {n_tex} fichiers, {size / 1e6:.1f} Mo")


if __name__ == "__main__":
    build()
