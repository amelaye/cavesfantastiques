#!/usr/bin/env python3
"""Assemble le carnet de voyage bilingue (FR | EN) des Caves friandises et des Paléocaves : guide/carnet.html.

  python3 .claude/outils/carnet.py [--integre]

Sources : fiches guide/donnees/<cave>.json (tous les chiffres), textes guide/textes/<cave>.fr.md et .en.md
(le récit), images guide/images/ (photos F12 et leur légende dans photos.json, coupes, plans, icônes,
portraits). --integre met les images dans la page (un seul fichier) ; sinon la page les référence par
chemin relatif (images/...), à publier avec elles.

Format des textes : sections « ## presentation », « ## structures », « ## creatures », « ## blocs »,
« ## recettes » ; sous-sections « ### Titre » (structures) ou « ### mod:nom » (créatures) ; paragraphes,
**gras**, *italique*, listes « - », notes de marge au stylo bleu « > ».
"""
import argparse
import base64
import html
import json
import math
import os
import random
import re
import shutil

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
GUIDE = os.path.join(ROOT, "guide")
IMG = os.path.join(GUIDE, "images")
CAVES = ["caves-friandises", "paleocaves"]
NOMS = {"caves-friandises": "Caves friandises", "paleocaves": "Paléocaves"}  # noms propres : identiques en anglais
COULEUR = {"caves-friandises": "var(--friandise)", "paleocaves": "var(--paleo)"}
CATEGORIES_EN = {
    "Chocolat": "Chocolate", "Gâteau et biscuit": "Cake and cookie", "Glaçages": "Frostings", "Glaces": "Ice creams",
    "Pain d'épices": "Gingerbread", "Sucre d'orge et menthe": "Candy cane and peppermint",
    "Bonbons de roche": "Rock candy", "Bonbons durs": "Hard candy", "Regalisse": "Regalisse", "Gélatine": "Gelatin",
    "Soda": "Soda", "Sucettes et décor": "Lollipops and decorations", "Divers": "Miscellaneous",
    "Œufs d'apparition (créatif)": "Spawn eggs (creative)", "Calcaire": "Limestone",
    "Ambre et lumière": "Amber and light", "Os et fossiles": "Bones and fossils",
    "Peintures rupestres": "Cave paintings", "Flore primordiale": "Primordial flora", "Viandes": "Meats",
}
COFFRES = {
    "loot": ("Coffres des maisons et des tours de gaufrette", "House and wafer tower chests"),
    "treasure": ("Coffres de la tour en sucre d'orge du château", "Chests of the castle's candy cane tower"),
    "ruines": ("Coffres des ruines primordiales", "Chests of the primordial ruins"),
}
SECTIONS = [("presentation", "Présentation", "Overview"), ("structures", "Structures", "Structures"),
            ("creatures", "Créatures", "Creatures"), ("blocs", "Blocs", "Blocks"),
            ("recettes", "Recettes", "Recipes")]

INTEGRE = False


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def L(fr, en, tag="span"):
    """Texte bilingue : les deux langues dans la page, le sélecteur en montre une."""
    return f'<{tag} lang="fr">{fr}</{tag}><{tag} lang="en">{en}</{tag}>'


