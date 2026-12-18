-- Le carnet de voyage : un livre en double page (formspec), ouvert depuis Unified Inventory, l'objet carnet ou
-- /carnet. Le contenu vient de src/donnees.lua (généré) ; chaque joueur le lit dans la langue de son client
-- (français si elle commence par « fr », anglais sinon), ou celle choisie par /carnet fr|en.
local S = cavesfantastiques.S
local D = cavesfantastiques.donnees
local FORM = "cavesfantastiques:livre"
local esc = core.formspec_escape

-- géométrie (formspec_version 6, coordonnées réelles) : livre de 20 × 12,5 sous une rangée d'onglets
local W, H, OY = 20, 13.1, 0.6
local PAGE = {
	{x = 1.55, y = OY + 0.85, w = 7.9, h = 10.35},   -- page de gauche (après la marge rouge)
	{x = 10.55, y = OY + 0.85, w = 8.45, h = 10.35}, -- page de droite
}
local INK, BLUE = "#36281e", "#1f448c"
-- onglet de couleur de chaque chapitre (nom du mod décrit -> texture)
local TAB_TEXTURES = {
	friandises = "cavesfantastiques_onglet_friandises.png",
	paleocave = "cavesfantastiques_onglet_paleo.png",
	cavepatate = "cavesfantastiques_onglet_patates.png",
}

