-- Une caverne primordiale (paleocave) générée pour de vrai : les 5 cavernes de la carte et leur
-- volcan, une zone de ±demi nœuds autour du centre (ou du volcan) sur toute la hauteur ; coupe
-- verticale, carte du sol, comptage des nœuds, créatures placées par le générateur (comptées dans
-- core.add_entity), positions des coffres, peintures et ambersols. Avec la table de PaleoTest
-- utilisée par le générateur (paleocave.creatures).
-- Arguments : niveau=1 (1 à 5), demi=96, cible=centre|volcan, axe=z|x|xz, carte=1, lumiere=1
-- Résultats : cavernes.json, caverne.json, coupe_z.json / coupe_x.json, carte.json, noeuds.json,
--             reperes.json, creatures.json, table_creatures.json
-- timeout: 900
local sim = cfsim

sim.start(function()
	if not sim.need("paleocave") then return end
	local caves = paleocave.caves
	local levels = caves.get_levels()
	sim.write_json("cavernes", levels)
	for k, l in ipairs(levels) do
		sim.log("caverne %d : (%d, %d), mer à %d, de %d à %d%s", k, l.x, l.z, l.sea, l.ymin, l.ymax,
			l.volcano and (", volcan (" .. l.volcano.x .. ", " .. l.volcano.z .. ")") or "")
	end
	if paleocave.creatures then
		sim.write_json("table_creatures", paleocave.creatures)
	end
	local level = levels[sim.num("niveau", 1)]
	if not level then
		return sim.fail("pas de caverne n°" .. sim.num("niveau", 1))
	end
	local half = sim.num("demi", 96)
	local target = sim.arg("cible", "centre")
	local center = {x = level.x, y = level.sea, z = level.z}
	if target == "volcan" and level.volcano then
		center.x, center.z = level.volcano.x, level.volcano.z
	end
	local p1 = {x = center.x - half, y = level.ymin, z = center.z - half}
	local p2 = {x = center.x + half, y = level.ymax, z = center.z + half}
	sim.write_json("caverne", {niveau = sim.num("niveau", 1), level = level, cible = target, centre = center,
		zone = {p1, p2}})
	local axe = sim.arg("axe", "z")
	sim.emerge(p1, p2, function()
		sim.export_sections(axe, center, half, half, p1.y, p2.y, sim.bool("lumiere", true))
		if sim.bool("carte", true) then
			sim.write_json("carte", sim.surface_map(p1, p2), false)
		end
		local counts = sim.count_nodes(p1, p2)
		sim.write_json("noeuds", {zone = {p1, p2}, comptes = sim.top(counts)})
		sim.log("nœuds : %s", sim.summary(counts, 25))
		local wanted = {}
		for name in pairs(counts) do
			if name:find("chest") or name:find("painting") or name:find("ambersol") or name:find("bone") then
				wanted[#wanted + 1] = name
			end
		end
		local found, totals = sim.find_nodes(p1, p2, wanted, 60)
		sim.write_json("reperes", {totaux = totals, positions = found})
		sim.write_json("creatures", sim.added)
		local n = 0
		for name, a in pairs(sim.added) do
			n = n + a.ajoutees
			sim.log("  %s : %d/%d", name, a.ajoutees, a.demandes)
		end
		sim.log("créatures placées : %d", n)
		sim.done(true, ("caverne %d, zone ±%d autour de %s"):format(sim.num("niveau", 1), half,
			core.pos_to_string(center)))
	end)
end)