def src(rel):
    """Chemin d'une image (relatif à guide/), ou data URI avec --integre."""
    path = os.path.join(GUIDE, rel)
    if INTEGRE and os.path.exists(path):
        with open(path, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode()
    return rel


def icon_rel(ref):
    if not ref or not ref.get("icone"):
        return None
    rel = "images/icones/" + ref["icone"]
    return rel if os.path.exists(os.path.join(GUIDE, rel)) else None


def icon(ref, size=32, cls="ico"):
    rel = icon_rel(ref)
    if not rel:
        return f'<span class="{cls} vide" style="width:{size}px;height:{size}px"></span>'
    return (f'<img class="{cls}" src="{esc(src(rel))}" width="{size}" height="{size}" alt="" '
            f'title="{esc(ref.get("nom_fr"))} / {esc(ref.get("nom_en"))}">')


def nom(ref):
    return L(esc(ref.get("nom_fr") or ref.get("name")), esc(ref.get("nom_en") or ref.get("nom_fr") or ref.get("name")))


# --------------------------------------------------------------------------- textes

def inline(s):
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    return s


def md(block):
    """Markdown réduit -> HTML : paragraphes, listes, notes de marge (« > »)."""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
            items.clear()

    for line in block.splitlines():
        t = line.strip()
        if not t:
            flush()
        elif t.startswith("> "):
            flush()
            out.append(f'<aside class="note">{inline(t[2:])}</aside>')
        elif t.startswith("- "):
            if para:
                flush()
            items.append(t[2:])
        else:
            if items:
                flush()
            para.append(t)
    flush()
    return "\n".join(out)


def read_text(cave, lang):
    """{section: {"": intro, sous-titre: texte}}."""
    path = os.path.join(GUIDE, "textes", f"{cave}.{lang}.md")
    out = {}
    if not os.path.exists(path):
        return out
    sec, sub, buf = None, "", []

    def store():
        if sec is not None:
            out.setdefault(sec, {})[sub] = "\n".join(buf).strip()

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


def text_pair(fr, en, key, sub=""):
    a, b = fr.get(key, {}).get(sub), en.get(key, {}).get(sub)
    if not a and not b:
        return ""
    return L(md(a or ""), md(b or a or ""), "div")


# --------------------------------------------------------------------------- dessins au crayon (SVG)

def wobble(rng, x1, y1, x2, y2, amp=1.2):
    """Trait de crayon tremblé de (x1, y1) à (x2, y2)."""
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 14))
    pts = []
    for i in range(n + 1):
        t = i / n
        j = 0 if i in (0, n) else rng.uniform(-amp, amp)
        dx, dy = (y2 - y1), -(x2 - x1)
        ln = math.hypot(dx, dy) or 1
        pts.append((x1 + (x2 - x1) * t + dx / ln * j, y1 + (y2 - y1) * t + dy / ln * j))
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}" + "".join(f" L{x:.1f},{y:.1f}" for x, y in pts[1:])
    return d


def pencil(rng, x1, y1, x2, y2, w=1.4):
    """Double trait (le crayon repasse) : deux chemins un peu décalés."""
    a = wobble(rng, x1 + rng.uniform(-1, 1), y1 + rng.uniform(-1, 1), x2 + rng.uniform(-1, 1), y2 + rng.uniform(-1, 1))
    b = wobble(rng, x1 + rng.uniform(-1.5, 1.5), y1 + rng.uniform(-1.5, 1.5), x2 + rng.uniform(-1.5, 1.5),
               y2 + rng.uniform(-1.5, 1.5), 0.8)
    return (f'<path d="{a}" stroke-width="{w}"/>'
            f'<path d="{b}" stroke-width="{w * 0.6}" opacity=".55"/>')


def svg_image(ref, x, y, size):
    rel = icon_rel(ref)
    if not rel:
        return ""
    return (f'<image href="{esc(src(rel))}" x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" '
            f'class="px"><title>{esc(ref.get("nom_fr"))} / {esc(ref.get("nom_en"))}</title></image>')