-- Pages actives : la couverture, le sommaire, puis les chapitres dont le mod est installé.
local pages, chapters = {}, {}
do
	local by_old = {}
	local function add(p, old)
		pages[#pages + 1] = p
		if old then
			by_old[old] = #pages
		end
	end
	add(D.pages[1], 1)
	add(D.pages[2], 2)
	for k, chap in ipairs(D.chapitres) do
		local last = (D.chapitres[k + 1] and D.chapitres[k + 1].debut - 1) or #D.pages
		if core.get_modpath(chap.mod) then
			if #pages % 2 == 1 then
				add({type = "blanc"})
			end
			local first = #pages + 1
			for i = chap.debut, last do
				add(D.pages[i], i)
			end
			local c = table.copy(chap)
			c.debut = first
			for _, s in ipairs(c.sections) do
				s.page = by_old[s.page] or first
			end
			chapters[#chapters + 1] = c
		end
	end
	if #pages % 2 == 1 then
		add({type = "blanc"})
	end
end
local SPREADS = #pages / 2

local function lang_of(player)
	local forced = player:get_meta():get_string("cavesfantastiques:langue")
	if forced == "fr" or forced == "en" then
		return forced
	end
	local info = core.get_player_information(player:get_player_name())
	local code = info and info.lang_code or ""
	return code:sub(1, 2) == "fr" and "fr" or "en"
end

-- éléments ----------------------------------------------------------------------------------------------------

local function image(fs, x, y, w, h, tex)
	fs[#fs + 1] = ("image[%.2f,%.2f;%.2f,%.2f;%s]"):format(x, y, w, h, esc(tex))
end

-- image d'un titre manuscrit à hauteur h (largeur limitée à maxw) ; renvoie la largeur affichée
local function titre(fs, t, x, y, h, maxw)
	if not t or not t.tex then
		return 0
	end
	local w = h * t.w / t.h
	if maxw and w > maxw then
		w, h = maxw, maxw * t.h / t.w
	end
	image(fs, x, y, w, h, t.tex)
	return w, h
end

-- photo (ou portrait) à la largeur w, centrée dans la zone ; renvoie la hauteur
local function photo(fs, img, x, y, w, maxh)
	local h = w * img.h / img.w
	if maxh and h > maxh then
		h = maxh
		local w2 = h * img.w / img.h
		x, w = x + (w - w2) / 2, w2
	end
	image(fs, x, y, w, h, img.tex)
	return h
end

local function hypertext(fs, x, y, w, h, name, text, size, color)
	fs[#fs + 1] = ("hypertext[%.2f,%.2f;%.2f,%.2f;%s;%s]"):format(x, y, w, h, name,
		esc(("<global margin=4 valign=top color=%s hovercolor=%s size=%d>"):format(color or INK, BLUE, size or 16)
			.. (text or "")))
end

local function item(fs, x, y, s, name, tip)
	fs[#fs + 1] = ("item_image[%.2f,%.2f;%.2f,%.2f;%s]"):format(x, y, s, s, esc(name))
	if tip then
		fs[#fs + 1] = ("tooltip[%.2f,%.2f;%.2f,%.2f;%s]"):format(x, y, s, s, esc(tip))
	end
end

local function label(fs, x, y, text)
	fs[#fs + 1] = ("label[%.2f,%.2f;%s]"):format(x, y, esc(text))
end

-- bouton invisible posé sur une image (onglets, sommaire)
local function zone(fs, x, y, w, h, name, tip)
	fs[#fs + 1] = ("style[%s;border=false;bgimg=cavesfantastiques_vide.png;bgimg_hovered=cavesfantastiques_survol.png]")
		:format(name)
	fs[#fs + 1] = ("image_button[%.2f,%.2f;%.2f,%.2f;cavesfantastiques_vide.png;%s;]"):format(x, y, w, h, name)
	if tip then
		fs[#fs + 1] = ("tooltip[%s;%s]"):format(name, esc(tip))
	end
end

-- pages ---------------------------------------------------------------------------------------------------------

local render = {}

function render.blanc() end

function render.fin(fs, p, r, L)
	titre(fs, p.note and p.note[L], r.x + 0.8, r.y + r.h / 2 - 0.4, 0.8, r.w - 1.6)
end

function render.couverture(fs, p, r, L)
	local _, th = titre(fs, p.titre[L], r.x + 0.3, r.y + 0.6, 1.6, r.w - 0.6)
	titre(fs, p.sous[L], r.x + 0.4, r.y + 0.9 + (th or 1.6), 0.75, r.w - 0.8)
	-- la première photo de chaque chapitre, en vignettes scotchées qui se chevauchent
	local shots = {}
	for _, chap in ipairs(chapters) do
		local ph = pages[chap.debut + 1]
		if ph and ph.photos and ph.photos[1] then
			shots[#shots + 1] = ph.photos[1].image
		end
	end
	local few = #shots <= 2
	local xs = few and {0.2, 3.4} or {0.1, 4.0, 1.9}
	local y = r.y + (few and 4.0 or 3.55)
	for i, img in ipairs(shots) do
		local h = photo(fs, img, r.x + (xs[i] or 0.2), y, few and 4.2 or 3.7, 3.4)
		y = y + h * (few and 0.55 or 0.62)
	end
	titre(fs, p.note[L], r.x + 0.4, r.y + r.h - 0.8, 0.6, r.w - 0.8)
end

function render.sommaire(fs, p, r, L)
	titre(fs, p.titre[L], r.x + 0.2, r.y, 1.0)
	-- jusqu'à deux chapitres : une section par ligne ; au-delà, les sections de chaque chapitre sur deux colonnes
	-- (titres courts et numéros de page à place fixe : rien ne déborde sur la colonne voisine)
	local two = #chapters > 2
	local step, th = two and 0.62 or 0.72, two and 0.52 or 0.6
	local colw = two and (r.w - 0.8) / 2 or r.w - 0.8
	local y = r.y + (two and 1.25 or 1.4)
	for _, chap in ipairs(chapters) do
		titre(fs, chap.titre, r.x + 0.2, y, two and 0.75 or 0.85, r.w - 0.4)
		y = y + (two and 0.85 or 1.0)
		local rows = two and math.ceil(#chap.sections / 2) or #chap.sections
		for i, s in ipairs(chap.sections) do
			local col, row = 0, i - 1
			if two then
				col, row = math.floor((i - 1) / rows), (i - 1) % rows
			end
			local x, yy = r.x + 0.8 + col * colw, y + row * step
			local w = titre(fs, s.titre[L], x + 0.1, yy, th, colw - (two and 1.0 or 1.6))
			label(fs, x + colw - (two and 0.75 or 0.9), yy + th / 2, tostring(s.page))
			zone(fs, x, yy - 0.05, math.min(math.max(w, 2) + 0.3, colw - 0.2), th + 0.1, ("cfl_aller_%d"):format(s.page))
		end
		y = y + rows * step + (two and 0.3 or 0.35)
	end
end

function render.texte(fs, p, r, L)
	local y = r.y
	if p.titre_chapitre then
		local _, h = titre(fs, p.titre_chapitre, r.x, y, 1.1, r.w)
		y = y + (h or 1.1) + 0.1
	end
	if p.titre then
		titre(fs, p.titre[L], r.x, y, 0.75, r.w)
		y = y + 0.9
	end
	local box = p.fiche and 1.5 or 0
	if p.vignettes and #p.vignettes > 0 then
		-- planche de vignettes : un clic ouvre la fiche de la créature
		local th = 2.2
		local per_row = 3
		local rows = math.ceil(#p.vignettes / per_row)
		local cell = r.w / per_row
		local avail = r.h - (y - r.y) - 1.4
		local vh = math.min(th, avail / rows - 0.45)
		hypertext(fs, r.x, y, r.w, 1.3, "cfl_texte", p.texte[L], 15)
		local y0 = y + 1.35
		for i, v in ipairs(p.vignettes) do
			local c, row = (i - 1) % per_row, math.floor((i - 1) / per_row)
			local x, yy = r.x + c * cell, y0 + row * (vh + 0.45)
			local h = photo(fs, v.portrait, x + 0.1, yy, cell - 0.2, vh)
			hypertext(fs, x, yy + h - 0.05, cell, 0.75, "cfl_vignette" .. i, "<center>" .. v.nom[L] .. "</center>", 13)
			zone(fs, x, yy, cell, vh + 0.35, ("cfl_aller_%d"):format(v.page), v.nom[L])
		end
		return
	end
	hypertext(fs, r.x, y, r.w, r.h - (y - r.y) - box, "cfl_texte", p.texte[L], 16)
	if p.fiche then
		image(fs, r.x, r.y + r.h - box + 0.1, r.w, box - 0.1, "cavesfantastiques_cadre.png")
		hypertext(fs, r.x + 0.3, r.y + r.h - box + 0.3, r.w - 0.6, box - 0.5, "cfl_fiche", p.fiche[L], 15)
	end
end

function render.photos(fs, p, r, L)
	local n = #p.photos
	local slot = r.h / math.max(n, 1)
	for i, ph in ipairs(p.photos) do
		local y = r.y + (i - 1) * slot
		local h = photo(fs, ph.image, r.x + 0.1, y, r.w - 0.2, slot - 1.15)
		hypertext(fs, r.x + 0.3, y + h + 0.05, r.w - 0.6, 1.1, "cfl_legende" .. i,
			"<i>" .. ph.legende[L]:gsub("<", "\\<") .. "</i>", 14, BLUE)
	end
end

function render.structures(fs, p, r, L)
	local y = r.y
	if p.titre then
		titre(fs, p.titre[L], r.x, y, 0.75, r.w)
		y = y + 0.9
	end
	for i, it in ipairs(p.items) do
		local slot = it.h or 3
		titre(fs, it.titre[L], r.x, y, 0.6, r.w)
		hypertext(fs, r.x, y + 0.65, r.w, slot - 0.7, "cfl_struct" .. i, it.texte[L], 15)
		y = y + slot
	end
end

function render.coffre(fs, p, r, L)
	titre(fs, p.titre[L], r.x, r.y, 0.7, r.w)
	hypertext(fs, r.x, r.y + 0.8, r.w, 0.6, "cfl_note", "<i>" .. p.note[L] .. "</i>", 14, BLUE)
	-- une seule colonne : 15 objets par page au plus (livre.py coupe la liste)
	local rh = math.min(0.6, (r.h - 1.6) / math.max(#p.objets, 1))
	for i, o in ipairs(p.objets) do
		local y = r.y + 1.5 + (i - 1) * rh
		item(fs, r.x, y, rh - 0.05, o.name, o[L])
		label(fs, r.x + rh + 0.05, y + rh / 2, o[L])
		label(fs, r.x + r.w - 2.0, y + rh / 2, ("%s %%  %d–%d"):format(o.pct, o.min, o.max))
	end
end

function render.creature(fs, p, r, L)
	local pw = 3.0
	local ph = 0
	if p.portrait then
		ph = photo(fs, p.portrait, r.x, r.y, pw, 3.6)
	end
	if p.dessin then
		image(fs, r.x + pw - 0.5, r.y + ph - 1.3, 1.2, 1.2, p.dessin)
	end
	titre(fs, p.titre[L], r.x + pw + 0.3, r.y + 0.1, 0.75, r.w - pw - 0.3)
	hypertext(fs, r.x + pw + 0.3, r.y + 1.0, r.w - pw - 0.3, 2.6, "cfl_stats", p.stats[L], 16)
	local y = r.y + math.max(ph, 3.4) + 0.15
	local desc = p.texte[L] ~= "" and p.texte[L] or nil
	-- le butin en une colonne, un objet par ligne, en bas de la page : les textes au-dessus se resserrent
	-- s'il faut lui faire de la place
	local rows = math.max(#p.butin, 1)
	-- ligne de butin : hauteur, icône, décalage du nom (plus serrées pour un long butin des Caves patates)
	local rh, icon, lx, ly = 0.6, 0.55, 0.68, 0.28
	if p.butin_compact then
		rh, icon, lx, ly = 0.44, 0.4, 0.5, 0.2
	end
	local need = (desc and 1.95 or 0) + 2 * 1.85
	local k = math.min(1, (r.y + r.h - 0.55 - rh * rows - y) / need) -- au-dessus des flèches
	if desc then
		hypertext(fs, r.x, y, r.w, 1.95 * k - 0.05, "cfl_desc", desc, 15)
		y = y + 1.95 * k
	end
	for _, key in ipairs({"apprivoiser", "reproduction"}) do
		titre(fs, p.titres[key][L], r.x, y, 0.5, r.w)
		hypertext(fs, r.x, y + 0.5, r.w, 1.85 * k - 0.5, "cfl_" .. key, p[key][L], 15)
		y = y + 1.85 * k
	end
	titre(fs, p.titres.butin[L], r.x, y, 0.5, r.w)
	y = y + 0.55
	for _, b in ipairs(p.butin) do
		item(fs, r.x, y, icon, b.name, b[L])
		local txt = ("%s %d–%d"):format(b[L], b.min or 0, b.max or 0)
		if b.chance and b.chance > 1 then
			txt = txt .. (" (1/%d)"):format(b.chance)
		end
		label(fs, r.x + lx, y + ly, txt)
		y = y + rh
	end
end

function render.blocs(fs, p, r, L)
	local y = r.y
	if p.titre then
		titre(fs, p.titre[L], r.x, y, 0.75, r.w)
		y = y + 0.85
	end
	if p.intro then
		hypertext(fs, r.x, y, r.w, 1.5, "cfl_intro", p.intro[L], 15)
		y = y + 1.5
	end
	-- une seule colonne : 11 blocs sous le titre, 15 sur les pages suivantes (livre.py coupe la liste)
	local rh = math.min(0.68, (r.h - (y - r.y)) / math.max(#p.blocs, 1))
	for i, b in ipairs(p.blocs) do
		local x, yy = r.x, y + (i - 1) * rh
		item(fs, x, yy, rh - 0.06, b.name, b[L])
		local extra = {}
		if type(b.pv) == "table" then -- aliment à risque : la règle entière, par langue
			extra[#extra + 1] = b.pv[L]
		elseif b.pv then
			extra[#extra + 1] = b.pv .. (L == "fr" and " PV" or " HP")
		end
		if b.lumiere then
			extra[#extra + 1] = (L == "fr" and "lum. " or "light ") .. b.lumiere
		end
		if b.formes then
			local plural = b.formes > 1 and "s" or ""
			extra[#extra + 1] = b.formes .. (L == "fr" and " forme" or " shape") .. plural
		end
		label(fs, x + rh + 0.02, yy + rh / 2 - 0.13, b[L])
		if #extra > 0 then
			fs[#fs + 1] = ("style_type[label;textcolor=%s;font_size=*0.8]"):format(BLUE)
			label(fs, x + rh + 0.02, yy + rh / 2 + 0.17, table.concat(extra, " · "))
			fs[#fs + 1] = ("style_type[label;textcolor=%s;font_size=*0.92]"):format(INK)
		end
	end
end

-- une pile d'objets : icône (bulle : son nom), puis « ×n » ; renvoie l'abscisse après la pile
local function pile(fs, x, y, s, L)
	item(fs, x, y, 0.55, s.name, s[L])
	x = x + 0.58
	if s.n and s.n > 1 then
		fs[#fs + 1] = ("style_type[label;textcolor=%s]"):format(BLUE)
		label(fs, x - 0.04, y + 0.3, "×" .. s.n)
		fs[#fs + 1] = ("style_type[label;textcolor=%s]"):format(INK)
		x = x + 0.36
	end
	return x
end

-- machines et outils : icône et nom, ce qu'on lui donne et ce qu'elle rend (deux transformations par ligne) ou
-- les munitions du canon, puis comment ça marche et à quoi ça sert
function render.machines(fs, p, r, L)
	local y = r.y
	if p.titre then
		titre(fs, p.titre[L], r.x, y, 0.75, r.w)
		y = y + 0.85
	end
	if p.intro then
		hypertext(fs, r.x, y, r.w, 1.2, "cfl_intro", p.intro[L], 15)
		y = y + 1.2
	end
	for i, it in ipairs(p.items) do
		local slot = it.h or 3
		item(fs, r.x, y, 0.6, it.name)
		titre(fs, it.titre[L], r.x + 0.72, y + 0.02, 0.58, r.w - 0.72)
		local lines = math.ceil(#it.transformations / 2) + (#it.munitions > 0 and 1 or 0)
		local ty = y + 0.72
		for k, t in ipairs(it.transformations) do
			local x = r.x + ((k - 1) % 2) * (r.w / 2)
			local yy = ty + math.floor((k - 1) / 2) * 0.72
			x = pile(fs, x, yy, t.entree, L)
			for _, a in ipairs(t.avec) do
				label(fs, x - 0.02, yy + 0.28, "+")
				x = pile(fs, x + 0.2, yy, a, L)
			end
			image(fs, x + 0.02, yy + 0.07, 0.6, 0.43, "cavesfantastiques_fleche.png")
			x = x + 0.7
			for j, s in ipairs(t.sorties) do
				if j > 1 then
					label(fs, x - 0.02, yy + 0.28, "+")
					x = x + 0.2
				end
				x = pile(fs, x, yy, s, L)
			end
		end
		if #it.munitions > 0 then
			local yy = ty + math.ceil(#it.transformations / 2) * 0.72
			local size = math.min(0.55, r.w / #it.munitions - 0.05)
			for k, m in ipairs(it.munitions) do
				item(fs, r.x + (k - 1) * (size + 0.05), yy, size, m.name, m[L])
			end
		end
		local hy = ty + 0.72 * lines
		hypertext(fs, r.x, hy, r.w, y + slot - hy - 0.05, "cfl_machine" .. i, it.texte[L], 15)
		y = y + slot
	end
end

function render.recettes(fs, p, r, L)
	local y = r.y
	if p.titre then
		titre(fs, p.titre[L], r.x, y, 0.75, r.w)
		y = y + 0.85
	end
	if p.intro then
		hypertext(fs, r.x, y, r.w, 1.3, "cfl_intro", p.intro[L], 15)
		y = y + 1.3
	end
	-- une seule colonne : une recette par ligne (grille, flèche, résultat, nom), 4 sous le titre, 5 ensuite
	local rh, cell = 2.05, 0.56
	for i, rec in ipairs(p.recettes) do
		local x0, y0 = r.x, y + (i - 1) * rh
		local g = 3 * cell + 0.16
		if rec.type == "cuisson" then
			image(fs, x0, y0, g, g * 240 / 220, "cavesfantastiques_four.png")
			item(fs, x0 + g / 2 - cell / 2, y0 + 0.18, cell, rec.grille[1][1])
		else
			image(fs, x0, y0, g, g, ("cavesfantastiques_grille%d.png"):format(i % 3))
			for gy = 1, 3 do
				for gx = 1, 3 do
					local it = rec.grille[gy][gx]
					if it ~= "" then
						item(fs, x0 + 0.08 + (gx - 1) * cell + 0.03, y0 + 0.08 + (gy - 1) * cell + 0.03, cell - 0.06, it)
					end
				end
			end
		end
		local ax = x0 + g + 0.1
		image(fs, ax, y0 + g / 2 - 0.25, 0.7, 0.5, "cavesfantastiques_fleche.png")
		image(fs, ax + 0.75, y0 + g / 2 - 0.62, 1.24, 1.24, "cavesfantastiques_cercle.png")
		item(fs, ax + 0.97, y0 + g / 2 - 0.4, 0.8, rec.sortie, rec[L])
		if rec.nombre and rec.nombre > 1 then
			fs[#fs + 1] = ("style_type[label;textcolor=%s]"):format(BLUE)
			label(fs, ax + 1.75, y0 + g / 2 + 0.5, "×" .. rec.nombre)
			fs[#fs + 1] = ("style_type[label;textcolor=%s]"):format(INK)
		end
		local tx = ax + 2.15
		hypertext(fs, tx, y0 + g / 2 - 0.4, r.x + r.w - tx, 1.2, "cfl_rec" .. i, rec[L], 15)
	end
end

-- livre ---------------------------------------------------------------------------------------------------------

-- la couverture : le carnet fermé, qui s'ouvre au clic (double page 0)
local function cover(L)
	local c = D.decor["couverture_" .. L] or D.decor.couverture_fr
	local h = 12.9
	local w = h * c.w / c.h
	local x = (W - w) / 2
	return table.concat({
		"formspec_version[6]",
		("size[%.2f,%.2f]"):format(W, H),
		"no_prepend[]",
		"bgcolor[#000000a0;true]",
		("image[%.2f,0.1;%.2f,%.2f;%s]"):format(x, w, h, c.tex),
		"style[cfl_ouvrir;border=false;bgimg=cavesfantastiques_vide.png;bgimg_hovered=cavesfantastiques_vide.png;"
			.. "bgimg_pressed=cavesfantastiques_vide.png]",
		("image_button[%.2f,0.1;%.2f,%.2f;cavesfantastiques_vide.png;cfl_ouvrir;]"):format(x, w, h),
		("tooltip[cfl_ouvrir;%s]"):format(esc(S("Open the travel journal"))),
		"style[cfl_fermer;border=false;bgimg=cavesfantastiques_fermer.png;bgimg_hovered=cavesfantastiques_fermer.png]",
		"image_button_exit[19.2,0.02;0.75,0.75;cavesfantastiques_fermer.png;cfl_fermer;]",
	}), {}
end

function cavesfantastiques.formspec(player, spread)
	local L = lang_of(player)
	spread = math.max(0, math.min(SPREADS, spread or 0))
	if spread == 0 then
		return cover(L)
	end
	local fs = {
		"formspec_version[6]",
		("size[%.2f,%.2f]"):format(W, H),
		"no_prepend[]",
		"bgcolor[#00000000;neither]",
		("background[0,%.2f;20,12.5;%s;false]"):format(OY, D.decor.livre.tex),
		("style_type[label;textcolor=%s;font_size=*0.92]"):format(INK),
	}
	-- onglets : sommaire et chapitres
	local tabs = {{tex = "cavesfantastiques_onglet_sommaire.png", label = D.onglets.sommaire[L], page = 2}}
	for _, chap in ipairs(chapters) do
		tabs[#tabs + 1] = {tex = TAB_TEXTURES[chap.mod] or "cavesfantastiques_onglet_sommaire.png",
			label = D.onglets[chap.mod], page = chap.debut}
	end
	-- onglets serrés autour de leur nom manuscrit : avec quatre onglets, la rangée reste au-dessus de la page de droite
	local LH, PAD, GAP = 0.36, 0.34, 0.08
	local widths, total = {}, 0
	for i, t in ipairs(tabs) do
		widths[i] = math.max(1.4, LH * t.label.w / t.label.h + PAD)
		total = total + widths[i] + GAP
	end
	local tx = 19.05 - total
	for i, t in ipairs(tabs) do
		local tw = widths[i]
		image(fs, tx, 0.05, tw, 0.9, t.tex)
		titre(fs, t.label, tx + 0.17, 0.17, LH, tw - 0.26)
		zone(fs, tx, 0.05, tw, 0.6, "cfl_onglet_" .. i)
		tabs[i].x = tx
		tx = tx + tw + GAP
	end
	-- les deux pages
	for side = 1, 2 do
		local n = 2 * spread - 2 + side
		local p, r = pages[n], PAGE[side]
		if p and render[p.type] then
			render[p.type](fs, p, r, L)
		end
		if p and p.type ~= "couverture" and p.type ~= "blanc" then
			label(fs, side == 1 and r.x + r.w / 2 - 0.1 or r.x + r.w / 2 - 0.1, OY + 11.55, tostring(n))
		end
	end
	-- navigation
	if spread >= 1 then
		fs[#fs + 1] = "style[cfl_prec;border=false;bgimg=cavesfantastiques_prec.png;"
			.. "bgimg_hovered=cavesfantastiques_prec.png]"
		fs[#fs + 1] = ("image_button[0.85,%.2f;1.1,0.73;cavesfantastiques_prec.png;cfl_prec;]"):format(OY + 11.25)
		fs[#fs + 1] = ("tooltip[cfl_prec;%s]"):format(esc(S("Previous page")))
	end
	if spread < SPREADS then
		fs[#fs + 1] = "style[cfl_suiv;border=false;bgimg=cavesfantastiques_suiv.png;"
			.. "bgimg_hovered=cavesfantastiques_suiv.png]"
		fs[#fs + 1] = ("image_button[18.05,%.2f;1.1,0.73;cavesfantastiques_suiv.png;cfl_suiv;]"):format(OY + 11.25)
		fs[#fs + 1] = ("tooltip[cfl_suiv;%s]"):format(esc(S("Next page")))
	end
	fs[#fs + 1] = "style[cfl_fermer;border=false;bgimg=cavesfantastiques_fermer.png;"
		.. "bgimg_hovered=cavesfantastiques_fermer.png]"
	fs[#fs + 1] = "image_button_exit[19.2,0.02;0.75,0.75;cavesfantastiques_fermer.png;cfl_fermer;]"
	return table.concat(fs), tabs
end

local function current(player)
	return player:get_meta():get_int("cavesfantastiques:page")
end

-- La première ouverture de chaque session montre la couverture ; ensuite le carnet rouvre à la page quittée.
local opened = {}
core.register_on_leaveplayer(function(player)
	opened[player:get_player_name()] = nil
end)

function cavesfantastiques.open(player, spread)
	if not player or not player:is_player() then
		return
	end
	local name = player:get_player_name()
	if not spread and not opened[name] then
		spread = 0 -- la couverture
	end
	opened[name] = true
	spread = math.max(0, math.min(SPREADS, spread or current(player)))
	player:get_meta():set_int("cavesfantastiques:page", spread)
	core.show_formspec(player:get_player_name(), FORM, (cavesfantastiques.formspec(player, spread)))
end

core.register_on_player_receive_fields(function(player, formname, fields)
	if formname ~= FORM or fields.quit then
		return
	end
	local spread = current(player)
	if fields.cfl_ouvrir then
		spread = 1
	elseif fields.cfl_prec then
		spread = spread - 1
	elseif fields.cfl_suiv then
		spread = spread + 1
	else
		local _, tabs = cavesfantastiques.formspec(player, spread)
		for k in pairs(fields) do
			local page = k:match("^cfl_aller_(%d+)$")
			local tab = k:match("^cfl_onglet_(%d+)$")
			if page then
				spread = math.ceil(tonumber(page) / 2)
			elseif tab and tabs[tonumber(tab)] then
				spread = math.ceil(tabs[tonumber(tab)].page / 2)
			end
		end
	end
	cavesfantastiques.open(player, spread)
	return true
end)

cavesfantastiques.pages, cavesfantastiques.chapters, cavesfantastiques.spreads = pages, chapters, SPREADS
