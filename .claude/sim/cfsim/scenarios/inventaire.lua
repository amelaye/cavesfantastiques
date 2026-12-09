-- Inventaire du contenu des mods étudiés (rôles etudie et contenu de sim.conf) : objets et
-- nœuds (noms anglais et français, groupes, textures, fonctions présentes), recettes,
-- cuisson, combustibles, entités et créatures, ABM, LBM, commandes, alias, biomes, minerais.
-- Arguments : mods=friandises,paleocave (défaut : etudie + contenu)
-- Résultats : un fichier JSON par catégorie (objets.json, recettes.json, entites.json...),
--             lexique.json (tous les objets du jeu : noms EN/FR, textures),
--             resume.json (nombres par mod)
-- timeout: 180
local sim = cfsim

sim.start(function()
	local mods = sim.list("mods", sim.content)
	local reg = sim.registry(mods)
	local resume = {}
	for _, mod in ipairs(mods) do
		resume[mod] = {noeuds = 0, objets = 0, outils = 0, entites = 0}
	end
	for _, d in ipairs(reg.objets) do
		local r = resume[d.mod]
		if r then
			local kind = d.type == "node" and "noeuds" or d.type == "tool" and "outils" or "objets"
			r[kind] = r[kind] + 1
		end
	end
	for _, d in ipairs(reg.entites) do
		if resume[d.mod] then
			resume[d.mod].entites = resume[d.mod].entites + 1
		end
	end
	for _, field in ipairs({"objets", "recettes", "cuisson", "combustibles", "entites", "abm", "lbm",
			"commandes", "alias", "biomes", "minerais", "decorations"}) do
		sim.write_json(field, reg[field])
	end
	for mod, r in pairs(resume) do
		sim.log("%s : %d nœuds, %d objets, %d outils, %d entités", mod, r.noeuds, r.objets, r.outils, r.entites)
	end
	sim.log("%d recettes, %d cuissons, %d combustibles, %d ABM, %d LBM, %d commandes",
		#reg.recettes, #reg.cuisson, #reg.combustibles, #reg.abm, #reg.lbm, #reg.commandes)
	-- lexique de TOUS les objets du jeu (noms et textures), pour les ingrédients venus d'autres mods
	local lexique = {}
	for name, def in pairs(core.registered_items) do
		if name ~= "" and name ~= "air" and name ~= "ignore" then
			lexique[#lexique + 1] = {name = name, type = def.type, drawtype = def.drawtype,
				description_en = sim.text(def.description, "en"), description_fr = sim.text(def.description, "fr"),
				inventory_image = def.inventory_image ~= "" and def.inventory_image or nil,
				tiles = def.tiles and sim.clean(def.tiles, 3) or nil, groups = def.groups}
		end
	end
	table.sort(lexique, function(a, b) return a.name < b.name end)
	sim.write_json("lexique", lexique, false)
	sim.write_json("resume", {mods = mods, par_mod = resume, recettes = #reg.recettes,
		cuisson = #reg.cuisson, combustibles = #reg.combustibles, abm = #reg.abm, lbm = #reg.lbm})
	sim.done(true, ("inventaire de %d objets et nœuds, %d entités"):format(#reg.objets, #reg.entites))
end)
