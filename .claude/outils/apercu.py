#!/usr/bin/env python3
"""Aperçu d'un formspec construit par le moteur (data/carnet/fs_<langue>_<nn>.txt), redessiné par Chrome sans
fenêtre : images, icônes d'objets, étiquettes, hypertext. Les positions sont celles du formspec (80 px par unité) ;
les polices sont celles du navigateur, pas celles du client Luanti.

  python3 .claude/outils/apercu.py data/carnet/fs_fr_03.txt [sortie.png]
"""
import html
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textures as tx  # noqa: E402

ROOT = tx.ROOT
U = 80
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def split_elements(fs):
    out, cur, depth, i = [], "", 0, 0
    while i < len(fs):
        ch = fs[i]
        if ch == "\\" and i + 1 < len(fs):
            cur += fs[i:i + 2]
            i += 2
            continue
        cur += ch
        if ch == "]":
            out.append(cur)
            cur = ""
        i += 1
    return out


def fields(el):
    name, _, rest = el.partition("[")
    rest = rest[:-1]
    parts, cur, i = [], "", 0
    while i < len(rest):
        ch = rest[i]
        if ch == "\\" and i + 1 < len(rest):
            cur += rest[i + 1]
            i += 2
            continue
        if ch == ";":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    parts.append(cur)
    return name, parts


def xywh(s):
    a = [float(v) for v in s.split(",")]
    return [v * U for v in a]


def tex_url(name):
    for d in (os.path.join(ROOT, "textures"),):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return "file://" + p
    p = tx.texture_index().get(name)
    return "file://" + p if p else ""


def hyper(text):
    text = re.sub(r"<global[^>]*>", "", text)
    out = html.escape(text, quote=False)
    out = out.replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>").replace("&lt;i&gt;", "<i>").replace("&lt;/i&gt;", "</i>")
    out = re.sub(r"&lt;style color=(#[0-9a-fA-F]+)&gt;", r'<span style="color:\1">', out)
    out = out.replace("&lt;/style&gt;", "</span>").replace("\\&lt;", "&lt;")
    out = out.replace("&lt;center&gt;", '<div style="text-align:center">').replace("&lt;/center&gt;", "</div>")
    return out.replace("\n", "<br>")


def main():
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + ".png"
    fs = open(src, encoding="utf-8").read()
    W = H = 0
    label_color = "#36281e"
    parts = []
    for el in split_elements(fs):
        name, f = fields(el)
        if name == "size":
            W, H = (float(v) * U for v in f[0].split(","))
        elif name == "style_type" and f[0] == "label":
            m = re.search(r"textcolor=(#[0-9a-fA-F]+)", f[1])
            label_color = m.group(1) if m else label_color
        elif name in ("background", "image"):
            x, y = xywh(f[0])
            w, h = xywh(f[1])
            parts.append(f'<img src="{tex_url(f[2])}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;'
                         f'height:{h}px">')
        elif name in ("image_button", "image_button_exit"):
            if "vide" in f[2]:
                continue
            x, y = xywh(f[0])
            w, h = xywh(f[1])
            parts.append(f'<img src="{tex_url(f[2])}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;'
                         f'height:{h}px">')
        elif name == "item_image":
            x, y = xywh(f[0])
            w, h = xywh(f[1])
            icon = os.path.join(ROOT, "guide", "images", "icones", f[2].replace(":", "__") + ".png")
            parts.append(f'<img src="file://{icon}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;'
                         f'height:{h}px;image-rendering:pixelated">')
        elif name == "label":
            x, y = xywh(f[0])
            parts.append(f'<div style="position:absolute;left:{x}px;top:{y - 11}px;font:15px Arial;color:{label_color};'
                         f'white-space:nowrap">{html.escape(f[1])}</div>')
        elif name == "hypertext":
            x, y = xywh(f[0])
            w, h = xywh(f[1])
            m = re.search(r"size=(\d+)", f[3])
            size = int(m.group(1)) if m else 16
            m = re.search(r"<global[^>]* color=(#[0-9a-fA-F]+)", f[3])
            col = m.group(1) if m else "#36281e"
            parts.append(f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;overflow:hidden;'
                         f'font:{size}px/1.25 Arial;color:{col};padding:4px;box-sizing:border-box;'
                         f'outline:1px dotted rgba(0,0,0,.08)">{hyper(f[3])}</div>')
    page = (f'<html><head><meta charset="utf-8"></head><body style="margin:0;background:#222">'
            f'<div style="position:relative;width:{W}px;height:{H}px">{"".join(parts)}</div></body></html>')
    tmp = os.path.splitext(out)[0] + ".html"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(page)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--allow-file-access-from-files", "--virtual-time-budget=1500", f"--window-size={int(W)},{int(H)}",
                    f"--screenshot={out}", "file://" + tmp], check=True, capture_output=True)
    os.remove(tmp)  # la page intermédiaire ne reste pas à côté de l'aperçu (data/carnet)
    print(out)


if __name__ == "__main__":
    main()
