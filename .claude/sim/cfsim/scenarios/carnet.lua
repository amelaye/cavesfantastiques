-- Le carnet de voyage (mod cavesfantastiques) dans le vrai moteur : construit chaque double page en français et en
-- anglais pour un faux joueur, relève les textures citées et vérifie qu'elles existent, contrôle le bouton de
-- Unified Inventory, l'objet carnet, sa recette et la commande /carnet.
-- Arguments : aucun
-- Résultats : carnet.json (bilan), fs_<langue>_<double page>.txt (formspecs construits)
-- timeout: 120
local sim = cfsim

local function textures_of(fs, out)
	for tex in fs:gmatch("image%[[^%]]-;([^;%]]+%.png)%]") do out[tex] = true end
	for tex in fs:gmatch("background%[[^%]]-;([^;%]]+%.png)[;%]]") do out[tex] = true end
	for tex in fs:gmatch("bgimg=([^;%]]+%.png)") do out[tex] = true end
	for tex in fs:gmatch("bgimg_hovered=([^;%]]+%.png)") do out[tex] = true end
end

sim.start(function()
	if not sim.need("cavesfantastiques") then return end
	local cf = cavesfantastiques
	local bilan = {doubles_pages = cf.spreads, pages = #cf.pages, chapitres = {}, erreurs = {}, textures = {},
		textures_absentes = {}, objets_absents = {}}
	for _, c in ipairs(cf.chapters) do
		bilan.chapitres[#bilan.chapitres + 1] = {mod = c.mod, debut = c.debut, nom = c.nom}
	end
	local tex, items = {}, {}
	for _, lang in ipairs({"fr", "en"}) do
		local player = sim.fake_player({name = "lecteur_" .. lang})
		player:get_meta():set_string("cavesfantastiques:langue", lang)
		for s = 0, cf.spreads do
			local ok, fs = pcall(cf.formspec, player, s)
			if not ok then
				bilan.erreurs[#bilan.erreurs + 1] = ("%s, double page %d : %s"):format(lang, s, tostring(fs))
			else
				textures_of(fs, tex)
				for it in fs:gmatch("item_image%[[^;]+;[^;]+;([^%]]+)%]") do items[it] = true end
				sim.write_text(("fs_%s_%02d.txt"):format(lang, s), fs)
			end
		end
	end
	-- textures : celles du mod (dossier textures/), sinon celles des autres mods connues du moteur
	local here = core.get_modpath("cavesfantastiques") .. "/textures/"
	local known = {}
	for _, mod in ipairs(core.get_modnames()) do
		local dir = core.get_modpath(mod) .. "/textures"
		for _, f in ipairs(core.get_dir_list(dir, false) or {}) do known[f] = true end
	end
	for t in pairs(tex) do
		bilan.textures[#bilan.textures + 1] = t
		local f = io.open(here .. t, "rb")
		if f then f:close() elseif not known[t] then bilan.textures_absentes[#bilan.textures_absentes + 1] = t end
	end
	table.sort(bilan.textures)
	for it in pairs(items) do
		if not core.registered_items[it] then bilan.objets_absents[#bilan.objets_absents + 1] = it end
	end
	-- accès
	local ui = rawget(_G, "unified_inventory")
	local bouton = false
	for _, b in ipairs(ui and ui.buttons or {}) do
		if b.name == "cavesfantastiques" then bouton = true end
	end
	bilan.acces = {
		bouton_unified_inventory = bouton,
		objet = core.registered_items["cavesfantastiques:carnet"] ~= nil,
		recette = #(core.get_all_craft_recipes("cavesfantastiques:carnet") or {}) > 0,
		commande = core.registered_chatcommands.carnet ~= nil,
	}
	sim.write_json("carnet", bilan)
	sim.log("%d doubles pages, %d erreurs, %d textures dont %d absentes, %d objets absents ; bouton UI %s, objet %s, recette %s, /carnet %s",
		cf.spreads, #bilan.erreurs, #bilan.textures, #bilan.textures_absentes, #bilan.objets_absents,
		tostring(bilan.acces.bouton_unified_inventory), tostring(bilan.acces.objet), tostring(bilan.acces.recette),
		tostring(bilan.acces.commande))
	local ok = #bilan.erreurs == 0 and #bilan.textures_absentes == 0 and #bilan.objets_absents == 0 and bouton
	sim.done(ok, ok and "carnet complet" or "carnet incomplet (voir carnet.json)")
end)