def recipe_svg(r, seed):
    rng = random.Random(seed)
    cell, gx, gy = 44, 14, 12
    out = []
    if r["type"] == "cuisson":
        # un petit four dessiné : l'ingrédient au-dessus d'une flamme
        ing = r["grille"][0][0]
        out.append(pencil(rng, 18, 40, 118, 40))
        out.append(pencil(rng, 18, 40, 18, 140))
        out.append(pencil(rng, 118, 40, 118, 140))
        out.append(pencil(rng, 18, 140, 118, 140))
        out.append(pencil(rng, 40, 92, 96, 92, 1))
        out.append(svg_image(ing, 48, 48, 40))
        flame = "M68,132 C56,122 60,110 66,104 C66,114 72,114 72,108 C80,116 82,126 68,132 Z"
        out.append(f'<path d="{flame}" class="flamme"/>')
        x_arrow = 128
        h = 160
    else:
        for i in range(4):
            out.append(pencil(rng, gx, gy + i * cell, gx + 3 * cell, gy + i * cell))
            out.append(pencil(rng, gx + i * cell, gy, gx + i * cell, gy + 3 * cell))
        for row in range(3):
            for col in range(3):
                ref = r["grille"][row][col]
                if ref:
                    out.append(svg_image(ref, gx + col * cell + 6 + rng.uniform(-1, 1), gy + row * cell + 6 +
                                         rng.uniform(-1, 1), 32))
        x_arrow = gx + 3 * cell + 12
        h = gy * 2 + 3 * cell
    ym = h / 2
    a = wobble(rng, x_arrow, ym + rng.uniform(-3, 3), x_arrow + 46, ym, 1.6)
    out.append(f'<path d="{a}" stroke-width="1.8"/>')
    out.append(f'<path d="M{x_arrow + 36},{ym - 8} L{x_arrow + 47},{ym} L{x_arrow + 35},{ym + 8}" stroke-width="1.8"/>')
    ox = x_arrow + 58
    # le résultat entouré d'un cercle griffonné
    cx, cy, rr = ox + 26, ym, 27
    pts = [(cx + (rr + rng.uniform(-2, 2)) * math.cos(t / 12 * 2 * math.pi + 0.3),
            cy + (rr + rng.uniform(-2, 2)) * math.sin(t / 12 * 2 * math.pi + 0.3)) for t in range(14)]
    out.append('<path d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '" stroke-width="1.3"/>')
    out.append(svg_image(r["sortie"], ox + 6, ym - 20, 40))
    n = (r.get("sortie") or {}).get("nombre", 1)
    if n and n != 1:
        out.append(f'<text x="{ox + 50}" y="{ym + 30}" class="qte">×{n}</text>')
    w = ox + 80
    return (f'<svg class="schema" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{esc((r.get("sortie") or {}).get("nom_fr"))}">'
            f'<g fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">{"".join(out)}</g>'
            f'</svg>')


# --------------------------------------------------------------------------- morceaux de page

def photo(rel, legende_fr, legende_en, tilt, cls=""):
    if not os.path.exists(os.path.join(GUIDE, rel)):
        return ""
    return (f'<figure class="photo {cls}" style="--tilt:{tilt}deg">'
            f'<img src="{esc(src(rel))}" alt="{esc(legende_fr)}" loading="lazy">'
            f'<figcaption>{L(esc(legende_fr), esc(legende_en))}</figcaption></figure>')


def pv(c):
    p = c.get("pv")
    if isinstance(p, list):
        return f"{p[0]}–{p[1]}" if p[0] != p[1] else str(p[0])
    return str(p) if p is not None else "?"


def taming(c):
    r, s = c.get("regles") or {}, c.get("apprivoisement_simule") or {}
    al = c.get("aliments") or []
    alim_fr = ", ".join(a["nom_fr"] for a in al[:3]) or {"viande": "viande", "poisson": "poisson", "plantes": "plantes",
                                                           "feuillages": "feuillages"}.get(r.get("regime"), "?")
    alim_en = ", ".join(a["nom_en"] for a in al[:3]) or {"viande": "meat", "poisson": "fish", "plantes": "plants",
                                                           "feuillages": "leaves"}.get(r.get("regime"), "?")
    lines = []
    if c["name"].startswith("paleotest:"):
        n = r.get("repas_pour_apprivoiser")
        mode = r.get("apprivoisable_en_nourrissant")
        if mode == "petits seulement":
            lines.append(L(f"Seuls les <b>petits</b> s'apprivoisent : {n} repas ({esc(alim_fr)}).",
                           f"Only <b>young</b> ones can be tamed: {n} meals ({esc(alim_en)})."))
        elif r.get("empreinte"):
            lines.append(L("Par <b>empreinte</b> : élever un petit qui vient d'éclore.",
                           "By <b>imprinting</b>: raise a freshly hatched baby."))
        else:
            lines.append(L("Ne s'apprivoise pas en le nourrissant.", "Cannot be tamed by feeding."))
        if s.get("repas") and not s.get("apprivoisee"):
            lines.append(L(f'<i>Mesuré : un adulte reste sauvage après {s["repas"]} repas.</i>',
                           f'<i>Measured: an adult stays wild after {s["repas"]} meals.</i>'))
    else:
        if r.get("apprivoisable"):
            n = r.get("repas_pour_apprivoiser")
            lines.append(L(f"Nourrir avec <b>{esc(alim_fr)}</b> : {n} repas.", f"Feed it <b>{esc(alim_en)}</b>: {n} meals."))
            if s.get("apprivoisee"):
                lines.append(L(f'<i>Mesuré : apprivoisé au {s["repas"]}<sup>e</sup> repas.</i>',
                               f'<i>Measured: tamed on meal {s["repas"]}.</i>'))
        else:
            lines.append(L("Ne s'apprivoise pas.", "Cannot be tamed."))
        cap = r.get("capture") or {}
        if cap.get("filet") or cap.get("lasso"):
            parts_fr = [f"filet {cap['filet']} %" for _ in [0] if cap.get("filet")] + \
                       [f"lasso {cap['lasso']} %" for _ in [0] if cap.get("lasso")]
            parts_en = [f"net {cap['filet']}%" for _ in [0] if cap.get("filet")] + \
                       [f"lasso {cap['lasso']}%" for _ in [0] if cap.get("lasso")]
            lines.append(L("Capture : " + ", ".join(parts_fr) + ".", "Capture: " + ", ".join(parts_en) + "."))
    return "<br>".join(lines)


def breeding(c):
    r = c.get("regles") or {}
    if c["name"].startswith("paleotest:"):
        egg = r.get("naissance") != "vivante"
        return L(("Une femelle et un mâle du même maître, ou deux sauvages, côte à côte : "
                  + ("un <b>œuf</b>" if egg else "un <b>petit</b>") + " toutes les 10 à 20 minutes."),
                 ("A female and a male with the same owner, or two wild ones, side by side: "
                  + ("an <b>egg</b>" if egg else "a <b>baby</b>") + " every 10 to 20 minutes."))
    if r.get("reproduction"):
        n = r.get("repas_pour_apprivoiser")
        return L(f"Après ses {n} repas, il est prêt : deux individus prêts côte à côte donnent un petit, à vous lui aussi.",
                 f"After its {n} meals it is ready: two ready ones side by side have a baby, yours as well.")
    return L("Pas de reproduction par la nourriture.", "Does not breed through feeding.")


def creature_card(c, fr, en, k):
    portrait = c.get("portrait")
    rel = f"images/creatures/{portrait}" if portrait else None
    if not rel or not os.path.exists(os.path.join(GUIDE, rel)):
        rel = icon_rel((c.get("butin") or [{}])[-1]) or icon_rel((c.get("butin") or [{}])[0])
    img = f'<img src="{esc(src(rel))}" alt="" class="{"px" if rel and "icones" in rel else ""}">' if rel else ""
    dessin = ""
    if c.get("dessin"):
        d_rel = f"images/dessins/{c['dessin']}"
        if os.path.exists(os.path.join(GUIDE, d_rel)):
            dessin = f'<img class="croquis px" src="{esc(src(d_rel))}" alt="">'
    butin = "".join(
        f'<li>{icon(b, 26)} {nom(b)} <span class="qte">{b.get("min")}–{b.get("max")}'
        f'{"" if (b.get("chance") or 1) == 1 else " (1/" + str(b.get("chance")) + ")"}</span></li>'
        for b in c.get("butin") or [])
    milieu = ""
    if c.get("apparition"):
        a = c["apparition"]
        en_m = {"terre ferme": "dry land", "rivages": "shores", "mers profondes": "deep seas",
                "sous les hauts plafonds": "under the high ceilings"}.get(a["milieu"], a["milieu"])
        milieu = L(f"Milieu : {esc(a['milieu'])} · {c.get('placees_dans_la_zone_relevee', 0)} dans la zone relevée",
                   f"Habitat: {esc(en_m)} · {c.get('placees_dans_la_zone_relevee', 0)} in the surveyed area")
    elif c.get("habitat_simule"):
        h = c["habitat_simule"]
        milieu = L("Milieu : " + ("soda violet" if "soda" in h else "sol"), "Habitat: " + ("purple soda" if "soda" in h else "ground"))
    text = text_pair(fr, en, "creatures", c["name"])
    return f'''
<article class="bete" style="--tilt:{(-1.2, 0.9, -0.6, 1.4)[k % 4]}deg">
  <div class="polaroid">{img}{dessin}<p class="nom-bete">{L(esc(c.get("nom_fr")), esc(c.get("nom_en")))}</p></div>
  <div class="fiche-bete">
    <p class="stats"><span>♥ {pv(c)} {L("PV", "HP")}</span>{f'<span>⚔ {c["degats"]}</span>' if c.get("degats") else ""}<span>{milieu}</span></p>
    {text}
    <h4>{L("Apprivoiser", "Taming")}</h4><p>{taming(c)}</p>
    <h4>{L("Reproduction", "Breeding")}</h4><p>{breeding(c)}</p>
    <h4>{L("Butin", "Drops")}</h4><ul class="butin">{butin or "<li>–</li>"}</ul>
  </div>
</article>'''


def chest_table(kind, data):
    fr, en = COFFRES.get(kind, (kind, kind))
    rows = "".join(
        f'<tr><td>{icon(o, 28)}</td><td>{nom(o)}</td><td class="num">{o["presence"]} %</td>'
        f'<td class="num">{o["min"]}–{o["max"]}</td></tr>' for o in data["objets"])
    return f'''
<div class="coffre">
  <h4>{L(esc(fr), esc(en))}</h4>
  <p class="petit">{L(f"Mesuré sur {data['coffres']} coffres : {data['piles_moyennes']} piles en moyenne.",
                      f"Measured on {data['coffres']} chests: {data['piles_moyennes']} stacks on average.")}</p>
  <table><thead><tr><th></th><th>{L("Objet", "Item")}</th><th>{L("présent", "found in")}</th><th>{L("quantité", "amount")}</th></tr></thead>
  <tbody>{rows}</tbody></table>
</div>'''


def blocks_section(f):
    groups = {}
    for b in f["blocs"] + f["objets"]:
        groups.setdefault(b["categorie"], []).append(b)
    order = list(dict.fromkeys(b["categorie"] for b in f["blocs"] + f["objets"]))
    out = []
    for cat in order:
        items = []
        for b in groups[cat]:
            extra = []
            if b.get("mange_pv"):
                extra.append(f'<span class="miam">♥ {b["mange_pv"]}</span>')
            if b.get("lumiere"):
                extra.append(f'<span class="lum">☀ {b["lumiere"]}</span>')
            if b.get("formes"):
                extra.append(L(f'<span class="formes">+{b["formes"]} formes</span>', f'<span class="formes">+{b["formes"]} shapes</span>'))
            items.append(f'<li>{icon(b, 40, "ico gros")}<span class="bn">{nom(b)}</span>{"".join(extra)}</li>')
        out.append(f'<div class="famille"><h4>{L(esc(cat), esc(CATEGORIES_EN.get(cat, cat)))}</h4>'
                   f'<ul class="blocs">{"".join(items)}</ul></div>')
    return "\n".join(out)


def recipes_section(f, cave):
    out = []
    for k, r in enumerate(f["recettes"]):
        kind = {"forme": ("forme", "shaped"), "sans forme": ("sans forme", "shapeless"), "cuisson": ("cuisson", "cooking")}[r["type"]]
        out.append(f'<figure class="recette" style="--tilt:{(-0.8, 0.6, -0.3, 0.9, -0.5)[k % 5]}deg">'
                   f'{recipe_svg(r, hash(cave) % 1000 + k)}'
                   f'<figcaption>{nom(r["sortie"])} <span class="type">({L(kind[0], kind[1])})</span></figcaption></figure>')
    return "\n".join(out)


def chapter(cave, n_chap):
    f = json.load(open(os.path.join(GUIDE, "donnees", f"{cave}.json"), encoding="utf-8"))
    fr, en = read_text(cave, "fr"), read_text(cave, "en")
    g = f.get("geographie", {})
    photos = [p for p in (json.load(open(os.path.join(IMG, "photos.json"), encoding="utf-8"))
                          if os.path.exists(os.path.join(IMG, "photos.json")) else []) if p.get("cave") == cave]
    rel = f.get("releve", {})
    seed = rel.get("seed")
    tilts = [-2.2, 1.6, -1.1, 2.4, -1.8]
    shots = "".join(photo("images/" + p["fichier"], p.get("legende_fr", ""), p.get("legende_en", ""),
                          tilts[k % len(tilts)], "grande" if k == 0 else "") for k, p in enumerate(photos))
    coupe = photo(f"images/{cave}-coupe.png",
                  f"Coupe relevée dans un monde généré (graine {seed}).",
                  f"Cross-section surveyed in a generated world (seed {seed}).", 1.2, "large")
    plan = photo(f"images/{cave}-plan.png",
                 f"Plan du sol vu de dessus, nord en haut (graine {seed}).",
                 f"Floor plan seen from above, north up (seed {seed}).", -1.4, "plan")
    prof = g.get("profondeur") or ["?", "?"]
    fiche_terrain = f'''
<div class="terrain">
  <p>{L("Profondeur", "Depth")} : <b>{prof[0]} → {prof[1]}</b></p>
  <p>{L("Sur la carte (±10 000)", "On the map (±10,000)")} : <b>{g.get("nombre", "?")}</b></p>
  <p>{L("Pour la trouver", "To find one")} : <code>{esc(g.get("commande", ""))}</code></p>
</div>'''
    # structures : mêmes sous-sections, dans le même ordre, dans les deux langues
    sfr = [(k, v) for k, v in fr.get("structures", {}).items() if k]
    sen = [(k, v) for k, v in en.get("structures", {}).items() if k]
    struct_texts = "".join(
        f'<div class="structure"><h4>{L(esc(kf), esc(sen[i][0] if i < len(sen) else kf))}</h4>'
        f'{L(md(vf), md(sen[i][1] if i < len(sen) else vf), "div")}</div>'
        for i, (kf, vf) in enumerate(sfr))
    coffres = "".join(chest_table(k, v) for k, v in (f.get("coffres") or {}).items())
    reperes = f.get("observe", {}).get("reperes", {})
    rep = "".join(f'<li>{icon({"icone": v.get("icone") or n.replace(":", "__") + ".png", "nom_fr": v["nom_fr"], "nom_en": v.get("nom_en")}, 24)}'
                  f' {L(esc(v["nom_fr"]), esc(v.get("nom_en") or v["nom_fr"]))} <b>×{v["nombre"]}</b></li>'
                  for n, v in reperes.items())
    betes = "".join(creature_card(c, fr, en, k) for k, c in enumerate(f["creatures"]))
    color = COULEUR[cave]
    return f'''
<section class="chapitre" id="{cave}" style="--teinte:{color}">
  <header class="titre-chapitre"><p class="num">{L(f"Chapitre {n_chap}", f"Chapter {n_chap}")}</p>
    <h2>{esc(NOMS[cave])}</h2></header>

  <h3 id="{cave}-presentation">{L("Présentation", "Overview")}</h3>
  <div class="deux">
    <div class="recit">{text_pair(fr, en, "presentation")}{fiche_terrain}</div>
    <div class="album">{shots}</div>
  </div>
  <div class="releves">{coupe}{plan}</div>

  <h3 id="{cave}-structures">{L("Structures", "Structures")}</h3>
  {text_pair(fr, en, "structures")}
  <div class="structures">{struct_texts}</div>
  {f'<div class="reperes"><h4>{L("Blocs comptés dans la cave relevée", "Blocks counted in the surveyed cave")}</h4><ul>{rep}</ul></div>' if rep else ""}
  <div class="coffres">{coffres}</div>

  <h3 id="{cave}-creatures">{L("Créatures", "Creatures")}</h3>
  {text_pair(fr, en, "creatures")}
  <div class="betes">{betes}</div>

  <h3 id="{cave}-blocs">{L("Blocs", "Blocks")}</h3>
  {text_pair(fr, en, "blocs")}
  {blocks_section(f)}

  <h3 id="{cave}-recettes">{L("Recettes", "Recipes")}</h3>
  {text_pair(fr, en, "recettes")}
  <div class="recettes">{recipes_section(f, cave)}</div>
</section>'''


def copy_drawings():
    """Dessins de PaleoTest (planches de son « field guide ») copiés dans guide/images/dessins/."""
    dst = os.path.join(IMG, "dessins")
    for cave in CAVES:
        f = json.load(open(os.path.join(GUIDE, "donnees", f"{cave}.json"), encoding="utf-8"))
        for c in f["creatures"]:
            if c.get("dessin"):
                s = os.path.join(ROOT, ".deps", "mods", "paleotest", "textures", c["dessin"])
                if os.path.exists(s):
                    os.makedirs(dst, exist_ok=True)
                    shutil.copy2(s, os.path.join(dst, c["dessin"]))


def main():
    global INTEGRE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--integre", action="store_true", help="images incorporées dans la page (un seul fichier)")
    ap.add_argument("--sortie", default=os.path.join(GUIDE, "carnet.html"))
    a = ap.parse_args()
    INTEGRE = a.integre
    copy_drawings()
    modele = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "carnet_modele.html"), encoding="utf-8").read()
    chapitres = "".join(chapter(c, k + 1) for k, c in enumerate(CAVES))
    sommaire = "".join(
        f'<li class="onglet" style="--teinte:{COULEUR[c]}"><a href="#{c}">{esc(NOMS[c])}</a><ul>'
        + "".join(f'<li><a href="#{c}-{key}">{L(fr, en)}</a></li>' for key, fr, en in SECTIONS) + "</ul></li>"
        for c in CAVES)
    page = modele.replace("{{SOMMAIRE}}", sommaire).replace("{{CHAPITRES}}", chapitres)
    with open(a.sortie, "w", encoding="utf-8") as f:
        f.write(page)
    n_img = len(set(re.findall(r'src="(images/[^"]+)"', page)) | set(re.findall(r'href="(images/[^"]+)"', page)))
    print(f"{a.sortie} : {len(page) // 1024} Ko" + (" (images incorporées)" if INTEGRE else f", {n_img} images liées"))


if __name__ == "__main__":
    main()
